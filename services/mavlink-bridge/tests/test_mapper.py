import math

from mavsdk.mission import MissionItem

from mapper import gnss_state, build_telemetry, build_mission_items


# 3D-фикс достаточен
def test_gnss_available_on_3d_fix() -> None:
    available, gnss = gnss_state(3, 8, 61.0, 69.0, min_fix=3, min_satellites=6)
    assert available is True
    assert gnss == {"lat": 61.0, "lon": 69.0}


# Нет фикса — недоступно
def test_gnss_unavailable_no_fix() -> None:
    available, gnss = gnss_state(1, 12, 61.0, 69.0, min_fix=3, min_satellites=6)
    assert available is False
    assert gnss is None


# Фикс есть, но мало спутников
def test_gnss_unavailable_few_satellites() -> None:
    available, gnss = gnss_state(3, 4, 61.0, 69.0, min_fix=3, min_satellites=6)
    assert available is False
    assert gnss is None


# Граница по спутникам
def test_gnss_boundary_satellites() -> None:
    available, _ = gnss_state(3, 6, 61.0, 69.0, min_fix=3, min_satellites=6)
    assert available is True


# Полный кадр с GNSS
def test_build_telemetry_with_gnss() -> None:
    msg = build_telemetry(
        aircraft_id="uav-1", ts=12.5, baro_alt=120.0, radar_alt=98.0,
        heading_imu=90.0, speed_imu=14.0, gnss_available=True,
        gnss={"lat": 61.0, "lon": 69.0}, truth={"lat": 61.0, "lon": 69.0},
    )
    assert msg["aircraft_id"] == "uav-1"
    assert msg["gnss_available"] is True
    assert msg["gnss"] == {"lat": 61.0, "lon": 69.0}
    assert msg["radar_alt"] == 98.0
    assert set(msg) == {
        "aircraft_id", "ts", "baro_alt", "radar_alt", "heading_imu",
        "speed_imu", "gnss_available", "gnss", "truth",
    }


# Кадр без GNSS и без truth
def test_build_telemetry_gnss_denied() -> None:
    msg = build_telemetry(
        aircraft_id="uav-2", ts=1.0, baro_alt=0.0, radar_alt=0.0,
        heading_imu=0.0, speed_imu=0.0, gnss_available=False, gnss=None,
    )
    assert msg["gnss"] is None
    assert msg["truth"] is None


# Точки в MissionItem
def test_build_mission_items_fields() -> None:
    items = build_mission_items(
        [{"lat": 61.0, "lon": 69.0, "alt": 100.0, "speed": 12.0}]
    )
    assert len(items) == 1
    it = items[0]
    assert it.latitude_deg == 61.0
    assert it.longitude_deg == 69.0
    assert it.relative_altitude_m == 100.0
    assert it.speed_m_s == 12.0
    assert it.is_fly_through is True
    assert it.camera_action == MissionItem.CameraAction.NONE
    assert it.vehicle_action == MissionItem.VehicleAction.NONE
    assert math.isnan(it.yaw_deg)


# Скорость по умолчанию
def test_build_mission_items_default_speed() -> None:
    items = build_mission_items(
        [{"lat": 1.0, "lon": 2.0, "alt": 50.0}], default_speed=8.0
    )
    assert items[0].speed_m_s == 8.0


# Пустой список
def test_build_mission_items_empty() -> None:
    assert build_mission_items([]) == []
