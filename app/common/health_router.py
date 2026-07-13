import asyncio

from fastapi import APIRouter
from kombu import Connection
from pydantic import BaseModel
from sqlalchemy import text

from app.infrastructure.database import engine
from app.infrastructure.minio_client import get_s3_client
from app.infrastructure.redis_client import get_redis
from app.infrastructure.settings import get_settings

router = APIRouter(tags=["health"])


class LivenessOut(BaseModel):
    status: str


class ReadinessOut(BaseModel):
    status: str
    checks: dict[str, bool]


@router.get("/health/live", response_model=LivenessOut, summary="Liveness probe")
async def liveness():
    return {"status": "ok"}


async def _check_database() -> bool:
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


async def _check_redis() -> bool:
    try:
        return bool(await get_redis().ping())
    except Exception:
        return False


def _check_broker_sync() -> bool:
    settings = get_settings()
    try:
        with Connection(settings.celery_broker_url) as conn:
            conn.ensure_connection(max_retries=1, timeout=2)
        return True
    except Exception:
        return False


def _check_storage_sync() -> bool:
    try:
        get_s3_client().list_buckets()
        return True
    except Exception:
        return False


@router.get("/health/ready", response_model=ReadinessOut, summary="Readiness probe (checks DB/Redis/broker/storage)")
async def readiness():
    database_ok, redis_ok, broker_ok, storage_ok = await asyncio.gather(
        _check_database(),
        _check_redis(),
        asyncio.to_thread(_check_broker_sync),
        asyncio.to_thread(_check_storage_sync),
    )
    checks = {"database": database_ok, "redis": redis_ok, "broker": broker_ok, "storage": storage_ok}
    all_ok = all(checks.values())
    return {"status": "ok" if all_ok else "degraded", "checks": checks}
