from app.core.db import MODULE_DB


# Модуль audit заведён
def test_audit_module_registered() -> None:
    assert MODULE_DB["audit"] == ("audit_role", "audit", "audit")
