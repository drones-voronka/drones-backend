import time
from pathlib import Path

import jwt
import pytest

from licensing.signing import KID, sign_license


# Верификация подписи
def test_sign_license_roundtrip() -> None:
    token = sign_license("org-mchs", "МЧС")
    pub = Path("keys/test_public.pem").read_text()
    claims = jwt.decode(token, pub, algorithms=["EdDSA"])
    assert claims["sub"] == "org-mchs"
    assert claims["org_name"] == "МЧС"
    assert claims["exp"] > time.time()
    header = jwt.get_unverified_header(token)
    assert header["kid"] == KID


# Подделка не проходит
def test_tampered_token_fails() -> None:
    token = sign_license("org-mchs", "МЧС")
    pub = Path("keys/test_public.pem").read_text()
    with pytest.raises(jwt.InvalidTokenError):
        jwt.decode(token[:-2] + "xx", pub, algorithms=["EdDSA"])
