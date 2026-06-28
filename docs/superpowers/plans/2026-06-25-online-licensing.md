# Онлайн-лицензирование — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Вендорский лицензионный сервер (`licensing/`), выдающий и проверяющий ключи организаций, плюс крошечный клиент в GCS, который онлайн подтверждает лицензию деплоя и работает с grace-периодом при недоступности сервера.

**Architecture:** Две стороны с нулевой кодовой связностью. `licensing/` (корень репо) — самодостаточный FastAPI на SQLite, подписывает лицензии приватным ключом Ed25519. GCS (`services/app`) хранит публичный ключ, периодически дёргает `/activate`, верифицирует подписанный JWT локально и блокирует API, когда токен протух за grace. Связь только по контракту: HTTP `/activate`, формат EdDSA-JWT, пара ключей.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy (async), aiosqlite, PyJWT[crypto] (EdDSA/Ed25519), cryptography, httpx, pytest + pytest-asyncio, uv.

## Global Constraints

- Python `>=3.11`, типы обязательны, стиль PEP 8 + ruff (корневой `CLAUDE.md`).
- **Комментарии:** над каждой функцией — 1–3 слова по-русски; внутри класса — один UPPERCASE-докстринг 3–5 слов; в конце класса — пример использования. Других комментариев нет.
- **Нулевая кодовая связность:** `licensing/` НЕ импортирует ничего из `services/app` и наоборот. Общего пакета нет.
- **Лицензия одна на деплой.** Гейт глобальный, отключаемый флагом `LICENSE_ENABLED` (по умолчанию `false`, чтобы не ломать существующие тесты).
- **Крипто:** Ed25519, JWT `alg=EdDSA`, заголовок `kid`. Приватный ключ только на сервере; в GCS только публичный.
- **Токен лицензии бессрочный-до-отзыва:** `exp` в токене = время выдачи + `GRACE_TTL` (это lease/grace, а не срок подписки).
- `Organization.license_key` в схеме `org` НЕ трогаем.

---

## Файловая структура

**Новый сервис `licensing/` (корень репо):**
- `licensing/pyproject.toml` — зависимости сервера.
- `licensing/.env.example` — пример конфигурации вендора.
- `licensing/Dockerfile` — контейнер сервера.
- `licensing/README.md` — как поднять standalone, keygen, выдать/отозвать ключ.
- `licensing/licensing/__init__.py` — пакет.
- `licensing/licensing/config.py` — `Settings` (DSN, admin-токен, grace, путь к приватному ключу).
- `licensing/licensing/keygen.py` — CLI генерации пары Ed25519.
- `licensing/licensing/signing.py` — подпись лицензии (EdDSA-JWT).
- `licensing/licensing/db.py` — `Base`, engine, sessionmaker, `init_db`.
- `licensing/licensing/models.py` — модель `License`.
- `licensing/licensing/schemas.py` — Pydantic-схемы.
- `licensing/licensing/service.py` — create/list/revoke/activate + исключения.
- `licensing/licensing/deps.py` — гейт админ-токена.
- `licensing/licensing/router.py` — admin + activate роутеры.
- `licensing/licensing/main.py` — сборка FastAPI + lifespan.
- `licensing/tests/conftest.py` — фикстуры (ключи, БД, клиент).
- `licensing/tests/test_signing.py`, `test_service.py`, `test_router.py`.

**Сторона GCS (`services/app`):**
- Modify `services/app/pyproject.toml` — добавить `pyjwt[crypto]`.
- Modify `services/app/app/core/config.py` — настройки лицензии.
- Create `services/app/app/core/licensing_client.py` — `LicenseGuard` + глобальный `license_guard`.
- Modify `services/app/app/main.py` — middleware-гейт + запуск/останов refresh-таски.
- Create `services/app/tests/test_licensing_client.py` — юнит-тесты гарда.
- Create `services/app/tests/test_licensing_gate.py` — тест middleware.
- Modify `.env.example` (корень) — env лицензии для заказчика.
- Create `licensing/licensing/CLAUDE.md` и заметка в `docs/`.

---

# Фаза A — вендорский сервер `licensing/`

### Task A1: Скелет проекта + конфиг + keygen

**Files:**
- Create: `licensing/pyproject.toml`
- Create: `licensing/licensing/__init__.py`
- Create: `licensing/licensing/config.py`
- Create: `licensing/licensing/keygen.py`
- Create: `licensing/.env.example`
- Test: `licensing/tests/test_keygen.py`

**Interfaces:**
- Produces: `licensing.config.settings` со свойством `private_key: str` (PEM-содержимое); поля `database_url: str`, `admin_token: str`, `grace_ttl: int`, `private_key_path: str`.
- Produces: `licensing.keygen.generate() -> tuple[str, str]` (private_pem, public_pem); `licensing.keygen.main() -> None`.

- [ ] **Step 1: Создать `licensing/pyproject.toml`**

```toml
[project]
name = "licensing-server"
version = "0.1.0"
description = "Вендорский лицензионный сервер (онлайн-лицензирование GCS)"
requires-python = ">=3.11"
dependencies = [
    "fastapi==0.115.6",
    "uvicorn[standard]==0.34.0",
    "pydantic==2.10.4",
    "pydantic-settings==2.7.1",
    "sqlalchemy[asyncio]==2.0.36",
    "aiosqlite==0.20.0",
    "pyjwt[crypto]==2.10.1",
    "prometheus-client==0.21.1",
]

[dependency-groups]
dev = [
    "pytest==8.3.4",
    "pytest-asyncio==0.25.2",
    "httpx==0.28.1",
]

[tool.pytest.ini_options]
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "function"
testpaths = ["tests"]
pythonpath = ["."]

[tool.uv]
package = false
```

- [ ] **Step 2: Создать пакет и конфиг**

`licensing/licensing/__init__.py` — пустой файл.

`licensing/licensing/config.py`:

