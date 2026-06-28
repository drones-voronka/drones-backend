import os
from dataclasses import dataclass

from discovery import BoardInfo


# Чтение env
def _env(key: str, fallback: str) -> str:
    value = os.environ.get(key)
    return value if value else fallback


# Разбор состава роя
def _parse_boards(raw: str, base_port: int, fallback_address: str) -> list[BoardInfo]:
    raw = raw.strip()
    if not raw:
        return [BoardInfo("1", fallback_address, base_port)]
    boards: list[BoardInfo] = []
    for index, item in enumerate(raw.split(","), start=1):
        aircraft_id, _, address = item.strip().partition("@")
        boards.append(BoardInfo(aircraft_id.strip(), address.strip(), base_port + index))
    return boards


@dataclass(frozen=True)
class Config:
    """НАСТРОЙКИ MAVLINK-МОСТА"""

    system_address: str
    ingestion_ws_url: str
    rabbitmq_url: str
    commands_queue: str
    gnss_min_fix: int
    gnss_min_satellites: int
    egress_buffer_size: int
    egress_backoff_base: float
    egress_backoff_max: float
    boards: list[BoardInfo]
    mavsdk_server_base_port: int
    metrics_port: int

    # Сборка из окружения
    @classmethod
    def from_env(cls) -> "Config":
        system_address = _env("MAVLINK_SYSTEM_ADDRESS", "udpin://0.0.0.0:14540")
        base_port = int(_env("MAVSDK_SERVER_BASE_PORT", "50051"))
        return cls(
            system_address=system_address,
            ingestion_ws_url=_env("INGESTION_WS_URL", "ws://ingestion:8080/ws"),
            rabbitmq_url=_env("RABBITMQ_URL", "amqp://bespilotki:bespilotki@rabbitmq:5672/"),
            commands_queue=_env("COMMANDS_QUEUE", "commands.mavlink"),
            gnss_min_fix=int(_env("GNSS_MIN_FIX", "3")),
            gnss_min_satellites=int(_env("GNSS_MIN_SATELLITES", "6")),
            egress_buffer_size=int(_env("EGRESS_BUFFER_SIZE", "1000")),
            egress_backoff_base=float(_env("EGRESS_BACKOFF_BASE", "0.5")),
            egress_backoff_max=float(_env("EGRESS_BACKOFF_MAX", "30.0")),
            boards=_parse_boards(os.environ.get("MAVLINK_BOARDS", ""), base_port, system_address),
            mavsdk_server_base_port=base_port,
            metrics_port=int(_env("METRICS_PORT", "9100")),
        )


# Пример использования
cfg = Config.from_env()
print(cfg.ingestion_ws_url)
