from datetime import datetime

from app.modules.media.schemas import LiveUrlsOut, RecordingOut, RecordingRegisterIn


# RecordingOut читается из ORM-атрибутов
def test_recording_out_from_attributes() -> None:
    class _Row:
        id = "rec-1"
        aircraft_id = "uav-1"
        org_id = "org-mchs"
        team_id = "team-1"
        bucket = "media-recordings"
        s3_key = "uav-1/2026-06-26/seg-1.mp4"
        started_at = datetime(2026, 6, 26, 10, 0, 0)
        ended_at = None
        duration_s = 30
        size_bytes = 1024
        codec = "h264"
        thumb_key = None

    out = RecordingOut.model_validate(_Row())
    assert out.id == "rec-1" and out.url is None


# Контракт регистрации принимает обязательные поля
def test_recording_register_in() -> None:
    payload = RecordingRegisterIn(
        aircraft_id="uav-1", org_id="org-mchs", team_id="team-1",
        bucket="media-recordings", s3_key="uav-1/2026-06-26/seg-1.mp4",
        started_at=datetime(2026, 6, 26, 10, 0, 0), ended_at=None,
        duration_s=30, size_bytes=1024, codec="h264",
    )
    assert payload.s3_key.endswith(".mp4")


# Live-URL отдаёт оба протокола
def test_live_urls_out() -> None:
    urls = LiveUrlsOut(aircraft_id="uav-1", whep_url="http://h/whep", hls_url="http://h/hls")
    assert urls.whep_url and urls.hls_url
