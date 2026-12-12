import pytest
from sqlalchemy import func, select

from dagurover import _make_fix_recorder
from dagurover.extensions import db
from dagurover.gps import parse_fix
from dagurover.models import GpsRecord, Settings, record_fix
from tests.test_gps import GGA

FIX = parse_fix(GGA)


def count_records():
    return db.session.scalar(select(func.count()).select_from(GpsRecord))


@pytest.mark.parametrize("path", ["/admin/settings", "/admin/gps"])
def test_regular_users_get_403(client, make_user, login, path):
    make_user("pilot")
    login("pilot")
    assert client.get(path).status_code == 403


def test_update_settings(client, admin, app):
    response = client.post(
        "/admin/settings",
        data={
            "camera_url": " http://rover.local:8081 ",
            "heartbeat_interval": 3,
            "connection_timeout": 9,
            "gps_record_interval": 10,
            "gps_history_limit": 50,
            "map_url_template": "https://maps.example/?q={lat},{lon}",
        },
        follow_redirects=True,
    )
    assert b"Settings saved." in response.data
    settings = Settings.get()
    assert settings.camera_url == "http://rover.local:8081"
    assert settings.connection_timeout == 9
    assert app.extensions["watchdog"].timeout == 9
    assert settings.map_url(1.5, -2) == "https://maps.example/?q=1.500000,-2.000000"


def test_invalid_settings_are_rejected(client, admin):
    response = client.post(
        "/admin/settings",
        data={"camera_url": "not a url", "heartbeat_interval": 0, "map_url_template": "x"},
    )
    assert response.status_code == 200
    assert Settings.get().camera_url == ""


def test_record_fix_keeps_a_rolling_window(app):
    for _ in range(5):
        record_fix(FIX, limit=3)
    assert count_records() == 3
    record_fix(FIX, limit=0)
    assert count_records() == 3


def test_fix_recorder_respects_the_interval(app):
    settings = Settings.get()
    settings.gps_record_interval = 10
    db.session.commit()
    clock = iter([0, 5, 10, 11]).__next__
    on_fix = _make_fix_recorder(app, clock)
    for _ in range(4):
        on_fix(FIX)
    assert count_records() == 2


def test_fix_recorder_disabled(app):
    Settings.get().gps_record_interval = 0
    db.session.commit()
    _make_fix_recorder(app)(FIX)
    assert count_records() == 0


def test_gps_history_page_and_clear(client, admin):
    assert b"No positions recorded yet." in client.get("/admin/gps").data
    record_fix(FIX, limit=10)

    page = client.get("/admin/gps").get_data(as_text=True)
    assert "48.117300" in page
    assert "openstreetmap.org" in page

    response = client.post("/admin/gps/clear", follow_redirects=True)
    assert b"GPS history cleared." in response.data
    assert count_records() == 0
