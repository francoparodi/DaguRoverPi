import pytest


def test_anonymous_user_is_redirected_to_login(client):
    response = client.get("/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_successful_login(client, make_user, login):
    make_user()
    response = login("alice")
    assert response.status_code == 302
    assert b"Cockpit" in client.get("/").data


@pytest.mark.parametrize(("username", "password"), [("alice", "wrong"), ("nobody", "x")])
def test_invalid_credentials_share_one_message(make_user, login, username, password):
    make_user()
    response = login(username, password)
    assert response.status_code == 200
    assert b"Invalid username or password." in response.data


def test_disabled_user_cannot_log_in(client, make_user, login):
    make_user(enabled=False)
    response = login("alice")
    assert b"This account is disabled." in response.data
    assert client.get("/").status_code == 302


def test_next_parameter_is_honoured_for_local_paths(client, make_user):
    make_user()
    response = client.post(
        "/login?next=/users/", data={"username": "alice", "password": "correct-horse"}
    )
    assert response.headers["Location"] == "/users/"


@pytest.mark.parametrize("target", ["https://evil.example", "//evil.example", "javascript:x"])
def test_next_parameter_cannot_redirect_off_site(client, make_user, target):
    make_user()
    response = client.post(
        f"/login?next={target}", data={"username": "alice", "password": "correct-horse"}
    )
    assert response.headers["Location"] == "/"


def test_logout_requires_post(client, make_user, login):
    make_user()
    login("alice")
    assert client.get("/logout").status_code == 405
    client.post("/logout")
    assert client.get("/").status_code == 302


def test_logged_in_user_visiting_login_goes_home(client, make_user, login):
    make_user()
    login("alice")
    assert client.get("/login").headers["Location"] == "/"
