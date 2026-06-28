from prometheus_client import Counter, Gauge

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
aircraft_online = Gauge(
    "aircraft_online_total",
    "Количество аппаратов онлайн",
)
gnss_loss_events = Counter(
    "gnss_loss_events_total",
    "Число событий потери ГНСС",
    ["aircraft"],
)
commands_dispatched = Counter(
    "commands_dispatched_total",
    "Команд отправлено аппаратам",
    ["command"],
)
weather_upstream_errors = Counter(
    "weather_upstream_errors_total",
    "Ошибки обращения к OpenWeatherMap",
)
weather_requests = Counter(
    "weather_requests_total",
    "Запросов погоды по источнику",
    ["source"],
)
org_personnel_total = Gauge(
    "org_personnel_total",
    "Персонал организации по ролям",
    ["org", "role"],
)
org_drones_assigned_total = Gauge(
    "org_drones_assigned_total",
    "Закреплённых за операторами дронов в организации",
    ["org"],
)
org_parks_available_total = Gauge(
    "org_parks_available_total",
    "Доступных парков организации",
    ["org"],
)
audit_events_total = Counter(
    "audit_events_total",
    "Событий аудита записано",
    ["action", "actor_role"],
)
audit_emit_failures_total = Counter(
    "audit_emit_failures_total",
    "Сбоев записи аудита",
)
media_recordings_total = Counter(
    "media_recordings_total",
    "Записей видео зарегистрировано",
    ["aircraft"],
)
media_snapshots_total = Counter(
    "media_snapshots_total",
    "Снапшотов снято",
    ["aircraft"],
)
media_active_streams = Gauge(
    "media_active_streams",
    "Активных живых потоков",
)
media_upload_failures_total = Counter(
    "media_upload_failures_total",
    "Сбоев заливки медиа в S3",
)
swarm_drones_active = Gauge(
    "swarm_drones_active",
    "Активных бортов в рое",
)
trn_solves_inflight = Gauge(
    "trn_solves_inflight",
    "Параллельных TRN-solve в полёте",
)
