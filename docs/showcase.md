# Showcase — как показать ВЕСЬ стек

Демо-сценарий для защиты: по каждому контейнеру — команда/URL, что он покажет и в каком он
статусе. Цель — за пару минут доказать, что **вся** инфра поднята и видна, и честно отметить,
что уже несёт нагрузку, а что — задел.

Легенда статусов: ✅ в деле · ⚠️ поднято, но без контента · 🅿️ зарезервировано (в коде пока не задействовано).

> Хостовые порты местами перевешены (заняты на машине): postgres — **5433**, ingestion — **18080**.
> Внутри docker-сети всё по дефолту (`postgres:5432`, `ingestion:8080`).

## 0. Один взгляд — всё ли живо
```bash
docker compose ps                       # все 11 контейнеров Up; postgres/redis/rabbitmq/app — healthy
```

## 1. Зажечь данные одним прогоном (заполняет метрики, очереди, БД)
```bash
B=localhost:8000
AID=$(curl -s -X POST $B/fleet/aircraft -H 'Content-Type: application/json' \
        -d '{"name":"Борт-1"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])')
curl -s $B/fleet/aircraft >/dev/null                                   # → метрика aircraft_online
curl -s -X POST $B/navigation/estimate -H 'Content-Type: application/json' \
     -d "{\"aircraft_id\":\"$AID\",\"baro_alt\":1200,\"radar_alt\":300,\"heading_imu\":90,\"speed_imu\":40,\"gnss_available\":false}"  # → TRN, gnss_loss++
curl -s -X POST $B/routes  -H 'Content-Type: application/json' \
     -d "{\"aircraft_id\":\"$AID\",\"name\":\"Доставка\",\"waypoints\":[[61,69,1200]]}" >/dev/null   # → запись в схему routes
curl -s -X POST $B/commands -H 'Content-Type: application/json' \
     -d "{\"aircraft_id\":\"$AID\",\"command\":\"goto\",\"params\":{\"lat\":61,\"lon\":69}}"          # → publish в commands.outbound
```

## 2. Прикладной слой

### app (FastAPI) ✅
- **Swagger:** http://localhost:8000/docs — все HTTP-эндпоинты, «Try it out».
- **WS-консоль:** http://localhost:8000/ws-docs — живой просмотр WebSocket-каналов (телеметрия, одиночный полёт, рой); OpenAPI их не описывает.
- **Health:** `curl -s localhost:8000/health` → `{"status":"ok"}`.
- **Метрики:** `curl -s localhost:8000/metrics/` (со слешем! `/metrics` отдаёт 307-редирект).

### ingestion (Go-шлюз) ✅
```bash
curl -s localhost:18080/healthz                       # → ok (наш Go-шлюз, не редактор на :8080)
docker logs ingestion | tail -3                       # «подключён к RabbitMQ», «слушаю :8080»
```
Поток борта (опционально, нужен websocat/wscat): `ws://localhost:18080/ws` — каждое сообщение
улетает в `telemetry.raw`.

### worker ✅
```bash
docker logs worker | tail -3                          # «слушаю очередь 'telemetry.raw'»
```

## 3. Хранилища

### postgres ✅ (схема-на-модуль + ролевая изоляция)
```bash
docker compose exec postgres psql -U fleet_role  -d bespilotki -c 'SELECT id,name,status FROM fleet.aircraft;'
docker compose exec postgres psql -U routes_role -d bespilotki -c 'SELECT id,name FROM routes.route;'
# Негативный тест изоляции (КЛЮЧЕВОЙ инвариант) — ждём отказ движка:
docker compose exec postgres psql -U fleet_role -d bespilotki -c 'SELECT * FROM routes.route LIMIT 1;'
# → ERROR: permission denied for schema routes
```

### rabbitmq ✅
- **UI:** http://localhost:15672 (`bespilotki`/`bespilotki`) → вкладка Queues.
```bash
docker exec rabbitmq rabbitmqctl list_queues name messages consumers
# telemetry.raw  → consumers=1 (worker);  commands.outbound → messages растут (борта-консьюмера нет — by design)
```

### redis ✅ (кэш горячего nav-состояния)
```bash
AID=uav-demo-$RANDOM
curl -s -X POST localhost:8000/navigation/estimate -H 'Content-Type: application/json' \
  -d "{\"aircraft_id\":\"$AID\",\"baro_alt\":1200,\"radar_alt\":300,\"heading_imu\":90,\"speed_imu\":40,\"gnss_available\":false}" >/dev/null
docker exec redis redis-cli get "nav:state:$AID"    # JSON последнего NavSolution
docker exec redis redis-cli keys 'nav:state:*'      # ключи живых бортов (TTL 30 c)
```
`navigation.estimate` пишет последнее решение в `nav:state:{id}`; telemetry-WS (`snapshot()`) отдаёт оператору
реальные состояния из Redis, а не синтетику.

