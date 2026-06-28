import hmac

from fastapi import Header, HTTPException

from app.core.config import settings


# Гейт внутренней службы
def require_internal(x_internal_secret: str = Header(..., alias="X-Internal-Secret")) -> None:
    if not hmac.compare_digest(x_internal_secret, settings.media_internal_secret):
        raise HTTPException(401, "неверный внутренний секрет")


# Пример использования
# _ = Depends(require_internal)
