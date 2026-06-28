// ingestion — высоконагруженный шлюз приёма телеметрии от роя БПЛА.
//
// Почему Go: тысячи конкурентных соединений (WS/UDP), mesh-ретрансляция — это
// IO-bound массовая конкурентность, родная стихия goroutine. Тяжёлая аналитика
// (TRN, DEM) живёт в Python-воркере; связь — через RabbitMQ.
//
// Поток: дрон → WebSocket /ws → очередь telemetry.raw → Python-воркер.
package main

import (
	"context"
	"log"
	"net/http"
	"os"
	"time"

	"github.com/coder/websocket"
	amqp "github.com/rabbitmq/amqp091-go"
)

const telemetryQueue = "telemetry.raw"

type gateway struct {
	channel *amqp.Channel
}

func main() {
	rabbitURL := getenv("RABBITMQ_URL", "amqp://bespilotki:bespilotki@rabbitmq:5672/")

	conn := connectRabbit(rabbitURL)
	defer conn.Close()

	ch, err := conn.Channel()
	if err != nil {
		log.Fatalf("[ingestion] не удалось открыть канал: %v", err)
	}
	defer ch.Close()

	if _, err := ch.QueueDeclare(telemetryQueue, true, false, false, false, nil); err != nil {
		log.Fatalf("[ingestion] declare queue: %v", err)
	}

	gw := &gateway{channel: ch}

	mux := http.NewServeMux()
	mux.HandleFunc("/healthz", func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte("ok"))
	})
	mux.HandleFunc("/ws", gw.handleWS)

	addr := ":8080"
	log.Printf("[ingestion] слушаю %s, очередь %q", addr, telemetryQueue)
	if err := http.ListenAndServe(addr, mux); err != nil {
		log.Fatalf("[ingestion] http: %v", err)
	}
}

// handleWS принимает поток JSON-сообщений телеметрии от одного аппарата
// и публикует каждое в RabbitMQ. Каждое соединение = своя goroutine (net/http).
func (g *gateway) handleWS(w http.ResponseWriter, r *http.Request) {
	conn, err := websocket.Accept(w, r, nil)
	if err != nil {
		log.Printf("[ingestion] ws accept: %v", err)
		return
	}
	defer conn.CloseNow()

	ctx := r.Context()
	for {
		_, data, err := conn.Read(ctx)
		if err != nil {
			return // соединение закрыто
		}
		pubCtx, cancel := context.WithTimeout(ctx, 2*time.Second)
		err = g.channel.PublishWithContext(pubCtx, "", telemetryQueue, false, false,
			amqp.Publishing{
				ContentType:  "application/json",
				DeliveryMode: amqp.Persistent,
				Body:         data,
			})
		cancel()
		if err != nil {
			log.Printf("[ingestion] publish: %v", err)
		}
	}
}

// connectRabbit повторяет попытки — RabbitMQ может подниматься дольше шлюза.
func connectRabbit(url string) *amqp.Connection {
	for attempt := 1; ; attempt++ {
		conn, err := amqp.Dial(url)
		if err == nil {
			log.Printf("[ingestion] подключён к RabbitMQ")
			return conn
		}
		if attempt > 30 {
			log.Fatalf("[ingestion] RabbitMQ недоступен: %v", err)
		}
		log.Printf("[ingestion] жду RabbitMQ (попытка %d): %v", attempt, err)
		time.Sleep(2 * time.Second)
	}
}

func getenv(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}
