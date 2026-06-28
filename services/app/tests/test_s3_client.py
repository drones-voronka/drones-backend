from app.core import s3


# Presign содержит ключ и подпись
def test_presigned_get_url_contains_key() -> None:
    url = s3.presigned_get_url("media-recordings", "uav-1/2026-06-26/seg-1.mp4", ttl=120)
    assert "uav-1/2026-06-26/seg-1.mp4" in url
    assert "X-Amz-Expires=120" in url
    assert url.startswith("http")


# Presign подписан публичным хостом
def test_presigned_get_url_uses_public_endpoint() -> None:
    url = s3.presigned_get_url("media-recordings", "uav-1/seg-1.mp4", ttl=120)
    assert "localhost:18333" in url
