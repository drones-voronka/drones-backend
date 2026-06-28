import secrets

from fastapi import Header, HTTPException

from licensing.config import settings


# Гейт админа
def require_admin(x_admin_token: str = Header(..., alias="X-Admin-Token")) -> None:
    if not secrets.compare_digest(x_admin_token, settings.admin_token):
        raise HTTPException(403, "неверный админ-токен")
