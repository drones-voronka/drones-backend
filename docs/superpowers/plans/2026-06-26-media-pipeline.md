# Медиа-пайплайн (видео/фото с дронов) — план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Принимать живое видео (RTSP→WebRTC/HLS) и складывать снапшоты/записи в S3 (SeaweedFS), с доступом, скоупленным орг→капитан→оператор.

**Architecture:** Готовый медиа-сервер MediaMTX принимает RTSP с бортов и раздаёт браузеру WebRTC/HLS, пишет сегменты на диск; sidecar-uploader заливает их в SeaweedFS (S3) и регистрирует метаданные через internal-эндпоинт; тонкий модуль `media` в монолите хранит метаданные, скоупит доступ и выдаёт presigned URL. Тяжёлые байты через `app` и RabbitMQ не идут.

**Tech Stack:** Python 3.11, FastAPI 0.115, SQLAlchemy 2.0 (async, asyncpg), Alembic, boto3 (S3), Prometheus client, MediaMTX, SeaweedFS, ffmpeg (симулятор/снапшоты), pytest + pytest-asyncio.

## Global Constraints

- Python `>=3.11`; зависимости пинятся точными версиями в `services/app/pyproject.toml` (см. существующие пины).
- Стиль (корневой `CLAUDE.md`): комментарий 1–3 слова над каждой функцией/методом (на русском); один UPPERCASE-докстринг 3–5 слов в каждом классе; пример использования в конце каждого класса/файла-модели; больше никаких комментариев.
- Схема-на-модуль + изоляция ролями Postgres: модуль `media` ходит ролью `media_role` только в схему `media`. Cross-schema FK запрещены — связь по `aircraft_id` (строка); `org_id`/`team_id` денормализуются при записи.
- Граница модуль↔модуль внутри монолита — Python-импорты (не gRPC/HTTP). Скоупинг — через `app.modules.org.deps.current_actor`.
- TDD: сначала падающий тест, затем минимальная реализация. Частые коммиты. DRY, YAGNI.
- Тесты, которым нужен Postgres, используют фикстуру `postgres_up` (коннект на `127.0.0.1:5433`); сетевые/инфра-тесты гейтятся фикстурой доступности и `pytest.skip`, если сервис не поднят.
- Все команды для `app` выполняются из `services/app` через `uv run`.

---

## Структура файлов

**Создаются:**
- `services/app/app/core/s3.py` — S3-клиент (presign, put, get_bytes) поверх boto3 к SeaweedFS.
- `services/app/app/modules/media/__init__.py`
- `services/app/app/modules/media/models.py` — `MediaRecording`, `MediaSnapshot`, `MediaStream`.
- `services/app/app/modules/media/schemas.py` — `RecordingOut`, `SnapshotOut`, `StreamOut`, `LiveUrlsOut`, `RecordingRegisterIn`, `StreamStateIn`.
- `services/app/app/modules/media/deps.py` — `require_internal` (shared-secret гейт).
- `services/app/app/modules/media/mediamtx.py` — клиент MediaMTX (снапшот, live-URL).
- `services/app/app/modules/media/service.py` — скоупинг, presign, регистрация записей/стримов, снапшот.
- `services/app/app/modules/media/router.py` — REST `/media/*` + `/internal/media/*`.
- `services/app/app/modules/media/CLAUDE.md` — бриф модуля.
- `services/app/alembic/versions/media/0001_init_media.py` — миграция трёх таблиц.
- `services/media-uploader/uploader.py` — sidecar: заливка сегмента + регистрация.
- `services/media-uploader/Dockerfile`, `services/media-uploader/pyproject.toml`.
- `infra/mediamtx/mediamtx.yml` — конфиг MediaMTX (запись + хуки).
- Тесты: `services/app/tests/test_media_*.py` (см. задачи).

**Изменяются:**
- `services/app/app/core/config.py` — S3/MediaMTX/internal-настройки.
- `services/app/app/core/db.py` — `MODULE_DB["media"]`, сид (если нужен — нет).
- `services/app/app/core/metrics.py` — media-метрики.
- `services/app/app/main.py` — include media router, tags.
- `services/app/alembic.ini` — секция `[media]`.
- `services/app/alembic/env.py` — импорт `app.modules.media.models`.
- `services/app/docker-entrypoint.sh` — добавить `media` в список модулей.
- `services/app/tests/test_migrations.py` — `media` в `MODULES`.
- `services/app/pyproject.toml` — `boto3`.
- `infra/postgres/init.sql` — схема `media` + роль `media_role` + гранты.
- `docker-compose.yml` — сервисы `seaweedfs`, `mediamtx`, `media-uploader`; том `seaweed_data`; env для `app`; env для `simulator`.
- `services/simulator/main.py` — RTSP-пуш на борт.
- `services/simulator/pyproject.toml` / `Dockerfile` — ffmpeg.
- `.env.example`, `docs/architecture.md`, `docs/runbook.md`, `docs/decisions.md`.

---

# Фаза 1 — Инфра: SeaweedFS + S3-клиент

### Task 1: SeaweedFS в compose + S3-клиент в core

**Files:**
- Modify: `docker-compose.yml` (сервис `seaweedfs`, том `seaweed_data`, env для `app`)
- Modify: `services/app/pyproject.toml` (добавить `boto3`)
- Modify: `services/app/app/core/config.py`
- Create: `services/app/app/core/s3.py`
- Test: `services/app/tests/test_s3_client.py`

**Interfaces:**
- Produces:
  - `app.core.config.settings.s3_endpoint: str`, `.s3_access_key: str`, `.s3_secret_key: str`, `.s3_region: str`, `.media_bucket_recordings: str`, `.media_bucket_snapshots: str`, `.media_presign_ttl: int`, `.media_internal_secret: str`, `.mediamtx_api_url: str`, `.mediamtx_whep_base: str`, `.mediamtx_hls_base: str`
  - `app.core.s3.presigned_get_url(bucket: str, key: str, ttl: int | None = None) -> str`
  - `async app.core.s3.put_bytes(bucket: str, key: str, data: bytes, content_type: str) -> None`
  - `async app.core.s3.object_exists(bucket: str, key: str) -> bool`

- [ ] **Step 1: Add boto3 dependency**

В `services/app/pyproject.toml` в список `dependencies` добавить строку (по алфавиту рядом с `asyncpg`):

```toml
    "boto3==1.35.99",
```

Затем установить:

Run: `cd services/app && uv sync`
Expected: lock обновлён, `boto3` установлен.

- [ ] **Step 2: Add S3/MediaMTX settings to config**

В `services/app/app/core/config.py`, в класс `Settings` перед строкой `license_enabled: bool = False` вставить:

```python
    s3_endpoint: str = "http://seaweedfs:8333"
    s3_access_key: str = "bespilotki"
    s3_secret_key: str = "bespilotki"
    s3_region: str = "us-east-1"
    media_bucket_recordings: str = "media-recordings"
    media_bucket_snapshots: str = "media-snapshots"
    media_presign_ttl: int = 300
    media_internal_secret: str = "media-internal-secret"
    mediamtx_api_url: str = "http://mediamtx:9997"
    mediamtx_whep_base: str = "http://localhost:18889"
    mediamtx_hls_base: str = "http://localhost:18888"
```

- [ ] **Step 3: Write the failing test for presign**

Create `services/app/tests/test_s3_client.py`:

```python
from app.core import s3


# Presign содержит ключ и подпись
def test_presigned_get_url_contains_key() -> None:
    url = s3.presigned_get_url("media-recordings", "uav-1/2026-06-26/seg-1.mp4", ttl=120)
    assert "uav-1/2026-06-26/seg-1.mp4" in url
    assert "X-Amz-Expires=120" in url
    assert url.startswith("http")
```

- [ ] **Step 4: Run test to verify it fails**

Run: `cd services/app && uv run pytest tests/test_s3_client.py -v`
Expected: FAIL — `ModuleNotFoundError: app.core.s3`.

- [ ] **Step 5: Implement core/s3.py**

Create `services/app/app/core/s3.py`:

```python
import asyncio

import boto3
from botocore.client import Config

from app.core.config import settings


# Клиент S3
def _client():
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


# Ссылка на скачивание
def presigned_get_url(bucket: str, key: str, ttl: int | None = None) -> str:
    expires = ttl if ttl is not None else settings.media_presign_ttl
    return _client().generate_presigned_url(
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
        except Exception:
            return False

    return await asyncio.to_thread(_head)
```

- [ ] **Step 6: Run test to verify it passes**

Run: `cd services/app && uv run pytest tests/test_s3_client.py -v`
Expected: PASS (presign — чистая криптоподпись, сеть не нужна).

- [ ] **Step 7: Add SeaweedFS to docker-compose**

В `docker-compose.yml` в блок `volumes:` добавить строку:

```yaml
  seaweed_data:
```

В блок `services:` (рядом с остальными хранилищами) добавить:

```yaml
  # S3-совместимый архив медиа (записи/снапшоты)
  seaweedfs:
    <<: *common
    image: chrislusf/seaweedfs:3.71
    container_name: seaweedfs
    command: "server -dir=/data -s3 -s3.config=/etc/seaweed/s3.json -ip.bind=0.0.0.0"
    environment:
      AWS_ACCESS_KEY_ID: ${S3_ACCESS_KEY:-bespilotki}
      AWS_SECRET_ACCESS_KEY: ${S3_SECRET_KEY:-bespilotki}
    volumes:
      - seaweed_data:/data
      - ./infra/seaweedfs/s3.json:/etc/seaweed/s3.json:ro
    ports:
      - "18333:8333"         # S3 API (debug-доступ с хоста)
```

