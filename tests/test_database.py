import re
from pathlib import Path

import pytest
import bcrypt
from sqlalchemy.engine import make_url

import backend.jasshine as jasshine
from backend.jasshine import _database_uri
from backend.jasshine import create_app


def test_app_requires_mysql_configuration(monkeypatch):
    monkeypatch.setattr(jasshine, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("MYSQL_USER", raising=False)
    monkeypatch.delenv("MYSQL_DATABASE", raising=False)
    monkeypatch.setenv("JWT_SECRETO", "test-jwt-secret-that-is-at-least-thirty-two-characters")
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        create_app()


def test_mysql_environment_builds_encoded_pymysql_uri(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MYSQL_USER", "jasshine_app")
    monkeypatch.setenv("MYSQL_PASSWORD", "p@ss:word")
    monkeypatch.setenv("MYSQL_HOST", "db.example.test")
    monkeypatch.setenv("MYSQL_PORT", "3307")
    monkeypatch.setenv("MYSQL_DATABASE", "jasshine")

    url = make_url(_database_uri())

    assert url.drivername == "mysql+pymysql"
    assert url.username == "jasshine_app"
    assert url.password == "p@ss:word"
    assert url.host == "db.example.test"
    assert url.port == 3307
    assert url.database == "jasshine"


def test_mysql_script_has_hashed_admin_client_and_worker_accounts():
    sql_file = Path(__file__).resolve().parents[1] / "database" / "Base_de_datos-workbench.sql"
    sql = sql_file.read_text(encoding="utf-8")
    rows = re.findall(
        r"\('([^']+)',\s*'([^']+)',\s*'([^']+)',\s*'([^']+)',\s*'(admin|cliente|empleado)',\s*'activo'\)",
        sql,
    )
    accounts = {email: (password_hash, role) for _, _, email, password_hash, role in rows}
    expected_passwords = {
        "admin@jasshine.co": ("Admin12345", "admin"),
        "cliente1@jasshine.co": ("Cliente12345", "cliente"),
        "cliente2@jasshine.co": ("Cliente22345", "cliente"),
        "trabajador1@jasshine.co": ("Trabajador12345", "empleado"),
        "trabajador2@jasshine.co": ("Trabajador22345", "empleado"),
    }

    assert set(accounts) == set(expected_passwords)
    for email, (password, role) in expected_passwords.items():
        password_hash, actual_role = accounts[email]
        assert actual_role == role
        assert bcrypt.checkpw(password.encode(), password_hash.encode())
