import pytest
from pydantic import ValidationError

from app.modules.commands.validation import UnknownCommand, validate_command


# Без параметров
def test_no_param_command_ok() -> None:
    assert validate_command("arm", {}) == {}


# Лишнее поле
def test_no_param_rejects_extra() -> None:
    with pytest.raises(ValidationError):
        validate_command("arm", {"x": 1})


# goto валиден
def test_goto_ok() -> None:
    out = validate_command("goto", {"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0})
    assert out == {"lat": 61.0, "lon": 69.0, "alt": 100.0, "yaw": 0.0}


# goto без поля
def test_goto_missing_field() -> None:
    with pytest.raises(ValidationError):
        validate_command("goto", {"lat": 61.0})


# goto лишнее поле
def test_goto_extra_field() -> None:
    with pytest.raises(ValidationError):
        validate_command("goto", {"lat": 61.0, "lon": 69.0, "alt": 1.0, "yaw": 0.0, "z": 9})


# offboard_velocity валиден
def test_offboard_velocity_ok() -> None:
    out = validate_command("offboard_velocity", {"north": 2.0, "east": 0.0, "down": 0.0, "yaw": 30.0})
    assert out == {"north": 2.0, "east": 0.0, "down": 0.0, "yaw": 30.0}


# mission_upload speed опускается
def test_mission_upload_ok() -> None:
    out = validate_command(
        "mission_upload",
        {"waypoints": [{"lat": 61.0, "lon": 69.0, "alt": 100.0}]},
    )
    assert out == {"waypoints": [{"lat": 61.0, "lon": 69.0, "alt": 100.0}]}


# mission_upload пустой список
def test_mission_upload_empty() -> None:
    with pytest.raises(ValidationError):
        validate_command("mission_upload", {"waypoints": []})


# param_set валиден
def test_param_set_ok() -> None:
    assert validate_command("param_set", {"name": "MPC_XY_VEL_MAX", "value": 12.0}) == {
        "name": "MPC_XY_VEL_MAX",
        "value": 12.0,
    }


# param_set строкой значение
def test_param_set_rejects_str_value() -> None:
    with pytest.raises(ValidationError):
        validate_command("param_set", {"name": "X", "value": "abc"})


# param_get без type
def test_param_get_omits_type() -> None:
    assert validate_command("param_get", {"name": "X"}) == {"name": "X"}


# Неизвестная команда
def test_unknown_command() -> None:
    with pytest.raises(UnknownCommand):
        validate_command("explode", {})
