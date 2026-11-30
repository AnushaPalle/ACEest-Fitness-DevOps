import pytest
from app import create_app

@pytest.fixture()
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret",
        "DATABASE": str(tmp_path / "test.db"),
        "DEFAULT_ADMIN_PASSWORD": "test-password",
    })

@pytest.fixture()
def client(app):
    return app.test_client()

@pytest.fixture()
def logged_in_client(client):
    client.post("/login", data={"username": "admin", "password": "test-password"})
    return client
