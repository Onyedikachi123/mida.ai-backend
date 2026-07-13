from functools import lru_cache

import boto3
from botocore.client import BaseClient, Config

from app.infrastructure.settings import get_settings


@lru_cache
def get_s3_client() -> BaseClient:
    """Client for server-side object operations (put/get/list) — uses the
    Docker-network-internal endpoint, reachable from the api/worker containers."""
    settings = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=settings.minio_endpoint,
        aws_access_key_id=settings.minio_access_key,
        aws_secret_access_key=settings.minio_secret_key,
        config=Config(signature_version="s3v4"),
        region_name="us-east-1",
    )


@lru_cache
def get_s3_presign_client() -> BaseClient:
    """Client used only to sign URLs handed back to callers outside the
    compose network (browser, frontend dev server). `generate_presigned_url`
    signs locally without connecting, so this client can point at a public
    endpoint even though it's never used to actually reach MinIO directly."""
    settings = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=settings.minio_public_endpoint,
        aws_access_key_id=settings.minio_access_key,
        aws_secret_access_key=settings.minio_secret_key,
        config=Config(signature_version="s3v4"),
        region_name="us-east-1",
    )


def ensure_bucket() -> None:
    settings = get_settings()
    client = get_s3_client()
    existing = {b["Name"] for b in client.list_buckets().get("Buckets", [])}
    if settings.minio_bucket not in existing:
        client.create_bucket(Bucket=settings.minio_bucket)


def object_key(*parts: str) -> str:
    return "/".join(part.strip("/") for part in parts if part)
