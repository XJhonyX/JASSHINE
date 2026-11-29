"""Casos de uso de autenticacion, JWT y recuperacion de contrasena."""
from datetime import datetime, timedelta
import hashlib
import re
import secrets
import smtplib
from urllib.parse import quote

from flask import current_app, url_for

from .correo import enviar_enlace_recuperacion
from .models import Q, ROLES, TokenRecuperacion, Usuario, db
from .security import (
    generar_jwt,
    hash_password,
    iniciar_sesion,
    normalizar_email,
    perfil_de,
    validar_password,
    verificar_password,
)

MENSAJE_LOGIN_FALLIDO = "Credenciales incorrectas o el tipo de usuario no corresponde."
MENSAJE_RECUPERACION = (
    "Si el correo está registrado, recibirás un enlace para restablecer la contraseña."
)


def correo_valido(correo):
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", correo or ""))


def _clave_segura(clave):
    if validar_password(clave):
        return False
    return (
        any(caracter.isupper() for caracter in clave)
        and any(caracter.islower() for caracter in clave)
        and any(caracter.isdigit() for caracter in clave)
    )


def _usuario_publico(usuario):
    return {
        "idUsuario": usuario.id_usuario,
        "nombreCompleto": usuario.nombre,
        "tipoUsuario": usuario.rol,
        "correo": usuario.email,
    }


def registrar_cliente(datos):
    nombre = str(datos.get("nombreCompleto", "")).strip()
    documento = str(datos.get("documento", "")).strip()
    correo = normalizar_email(datos.get("correo", ""))
    clave = str(datos.get("clave", ""))
    confirmar = str(datos.get("confirmarClave", ""))
    tipo = datos.get("tipoUsuario")

    if tipo != "cliente":
        return False, "El registro público solo permite crear cuentas de cliente.", 400
    if not nombre or len(nombre) > 100:
        return False, "Escribe un nombre válido (máximo 100 caracteres).", 400
    if not documento or len(documento) > 40:
        return False, "Escribe un documento válido.", 400
    if not correo_valido(correo):
        return False, "Escribe un correo electrónico válido.", 400
    if not _clave_segura(clave):
        return False, "La contraseña necesita mínimo 8 caracteres, una mayúscula, una minúscula y un número.", 400
    if clave != confirmar:
        return False, "Las contraseñas no coinciden.", 400

    existente = Usuario.query.filter(
        Q(email__iexact=correo) | Q(documento=documento)
    ).first()
    if existente:
        return False, "Ya existe una cuenta con ese correo o documento.", 409

    usuario = Usuario(
        nombre=nombre,
        documento=documento,
        email=correo,
        contrasena=hash_password(clave),
        rol="cliente",
        estado="activo",
    )
    db.session.add(usuario)
    db.session.flush()
    perfil_de(usuario)
    db.session.commit()
    iniciar_sesion(usuario)
    return True, f"¡Bienvenido(a), {usuario.primer_nombre}! Tu cuenta fue creada.", 201


def iniciar_sesion_api(datos):
    identificador = str(datos.get("usuario", "")).strip()
    clave = str(datos.get("clave", ""))
    tipo = datos.get("tipoUsuario")
    recordar = datos.get("recordarDispositivo", False)
    if not identificador or not clave or tipo not in ROLES or not isinstance(recordar, bool):
        return False, "Complete el tipo de usuario, el usuario y la contraseña.", None, 400

    if "@" in identificador:
        criterio = Q(email__iexact=normalizar_email(identificador))
    else:
        criterio = Q(documento=identificador)
    usuario = Usuario.query.filter(criterio).first()

    valido = usuario is not None and usuario.estado == "activo" and usuario.rol == tipo
    if not valido or not verificar_password(usuario, clave):
        db.session.rollback()
        return False, MENSAJE_LOGIN_FALLIDO, None, 401

    db.session.commit()
    iniciar_sesion(usuario, recordar=recordar)
    return True, f"Bienvenido(a), {usuario.nombre}.", {
        "token": generar_jwt(usuario, recordar=recordar),
        "usuario": _usuario_publico(usuario),
    }, 200


def solicitar_recuperacion(correo):
    correo = normalizar_email(correo)
    if not correo_valido(correo):
        return False

    usuario = Usuario.query.filter(email__iexact=correo, estado="activo").first()
    if usuario is None:
        return False

    TokenRecuperacion.query.filter_by(
        id_usuario=usuario.id_usuario, usado=False,
    ).delete(synchronize_session=False)
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    vence = datetime.now() + timedelta(
        minutes=int(current_app.config["TOKEN_MINUTOS_EXPIRACION"])
    )
    db.session.add(TokenRecuperacion(
        id_usuario=usuario.id_usuario,
        token_hash=token_hash,
        fecha_expiracion=vence,
        usado=False,
    ))
    db.session.commit()

    base = current_app.config["URL_BASE_APLICACION"].rstrip("/")
    enlace = f"{base}{url_for('auth.restablecer_page')}?token={quote(token)}"
    try:
        enviar_enlace_recuperacion(usuario.email, usuario.nombre, enlace)
    except (OSError, smtplib.SMTPException):
        current_app.logger.exception("No se pudo enviar el enlace de recuperación.")
        TokenRecuperacion.query.filter_by(token_hash=token_hash).delete()
        db.session.commit()
        return False
    return True


def restablecer_contrasena(token, clave, confirmar):
    if not token:
        return False, "El enlace no es válido o expiró.", 400
    if not _clave_segura(clave):
        return False, "La contraseña necesita mínimo 8 caracteres, una mayúscula, una minúscula y un número.", 400
    if clave != confirmar:
        return False, "Las contraseñas no coinciden.", 400

    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    ahora = datetime.now()
    recuperacion = TokenRecuperacion.query.filter_by(token_hash=token_hash).first()
    if (
        recuperacion is None
        or recuperacion.usado
        or recuperacion.fecha_expiracion <= ahora
    ):
        return False, "El enlace no es válido o ya expiró. Solicita uno nuevo.", 400

    consumidos = TokenRecuperacion.query.filter(
        TokenRecuperacion.id_token == recuperacion.id_token,
        TokenRecuperacion.usado.is_(False),
        TokenRecuperacion.fecha_expiracion > ahora,
    ).update({"usado": True}, synchronize_session=False)
    if consumidos != 1:
        db.session.rollback()
        return False, "El enlace no es válido o ya expiró. Solicita uno nuevo.", 400

    usuario = db.session.get(Usuario, recuperacion.id_usuario)
    if usuario is None or usuario.estado != "activo":
        db.session.rollback()
        return False, "El enlace no es válido o ya expiró. Solicita uno nuevo.", 400
    usuario.contrasena = hash_password(clave)
    db.session.commit()
    return True, "Contraseña actualizada correctamente.", 200
