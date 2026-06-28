import math

import pytest

from app.modules.simulation.formation import Formation


class TestFormation:
    def test_line_centered_east_for_north_heading(self):
        f = Formation("line", spacing_m=20.0, res_m=10.0)
        offs = f.offsets(3, heading_deg=0.0)
        assert offs == [(0.0, -2.0), (0.0, 0.0), (0.0, 2.0)]

    def test_single_drone_is_anchor(self):
        f = Formation("wedge", spacing_m=50.0, res_m=10.0)
        assert f.offsets(1, heading_deg=123.0) == [(0.0, 0.0)]

    def test_wedge_apex_then_pairs_behind(self):
        f = Formation("wedge", spacing_m=10.0, res_m=10.0)
        offs = f.offsets(3, heading_deg=0.0)
        assert offs[0] == (0.0, 0.0)
        assert offs[1][0] == 1.0 and offs[2][0] == 1.0
        assert {round(offs[1][1], 3), round(offs[2][1], 3)} == {-1.0, 1.0}

    def test_grid_near_square(self):
        f = Formation("grid", spacing_m=10.0, res_m=10.0)
        offs = f.offsets(4, heading_deg=0.0)
        assert len(offs) == 4
        assert offs == [(0.0, -0.5), (0.0, 0.5), (1.0, -0.5), (1.0, 0.5)]

    def test_spacing_scales_by_resolution(self):
        f = Formation("line", spacing_m=100.0, res_m=25.0)
        offs = f.offsets(2, heading_deg=0.0)
        assert offs == [(0.0, -2.0), (0.0, 2.0)]

    def test_unknown_kind_raises(self):
        f = Formation("blob", spacing_m=10.0, res_m=10.0)
        with pytest.raises(ValueError):
            f.offsets(2, heading_deg=0.0)