```python
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """КОНФИГУРАЦИЯ ЛИЦЕНЗИОННОГО СЕРВЕРА"""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite+aiosqlite:///./licensing.db"
    admin_token: str = "change-me"
    grace_ttl: int = 259200
    private_key_path: str = "keys/private.pem"

    # Приватный ключ
    @property
    def private_key(self) -> str:
        return Path(self.private_key_path).read_text()


# Пример использования
settings = Settings()
```

- [ ] **Step 3: Написать падающий тест keygen**

`licensing/tests/test_keygen.py`:

```python
from cryptography.hazmat.primitives.serialization import load_pem_private_key, load_pem_public_key

from licensing.keygen import generate


# Генерация даёт валидную пару
def test_generate_returns_loadable_pair() -> None:
    priv_pem, pub_pem = generate()
    assert "PRIVATE KEY" in priv_pem
    assert "PUBLIC KEY" in pub_pem
    assert load_pem_private_key(priv_pem.encode(), password=None) is not None
    assert load_pem_public_key(pub_pem.encode()) is not None
```

- [ ] **Step 4: Запустить тест — убедиться, что падает**

Run: `cd licensing && uv run pytest tests/test_keygen.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'licensing.keygen'`

- [ ] **Step 5: Реализовать keygen**

`licensing/licensing/keygen.py`:

```python
import argparse
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


# Генерация пары
def generate() -> tuple[str, str]:
    priv = Ed25519PrivateKey.generate()
    priv_pem = priv.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    pub_pem = priv.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode()
    return priv_pem, pub_pem


# Точка входа
def main() -> None:
    parser = argparse.ArgumentParser(description="Генерация пары ключей Ed25519")
    parser.add_argument("--out-dir", default="keys")
    args = parser.parse_args()
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    priv, pub = generate()
    (out / "private.pem").write_text(priv)
    (out / "public.pem").write_text(pub)
    print(f"ключи записаны в {out}/")


if __name__ == "__main__":
    main()
```

- [ ] **Step 6: Создать `licensing/.env.example`**

```dotenv
DATABASE_URL=sqlite+aiosqlite:///./licensing.db
ADMIN_TOKEN=change-me
GRACE_TTL=259200
PRIVATE_KEY_PATH=keys/private.pem
```

- [ ] **Step 7: Запустить тест — убедиться, что проходит**

Run: `cd licensing && uv run pytest tests/test_keygen.py -v`
Expected: PASS

- [ ] **Step 8: Коммит**

```bash
git add licensing/pyproject.toml licensing/licensing/__init__.py licensing/licensing/config.py licensing/licensing/keygen.py licensing/.env.example licensing/tests/test_keygen.py
git commit -m "feat(licensing): скелет сервера, конфиг и keygen Ed25519"
```

---

### Task A2: Подпись лицензии (EdDSA-JWT)

**Files:**
- Create: `licensing/licensing/signing.py`
- Test: `licensing/tests/test_signing.py`

**Interfaces:**
- Consumes: `licensing.config.settings.private_key`, `settings.grace_ttl`.
- Produces: `licensing.signing.KID: str`; `licensing.signing.sign_license(org_id: str, org_name: str) -> str` (компактный JWT, `alg=EdDSA`, claims `sub`/`org_name`/`iat`/`exp`).

- [ ] **Step 1: Написать падающий тест**

`licensing/tests/test_signing.py` (фикстуры ключей/БД появятся в Task A6; здесь тест самодостаточен через conftest из Task A6 шага по ключам — но чтобы тест шёл сейчас, добавим минимальный conftest):

`licensing/tests/conftest.py` (минимальная версия; расширится в Task A6):

```python
import os
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test_licensing.db")
os.environ.setdefault("ADMIN_TOKEN", "test-admin")
os.environ.setdefault("PRIVATE_KEY_PATH", "keys/test_private.pem")
os.environ.setdefault("GRACE_TTL", "3600")

from licensing.keygen import generate


# Тестовые ключи
def _ensure_keys() -> None:
    priv_path = Path(os.environ["PRIVATE_KEY_PATH"])
    if not priv_path.exists():
        priv_path.parent.mkdir(parents=True, exist_ok=True)
        priv_pem, pub_pem = generate()
        priv_path.write_text(priv_pem)
        Path("keys/test_public.pem").write_text(pub_pem)


_ensure_keys()
```

`licensing/tests/test_signing.py`:

```python
import time
from pathlib import Path

import jwt

from licensing.signing import KID, sign_license


# Подпись верифицируется публичным ключом
def test_sign_license_roundtrip() -> None:
    token = sign_license("org-mchs", "МЧС")
    pub = Path("keys/test_public.pem").read_text()
    claims = jwt.decode(token, pub, algorithms=["EdDSA"])
    assert claims["sub"] == "org-mchs"
    assert claims["org_name"] == "МЧС"
    assert claims["exp"] > time.time()
    header = jwt.get_unverified_header(token)
    assert header["kid"] == KID


# Подделка не проходит верификацию
def test_tampered_token_fails() -> None:
    token = sign_license("org-mchs", "МЧС")
    pub = Path("keys/test_public.pem").read_text()
    with __import__("pytest").raises(jwt.InvalidTokenError):
        jwt.decode(token[:-2] + "xx", pub, algorithms=["EdDSA"])
```

- [ ] **Step 2: Запустить — убедиться, что падает**

Run: `cd licensing && uv run pytest tests/test_signing.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'licensing.signing'`

- [ ] **Step 3: Реализовать signing**

`licensing/licensing/signing.py`:

```python
import time

import jwt

from licensing.config import settings

KID = "v1"


# Подпись лицензии
def sign_license(org_id: str, org_name: str) -> str:
    now = int(time.time())
    claims = {
        "sub": org_id,
        "org_name": org_name,
        "iat": now,
        "exp": now + settings.grace_ttl,
    }
    return jwt.encode(claims, settings.private_key, algorithm="EdDSA", headers={"kid": KID})
```

- [ ] **Step 4: Запустить — убедиться, что проходит**

Run: `cd licensing && uv run pytest tests/test_signing.py -v`
Expected: PASS (2 теста)

- [ ] **Step 5: Коммит**

