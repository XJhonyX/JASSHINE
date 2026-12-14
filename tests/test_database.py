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


def test_postgresql_script_seeds_admin_and_existing_employees_only():
    sql_file = Path(__file__).resolve().parents[1] / "database" / "Base_de_datos-postgresql.sql"
    sql = sql_file.read_text(encoding="utf-8")
    rows = re.findall(
        r"\('([^']+)',\s*(?:'([^']*)'|NULL),\s*'([^']+)',\s*'([^']*)',\s*'(admin|cliente|empleado)',\s*'(?:activo|inactivo)'\)",
        sql,
    )
    accounts = {
        email: (name, password, role)
        for name, _, email, password, role in rows
    }
    employees = {
        "juan@jasshine.co": "Juan Esteban",
        "santiago@jasshine.co": "Santiago Ariza",
        "david@jasshine.co": "David Andrade",
        "maria@jasshine.co": "Maria Alejandra",
        "camila@jasshine.co": "Camila Rojas",
        "luis@jasshine.co": "Luis Peña",
    }
    assert set(accounts) == {"admin@jasshine.co", *employees}
    for email, name in employees.items():
        assert accounts[email] == (name, "", "empleado")
    password_hash, role = accounts["admin@jasshine.co"][1:]
    assert role == "admin"
    assert bcrypt.checkpw(b"Admin12345", password_hash.encode())


def test_initial_seed_creates_admin_and_existing_employees_without_passwords(app):
    from backend.jasshine.models import Usuario

    with app.app_context():
        users = Usuario.query.all()

    employees = {
        "juan@jasshine.co",
        "santiago@jasshine.co",
        "david@jasshine.co",
        "maria@jasshine.co",
        "camila@jasshine.co",
        "luis@jasshine.co",
    }
    assert {user.email for user in users} == {"admin@jasshine.co", *employees}
    assert sum(user.rol == "admin" for user in users) == 1
    assert all(not user.contrasena for user in users if user.rol == "empleado")
