# security.py
"""הגנות על השרת: כותרות אבטחה, הגבלת קצב לפי IP והגבלת גודל בקשה."""
import asyncio
import ipaddress
import os
import threading
import time

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

ON_RENDER = bool(os.getenv("RENDER"))  # Render מגדיר את המשתנה הזה בעצמו

HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    # style: הדף צובע פסים ומחוונים דרך מאפייני style, ולכן unsafe-inline מותר רק לעיצוב ולא לסקריפטים
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
        "img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; "
        "form-action 'self'; frame-ancestors 'none'"),
}
if ON_RENDER:  # מקומית האתר רץ ב-http, ושם הכותרת הזאת רק מפריעה
    HEADERS["Strict-Transport-Security"] = "max-age=31536000"


class Limit:
    """עד count פעולות לכל מפתח בחלון זמן קבוע. נשמר בזיכרון, ולכן מתאפס כשהשרת עולה מחדש."""
    MAX_KEYS = 50_000

    def __init__(self, count, seconds):
        self.count, self.seconds = count, seconds
        self._window, self._used, self._lock = None, {}, threading.Lock()

    def retry_after(self, key="all"):
        """רושם פעולה. מחזיר 0 כשהיא מותרת, או כמה שניות לחכות."""
        now = time.time()
        with self._lock:
            window = int(now // self.seconds)
            if window != self._window or len(self._used) >= self.MAX_KEYS:
                self._window, self._used = window, {}
            used = self._used.get(key, 0)
            if used >= self.count:
                return int((window + 1) * self.seconds - now) + 1
            self._used[key] = used + 1
            return 0

    def refund(self, key="all"):
        """מבטל רישום של פעולה שלא יצאה לפועל"""
        with self._lock:
            if self._used.get(key):
                self._used[key] -= 1

    def reset(self):
        with self._lock:
            self._used = {}


def client_key(scope):
    """
    מי שולח את הבקשה, לצורך הגבלת קצב. ב-Render החיבור מגיע מהפרוקסי, והכתובת האמיתית בכותרת של Cloudflare.
    לא סומכים על X-Forwarded-For, כי הלקוח יכול להוסיף לו ערכים משלו.
    """
    peer = scope["client"][0] if scope.get("client") else "unknown"
    address = Headers(scope=scope).get("cf-connecting-ip", peer) if ON_RENDER else peer
    try:
        ip = ipaddress.ip_address(address.strip())
    except ValueError:
        return peer
    # לבית אחד יש רשת IPv6 שלמה, אז סופרים לפי הרשת ולא לפי הכתובת
    return str(ipaddress.ip_network((ip, 64), strict=False)) if ip.version == 6 else str(ip)


class Guard:
    """
    limits: {נתיב: [Limit, ...]} לבקשות POST. גוף הבקשה נקרא כאן במלואו, עד max_body בתים,
    כך שבקשה גדולה או איטית מדי נעצרת לפני שהיא מגיעה לקוד של האפליקציה.
    """

    def __init__(self, app, limits, max_body=32_768, body_seconds=10):
        self.app, self.limits, self.max_body, self.body_seconds = app, limits, max_body, body_seconds

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def secured(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in HEADERS.items():
                    headers.setdefault(name, value)
            await send(message)

        async def refuse(status, detail, headers=None):
            await JSONResponse({"detail": detail}, status, headers)(scope, receive, secured)

        if scope["method"] == "POST":
            key = client_key(scope)
            for limit in self.limits.get(scope["path"], ()):
                if wait := limit.retry_after(key):
                    return await refuse(429, "Too many requests. Please try again later.", {"Retry-After": str(wait)})
            length = Headers(scope=scope).get("content-length", "0")
            if length.isdigit() and int(length) > self.max_body:
                return await refuse(413, "Request is too large.")
            body, more = b"", True
            try:
                async with asyncio.timeout(self.body_seconds):
                    while more:
                        message = await receive()
                        if message["type"] == "http.disconnect":
                            return
                        body += message.get("body", b"")
                        more = message.get("more_body", False)
                        if len(body) > self.max_body:
                            return await refuse(413, "Request is too large.")
            except TimeoutError:
                return await refuse(408, "Request took too long.")
            original, sent = receive, False

            async def receive():
                nonlocal sent
                if sent:
                    return await original()
                sent = True
                return {"type": "http.request", "body": body, "more_body": False}

        await self.app(scope, receive, secured)
