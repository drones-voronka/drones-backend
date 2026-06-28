from datetime import datetime, timezone

from app.modules.commands.schemas import CommandAck, CommandIn, CommandRecord


# Пустые params
def test_command_in_defaults() -> None:
    data = CommandIn(aircraft_id="uav-1", command="arm")
    assert data.params == {}


# Подтверждение
def test_command_ack() -> None:
    ack = CommandAck(command_id="cmd-1", aircraft_id="uav-1", command="arm", accepted=True)
    assert ack.accepted is True


# Запись из ORM-объекта
def test_command_record_from_attributes() -> None:
    class _Row:
        command_id = "cmd-1"
        aircraft_id = "uav-1"
        command = "goto"
        params = {"lat": 61.0}
        status = "queued"
        created_at = datetime(2026, 6, 23, tzinfo=timezone.utc)

    rec = CommandRecord.model_validate(_Row())
    assert rec.command_id == "cmd-1"
    assert rec.status == "queued"
    assert rec.params == {"lat": 61.0}
