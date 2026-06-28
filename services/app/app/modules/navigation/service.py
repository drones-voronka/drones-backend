from app.core.cache import state_cache
from app.core.metrics import gnss_loss_events, nav_confidence
from app.modules.navigation.schemas import NavSolution, TelemetryIn


# Оценка позиции
async def estimate(telemetry: TelemetryIn) -> NavSolution:
    if not telemetry.gnss_available:
        gnss_loss_events.labels(aircraft=telemetry.aircraft_id).inc()
        source, confidence = "TRN", 0.7
    else:
        source, confidence = "GNSS", 0.98

    nav_confidence.labels(aircraft=telemetry.aircraft_id).set(confidence)

    solution = NavSolution(
        aircraft_id=telemetry.aircraft_id,
        lat=0.0,
        lon=0.0,
        speed=telemetry.speed_imu,
        heading=telemetry.heading_imu,
        source=source,
        confidence=confidence,
    )
    await state_cache.set_state(telemetry.aircraft_id, solution.model_dump())
    return solution
