# Дизайн: MAVLink-мост `services/mavlink-bridge` (скелет)

**Дата:** 2026-06-23
**Статус:** утверждён к реализации (скелет)
**Связанные решения:** #1 (модульный монолит), #5 (Go-шлюз ingestion как граница приёма), #6 (Python через uv), #9 (gRPC — синхронные control-границы)
**Подразумевает новое решение:** #11 — «MAVLink-интеграция через MAVSDK-Python отдельным сервисом-мостом» (занести в `decisions.md` при реализации)

## Цель

Дать проекту контур работы с **реальными MAVLink-бортами** (и SITL ArduPilot/PX4),
не ломая премиссу «GCS без MAVLink». MAVLink здесь — это **ещё один источник/приёмник**
на входе шлюза, а не замена TRN-ядру: bridge переводит MAVLink ↔ внутренний контракт
проекта, телеметрию отдаёт через `ingestion`, команды принимает из очереди.

Реализуем **скелет**: живая телеметрия и базовые команды (arm/goto/mode) работают
end-to-end; высокоуровневые операции (mission/offboard/params) — швы-заглушки на
готовых плагинах MAVSDK, дописываемые тривиально.

Вне области этой спеки: пул `mavsdk_server` на рой (оркестрация/балансировка),
mission-upload и offboard как боевые стейт-машины, публикатор команд со стороны
`app` (commands-модуль) — отдельными задачами.

## Ключевые решения (зафиксировано в брейнсторме)

1. **Отдельный сервис** `services/mavlink-bridge`, а не правка `ingestion` —
   `ingestion` остаётся прозрачным пайпом (инвариант «без бизнес-логики»).
2. **Язык — Python** (как `app`/`worker`, через `uv`). Тяжёлый MAVLink-IO висит на
   `mavsdk_server` (C++), bridge только оркестрирует — массовой concurrency руками нет.
3. **Библиотека — MAVSDK-Python** (зрелый официальный биндинг), не MAVSDK-Go
   («work in progress») и не низкоуровневый кодек — нужны готовые плагины
   Action/Mission/Offboard/Param под будущий scope.
4. **Телеметрия идёт через `ingestion /ws`** — bridge подключается как обычный «борт»
   и шлёт внутренний JSON; `ingestion` остаётся единственным продюсером в RabbitMQ.
5. **Масштаб демо — до 50 бортов.** Биндинг = один борт на `mavsdk_server`, значит до
   50 лёгких серверных процессов (через docker-compose scale). Пул-оркестрация — TODO.

## Поток данных

```
борт / SITL (PX4·ArduPilot)
   │  MAVLink (UDP/serial)
   ▼
mavsdk_server  (C++, 1 инстанс на борт; compose scale до 50)
   │  gRPC
   ▼
services/mavlink-bridge  (Python, MAVSDK-Python)
   ├─ telemetry:  System-плагины ──► mapper ──► внутренний JSON
   │                                      │
   │                                      ▼  WS-клиент
   │                              ingestion /ws (Go, без изменений)
   │                                      ▼
   │                              RabbitMQ telemetry.raw ──► worker
   │
   └─ commands:  RabbitMQ commands.mavlink (consume)
                      │  {aircraft_id, command, params}
                      ▼  mapper.decode → высокоуровневый вызов
                 Action / Mission / Offboard / Param (MAVSDK)
                      ▼
                 mavsdk_server → борт
```

`ingestion` и `worker` не изменяются — bridge встраивается ровно в существующий
вход `telemetry.raw`, для них он неотличим от симулятора/реального борта.

## Внутренний контракт телеметрии (целевой формат mapper)

Совпадает с `telemetry.raw` (см. спеку стримингового конвейера) — bridge обязан
выдавать ровно его:

```
aircraft_id: str
ts: float                       # epoch-секунды
baro_alt: float
radar_alt: float                # из DISTANCE_SENSOR/RANGEFINDER — питает TRN
heading_imu: float              # градусы
speed_imu: float                # м/с
gnss_available: bool
gnss: {lat: float, lon: float} | null
truth: {lat: float, lon: float} | null   # только SITL (SIMSTATE); на борте отсутствует
```

## Компоненты (швы скелета)

Каждый — изолированный модуль с одной задачей; границы держат будущие резкие правки.

- **`mavsdk_client`** — обёртка над `System` и его плагинами. Управляет
  подключением к `mavsdk_server`, подписками на телеметрию, отдаёт высокоуровневые
  вызовы наружу. Прячет MAVSDK за узким интерфейсом — заменяемо.
- **`mapper`** — чистые функции перевода. Два направления:
  - телеметрия: MAVSDK-объекты (`Position`, `GpsInfo`, `VfrHud`, `DistanceSensor`,
    `Heartbeat`) → внутренний JSON;
  - команды: внутренний `{command, params}` → высокоуровневый вызов MAVSDK.
  **Сердце сервиса и главный объект тестов.**