В сервис `app` в блок `environment:` добавить:

```yaml
      S3_ENDPOINT: http://seaweedfs:8333
      S3_ACCESS_KEY: ${S3_ACCESS_KEY:-bespilotki}
      S3_SECRET_KEY: ${S3_SECRET_KEY:-bespilotki}
      MEDIA_BUCKET_RECORDINGS: media-recordings
      MEDIA_BUCKET_SNAPSHOTS: media-snapshots
      MEDIA_INTERNAL_SECRET: ${MEDIA_INTERNAL_SECRET:-media-internal-secret}
      MEDIAMTX_API_URL: http://mediamtx:9997
      MEDIAMTX_WHEP_BASE: ${MEDIAMTX_WHEP_BASE:-http://localhost:18889}
      MEDIAMTX_HLS_BASE: ${MEDIAMTX_HLS_BASE:-http://localhost:18888}
```

В `depends_on` сервиса `app` добавить:

```yaml
      seaweedfs:
        condition: service_started
```

- [ ] **Step 8: Create SeaweedFS S3 identities + bucket bootstrap config**

Create `infra/seaweedfs/s3.json`:

```json
{
  "identities": [
    {
      "name": "bespilotki",
      "credentials": [
        { "accessKey": "bespilotki", "secretKey": "bespilotki" }
      ],
      "actions": ["Admin", "Read", "Write", "List", "Tagging"]
    }
  ]
}
```

Бакеты создаются лениво при первом `put_object` (SeaweedFS S3 auto-create включён по умолчанию для admin-identity); явный bootstrap не нужен.

- [ ] **Step 9: Commit**

```bash
git add docker-compose.yml infra/seaweedfs/s3.json services/app/pyproject.toml services/app/uv.lock services/app/app/core/config.py services/app/app/core/s3.py services/app/tests/test_s3_client.py
git commit -m "feat(media): SeaweedFS в compose + S3-клиент в core"
```

---

# Фаза 2 — Модуль `media` (архив)

### Task 2: Схема, роль, регистрация модуля и миграция

**Files:**
- Modify: `infra/postgres/init.sql`
- Modify: `services/app/app/core/db.py:18-25` (словарь `MODULE_DB`)
- Modify: `services/app/alembic.ini` (после секции `[audit]`)
- Modify: `services/app/alembic/env.py` (импорт моделей)
- Modify: `services/app/docker-entrypoint.sh:4` (`modules=...`)
- Modify: `services/app/tests/test_migrations.py:6` (`MODULES`)
- Create: `services/app/app/modules/media/__init__.py` (пустой)
- Create: `services/app/app/modules/media/models.py`
- Create: `services/app/alembic/versions/media/0001_init_media.py`
- Test: переиспользуется `services/app/tests/test_migrations.py`

**Interfaces:**
- Produces:
  - `MODULE_DB["media"] == ("media_role", "media", "media")`
  - модели `MediaRecording`, `MediaSnapshot`, `MediaStream` в схеме `media`

- [ ] **Step 1: Add schema + role to init.sql**

В `infra/postgres/init.sql` в блок «Схемы» добавить:

```sql
CREATE SCHEMA IF NOT EXISTS media;
```

В `DO $$ ... END$$;` (роли) добавить перед `END$$;`:

```sql
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'media_role') THEN
    CREATE ROLE media_role        LOGIN PASSWORD 'media';
  END IF;
```

В конец файла (гранты) добавить:

```sql
-- media
GRANT USAGE, CREATE ON SCHEMA media TO media_role;
ALTER ROLE media_role SET search_path = media;
ALTER DEFAULT PRIVILEGES IN SCHEMA media GRANT ALL ON TABLES TO media_role;
```

- [ ] **Step 2: Apply schema/role to the running dev Postgres**

`init.sql` исполняется только на свежем томе. Для уже работающей dev-БД применить тот же блок вручную (порт хоста 5433, суперюзер `bespilotki`):

Run:
```bash
docker exec -i postgres psql -U bespilotki -d bespilotki <<'SQL'
CREATE SCHEMA IF NOT EXISTS media;
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='media_role') THEN
    CREATE ROLE media_role LOGIN PASSWORD 'media';
  END IF;
END$$;
GRANT USAGE, CREATE ON SCHEMA media TO media_role;
ALTER ROLE media_role SET search_path = media;
ALTER DEFAULT PRIVILEGES IN SCHEMA media GRANT ALL ON TABLES TO media_role;
SQL
```
Expected: `CREATE SCHEMA` / `GRANT` без ошибок.

- [ ] **Step 3: Register module in MODULE_DB**

В `services/app/app/core/db.py` в словарь `MODULE_DB` добавить строку после `"audit"`:

```python
    "media": ("media_role", "media", "media"),
```

- [ ] **Step 4: Add alembic section + env import + entrypoint + test list**

В `services/app/alembic.ini` после секции `[audit]` добавить:

```ini
[media]
version_locations = %(here)s/alembic/versions/media
```

В `services/app/alembic/env.py` после строки `import app.modules.audit.models  # noqa: F401` добавить:

```python
import app.modules.media.models  # noqa: F401
```

В `services/app/docker-entrypoint.sh` строку `modules="fleet routes commands catalog org"` заменить на:

```bash
modules="fleet routes commands catalog org audit media"
```

В `services/app/tests/test_migrations.py` строку `MODULES = [...]` заменить на:

```python
MODULES = ["fleet", "routes", "commands", "catalog", "org", "audit", "media"]
```

- [ ] **Step 5: Write models**

Create `services/app/app/modules/media/__init__.py` (пустой файл).

Create `services/app/app/modules/media/models.py`:

```python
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
```

- [ ] **Step 6: Create the migration**

Create `services/app/alembic/versions/media/0001_init_media.py`:

```python
"""init media tables

Revision ID: media_0001
Revises:
Create Date: 2026-06-26 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "media_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "media_recording",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("aircraft_id", sa.String(), nullable=False),
        sa.Column("org_id", sa.String(), nullable=False),
        sa.Column("team_id", sa.String(), nullable=True),
        sa.Column("bucket", sa.String(), nullable=False),
        sa.Column("s3_key", sa.String(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_s", sa.Integer(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("codec", sa.String(), nullable=False),
        sa.Column("thumb_key", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("s3_key"),
        schema="media",
    )
    op.create_index("ix_media_recording_aircraft", "media_recording", ["aircraft_id", "started_at"], schema="media")
    op.create_index("ix_media_recording_team", "media_recording", ["team_id", "started_at"], schema="media")
    op.create_table(
        "media_snapshot",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("aircraft_id", sa.String(), nullable=False),
        sa.Column("org_id", sa.String(), nullable=False),
        sa.Column("team_id", sa.String(), nullable=True),
        sa.Column("bucket", sa.String(), nullable=False),
        sa.Column("s3_key", sa.String(), nullable=False),
        sa.Column("taken_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("taken_by", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("s3_key"),
        schema="media",
    )
    op.create_index("ix_media_snapshot_aircraft", "media_snapshot", ["aircraft_id", "taken_at"], schema="media")
    op.create_index("ix_media_snapshot_team", "media_snapshot", ["team_id", "taken_at"], schema="media")
    op.create_table(
        "media_stream",
        sa.Column("aircraft_id", sa.String(), nullable=False),
        sa.Column("path", sa.String(), nullable=False),
        sa.Column("org_id", sa.String(), nullable=True),
        sa.Column("team_id", sa.String(), nullable=True),
        sa.Column("state", sa.String(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("aircraft_id"),
        schema="media",
    )


def downgrade() -> None:
    op.drop_table("media_stream", schema="media")
    op.drop_index("ix_media_snapshot_team", table_name="media_snapshot", schema="media")
    op.drop_index("ix_media_snapshot_aircraft", table_name="media_snapshot", schema="media")
    op.drop_table("media_snapshot", schema="media")
    op.drop_index("ix_media_recording_team", table_name="media_recording", schema="media")
    op.drop_index("ix_media_recording_aircraft", table_name="media_recording", schema="media")
    op.drop_table("media_recording", schema="media")
```

- [ ] **Step 7: Run the migration guard test**

Run: `cd services/app && uv run pytest tests/test_migrations.py -k media -v`
Expected: PASS (`test_migration_matches_model[media]` и `test_migration_round_trip[media]`). Если `postgres_up` пропускает — поднять postgres (`docker compose up -d postgres`) и повторить.

- [ ] **Step 8: Commit**

```bash
git add infra/postgres/init.sql services/app/app/core/db.py services/app/alembic.ini services/app/alembic/env.py services/app/docker-entrypoint.sh services/app/tests/test_migrations.py services/app/app/modules/media/__init__.py services/app/app/modules/media/models.py services/app/alembic/versions/media/0001_init_media.py
git commit -m "feat(media): схема/роль media, регистрация модуля + миграция media_0001"
```

---

### Task 3: Схемы выдачи (Pydantic)

**Files:**
- Create: `services/app/app/modules/media/schemas.py`
- Test: `services/app/tests/test_media_schemas.py`