```bash
git add licensing/licensing/signing.py licensing/tests/conftest.py licensing/tests/test_signing.py
git commit -m "feat(licensing): подпись лицензии EdDSA-JWT"
```

---

### Task A3: БД и модель `License`

**Files:**
- Create: `licensing/licensing/db.py`
- Create: `licensing/licensing/models.py`
- Test: `licensing/tests/test_models.py`

**Interfaces:**
- Produces: `licensing.db.Base`, `licensing.db.engine`, `licensing.db.Sessionmaker`, `licensing.db.get_session()` (async-генератор сессии), `licensing.db.init_db()`.
- Produces: `licensing.models.License` с полями `key`, `org_id`, `org_name`, `status`, `created_at`, `revoked_at`.

- [ ] **Step 1: Реализовать `db.py`**

`licensing/licensing/db.py`:

```python
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from licensing.config import settings


class Base(DeclarativeBase):
    """БАЗОВЫЙ КЛАСС МОДЕЛЕЙ"""


# Пример использования
# class License(Base): ...


engine = create_async_engine(settings.database_url)
Sessionmaker = async_sessionmaker(engine, expire_on_commit=False)


# Зависимость сессии
async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with Sessionmaker() as session:
        yield session


# Создание таблиц
async def init_db() -> None:
    from licensing import models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
```

- [ ] **Step 2: Реализовать `models.py`**

`licensing/licensing/models.py`:

```python
from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from licensing.db import Base


class License(Base):
    """ЛИЦЕНЗИЯ ОРГАНИЗАЦИИ"""

    __tablename__ = "license"

    key: Mapped[str] = mapped_column(String, primary_key=True)
    org_id: Mapped[str] = mapped_column(String, nullable=False)
    org_name: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# Пример использования
# lic = License(key="abc", org_id="org-mchs", org_name="МЧС", status="active")
```

- [ ] **Step 3: Написать тест round-trip**

`licensing/tests/test_models.py`:

```python
import pytest_asyncio

from licensing.db import Base, Sessionmaker, engine
from licensing.models import License


# Чистая БД на тест
@pytest_asyncio.fixture(autouse=True)
async def _db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield


# Запись и чтение лицензии
async def test_license_persist() -> None:
    async with Sessionmaker() as session:
        session.add(License(key="k1", org_id="org-1", org_name="Орг", status="active"))
        await session.commit()
    async with Sessionmaker() as session:
        lic = await session.get(License, "k1")
        assert lic is not None
        assert lic.org_id == "org-1"
        assert lic.status == "active"
        assert lic.revoked_at is None
```

- [ ] **Step 4: Запустить — убедиться, что проходит**

Run: `cd licensing && uv run pytest tests/test_models.py -v`
Expected: PASS

- [ ] **Step 5: Коммит**

```bash
git add licensing/licensing/db.py licensing/licensing/models.py licensing/tests/test_models.py
git commit -m "feat(licensing): БД на SQLite и модель License"
```

---

### Task A4: Сервисный слой (create/list/revoke/activate)

**Files:**
- Create: `licensing/licensing/service.py`
- Test: `licensing/tests/test_service.py`

**Interfaces:**
- Consumes: `licensing.models.License`, `licensing.signing.sign_license`, `licensing.db.Sessionmaker`.
- Produces: исключения `licensing.service.Unknown`, `licensing.service.Revoked`; функции
  `create_license(session, org_id, org_name) -> License`,
  `list_licenses(session) -> list[License]`,
  `revoke_license(session, key) -> License | None`,
  `activate(session, key) -> str` (подписанный JWT; `Unknown`/`Revoked` при проблемах).

- [ ] **Step 1: Написать падающие тесты**

`licensing/tests/test_service.py`:

```python
import jwt
import pytest
import pytest_asyncio
from pathlib import Path

from licensing import service
from licensing.db import Base, Sessionmaker, engine


# Чистая БД на тест
@pytest_asyncio.fixture(autouse=True)
async def _db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield


# Создание выдаёт уникальный ключ
async def test_create_license() -> None:
    async with Sessionmaker() as session:
        lic = await service.create_license(session, "org-1", "Орг")
        assert lic.key
        assert lic.status == "active"


# Активация активного ключа возвращает валидный токен
async def test_activate_active() -> None:
    async with Sessionmaker() as session:
        lic = await service.create_license(session, "org-1", "Орг")
        token = await service.activate(session, lic.key)
    pub = Path("keys/test_public.pem").read_text()
    claims = jwt.decode(token, pub, algorithms=["EdDSA"])
    assert claims["sub"] == "org-1"


# Активация неизвестного ключа → Unknown
async def test_activate_unknown() -> None:
    async with Sessionmaker() as session:
        with pytest.raises(service.Unknown):
            await service.activate(session, "нет-такого")


# Отзыв ключа и активация → Revoked
async def test_activate_revoked() -> None:
    async with Sessionmaker() as session:
        lic = await service.create_license(session, "org-1", "Орг")
        revoked = await service.revoke_license(session, lic.key)
        assert revoked.status == "revoked"
        assert revoked.revoked_at is not None
        with pytest.raises(service.Revoked):
            await service.activate(session, lic.key)


# Отзыв несуществующего → None
async def test_revoke_missing() -> None:
    async with Sessionmaker() as session:
        assert await service.revoke_license(session, "нет") is None
```

- [ ] **Step 2: Запустить — убедиться, что падает**

Run: `cd licensing && uv run pytest tests/test_service.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'licensing.service'`

- [ ] **Step 3: Реализовать сервис**

`licensing/licensing/service.py`:

