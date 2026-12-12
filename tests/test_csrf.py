from dagurover import create_app
from dagurover.config import TestConfig


class CsrfConfig(TestConfig):
    WTF_CSRF_ENABLED = True


def test_forms_are_rejected_without_csrf_token():
    app = create_app(CsrfConfig)
    response = app.test_client().post("/login", data={"username": "a", "password": "b"})
    assert response.status_code == 400
