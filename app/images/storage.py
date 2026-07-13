import asyncio

from app.infrastructure.minio_client import ensure_bucket, get_s3_client, get_s3_presign_client
from app.infrastructure.settings import get_settings


def _put_object_sync(key: str, data: bytes, content_type: str) -> None:
    settings = get_settings()
    ensure_bucket()
    get_s3_client().put_object(Bucket=settings.minio_bucket, Key=key, Body=data, ContentType=content_type)


async def put_object(key: str, data: bytes, content_type: str) -> None:
    await asyncio.to_thread(_put_object_sync, key, data, content_type)


def _presigned_get_url_sync(key: str, expires_in: int) -> str:
    settings = get_settings()
    return get_s3_presign_client().generate_presigned_url(
        "get_object", Params={"Bucket": settings.minio_bucket, "Key": key}, ExpiresIn=expires_in
    )


async def presigned_get_url(key: str, expires_in: int = 3600) -> str:
    return await asyncio.to_thread(_presigned_get_url_sync, key, expires_in)


def _get_object_sync(key: str) -> bytes:
    settings = get_settings()
    obj = get_s3_client().get_object(Bucket=settings.minio_bucket, Key=key)
    return obj["Body"].read()


async def get_object(key: str) -> bytes:
    return await asyncio.to_thread(_get_object_sync, key)
