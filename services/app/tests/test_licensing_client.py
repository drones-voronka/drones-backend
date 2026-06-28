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


# Гард выключен
def test_disabled_is_valid() -> None:
    guard = LicenseGuard(enabled=False, server_url="x", key="k", public_key="", refresh_interval=1)
    assert guard.status() == "valid"


# Свежий exp валиден
def test_future_exp_valid() -> None:
    _, pub = _keypair()
    guard = LicenseGuard(enabled=True, server_url="x", key="k", public_key=pub, refresh_interval=1)
    guard._exp = time.time() + 100
    assert guard.status() == "valid"


# Истёкший exp
def test_past_exp_blocked() -> None:
    _, pub = _keypair()
    guard = LicenseGuard(enabled=True, server_url="x", key="k", public_key=pub, refresh_interval=1)
    guard._exp = time.time() - 1
    assert guard.status() == "blocked"


# Холодный старт
def test_cold_start_blocked() -> None:
    _, pub = _keypair()
    guard = LicenseGuard(enabled=True, server_url="x", key="k", public_key=pub, refresh_interval=1)
    assert guard.status() == "blocked"


# Активация ставит exp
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


# Активация при отзыве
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


# Ошибка сети (grace)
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
