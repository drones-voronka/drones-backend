from app.core.db import MODULE_DB
from app.modules.catalog.models import DroneModel


# Регистрация модуля
def test_catalog_module_registered() -> None:
    assert MODULE_DB["catalog"] == ("catalog_role", "catalog", "catalog")


# Схема таблицы
def test_drone_model_table() -> None:
    assert DroneModel.__table__.schema == "catalog"
    assert DroneModel.__tablename__ == "drone_model"
    cols = set(DroneModel.__table__.columns.keys())
    assert cols == {
        "code",
        "name",
        "active",
        "description",
        "modules",
        "manufacturer",
        "range_km",
        "payload_kg",
    }
    assert list(DroneModel.__table__.primary_key.columns.keys()) == ["code"]
    assert DroneModel.__table__.c.description.nullable is True
    assert DroneModel.__table__.c.modules.nullable is False
