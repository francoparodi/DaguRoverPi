import pytest

from dagurover import create_app
from dagurover.config import TestConfig
from dagurover.extensions import db
from dagurover.models import Role, User

PASSWORD = "correct-horse"


@pytest.fixture
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def make_user(app):
    def factory(username="alice", role=Role.USER, enabled=True, password=PASSWORD):
        user = User(username=username, email=f"{username}@example.com", role=role, enabled=enabled)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        return user

    return factory


@pytest.fixture
def login(client):
    def do_login(username, password=PASSWORD, **kwargs):
        return client.post("/login", data={"username": username, "password": password, **kwargs})

    return do_login


@pytest.fixture
def admin(make_user, login):
    user = make_user("admin", role=Role.ADMIN)
    login("admin")
    return user
