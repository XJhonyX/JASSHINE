import re
from pathlib import Path

import pytest
import bcrypt
from sqlalchemy.engine import make_url

import backend.jasshine as jasshine
from backend.jasshine import _database_uri
from backend.jasshine import create_app


def test_app_requires_postgresql_database_url(monkeypatch):
    monkeypatch.setattr(jasshine, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("JWT_SECRETO", "test-jwt-secret-that-is-at-least-thirty-two-characters")
    with pytest.raises(RuntimeError, match="PostgreSQL"):
        create_app()


@pytest.mark.parametrize(
    "database_url",
    [
        "postgres://jasshine_app:p%40ss%3Aword@db.example.test:5432/jasshine",
        "postgresql://jasshine_app:p%40ss%3Aword@db.example.test:5432/jasshine",
    ],
)
def test_render_postgresql_url_uses_psycopg_driver(monkeypatch, database_url):
    monkeypatch.setenv("DATABASE_URL", database_url)

    url = make_url(_database_uri())

    assert url.drivername == "postgresql+psycopg"
    assert url.username == "jasshine_app"
    assert url.password == "p@ss:word"
    assert url.host == "db.example.test"
    assert url.port == 5432
    assert url.database == "jasshine"


def test_postgresql_script_has_hashed_admin_client_and_worker_accounts():
    sql_file = Path(__file__).resolve().parents[1] / "database" / "Base_de_datos-postgresql.sql"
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