**Interfaces:**
- Produces:
  - `RecordingOut`, `SnapshotOut`, `StreamOut` (все `from_attributes=True`), поле `url: str | None = None`
  - `LiveUrlsOut(aircraft_id: str, whep_url: str, hls_url: str)`
  - `RecordingRegisterIn(aircraft_id, org_id, team_id, bucket, s3_key, started_at, ended_at, duration_s, size_bytes, codec)`
  - `StreamStateIn(aircraft_id, path, org_id, team_id, state)`

- [ ] **Step 1: Write the failing test**

Create `services/app/tests/test_media_schemas.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/app && uv run pytest tests/test_media_schemas.py -v`
Expected: FAIL — `ModuleNotFoundError: app.modules.media.schemas`.

- [ ] **Step 3: Implement schemas**

Create `services/app/app/modules/media/schemas.py`:

```python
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
    """СНАПШОТ НАРУЖУ"""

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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd services/app && uv run pytest tests/test_media_schemas.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add services/app/app/modules/media/schemas.py services/app/tests/test_media_schemas.py
git commit -m "feat(media): схемы выдачи и контракты регистрации"
```

---

### Task 4: Сервис — скоупинг архива + presigned URL

**Files:**
- Create: `services/app/app/modules/media/service.py`
- Test: `services/app/tests/test_media_scope.py`

**Interfaces:**
- Consumes: `RecordingOut`, `SnapshotOut` (Task 3); `app.modules.org.deps.Actor`; `app.core.s3.presigned_get_url`
- Produces:
  - `async list_recordings(session, actor, *, aircraft_id=None, since=None, until=None, limit=100, offset=0) -> list[RecordingOut]`
  - `async get_recording(session, actor, recording_id) -> RecordingOut | None`
  - `async list_snapshots(session, actor, *, aircraft_id=None, limit=100, offset=0) -> list[SnapshotOut]`
  - внутренняя `_scope_filter(stmt, actor, model)` — общий фильтр орг/команды

Скоуп-правило (как в `audit`): `org` видит весь `org_id`; `captain`/`operator` без `team_id` → пусто; иначе фильтр `org_id == actor.org_id AND team_id == actor.team_id`. (У медиа `captain` и `operator` видят медиа своей команды — в отличие от audit, где капитан видит только операторов; медиа командное.)

- [ ] **Step 1: Write the failing test**

Create `services/app/tests/test_media_scope.py`:

```python
import pytest

from app.modules.media import service
from app.modules.org.deps import Actor


# Капитан без команды — пустой список без запроса к БД
async def test_list_recordings_no_team_returns_empty() -> None:
    class _BoomSession:
        async def execute(self, *_a, **_kw):
            raise AssertionError("execute не должен вызываться")

    result = await service.list_recordings(
        _BoomSession(),  # type: ignore[arg-type]
        Actor(role="operator", org_id="o", personnel_id="p", team_id=None),
    )
    assert result == []


# Орг видит весь контур, оператор — только свою команду
@pytest.mark.asyncio
async def test_list_recordings_scope(postgres_up) -> None:
    from datetime import datetime

    from app.core.db import _sessionmakers
    from app.modules.media.models import MediaRecording

    async with _sessionmakers["media"]() as session:
        session.add_all([
            MediaRecording(id="rec-a", aircraft_id="uav-1", org_id="org-sc", team_id="team-1",
                           bucket="media-recordings", s3_key="k/a.mp4", started_at=datetime(2026, 6, 26, 9),
                           duration_s=10, size_bytes=1, codec="h264"),
            MediaRecording(id="rec-b", aircraft_id="uav-2", org_id="org-sc", team_id="team-2",
                           bucket="media-recordings", s3_key="k/b.mp4", started_at=datetime(2026, 6, 26, 9),
                           duration_s=10, size_bytes=1, codec="h264"),
        ])
        await session.commit()

    async with _sessionmakers["media"]() as session:
        org_view = await service.list_recordings(session, Actor(role="org", org_id="org-sc"))
        op_view = await service.list_recordings(
            session, Actor(role="operator", org_id="org-sc", personnel_id="p", team_id="team-1")
        )

    org_ids = {r.id for r in org_view}
    op_ids = {r.id for r in op_view}
    assert {"rec-a", "rec-b"} <= org_ids
    assert op_ids == {"rec-a"}
    assert all(r.url and "a.mp4" in r.url for r in op_view)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/app && uv run pytest tests/test_media_scope.py -v`
Expected: FAIL — `ModuleNotFoundError: app.modules.media.service`.

- [ ] **Step 3: Implement service (archive part)**

Create `services/app/app/modules/media/service.py`:

```python
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.s3 import presigned_get_url
from app.modules.media.models import MediaRecording, MediaSnapshot
from app.modules.media.schemas import RecordingOut, SnapshotOut
from app.modules.org.deps import Actor


# Фильтр по скоупу
def _scope(stmt, actor: Actor, model):
    if actor.role == "org":
        return stmt.where(model.org_id == actor.org_id)
    return stmt.where(model.org_id == actor.org_id, model.team_id == actor.team_id)


# Список записей
async def list_recordings(
    session: AsyncSession,
    actor: Actor,
    *,
    aircraft_id: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[RecordingOut]:
    if actor.role != "org" and actor.team_id is None:
        return []
    stmt = _scope(select(MediaRecording), actor, MediaRecording)
    if aircraft_id is not None:
        stmt = stmt.where(MediaRecording.aircraft_id == aircraft_id)
    if since is not None:
        stmt = stmt.where(MediaRecording.started_at >= since)
    if until is not None:
        stmt = stmt.where(MediaRecording.started_at <= until)
    stmt = stmt.order_by(MediaRecording.started_at.desc()).limit(limit).offset(offset)
    rows = (await session.execute(stmt)).scalars().all()
    return [_with_url(RecordingOut.model_validate(r), r.bucket, r.s3_key) for r in rows]


# Запись по ID
async def get_recording(session: AsyncSession, actor: Actor, recording_id: str) -> RecordingOut | None:
    row = await session.get(MediaRecording, recording_id)
    if row is None:
        return None
    if actor.role != "org":
        if actor.team_id is None or row.org_id != actor.org_id or row.team_id != actor.team_id:
            return None
    elif row.org_id != actor.org_id:
        return None
    return _with_url(RecordingOut.model_validate(row), row.bucket, row.s3_key)


# Список снапшотов
async def list_snapshots(
    session: AsyncSession,
    actor: Actor,
    *,
    aircraft_id: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[SnapshotOut]:
    if actor.role != "org" and actor.team_id is None:
        return []
    stmt = _scope(select(MediaSnapshot), actor, MediaSnapshot)
    if aircraft_id is not None:
        stmt = stmt.where(MediaSnapshot.aircraft_id == aircraft_id)
    stmt = stmt.order_by(MediaSnapshot.taken_at.desc()).limit(limit).offset(offset)
    rows = (await session.execute(stmt)).scalars().all()
    return [_with_url(SnapshotOut.model_validate(r), r.bucket, r.s3_key) for r in rows]


# Подстановка ссылки
def _with_url(out, bucket: str, key: str):
    out.url = presigned_get_url(bucket, key)
    return out
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd services/app && uv run pytest tests/test_media_scope.py -v`
Expected: PASS (если `postgres_up` доступен; иначе scope-тест skip, short-circuit-тест PASS).

- [ ] **Step 5: Commit**

```bash
git add services/app/app/modules/media/service.py services/app/tests/test_media_scope.py
git commit -m "feat(media): скоупинг архива + presigned URL"
```

---

### Task 5: Метрики + роутер архива + wiring

**Files:**
- Modify: `services/app/app/core/metrics.py`
- Create: `services/app/app/modules/media/router.py`
- Modify: `services/app/app/main.py` (import + include + tags)
- Test: `services/app/tests/test_media_router.py`

**Interfaces:**
- Consumes: `service.list_recordings/get_recording/list_snapshots` (Task 4); `app.modules.org.deps.current_actor`
- Produces:
  - метрики `media_recordings_total`, `media_snapshots_total`, `media_active_streams`, `media_upload_failures_total`
  - `router` с `GET /media/recordings`, `GET /media/recordings/{recording_id}`, `GET /media/snapshots`

- [ ] **Step 1: Add metrics**

В конец `services/app/app/core/metrics.py` добавить:

```python
media_recordings_total = Counter(
    "media_recordings_total",
    "Записей видео зарегистрировано",
    ["aircraft"],
)
media_snapshots_total = Counter(
    "media_snapshots_total",
    "Снапшотов снято",
    ["aircraft"],
)
media_active_streams = Gauge(
    "media_active_streams",
    "Активных живых потоков",
)
media_upload_failures_total = Counter(
    "media_upload_failures_total",
    "Сбоев заливки медиа в S3",
)
```

- [ ] **Step 2: Write the failing test**

Create `services/app/tests/test_media_router.py`:

```python
import pytest


# Без ключа доступа — 401/403
@pytest.mark.asyncio
async def test_recordings_requires_key(client) -> None:
    resp = await client.get("/media/recordings")
    assert resp.status_code in (401, 422)


# Неизвестный ключ — 401
@pytest.mark.asyncio
async def test_recordings_unknown_key(client, postgres_up) -> None:
    resp = await client.get("/media/recordings", headers={"X-Access-Key": "nope"})
    assert resp.status_code == 401


# Несуществующая запись — 404
@pytest.mark.asyncio
async def test_recording_not_found(client, postgres_up) -> None:
    resp = await client.get(
        "/media/recordings/missing", headers={"X-Access-Key": "demo-key-mchs"}
    )
    assert resp.status_code in (404, 401)
```

