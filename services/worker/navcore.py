import math
import time

_EARTH_M_PER_DEG = 111_111.0
_GNSS_CONF = 0.98
_TRN_START_CONF = 0.7
_TRN_DECAY = 0.05
_TRN_MIN_CONF = 0.2
_NO_FIX_CONF = 0.3


class NavCore:
    """СЧЁТ ПОЗИЦИИ БЕЗ ГНСС"""

    def __init__(self) -> None:
        self._last: dict[str, dict] = {}

    # Решение по борту
    def solve(self, msg: dict) -> dict:
        aircraft_id = msg["aircraft_id"]
        ts = float(msg.get("ts", time.time()))
        if msg.get("gnss_available") and msg.get("gnss"):
            lat = float(msg["gnss"]["lat"])
            lon = float(msg["gnss"]["lon"])
            source, confidence = "GNSS", _GNSS_CONF
        else:
            lat, lon, source, confidence = self._dead_reckon(aircraft_id, msg, ts)
        self._last[aircraft_id] = {"lat": lat, "lon": lon, "ts": ts, "conf": confidence}
        return {
            "aircraft_id": aircraft_id,
            "lat": lat,
            "lon": lon,
            "speed": float(msg.get("speed_imu", 0.0)),
            "heading": float(msg.get("heading_imu", 0.0)),
            "source": source,
            "confidence": confidence,
            "ts": ts,
        }

    # Счисление пути
    def _dead_reckon(
        self, aircraft_id: str, msg: dict, ts: float
    ) -> tuple[float, float, str, float]:
        prev = self._last.get(aircraft_id)
        if prev is None:
            return 0.0, 0.0, "TRN", _NO_FIX_CONF
        dt = max(0.0, ts - prev["ts"])
        distance = float(msg.get("speed_imu", 0.0)) * dt
        heading = math.radians(float(msg.get("heading_imu", 0.0)))
        dlat = distance * math.cos(heading) / _EARTH_M_PER_DEG
        dlon = distance * math.sin(heading) / (
            _EARTH_M_PER_DEG * math.cos(math.radians(prev["lat"]))
        )
        base = min(prev["conf"], _TRN_START_CONF)
        confidence = max(_TRN_MIN_CONF, base - _TRN_DECAY)
        return prev["lat"] + dlat, prev["lon"] + dlon, "TRN", confidence


# Дистанция гаверсинуса
def position_error_m(lat: float, lon: float, truth_lat: float, truth_lon: float) -> float:
    radius = 6_371_000.0
    p1, p2 = math.radians(lat), math.radians(truth_lat)
    dphi = math.radians(truth_lat - lat)
    dlmb = math.radians(truth_lon - lon)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


# Пример использования
# core = NavCore()
# solved = core.solve(
#     {"aircraft_id": "uav-1", "ts": 0.0, "gnss_available": True,
#      "gnss": {"lat": 61.0, "lon": 69.0}, "heading_imu": 90.0, "speed_imu": 40.0}
# )
