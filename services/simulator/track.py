import math

_EARTH_M_PER_DEG = 111_111.0


class Track:
    """ГЕНЕРАТОР ТРЕКА ОДНОГО БОРТА"""

    def __init__(
        self, aircraft_id: str, lat: float, lon: float, heading: float, speed: float
    ) -> None:
        self.aircraft_id = aircraft_id
        self.lat = lat
        self.lon = lon
        self.heading = heading
        self.speed = speed

    # Шаг трека
    def step(self, dt: float) -> None:
        distance = self.speed * dt
        heading = math.radians(self.heading)
        self.lat += distance * math.cos(heading) / _EARTH_M_PER_DEG
        self.lon += distance * math.sin(heading) / (
            _EARTH_M_PER_DEG * math.cos(math.radians(self.lat))
        )

    # Сообщение телеметрии
    def message(self, ts: float, gnss_available: bool) -> dict:
        return {
            "aircraft_id": self.aircraft_id,
            "ts": ts,
            "baro_alt": 1200.0,
            "radar_alt": 300.0,
            "heading_imu": self.heading,
            "speed_imu": self.speed,
            "gnss_available": gnss_available,
            "gnss": {"lat": self.lat, "lon": self.lon} if gnss_available else None,
            "truth": {"lat": self.lat, "lon": self.lon},
        }


# Пример использования
# track = Track("uav-1", 61.0, 69.0, 90.0, 40.0)
# track.step(1.0)
# msg = track.message(1.0, gnss_available=True)
