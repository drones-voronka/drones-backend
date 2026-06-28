from app.modules.catalog.schemas import DroneModelOut


# Запись из ORM-объекта
def test_drone_model_out_from_attributes() -> None:
    class _Row:
        code = "orlan-10"
        name = "Орлан-10"
        active = True
        description = "Разведывательный БПЛА."
        modules = ["GNSS", "камера EO/IR"]
        manufacturer = "СТЦ"
        range_km = 120
        payload_kg = 5.0

    out = DroneModelOut.model_validate(_Row())
    assert out.code == "orlan-10"
    assert out.name == "Орлан-10"
    assert out.active is True
    assert out.description == "Разведывательный БПЛА."
    assert out.modules == ["GNSS", "камера EO/IR"]
    assert out.manufacturer == "СТЦ"
    assert out.range_km == 120
    assert out.payload_kg == 5.0


# Необязательные поля по умолчанию
def test_drone_model_out_defaults() -> None:
    class _Row:
        code = "zala-421"
        name = "ZALA 421"
        active = True
        description = None
        modules = []
        manufacturer = None
        range_km = None
        payload_kg = None

    out = DroneModelOut.model_validate(_Row())
    assert out.description is None
    assert out.modules == []
    assert out.range_km is None
