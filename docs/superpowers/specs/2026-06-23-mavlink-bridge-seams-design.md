# Дизайн: отложенные швы `services/mavlink-bridge`

**Дата:** 2026-06-23
**Статус:** утверждён к реализации (фаза 1 — швы)
**Связанные:** спека скелета `2026-06-23-mavlink-bridge-design.md`, decision #11
**Ветка:** `feat/mavlink-bridge-seams`

## Цель

Закрыть осознанно отложенные швы скелета mavlink-bridge, не трогая `ingestion`/`worker`
и не ломая премиссу «GCS без MAVLink». Швы строятся на **готовых плагинах MAVSDK**
(`Mission`/`Offboard`/`Param`) и дописываются в существующие границы скелета
(`commands` → `mavsdk_client`, чистое ядро в `mapper`). Плюс устойчивость egress:
reconnect с бэкоффом и буфер на разрыв.

Это **фаза 1** дорожной карты (см. конец документа). Три крупные подсистемы
(пул роя, боевые стейт-машины, app-публикатор) — отдельные спеки/планы следующих фаз,
та же ветка ведётся фазами.

## Область (фаза 1)

1. Команды `mission_*`, `offboard_*`, `param_*` — швы на плагинах MAVSDK.
2. `egress` — bounded buffer + drop-oldest + экспоненциальный backoff reconnect.
3. Новые env для буфера/бэкоффа в `Config`.

Вне фазы 1: пул `mavsdk_server`, мониторинг `mission_progress`/статусы, удержание
offboard-setpoint в фоне, публикатор команд в `app`. — фазы 2–4.

## Контракты команд

Тело очереди `commands.mavlink` прежнее: `{aircraft_id, command, params}`. Новые швы —
записи в `commands._HANDLERS`, тонкие обёртки над `MavsdkClient`.

### Mission

| command | params | вызов клиента |
|---|---|---|
| `mission_upload` | `{waypoints:[{lat,lon,alt,speed?}]}` | `mission_upload(waypoints)` |
| `mission_start` | `{}` | `mission_start()` |
| `mission_pause` | `{}` | `mission_pause()` |
| `mission_clear` | `{}` | `mission_clear()` |

`waypoints` → `MissionPlan` через чистую `mapper.build_mission_items`.

### Offboard

| command | params | вызов клиента |
|---|---|---|
| `offboard_start` | `{}` | `offboard_start()` — нулевой `set_position_ned`, затем `start()` |
| `offboard_position` | `{north,east,down,yaw}` | `offboard_position(north,east,down,yaw)` |
| `offboard_velocity` | `{north,east,down,yaw}` | `offboard_velocity(north,east,down,yaw)` |
| `offboard_stop` | `{}` | `offboard_stop()` |

MAVSDK требует setpoint **до** `offboard.start()` — `offboard_start` шлёт нулевой
`PositionNedYaw(0,0,0,0)`, затем стартует.

### Params

| command | params | вызов клиента |
|---|---|---|
| `param_set` | `{name,value}` | `param_set(name,value)` — `int`→`set_param_int`, иначе `set_param_float` |
| `param_get` | `{name, type?="float"}` | `param_get(name,type)` → лог значения |
| `param_get_all` | `{}` | `param_get_all()` → лог количества |

Тип `param_set` решается по Python-типу `value` из JSON: `bool`/`int` → `set_param_int`,
`float` → `set_param_float`.

## Маппинг — `build_mission_items` (чистое ядро, тестируется)

Единственная нетривиальная трансляция швов. В `mapper.py` (импортирует `mavsdk.mission`):

```python
def build_mission_items(
    waypoints: list[dict], *, default_speed: float = float("nan")
) -> list[MissionItem]
```

Каждая точка → `MissionItem` (14 позиционных полей, сверено по MAVSDK-Python 3.15.3):
`latitude_deg, longitude_deg, relative_altitude_m, speed_m_s, is_fly_through=True,
gimbal_pitch_deg=nan, gimbal_yaw_deg=nan, camera_action=NONE, loiter_time_s=nan,
camera_photo_interval_s=nan, acceptance_radius_m=nan, yaw_deg=nan,
camera_photo_distance_m=nan, vehicle_action=NONE`.

`speed` берётся из waypoint, иначе `default_speed`. Незначимые поля — `float("nan")`,
действия — `MissionItem.CameraAction.NONE` / `MissionItem.VehicleAction.NONE`.
Тривиальные конструкторы offboard/param (`PositionNedYaw`/`VelocityNedYaw`) остаются
в `mavsdk_client` — переводить нечего.

## `MavsdkClient` — обёртки над плагинами

Поверх `self._system.mission/offboard/param` (по образцу `arm`/`goto`), каждый метод
1–3 строки:

- `mission_upload(waypoints)` → `mission.upload_mission(MissionPlan(mapper.build_mission_items(...)))`;
  `mission_start/pause/clear` → одноимённые вызовы плагина.
- `offboard_start()` → `offboard.set_position_ned(PositionNedYaw(0,0,0,0))` + `offboard.start()`;
  `offboard_stop()` → `offboard.stop()`;
  `offboard_position/velocity(...)` → `set_position_ned`/`set_velocity_ned`.
