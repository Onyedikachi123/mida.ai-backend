from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.infrastructure.settings import get_settings

settings = get_settings()

# Celery workers are synchronous processes; they get their own sync engine
# rather than sharing FastAPI's asyncio engine (asyncpg connections can't
# cross an event-loop boundary into a plain Celery worker thread).
sync_engine = create_engine(settings.database_url_sync, pool_pre_ping=True, future=True)
SyncSessionLocal = sessionmaker(bind=sync_engine, expire_on_commit=False, class_=Session)
