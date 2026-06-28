from fastapi import Depends, HTTPException

from app.modules.org.deps import Actor, current_actor


# Гейт смотрящего
def require_viewer(actor: Actor = Depends(current_actor)) -> Actor:
    if actor.role not in ("org", "captain"):
        raise HTTPException(403, "журнал доступен организации или капитану")
    return actor


# Пример использования
# actor = Depends(require_viewer)
