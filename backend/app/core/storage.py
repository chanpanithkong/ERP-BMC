"""Object storage abstraction (MinIO S3 with automatic local disk fallback)."""

import os
from pathlib import Path
from typing import Optional

from app.core.config import get_settings


def _local_root() -> Path:
    root = Path(os.getenv("LOCAL_UPLOAD_DIR", "./data/uploads"))
    root.mkdir(parents=True, exist_ok=True)
    return root


def _get_minio_client():
    try:
        from minio import Minio

        s = get_settings()
        return Minio(
            s.MINIO_ENDPOINT,
            access_key=s.MINIO_ACCESS_KEY,
            secret_key=s.MINIO_SECRET_KEY,
            secure=s.MINIO_SECURE,
        )
    except Exception:
        return None


def check_minio_health() -> dict:
    """Return MinIO connectivity and bucket status for /system/health."""
    s = get_settings()
    client = _get_minio_client()
    if client is None:
        return {"status": "local_fallback", "bucket": s.MINIO_BUCKET}
    try:
        exists = client.bucket_exists(s.MINIO_BUCKET)
        if not exists:
            client.make_bucket(s.MINIO_BUCKET)
        return {"status": "up", "endpoint": s.MINIO_ENDPOINT, "bucket": s.MINIO_BUCKET}
    except Exception as exc:
        return {"status": "local_fallback", "endpoint": s.MINIO_ENDPOINT, "detail": str(exc)[:120]}


def put_object_bytes(object_key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
    """Upload bytes to MinIO if available, else store safely in local persistent upload store."""
    import io

    s = get_settings()
    client = _get_minio_client()
    if client is not None:
        try:
            if not client.bucket_exists(s.MINIO_BUCKET):
                client.make_bucket(s.MINIO_BUCKET)
            client.put_object(s.MINIO_BUCKET, object_key, io.BytesIO(data), length=len(data), content_type=content_type)
            return f"minio://{s.MINIO_BUCKET}/{object_key}"
        except Exception:
            pass

    target = (_local_root() / object_key.lstrip("/")).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return f"file://{object_key}"


def get_presigned_download_url(object_key: str, expires_seconds: int = 900) -> Optional[str]:
    """Generate a 15-minute (default 900s) AWS SigV4 presigned download URL via MinIO."""
    from datetime import timedelta

    s = get_settings()
    client = _get_minio_client()
    if client is not None:
        try:
            return client.presigned_get_object(
                s.MINIO_BUCKET,
                object_key,
                expires=timedelta(seconds=expires_seconds),
            )
        except Exception:
            pass
    return None


def get_object_bytes(object_key: str) -> Optional[bytes]:
    """Retrieve stored object bytes from MinIO or local fallback."""
    s = get_settings()
    client = _get_minio_client()
    if client is not None:
        try:
            resp = client.get_object(s.MINIO_BUCKET, object_key)
            try:
                return resp.read()
            finally:
                resp.close()
                resp.release_conn()
        except Exception:
            pass

    target = (_local_root() / object_key.lstrip("/")).resolve()
    if target.is_file():
        return target.read_bytes()
    return None
