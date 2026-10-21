"""Tests never load credentials or data from the user's local database."""

import os

import pytest

TEST_DATABASE = f"uth_backend_test_{os.getpid()}"
os.environ.update({
    "DB_HOST": "127.0.0.1",
    "DB_PORT": os.getenv("UTH_TEST_MYSQL_PORT", "3308"),
    "DB_USER": os.getenv("UTH_TEST_MYSQL_USER", "root"),
    "DB_PASSWORD": os.getenv("UTH_TEST_MYSQL_PASSWORD", ""),
    "DB_NAME": TEST_DATABASE,
    "JWT_SECRET": "test-only-signing-secret-with-at-least-32-bytes",
    "PORTAL_ENCRYPTION_KEY": "0123456789abcdef0123456789abcdef",
    "GEMINI_API_KEY": "",
})


@pytest.fixture(scope="session")
def mysql_database():
    if not os.getenv("UTH_TEST_MYSQL_PORT"):
        pytest.skip("Set UTH_TEST_MYSQL_PORT to run isolated MySQL integration tests")
    from server.database import db
    db.initialize()
    yield db
    db.close()
    import pymysql
    connection = pymysql.connect(
        host="127.0.0.1", port=int(os.environ["DB_PORT"]), user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"], autocommit=True,
    )
    try:
        assert TEST_DATABASE.startswith("uth_backend_test_") and TEST_DATABASE.rsplit("_", 1)[1].isdigit()
        with connection.cursor() as cursor:
            cursor.execute(f"DROP DATABASE `{TEST_DATABASE}`")
    finally:
        connection.close()


@pytest.fixture
def client(mysql_database):
    from fastapi.testclient import TestClient
    from server.app import create_app
    mysql_database.execute("DELETE FROM students WHERE mssv <> %s", ("admin",))
    with TestClient(create_app()) as client:
        yield client


def login(client, mssv="test-student", password="test-password"):
    response = client.post("/api/auth/login", json={"mssv": mssv, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}
