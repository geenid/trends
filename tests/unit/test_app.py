from api.app import app


def test_core_routes_are_registered() -> None:
    paths = {route.path for route in app.routes}

    assert "/health" in paths
    assert "/ingest/runs" in paths
    assert "/scoring/runs" in paths
    assert "/generation/runs" in paths
    assert "/compliance/runs" in paths
    assert "/review/decisions" in paths
