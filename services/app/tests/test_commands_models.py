from app.core.db import MODULE_DB
from app.modules.commands.models import CommandLog


# Регистрация модуля
def test_commands_module_registered() -> None:
    assert MODULE_DB["commands"] == ("commands_role", "commands", "commands")


# Схема таблицы
def test_command_log_table() -> None:
    assert CommandLog.__table__.schema == "commands"
    assert CommandLog.__tablename__ == "command_log"
    cols = set(CommandLog.__table__.columns.keys())
    assert cols == {"command_id", "aircraft_id", "command", "params", "status", "created_at"}
    assert list(CommandLog.__table__.primary_key.columns.keys()) == ["command_id"]
