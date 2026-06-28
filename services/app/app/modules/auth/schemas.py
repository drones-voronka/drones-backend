from pydantic import BaseModel


class LoginIn(BaseModel):
    """ЗАПРОС ВХОДА ПО КЛЮЧУ"""

    key: str


class OrgBrief(BaseModel):
    """КРАТКАЯ КАРТОЧКА ОРГАНИЗАЦИИ"""

    id: str
    name: str


class AuthResult(BaseModel):
    """РЕЗУЛЬТАТ АУТЕНТИФИКАЦИИ"""

    token: str
    org: OrgBrief
    role: str


# Пример использования
# result = AuthResult(token="iidea-demo", org=OrgBrief(id="org-iidea", name="ИИдейные 3.0"), role="org")
