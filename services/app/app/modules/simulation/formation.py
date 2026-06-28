from __future__ import annotations

import math


class Formation:
    """РАССТАНОВКА БОРТОВ В СТРОЮ"""

    def __init__(self, kind: str, spacing_m: float, res_m: float) -> None:
        self.kind = kind
        self.spacing = spacing_m / res_m

    # Смещения слотов
    def offsets(self, count: int, heading_deg: float) -> list[tuple[float, float]]:
        rad = math.radians(heading_deg)
        forward = (-math.cos(rad), math.sin(rad))
        right = (math.sin(rad), math.cos(rad))
        result: list[tuple[float, float]] = []
        for back, lat in self._slots(count):
            drow = -back * forward[0] + lat * right[0]
            dcol = -back * forward[1] + lat * right[1]
            result.append((round(drow, 10) + 0.0, round(dcol, 10) + 0.0))
        return result

    # Сетка слотов
    def _slots(self, count: int) -> list[tuple[float, float]]:
        if self.kind == "line":
            mid = (count - 1) / 2.0
            return [(0.0, (i - mid) * self.spacing) for i in range(count)]
        if self.kind == "wedge":
            slots = [(0.0, 0.0)]
            for i in range(1, count):
                rank = (i + 1) // 2
                side = -1.0 if i % 2 else 1.0
                slots.append((rank * self.spacing, side * rank * self.spacing))
            return slots
        if self.kind == "grid":
            ncols = math.ceil(math.sqrt(count))
            mid = (ncols - 1) / 2.0
            slots = []
            for i in range(count):
                r, c = divmod(i, ncols)
                slots.append((r * self.spacing, (c - mid) * self.spacing))
            return slots
        raise ValueError(f"неизвестный строй: {self.kind}")


# Пример использования
# f = Formation("wedge", spacing_m=80.0, res_m=10.0)
# slots = f.offsets(8, heading_deg=45.0)