- [ ] **Step 3: Run test to verify it fails**

Run: `cd services/app && uv run pytest tests/test_media_router.py -v`
Expected: FAIL — роутер не подключён, `404` на `/media/recordings` (или ImportError).

- [ ] **Step 4: Implement router**

Create `services/app/app/modules/media/router.py`:

```python
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import session_dependency
from app.modules.media import service
from app.modules.media.schemas import RecordingOut, SnapshotOut
from app.modules.org.deps import Actor, current_actor

router = APIRouter(prefix="/media", tags=["media"])
get_session = session_dependency("media")


# Список записей
@router.get("/recordings", response_model=list[RecordingOut], summary="Записи видео")
async def list_recordings(
    aircraft_id: str | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    actor: Actor = Depends(current_actor),
    session: AsyncSession = Depends(get_session),
):
    return await service.list_recordings(
        session, actor, aircraft_id=aircraft_id, since=since, until=until, limit=limit, offset=offset
    )


# Запись по ID
@router.get("/recordings/{recording_id}", response_model=RecordingOut, summary="Запись по ID")
async def get_recording(
    recording_id: str,
    actor: Actor = Depends(current_actor),
    session: AsyncSession = Depends(get_session),
):
    rec = await service.get_recording(session, actor, recording_id)
    if rec is None:
        raise HTTPException(404, "Запись не найдена")
    return rec


# Список снапшотов
@router.get("/snapshots", response_model=list[SnapshotOut], summary="Снапшоты")
async def list_snapshots(
    aircraft_id: str | None = None,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    actor: Actor = Depends(current_actor),
    session: AsyncSession = Depends(get_session),
):
    return await service.list_snapshots(session, actor, aircraft_id=aircraft_id, limit=limit, offset=offset)
```

- [ ] **Step 5: Wire router into main.py**

В `services/app/app/main.py` добавить импорт рядом с другими роутерами:

```python
from app.modules.media.router import router as media_router
```

В `tags_metadata` добавить элемент:

```python
    {"name": "media", "description": "Видео/фото с бортов: живой просмотр и архив в S3."},
```

После `app.include_router(audit_router)` добавить:

```python
app.include_router(media_router)
```

- [ ] **Step 6: Run test to verify it passes**

Run: `cd services/app && uv run pytest tests/test_media_router.py -v`
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add services/app/app/core/metrics.py services/app/app/modules/media/router.py services/app/app/main.py services/app/tests/test_media_router.py
git commit -m "feat(media): метрики + роутер архива + wiring в app"
```

---

### Task 6: Internal-регистрация записи (shared-secret, идемпотентность)

**Files:**
- Create: `services/app/app/modules/media/deps.py`
- Modify: `services/app/app/modules/media/service.py` (добавить `register_recording`)
- Modify: `services/app/app/modules/media/router.py` (добавить `POST /internal/media/recordings`)
- Test: `services/app/tests/test_media_internal.py`

**Interfaces:**
- Consumes: `RecordingRegisterIn` (Task 3); `settings.media_internal_secret`; `media_recordings_total`
- Produces:
  - `require_internal(x_internal_secret: str = Header(...)) -> None` — 401 при несовпадении
  - `async register_recording(session, payload: RecordingRegisterIn) -> RecordingOut` — upsert по `s3_key` (идемпотентно)
  - endpoint `POST /internal/media/recordings`

- [ ] **Step 1: Write the failing test**

Create `services/app/tests/test_media_internal.py`:

```python
import pytest

_PAYLOAD = {
    "aircraft_id": "uav-int", "org_id": "org-mchs", "team_id": "team-1",
    "bucket": "media-recordings", "s3_key": "uav-int/2026-06-26/seg-1.mp4",
    "started_at": "2026-06-26T10:00:00+00:00", "ended_at": "2026-06-26T10:00:30+00:00",
    "duration_s": 30, "size_bytes": 2048, "codec": "h264",
}


# Без секрета — 401
@pytest.mark.asyncio
async def test_register_requires_secret(client) -> None:
    resp = await client.post("/internal/media/recordings", json=_PAYLOAD)
    assert resp.status_code in (401, 422)


# Неверный секрет — 401
@pytest.mark.asyncio
async def test_register_bad_secret(client) -> None:
    resp = await client.post(
        "/internal/media/recordings", json=_PAYLOAD, headers={"X-Internal-Secret": "wrong"}
    )
    assert resp.status_code == 401