```python
import secrets
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from licensing.models import License
from licensing.signing import sign_license


class Unknown(Exception):
    """НЕИЗВЕСТНЫЙ КЛЮЧ"""


class Revoked(Exception):
    """КЛЮЧ ОТОЗВАН"""


# Создание лицензии
async def create_license(session: AsyncSession, org_id: str, org_name: str) -> License:
    lic = License(key=secrets.token_urlsafe(24), org_id=org_id, org_name=org_name, status="active")
    session.add(lic)
    await session.commit()
    await session.refresh(lic)
    return lic


# Список лицензий
async def list_licenses(session: AsyncSession) -> list[License]:
    rows = await session.execute(select(License))
    return list(rows.scalars())


# Отзыв лицензии
async def revoke_license(session: AsyncSession, key: str) -> License | None:
    lic = await session.get(License, key)
    if lic is None:
        return None
    lic.status = "revoked"
    lic.revoked_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(lic)
    return lic


# Активация лицензии
async def activate(session: AsyncSession, key: str) -> str:
    lic = await session.get(License, key)
    if lic is None:
        raise Unknown
    if lic.status != "active":
        raise Revoked
    return sign_license(lic.org_id, lic.org_name)
```

- [ ] **Step 4: Запустить — убедиться, что проходит**

Run: `cd licensing && uv run pytest tests/test_service.py -v`
Expected: PASS (5 тестов)

- [ ] **Step 5: Коммит**

```bash
git add licensing/licensing/service.py licensing/tests/test_service.py
git commit -m "feat(licensing): сервис create/list/revoke/activate"
```

---

### Task A5: Схемы и гейт админ-токена

**Files:**
- Create: `licensing/licensing/schemas.py`
- Create: `licensing/licensing/deps.py`
- Test: `licensing/tests/test_deps.py`

**Interfaces:**
- Produces: `licensing.schemas.LicenseCreate`, `LicenseOut`, `ActivateIn`, `ActivateOut`.
- Produces: `licensing.deps.require_admin(x_admin_token: str = Header(...)) -> None` (403 при несовпадении).

- [ ] **Step 1: Реализовать `schemas.py`**

`licensing/licensing/schemas.py`:

```python
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class LicenseCreate(BaseModel):
    """ЗАПРОС СОЗДАНИЯ ЛИЦЕНЗИИ"""

    org_id: str
    org_name: str


# Пример использования
# LicenseCreate(org_id="org-mchs", org_name="МЧС")


class LicenseOut(BaseModel):
    """ЛИЦЕНЗИЯ НАРУЖУ"""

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
    """ЗАПРОС АКТИВАЦИИ"""

    key: str


# Пример использования
# ActivateIn(key="abc")


class ActivateOut(BaseModel):
    """ОТВЕТ АКТИВАЦИИ"""

    license: str


# Пример использования
# ActivateOut(license="eyJ...")
```

- [ ] **Step 2: Написать падающий тест гейта**

`licensing/tests/test_deps.py`:

```python
import pytest
from fastapi import HTTPException

from licensing.deps import require_admin


# Верный токен пропускает
def test_admin_ok() -> None:
    assert require_admin("test-admin") is None


# Неверный токен → 403
def test_admin_forbidden() -> None:
    with pytest.raises(HTTPException) as exc:
        require_admin("wrong")
    assert exc.value.status_code == 403
```

- [ ] **Step 3: Запустить — убедиться, что падает**

Run: `cd licensing && uv run pytest tests/test_deps.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'licensing.deps'`

- [ ] **Step 4: Реализовать `deps.py`**

`licensing/licensing/deps.py`:

```python
from fastapi import Header, HTTPException

from licensing.config import settings


# Гейт админа
def require_admin(x_admin_token: str = Header(..., alias="X-Admin-Token")) -> None:
    if x_admin_token != settings.admin_token:
        raise HTTPException(403, "неверный админ-токен")
```

- [ ] **Step 5: Запустить — убедиться, что проходит**

Run: `cd licensing && uv run pytest tests/test_deps.py -v`
Expected: PASS

- [ ] **Step 6: Коммит**

```bash
git add licensing/licensing/schemas.py licensing/licensing/deps.py licensing/tests/test_deps.py
git commit -m "feat(licensing): схемы и гейт админ-токена"
```

---

### Task A6: Роутеры, приложение и сквозной тест

**Files:**
- Create: `licensing/licensing/router.py`
- Create: `licensing/licensing/main.py`
- Modify: `licensing/tests/conftest.py` (добавить фикстуры БД и клиента)
- Test: `licensing/tests/test_router.py`

**Interfaces:**
- Consumes: `licensing.service`, `licensing.db.get_session`, `licensing.deps.require_admin`, `licensing.schemas.*`.
- Produces: `licensing.router.admin_router`, `licensing.router.public_router`; `licensing.main.app`.

- [ ] **Step 1: Реализовать `router.py`**

`licensing/licensing/router.py`:

```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from licensing import service
from licensing.db import get_session
from licensing.deps import require_admin
from licensing.schemas import ActivateIn, ActivateOut, LicenseCreate, LicenseOut

admin_router = APIRouter(prefix="/admin/licenses", tags=["admin"], dependencies=[Depends(require_admin)])
public_router = APIRouter(tags=["public"])


# Создать лицензию
@admin_router.post("", response_model=LicenseOut, summary="Создать лицензию")
async def create_license(payload: LicenseCreate, session: AsyncSession = Depends(get_session)):
    return await service.create_license(session, payload.org_id, payload.org_name)


# Список лицензий
@admin_router.get("", response_model=list[LicenseOut], summary="Список лицензий")
async def list_licenses(session: AsyncSession = Depends(get_session)):
    return await service.list_licenses(session)


# Отозвать лицензию
@admin_router.post("/{key}/revoke", response_model=LicenseOut, summary="Отозвать лицензию")
async def revoke_license(key: str, session: AsyncSession = Depends(get_session)):
    lic = await service.revoke_license(session, key)
    if lic is None:
        raise HTTPException(404, "ключ не найден")
    return lic


# Активация лицензии
@public_router.post("/activate", response_model=ActivateOut, summary="Активировать лицензию")
async def activate(payload: ActivateIn, session: AsyncSession = Depends(get_session)):
    try:
        token = await service.activate(session, payload.key)
    except service.Unknown:
        raise HTTPException(404, "ключ не найден")
    except service.Revoked:
        raise HTTPException(403, "ключ отозван")
    return ActivateOut(license=token)
```

