from navcore import NavCore, position_error_m


# Сообщение GNSS
def _gnss(ts: float, lat: float, lon: float) -> dict:
    return {
        "aircraft_id": "uav-1", "ts": ts, "gnss_available": True,
        "gnss": {"lat": lat, "lon": lon}, "truth": {"lat": lat, "lon": lon},
        "heading_imu": 0.0, "speed_imu": 0.0,
    }


# Сообщение без GNSS
def _trn(ts: float, heading: float, speed: float) -> dict:
    return {
        "aircraft_id": "uav-1", "ts": ts, "gnss_available": False, "gnss": None,
        "truth": {"lat": 0.0, "lon": 0.0}, "heading_imu": heading, "speed_imu": speed,
    }


# Проброс GNSS
def test_gnss_passthrough() -> None:
    sol = NavCore().solve(_gnss(0.0, 61.0, 69.0))
    assert sol["source"] == "GNSS"
    assert sol["lat"] == 61.0 and sol["lon"] == 69.0
    assert sol["confidence"] == 0.98


# Счисление на север
def test_dead_reckoning_moves_north() -> None:
    core = NavCore()
    core.solve(_gnss(0.0, 61.0, 69.0))
    sol = core.solve(_trn(1.0, 0.0, 100.0))
    assert sol["source"] == "TRN"
    assert abs(sol["lat"] - (61.0 + 100.0 / 111_111.0)) < 1e-6
    assert abs(sol["lon"] - 69.0) < 1e-6


# Падение достоверности
def test_confidence_drops_on_gnss_loss() -> None:
    core = NavCore()
    core.solve(_gnss(0.0, 61.0, 69.0))
    sol = core.solve(_trn(1.0, 0.0, 10.0))
    assert abs(sol["confidence"] - 0.65) < 1e-9


# Без истории
def test_no_history_returns_zero() -> None:
    sol = NavCore().solve(_trn(0.0, 90.0, 50.0))
    assert sol["lat"] == 0.0 and sol["lon"] == 0.0
    assert sol["source"] == "TRN"
    assert sol["confidence"] == 0.3


# Нулевая ошибка
def test_position_error_zero_when_equal() -> None:
    assert position_error_m(61.0, 69.0, 61.0, 69.0) < 1e-6
