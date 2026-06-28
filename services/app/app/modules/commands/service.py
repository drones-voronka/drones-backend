import json
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.messaging import publisher
from app.core.metrics import commands_dispatched
from app.modules.commands.models import CommandLog
from app.modules.commands.schemas import CommandAck, CommandIn, CommandRecord
from app.modules.commands.validation import validate_command

COMMANDS_QUEUE = "commands.mavlink"


class PublishError(RuntimeError):
    """ОШИБКА ПУБЛИКАЦИИ КОМАНДЫ"""


# Пример использования
# raise PublishError("cmd-1")


# Отправка команды
async def dispatch(session: AsyncSession, payload: CommandIn) -> CommandAck:
    params = validate_command(payload.command, payload.params)
    command_id = f"cmd-{uuid.uuid4().hex[:8]}"
    record = CommandLog(
        command_id=command_id,
        aircraft_id=payload.aircraft_id,
        command=payload.command,
        params=params,
        status="queued",
    )
    session.add(record)
    await session.commit()
    body = json.dumps(
        {
            "command_id": command_id,
            "aircraft_id": payload.aircraft_id,
            "command": payload.command,
            "params": params,
        }
    ).encode()
    try:
        await publisher.publish(COMMANDS_QUEUE, body)
    except Exception as exc:
        raise PublishError(command_id) from exc
    commands_dispatched.labels(command=payload.command).inc()
    return CommandAck(
        command_id=command_id,
        aircraft_id=payload.aircraft_id,
        command=payload.command,
        accepted=True,
    )


# История команд
async def list_commands(session: AsyncSession, aircraft_id: str | None = None) -> list[CommandRecord]:
    stmt = select(CommandLog).order_by(CommandLog.created_at.desc())
    if aircraft_id is not None:
        stmt = stmt.where(CommandLog.aircraft_id == aircraft_id)
    result = await session.execute(stmt)
    return [CommandRecord.model_validate(row) for row in result.scalars().all()]


# Команда по ID
async def get_command(session: AsyncSession, command_id: str) -> CommandRecord | None:
    row = await session.get(CommandLog, command_id)
    if row is None:
        return None
    return CommandRecord.model_validate(row)
