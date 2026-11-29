from datetime import datetime, timedelta
import hashlib
import re
from urllib.parse import parse_qs, urlparse

import jwt
from werkzeug.security import generate_password_hash

from backend.jasshine.models import TokenRecuperacion, Usuario, db


def register(client, **overrides):
    payload = {
        "tipoUsuario": "cliente",
        "nombreCompleto": "Laura Gómez",
        "documento": "123456789",
        "correo": "laura@example.com",
        "clave": "ClaveSegura123",
        "confirmarClave": "ClaveSegura123",
    }
    payload.update(overrides)
    return client.post("/api/autenticacion/registro", json=payload)


def test_login_emits_jwt_for_document_and_profile_requires_it(app):
    registration = register(app.test_client())
    assert registration.status_code == 201
    client = app.test_client()
    response = client.post("/api/autenticacion/login", json={
        "usuario": "123456789",
        "clave": "ClaveSegura123",
        "tipoUsuario": "cliente",
        "recordarDispositivo": True,
    })

    assert response.status_code == 200
    result = response.get_json()
    assert set(result) == {"exito", "mensaje", "datos"}
    assert result["exito"] is True
    token = result["datos"]["token"]
    claims = jwt.decode(
        token,
        app.config["JWT_SECRETO"],
        algorithms=["HS256"],
        issuer="jasshine",
    )
    assert claims["sub"] == str(registration.get_json()["datos"]["usuario"]["idUsuario"])
    assert claims["rol"] == "cliente"
    assert claims["exp"] - claims["iat"] == 30 * 24 * 60 * 60

    unauthorized = app.test_client().get("/api/autenticacion/perfil")
    assert unauthorized.status_code == 401
    profile = client.get(
        "/api/autenticacion/perfil",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert profile.status_code == 200
    assert profile.get_json()["datos"]["correo"] == "laura@example.com"


def test_login_uses_same_error_for_unknown_password_and_wrong_role(app):
    assert register(app.test_client()).status_code == 201
    client = app.test_client()
    requests = [
        {"usuario": "unknown@example.com", "clave": "Incorrecta123", "tipoUsuario": "cliente"},
        {"usuario": "laura@example.com", "clave": "Incorrecta123", "tipoUsuario": "cliente"},
        {"usuario": "laura@example.com", "clave": "ClaveSegura123", "tipoUsuario": "admin"},
    ]
    responses = [client.post("/api/autenticacion/login", json=data) for data in requests]

    assert [response.status_code for response in responses] == [401, 401, 401]
    assert len({response.get_json()["mensaje"] for response in responses}) == 1
    assert responses[0].get_json()["datos"] is None


def test_registration_validates_identity_and_only_allows_customer_role(app):
    first = register(app.test_client())
    duplicate = register(app.test_client(), correo="other@example.com")
    elevated = register(app.test_client(), tipoUsuario="admin")

    assert first.status_code == 201
    assert duplicate.status_code == 409
    assert elevated.status_code == 400
    with app.app_context():
        usuario = Usuario.query.filter_by(documento="123456789").one()
        assert usuario.cliente is not None
        assert usuario.contrasena.startswith("$2b$10$")


def test_recovery_is_generic_hashes_tokens_and_allows_single_use(app, capfd):
    assert register(app.test_client()).status_code == 201
    client = app.test_client()
    unknown = client.post(
        "/api/autenticacion/recuperar",
        json={"correo": "missing@example.com"},
    )
    requested = client.post(
        "/api/autenticacion/recuperar",
        json={"correo": "laura@example.com"},
    )
    assert unknown.status_code == requested.status_code == 200
    assert unknown.get_json()["mensaje"] == requested.get_json()["mensaje"]

    output = capfd.readouterr().out
    link = re.search(r"Enlace .*: (https?://\S+)", output).group(1)
    token = parse_qs(urlparse(link).query)["token"][0]
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    with app.app_context():
        recovery = TokenRecuperacion.query.filter_by(token_hash=token_hash).one()
        assert recovery.usado is False
        assert recovery.token_hash != token

    reset_payload = {
        "token": token,
        "nuevaClave": "NuevaClave123",
        "confirmarClave": "NuevaClave123",
    }
    changed = client.post("/api/autenticacion/restablecer", json=reset_payload)
    replay = client.post("/api/autenticacion/restablecer", json=reset_payload)
    assert changed.status_code == 200
    assert changed.get_json()["exito"] is True
    assert replay.status_code == 400

    login_response = app.test_client().post("/api/autenticacion/login", json={
        "usuario": "laura@example.com",
        "clave": "NuevaClave123",
        "tipoUsuario": "cliente",
    })
    assert login_response.status_code == 200


def test_recovery_request_invalidates_previous_token_and_expired_token_is_rejected(app, capfd):
    assert register(app.test_client()).status_code == 201
    client = app.test_client()
    for _ in range(2):
        response = client.post(
            "/api/autenticacion/recuperar",
            json={"correo": "laura@example.com"},
        )
        assert response.status_code == 200
    links = re.findall(r"Enlace .*: (https?://\S+)", capfd.readouterr().out)
    old_token, current_token = [
        parse_qs(urlparse(link).query)["token"][0] for link in links
    ]
    with app.app_context():
        assert TokenRecuperacion.query.filter_by(usado=False).count() == 1

    expired = TokenRecuperacion(
        id_usuario=1,
        token_hash=hashlib.sha256(b"expired").hexdigest(),
        fecha_expiracion=datetime.now() - timedelta(minutes=1),
        usado=True,
    )
    with app.app_context():
        db.session.add(expired)
        db.session.commit()
    invalidated = client.post("/api/autenticacion/restablecer", json={
        "token": old_token,
        "nuevaClave": "NuevaClave123",
        "confirmarClave": "NuevaClave123",
    })
    response = client.post("/api/autenticacion/restablecer", json={
        "token": "expired",
        "nuevaClave": "NuevaClave123",
        "confirmarClave": "NuevaClave123",
    })
    assert invalidated.status_code == 400
    assert response.status_code == 400
    assert old_token != current_token


def test_legacy_werkzeug_hash_is_rehashed_to_bcrypt_after_successful_login(app):
    with app.app_context():
        usuario = Usuario(
            nombre="Cuenta anterior",
            email="anterior@example.com",
            contrasena=generate_password_hash("ClaveVieja123"),
            rol="admin",
            estado="activo",
        )
        db.session.add(usuario)
        db.session.commit()

    response = app.test_client().post("/api/autenticacion/login", json={
        "usuario": "anterior@example.com",
        "clave": "ClaveVieja123",
        "tipoUsuario": "admin",
    })
    assert response.status_code == 200
    with app.app_context():
        actualizado = Usuario.query.filter_by(email="anterior@example.com").one()
        assert actualizado.contrasena.startswith("$2b$10$")


def test_dashboard_api_summary_and_admin_crud(app):
    login = app.test_client().post("/api/autenticacion/login", json={
        "usuario": "admin@jasshine.co",
        "clave": "Admin12345",
        "tipoUsuario": "admin",
    })
    assert login.status_code == 200
    token = login.get_json()["datos"]["token"]
    headers = {"Authorization": f"Bearer {token}"}

    resumen = app.test_client().get("/api/dashboard/resumen", headers=headers)
    assert resumen.status_code == 200
    assert resumen.get_json()["exito"] is True
    assert "totales" in resumen.get_json()["datos"]

    usuarios = app.test_client().get("/api/usuarios?q=Admin&porPagina=5", headers=headers)
    assert usuarios.status_code == 200
    datos = usuarios.get_json()["datos"]
    assert datos["total"] >= 1
    assert datos["registros"][0]["rol"] == "admin"

    creado = app.test_client().post("/api/empleados", headers=headers, json={
        "nombre": "Carlos API",
        "correo": "carlos-api@jasshine.co",
        "clave": "Carlos12345",
        "telefono": "3001234567",
        "especialidad": "Lavador",
        "estado": "Disponible",
    })
    assert creado.status_code == 201
    empleado_id = creado.get_json()["datos"]["id"]

    actualizado = app.test_client().put(
        f"/api/empleados/{empleado_id}",
        headers=headers,
        json={"especialidad": "Lavador senior", "estado": "Descansando"},
    )
    assert actualizado.status_code == 200
    assert actualizado.get_json()["datos"]["especialidad"] == "Lavador senior"

    eliminado = app.test_client().delete(
        f"/api/empleados/{empleado_id}",
        headers=headers,
    )
    assert eliminado.status_code == 200


def test_dashboard_api_requires_jwt_and_admin_role(app):
    anonimo = app.test_client().get("/api/dashboard/resumen")
    assert anonimo.status_code == 401
    assert anonimo.get_json()["exito"] is False

    registro = register(app.test_client())
    assert registro.status_code == 201
    login = app.test_client().post("/api/autenticacion/login", json={
        "usuario": "laura@example.com",
        "clave": "ClaveSegura123",
        "tipoUsuario": "cliente",
    })
    token = login.get_json()["datos"]["token"]
    response = app.test_client().get(
        "/api/usuarios",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
    assert response.get_json()["datos"] is None


def test_legacy_password_over_bcrypt_limit_remains_authenticatable(app):
    password = "Clave" + ("larga" * 18) + "123"
    with app.app_context():
        usuario = Usuario(
            nombre="Cuenta anterior",
            email="anterior-larga@example.com",
            contrasena=generate_password_hash(password),
            rol="admin",
            estado="activo",
        )
        db.session.add(usuario)
        db.session.commit()
        hash_anterior = usuario.contrasena

    response = app.test_client().post("/api/autenticacion/login", json={
        "usuario": "anterior-larga@example.com",
        "clave": password,
        "tipoUsuario": "admin",
    })
    assert response.status_code == 200
    with app.app_context():
        actualizado = Usuario.query.filter_by(email="anterior-larga@example.com").one()
        assert actualizado.contrasena == hash_anterior
