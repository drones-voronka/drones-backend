# CLAUDE.md — модуль telemetry

**Назначение.** WebSocket-поток телеметрии в браузер оператора: позиция, скорость, курс, источник навигации, уверенность — в реальном времени.

**Расположение.** `services/app/app/modules/telemetry/`

**БД.** Не использует — stateless.

**Эндпоинты.**
- `WebSocket /ws/telemetry` — раз в секунду шлёт `list[NavSolution]` из Redis-кэша (`snapshot()` → `state_cache.list_states()`), т.е. реальные состояния живых бортов (не синтетика). Пустой кэш → `[]`.

**Redis.** Читает `core/cache.py` (`state_cache`). Писатель — `navigation.estimate`.

**Метрики / RabbitMQ.** Не использует напрямую.

**Статус.** Источник — Redis-кэш горячего состояния. Полноценный real-time push (вместо опроса ключа) — через RabbitMQ `telemetry.solved` от `worker` (решение #9), не Redis pub/sub.

**Файлы.** `router.py` (`snapshot()` + WS-маршрут).
