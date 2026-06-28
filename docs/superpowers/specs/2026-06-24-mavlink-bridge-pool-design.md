# Дизайн: много-дроновый пул в mavlink-bridge (фаза 3, часть B)

**Дата:** 2026-06-24
**Статус:** утверждён к реализации
**Связанные:** mavlink-bridge швы `2026-06-23-mavlink-bridge-seams-design.md` (фаза 1, п.3 дорожной карты), app-публикатор `2026-06-23-app-commands-publisher-design.md` (фаза 2), decision #11 (мост на MAVSDK-Python + bundled `mavsdk_server`)
**Ветка:** `feat/mavlink-bridge-pool`

## Цель

Фаза 3 (часть B) дорожной карты mavlink-bridge: из **одно-дронового** моста сделать
**много-дроновый**. Сейчас `main.py` поднимает один `MavsdkClient` на один
`system_address`, а петля команд игнорирует `aircraft_id`. Цель — реестр
`aircraft_id → дрон`: команды маршрутизируются нужному борту, телеметрия каждого
борта летит в общий поток ingestion, отказ одного борта изолирован от роя.

Модель-агностично: мост со всеми бортами работает одинаково (по MAVLink). Реестр
**поддерживаемых моделей в БД** (часть A: новый app-модуль `catalog` + проверка в
`fleet`) — отдельная спека следующего шага; сюда ярлыки моделей не тащим.

## Контекст: что есть сейчас (одно-дроновое)

- `main.py` — один `MavsdkClient.connect(cfg)` → один `System()` на `cfg.system_address`
  (`udpin://0.0.0.0:14540`), одна петля телеметрии + одна петля команд.
- Петля команд консьюмит `commands.mavlink`, зовёт `commands.dispatch(client, cmd)` —
  **`cmd.aircraft_id` не используется** (клиент один).
- `MavsdkClient` уже параметризован `aircraft_id` (дефолт `"1"`); кадр телеметрии уже
  несёт `aircraft_id` (`mapper.build_telemetry`).
- `Egress` — один на сервис (один `ingestion /ws`), с reconnect+bounded buffer (фаза 1).
- У моста **нет** инфраструктуры метрик (нет `prometheus_client`, HTTP-эндпоинта,
  scrape-таргета).

## Тех-ограничение (подтверждено по докам MAVSDK-Python 3.15.3)

`System(mavsdk_server_address=None, port=50051)` — по умолчанию **каждый** `System()`
поднимает свой bundled `mavsdk_server` на порту `50051`. N инстансов на одном порту
столкнутся. Поэтому пул раздаёт каждому борту **свой gRPC-порт** `base+index`. Один
`System` = один автопилот; много-борт = N инстансов, каждый со своим `system_address`
и портом сервера.

## Решения (зафиксировано в брейнсторме)

1. **Список дронов — в env** `MAVLINK_BOARDS` (`id@system_address`, через запятую).
   Пусто → legacy один борт из `MAVLINK_SYSTEM_ADDRESS` (борт `"1"`), обратная совместимость.
2. **Discovery как seam.** `Discovery`-источник (`AsyncIterator[BoardInfo]`); `StaticDiscovery`
   отдаёт seed из конфига и идлит. Пул умеет добавлять борт на лету — это точка для
   будущего полностью динамического источника (sysid-heartbeat), но в этой фазе только
   статический seed + интерфейс.
3. **Подключение — конкурентно, fail-soft + ретрай.** На борт свой supervised-таск:
   коннект с бэкоффом; борт выключен → «down», включил → ретрай сам подключается
   (hot-join без рестарта сервиса).
4. **Маршрутизация по `aircraft_id`.** Неизвестный id / борт не подключён → drop + лог +
   метрика промахов, сообщение **ack** (requeue зациклит шину).
5. **Наблюдаемость — gauge + логи.** Минимальный prometheus-экспортёр в мосте:
   `mavlink_board_connected{aircraft_id}` (0/1), `mavlink_routing_misses_total`. Логи
   connect/disconnect — `print`-стиль как сейчас.

