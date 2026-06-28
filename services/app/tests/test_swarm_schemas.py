import pytest
from pydantic import ValidationError

from app.modules.simulation.schemas import GnssLoss, SwarmStartIn, WaypointIn


def _group(prefix, count):
    return {
        "group_id": prefix, "tile": "demo_256_r0c0_std420_mountain",
        "formation": {"kind": "wedge", "count": count, "spacing_m": 80.0},
        "leader_waypoints": [{"row": 10, "col": 10}, {"row": 40, "col": 40}],
        "gnss_loss": {"from_s": 5, "to_s": 20}, "drone_id_prefix": prefix,
    }


class TestSwarmSchemas:
    def test_valid_swarm(self):
        sw = SwarmStartIn(groups=[_group("alpha", 8), _group("bravo", 6)])
        assert sw.groups[0].formation.count == 8
        assert sw.groups[1].drone_id_prefix == "bravo"

    def test_total_count_capped_at_30(self):
        with pytest.raises(ValidationError):
            SwarmStartIn(groups=[_group("alpha", 20), _group("bravo", 20)])

    def test_requires_at_least_one_waypoint(self):
        bad = _group("alpha", 4)
        bad["leader_waypoints"] = []
        with pytest.raises(ValidationError):
            SwarmStartIn(groups=[bad])

    def test_empty_groups_rejected(self):
        with pytest.raises(ValidationError):
            SwarmStartIn(groups=[])

    def test_duplicate_prefix_rejected(self):
        with pytest.raises(ValidationError):
            SwarmStartIn(groups=[_group("alpha", 4), _group("alpha", 4)])

    def test_boundary_exactly_30_passes(self):
        sw = SwarmStartIn(groups=[_group("alpha", 15), _group("bravo", 15)])
        assert sum(g.formation.count for g in sw.groups) == 30

    def test_boundary_31_rejected(self):
        with pytest.raises(ValidationError):
            SwarmStartIn(groups=[_group("alpha", 16), _group("bravo", 15)])
