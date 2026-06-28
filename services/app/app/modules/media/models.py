from datetime import datetime

from sqlalchemy import DateTime, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class MediaRecording(Base):
    """ЗАПИСЬ ВИДЕО В АРХИВ"""

    __tablename__ = "media_recording"
    __table_args__ = (
        Index("ix_media_recording_aircraft", "aircraft_id", "started_at"),
        Index("ix_media_recording_team", "team_id", "started_at"),
        {"schema": "media"},
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    aircraft_id: Mapped[str] = mapped_column(String, nullable=False)
    org_id: Mapped[str] = mapped_column(String, nullable=False)
    team_id: Mapped[str | None] = mapped_column(String, nullable=True)
    bucket: Mapped[str] = mapped_column(String, nullable=False)
    s3_key: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_s: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    codec: Mapped[str] = mapped_column(String, nullable=False, default="h264")
    thumb_key: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MediaSnapshot(Base):
    """ФОТО-СНАПШОТ С БОРТА"""

    __tablename__ = "media_snapshot"
    __table_args__ = (
        Index("ix_media_snapshot_aircraft", "aircraft_id", "taken_at"),
        Index("ix_media_snapshot_team", "team_id", "taken_at"),
        {"schema": "media"},
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    aircraft_id: Mapped[str] = mapped_column(String, nullable=False)
    org_id: Mapped[str] = mapped_column(String, nullable=False)
    team_id: Mapped[str | None] = mapped_column(String, nullable=True)
    bucket: Mapped[str] = mapped_column(String, nullable=False)
    s3_key: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    taken_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    width: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    height: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    taken_by: Mapped[str | None] = mapped_column(String, nullable=True)


class MediaStream(Base):
    """РЕЕСТР ЖИВЫХ ПОТОКОВ"""

    __tablename__ = "media_stream"
    __table_args__ = ({"schema": "media"},)

    aircraft_id: Mapped[str] = mapped_column(String, primary_key=True)
    path: Mapped[str] = mapped_column(String, nullable=False)
    org_id: Mapped[str | None] = mapped_column(String, nullable=True)
    team_id: Mapped[str | None] = mapped_column(String, nullable=True)
    state: Mapped[str] = mapped_column(String, nullable=False, default="idle")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# Пример использования
# rec = MediaRecording(id="rec-ab12", aircraft_id="uav-1", org_id="org-mchs", team_id="team-1",
#                      bucket="media-recordings", s3_key="uav-1/2026-06-26/seg-1.mp4",
#                      started_at=datetime.now(), duration_s=30, size_bytes=1024, codec="h264")
