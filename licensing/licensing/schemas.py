from datetime import datetime

from pydantic import BaseModel, ConfigDict


class LicenseCreate(BaseModel):
    """ЗАПРОС СОЗДАНИЯ ЛИЦЕНЗИИ"""

    org_id: str
    org_name: str


# Пример использования
# LicenseCreate(org_id="org-mchs", org_name="МЧС")


class LicenseOut(BaseModel):
    """ЛИЦЕНЗИЯ ДЛЯ ОТВЕТА"""

    model_config = ConfigDict(from_attributes=True)

    key: str
    org_id: str
    org_name: str
    status: str
    created_at: datetime
    revoked_at: datetime | None = None


# Пример использования
# LicenseOut.model_validate(license_orm)


class ActivateIn(BaseModel):
    """ЗАПРОС АКТИВАЦИИ ЛИЦЕНЗИИ"""

    key: str


# Пример использования
# ActivateIn(key="abc")


class ActivateOut(BaseModel):
    """ОТВЕТ АКТИВАЦИИ ЛИЦЕНЗИИ"""

    license: str


# Пример использования
# ActivateOut(license="eyJ...")
