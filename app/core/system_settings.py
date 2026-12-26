from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import SystemConfig

HIDE_AUTH_PAGES_KEY = "hide_auth_pages"
REQUIRED_CONFIRMATIONS_KEY = "required_confirmations"
PAYMENT_TIMEOUT_MINUTES_KEY = "payment_timeout_minutes"
LANDING_HOME_KEY = "landing_home"


async def get_setting(db: AsyncSession, key: str, default: str | None = None) -> str | None:
    row = (await db.execute(select(SystemConfig).where(SystemConfig.key == key))).scalar_one_or_none()
    if row is None or row.value is None:
        return default
    return row.value


async def set_setting(db: AsyncSession, key: str, value: str) -> None:
    row = (await db.execute(select(SystemConfig).where(SystemConfig.key == key))).scalar_one_or_none()
    if row is None:
        db.add(SystemConfig(key=key, value=value))
    else:
        row.value = value
    await db.commit()


async def hide_auth_pages_enabled(db: AsyncSession) -> bool:
    # FORCE_AUTH_PAGES_VISIBLE is an explicit operator override used to keep
    # auth pages reachable (e.g. local/dev recovery). It must apply to both
    # page routes and auth API endpoints; otherwise pages render but submits
    # fail with 404 ("Not Found"), which breaks registration/login flows.
    from app.core.config import get_settings
    if get_settings().FORCE_AUTH_PAGES_VISIBLE:
        return False
    return (await get_setting(db, HIDE_AUTH_PAGES_KEY, "0")) == "1"


async def landing_home_enabled(db: AsyncSession) -> bool:
    return (await get_setting(db, LANDING_HOME_KEY, "1")) == "1"
