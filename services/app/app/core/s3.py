import asyncio
from typing import Any

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from app.core.config import settings


# Клиент S3
def _client(endpoint: str | None = None) -> Any:
    return boto3.client(
        "s3",
        endpoint_url=endpoint or settings.s3_endpoint,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


# Ссылка на скачивание
def presigned_get_url(bucket: str, key: str, ttl: int | None = None) -> str:
    expires = ttl if ttl is not None else settings.media_presign_ttl
    return _client(settings.s3_public_endpoint).generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": key},
        ExpiresIn=expires,
    )


# Загрузка объекта
async def put_bytes(bucket: str, key: str, data: bytes, content_type: str) -> None:
    def _put() -> None:
        _client().put_object(Bucket=bucket, Key=key, Body=data, ContentType=content_type)

    await asyncio.to_thread(_put)


# Наличие объекта
async def object_exists(bucket: str, key: str) -> bool:
    def _head() -> bool:
        try:
            _client().head_object(Bucket=bucket, Key=key)
            return True
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
                return False
            raise

    return await asyncio.to_thread(_head)