### qdrant ✅ (TRN-релокализация)
- **Dashboard:** http://localhost:6333/dashboard
```bash
# коллекция засеяна синтетическим DEM при старте app (lifespan → build_demo)
curl -s localhost:6333/collections/terrain_fingerprints \
  | python3 -c 'import sys,json;d=json.load(sys.stdin)["result"];print("points:",d["points_count"])'   # ~1960
# демо-эндпоинт: профиль строки r=10 → top-1 = (10,40)
PROFILE=$(cd services/app && uv run python -c 'import numpy as np;cc=np.arange(160);d=np.sin(cc*(0.12+0.01*10))+0.6*np.sin(cc*(0.04+0.004*10)+2.0);print([round(float(x),4) for x in d[40:104]])')
curl -s -X POST localhost:8000/navigation/relocalize -H 'Content-Type: application/json' -d "{\"profile\":$PROFILE,\"k\":3}"
```
Глобальная релокализация по «отпечаткам рельефа» (z-норм. профиль рельефа, cosine). Также видно в Swagger.
Контекст — `docs/decisions.md` (#9), `docs/domain.md`, спека `docs/superpowers/specs/2026-06-22-redis-qdrant-design.md`.

## 4. Наблюдаемость

### prometheus ✅
- **UI:** http://localhost:9090 → Status → Targets (app/prometheus/rabbitmq = UP).
```bash
curl -s 'localhost:9090/api/v1/query?query=nav_solution_confidence' | python3 -m json.tool
curl -s 'localhost:9090/api/v1/query?query=gnss_loss_events_total'  | python3 -m json.tool
```

### loki + promtail ✅
```bash
curl -s 'localhost:3100/loki/api/v1/label/container/values' | python3 -m json.tool   # видны все контейнеры
# Логи приложения за 5 минут:
curl -s -G 'localhost:3100/loki/api/v1/query_range' \
     --data-urlencode 'query={container="app"}' --data-urlencode 'limit=5' | python3 -m json.tool
```

### grafana ✅
- **UI:** http://localhost:3000 (`admin`/`admin`).
- Datasources **Prometheus + Loki** (provisioning, фиксированные `uid`).
- **Дашборд «Полёт вслепую — обзор роя»** → http://localhost:3000/d/bespilotki-overview — 8 панелей:
  аппараты онлайн, потери ГНСС, отправлено команд, уверенность решения по бортам, ошибка позиции,
  rate команд по типам, логи `app` (Loki). Файл `infra/grafana/provisioning/dashboards/json/overview.json`
  (правишь → подхват ~10 c). Данные появляются после прогона §1.

## 5. Честная сводка «что используется»

| Контейнер | Статус | Чем доказать |
|---|---|---|
| app / ingestion / worker | ✅ | §2 |
| postgres | ✅ | §3, негативный тест изоляции |
| rabbitmq | ✅ | §3, очереди с трафиком |
| prometheus | ✅ | §4, targets UP + значения метрик |
| loki + promtail | ✅ | §4, логи всех контейнеров |
| grafana | ✅ | дашборд `bespilotki-overview` (8 панелей) + datasources |
| redis | ✅ | кэш `nav:state:{id}`, пишет `estimate`, читает WS |
| qdrant | ✅ | коллекция `terrain_fingerprints` засеяна, `POST /navigation/relocalize` |

**Весь стек задействован.** Подробности по каждому модулю — в `CLAUDE.md` соответствующей папки;
решения — в `docs/decisions.md`.

## 6. Тесты
```bash
cd services/app && uv sync
# интеграционные против живых redis/qdrant/postgres (skip, если контейнер недоступен)
uv run pytest -q                         # 9 passed
```
Покрытие: `StateCache` round-trip, `estimate`→Redis, `snapshot()`→кэш, TRN-релокализация top-K, демо-индекс,
эндпоинт `/relocalize`, smoke fleet/routes/health. Каркас — `services/app/tests/`.

## Демо-стенд «ИИдейные 3.0»

Поднимается автоматически: `docker-compose up`. Всё под одной организацией.

### Доступы (вход по `X-Access-Key`)

| Роль | ID | Ключ |
|---|---|---|
| Организация | org-iidea | `iidea-demo` |
| Капитан | cap-iidea | `iidea-captain` |
| Оператор 1 | op-iidea-1 | `iidea-op-1` |
| Оператор 2 | op-iidea-2 | `iidea-op-2` |
| Оператор 3 | op-iidea-3 | `iidea-op-3` |

### Карта борт → оператор → тайл → видео

| Борты | Оператор | Тайл | Видео |
|---|---|---|---|
| uav-1..4 | Оператор 1 | kavkaz_256_r256c256_std372_mountain | `/media/live/uav-1..4` |
| uav-5..8 | Оператор 2 | mountain_dem_256_r256c512_std486_mountain | `/media/live/uav-5..8` |
| uav-9..12 | Оператор 3 | altay_256_r1024c1536_std215_mountain | `/media/live/uav-9..12` |

По 2 борта на оператора патрулируют, по 2 ждут постановки миссии.

### Сценарий показа

1. Открой `http://localhost:8000/docs` (Swagger) и `http://localhost:8000/ws-docs` (WS-консоль).
2. Подключись к `WS /simulation/swarm/ws` — кадр `swarm` со всеми бортами на тайлах.
3. Поставь миссию: `POST /simulation/flights/uav-3/command` с
   `{"type": "goto", "waypoints": [{"row": 40, "col": 200}]}` — ответ содержит
   `route` (оптимальный путь по рельефу), борт летит, огибая горы.
4. Верни домой: `{"type": "rtl"}`. Останови: `{"type": "stop"}`.
5. Видео борта: `GET /media/live/uav-3` → WHEP/HLS URL.
6. Grafana — nav-error, GNSS-loss, борты онлайн (живой пайплайн телеметрии).

### URL-ы

- API/Swagger: `http://localhost:8000/docs`
- WS-консоль: `http://localhost:8000/ws-docs`
- Видео (WHEP): `http://localhost:18889/live/uav-1/whep`
- Видео (HLS): `http://localhost:18888/live/uav-1/index.m3u8`
- Grafana: `http://localhost:3000`
