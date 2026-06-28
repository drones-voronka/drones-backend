from app.modules.org.schemas import DrawIn, ParkIn, ParkItemIn, PersonnelIn


# Вход персонала
def test_personnel_in() -> None:
    data = PersonnelIn(name="Иванов", role="captain")
    assert data.role == "captain"


# Вход парка с позициями
def test_park_in() -> None:
    park = ParkIn(name="Север", items=[ParkItemIn(model_code="orlan-10", quantity=50)])
    assert park.items[0].quantity == 50


# Вход забора дронов
def test_draw_in() -> None:
    draw = DrawIn(park_id="park-1", model_code="orlan-10", count=5)
    assert draw.count == 5