- [ ] **Step 2: Реализовать `main.py`**

`licensing/licensing/main.py`:

```python
from contextlib import asynccontextmanager

from fastapi import FastAPI
from prometheus_client import make_asgi_app

from licensing.db import init_db
from licensing.router import admin_router, public_router


# Жизненный цикл
@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    yield


app = FastAPI(title="Лицензионный сервер", version="0.1.0", lifespan=lifespan)

app.mount("/metrics", make_asgi_app())
app.include_router(admin_router)
app.include_router(public_router)


# Проверка живости
@app.get("/healthz", include_in_schema=False)
async def healthz():
    return {"status": "ok"}
```

- [ ] **Step 3: Дополнить `conftest.py` фикстурами БД и клиента**

Заменить `licensing/tests/conftest.py` целиком:

```python
import os
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test_licensing.db")
os.environ.setdefault("ADMIN_TOKEN", "test-admin")
os.environ.setdefault("PRIVATE_KEY_PATH", "keys/test_private.pem")
os.environ.setdefault("GRACE_TTL", "3600")

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from licensing.keygen import generate


# Тестовые ключи
def _ensure_keys() -> None:
    priv_path = Path(os.environ["PRIVATE_KEY_PATH"])
    if not priv_path.exists():
        priv_path.parent.mkdir(parents=True, exist_ok=True)
        priv_pem, pub_pem = generate()
        priv_path.write_text(priv_pem)
        Path("keys/test_public.pem").write_text(pub_pem)


_ensure_keys()

from licensing.db import Base, engine  # noqa: E402
from licensing import models  # noqa: E402,F401


# Чистая БД на тест
@pytest_asyncio.fixture(autouse=True)
async def _db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield


# HTTP-клиент сервера
@pytest_asyncio.fixture
async def client() -> AsyncClient:
    from licensing.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http:
        yield http
```

- [ ] **Step 4: Написать сквозной тест**

`licensing/tests/test_router.py`:

```python
import jwt
from pathlib import Path

_ADMIN = {"X-Admin-Token": "test-admin"}


# Полный цикл: создать → активировать → отозвать → 403
async def test_full_flow(client) -> None:
    created = await client.post("/admin/licenses", json={"org_id": "org-1", "org_name": "Орг"}, headers=_ADMIN)
    assert created.status_code == 200
    key = created.json()["key"]

    activated = await client.post("/activate", json={"key": key})
    assert activated.status_code == 200
    pub = Path("keys/test_public.pem").read_text()
    claims = jwt.decode(activated.json()["license"], pub, algorithms=["EdDSA"])
    assert claims["sub"] == "org-1"

    revoked = await client.post(f"/admin/licenses/{key}/revoke", headers=_ADMIN)
    assert revoked.status_code == 200

    again = await client.post("/activate", json={"key": key})
    assert again.status_code == 403


# Неизвестный ключ → 404
async def test_activate_unknown(client) -> None:
    resp = await client.post("/activate", json={"key": "нет-такого"})
    assert resp.status_code == 404


# Админ без токена → 422/403
async def test_admin_requires_token(client) -> None:
    resp = await client.post("/admin/licenses", json={"org_id": "x", "org_name": "y"})
    assert resp.status_code in (401, 403, 422)


# Живость
async def test_healthz(client) -> None:
    resp = await client.get("/healthz")
    assert resp.status_code == 200
```

- [ ] **Step 5: Запустить весь набор сервера**

Run: `cd licensing && uv run pytest -v`
Expected: PASS (все тесты A1–A6)

- [ ] **Step 6: Коммит**

```bash
git add licensing/licensing/router.py licensing/licensing/main.py licensing/tests/conftest.py licensing/tests/test_router.py
git commit -m "feat(licensing): роутеры, FastAPI-приложение и сквозной тест"
```

---

### Task A7: Контейнеризация и README

**Files:**
- Create: `licensing/Dockerfile`
- Create: `licensing/README.md`
- Create: `licensing/.dockerignore`
- Create: `licensing/.gitignore`

**Interfaces:** нет (инфраструктура).

- [ ] **Step 1: Создать `licensing/Dockerfile`**

```dockerfile
FROM python:3.11-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

COPY pyproject.toml ./
RUN uv sync

COPY . .

EXPOSE 8100

CMD ["uv", "run", "uvicorn", "licensing.main:app", "--host", "0.0.0.0", "--port", "8100"]
```

- [ ] **Step 2: Создать `licensing/.dockerignore` и `licensing/.gitignore`**

`licensing/.dockerignore`:

```gitignore
.venv
__pycache__
*.db
keys/
tests/
```

`licensing/.gitignore`:

```gitignore
.venv
__pycache__
*.db
keys/
```

- [ ] **Step 3: Создать `licensing/README.md`**

```markdown
# Лицензионный сервер (вендорская сторона)

Самодостаточный сервис: выдаёт ключи организациям и онлайн подтверждает лицензии GCS.
Не зависит от кода GCS. БД — SQLite по умолчанию.

## Поднять локально

    uv sync
    uv run python -m licensing.keygen --out-dir keys   # пара Ed25519
    cp .env.example .env                                # выставить ADMIN_TOKEN
    uv run uvicorn licensing.main:app --port 8100

Публичный ключ `keys/public.pem` отдаётся в GCS (env `LICENSE_PUBLIC_KEY`).
Приватный `keys/private.pem` остаётся только здесь.

## Выдать ключ организации

    curl -X POST localhost:8100/admin/licenses \
      -H "X-Admin-Token: $ADMIN_TOKEN" \
      -H "Content-Type: application/json" \
      -d '{"org_id":"org-mchs","org_name":"МЧС"}'

Ответ содержит `key` — его вставляют в GCS как `LICENSE_KEY`.

## Отозвать ключ

    curl -X POST localhost:8100/admin/licenses/<KEY>/revoke -H "X-Admin-Token: $ADMIN_TOKEN"

## Эндпоинты

- `POST /admin/licenses` — создать (нужен `X-Admin-Token`).
- `GET  /admin/licenses` — список.
- `POST /admin/licenses/{key}/revoke` — отозвать.
- `POST /activate {key}` — публичный; активный → подписанный JWT, отозван → 403, неизвестный → 404.
- `GET  /healthz`, `GET /metrics`.
```

