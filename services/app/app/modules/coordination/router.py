from fastapi import APIRouter

from app.modules.coordination import service
from app.modules.coordination.schemas import TaskIn, TaskOut

router = APIRouter(prefix="/coordination", tags=["coordination"])


# Назначение задачи
@router.post("/tasks", response_model=TaskOut, summary="Назначить задачу аппарату")
async def assign_task(payload: TaskIn):
    return service.assign(payload)


# Список задач
@router.get("/tasks", response_model=list[TaskOut], summary="Список задач роя")
async def list_tasks():
    return service.list_all()
