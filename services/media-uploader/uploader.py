import os
import sys
import time
from typing import Any

import boto3
import httpx
from botocore.client import Config

S3_ENDPOINT = os.environ.get("S3_ENDPOINT", "http://seaweedfs:8333")
S3_ACCESS_KEY = os.environ.get("S3_ACCESS_KEY", "bespilotki")
S3_SECRET_KEY = os.environ.get("S3_SECRET_KEY", "bespilotki")
BUCKET = os.environ.get("MEDIA_BUCKET_RECORDINGS", "media-recordings")
APP_URL = os.environ.get("APP_INTERNAL_URL", "http://app:8000")
SECRET = os.environ.get("MEDIA_INTERNAL_SECRET", "media-internal-secret")


# Борт из пути
def aircraft_from_path(mtx_path: str) -> str:
    return mtx_path.rstrip("/").split("/")[-1]


# Ключ объекта
def build_s3_key(segment_path: str, mtx_path: str) -> str:
    aircraft = aircraft_from_path(mtx_path)
    name = os.path.basename(segment_path)
    return f"{aircraft}/{name}"


# Клиент S3
def _s3() -> Any:
    return boto3.client(
        "s3",
        endpoint_url=S3_ENDPOINT,
        aws_access_key_id=S3_ACCESS_KEY,
        aws_secret_access_key=S3_SECRET_KEY,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


# Заливка сегмента
def upload_segment(segment_path: str, mtx_path: str) -> bool:
    aircraft = aircraft_from_path(mtx_path)
    key = build_s3_key(segment_path, mtx_path)
    size = os.path.getsize(segment_path)
    for attempt in range(1, 6):
        try:
            with open(segment_path, "rb") as fh:
                _s3().put_object(Bucket=BUCKET, Key=key, Body=fh, ContentType="video/mp4")
            payload = {
                "aircraft_id": aircraft,
                "org_id": os.environ.get("MEDIA_DEFAULT_ORG", "org-mchs"),
                "team_id": os.environ.get("MEDIA_DEFAULT_TEAM"),
                "bucket": BUCKET,
                "s3_key": key,
                "started_at": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()),
                "duration_s": int(os.environ.get("MTX_SEGMENT_DURATION", "30")),
                "size_bytes": size,
                "codec": "h264",
            }
            resp = httpx.post(
                f"{APP_URL}/internal/media/recordings",
                json=payload,
                headers={"X-Internal-Secret": SECRET},
                timeout=10.0,
            )
            resp.raise_for_status()
            return True
        except Exception as exc:  # noqa: BLE001
            print(f"[uploader] попытка {attempt} не удалась: {exc}", file=sys.stderr, flush=True)
            time.sleep(2 * attempt)
    return False


# Точка входа
def main() -> int:
    if len(sys.argv) < 3:
        print("usage: uploader.py <segment_path> <mtx_path>", file=sys.stderr)
        return 2
    ok = upload_segment(sys.argv[1], sys.argv[2])
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
