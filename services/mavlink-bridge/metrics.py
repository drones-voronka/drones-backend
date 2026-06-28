from prometheus_client import REGISTRY, CollectorRegistry, Counter, Gauge, start_http_server


class BridgeMetrics:
    """МЕТРИКИ ПУЛА МОСТА"""

    # Инициализация метрик
    def __init__(self, registry: CollectorRegistry | None = None) -> None:
        registry = registry if registry is not None else REGISTRY
        self._connected = Gauge(
            "mavlink_board_connected",
            "Подключён ли борт",
            ["aircraft_id"],
            registry=registry,
        )
        self._misses = Counter(
            "mavlink_routing_misses_total",
            "Промахи маршрутизации команд",
            registry=registry,
        )

    # Статус подключения
    def set_connected(self, aircraft_id: str, connected: bool) -> None:
        self._connected.labels(aircraft_id=aircraft_id).set(1.0 if connected else 0.0)

    # Промах маршрута
    def routing_miss(self) -> None:
        self._misses.inc()


# Пример использования
# metrics = BridgeMetrics()
# metrics.set_connected("1", True)


# Старт экспортёра
def start_metrics_server(port: int) -> None:
    start_http_server(port)
