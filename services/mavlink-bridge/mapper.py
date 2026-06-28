from mavsdk.mission import MissionItem


# Решение по GNSS
def gnss_state(
    fix_type: int,
    num_satellites: int,
    lat: float,
    lon: float,
    *,
    min_fix: int,
    min_satellites: int,
) -> tuple[bool, dict | None]:
    available = fix_type >= min_fix and num_satellites >= min_satellites
    if available:
        return True, {"lat": lat, "lon": lon}
    return False, None


# Сборка телеметрии
def build_telemetry(
    *,
    aircraft_id: str,
    ts: float,
    baro_alt: float,
    radar_alt: float,
    heading_imu: float,
    speed_imu: float,
    gnss_available: bool,
    gnss: dict | None,
    truth: dict | None = None,
) -> dict:
    return {
        "aircraft_id": aircraft_id,
        "ts": ts,
        "baro_alt": baro_alt,
        "radar_alt": radar_alt,
        "heading_imu": heading_imu,
        "speed_imu": speed_imu,
        "gnss_available": gnss_available,
        "gnss": gnss,
        "truth": truth,
    }


# Сборка миссии
def build_mission_items(
    waypoints: list[dict], *, default_speed: float = float("nan")
) -> list[MissionItem]:
    nan = float("nan")
    return [
        MissionItem(
            wp["lat"],
            wp["lon"],
            wp["alt"],
            wp.get("speed", default_speed),
            True,
            nan,
            nan,
            MissionItem.CameraAction.NONE,
            nan,
            nan,
            nan,
            nan,
            nan,
            MissionItem.VehicleAction.NONE,
        )
        for wp in waypoints
    ]
