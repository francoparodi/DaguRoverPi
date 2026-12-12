import pytest

from dagurover.drivetrain import Command
from tests.test_gps import GGA


@pytest.fixture
def pilot(make_user, login):
    user = make_user("pilot")
    login("pilot")
    return user


def test_cockpit_requires_login(client):
    assert client.get("/").status_code == 302
    assert client.post("/api/drive", json={"command": "FORWARD"}).status_code == 401


def test_cockpit_page(client, pilot):
    page = client.get("/").get_data(as_text=True)
    assert 'data-command="FORWARD"' in page
    assert "No camera configured" in page


def test_cockpit_shows_camera(client, pilot, app):
    from dagurover.extensions import db
    from dagurover.models import Settings

    Settings.get().camera_url = "http://rover.local:8081"
    db.session.commit()
    assert 'src="http://rover.local:8081"' in client.get("/").get_data(as_text=True)


def test_drive_and_power(client, pilot, app):
    response = client.post("/api/power", json={"power": 60})
    assert response.get_json()["power"] == 60

    response = client.post("/api/drive", json={"command": "FORWARD"})
    assert response.status_code == 200
    assert response.get_json()["command"] == "FORWARD"
    assert app.extensions["drivetrain"].state.command is Command.FORWARD
    assert app.extensions["watchdog"].connected


@pytest.mark.parametrize("payload", [{}, {"command": "JUMP"}, None])
def test_drive_rejects_unknown_commands(client, pilot, payload):
    assert client.post("/api/drive", json=payload).status_code == 400


@pytest.mark.parametrize("power", [-5, 150, "50", True, None])
def test_power_validation(client, pilot, power):
    assert client.post("/api/power", json={"power": power}).status_code == 400


def test_heartbeat_reports_gps(client, pilot, app):
    assert client.post("/api/heartbeat").get_json()["gps"] is None

    app.extensions["gps"].process(GGA)
    gps = client.post("/api/heartbeat").get_json()["gps"]
    assert gps["satellites"] == 8
    assert "mlat=48.117300" in gps["mapUrl"]


def test_logout_stops_the_rover(client, pilot, app):
    client.post("/api/power", json={"power": 50})
    client.post("/api/drive", json={"command": "FORWARD"})
    client.post("/logout")
    assert app.extensions["drivetrain"].state.command is Command.STOP
