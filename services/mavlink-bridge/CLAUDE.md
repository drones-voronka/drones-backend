# CLAUDE.md — сервис mavlink-bridge (Python)

**Назначение.** Мост MAVLink ↔ внутренний контракт. Через MAVSDK-Python говорит с
встроенным `mavsdk_server` (bundled, авто-старт), переводит телеметрию борта во
внутренний JSON и шлёт в `ingestion /ws`; команды берёт из RabbitMQ `commands.mavlink`
и исполняет высокоуровневыми вызовами MAVSDK (Action/…).

**Расположение.** `services/mavlink-bridge/` (Python 3.11, `uv`).

**Поток.** борт (UDP) → bridge (bundled mavsdk_server авто-старт, порт на борт) → ingestion /ws → telemetry.raw;
и commands.mavlink → bridge → нужный борт по `aircraft_id`.

**Ядро.** `mapper.py` — чистые функции перевода, главный объект тестов; GNSS-denied
решение (`gnss_state`) по `fix_type`/`num_satellites` — здесь. `pool.py` — реестр
`aircraft_id → дрон`, обслуживание и маршрутизация.

**Пул роя (фаза 3B).** `MavsdkPool` держит per-board supervised-таск: коннект с ретраем
(fail-soft, hot-join), телеметрия в общий `Egress`, маршрутизация команд по `aircraft_id`
(промах → drop+лог+метрика, ack). Состав роя — `MAVLINK_BOARDS` через seam `Discovery`
(`StaticDiscovery`). Каждый `System()` — свой gRPC-порт `base+i` (иначе коллизия на 50051).

**Окружение.** `MAVLINK_SYSTEM_ADDRESS` (legacy один борт, дефолт `udpin://0.0.0.0:14540`),
`MAVLINK_BOARDS` (`id@address` через запятую; пусто → legacy), `MAVSDK_SERVER_BASE_PORT`
(дефолт `50051`), `METRICS_PORT` (дефолт `9100`), `INGESTION_WS_URL`, `RABBITMQ_URL`,
`COMMANDS_QUEUE`, `GNSS_MIN_FIX`, `GNSS_MIN_SATELLITES`, `EGRESS_BUFFER_SIZE`,
`EGRESS_BACKOFF_BASE`, `EGRESS_BACKOFF_MAX`.

**Метрики.** Prometheus-экспортёр на `METRICS_PORT`: `mavlink_board_connected{aircraft_id}`
(0/1), `mavlink_routing_misses_total`. Scrape-таргет `mavlink-bridge:9100`.

**Швы (готово, фаза 1).** Команды `mission_*`/`offboard_*`/`param_*` на плагинах MAVSDK;
`egress` — reconnect с бэкоффом + bounded buffer. Контракты — в `commands._HANDLERS`,
трансляция waypoints — в `mapper.build_mission_items`.

**Куда растёт (фазы 3A/4).** Реестр поддерживаемых моделей в БД (app-модуль `catalog` +
проверка в `fleet`); live sysid-autodiscovery за интерфейсом `Discovery`; боевые
mission/offboard стейт-машины с мониторингом `mission_progress`.

**Стиль.** Комментарии — по корневому `CLAUDE.md`.
