from prometheus_client import Gauge

nav_position_error_m = Gauge(
    "nav_position_error_meters",
    "Ошибка оценки координат (оценка vs истина), метры",
    ["aircraft"],
)
nav_confidence = Gauge(
    "nav_solution_confidence",
    "Уверенность навигационного решения [0..1]",
    ["aircraft"],
)
