ORG: dict = {"id": "org-iidea", "name": "ИИдейные 3.0", "license_key": "iidea-demo"}

PERSONNEL: list[dict] = [
    {"id": "cap-iidea", "role": "captain", "name": "Капитан", "access_key": "iidea-captain"},
    {"id": "op-iidea-1", "role": "operator", "name": "Оператор 1", "access_key": "iidea-op-1"},
    {"id": "op-iidea-2", "role": "operator", "name": "Оператор 2", "access_key": "iidea-op-2"},
    {"id": "op-iidea-3", "role": "operator", "name": "Оператор 3", "access_key": "iidea-op-3"},
]

OPERATOR_IDS: list[str] = ["op-iidea-1", "op-iidea-2", "op-iidea-3"]

TEAM: dict = {"id": "team-iidea", "name": "Звено Альфа", "captain_id": "cap-iidea"}

PARK_ID: str = "park-iidea"

PARK_ITEMS: list[dict] = [
    {"id": "pit-iidea-orlan", "model_code": "orlan-10", "quantity": 10, "available_qty": 4},
    {"id": "pit-iidea-zala", "model_code": "zala-421", "quantity": 6, "available_qty": 3},
    {"id": "pit-iidea-supercam", "model_code": "supercam-350", "quantity": 6, "available_qty": 3},
]

GROUPS: list[dict] = [
    {"id": "grp-iidea-1", "operator_id": "op-iidea-1", "name": "Звено 1"},
    {"id": "grp-iidea-2", "operator_id": "op-iidea-2", "name": "Звено 2"},
    {"id": "grp-iidea-3", "operator_id": "op-iidea-3", "name": "Звено 3"},
]

OPERATOR_TILES: dict = {
    "op-iidea-1": "kavkaz_256_r256c256_std372_mountain",
    "op-iidea-2": "mountain_dem_256_r256c512_std486_mountain",
    "op-iidea-3": "altay_256_r1024c1536_std215_mountain",
}

_MODELS: list[str] = (
    ["orlan-10"] * 6 + ["zala-421"] * 3 + ["supercam-350"] * 3
)


# Сборка парка бортов
def _build_drones() -> list[dict]:
    drones: list[dict] = []
    for idx in range(12):
        op_idx = idx // 4
        operator = OPERATOR_IDS[op_idx]
        group = GROUPS[op_idx]["id"]
        mode = "patrol" if (idx % 4) < 2 else "idle"
        drones.append({
            "id": f"uav-{idx + 1}",
            "model": _MODELS[idx],
            "operator": operator,
            "group": group,
            "mode": mode,
        })
    return drones


DRONES: list[dict] = _build_drones()
