import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class DeploymentTests(unittest.TestCase):
    def run_scenario(self, code, **settings):
        env = dict(os.environ)
        for key in (
            "VERCEL", "VERCEL_ENV", "USE_SQLITE", "SQLITE_DB_PATH", "SECRET_KEY",
            "MYSQL_HOST", "MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_DATABASE", "MYSQL_PORT", "MYSQL_SSL",
        ):
            env.pop(key, None)
        env.update(settings)
        result = subprocess.run(
            [sys.executable, "-c", code], cwd=ROOT, env=env,
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_vercel_starts_without_database(self):
        self.run_scenario("""
from unittest.mock import patch
with patch("pymysql.connect", side_effect=AssertionError("unexpected connection")), patch("sqlite3.connect", side_effect=AssertionError("unexpected SQLite")):
    from run import app
    client = app.test_client()
    assert client.get("/").status_code == 200
    assert client.get("/static/js/api.js").status_code == 200
    assert client.get("/api/health").json["status"] == "ok"
    assert client.get("/api/favorites").json["guest"] is True
    assert client.post("/api/auth/register", json={"username":"demo","email":"demo@example.com","password":"password123"}).status_code == 503
    with patch("app.services.openmeteo_service.OpenMeteoService.fetch_history_analytics", return_value={"sample": True}):
        response = client.get("/api/history?city=London")
        assert response.status_code == 200, response.data
        assert response.json["logged_history"] == []
""", VERCEL="1", USE_SQLITE="False", SECRET_KEY="test-only-secret-key-at-least-32-bytes")

    def test_vercel_never_uses_ephemeral_sqlite(self):
        self.run_scenario("""
from unittest.mock import patch
with patch("sqlite3.connect", side_effect=AssertionError("unexpected SQLite")):
    from run import app
    client = app.test_client()
    assert client.get("/").status_code == 200
    response = client.post("/api/auth/register", json={"username":"demo","email":"demo@example.com","password":"password123"})
    assert response.status_code == 503, response.data
""", VERCEL="1", USE_SQLITE="True", SECRET_KEY="test-only-secret-key-at-least-32-bytes")

    def test_local_sqlite_registration_login_and_favorites(self):
        with tempfile.TemporaryDirectory() as directory:
            database = str(Path(directory) / "test.db")
            self.run_scenario("""
from run import app
from app.database import db_manager
client = app.test_client()
assert not db_manager._initialized
assert client.get("/api/health").status_code == 200
assert not db_manager._initialized
credentials = {"username":"demo","email":"demo@example.com","password":"password123"}
registered = client.post("/api/auth/register", json=credentials)
assert registered.status_code == 200, registered.data
assert registered.json["token"]
user = db_manager.execute_query("SELECT password_hash FROM users WHERE username = ?", ("demo",), fetch_one=True)
assert user["password_hash"] != credentials["password"]
assert client.post("/api/auth/login", json={"username_or_email":"demo","password":"wrong"}).status_code == 401
login = client.post("/api/auth/login", json={"username_or_email":"demo","password":"password123"})
assert login.status_code == 200, login.data
headers = {"Authorization":"Bearer " + login.json["token"]}
assert client.get("/api/auth/me", headers=headers).json["user"]["username"] == "demo"
assert client.post("/api/favorites", headers=headers, json={"city_name":"London","country":"UK","latitude":51.5,"longitude":-0.1}).status_code == 200
assert client.get("/api/favorites", headers=headers).json["favorites"][0]["city_name"] == "London"
assert client.get("/api/favorites").json["guest"] is True
assert client.delete("/api/favorites/London", headers=headers).status_code == 200
assert client.get("/api/favorites", headers=headers).json["favorites"] == []
""", USE_SQLITE="True", SQLITE_DB_PATH=database, SECRET_KEY="test-only-secret-key-at-least-32-bytes")

    def test_mysql_connection_failure_does_not_fall_back(self):
        self.run_scenario("""
from unittest.mock import patch
import pymysql
from run import app
with patch("pymysql.connect", side_effect=pymysql.OperationalError(2003, "unreachable")), patch("sqlite3.connect", side_effect=AssertionError("unexpected SQLite")):
    client = app.test_client()
    assert client.get("/api/health").status_code == 200
    assert client.post("/api/auth/register", json={"username":"demo","email":"demo@example.com","password":"password123"}).status_code == 503
""", VERCEL="1", USE_SQLITE="False", MYSQL_HOST="db.example.invalid", MYSQL_USER="skycast", MYSQL_SSL="False", SECRET_KEY="test-only-secret-key-at-least-32-bytes")


if __name__ == "__main__":
    unittest.main()