- [ ] **Step 4: Проверка сборки образа**

Run: `cd licensing && docker build -t licensing-server .`
Expected: образ собирается без ошибок (BUILD SUCCESS).

- [ ] **Step 5: Коммит**

```bash
git add licensing/Dockerfile licensing/.dockerignore licensing/.gitignore licensing/README.md
git commit -m "feat(licensing): Dockerfile, README и гитигноры"
```

---

# Фаза B — клиент в GCS

### Task B1: Зависимость PyJWT и настройки лицензии

**Files:**
- Modify: `services/app/pyproject.toml`
- Modify: `services/app/app/core/config.py`
- Test: `services/app/tests/test_licensing_config.py`

**Interfaces:**
- Produces: `settings.license_enabled: bool` (default `False`), `settings.license_server_url: str`, `settings.license_key: str`, `settings.license_public_key: str`, `settings.license_refresh_interval: int`.

- [ ] **Step 1: Добавить зависимость в `services/app/pyproject.toml`**

В список `dependencies` добавить строку после `"httpx==0.28.1",`:

```toml
    "pyjwt[crypto]==2.10.1",
```

- [ ] **Step 2: Установить зависимость**

Run: `cd services/app && uv sync`
Expected: `pyjwt` и `cryptography` установлены.

- [ ] **Step 3: Написать падающий тест настроек**

`services/app/tests/test_licensing_config.py`:

```python
from app.core.config import settings


# Лицензия по умолчанию выключена
def test_license_disabled_by_default() -> None:
    assert settings.license_enabled is False


# Поля лицензии существуют
def test_license_fields_present() -> None:
    assert hasattr(settings, "license_server_url")
    assert hasattr(settings, "license_key")
    assert hasattr(settings, "license_public_key")
    assert isinstance(settings.license_refresh_interval, int)
```

- [ ] **Step 4: Запустить — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_licensing_config.py -v`
Expected: FAIL — `AttributeError: ... 'license_enabled'`

- [ ] **Step 5: Добавить поля в `config.py`**

В `services/app/app/core/config.py` внутри класса `Settings`, после блока weather-полей, добавить:

```python
    license_enabled: bool = False
    license_server_url: str = "http://licensing:8100"
    license_key: str = ""
    license_public_key: str = ""
    license_refresh_interval: int = 3600
```

- [ ] **Step 6: Запустить — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_licensing_config.py -v`
Expected: PASS

- [ ] **Step 7: Коммит**

```bash
git add services/app/pyproject.toml services/app/uv.lock services/app/app/core/config.py services/app/tests/test_licensing_config.py
git commit -m "feat(app): зависимость pyjwt и настройки лицензии"
```

---

### Task B2: `LicenseGuard` — клиент проверки лицензии

**Files:**
- Create: `services/app/app/core/licensing_client.py`
- Test: `services/app/tests/test_licensing_client.py`

**Interfaces:**
- Consumes: `app.core.config.settings.*` (license-поля).
- Produces: класс `LicenseGuard` с методами `status() -> str` (`"valid"`/`"blocked"`), `async activate() -> None`, `async run() -> None`; конструктор `LicenseGuard(*, enabled, server_url, key, public_key, refresh_interval, transport=None)`. Глобальный `license_guard`.

- [ ] **Step 1: Написать падающие тесты**

`services/app/tests/test_licensing_client.py`:

```python
import time

import httpx
import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.core.licensing_client import LicenseGuard


# Эфемерная пара ключей
def _keypair() -> tuple[str, str]:
    priv = Ed25519PrivateKey.generate()
    priv_pem = priv.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    pub_pem = priv.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode()
    return priv_pem, pub_pem


# Подпись токена
def _sign(priv_pem: str, exp: int) -> str:
    return jwt.encode(
        {"sub": "org-1", "org_name": "Орг", "iat": int(time.time()), "exp": exp},
        priv_pem,
        algorithm="EdDSA",
    )


# Выключенный гард всегда valid
def test_disabled_is_valid() -> None:
    guard = LicenseGuard(enabled=False, server_url="x", key="k", public_key="", refresh_interval=1)
    assert guard.status() == "valid"


# Свежий exp в будущем → valid
def test_future_exp_valid() -> None:
    _, pub = _keypair()
    guard = LicenseGuard(enabled=True, server_url="x", key="k", public_key=pub, refresh_interval=1)
    guard._exp = time.time() + 100
    assert guard.status() == "valid"


# Истёкший exp → blocked
def test_past_exp_blocked() -> None:
    _, pub = _keypair()
    guard = LicenseGuard(enabled=True, server_url="x", key="k", public_key=pub, refresh_interval=1)
    guard._exp = time.time() - 1
    assert guard.status() == "blocked"


# Холодный старт без токена → blocked
def test_cold_start_blocked() -> None:
    _, pub = _keypair()
    guard = LicenseGuard(enabled=True, server_url="x", key="k", public_key=pub, refresh_interval=1)
    assert guard.status() == "blocked"


# activate с валидным ответом ставит exp
async def test_activate_sets_exp() -> None:
    priv, pub = _keypair()
    exp = int(time.time()) + 3600

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"license": _sign(priv, exp)})

    guard = LicenseGuard(
        enabled=True,
        server_url="http://x",
        key="k",
        public_key=pub,
        refresh_interval=1,
        transport=httpx.MockTransport(handler),
    )
    await guard.activate()
    assert guard.status() == "valid"
    assert int(guard._exp) == exp


# activate при 403 не обновляет exp (отзыв)
async def test_activate_revoked_keeps_blocked() -> None:
    _, pub = _keypair()

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"detail": "ключ отозван"})

    guard = LicenseGuard(
        enabled=True,
        server_url="http://x",
        key="k",
        public_key=pub,
        refresh_interval=1,
        transport=httpx.MockTransport(handler),
    )
    await guard.activate()
    assert guard.status() == "blocked"


# activate при сетевой ошибке не падает и держит старый exp (grace)
async def test_activate_network_error_keeps_exp() -> None:
    _, pub = _keypair()

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("нет сети")

    guard = LicenseGuard(
        enabled=True,
        server_url="http://x",
        key="k",
        public_key=pub,
        refresh_interval=1,
        transport=httpx.MockTransport(handler),
    )
    guard._exp = time.time() + 100
    await guard.activate()
    assert guard.status() == "valid"
```