## Файлы

```
services/mavlink-bridge/
  discovery.py     # НОВЫЙ: BoardInfo + Discovery(Protocol) + StaticDiscovery (ядро, главный тест)
  pool.py          # НОВЫЙ: MavsdkPool — реестр, supervised per-board, маршрутизация, fan-out
  metrics.py       # НОВЫЙ: prometheus-экспортёр (gauge board_connected, counter routing_misses)
  config.py        # МОДИФ: parse MAVLINK_BOARDS, MAVSDK_SERVER_BASE_PORT, METRICS_PORT
  mavsdk_client.py # МОДИФ: connect(..., server_port) → System(port=server_port)
  main.py          # МОДИФ: discovery → pool.run + петля команд через pool.route
  CLAUDE.md        # МОДИФ
pyproject.toml      # МОДИФ: +prometheus-client
docker-compose.yml  # МОДИФ: MAVLINK_BOARDS, порт метрик мостa
infra/prometheus/   # МОДИФ: scrape-таргет mavlink-bridge
```

## Контракты

### `BoardInfo` (discovery.py)

```
BoardInfo(aircraft_id: str, system_address: str, server_port: int)
```

Неизменяемый дескриптор борта. `server_port` — gRPC-порт bundled-сервера (`base+index`).

### `Discovery` (discovery.py)

```
class Discovery(Protocol):
    def boards(self) -> AsyncIterator[BoardInfo]: ...
```

`StaticDiscovery(boards: list[BoardInfo])` — отдаёт seed, затем ждёт (не завершается),
чтобы потребитель в пуле жил. Seam для будущего динамического источника.

### `MavsdkClient.connect` (mavsdk_client.py)

```
connect(cls, cfg: Config, aircraft_id: str = "1", server_port: int = 50051) -> MavsdkClient
```

`System(port=server_port)`. Остальное без изменений.

### `MavsdkPool` (pool.py)

```
MavsdkPool(connect_factory, egress, metrics)        # фабрика клиента инъектируется (тесты)
async run(discovery: Discovery) -> None              # потребляет discovery, поднимает per-board таски
async route(cmd: Command) -> bool                    # маршрут по aircraft_id; промах → False
```

- `run` — на каждый новый `aircraft_id` из discovery поднимает supervised `_serve_board`:
  коннект (ретрай+бэкофф, fail-soft) → `gauge=1`, лог → `client.telemetry(cfg)` в общий
  `egress` → обрыв/исключение → `gauge=0`, лог → бэкофф → ретрай. Catch-all (паттерн
  `egress._reconnect` фазы 1): падение одного борта не роняет рой.
- `route` — `slot = boards.get(cmd.aircraft_id)`; нет / не подключён → лог +
  `routing_misses.inc()` + `False`; подключён → `commands.dispatch(slot.client, cmd)`.

### `metrics.py`

```
start_metrics_server(port: int) -> None
board_connected: Gauge   # mavlink_board_connected{aircraft_id} 0/1
routing_misses: Counter  # mavlink_routing_misses_total
```

## Поток данных

```
discovery → BoardInfo(id, addr, port)
  → pool._serve_board(id): connect(retry,backoff) → gauge=1, log
       → client.telemetry(cfg) → общий Egress (кадр несёт aircraft_id) → ingestion /ws
       → обрыв → gauge=0, log → backoff → retry
commands.mavlink → decode_command → pool.route(cmd) → slot[id].client → борт
  (нет id / down → drop + log + routing_misses.inc(), ack)
```

N телеметрийных тасков пишут в один `Egress` конкурентно (bounded buffer фазы 1 держит).

## Конфигурация (env)

- `MAVLINK_BOARDS` — `id@system_address` через запятую, напр.
  `1@udpin://0.0.0.0:14540,2@udpin://0.0.0.0:14541`. Пусто → legacy
  `[BoardInfo("1", MAVLINK_SYSTEM_ADDRESS, base)]`.
