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
