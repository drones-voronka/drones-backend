import json

from metrics import nav_confidence, nav_position_error_m
from navcore import NavCore, position_error_m


# Обработка сообщения
def process_message(navcore: NavCore, body: bytes) -> dict | None:
    try:
        msg = json.loads(body)
        solved = navcore.solve(msg)
        aircraft_id = solved["aircraft_id"]
        nav_confidence.labels(aircraft=aircraft_id).set(solved["confidence"])
        truth = msg.get("truth")
        if truth:
            error = position_error_m(
                solved["lat"], solved["lon"], float(truth["lat"]), float(truth["lon"])
            )
            nav_position_error_m.labels(aircraft=aircraft_id).set(error)
        return solved
    except (ValueError, TypeError, KeyError):
        return None
