from app import demo_data


# Состав стенда
def test_demo_fleet_shape() -> None:
    assert demo_data.ORG["id"] == "org-iidea"
    assert demo_data.ORG["license_key"] == "iidea-demo"
    operators = [p for p in demo_data.PERSONNEL if p["role"] == "operator"]
    captains = [p for p in demo_data.PERSONNEL if p["role"] == "captain"]
    assert len(operators) == 3
    assert len(captains) == 1
    assert len(demo_data.DRONES) == 12
    ids = [d["id"] for d in demo_data.DRONES]
    assert ids == [f"uav-{i}" for i in range(1, 13)]
    assert len(set(ids)) == 12


# Распределение и режимы
def test_demo_distribution() -> None:
    by_op: dict[str, int] = {}
    for d in demo_data.DRONES:
        by_op[d["operator"]] = by_op.get(d["operator"], 0) + 1
    assert by_op == {"op-iidea-1": 4, "op-iidea-2": 4, "op-iidea-3": 4}
    patrol = [d for d in demo_data.DRONES if d["mode"] == "patrol"]
    idle = [d for d in demo_data.DRONES if d["mode"] == "idle"]
    assert len(patrol) == 6
    assert len(idle) == 6
    assert set(demo_data.OPERATOR_TILES) == set(demo_data.OPERATOR_IDS)
    valid_models = {"orlan-10", "zala-421", "supercam-350"}
    assert all(d["model"] in valid_models for d in demo_data.DRONES)
