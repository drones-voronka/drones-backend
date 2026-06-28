from track import Track


# Шаг на восток
def test_step_moves_east() -> None:
    track = Track("uav-1", 0.0, 0.0, 90.0, 100.0)
    track.step(1.0)
    assert abs(track.lat) < 1e-9
    assert track.lon > 0.0


# Потеря GNSS
def test_message_hides_gnss_on_loss() -> None:
    track = Track("uav-1", 61.0, 69.0, 0.0, 10.0)
    msg = track.message(5.0, gnss_available=False)
    assert msg["gnss"] is None
    assert msg["gnss_available"] is False
    assert msg["truth"] == {"lat": 61.0, "lon": 69.0}


# Наличие GNSS
def test_message_includes_gnss_when_available() -> None:
    track = Track("uav-1", 61.0, 69.0, 0.0, 10.0)
    msg = track.message(0.0, gnss_available=True)
    assert msg["gnss"] == {"lat": 61.0, "lon": 69.0}
    assert msg["aircraft_id"] == "uav-1"
