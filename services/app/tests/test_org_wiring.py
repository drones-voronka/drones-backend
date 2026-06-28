from app.core.db import MODULE_DB


# Модуль org заведён
def test_module_db_has_org() -> None:
    assert MODULE_DB["org"] == ("org_role", "org", "org")