- `param_set(name,value)` → `set_param_int`/`set_param_float` по типу;
  `param_get(name,type)` → `get_param_int`/`get_param_float`;
  `param_get_all()` → `get_all_params()`.

## `egress` — reconnect + bounded buffer

```python
class Egress:
    def __init__(self, url, *, buffer_size=1000, backoff_base=0.5, backoff_max=30.0)
```

- `_buffer = collections.deque(maxlen=buffer_size)` — overflow роняет старейший кадр
  (свежая телеметрия ценнее устаревшей).
- `send(payload)`: всегда `_buffer.append(payload)`; если `_conn` живо — `_flush`;
  иначе гарантирует запуск фонового `_reconnect`.
- `_flush()`: сливает буфер по порядку (`_buffer[0]` → `send` → `popleft`); при ошибке
  отправки `ConnectionClosed`/`OSError` → `_conn=None`, запуск `_reconnect`, остаток
  остаётся в буфере.
- `_reconnect()`: цикл `connect` с задержкой `backoff_delay(attempt)`; при успехе — `_flush`.
- `backoff_delay(attempt, base, cap) -> float = min(cap, base * 2**attempt)` — чистый
  хелпер, тестируется отдельно.

## `config` — новые env

| env | default |
|---|---|
| `EGRESS_BUFFER_SIZE` | `1000` |
| `EGRESS_BACKOFF_BASE` | `0.5` |
| `EGRESS_BACKOFF_MAX` | `30.0` |

`main` прокидывает их в `Egress(cfg.ingestion_ws_url, buffer_size=..., backoff_base=..., backoff_max=...)`.

## Ошибки / устойчивость

- Сбой плагина (MissionError/OffboardError/ParamError/любое) → `dispatch` уже ловит,
  логирует `команда <name> отклонена`, `nack`/drop, поток жив (поведение скелета).
- Разрыв egress → буфер + backoff reconnect, телеметрия не теряется (в пределах буфера).
- Битые params команды (нет `name`/координат) → исключение в обёртке → ловится `dispatch`.

## Тесты (TDD, за моками; MAVSDK/WS не поднимаем)

- `test_mapper`: `build_mission_items` — поля построенных `MissionItem`, дефолт speed,
  пустой список.
- `test_commands`: декод + диспетч новых команд через `FakeClient` (фиксируем имя и
  аргументы вызова), неизвестная команда, отсутствующие params.
- `test_egress`: buffer-on-failure (кадр не потерян при разрыве), flush-in-order,
  drop-oldest при overflow, последовательность `backoff_delay`.
- `test_smoke`: новые методы `MavsdkClient` существуют и async.
- `test_config`: новые env читаются с дефолтами и переопределяются.

## Дорожная карта (фазы 2–4 — отдельные спеки/планы)

Ведём той же веткой `feat/mavlink-bridge-seams` фазами; каждая подсистема получит свой
спек→план перед реализацией. Порядок выбран по зависимостям и риску:

1. **Фаза 1 (эта спека): швы** mission/offboard/params + egress reconnect.
2. **Фаза 2: app-публикатор команд.** Новый commands-модуль в `services/app`
   (schema-per-module, свой Postgres-роль): оператор → REST/gRPC → RabbitMQ
   `commands.mavlink`. Замыкает end-to-end путь команд, изолирован от внутренностей
   bridge, минимальный риск. *Идёт вторым — даёт реальный источник команд для швов.*
3. **Фаза 3: пул `mavsdk_server` на рой.** Много-борт адресация: инстанс на борт,
   discovery, маршрутизация телеметрии/команд по `aircraft_id`, compose scale до 50.
   Затрагивает `mavsdk_client`/`main`. *Идёт третьим — задаёт модель адресации, на
   которой держатся per-board стейт-машины (иначе их пришлось бы переделывать).*
4. **Фаза 4: боевые mission/offboard стейт-машины.** Мониторинг `mission_progress`/
   `in_air`, статусы (uploaded/active/paused/complete), фидбэк наружу, фоновое удержание
   offboard-setpoint. *Идёт последней — богатейшее поведение поверх много-борт модели
   и реального источника команд.*

## YAGNI / отложено (вне всех фаз пока)

- Mesh-ретрансляция между бортами.
- Синхронизация всех `PARAM_*` как стейта (только точечные get/set/get_all).
- gRPC-граница `app→bridge` (по decision #9, если понадобится синхронный control).

## Пример использования (поток фазы 1)

```
# оператор (вручную/будущий публикатор) кладёт в commands.mavlink:
{"aircraft_id":"1","command":"mission_upload","params":{"waypoints":[
  {"lat":61.0,"lon":69.0,"alt":100,"speed":12},
  {"lat":61.1,"lon":69.1,"alt":120}]}}
{"aircraft_id":"1","command":"mission_start","params":{}}
{"aircraft_id":"1","command":"param_set","params":{"name":"MPC_XY_VEL_MAX","value":12.0}}

# bridge консьюмит → MavsdkClient → mavsdk_server → борт.
# при разрыве ingestion /ws телеметрия буферится (deque 1000) и
# доливается после reconnect (backoff 0.5→1→2→…→30с).
```
