# CLAUDE.md — сервис ingestion (Go)

**Назначение.** Высоконагруженный шлюз приёма телеметрии от роя. Держит тысячи конкурентных WebSocket-соединений (горутина на коннект) и ретранслирует сообщения в RabbitMQ. Это граница Go ↔ Python: Go тянет concurrency, Python — ML/логику.

**Расположение.** `services/ingestion/` (`main.go`, `go.mod`, `Dockerfile`). Модуль `github.com/bespilotki/ingestion`, Go 1.23.

**Эндпоинты.**
- `GET /healthz` — `ok` (порт `:8080`).
- `WebSocket /ws` — приём JSON-потока от борта; каждое сообщение публикуется в RabbitMQ как есть.

**RabbitMQ.** Публикует в очередь `telemetry.raw` (durable, persistent, `application/json`). Потребитель — `services/worker`. `connectRabbit()` ретраит подключение (до 30 попыток, 2 c).

**Зависимости.** `github.com/coder/websocket`, `github.com/rabbitmq/amqp091-go`.

**Инварианты.** Без бизнес-логики и без БД: только приём и publish. Любая обработка — за границей RabbitMQ (в `worker`/`navigation`).

**Скиллы.** Нетривиальная правка Go → сперва `golang-how-to` (см. корневой `CLAUDE.md`).
