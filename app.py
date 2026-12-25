# app.py
import logging
import mimetypes
import os
import re
from itertools import chain
from pathlib import Path
from typing import Annotated, Literal

from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from posthog import Posthog
from pydantic import AfterValidator, BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

current_dir = Path(__file__).parent
load_dotenv(dotenv_path=current_dir / ".env")

import catalog  # noqa: E402
import logic  # noqa: E402
import security  # noqa: E402
import substitutions  # noqa: E402

log = logging.getLogger("cocktailmaster")
SITE_URL = "https://cocktailmaster.onrender.com"


def clean_error_report(event, hint):
    """לפני שליחה ל-Sentry: בלי כותרות הבקשה (יש בהן כתובת IP), ובלי תשובות 503 צפויות של הברמן"""
    if isinstance((hint.get("exc_info") or (None, None))[1], StarletteHTTPException):
        return None
    for private in ("headers", "cookies", "data", "query_string", "env"):
        event.get("request", {}).pop(private, None)
    # שורות הגישה של uvicorn מצורפות לדיווח, ויש בהן את כתובת ה-IP של הגולש
    crumbs = event.get("breadcrumbs")
    if crumbs:
        crumbs["values"] = [c for c in crumbs["values"] if c.get("category") != "uvicorn.access"]
    return event


# ניטור שגיאות, רק אם הוגדר SENTRY_DSN
if os.getenv("SENTRY_DSN"):
    import sentry_sdk
    sentry_sdk.init(dsn=os.getenv("SENTRY_DSN"), send_default_pii=False, max_request_body_size="never",
                    include_local_variables=False, before_send=clean_error_report)

# בלי POSTHOG_API_KEY בקובץ .env האפליקציה עובדת כרגיל, רק בלי אנליטיקה
_posthog_key = os.getenv("POSTHOG_API_KEY")
posthog = Posthog(project_api_key=_posthog_key, host="https://eu.i.posthog.com") if _posthog_key else None

# דפי התיעוד חושפים את כל ה-API, לכן הם כבויים. לפיתוח: ENABLE_DOCS=1 בקובץ .env
_docs = os.getenv("ENABLE_DOCS") == "1"
app = FastAPI(docs_url="/docs" if _docs else None, redoc_url="/redoc" if _docs else None,
              openapi_url="/openapi.json" if _docs else None)

app.add_middleware(CORSMiddleware, allow_origins=[SITE_URL], allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

# לכל גולש: חיפושים בדקה, והערות AI בדקה וביום. לחיצה אחת על "Find" שולחת שני חיפושים
LIMITS = {
    "/api/search": [security.Limit(90, 60)],
    "/chat": [security.Limit(6, 60), security.Limit(40, 86_400)],
    "/api/substitution-check": [security.Limit(8, 60), security.Limit(60, 86_400)],
}
# תקרה יומית לכל האתר יחד, כדי שגם הרבה כתובות שונות לא ירוקנו את המכסה
AI_BUDGET = security.Limit(int(os.getenv("AI_DAILY_LIMIT", "500")), 86_400)


@app.middleware("http")
async def always_revalidate(request: Request, call_next):
    """
    בלי זה טלפון עלול להציג script.js ישן מהמטמון עם דף חדש. קובץ שלא השתנה חוזר כ-304.
    תמונות כמעט לא משתנות, ולכן הדפדפן שומר אותן לשבוע ולא פונה שוב לשרת.
    """
    response = await call_next(request)
    if request.method == "GET":
        is_photo = request.url.path.startswith("/images/") and response.status_code in (200, 304)
        response.headers.setdefault("Cache-Control", "public, max-age=604800" if is_photo else "no-cache")
    return response


# נוסף אחרון ולכן עוטף את כל השאר
app.add_middleware(security.Guard, limits=LIMITS)

mimetypes.add_type("image/webp", ".webp")  # חסר ב-Python 3.12, ובלעדיו התמונות נשלחות כקובץ לא מזוהה
app.mount("/images", StaticFiles(directory=current_dir / "cocktail_images"), name="images")


def error_response(request: Request, status: int, title: str, text: str, headers=None):
    """דף ידידותי למי שגולש, ו-JSON קצר לקריאות API"""
    if request.method == "GET" and "text/html" in request.headers.get("accept", ""):
        page = (current_dir / "error.html").read_text(encoding="utf-8")
        return HTMLResponse(page.replace("{{title}}", title).replace("{{text}}", text), status, headers)
    return JSONResponse({"detail": title}, status, headers)


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, error: StarletteHTTPException):
    if error.status_code == 404 and error.detail == "Not Found":
        return error_response(request, 404, "Page not found", "This page does not exist, but the cocktails are one click away.")
    return JSONResponse({"detail": error.detail}, error.status_code, error.headers)


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, error: RequestValidationError):
    return JSONResponse({"detail": "Invalid request."}, 422)


