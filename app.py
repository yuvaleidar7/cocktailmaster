# app.py
import os
from pathlib import Path
from typing import Annotated, Literal

from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from posthog import Posthog
from pydantic import BaseModel, Field

current_dir = Path(__file__).parent
load_dotenv(dotenv_path=current_dir / ".env")

import catalog  # noqa: E402
import logic  # noqa: E402

# בלי POSTHOG_API_KEY בקובץ .env האפליקציה עובדת כרגיל, רק בלי אנליטיקה
_posthog_key = os.getenv("POSTHOG_API_KEY")
posthog = Posthog(project_api_key=_posthog_key, host="https://eu.posthog.com") if _posthog_key else None

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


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


app.mount("/images", StaticFiles(directory=current_dir / "cocktail_images"), name="images")


@app.get("/")
async def serve_index():
    return FileResponse(current_dir / "index.html")


@app.get("/script.js")
async def serve_script():
    return FileResponse(current_dir / "script.js")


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
    ingredients: list[str] = Field(default=[], max_length=200)
    # רק הטעמים שהמשתמש קבע, 1-10 (strong: 0 = ללא אלכוהול)
    flavors: dict[Axis, Annotated[float, Field(ge=0, le=10)]] = {}
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=catalog.PAGE, ge=1, le=60)
    focus: Literal["balanced", "ingredients", "taste"] = "balanced"  # על מה לשים דגש בדירוג
    session_id: str = "anonymous_session"
    track: bool = False  # הלקוח מסמן כשהבחירה התייצבה, כדי לא לתעד כל תזוזה של מחוון


def track_search(data: SearchRequest, total: int, ready: int, client_ip: str):
    if posthog is None:
        return
    try:
        posthog.capture(
            distinct_id=data.session_id,
            event="cocktail_search" if total else "cocktail_search_failed",
            properties={
                "$ip": client_ip,  # לצורך מיקום גאוגרפי בפוסטהוג
                "ingredients": data.ingredients,
                "flavors": data.flavors,
                "focus": data.focus,
                "result_count": total,
                "ready_count": ready,
            },
        )
    except Exception as e:
        print(f"⚠️ Error logging to PostHog: {e}")


@app.get("/api/ingredients")
def ingredients_endpoint():
    return {"categories": catalog.ingredient_menu(), "cocktail_count": len(catalog.COCKTAILS)}


@app.post("/api/search")
def search_endpoint(data: SearchRequest, request: Request, background_tasks: BackgroundTasks):
    found = catalog.search(data.ingredients, data.flavors, data.offset, data.limit, data.focus)
    if data.track:
        background_tasks.add_task(track_search, data, found["total"], found["ready"], request.client.host)
    return found


@app.post("/chat")
def chat_endpoint(data: SearchRequest):
    """הערת ברמן קצרה מה-AI על ארבע ההמלצות המובילות"""
    found = catalog.search(data.ingredients, data.flavors, limit=4, focus=data.focus)
    if not found["results"]:
        raise HTTPException(status_code=404, detail="No matching recipes found.")
    return StreamingResponse(
        logic.stream_bartender_note(found["results"], data.flavors, data.focus), media_type="text/plain")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