# Идемпотентность по s3_key
@pytest.mark.asyncio
async def test_register_idempotent(client, postgres_up) -> None:
    h = {"X-Internal-Secret": "media-internal-secret"}
    r1 = await client.post("/internal/media/recordings", json=_PAYLOAD, headers=h)
    r2 = await client.post("/internal/media/recordings", json=_PAYLOAD, headers=h)
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["id"] == r2.json()["id"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/app && uv run pytest tests/test_media_internal.py -v`
Expected: FAIL — эндпоинт не существует (404).

- [ ] **Step 3: Implement deps (internal gate)**

Create `services/app/app/modules/media/deps.py`:

```python
from fastapi import Header, HTTPException

from app.core.config import settings


# Гейт внутренней службы
def require_internal(x_internal_secret: str = Header(..., alias="X-Internal-Secret")) -> None:
    if x_internal_secret != settings.media_internal_secret:
        raise HTTPException(401, "неверный внутренний секрет")


# Пример использования
# _ = Depends(require_internal)
```

- [ ] **Step 4: Implement register_recording in service**

В `services/app/app/modules/media/service.py` добавить импорты вверху:

```python
import uuid

from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.core.metrics import media_recordings_total
from app.modules.media.schemas import RecordingOut, RecordingRegisterIn, SnapshotOut
```

(заменив существующую строку импорта схем на расширенную). В конец файла добавить:

```python
# Регистрация записи
async def register_recording(session: AsyncSession, payload: RecordingRegisterIn) -> RecordingOut:
    values = payload.model_dump()
    values["id"] = f"rec-{uuid.uuid4().hex[:8]}"
    stmt = (
        pg_insert(MediaRecording)
        .values(**values)
        .on_conflict_do_update(
            index_elements=[MediaRecording.s3_key],
            set_={"ended_at": payload.ended_at, "duration_s": payload.duration_s, "size_bytes": payload.size_bytes},
        )
        .returning(MediaRecording)
    )
    row = (await session.execute(stmt)).scalar_one()
    await session.commit()
    media_recordings_total.labels(aircraft=payload.aircraft_id).inc()
    return _with_url(RecordingOut.model_validate(row), row.bucket, row.s3_key)
```

- [ ] **Step 5: Implement internal endpoint in router**

В `services/app/app/modules/media/router.py` добавить импорты:

```python
from app.modules.media.deps import require_internal
from app.modules.media.schemas import RecordingOut, RecordingRegisterIn, SnapshotOut
```

(заменив строку импорта схем). И добавить отдельный internal-роутер в конец файла:

```python
internal_router = APIRouter(prefix="/internal/media", tags=["media"], include_in_schema=False)


# Регистрация залитой записи
@internal_router.post("/recordings", response_model=RecordingOut, dependencies=[Depends(require_internal)])
async def register_recording(
    payload: RecordingRegisterIn,
    session: AsyncSession = Depends(get_session),
):
    return await service.register_recording(session, payload)
```

В `services/app/app/main.py` добавить импорт и include:

```python
from app.modules.media.router import internal_router as media_internal_router
```

```python
app.include_router(media_internal_router)
```

- [ ] **Step 6: Run test to verify it passes**

Run: `cd services/app && uv run pytest tests/test_media_internal.py -v`
Expected: PASS (idempotent-тест требует `postgres_up`).

- [ ] **Step 7: Commit**

```bash
git add services/app/app/modules/media/deps.py services/app/app/modules/media/service.py services/app/app/modules/media/router.py services/app/app/main.py services/app/tests/test_media_internal.py
git commit -m "feat(media): internal-регистрация записи (shared-secret, идемпотентность)"
```

---

### Task 7: Снапшот по запросу оператора

**Files:**
- Create: `services/app/app/modules/media/mediamtx.py`
- Modify: `services/app/app/modules/media/service.py` (добавить `take_snapshot`)
- Modify: `services/app/app/modules/media/router.py` (добавить `POST /media/snapshot/{aircraft_id}`)
- Test: `services/app/tests/test_media_snapshot.py`

**Interfaces:**
- Consumes: `SnapshotOut` (Task 3); `app.core.s3.put_bytes`; `media_snapshots_total`
- Produces:
  - `async mediamtx.snapshot_jpeg(aircraft_id: str) -> bytes | None` — JPEG-кадр или `None` если борт оффлайн
  - `async mediamtx.live_urls(aircraft_id: str) -> tuple[str, str]` — `(whep_url, hls_url)` (используется в Task 11)
  - `async service.take_snapshot(session, actor, aircraft_id) -> SnapshotOut` — снимок→S3→метаданные→presigned; `None` если кадра нет
  - endpoint `POST /media/snapshot/{aircraft_id}` (409 при оффлайне)

- [ ] **Step 1: Write the failing test**

Create `services/app/tests/test_media_snapshot.py`:

```python
import pytest

from app.modules.media import service
from app.modules.org.deps import Actor

_ACTOR = Actor(role="operator", org_id="org-mchs", personnel_id="per-1", team_id="team-1", actor_name="Опер")


# Борт оффлайн — снапшота нет
@pytest.mark.asyncio
async def test_take_snapshot_offline(monkeypatch, postgres_up) -> None:
    async def _none(_aircraft):
        return None

    monkeypatch.setattr(service.mediamtx, "snapshot_jpeg", _none)
    result = await service.take_snapshot(_session_factory(), _ACTOR, "uav-off")
    assert result is None


# Снапшот сохраняется и отдаёт ссылку
@pytest.mark.asyncio
async def test_take_snapshot_ok(monkeypatch, postgres_up) -> None:
    async def _jpeg(_aircraft):
        return b"\xff\xd8\xff\xe0jpegbytes"

    async def _put(_bucket, _key, _data, _ct):
        return None

    monkeypatch.setattr(service.mediamtx, "snapshot_jpeg", _jpeg)
    monkeypatch.setattr(service, "put_bytes", _put)
    out = await service.take_snapshot(_session_factory(), _ACTOR, "uav-1")
    assert out is not None and out.aircraft_id == "uav-1" and out.url


# Сессия media для теста
def _session_factory():
    from app.core.db import _sessionmakers

    return _sessionmakers["media"]()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/app && uv run pytest tests/test_media_snapshot.py -v`
Expected: FAIL — `service.mediamtx` / `service.take_snapshot` отсутствуют.

- [ ] **Step 3: Implement mediamtx client**

Create `services/app/app/modules/media/mediamtx.py`:

```python
import httpx

from app.core.config import settings


# JPEG-кадр потока
async def snapshot_jpeg(aircraft_id: str) -> bytes | None:
    url = f"{settings.mediamtx_api_url}/v3/snapshot/get/live/{aircraft_id}"
    try:
        async with httpx.AsyncClient(timeout=5.0) as http:
            resp = await http.get(url)
        if resp.status_code != 200 or not resp.content:
            return None
        return resp.content
    except httpx.HTTPError:
        return None


# Ссылки живого потока
async def live_urls(aircraft_id: str) -> tuple[str, str]:
    whep = f"{settings.mediamtx_whep_base}/live/{aircraft_id}/whep"
    hls = f"{settings.mediamtx_hls_base}/live/{aircraft_id}/index.m3u8"
    return whep, hls
```

Примечание: точный путь снапшота зависит от версии MediaMTX; если в выбранной версии снапшот-API отсутствует, заменить тело `snapshot_jpeg` на вызов `ffmpeg -i rtsp://mediamtx:8554/live/{aircraft_id} -frames:v 1 -f image2 -` через `asyncio.create_subprocess_exec` и чтение stdout. Контракт функции (`bytes | None`) при этом не меняется — тесты остаются валидны.

- [ ] **Step 4: Implement take_snapshot in service**

В `services/app/app/modules/media/service.py` добавить импорты:

```python
from app.core.s3 import presigned_get_url, put_bytes
from app.core.metrics import media_recordings_total, media_snapshots_total
from app.modules.media import mediamtx
from app.modules.media.models import MediaRecording, MediaSnapshot
```

(заменив существующие строки импорта `presigned_get_url`, `media_recordings_total`, моделей на эти расширенные). В конец файла добавить:

```python
# Снимок кадра
async def take_snapshot(session: AsyncSession, actor: Actor, aircraft_id: str) -> SnapshotOut | None:
    frame = await mediamtx.snapshot_jpeg(aircraft_id)
    if frame is None:
        return None
    snap_id = f"snp-{uuid.uuid4().hex[:8]}"
    key = f"{aircraft_id}/{snap_id}.jpg"
    await put_bytes(settings.media_bucket_snapshots, key, frame, "image/jpeg")
    row = MediaSnapshot(
        id=snap_id,
        aircraft_id=aircraft_id,
        org_id=actor.org_id,
        team_id=actor.team_id,
        bucket=settings.media_bucket_snapshots,
        s3_key=key,
        width=0,
        height=0,
        taken_by=actor.personnel_id,
    )
    session.add(row)
    await session.commit()
    media_snapshots_total.labels(aircraft=aircraft_id).inc()
    return _with_url(SnapshotOut.model_validate(row), row.bucket, row.s3_key)
```

Добавить импорт настроек в начало файла, если его ещё нет:

```python
from app.core.config import settings
```

- [ ] **Step 5: Implement snapshot endpoint**

В `services/app/app/modules/media/router.py` добавить в основной `router`:

```python
# Снять снапшот
@router.post("/snapshot/{aircraft_id}", response_model=SnapshotOut, summary="Снять снапшот")
async def take_snapshot(
    aircraft_id: str,
    actor: Actor = Depends(current_actor),
    session: AsyncSession = Depends(get_session),
):
    snap = await service.take_snapshot(session, actor, aircraft_id)
    if snap is None:
        raise HTTPException(409, "поток борта недоступен")
    return snap
```

- [ ] **Step 6: Run test to verify it passes**

Run: `cd services/app && uv run pytest tests/test_media_snapshot.py -v`
Expected: PASS (требует `postgres_up`).

- [ ] **Step 7: Commit**

```bash
git add services/app/app/modules/media/mediamtx.py services/app/app/modules/media/service.py services/app/app/modules/media/router.py services/app/tests/test_media_snapshot.py
git commit -m "feat(media): снапшот по запросу оператора (mediamtx→S3→метаданные)"
```

---

# Фаза 3 — MediaMTX + uploader

### Task 8: MediaMTX в compose + конфиг

**Files:**
- Create: `infra/mediamtx/mediamtx.yml`
- Modify: `docker-compose.yml` (сервис `mediamtx`)
- Test: `services/app/tests/test_mediamtx_live_urls.py`

**Interfaces:**
- Consumes: `mediamtx.live_urls` (Task 7)
- Produces: запущенный `mediamtx` с RTSP/WHEP/HLS/записью; хук-скелет на запись и ready/notready

- [ ] **Step 1: Write the failing test (URL-формат)**

Create `services/app/tests/test_mediamtx_live_urls.py`:

```python
import pytest

from app.modules.media import mediamtx


# Live-URL формируются по aircraft_id
@pytest.mark.asyncio
async def test_live_urls_format() -> None:
    whep, hls = await mediamtx.live_urls("uav-1")
    assert whep.endswith("/live/uav-1/whep")
    assert hls.endswith("/live/uav-1/index.m3u8")
```

- [ ] **Step 2: Run test to verify it fails or passes**

Run: `cd services/app && uv run pytest tests/test_mediamtx_live_urls.py -v`
Expected: PASS, если Task 7 уже влит (`live_urls` существует). Если выполняется до Task 7 — FAIL (нет функции). Этот тест фиксирует контракт URL.

- [ ] **Step 3: Create MediaMTX config**

Create `infra/mediamtx/mediamtx.yml`:

```yaml
logLevel: info
api: yes
apiAddress: :9997

rtsp: yes
rtspAddress: :8554
webrtc: yes
webrtcAddress: :8889
hls: yes
hlsAddress: :8888
hlsVariant: lowLatency

record: yes
recordPath: /recordings/%path/%Y-%m-%d_%H-%M-%S-%f
recordFormat: fmp4
recordSegmentDuration: 30s

pathDefaults:
  runOnReady: >
    curl -s -X POST http://app:8000/internal/media/streams
    -H "X-Internal-Secret: $MEDIA_INTERNAL_SECRET"
    -H "Content-Type: application/json"
    -d "{\"aircraft_id\":\"$MTX_PATH\",\"path\":\"$MTX_PATH\",\"state\":\"active\"}"
  runOnNotReady: >
    curl -s -X POST http://app:8000/internal/media/streams
    -H "X-Internal-Secret: $MEDIA_INTERNAL_SECRET"
    -H "Content-Type: application/json"
    -d "{\"aircraft_id\":\"$MTX_PATH\",\"path\":\"$MTX_PATH\",\"state\":\"idle\"}"
  runOnRecordSegmentComplete: >
    /usr/local/bin/python /uploader/uploader.py "$MTX_SEGMENT_PATH" "$MTX_PATH"

paths:
  all_others:
```

Примечание: `$MTX_PATH` MediaMTX отдаёт как `live/uav-1`; нормализацию (`live/` → `aircraft_id`) делает uploader и эндпоинт стримов (берут последний сегмент пути). Точные имена переменных окружения хуков сверить с версией MediaMTX в Step 4 (`MTX_SEGMENT_PATH`/`MTX_PATH` — из mediamtx v1.x).

- [ ] **Step 4: Add MediaMTX to docker-compose**

В `docker-compose.yml` в `services:` добавить:

```yaml
  # Медиа-сервер: RTSP-вход → WebRTC/HLS, запись сегментов
  mediamtx:
    <<: *common
    image: bluenviron/mediamtx:1.11.3
    container_name: mediamtx
    environment:
      MEDIA_INTERNAL_SECRET: ${MEDIA_INTERNAL_SECRET:-media-internal-secret}
      S3_ENDPOINT: http://seaweedfs:8333
      S3_ACCESS_KEY: ${S3_ACCESS_KEY:-bespilotki}
      S3_SECRET_KEY: ${S3_SECRET_KEY:-bespilotki}
      MEDIA_BUCKET_RECORDINGS: media-recordings
      APP_INTERNAL_URL: http://app:8000
    volumes:
      - ./infra/mediamtx/mediamtx.yml:/mediamtx.yml:ro
      - ./services/media-uploader:/uploader:ro
      - seaweed_data:/recordings
    ports:
      - "8554:8554"          # RTSP-вход с бортов
      - "18889:8889"         # WebRTC/WHEP в браузер
      - "18888:8888"         # HLS в браузер
    depends_on:
      - app
      - seaweedfs
```

Примечание: для работы `runOnRecordSegmentComplete` нужен Python+boto3 внутри контейнера MediaMTX. На этапе Task 9 вынести uploader в отдельный sidecar-образ (`media-uploader`), а в MediaMTX оставить только публикацию события сегмента в файловую очередь/вызов uploader по сети. Решение по упаковке зафиксировать в Task 9.

- [ ] **Step 5: Commit**

```bash
git add infra/mediamtx/mediamtx.yml docker-compose.yml services/app/tests/test_mediamtx_live_urls.py
git commit -m "feat(media): MediaMTX в compose + конфиг записи/хуков"
```

---

### Task 9: media-uploader (заливка сегмента + регистрация)

**Files:**
- Create: `services/media-uploader/uploader.py`
- Create: `services/media-uploader/pyproject.toml`
- Create: `services/media-uploader/Dockerfile`
- Create: `services/media-uploader/tests/test_uploader.py`
- Create: `services/media-uploader/CLAUDE.md`
- Modify: `docker-compose.yml` (привязка uploader к MediaMTX — sidecar или общий образ)

**Interfaces:**
- Consumes: эндпоинт `POST /internal/media/recordings` (Task 6); бакет `media-recordings`
- Produces:
  - `build_s3_key(segment_path: str, aircraft_id: str) -> str`
  - `upload_segment(segment_path: str, mtx_path: str) -> bool` — заливка + POST регистрации; идемпотентно; ретраи

- [ ] **Step 1: Write the failing test**

Create `services/media-uploader/tests/test_uploader.py`:

```python
import uploader


# Ключ S3 строится из борта, даты и имени файла
def test_build_s3_key() -> None:
    key = uploader.build_s3_key("/recordings/live/uav-1/2026-06-26_10-00-00-000000.mp4", "live/uav-1")
    assert key.startswith("uav-1/")
    assert key.endswith("2026-06-26_10-00-00-000000.mp4")


# Нормализация пути MediaMTX → aircraft_id
def test_aircraft_from_path() -> None:
    assert uploader.aircraft_from_path("live/uav-7") == "uav-7"
    assert uploader.aircraft_from_path("uav-3") == "uav-3"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/media-uploader && python -m pytest tests/test_uploader.py -v`
Expected: FAIL — модуль `uploader` отсутствует.

- [ ] **Step 3: Implement uploader**

Create `services/media-uploader/uploader.py`:

```python
import os
import sys
import time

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
def _s3():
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
```

Примечание по `org_id`/`team_id`: на этапе хакатона борт→команда не известны uploader-у напрямую. Берём из env-дефолтов (`MEDIA_DEFAULT_ORG`/`MEDIA_DEFAULT_TEAM`). Боевой путь — резолв по `aircraft_id` через `app` (модуль `org` знает привязку дрона к команде); вынести в отдельную задачу после демо (вне скоупа этого плана).

- [ ] **Step 4: Create pyproject + Dockerfile + CLAUDE.md**

Create `services/media-uploader/pyproject.toml`:

```toml
[project]
name = "bespilotki-media-uploader"
version = "0.1.0"
description = "Sidecar: заливка записанных сегментов MediaMTX в SeaweedFS + регистрация в app"
requires-python = ">=3.11"
dependencies = [
    "boto3==1.35.99",
    "httpx==0.28.1",
]

[dependency-groups]
dev = [
    "pytest==8.3.4",
]

[tool.uv]
package = false
```

Create `services/media-uploader/Dockerfile`:

```dockerfile
FROM python:3.11-slim
WORKDIR /uploader
RUN pip install --no-cache-dir boto3==1.35.99 httpx==0.28.1
COPY uploader.py /uploader/uploader.py
ENTRYPOINT ["python", "/uploader/uploader.py"]
```

Create `services/media-uploader/CLAUDE.md`:

```markdown
# media-uploader — заливка записей в S3

Sidecar к MediaMTX. Вызывается хуком `runOnRecordSegmentComplete` с аргументами
`<segment_path> <mtx_path>`: заливает готовый fMP4-сегмент в SeaweedFS (бакет
`media-recordings`) и регистрирует метаданные через `POST /internal/media/recordings`
(shared-secret `MEDIA_INTERNAL_SECRET`). Идемпотентен по `s3_key`; ретраит с бэкоффом.

`org_id`/`team_id` пока берутся из env-дефолтов; боевой резолв борт→команда — позже.
```

- [ ] **Step 5: Wire uploader image into compose**

В `docker-compose.yml` сервису `mediamtx` собрать образ с uploader вместо чистого MediaMTX: заменить `image: bluenviron/mediamtx:1.11.3` на сборку из локального Dockerfile, который ставит python+boto3+httpx поверх MediaMTX. Create `infra/mediamtx/Dockerfile`:

```dockerfile
FROM bluenviron/mediamtx:1.11.3
RUN apk add --no-cache python3 py3-pip curl && \
    pip install --break-system-packages boto3==1.35.99 httpx==0.28.1
COPY services/media-uploader/uploader.py /usr/local/bin/uploader.py
```

В сервисе `mediamtx` заменить `image:` на:

```yaml
    build:
      context: .
      dockerfile: infra/mediamtx/Dockerfile
```

и в `runOnRecordSegmentComplete` (Task 8 config) путь сделать `python3 /usr/local/bin/uploader.py "$MTX_SEGMENT_PATH" "$MTX_PATH"`.

- [ ] **Step 6: Run test to verify it passes**

Run: `cd services/media-uploader && python -m pytest tests/test_uploader.py -v`
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add services/media-uploader infra/mediamtx/Dockerfile docker-compose.yml
git commit -m "feat(media): uploader сегментов в SeaweedFS + регистрация в app"
```

---

### Task 10: Реестр живых потоков (хуки ready/notready)

**Files:**
- Modify: `services/app/app/modules/media/service.py` (добавить `set_stream_state`, `list_streams`)
- Modify: `services/app/app/modules/media/schemas.py` (используется `StreamStateIn`, `StreamOut` — уже есть из Task 3)
- Modify: `services/app/app/modules/media/router.py` (добавить `POST /internal/media/streams`, `GET /media/live`)
- Modify: `services/app/app/core/metrics.py` (используется `media_active_streams` — уже есть)
- Test: `services/app/tests/test_media_streams.py`

**Interfaces:**
- Consumes: `StreamStateIn`, `StreamOut` (Task 3); `require_internal` (Task 6); `media_active_streams` (Task 5)
- Produces:
  - `async set_stream_state(session, payload: StreamStateIn) -> None` — upsert по `aircraft_id`; обновляет gauge активных
  - `async list_streams(session, actor) -> list[StreamOut]` — активные потоки в скоупе
  - endpoints `POST /internal/media/streams`, `GET /media/live`

- [ ] **Step 1: Write the failing test**

Create `services/app/tests/test_media_streams.py`:

```python
import pytest

from app.modules.media import service
from app.modules.media.schemas import StreamStateIn
from app.modules.org.deps import Actor


# Активный поток виден в скоупе команды
@pytest.mark.asyncio
async def test_stream_state_and_scope(postgres_up) -> None:
    from app.core.db import _sessionmakers

    async with _sessionmakers["media"]() as session:
        await service.set_stream_state(
            session,
            StreamStateIn(aircraft_id="uav-st", path="live/uav-st", org_id="org-st", team_id="team-1", state="active"),
        )

    async with _sessionmakers["media"]() as session:
        op_view = await service.list_streams(
            session, Actor(role="operator", org_id="org-st", personnel_id="p", team_id="team-1")
        )
        other = await service.list_streams(
            session, Actor(role="operator", org_id="org-st", personnel_id="p", team_id="team-2")
        )

    assert any(s.aircraft_id == "uav-st" and s.state == "active" for s in op_view)
    assert all(s.aircraft_id != "uav-st" for s in other)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/app && uv run pytest tests/test_media_streams.py -v`
Expected: FAIL — `set_stream_state`/`list_streams` отсутствуют.

- [ ] **Step 3: Implement service stream funcs**

В `services/app/app/modules/media/service.py` добавить импорты:

```python
from sqlalchemy import func as sa_func

from app.core.metrics import media_active_streams
from app.modules.media.models import MediaRecording, MediaSnapshot, MediaStream
from app.modules.media.schemas import (
    RecordingOut,
    RecordingRegisterIn,
    SnapshotOut,
    StreamOut,
    StreamStateIn,
)
```

(заменив прежние строки импорта моделей/схем/метрик на эти). Добавить в конец файла:

```python
# Состояние потока
async def set_stream_state(session: AsyncSession, payload: StreamStateIn) -> None:
    values = payload.model_dump()
    stmt = (
        pg_insert(MediaStream)
        .values(**values, last_seen_at=sa_func.now())
        .on_conflict_do_update(
            index_elements=[MediaStream.aircraft_id],
            set_={
                "path": payload.path,
                "org_id": payload.org_id,
                "team_id": payload.team_id,
                "state": payload.state,
                "last_seen_at": sa_func.now(),
            },
        )
    )
    await session.execute(stmt)
    await session.commit()
    count = (
        await session.execute(
            select(sa_func.count()).select_from(MediaStream).where(MediaStream.state == "active")
        )
    ).scalar_one()
    media_active_streams.set(count)


# Активные потоки
async def list_streams(session: AsyncSession, actor: Actor) -> list[StreamOut]:
    if actor.role != "org" and actor.team_id is None:
        return []
    stmt = select(MediaStream).where(MediaStream.state == "active")
    if actor.role == "org":
        stmt = stmt.where(MediaStream.org_id == actor.org_id)
    else:
        stmt = stmt.where(MediaStream.org_id == actor.org_id, MediaStream.team_id == actor.team_id)
    rows = (await session.execute(stmt)).scalars().all()
    return [StreamOut.model_validate(r) for r in rows]
```

- [ ] **Step 4: Implement endpoints**

В `services/app/app/modules/media/router.py` добавить в импорт схем `StreamOut, StreamStateIn`. В основной `router` добавить:

```python
# Активные потоки
@router.get("/live", response_model=list[StreamOut], summary="Активные потоки")
async def list_streams(
    actor: Actor = Depends(current_actor),
    session: AsyncSession = Depends(get_session),
):
    return await service.list_streams(session, actor)
```

В `internal_router` добавить:

```python
# Состояние потока от MediaMTX
@internal_router.post("/streams", status_code=204, dependencies=[Depends(require_internal)])
async def set_stream_state(
    payload: StreamStateIn,
    session: AsyncSession = Depends(get_session),
):
    await service.set_stream_state(session, payload)
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd services/app && uv run pytest tests/test_media_streams.py -v`
Expected: PASS (требует `postgres_up`).

- [ ] **Step 6: Commit**

```bash
git add services/app/app/modules/media/service.py services/app/app/modules/media/router.py services/app/tests/test_media_streams.py
git commit -m "feat(media): реестр живых потоков (хуки ready/notready) + GET /media/live"
```

---

# Фаза 4 — Лайв

### Task 11: Live-URL по борту (скоуп + проверка активности)

**Files:**
- Modify: `services/app/app/modules/media/service.py` (добавить `live_urls`)
- Modify: `services/app/app/modules/media/router.py` (добавить `GET /media/live/{aircraft_id}`)
- Test: `services/app/tests/test_media_live.py`

**Interfaces:**
- Consumes: `mediamtx.live_urls` (Task 7); `LiveUrlsOut` (Task 3); реестр `MediaStream` (Task 10)
- Produces:
  - `async service.live_urls(session, actor, aircraft_id) -> LiveUrlsOut | None` — `None` если борт вне скоупа или не активен
  - endpoint `GET /media/live/{aircraft_id}` (404 если недоступен)

- [ ] **Step 1: Write the failing test**

Create `services/app/tests/test_media_live.py`:

```python
import pytest

from app.modules.media import service
from app.modules.media.schemas import StreamStateIn
from app.modules.org.deps import Actor

_ACTOR = Actor(role="operator", org_id="org-lv", personnel_id="p", team_id="team-1", actor_name="Опер")


# Активный борт в скоупе — отдаёт URL
@pytest.mark.asyncio
async def test_live_urls_active(postgres_up) -> None:
    from app.core.db import _sessionmakers

    async with _sessionmakers["media"]() as session:
        await service.set_stream_state(
            session,
            StreamStateIn(aircraft_id="uav-lv", path="live/uav-lv", org_id="org-lv", team_id="team-1", state="active"),
        )
    async with _sessionmakers["media"]() as session:
        urls = await service.live_urls(session, _ACTOR, "uav-lv")
    assert urls is not None and urls.whep_url.endswith("/live/uav-lv/whep")


# Чужой борт — None
@pytest.mark.asyncio
async def test_live_urls_out_of_scope(postgres_up) -> None:
    from app.core.db import _sessionmakers

    async with _sessionmakers["media"]() as session:
        urls = await service.live_urls(session, _ACTOR, "uav-unknown")
    assert urls is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/app && uv run pytest tests/test_media_live.py -v`
Expected: FAIL — `service.live_urls` отсутствует.

- [ ] **Step 3: Implement service.live_urls**

В `services/app/app/modules/media/service.py` добавить в импорт схем `LiveUrlsOut`. Добавить в конец файла:

```python
# Ссылки живого потока
async def live_urls(session: AsyncSession, actor: Actor, aircraft_id: str) -> LiveUrlsOut | None:
    if actor.role != "org" and actor.team_id is None:
        return None
    row = await session.get(MediaStream, aircraft_id)
    if row is None or row.state != "active":
        return None
    if actor.role == "org":
        if row.org_id != actor.org_id:
            return None
    elif row.org_id != actor.org_id or row.team_id != actor.team_id:
        return None
    whep, hls = await mediamtx.live_urls(aircraft_id)
    return LiveUrlsOut(aircraft_id=aircraft_id, whep_url=whep, hls_url=hls)
```

- [ ] **Step 4: Implement endpoint**

В `services/app/app/modules/media/router.py` добавить в импорт схем `LiveUrlsOut`. В основной `router` добавить:

```python
# Ссылки живого потока борта
@router.get("/live/{aircraft_id}", response_model=LiveUrlsOut, summary="Живой поток борта")
async def live_for_aircraft(
    aircraft_id: str,
    actor: Actor = Depends(current_actor),
    session: AsyncSession = Depends(get_session),
):
    urls = await service.live_urls(session, actor, aircraft_id)
    if urls is None:
        raise HTTPException(404, "поток недоступен")
    return urls
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd services/app && uv run pytest tests/test_media_live.py -v`
Expected: PASS (требует `postgres_up`).

- [ ] **Step 6: Commit**

```bash
git add services/app/app/modules/media/service.py services/app/app/modules/media/router.py services/app/tests/test_media_live.py
git commit -m "feat(media): live-URL по борту (скоуп + проверка активности)"
```

---

### Task 12: Симулятор пушит RTSP

**Files:**
- Modify: `services/simulator/main.py`
- Modify: `services/simulator/pyproject.toml` (ничего нового в pip; ffmpeg ставится в Dockerfile)
- Modify: `services/simulator/Dockerfile` (установить ffmpeg)
- Modify: `docker-compose.yml` (env симулятора)
- Test: `services/simulator/tests/test_rtsp_cmd.py`

**Interfaces:**
- Produces: `build_rtsp_cmd(aircraft_id: str, rtsp_base: str, sample: str) -> list[str]` — команда ffmpeg для пуша; запуск через subprocess параллельно телеметрии

- [ ] **Step 1: Write the failing test**

Create `services/simulator/tests/test_rtsp_cmd.py`:

```python
import main


# Команда ffmpeg пушит на путь борта
def test_build_rtsp_cmd() -> None:
    cmd = main.build_rtsp_cmd("uav-1", "rtsp://mediamtx:8554", "/samples/clip.mp4")
    assert cmd[0] == "ffmpeg"
    assert "rtsp://mediamtx:8554/live/uav-1" in cmd
    assert "-stream_loop" in cmd
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd services/simulator && python -m pytest tests/test_rtsp_cmd.py -v`
Expected: FAIL — `build_rtsp_cmd` отсутствует.

- [ ] **Step 3: Implement RTSP push in simulator**

В `services/simulator/main.py` добавить в начало (после существующих импортов):

```python
import asyncio as _asyncio

RTSP_BASE = os.environ.get("RTSP_BASE", "")
RTSP_SAMPLE = os.environ.get("RTSP_SAMPLE", "/samples/clip.mp4")
```

Добавить функции:

```python
# Команда RTSP-пуша
def build_rtsp_cmd(aircraft_id: str, rtsp_base: str, sample: str) -> list[str]:
    return [
        "ffmpeg", "-re", "-stream_loop", "-1", "-i", sample,
        "-c", "copy", "-f", "rtsp", f"{rtsp_base}/live/{aircraft_id}",
    ]


# Поток камеры борта
async def push_rtsp(aircraft_id: str) -> None:
    if not RTSP_BASE:
        return
    while True:
        proc = await _asyncio.create_subprocess_exec(*build_rtsp_cmd(aircraft_id, RTSP_BASE, RTSP_SAMPLE))
        await proc.wait()
        await _asyncio.sleep(2)
```

В функции `main()` заменить финальный `gather` так, чтобы поднять и телеметрию, и RTSP:

```python
    tasks = [fly(track) for track in tracks]
    tasks += [push_rtsp(track.aircraft_id) for track in tracks]
    await asyncio.gather(*tasks)
```

- [ ] **Step 4: Add ffmpeg + sample to simulator image**

В `services/simulator/Dockerfile` добавить установку ffmpeg и сэмпла. Добавить строки (после базового образа, до запуска):

```dockerfile
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg ca-certificates && rm -rf /var/lib/apt/lists/*
RUN mkdir -p /samples && \
    ffmpeg -f lavfi -i testsrc=size=640x480:rate=15 -t 10 -pix_fmt yuv420p -c:v libx264 /samples/clip.mp4
```

(Если базовый образ симулятора — `python:3.11-slim` на Debian, команды выше валидны. Если Alpine — заменить на `apk add --no-cache ffmpeg`.)

- [ ] **Step 5: Add simulator env in compose**

В `docker-compose.yml` сервису `simulator` в `environment` добавить:

```yaml
      RTSP_BASE: rtsp://mediamtx:8554
      RTSP_SAMPLE: /samples/clip.mp4
```

и в `depends_on` добавить:

```yaml
      mediamtx:
        condition: service_started
```

- [ ] **Step 6: Run test to verify it passes**

Run: `cd services/simulator && python -m pytest tests/test_rtsp_cmd.py -v`
Expected: PASS.

- [ ] **Step 7: End-to-end smoke (manual)**

Run:
```bash
docker compose up -d --build seaweedfs mediamtx app media-uploader simulator
sleep 20
curl -s -H "X-Access-Key: demo-key-mchs" http://localhost:8000/media/live | head
```
Expected: после старта симулятора в списке появляются активные потоки `uav-*`; через ~30с в `media/recordings` появляются записи (проверить `curl -s -H "X-Access-Key: demo-key-mchs" "http://localhost:8000/media/recordings"`).

- [ ] **Step 8: Commit**

```bash
git add services/simulator/main.py services/simulator/Dockerfile docker-compose.yml services/simulator/tests/test_rtsp_cmd.py
git commit -m "feat(media): симулятор пушит RTSP в MediaMTX (камера борта)"
```

---

# Фаза 5 — Документация

### Task 13: Доки модуля и базы знаний

**Files:**
- Create: `services/app/app/modules/media/CLAUDE.md`
- Modify: `docs/architecture.md` (карта модулей + поток медиа + раздел)
- Modify: `docs/runbook.md` (порты, проверка медиа-пайплайна)
- Modify: `docs/decisions.md` (решение #11 — медиа-пайплайн)
- Modify: `.env.example` (новые переменные)

**Interfaces:** —

- [ ] **Step 1: Module CLAUDE.md**

Create `services/app/app/modules/media/CLAUDE.md`:

```markdown
# media — видео/фото с бортов

**Суть:** живой просмотр (RTSP→WebRTC/HLS через MediaMTX) и архив (снапшоты/записи в
SeaweedFS, S3). `app` хранит только метаданные и выдаёт presigned URL — байты через него
не идут.

**БД:** схема `media` / роль `media_role`. Таблицы `media_recording`, `media_snapshot`,
`media_stream`. Cross-schema FK нет; связь по `aircraft_id`; `org_id`/`team_id` денормализованы.

**Доступ:** скоуп орг→капитан→оператор через `app.modules.org.deps.current_actor`
(`X-Access-Key`). `org` видит весь контур; `captain`/`operator` — свою команду.

**API:** `GET /media/recordings`, `GET /media/recordings/{id}`, `GET /media/snapshots`,
`POST /media/snapshot/{aircraft_id}`, `GET /media/live`, `GET /media/live/{aircraft_id}`.
Internal (из docker-сети, shared-secret `X-Internal-Secret`): `POST /internal/media/recordings`,
`POST /internal/media/streams`.

**Внешние:** SeaweedFS (S3, `core/s3.py`), MediaMTX (`media/mediamtx.py`), uploader-sidecar.

**Метрики:** `media_recordings_total`, `media_snapshots_total`, `media_active_streams`,
`media_upload_failures_total`.
```

- [ ] **Step 2: architecture.md**

В `docs/architecture.md` в таблицу «Карта модулей» добавить строку:

```markdown
| media | media / media_role | — | media_recordings_total, media_snapshots_total, media_active_streams, media_upload_failures_total | видео/фото: лайв (MediaMTX) + архив (SeaweedFS S3) |
```

В раздел «Потоки данных» добавить блок про медиа:

```markdown
борт ──RTSP──> mediamtx ──WebRTC/HLS──> браузер; сегменты ──> uploader ──> SeaweedFS(S3)
                                                                    └─> app(media) метаданные
```

Добавить новый раздел в конец файла:

```markdown
## Медиа-пайплайн
Видео/фото с бортов: MediaMTX принимает RTSP (то, что отдаёт ONVIF/IP-камера) и раздаёт
браузеру WebRTC/HLS, пишет сегменты; sidecar `media-uploader` заливает их в SeaweedFS (S3)
и регистрирует метаданные в модуле `media` через internal-эндпоинт. `app` оперирует только
метаданными и presigned URL — тяжёлые байты не проксирует и через RabbitMQ не гонит.
На хакатоне источник RTSP эмулирует симулятор (ffmpeg loop → MediaMTX).
```

- [ ] **Step 3: runbook.md**

В `docs/runbook.md` в список портов добавить:

```markdown
- SeaweedFS S3: `localhost:18333`
- MediaMTX: RTSP `localhost:8554`, WebRTC/WHEP `localhost:18889`, HLS `localhost:18888`
```

Добавить раздел проверки:

```markdown
## Проверка медиа-пайплайна
1. `docker compose up -d --build seaweedfs mediamtx app media-uploader simulator`
2. Активные потоки: `curl -H "X-Access-Key: demo-key-mchs" http://localhost:8000/media/live`
3. Через ~30с — записи: `curl -H "X-Access-Key: demo-key-mchs" "http://localhost:8000/media/recordings"`
4. Снапшот: `curl -X POST -H "X-Access-Key: demo-key-mchs" http://localhost:8000/media/snapshot/uav-0`
5. Изоляция: ключом другой команды записи чужого борта не видны (negative).
```

- [ ] **Step 4: decisions.md**

В начало списка решений `docs/decisions.md` (после заголовка, перед `## 10.`) добавить:

```markdown
## 11. Медиа-пайплайн: готовый MediaMTX + SeaweedFS, app только метаданные
Видео/фото берём с RTSP-источника (ONVIF/IP-камера борта). Лайв и запись отдаём готовому
**MediaMTX** (RTSP-вход → WebRTC/HLS, запись сегментов) — не пишем свой медиа-сервер.
Архив — **SeaweedFS** (S3). Граница: `app` (модуль `media`) хранит только метаданные и
выдаёт presigned URL с коротким TTL; тяжёлые байты живут в MediaMTX/SeaweedFS, через `app`
и RabbitMQ не идут (та же логика, что `navigation/dem` — отдаём данные, не таскаем растр).
Заливку сегментов делает sidecar `media-uploader` по хуку `runOnRecordSegmentComplete`,
регистрация — через internal-эндпоинт (shared-secret). Доступ скоупится орг→капитан→оператор,
как в `org`/`audit`. На хакатоне RTSP эмулирует симулятор (ffmpeg loop).
```

- [ ] **Step 5: .env.example**

В `.env.example` добавить:

```bash
# ── Медиа (SeaweedFS S3 + MediaMTX) ──
S3_ACCESS_KEY=bespilotki
S3_SECRET_KEY=bespilotki
MEDIA_INTERNAL_SECRET=media-internal-secret
MEDIAMTX_WHEP_BASE=http://localhost:18889
MEDIAMTX_HLS_BASE=http://localhost:18888
```

- [ ] **Step 6: Verify full media test suite**

Run: `cd services/app && uv run pytest tests/ -k media -v`
Expected: все media-тесты PASS (часть требует `postgres_up`; при отсутствии БД — skip, не fail).

- [ ] **Step 7: Commit**

```bash
git add services/app/app/modules/media/CLAUDE.md docs/architecture.md docs/runbook.md docs/decisions.md .env.example
git commit -m "docs(media): CLAUDE.md модуля + architecture/runbook/decisions + env"
```

---

## Self-Review (выполнено при написании плана)

**Покрытие спеки:**
- Лайв (WebRTC/HLS) → Task 8 (MediaMTX), Task 11 (live-URL), Task 12 (RTSP-пуш). ✓
- Архив (записи) → Task 6 (регистрация), Task 9 (uploader). ✓
- Снапшоты → Task 7. ✓
- Модуль `media` схема/роль/миграция → Task 2; модели/схемы → Task 2/3. ✓
- Скоупинг орг→капитан→оператор → Task 4 (архив), Task 10/11 (стримы/лайв). ✓
- Presigned URL + TTL → Task 1 (s3), применяется в Task 4/6/7. ✓
- Internal shared-secret → Task 6 (deps + endpoint), Task 10 (streams). ✓
- SeaweedFS/MediaMTX в инфре → Task 1/8/9. ✓
- Метрики → Task 5. ✓
- Идемпотентность по `s3_key` → Task 6 (upsert) + тест. ✓
- Реестр живых потоков → Task 10. ✓
- Доки → Task 13. ✓
- Эмиссия событий в `audit` (`media.snapshot`/`media.recorded`) — в спеке помечена как
  переиспользование best-effort; в этом плане вынесена за скоуп MVP (можно добавить
  вызовом `app.modules.audit.service.record` в Task 7/6 — отдельной мелкой задачей).

**Типы согласованы:** `presigned_get_url`, `put_bytes`, `RecordingOut.url`, `register_recording`,
`set_stream_state`, `list_streams`, `live_urls`, `snapshot_jpeg`, `build_s3_key`,
`aircraft_from_path`, `build_rtsp_cmd` — имена и сигнатуры совпадают между задачами-производителями
и потребителями.

**Плейсхолдеры:** отсутствуют (примечания к версиям MediaMTX/ffmpeg — это указания по сверке
с рантаймом, не TODO в коде).

## Известные допущения (сверить при исполнении)
- Точные имена env-переменных хуков MediaMTX (`MTX_SEGMENT_PATH`, `MTX_PATH`) и путь
  snapshot-API зависят от версии `bluenviron/mediamtx` — сверить в Task 8/9 (закреплён 1.11.3).
- `org_id`/`team_id` для записей uploader берёт из env-дефолтов; боевой резолв борт→команда
  через модуль `org` — отдельная задача после демо.
- Эмиссия в `audit` для медиа-действий — опциональное расширение (см. self-review).
