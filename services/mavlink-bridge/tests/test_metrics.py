from prometheus_client import CollectorRegistry

from metrics import BridgeMetrics


# Статус борта 1/0
def test_set_connected() -> None:
    reg = CollectorRegistry()
    metrics = BridgeMetrics(reg)
    metrics.set_connected("1", True)
    assert reg.get_sample_value("mavlink_board_connected", {"aircraft_id": "1"}) == 1.0
    metrics.set_connected("1", False)
    assert reg.get_sample_value("mavlink_board_connected", {"aircraft_id": "1"}) == 0.0


# Счётчик промахов
def test_routing_miss() -> None:
    reg = CollectorRegistry()
    metrics = BridgeMetrics(reg)
    metrics.routing_miss()
    metrics.routing_miss()
    assert reg.get_sample_value("mavlink_routing_misses_total") == 2.0
