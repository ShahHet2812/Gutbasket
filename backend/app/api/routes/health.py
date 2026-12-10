from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import DbSession, Now, SettingsDep

router = APIRouter(tags=["general"])


@router.get("/health")
def health(db: DbSession, settings: SettingsDep, now: Now) -> dict:
    db.execute(text("SELECT 1"))
    return {"status": "ok", "env": settings.app_env, "database": "ok", "as_of": now}