- `MAVSDK_SERVER_BASE_PORT` — база gRPC-портов (дефолт `50051`); борт на позиции `i`
  (1-based) → `base+i`. Legacy один борт → `base` сам.
- `METRICS_PORT` — порт prometheus-экспортёра (дефолт `9100`, как у `worker`); Prometheus
  скрейпит по docker-сети `mavlink-bridge:9100`, host-порт не нужен.
- Существующие (`INGESTION_WS_URL`, `RABBITMQ_URL`, `COMMANDS_QUEUE`, `GNSS_*`, `EGRESS_*`)
  без изменений.

## Ошибки / устойчивость

- Борт не подключается → fail-soft, фоновый ретрай с бэкоффом; `gauge=0`; рой работает.
- Телеметрийный поток борта оборвался → `gauge=0`, лог, ретрай коннекта.
- Команда на неизвестный/не-подключённый `aircraft_id` → drop + лог + `routing_misses`, ack.
- Команда упала в `dispatch` → уже ловится (`commands.dispatch` → `False`, лог).
- Один борт падает в любом месте → catch-all в `_serve_board`, остальные борты и петля
  команд не затронуты.

## Тесты (TDD; без MAVSDK/RabbitMQ/железа)

- **`config`/`discovery`** — парсинг `MAVLINK_BOARDS` (несколько бортов, порты `base+i`),
  legacy-fallback на пустом, `StaticDiscovery` отдаёт seed.
- **`pool`** (главный объект; фейк-клиент + фейк-discovery + фейк-egress + фейк-metrics):
  - маршрутизация: команда уходит клиенту нужного `aircraft_id`;
  - промах: неизвестный id → не падает, `routing_misses` инкрементнут, ack-семантика (`route` → `False`);
  - hot-join: фабрика коннекта падает на первой попытке, успех на второй → борт `up`, `gauge` 0→1;
  - fan-out: N бортов → их кадры попадают в общий egress;
  - изоляция: один борт бросает исключение в telemetry → остальные продолжают, петля команд жива;
  - gauge: `1` при подключении, `0` при обрыве.
- **`main`** — петля команд всегда `ack`, на промах не падает (через `pool.route`).
- Существующие тесты (`test_mapper`, `test_egress`, `test_config`, `test_commands`,
  `test_smoke`) остаются зелёными.

## Стиль

Строгий по корневому `CLAUDE.md`: над функцией/методом 1–3 слова по-русски; один
UPPERCASE 3–5 слов докстринг в классе; пример использования в конце класса; type hints
обязательны.

## Вне scope

- **Часть A (отдельная спека):** реестр поддерживаемых моделей в БД — app-модуль `catalog`
  (schema-per-module, своя роль) + REST + проверка модели при регистрации в `fleet`.
- Live sysid-autodiscovery на одном порту (за интерфейсом `Discovery`; нечем валидировать
  без железа, конфликтует с bundled-моделью).
- Боевые mission/offboard стейт-машины + `mission_progress`, обратный канал статусов борта
  (фаза 4).

## Пример использования (поток фазы 3B)

```
# env: MAVLINK_BOARDS="1@udpin://0.0.0.0:14540,2@udpin://0.0.0.0:14541"
# мост поднимает пул на 2 борта; на каждый — свой mavsdk_server (порты 50052, 50053).

# борт 2 пока выключен → mavlink_board_connected{aircraft_id="2"}=0, фоновый ретрай.
# включили борт 2 → ретрай подключился → gauge=1, телеметрия пошла в ingestion.

commands.mavlink: {"aircraft_id":"2","command":"takeoff","params":{}}
  → pool.route → клиент борта 2 → takeoff. (ack)

commands.mavlink: {"aircraft_id":"99","command":"arm","params":{}}
  → нет борта 99 → drop + log + routing_misses++, ack.
```
