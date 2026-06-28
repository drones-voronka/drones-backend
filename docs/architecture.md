# Архитектура

## Модульный монолит (не микросервисы)
Один разворачиваемый Python-процесс (`services/app`), разбитый на bounded-context модули. Выбран вместо микросервисов: один разработчик, сжатые сроки хакатона, нужна скорость итераций без накладных расходов на сеть/деплой множества сервисов. Масштабируемость точечная: тяжёлый счёт вынесен в отдельный `worker`, приём нагрузки — в Go-шлюз `ingestion`.

## Схема-на-модуль + изоляция ролями Postgres
Одна БД `bespilotki`, **отдельная схема на каждый модуль** (`fleet`, `navigation`, `routes`, `coordination`, `commands`). Каждый модуль подключается **своей login-ролью** Postgres с грантами только на свою схему (`infra/postgres/init.sql`). Это изоляция на уровне движка БД, а не «договорённость»: чужую схему модуль физически не прочитает.
- Никаких cross-schema FK — ссылки между модулями по ID (`aircraft_id`).
- Карта связей модуль→роль→схема — в `services/app/app/core/db.py` (`MODULE_DB`).
- Сейчас в коде активны `fleet`, `routes`, `catalog` и `org`; роли `navigation/coordination/commands` заведены, но подключатся, когда у модулей появятся таблицы.

## Полиглот Go + Python — по профилю нагрузки
- **Go `ingestion`** (`services/ingestion`) — массовые конкурентные WebSocket-коннекты от бортов, горутина на соединение, publish в RabbitMQ. Без БД и бизнес-логики.
- **Python `app` + `worker`** — FastAPI-модули, ML/навигация. Граница Go↔Python проходит **через RabbitMQ**, не через общий код.

### Транспорт по форме трафика: RabbitMQ vs gRPC
Телеметрийный поток — асинхронный (RabbitMQ: буферизация всплесков роя, fan-out, durability). Синхронные control/compute-границы между сервисами планово идут **по gRPC** (типизированный `.proto`-контракт, request/response) — см. решение #9:
- **`app → worker`** — разовый on-demand счёт: `Relocalize(profile)` (Qdrant-релокализация), `BuildTerrainIndex`, дебажный `Estimate`. Боевой stateful-фильтр при этом остаётся на стриме `telemetry.raw`.
- **`app → ingestion`** — control-plane живых коннектов роя: `ListConnected`, `Disconnect` (Go-сервер ↔ Python-клиент).

Внутри монолита (модуль↔модуль) — Python-импорты, не gRPC. Браузер — REST/WS.

## Потоки данных
```
борт ──WS──> ingestion(Go) ──telemetry.raw──> worker(Python: TRN/DEM)
                                                   │
оператор <──WS /ws/telemetry── app(telemetry) <────┘ (результат)
оператор ──POST /commands──> app(commands) ──commands.outbound──> борт

борт ──RTSP──> mediamtx ──WebRTC/HLS──> браузер; сегменты ──> uploader ──> SeaweedFS(S3)
                                                                    └─> app(media) метаданные
```

## Карта модулей
| Модуль | БД (схема/роль) | RabbitMQ | Метрики | Суть |
|---|---|---|---|---|
| fleet | fleet / fleet_role | — | aircraft_online_total | реестр БПЛА |
| navigation | — | — | gnss_loss_events_total, nav_solution_confidence | ядро TRN |
| routes | routes / routes_role | — | — | маршруты/реплей |
| coordination | — (in-memory) | — | — | задачи роя |
| commands | — | publish commands.outbound | commands_dispatched_total | команды оператора |
| telemetry | — | — | — | WebSocket в браузер |
| org | org / org_role | — | org_personnel_total, org_drones_assigned_total, org_parks_available_total | организация/персонал/команды/парки/группы дронов |
| audit | audit / audit_role | — | audit_events_total, audit_emit_failures_total | аудиторский журнал; push-модель; видимость: орг→капитан→оператор |
| media | media / media_role | — | media_recordings_total, media_snapshots_total, media_active_streams, media_upload_failures_total (объявлен; пока не инкрементируется — uploader вне процесса app) | видео/фото: лайв (MediaMTX) + архив (SeaweedFS S3) |
| worker | — | consume telemetry.raw | — | CPU-bound счёт |
| ingestion (Go) | — | publish telemetry.raw | — | приём телеметрии |

Подробности по каждому — в `CLAUDE.md` внутри соответствующей папки.

## Наблюдаемость
`/metrics` приложения скрейпит Prometheus; логи контейнеров собирает Promtail → Loki; дашборды/алерты — Grafana (provisioning из `infra/grafana/`).

## Медиа-пайплайн
Видео/фото с бортов: MediaMTX принимает RTSP (то, что отдаёт ONVIF/IP-камера) и раздаёт
браузеру WebRTC/HLS, пишет сегменты; sidecar `media-uploader` заливает их в SeaweedFS (S3)
и регистрирует метаданные в модуле `media` через internal-эндпоинт. `app` оперирует только
метаданными и presigned URL — тяжёлые байты не проксирует и через RabbitMQ не гонит.
На хакатоне источник RTSP эмулирует симулятор (ffmpeg loop → MediaMTX).

## Онлайн-лицензирование

Вендорский сервис `licensing/` (вне `services/`, нулевая кодовая связность с GCS)
выдаёт ключи организациям и подписывает лицензии Ed25519. GCS хранит публичный ключ,
периодически дёргает `POST /activate`, верифицирует подписанный JWT локально и держит
grace-период: при недоступности сервера работает до истечения `exp` токена, затем
middleware-гейт отдаёт 403. Одна лицензия на деплой; гейт отключается `LICENSE_ENABLED`.