- **`egress`** — WS-клиент к `ingestion /ws`; reconnect, буфер на разрыв.
- **`commands`** — consumer очереди `commands.mavlink`; декод тела → `mapper` →
  вызов через `mavsdk_client`.
- **`config`** — env/настройки (см. ниже).

## Маппинг — «проектная» логика (GNSS-denied)

Ключевой момент проекта сохраняется на MAVSDK: `Telemetry.gps_info()` отдаёт
`fix_type` и `num_satellites`, поэтому `gnss_available` решаем **сами**, а не верим
позиции слепо:

- `Heartbeat` / discovery → `aircraft_id` (из system id), aircraft online.
- `Position` + `GpsInfo` → `gnss`/`gnss_available`:
  `available = fix_type >= FIX_3D AND num_satellites >= ПОРОГ`; иначе
  `gnss_available=false, gnss=null` — сцена отдаётся TRN.
- `VfrHud` / `Attitude` → `heading_imu`, `speed_imu`, `baro_alt`.
- `DistanceSensor` / расстояние до земли → `radar_alt` (питает TRN-ядро).
- `truth` — только SITL (если доступен `SimState`); на реальном борте `null`.

Порог числа спутников и точная карта полей — параметры/детали реализации, а не
дизайна; фиксируются в `mapper` и покрываются тестами.

## Команды (скелет)

- Очередь `commands.mavlink` (durable). Тело — внутренний JSON
  `{aircraft_id, command, params}`. Публикатор — будущий commands-модуль `app`
  (не в этой спеке).
- Скелет реализует через готовые плагины MAVSDK:
  - `arm` → `Action.arm()`;
  - `goto` → `Action.goto_location(...)`;
  - `mode` → `Action.set_flight_mode(...)` / соответствующий вызов.
- Швы-заглушки (готовые плагины, тело — TODO): `mission` (`Mission.upload_mission`),
  `offboard` (`Offboard.*`), `params` (`Param.*`). Подключаются дописыванием
  одного метода, без переarchitecture.

## Ошибки / устойчивость

- Reconnect к `mavsdk_server` (gRPC) и к `ingestion /ws` — retry-loop с бэкоффом
  (по образцу `connectRabbit` в ingestion).
- Потеря борта (нет heartbeat) → пометить offline, не падать.
- Битая/частичная телеметрия → пропустить поле, не ронять поток.
- Неизвестная команда из очереди → залогировать и `nack`/drop, не падать.
- Нет источника MAVLink → idle, сервис жив.

## Тесты

- **`mapper`** — table-driven юниты: MAVSDK-объект → ожидаемый JSON и
  `{command} → ожидаемый вызов`. Обязательны **GNSS-denied кейсы**
  (нет фикса / мало спутников → `gnss_available=false`).
- `mavsdk_client`, `egress`, `commands` — за моками (MAVSDK и WS/AMQP не поднимаем
  в юнитах).
- Интеграция с SITL — отдельный ручной/e2e сценарий, вне юнит-набора скелета.

## Конфиг / Docker

env:
- `MAVSDK_SERVER_URL` — адрес gRPC `mavsdk_server`;
- `INGESTION_WS_URL` — WS-эндпоинт ingestion (телеметрия наружу);
- `RABBITMQ_URL`, `COMMANDS_QUEUE` (`commands.mavlink`);
- `GNSS_MIN_SATELLITES`, `GNSS_MIN_FIX` — пороги GNSS-denied логики.

Docker:
- `services/mavlink-bridge/` — Python, `uv`, Dockerfile по образцу `worker`.
- `mavsdk_server` — официальный образ, в `docker-compose.yml`, сеть `bespilotki_net`,
  один инстанс на скелете (scale до 50 — позже).
- bridge зависит от `mavsdk_server`, `ingestion`, `rabbitmq`.

## YAGNI / отложено

- Пул/оркестрация `mavsdk_server` на рой (сейчас — один инстанс).
- Боевые mission-upload и offboard стейт-машины (швы есть, тела — TODO).
- Синхронизация всех `PARAM_*`.
- Публикатор команд в `app` (commands-модуль) — отдельная задача.
- gRPC-граница `app→bridge` (если понадобится синхронный control — по decision #9).
- Mesh-ретрансляция.

## Пример использования (поток скелета)

```
# поднять SITL PX4 → mavsdk_server подхватывает борт по UDP
# bridge стартует, подключается к mavsdk_server и ingestion:
docker compose up mavsdk_server mavlink-bridge

# телеметрия борта идёт: bridge → ingestion /ws → telemetry.raw → worker → панель
# команда оператора (через будущий commands-модуль) кладёт в очередь:
#   {"aircraft_id": "1", "command": "arm", "params": {}}
# bridge консьюмит → Action.arm() → борт армится
```
