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