@app.exception_handler(Exception)
async def server_error(request: Request, error: Exception):
    # השגיאה המלאה נרשמת בלוג של השרת. התשובה יוצאת מחוץ ל-Guard, ולכן הכותרות מתווספות כאן
    return error_response(request, 500, "Something went wrong", "The problem is on our side. Please try again in a moment.",
                          security.HEADERS)


@app.api_route("/", methods=["GET", "HEAD"])
async def serve_index():
    return FileResponse(current_dir / "index.html")


@app.api_route("/healthz", methods=["GET", "HEAD"])
async def health():
    """לבדיקות זמינות: עונה רק אחרי שהקטלוג נטען"""
    return {"status": "ok"}


@app.get("/robots.txt")
async def serve_robots():
    return FileResponse(current_dir / "robots.txt")


@app.get("/sitemap.xml")
async def serve_sitemap():
    return FileResponse(current_dir / "sitemap.xml", media_type="application/xml")


@app.get("/script.js")
async def serve_script():
    return FileResponse(current_dir / "script.js")


@app.get("/planner.js")
async def serve_planner():
    return FileResponse(current_dir / "planner.js")


@app.get("/swaps.js")
async def serve_swaps():
    return FileResponse(current_dir / "swaps.js")


@app.get("/style.css")
async def serve_style():
    return FileResponse(current_dir / "style.css")


@app.get("/favicon.ico")
async def serve_favicon():
    return FileResponse(current_dir / "cocktail_images" / "icon.png")


@app.get("/manifest.json")
async def serve_manifest():
    return FileResponse(current_dir / "manifest.json")


Axis = Literal["sweet", "sour", "bitter", "strong", "spicy"]


class SearchRequest(BaseModel):
    ingredients: list[Annotated[str, Field(max_length=80)]] = Field(default=[], max_length=200)
    # רק הטעמים שהמשתמש קבע, 1-10 (strong: 0 = ללא אלכוהול)
    flavors: dict[Axis, Annotated[float, Field(ge=0, le=10, allow_inf_nan=False)]] = {}
    offset: int = Field(default=0, ge=0, le=1000)
    limit: int = Field(default=catalog.PAGE, ge=1, le=60)
    focus: Literal["balanced", "ingredients", "taste"] = "balanced"  # על מה לשים דגש בדירוג
    mode: Literal["plan", "own"] = "plan"  # own: רק מה שאפשר להכין בלי לקנות כלום
    familiarity: Literal["any", "known", "rare"] = "any"
    sort: Literal["match", "fewest", "most", "closest", "farthest"] = "match"
    session_id: str = Field(default="anonymous_session", pattern=r"^[A-Za-z0-9_-]{1,64}$")
    track: bool = False  # הלקוח מסמן כשהבחירה התייצבה, כדי לא לתעד כל תזוזה של מחוון


def track_search(data: SearchRequest, total: int, ready: int):
    """אנליטיקה אנונימית: מזהה אקראי שנמחק עם סגירת הלשונית, בלי כתובת IP ובלי פרופיל משתמש"""
    if posthog is None:
        return
    try:
        posthog.capture(
            distinct_id=data.session_id,
            event="cocktail_search" if total else "cocktail_search_failed",
            properties={
                "$process_person_profile": False,
                "ingredients": catalog.known_ingredients(data.ingredients),  # רק שמות מהתפריט, לא טקסט חופשי
                "flavors": data.flavors,
                "focus": data.focus,
                "mode": data.mode,
                "familiarity": data.familiarity,
                "result_count": total,
                "ready_count": ready,
            },
        )
    except Exception as error:
        log.warning("PostHog event was not sent: %s", type(error).__name__)


