import uuid
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine

from app.infrastructure import model_registry  # noqa: F401  (registers all models)
from app.infrastructure.database import Base, get_db_session


@pytest_asyncio.fixture
async def db_engine(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("db") / f"{uuid.uuid4().hex}.sqlite3"
    async_url = f"sqlite+aiosqlite:///{db_path}"
    sync_url = f"sqlite:///{db_path}"

    engine = create_async_engine(async_url, future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Celery tasks use a synchronous engine (app.infrastructure.sync_database);
    # point that module at the same on-disk sqlite file so eagerly-executed
    # tasks in tests see the data the API just wrote.
    import app.infrastructure.sync_database as sync_db_module

    sync_engine = create_engine(sync_url, future=True)
    sync_db_module.sync_engine = sync_engine
    sync_db_module.SyncSessionLocal = sessionmaker(bind=sync_engine, expire_on_commit=False)

    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def session_factory(db_engine):
    return async_sessionmaker(bind=db_engine, expire_on_commit=False)


@pytest_asyncio.fixture
async def app_client(db_engine, session_factory, monkeypatch) -> AsyncIterator[AsyncClient]:
    from app.main import app

    async def _override_get_db_session():
        async with session_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db_session] = _override_get_db_session

    # Storage/broker are external infra the unit+endpoint suite doesn't spin
    # up; patch them to lightweight in-process fakes so domain logic (not
    # MinIO/RabbitMQ wiring) is what's under test here.
    async def _fake_put_object(key: str, data: bytes, content_type: str) -> None:
        return None

    async def _fake_presigned_get_url(key: str, expires_in: int = 3600) -> str:
        return f"https://storage.test/{key}"

    def _tiny_jpeg_bytes() -> bytes:
        import io

        from PIL import Image as PILImage

        buffer = io.BytesIO()
        PILImage.new("RGB", (4, 4), color=(120, 60, 30)).save(buffer, format="JPEG")
        return buffer.getvalue()

    def _fake_put_object_sync(key: str, data: bytes, content_type: str) -> None:
        return None

    def _fake_get_object_sync(key: str) -> bytes:
        return _tiny_jpeg_bytes()

    monkeypatch.setattr("app.images.storage.put_object", _fake_put_object)
    monkeypatch.setattr("app.images.storage.presigned_get_url", _fake_presigned_get_url)
    monkeypatch.setattr("app.images.services.put_object", _fake_put_object)
    monkeypatch.setattr("app.images.services.presigned_get_url", _fake_presigned_get_url)
    # exports.tasks runs inside an eager Celery task (plain sync code, no
    # event loop of its own) so it calls the private *_sync helpers directly
    # rather than the async wrappers above — patch those specifically.
    monkeypatch.setattr("app.exports.tasks._put_object_sync", _fake_put_object_sync)
    monkeypatch.setattr("app.exports.tasks._get_object_sync", _fake_get_object_sync)
    monkeypatch.setattr("app.exports.services.presigned_get_url", _fake_presigned_get_url)
    monkeypatch.setattr("app.galleries.services.presigned_get_url", _fake_presigned_get_url)

    def _fake_storage_usage_sync(prefix: str) -> tuple[int, int]:
        return 12_345, 3

    monkeypatch.setattr("app.admin.services._storage_usage_sync", _fake_storage_usage_sync)

    from app.infrastructure.celery_app import celery_app

    celery_app.conf.task_always_eager = True
    celery_app.conf.task_eager_propagates = True

    async def _fake_read_object(self, key: str) -> bytes:
        return b"not-a-real-image-just-test-bytes"

    monkeypatch.setattr("app.images.services.ImportService._read_object", _fake_read_object)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client

    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def registered_user(app_client: AsyncClient) -> dict:
    response = await app_client.post(
        "/api/v1/auth/register",
        json={
            "fullName": "Ada Lovelace",
            "studioName": "Ada Photography",
            "email": f"ada-{uuid.uuid4().hex[:8]}@example.com",
            "password": "supersecret123",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


@pytest.fixture
def auth_headers(registered_user: dict) -> dict:
    return {"Authorization": f"Bearer {registered_user['accessToken']}"}