- [ ] **Step 2: Запустить — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_licensing_client.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.core.licensing_client'`

- [ ] **Step 3: Реализовать `licensing_client.py`**

`services/app/app/core/licensing_client.py`:

```python
import asyncio
import time

import httpx
import jwt

from app.core.config import settings


class LicenseGuard:
    """ОНЛАЙН-ПРОВЕРКА ЛИЦЕНЗИИ ДЕПЛОЯ"""

    def __init__(
        self,
        *,
        enabled: bool,
        server_url: str,
        key: str,
        public_key: str,
        refresh_interval: int,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._enabled = enabled
        self._server_url = server_url
        self._key = key
        self._public_key = public_key
        self._refresh_interval = refresh_interval
        self._transport = transport
        self._exp: float | None = None

    # Текущий статус
    def status(self) -> str:
        if not self._enabled:
            return "valid"
        if self._exp is not None and self._exp > time.time():
            return "valid"
        return "blocked"

    # Запрос лицензии
    async def activate(self) -> None:
        try:
            async with httpx.AsyncClient(
                transport=self._transport, base_url=self._server_url, timeout=5
            ) as http:
                resp = await http.post("/activate", json={"key": self._key})
            if resp.status_code != 200:
                return
            claims = jwt.decode(resp.json()["license"], self._public_key, algorithms=["EdDSA"])
            self._exp = float(claims["exp"])
        except (httpx.HTTPError, jwt.InvalidTokenError, KeyError, ValueError):
            return

    # Цикл обновления
    async def run(self) -> None:
        while True:
            await self.activate()
            await asyncio.sleep(self._refresh_interval)


# Пример использования
# await license_guard.activate()
# assert license_guard.status() in ("valid", "blocked")


license_guard = LicenseGuard(
    enabled=settings.license_enabled,
    server_url=settings.license_server_url,
    key=settings.license_key,
    public_key=settings.license_public_key,
    refresh_interval=settings.license_refresh_interval,
)
```

- [ ] **Step 4: Запустить — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_licensing_client.py -v`
Expected: PASS (8 тестов)

- [ ] **Step 5: Коммит**

```bash
git add services/app/app/core/licensing_client.py services/app/tests/test_licensing_client.py
git commit -m "feat(app): LicenseGuard — онлайн-проверка лицензии с grace"
```

---

### Task B3: Middleware-гейт и проводка в приложение

**Files:**
- Modify: `services/app/app/main.py`
- Test: `services/app/tests/test_licensing_gate.py`

**Interfaces:**
- Consumes: `app.core.licensing_client.license_guard`.
- Produces: HTTP-middleware, отдающее `403` на защищённых путях при `license_guard.status() == "blocked"`; allowlist `/`, `/health`, `/healthz`, `/openapi.json` (точное совпадение) и префиксы `/metrics`, `/docs`, `/redoc`.

- [ ] **Step 1: Написать падающий тест гейта**

`services/app/tests/test_licensing_gate.py`:

```python
import pytest_asyncio
from httpx import ASGITransport, AsyncClient


# Клиент с подконтрольным гардом
@pytest_asyncio.fixture
async def gated_client():
    from app.core.licensing_client import license_guard
    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http:
        yield http, license_guard


# Блок: защищённый путь → 403
async def test_blocked_denies_protected(gated_client) -> None:
    http, guard = gated_client
    guard._enabled = True
    guard._exp = None
    try:
        resp = await http.get("/org/teams", headers={"X-Access-Key": "x"})
        assert resp.status_code == 403
    finally:
        guard._enabled = False


# Блок: health открыт
async def test_blocked_allows_health(gated_client) -> None:
    http, guard = gated_client
    guard._enabled = True
    guard._exp = None
    try:
        resp = await http.get("/health")
        assert resp.status_code == 200
    finally:
        guard._enabled = False


# Выключенная лицензия не мешает
async def test_disabled_passes(gated_client) -> None:
    http, guard = gated_client
    assert guard.status() == "valid"
    resp = await http.get("/health")
    assert resp.status_code == 200
```

- [ ] **Step 2: Запустить — убедиться, что падает**

Run: `cd services/app && uv run pytest tests/test_licensing_gate.py -v`
Expected: FAIL — `/org/teams` под блоком вернёт не 403 (middleware ещё нет).

- [ ] **Step 3: Добавить middleware и проводку в `main.py`**

В `services/app/app/main.py` добавить импорты (рядом с прочими `from app.core...`):

```python
from fastapi.responses import JSONResponse
from app.core.licensing_client import license_guard
```

В `lifespan`, сразу после `await init_db()` и до `yield`, добавить запуск таски:

```python
    license_task: asyncio.Task | None = None
    if settings.license_enabled:
        await license_guard.activate()
        license_task = asyncio.create_task(license_guard.run())
```

В `lifespan`, в блоке завершения (после `yield`, рядом с отменой `telemetry_task`), добавить:

```python
    if license_task is not None:
        license_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await license_task
```

После создания `app = FastAPI(...)` и `app.mount("/metrics", ...)`, добавить middleware:

```python
_LICENSE_EXACT = {"/", "/health", "/healthz", "/openapi.json"}
_LICENSE_PREFIX = ("/metrics", "/docs", "/redoc")


# Гейт лицензии
@app.middleware("http")
async def _license_gate(request, call_next):
    path = request.url.path
    allowed = path in _LICENSE_EXACT or path.startswith(_LICENSE_PREFIX)
    if not allowed and license_guard.status() == "blocked":
        return JSONResponse({"detail": "лицензия деплоя недействительна"}, status_code=403)
    return await call_next(request)