# התפריט לא משתנה עד ההפעלה הבאה. בנייה מחדש בכל כניסה לאתר האטה את השרת לכולם
MENU = {"categories": catalog.ingredient_menu(), "rare": catalog.rare_ingredients(), "cocktail_count": len(catalog.COCKTAILS)}


@app.get("/api/ingredients")
def ingredients_endpoint():
    return MENU


@app.post("/api/search")
def search_endpoint(data: SearchRequest, background_tasks: BackgroundTasks):
    found = catalog.search(data.ingredients, data.flavors, data.offset, data.limit, data.focus,
                           data.mode, data.familiarity, data.sort)
    if data.track:
        background_tasks.add_task(track_search, data, found["total"], found["ready"])
    return found


class NoteResponse(StreamingResponse):
    """סוגר את התשובה של ה-AI גם כשהגולש עוזב באמצע, כדי שהמקום שלה יתפנה מיד"""

    def __init__(self, first, note):
        super().__init__(chain([first], note), media_type="text/plain")
        self.note = note

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            self.note.close()


def spend_ai_budget():
    """רושם פנייה אחת ל-AI, או מחזיר 503 כשהמכסה היומית של האתר נגמרה"""
    if wait := AI_BUDGET.retry_after():
        log.warning("Daily AI budget reached")
        raise HTTPException(503, "The bartender is not available right now.", {"Retry-After": str(wait)})


def no_ai_answer(error):
    """503 לגולש. תקלה אצל הספק לא מרוקנת את המכסה היומית, אבל תשובה שהתקבלה ואי אפשר להציג אותה כן נספרת"""
    if not isinstance(error, logic.AnswerUnusable):
        AI_BUDGET.refund()
    return HTTPException(503, "The bartender is not available right now.")


@app.post("/chat")
def chat_endpoint(data: SearchRequest):
    """הערת ברמן קצרה מה-AI על ארבע ההמלצות המובילות"""
    found = catalog.search(data.ingredients, data.flavors, limit=4, focus=data.focus,
                           mode=data.mode, familiarity=data.familiarity, sort=data.sort)
    if not found["results"]:
        raise HTTPException(status_code=404, detail="No matching recipes found.")
    spend_ai_budget()
    note = logic.stream_bartender_note(found["results"], data.flavors, data.focus)
    try:
        first = next(note)  # מחכים למילה הראשונה, כדי שכשל יחזור כשגיאה ולא כטקסט של הברמן
    except (StopIteration, logic.BartenderUnavailable) as error:
        raise no_ai_answer(error) from None
    return NoteResponse(first, note)


@app.get("/api/substitutions")
def substitutions_endpoint():
    """התחליפים הקבועים. נטענים פעם אחת, ולכן החלונית נפתחת מיד ובלי עלות"""
    return {"swaps": substitutions.SWAPS, "tips": substitutions.TIPS}


def ingredient_text(text):
    """שורה אחת של טקסט רגיל, עם שתי אותיות לפחות"""
    text = " ".join("".join(c if c.isprintable() else " " for c in text).split())
    if len(re.findall(r"[^\W\d_]", text)) < 2:
        raise ValueError("Not an ingredient")
    return text


class SubstitutionRequest(BaseModel):
    cocktail: str = Field(max_length=120)
    version: Literal["original", "everyday"] = "original"
    ingredient: int = Field(ge=0, le=100)  # המקום ברשימת המצרכים של המתכון
    have: Annotated[str, Field(max_length=60), AfterValidator(ingredient_text)]


@app.post("/api/substitution-check")
def substitution_check_endpoint(data: SubstitutionRequest):
    """"יש לי X": ה-AI עונה אם זה מתאים, למה, ואיך לאזן. מהגולש מגיע רק שם המצרך, והמתכון מהקטלוג"""
    drink = catalog.recipe(data.cocktail, data.version)
    if drink is None or data.ingredient >= len(drink["ingredients"]):
        raise HTTPException(404, "No such ingredient.")
    item = drink["ingredients"][data.ingredient]
    known = [f"{name} ({how})" for name, how in substitutions.swaps_for(item, drink["alcohol_free"])]
    spend_ai_budget()
    try:
        return logic.check_substitution(drink, item, data.have, known)
    except logic.BartenderUnavailable as error:
        raise no_ai_answer(error) from None


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
