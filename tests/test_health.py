from django.urls import reverse


def test_healthz_reports_ok(client, db):
    response = client.get(reverse("healthz"))

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_healthz_is_not_cached(client, db):
    """A cached health check reports the state of a past request."""
    response = client.get(reverse("healthz"))

    assert "no-cache" in response.headers.get("Cache-Control", "")
