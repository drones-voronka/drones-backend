import inspect as _inspect

from mavsdk_client import MavsdkClient

import main as bridge_main


# Контракт методов клиента
def test_client_exposes_command_methods() -> None:
    for name in ("arm", "disarm", "takeoff", "land", "return_to_launch", "goto", "telemetry"):
        assert hasattr(MavsdkClient, name)
        assert _inspect.iscoroutinefunction(getattr(MavsdkClient, name)) or _inspect.isasyncgenfunction(
            getattr(MavsdkClient, name)
        )


# Точки входа оркестрации
def test_main_entrypoints_exist() -> None:
    for name in ("handle_message", "run_commands", "main"):
        assert _inspect.iscoroutinefunction(getattr(bridge_main, name))


# Контракт швов клиента
def test_client_exposes_seam_methods() -> None:
    import inspect as _i

    from mavsdk_client import MavsdkClient

    names = (
        "mission_upload", "mission_start", "mission_pause", "mission_clear",
        "offboard_start", "offboard_stop", "offboard_position", "offboard_velocity",
        "param_set", "param_get", "param_get_all",
    )
    for name in names:
        assert hasattr(MavsdkClient, name)
        assert _i.iscoroutinefunction(getattr(MavsdkClient, name))