```

- [ ] **Step 4: Запустить — убедиться, что проходит**

Run: `cd services/app && uv run pytest tests/test_licensing_gate.py -v`
Expected: PASS (3 теста)

- [ ] **Step 5: Прогнать смоук и существующие org-тесты (без БД допустимы skip)**

Run: `cd services/app && uv run pytest tests/test_smoke.py tests/test_org_deps.py tests/test_licensing_gate.py -v`
Expected: PASS/skip — существующие тесты не сломаны.

- [ ] **Step 6: Коммит**

```bash
git add services/app/app/main.py services/app/tests/test_licensing_gate.py
git commit -m "feat(app): middleware-гейт лицензии и refresh-таска в lifespan"
```

---

### Task B4: Документация и env заказчика

**Files:**
- Modify: `.env.example` (корень)
- Create: `licensing/licensing/CLAUDE.md`
- Modify: `docs/architecture.md` (короткая секция про лицензирование)

**Interfaces:** нет.

- [ ] **Step 1: Дополнить корневой `.env.example`**

Добавить в конец `.env.example`:

```dotenv
# Лицензирование деплоя (сторона заказчика)
LICENSE_ENABLED=false
LICENSE_SERVER_URL=http://licensing:8100
LICENSE_KEY=
LICENSE_PUBLIC_KEY=
LICENSE_REFRESH_INTERVAL=3600
```

- [ ] **Step 2: Создать `licensing/licensing/CLAUDE.md`**

```markdown
# CLAUDE.md — лицензионный сервер (вендор)

**Назначение.** Самодостаточный вендорский сервис: выдаёт ключи организациям и
онлайн подтверждает лицензии GCS. Нулевая кодовая связность с `services/app`.

**Расположение.** `licensing/` (корень репо, вне `services/`).

**БД.** SQLite (`aiosqlite`) по умолчанию, DSN в `DATABASE_URL`. Таблица `license`
(`key`, `org_id`, `org_name`, `status` active|revoked, `created_at`, `revoked_at`).
Таблицы создаёт `init_db` на старте (без Alembic).

**Крипто.** Ed25519. Приватный ключ (`PRIVATE_KEY_PATH`) только здесь; публичный
отдаётся в GCS. Токен — JWT `alg=EdDSA`, claims `sub`/`org_name`/`iat`/`exp`
(`exp = iat + GRACE_TTL`), заголовок `kid=v1`.

**Эндпоинты.** `POST/GET /admin/licenses`, `POST /admin/licenses/{key}/revoke`
(гейт `X-Admin-Token`); `POST /activate` (публичный: active→JWT, revoked→403,
unknown→404); `GET /healthz`, `GET /metrics`.

**Файлы.** `config.py`, `keygen.py`, `signing.py`, `db.py`, `models.py`,
`schemas.py`, `service.py`, `deps.py`, `router.py`, `main.py`.

**Поднять.** `uv sync` → `uv run python -m licensing.keygen` →
`uv run uvicorn licensing.main:app --port 8100`. См. `README.md`.
```

- [ ] **Step 3: Добавить секцию в `docs/architecture.md`**

Дописать в конец `docs/architecture.md`:

```markdown
## Онлайн-лицензирование

Вендорский сервис `licensing/` (вне `services/`, нулевая кодовая связность с GCS)
выдаёт ключи организациям и подписывает лицензии Ed25519. GCS хранит публичный ключ,
периодически дёргает `POST /activate`, верифицирует подписанный JWT локально и держит
grace-период: при недоступности сервера работает до истечения `exp` токена, затем
middleware-гейт отдаёт 403. Одна лицензия на деплой; гейт отключается `LICENSE_ENABLED`.
```

- [ ] **Step 4: Проверка — документация согласована**

Run: `grep -r "LICENSE_ENABLED" .env.example && grep -rl "лицензир" docs/ licensing/`
Expected: совпадения в `.env.example`, `docs/architecture.md`, `licensing/licensing/CLAUDE.md`.

- [ ] **Step 5: Коммит**

```bash
git add .env.example licensing/licensing/CLAUDE.md docs/architecture.md
git commit -m "docs(licensing): env заказчика, CLAUDE.md сервера, секция в architecture"
```

---

## Финальная проверка

- [ ] **Сервер:** `cd licensing && uv run pytest -v` → всё зелёное.
- [ ] **GCS:** `cd services/app && uv run pytest tests/test_licensing_config.py tests/test_licensing_client.py tests/test_licensing_gate.py -v` → всё зелёное.
- [ ] **Регрессия GCS:** `cd services/app && uv run pytest -q` → ранее проходившие тесты не сломаны (часть с БД может skip).
- [ ] **Сборка:** `cd licensing && docker build -t licensing-server .` → успешно.

---

## Self-Review (заполняется автором плана)

**Spec coverage:**
- Гибрид (подписанная лицензия + grace) → Task B2 (`_exp`/grace), B3 (гейт).
- Отзыв → Task A4 (`revoke_license`/`Revoked`), A6 (эндпоинт), B2 (403→blocked).
- Отдельный сервис `licensing/` в корне → Task A1–A7.
- Нулевая кодовая связность → проверено: `licensing/` импортирует только себя; GCS-тесты генерируют ключи через `cryptography`, не импортируя пакет `licensing`.
- Ed25519/EdDSA JWT → A2, B2.
- Одна лицензия на деплой, глобальный гейт, off в тестах → B1 (`license_enabled=False`), B3 (middleware).
- `Organization.license_key` не трогаем → ни одна задача его не меняет.

**Placeholder scan:** плейсхолдеров нет; весь код приведён целиком.

**Type consistency:** `sign_license(org_id, org_name)` — единая сигнатура в A2/A4; `LicenseGuard(...)` ключевые аргументы совпадают в B2-реализации и тестах B2/B3; `status()` возвращает `"valid"`/`"blocked"` везде; claim `exp` читается как `float` в B2 и пишется как `iat+grace_ttl` в A2.
