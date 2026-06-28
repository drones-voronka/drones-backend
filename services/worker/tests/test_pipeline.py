import json

from navcore import NavCore
from pipeline import process_message


# Корректное сообщение
def test_process_valid_message() -> None:
    msg = {
        "aircraft_id": "uav-1", "ts": 0.0, "gnss_available": True,
        "gnss": {"lat": 61.0, "lon": 69.0}, "truth": {"lat": 61.0, "lon": 69.0},
        "heading_imu": 0.0, "speed_imu": 0.0,
    }
    solved = process_message(NavCore(), json.dumps(msg).encode())
    assert solved is not None
    assert solved["source"] == "GNSS"
    assert solved["aircraft_id"] == "uav-1"


# Битый JSON
def test_process_bad_json_returns_none() -> None:
    assert process_message(NavCore(), b"not-json") is None


# Неполное сообщение
def test_process_incomplete_message_returns_none() -> None:
    assert process_message(NavCore(), b'{"ts": 1.0}') is None
