from app.core import metrics


# Орг-метрики заведены
def test_org_metrics_exist() -> None:
    assert metrics.org_personnel_total._name == "org_personnel_total"
    assert metrics.org_drones_assigned_total._name == "org_drones_assigned_total"
    assert metrics.org_parks_available_total._name == "org_parks_available_total"


# Лейблы метрик
def test_org_metrics_labels() -> None:
    metrics.org_personnel_total.labels(org="org-mchs", role="captain").set(2)
    metrics.org_drones_assigned_total.labels(org="org-mchs").set(5)
    metrics.org_parks_available_total.labels(org="org-mchs").set(1)
