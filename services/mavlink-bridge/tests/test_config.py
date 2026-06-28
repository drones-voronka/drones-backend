import os

from config import Config
from discovery import BoardInfo


# Дефолты
def test_from_env_defaults(monkeypatch) -> None:
    for key in (
        "MAVLINK_SYSTEM_ADDRESS", "INGESTION_WS_URL", "RABBITMQ_URL",
        "COMMANDS_QUEUE", "GNSS_MIN_FIX", "GNSS_MIN_SATELLITES",
    ):
        monkeypatch.delenv(key, raising=False)
    cfg = Config.from_env()
    assert cfg.system_address == "udpin://0.0.0.0:14540"
    assert cfg.commands_queue == "commands.mavlink"
    assert cfg.gnss_min_fix == 3
    assert cfg.gnss_min_satellites == 6


# Переопределение
def test_from_env_overrides(monkeypatch) -> None:
    monkeypatch.setenv("GNSS_MIN_SATELLITES", "9")
    monkeypatch.setenv("MAVLINK_SYSTEM_ADDRESS", "udpin://0.0.0.0:14541")
    cfg = Config.from_env()
    assert cfg.gnss_min_satellites == 9
    assert cfg.system_address == "udpin://0.0.0.0:14541"


# Egress-дефолты
def test_egress_defaults(monkeypatch) -> None:
    for key in ("EGRESS_BUFFER_SIZE", "EGRESS_BACKOFF_BASE", "EGRESS_BACKOFF_MAX"):
        monkeypatch.delenv(key, raising=False)
    cfg = Config.from_env()
    assert cfg.egress_buffer_size == 1000
    assert cfg.egress_backoff_base == 0.5
    assert cfg.egress_backoff_max == 30.0


# Egress-переопределение
def test_egress_overrides(monkeypatch) -> None:
    monkeypatch.setenv("EGRESS_BUFFER_SIZE", "50")
    monkeypatch.setenv("EGRESS_BACKOFF_MAX", "10.0")
    cfg = Config.from_env()
    assert cfg.egress_buffer_size == 50
    assert cfg.egress_backoff_max == 10.0


# Legacy-fallback
def test_boards_legacy_fallback(monkeypatch) -> None:
    monkeypatch.delenv("MAVLINK_BOARDS", raising=False)
    monkeypatch.delenv("MAVSDK_SERVER_BASE_PORT", raising=False)
    monkeypatch.setenv("MAVLINK_SYSTEM_ADDRESS", "udpin://0.0.0.0:14540")
    cfg = Config.from_env()
    assert cfg.boards == [BoardInfo("1", "udpin://0.0.0.0:14540", 50051)]


# Парсинг бортов
def test_boards_parsed(monkeypatch) -> None:
    monkeypatch.setenv("MAVLINK_BOARDS", "1@udpin://0.0.0.0:14540,2@udpin://0.0.0.0:14541")
    monkeypatch.delenv("MAVSDK_SERVER_BASE_PORT", raising=False)
    cfg = Config.from_env()
    assert cfg.boards == [
        BoardInfo("1", "udpin://0.0.0.0:14540", 50052),
        BoardInfo("2", "udpin://0.0.0.0:14541", 50053),
    ]


# Порт метрик
def test_metrics_port(monkeypatch) -> None:
    monkeypatch.delenv("METRICS_PORT", raising=False)
    assert Config.from_env().metrics_port == 9100
    monkeypatch.setenv("METRICS_PORT", "9111")
    assert Config.from_env().metrics_port == 9111
