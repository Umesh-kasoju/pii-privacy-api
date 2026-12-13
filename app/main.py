from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.core.config import get_settings
from app.db.connection import database


@asynccontextmanager
async def lifespan(app: FastAPI):
    database.open()
    app.state.db_ready = True
    try:
        yield
    finally:
        database.close()


app = FastAPI(title="PII Detection and Privacy Preservation API", version="0.1.0", lifespan=lifespan)
app.include_router(router, prefix="/v1", tags=["PII analysis"])
static_dir = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(static_dir / "index.html")


@app.get("/health", tags=["operations"])
def health():
    try:
        with database.pool.connection() as connection:
            connection.execute("SELECT 1")
    except Exception as exc:
        raise HTTPException(status_code=503, detail="database unavailable") from exc
    settings = get_settings()
    return {"status": "ok", "database": "ready", "models_loaded": False,
            "configured_models": [settings.deberta_model_id, settings.roberta_model_id]}
