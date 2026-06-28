# CLAUDE.md — модуль media

**Назначение.** Живой просмотр (RTSP → WebRTC/HLS через MediaMTX) и архив (снапшоты/записи
в SeaweedFS S3). `app` хранит только метаданные и выдаёт presigned URL — тяжёлые байты
через него не идут.

**Расположение.** `services/app/app/modules/media/`

**БД.** Схема `media`, роль `media_role`, `session_dependency("media")`.
Таблицы: `media_recording`, `media_snapshot`, `media_stream`. Cross-schema FK нет;
связь по `aircraft_id`; `org_id`/`team_id` денормализованы.

**Доступ.** Скоуп орг → капитан → оператор через `app.modules.org.deps.current_actor`
(`X-Access-Key`). `org` видит весь контур; `captain`/`operator` — свою команду.

**API.**
- `GET /media/recordings` — список записей (скоуп по актору)
- `GET /media/recordings/{recording_id}` — запись по ID
- `GET /media/snapshots` — список снапшотов
- `POST /media/snapshot/{aircraft_id}` — снять снапшот с борта
- `GET /media/live` — активные потоки (скоуп по актору)
- `GET /media/live/{aircraft_id}` — live-URLs (WebRTC/WHEP + HLS) для борта

Internal (из docker-сети, shared-secret `X-Internal-Secret`):
- `POST /internal/media/recordings` — зарегистрировать запись (от uploader-sidecar)
- `POST /internal/media/streams` — обновить состояние потока (от uploader-sidecar)

**Внешние зависимости.** SeaweedFS (S3, `core/s3.py`), MediaMTX (`media/mediamtx.py`),
sidecar `media-uploader`.

**Метрики.** `media_recordings_total`, `media_snapshots_total`, `media_active_streams`,
`media_upload_failures_total` (объявлен; пока не инкрементируется — uploader вне процесса app).

**Файлы.** `models.py`, `schemas.py`, `deps.py`, `service.py`, `router.py`, `mediamtx.py`.

**Примечание.** Эмиссия событий в `audit` (например `media.snapshot`, `media.recorded`)
не реализована в текущей ветке — опциональное расширение после MVP.
