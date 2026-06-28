from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import session_dependency
from app.modules.audit import service as audit_service
from app.modules.commands import service
from app.modules.commands.schemas import CommandAck, CommandIn, CommandRecord
from app.modules.commands.validation import UnknownCommand
from app.modules.org.deps import Actor, require_operator

router = APIRouter(prefix="/commands", tags=["commands"])
get_session = session_dependency("commands")


# Отправка команды
@router.post("", response_model=CommandAck, summary="Отправить команду аппарату")
async def send_command(
    payload: CommandIn,
    actor: Actor = Depends(require_operator),
    session: AsyncSession = Depends(get_session),
):
    try:
        ack = await service.dispatch(session, payload)
    except (UnknownCommand, ValidationError) as exc:
        raise HTTPException(422, f"невалидная команда: {exc}")
    except service.PublishError as exc:
        raise HTTPException(502, f"шина недоступна: {exc}")
    await audit_service.record(
        actor, "command.send", "aircraft", payload.aircraft_id,
        {"command": payload.command, "command_id": ack.command_id},
    )
    return ack


# История команд
@router.get("", response_model=list[CommandRecord], summary="История команд")
async def list_commands(aircraft_id: str | None = None, session: AsyncSession = Depends(get_session)):
    return await service.list_commands(session, aircraft_id)


# Команда по ID
@router.get("/{command_id}", response_model=CommandRecord, summary="Команда по ID")
async def get_command(command_id: str, session: AsyncSession = Depends(get_session)):
    record = await service.get_command(session, command_id)
    if record is None:
        raise HTTPException(404, "Команда не найдена")
    return record
