import pytest

from dagurover.extensions import db
from dagurover.models import Role, User


def _form(**overrides):
    data = {
        "username": "carol",
        "email": "carol@example.com",
        "password": "a-strong-password",
        "role": "USER",
        "enabled": "y",
    }
    data.update(overrides)
    return data


@pytest.mark.parametrize("path", ["/users/", "/users/new"])
def test_regular_users_get_403(client, make_user, login, path):
    make_user()
    login("alice")
    assert client.get(path).status_code == 403


def test_anonymous_users_are_sent_to_login(client):
    assert "/login" in client.get("/users/").headers["Location"]


def test_admin_lists_users(client, admin, make_user):
    make_user("bob")
    response = client.get("/users/")
    assert response.status_code == 200
    assert b"bob@example.com" in response.data


def test_create_user(client, admin):
    response = client.post("/users/new", data=_form())
    assert response.status_code == 302
    user = User.by_username("carol")
    assert user.check_password("a-strong-password")
    assert user.enabled
    assert user.role is Role.USER


def test_create_requires_password(client, admin):
    response = client.post("/users/new", data=_form(password=""))
    assert b"A password is required" in response.data
    assert User.by_username("carol") is None


def test_create_rejects_duplicates(client, admin, make_user):
    make_user("carol")
    response = client.post("/users/new", data=_form())
    assert b"already in use" in response.data


def test_create_validates_email(client, admin):
    response = client.post("/users/new", data=_form(email="not-an-email"))
    assert response.status_code == 200
    assert User.by_username("carol") is None


def test_edit_page_never_contains_the_password_hash(client, admin, make_user):
    bob = make_user("bob")
    response = client.get(f"/users/{bob.id}/edit")
    assert response.status_code == 200
    assert bob.password_hash.encode() not in response.data


def test_edit_keeps_password_when_left_blank(client, admin, make_user):
    bob = make_user("bob")
    client.post(f"/users/{bob.id}/edit", data=_form(username="bobby", password=""))
    db.session.refresh(bob)
    assert bob.username == "bobby"
    assert bob.check_password("correct-horse")


def test_edit_changes_password(client, admin, make_user):
    bob = make_user("bob")
    client.post(f"/users/{bob.id}/edit", data=_form(username="bob", password="new-password!"))
    db.session.refresh(bob)
    assert bob.check_password("new-password!")


def test_last_admin_cannot_be_demoted(client, admin):
    response = client.post(f"/users/{admin.id}/edit", data=_form(username="admin", role="USER"))
    assert b"At least one administrator is required." in response.data
    db.session.refresh(admin)
    assert admin.is_admin


def test_admin_cannot_disable_themselves(client, admin):
    data = _form(username="admin", role="ADMIN")
    del data["enabled"]
    response = client.post(f"/users/{admin.id}/edit", data=data)
    assert b"You cannot disable your own account." in response.data


def test_delete_user(client, admin, make_user):
    bob = make_user("bob")
    assert client.get(f"/users/{bob.id}/delete").status_code == 200
    client.post(f"/users/{bob.id}/delete")
    assert User.by_username("bob") is None


def test_admin_cannot_delete_themselves(client, admin):
    response = client.post(f"/users/{admin.id}/delete", follow_redirects=True)
    assert b"You cannot delete your own account." in response.data
    assert User.by_username("admin") is not None


def test_unknown_user_returns_404(client, admin):
    assert client.get("/users/999/edit").status_code == 404
    assert client.post("/users/999/delete").status_code == 404
