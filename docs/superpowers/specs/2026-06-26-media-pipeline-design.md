# Дизайн: медиа-пайплайн (видео/фото с дронов)

Дата: 2026-06-26
Статус: согласован, готов к планированию реализации

## Задача

Принимать видео и фото с дронов: живой просмотр оператором в реальном времени **и**
архив (снапшоты, записанные клипы) в S3-совместимом хранилище SeaweedFS. Источник —
RTSP-поток (то, что отдаёт ONVIF/IP-камера на борту); на хакатоне его эмулирует
симулятор. Архитектура строится «как под настоящую камеру», чтобы реальное железо
подключалось без переделок.

## Решения, зафиксированные на брейншторме

- **Цель**: лайв + архив (оба пайплайна).
- **Источник**: RTSP (ONVIF-камера); на хакатоне эмулирует симулятор (видеофайл/вебкамера → RTSP).
- **Доступ**: изоляция орг→капитан→оператор, как в `org`/`audit`; оператор видит только
  медиа своих дронов. Presigned URL с коротким TTL.
- **Подход**: готовый медиа-сервер **MediaMTX** + **SeaweedFS** + тонкий модуль `media`.
  Реализуем фазами (сначала архив, затем лайв).

## Почему так

S3 (SeaweedFS) закрывает архив, но не живое видео. Для лайва нужен медиа-сервер,
принимающий RTSP и раздающий браузеру по WebRTC (задержка <1 с) или HLS (~2–6 с),
параллельно пишущий сегменты, которые мы складываем в SeaweedFS. MediaMTX даёт
RTSP-вход, WebRTC (WHEP), HLS и запись из коробки — минимум своего кода, в духе
«полиглот, правильный инструмент под нагрузку» (решения #1, #5, #10).

Тяжёлые байты (видео) **не** идут через RabbitMQ и не через `app`: они живут в
MediaMTX/SeaweedFS, а `app` оперирует только метаданными и URL — как `navigation/dem`
отдаёт данные, а не таскает растр через себя.

## Компоненты

| Компонент | Тип | Назначение |
|---|---|---|
| `seaweedfs` | infra (docker) | S3-архив. Бакеты `media-recordings`, `media-snapshots` |
| `mediamtx` | infra (docker) | RTSP-вход → WebRTC(WHEP)/HLS в браузер; запись сегментов на диск; HTTP-снапшоты |
| `media` | модуль в `services/app` | метаданные, REST, скоупинг, presigned URL. Схема `media` / роль `media_role` |
| `media-uploader` | sidecar/хук MediaMTX | по готовности сегмента: заливка в SeaweedFS + регистрация метаданных в `app` |
| `simulator` (расширение) | существующий сервис | каждый борт пушит RTSP в MediaMTX (`ffmpeg` гоняет сэмпл) под `live/{aircraft_id}` |

## Потоки данных

### Поток 1 — живой просмотр
```
борт/симулятор ──RTSP push──> mediamtx ──WebRTC(WHEP)/HLS──> браузер оператора
                                  │
оператор ──GET /media/live/{aircraft_id}──> app(media) ── отдаёт WHEP/HLS URL (после скоуп-проверки)
```

### Поток 2 — запись в архив
```
mediamtx (record segments на диск)
   └─ runOnRecordSegmentComplete ─> media-uploader ─> SeaweedFS(S3)
                                                   └─> POST /internal/media/recordings ─> app(media) пишет метаданные
оператор ──GET /media/recordings?aircraft_id=──> app(media) ── список + presigned URL (TTL) ──> плеер
```

### Поток 3 — фото/снапшот
```
оператор ──POST /media/snapshot/{aircraft_id}──> app(media) ── HTTP-снапшот у mediamtx ── JPEG
                                                          └─> SeaweedFS + метаданные ─> presigned URL
```

## Модель данных

Модуль `media` регистрируется в `MODULE_DB` (`services/app/app/core/db.py`), роль
`media_role` с грантами только на схему `media` (`infra/postgres/init.sql`). Миграция
`media/0001` (проходит существующий pytest-гард соответствия модель↔миграция). Cross-schema
FK нет — связь по `aircraft_id` (строка). `org_id`/`team_id` денормализуются в момент
записи, чтобы скоупить без чтения чужой схемы.

| Таблица | Поля (суть) |
|---|---|
| `media_recording` | `id`, `aircraft_id`, `org_id`, `team_id`, `s3_key`, `bucket`, `started_at`, `ended_at`, `duration_s`, `size_bytes`, `codec`, `thumb_key` |
| `media_snapshot` | `id`, `aircraft_id`, `org_id`, `team_id`, `s3_key`, `bucket`, `taken_at`, `width`, `height`, `taken_by` (personnel_id) |
| `media_stream` | `aircraft_id`, `path`, `state` (active/idle), `started_at`, `last_seen_at` — реестр живых RTSP-путей; наполняют хуки `runOnReady`/`runOnNotReady` MediaMTX |

Ключи S3: `{aircraft_id}/{date}/{segment_ts}.mp4` (записи), `{aircraft_id}/{date}/{taken_ts}.jpg` (снапшоты).

## API

Префикс `/media`, скоуп орг→капитан→оператор через `current_actor` из `org` (Python-импорт
внутри монолита — разрешённая граница; заголовок `X-Access-Key`).

| Метод | Назначение |
|---|---|
| `GET /media/live` | список активных стримов в скоупе актора |
| `GET /media/live/{aircraft_id}` | WHEP (WebRTC) + HLS URL для борта (после проверки доступа) |
| `POST /media/snapshot/{aircraft_id}` | снять кадр → S3 → метаданные → presigned URL |
| `GET /media/recordings` | список записей (фильтр `aircraft_id`, период), пагинация как в `audit` |
| `GET /media/recordings/{id}` | метаданные + presigned URL клипа (TTL) |
| `GET /media/snapshots` | список фото в скоупе |
| `POST /internal/media/recordings` | internal (от uploader): регистрация залитого сегмента; shared-secret хедер |

Presigned URL — через S3-клиент (`boto3`/`aioboto3`) к SeaweedFS; браузер ходит в SeaweedFS
напрямую, `app` байты не проксирует.

## Инфраструктура

`docker-compose.yml`:
```
seaweedfs   → S3 API :8333  (порт хоста 18333), volume seaweed_data; bootstrap бакетов
mediamtx    → RTSP :8554, WebRTC/WHEP :8889, HLS :8888 (порты хоста со сдвигом, как 18080)
```

Новые env (`.env.example`): `S3_ENDPOINT`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_REGION`,
`MEDIA_BUCKET_RECORDINGS`, `MEDIA_BUCKET_SNAPSHOTS`, `MEDIAMTX_API_URL`, `MEDIAMTX_WHEP_BASE`,
`MEDIAMTX_HLS_BASE`, `MEDIA_INTERNAL_SECRET`, `MEDIA_PRESIGN_TTL`.

Метрики (Prometheus/Grafana, как у остальных модулей): `media_recordings_total`,
`media_snapshots_total`, `media_active_streams`, `media_upload_failures_total`.

## Обработка ошибок и устойчивость

- **Uploader идемпотентен**: `s3_key` уникален; повторная регистрация = upsert, не дубль.
  Падение заливки → ретраи с бэкоффом; при исчерпании `media_upload_failures_total++`,
  сегмент остаётся на диске (не теряем).
- **MediaMTX недоступен** → `GET /media/live` отдаёт пустой скоуп / `503` для конкретного
  борта; архив продолжает работать (пайплайны развязаны).
- **SeaweedFS недоступен** → presigned-эндпоинты `503`; строку метаданных не пишем без
  подтверждённой заливки (сначала S3, затем БД).
- **Снапшот** при оффлайн-борте (нет готового кадра у MediaMTX) → `409`, ничего не пишем.

## Безопасность

- `/media/*` скоупится орг→капитан→оператор через `current_actor`; оператор видит только
  медиа своих дронов (по денормализованным `org_id`/`team_id`).
- Presigned URL с коротким TTL (`MEDIA_PRESIGN_TTL`, по умолч. ~300 с); ключи S3 клиенту
  не утекают.
- `POST /internal/media/recordings` защищён shared-secret (`MEDIA_INTERNAL_SECRET`),
  доступен только из docker-сети.
- Эмитим события в `audit` (`media.snapshot`, `media.recorded`) через существующий
  best-effort emit.

## Тестирование (TDD)

- Скоупинг: оператор не видит чужие записи (негативный тест изоляции, как `test_audit_isolation`).
- Presigned URL генерится, содержит ожидаемый ключ/TTL (S3-клиент мокаем).
- Internal-регистрация: без секрета → 401; идемпотентность по `s3_key`.
- Снапшот: MediaMTX мок → S3 put + строка метаданных + presigned URL; борт оффлайн → 409.
- Миграция `media/0001` проходит pytest-гард соответствия модель↔миграция.
- Симулятор: smoke RTSP-пуша (в CI гейтим — нужен ffmpeg).

## Фазы реализации

1. **Инфра**: SeaweedFS + bootstrap бакетов в compose; S3-клиент в `core`; smoke presigned.
2. **Модуль `media` (архив)**: схема/роль/миграция, модели, скоупинг, `GET /recordings|snapshots`,
   `POST /snapshot` (через прямой ffmpeg-снапшот на этом этапе), метрики, тесты. ← первый видимый результат.
3. **MediaMTX + uploader**: сервис в compose, хуки записи, `POST /internal/media/recordings`,
   реестр `media_stream`.
4. **Лайв**: `GET /media/live*` → WHEP/HLS URL; симулятор пушит RTSP.
5. **Доки**: `services/app/app/modules/media/CLAUDE.md`, `docs/architecture.md`,
   `docs/runbook.md`, `docs/decisions.md`.

## Вне скоупа (YAGNI на этом этапе)

- PTZ-управление камерой и полноценный ONVIF discovery (закладываем RTSP-вход, ONVIF поверх — позже).
- Транскодирование/перекодировка кодеков на лету (раздаём как есть — H.264).
- Долговременные политики хранения/ретеншн и lifecycle бакетов.
- Выбор фронт-плеера (WHEP/HLS URL фронт-нейтральны, как и `navigation/dem`).
