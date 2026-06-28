import uuid

from app.modules.coordination.schemas import TaskIn, TaskOut

_TASKS: dict[str, TaskOut] = {}


# Назначение задачи
def assign(payload: TaskIn) -> TaskOut:
    task = TaskOut(
        id=f"task-{uuid.uuid4().hex[:6]}",
        aircraft_id=payload.aircraft_id,
        objective=payload.objective,
        status="assigned",
    )
    _TASKS[task.id] = task
    return task


# Список задач
def list_all() -> list[TaskOut]:
    return list(_TASKS.values())
