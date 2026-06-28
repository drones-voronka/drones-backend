# Spec — интеграция Redis и Qdrant + тест-каркас

**Дата:** 2026-06-22 · **Статус:** одобрено к реализации

## Цель
Дать Redis и Qdrant реальную работу в проекте (сейчас оба подняты, но в коде не задействованы)
и закрыть их интеграционными тестами. Заодно — поднять с нуля pytest-каркас (тестов в проекте нет).

## Решения и границы
- **Redis = кэш горячего nav-состояния.** Последнее `NavSolution` на борт. Не pub/sub.
- **Qdrant = TRN-релокализация** (решение #9): ANN по «отпечаткам рельефа», `relocalize(profile) → кандидаты`.
- **Push-нотификации (когда понадобятся) идут на RabbitMQ, не на Redis pub/sub.** Redis умеет «последнее
  значение» (кэш), RabbitMQ — «сообщи об изменении» (шина, основная async-граница, решение #5). Будущий
  путь: `worker → RabbitMQ telemetry.solved → app-consumer → обновляет Redis + пушит в WS`. В текущем срезе
  писатель (`navigation.estimate`) и читатель (WS) — один процесс `app`, кросс-процессного push нет → опрос ключа.
- **Весь код — в сервисе `app`, один pytest-suite.** Не плодим второй каркас в `worker`. Тяжёлый stateful
  particle-filter уедет в `worker` за gRPC позже (решение #9); сюда кладём тонкий stateless-срез — это дом
  модуля `navigation`.
- **YAGNI (не сейчас):** Redis pub/sub, gRPC `app→worker`, перенос в `worker`, обучаемый эмбеддер.

## Компоненты

### 1. `core/cache.py` — `StateCache`
Асинхронная обёртка над `redis.asyncio` (клиент уже в зависимостях app). Хранит JSON `NavSolution` по
ключу `nav:state:{aircraft_id}` с TTL (например 30 c — «онлайн»-состояние). Методы:
- `set_state(aircraft_id: str, solution: dict) -> None`
- `get_state(aircraft_id: str) -> dict | None`
- `list_states() -> list[dict]` (скан по `nav:state:*`)
- `connect()` / `close()` — lifecycle, по образцу `messaging.Publisher`.
Глобальный `state_cache = StateCache()`; в `main.lifespan` — `connect()` на старте, `close()` на стопе.

### 2. `modules/navigation/service.py` — запись состояния
`estimate()` остаётся синхронной по сигнатуре расчёта, но после вычисления `NavSolution` пишет его в кэш.
Так как `estimate` вызывается из async-роутера — делаем функцию `async` и `await state_cache.set_state(...)`.
Метрики (`gnss_loss`, `nav_confidence`) — без изменений.

### 3. `modules/telemetry/router.py` — реальный WS
Вместо синтетического словаря: каждую секунду читает `state_cache.list_states()` и шлёт оператору реальные
состояния. Если кэш пуст — шлёт `[]` (панель показывает «нет данных»), без падения.

### 4. `modules/navigation/terrain.py` — `TerrainIndex`
TRN-релокализация поверх Qdrant (`qdrant-client` уже в deps; добавляем `numpy`).
- Коллекция `terrain_fingerprints`, вектор size **64**, distance **Cosine**.
- Дескриптор: 1D-профиль рельефа фиксированной длины 64, **z-нормализованный** (вычесть mean, поделить std)
  — инвариантность к биасу высоты; cosine на z-норме ≈ корреляция профилей.
- `build(dem: np.ndarray, step: int) -> int` — нарезает профили по DEM, грузит в коллекцию с
  `payload={lat, lon}` (здесь — индексы/координаты ячеек), возвращает число точек.
- `relocalize(profile: list[float], k: int = 5) -> list[Candidate]` — z-норм. запрос → ANN top-K →
  `[{lat, lon, score}]`.
- Синтетический DEM генерируется детерминированно (numpy с фиксированным seed) — для демо и тестов.

### 5. `modules/navigation/router.py` — демо-эндпоинт + await
`POST /navigation/relocalize` (`RelocalizeIn{profile: list[float], k?: int}` → `list[Candidate]`).
Виден в Swagger; стыкуется с будущим gRPC `app→worker` (решение #9).
Так как `estimate()` стал `async` — обработчик `/estimate` меняем на `await service.estimate(telemetry)`.

## Потоки данных
```
estimate(telemetry) → NavSolution ──set nav:state:{id}──> Redis
                                                            │ list_states()
оператор <── WS /ws/telemetry ── app(telemetry) ───────────┘

POST /navigation/relocalize ─ profile ─> TerrainIndex ─ Qdrant ANN ─> [{lat,lon,score}]
синтетический DEM (numpy seed) ──build──> коллекция terrain_fingerprints
```

## Тесты — `services/app/tests/`
Каркас с нуля: dev-зависимости `pytest`, `pytest-asyncio`, `httpx`. **Стиль — интеграционные против живых
контейнеров** (redis://localhost:6379, qdrant http://localhost:6333): убедительно для демо, без mock-дрейфа.
Каждый тест на внешний сервис — со `skip`, если контейнер недоступен (guard-фикстура).

| # | Тест | Проверяет |
|---|---|---|
| 1 | `test_cache.py::test_roundtrip` | `set_state`→`get_state`→`list_states` round-trip в Redis |
| 2 | `test_navigation.py::test_estimate_writes_cache` | `POST /navigation/estimate` → состояние появилось в Redis |
| 3 | `test_terrain.py::test_relocalize_topk` | индексируем синтетику; шумный профиль известной точки → она в top-K |
| 4 | `test_navigation.py::test_relocalize_endpoint` | `POST /navigation/relocalize` отдаёт кандидатов |
| 5 | `test_smoke.py` | fleet/routes/navigation existing-эндпоинты живы (httpx) |

Изоляция тестов: уникальные `aircraft_id`/коллекции на прогон, очистка ключей `nav:state:*` тест-данных и
тестовой коллекции Qdrant в teardown. Чужие данные не трогаем.

## Влияние на существующее
- `pyproject.toml` (app): + `numpy`; dev-группа + `pytest`/`pytest-asyncio`/`httpx`.
- `main.py`: lifespan — `state_cache.connect()/close()`.
- `core/config.py`: `redis_url`, `qdrant_url` уже есть — используем.
- `docs/showcase.md`: redis/qdrant 🅿️ → ✅.
- Стиль кода — строгий стандарт проекта (комментарии 1–3 слова, UPPERCASE-докстринг, пример в конце класса).

## Критерии готовности
1. `docker compose up` → `pytest` в `app` зелёный (при поднятых redis/qdrant).
2. `POST /navigation/estimate` пишет в Redis; `GET nav:state:{id}` непустой; WS отдаёт реальные состояния.
3. `POST /navigation/relocalize` возвращает кандидатов; коллекция `terrain_fingerprints` непуста.
4. Негативный инвариант: тесты `skip` (не падают) при отсутствии контейнеров.
