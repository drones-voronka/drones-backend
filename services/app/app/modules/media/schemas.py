from datetime import datetime

from pydantic import BaseModel, ConfigDict


class RecordingOut(BaseModel):
    """ЗАПИСЬ ВИДЕО НАРУЖУ"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    aircraft_id: str
    org_id: str
    team_id: str | None
    bucket: str
    s3_key: str
    started_at: datetime
    ended_at: datetime | None
    duration_s: int
    size_bytes: int
    codec: str
    thumb_key: str | None
    url: str | None = None


class SnapshotOut(BaseModel):
    """СНИМОК КАМЕРЫ НАРУЖУ"""

    model_config = ConfigDict(from_attributes=True)

    id: str
    aircraft_id: str
    org_id: str
    team_id: str | None
    bucket: str
    s3_key: str
    taken_at: datetime
    width: int
    height: int
    taken_by: str | None
    url: str | None = None


class StreamOut(BaseModel):
    """ЖИВОЙ ПОТОК НАРУЖУ"""

    model_config = ConfigDict(from_attributes=True)

    aircraft_id: str
    path: str
    state: str
    started_at: datetime | None
    last_seen_at: datetime


class LiveUrlsOut(BaseModel):
    """ССЫЛКИ ЖИВОГО ПОТОКА"""

    aircraft_id: str
    whep_url: str
    hls_url: str


class RecordingRegisterIn(BaseModel):
    """КОНТРАКТ РЕГИСТРАЦИИ ЗАПИСИ"""

    aircraft_id: str
    org_id: str
    team_id: str | None = None
    bucket: str
    s3_key: str
    started_at: datetime
    ended_at: datetime | None = None
    duration_s: int = 0
    size_bytes: int = 0
    codec: str = "h264"


class StreamStateIn(BaseModel):
    """КОНТРАКТ СОСТОЯНИЯ ПОТОКА"""

    aircraft_id: str
    path: str
    org_id: str | None = None
    team_id: str | None = None
    state: str


# Пример использования
# out = RecordingOut.model_validate(recording_row)
