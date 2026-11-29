"""Autenticación y autorización (lo que antes hacía js/auth.js, ahora en el servidor)."""
from datetime import datetime, timedelta, timezone
import secrets
from functools import wraps

import bcrypt
import jwt
from flask import abort, current_app, flash, g, jsonify, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .models import Cliente, Empleado, Usuario, db

PASSWORD_MIN = 8


# ---------------------------------------------------------------- contraseñas
def validar_password(password):
    if not password or len(password) < PASSWORD_MIN:
        return f"La contraseña debe tener al menos {PASSWORD_MIN} caracteres."
    if len(password.encode("utf-8")) > 72:
        return "La contraseña no puede superar 72 bytes."
    return None


def hash_password(password):
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=10)).decode("ascii")


def verificar_password(usuario, password):
    stored_hash = usuario.contrasena or ""
    if not stored_hash or not password:
        return False
    try:
        if stored_hash.startswith(("$2a$", "$2b$", "$2y$")):
            return bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("ascii"))
        if check_password_hash(stored_hash, password):
            if len(password.encode("utf-8")) <= 72:
                usuario.contrasena = hash_password(password)
                db.session.flush()
            return True
    except (ValueError, TypeError, UnicodeEncodeError):
        return False
    return False


def generar_jwt(usuario, recordar=False):
    ahora = datetime.now(timezone.utc)
    if recordar:
        dias = int(current_app.config.get("JWT_DIAS_RECORDAR", 30))
        expira = ahora + timedelta(days=dias)
    else:
        horas = int(current_app.config.get("JWT_HORAS_EXPIRACION", 2))
        expira = ahora + timedelta(hours=horas)
    return jwt.encode(
        {
            "sub": str(usuario.id_usuario),
            "iss": "jasshine",
            "iat": ahora,
            "exp": expira,
            "nombre": usuario.nombre,
            "rol": usuario.rol,
        },
        current_app.config["JWT_SECRETO"],
        algorithm="HS256",
    )


def normalizar_email(email):
    return (email or "").strip().lower()


def email_ocupado(email, excepto_id=None):
    q = Usuario.query.filter(email__iexact=normalizar_email(email))
    if excepto_id is not None:
        q = q.filter(id_usuario__ne=excepto_id)
    return q.first() is not None


# ------------------------------------------------------------------- sesión
def usuario_actual():
    """Cuenta con la sesión iniciada (o None). Se valida contra la base en cada petición."""
    if "usuario" not in g:
        g.usuario = None
        uid = session.get("uid")
        if uid:
            u = db.session.get(Usuario, uid)
            if u and u.estado == "activo":
                g.usuario = u
            else:
                session.pop("uid", None)
    return g.usuario


def iniciar_sesion(usuario, recordar=False):
    session.clear()
    session["uid"] = usuario.id_usuario
    session["_csrf"] = secrets.token_hex(16)
    session.permanent = recordar


def cerrar_sesion():
    session.clear()


def crear_usuario(nombre, email, password, rol, estado="activo", documento=None):
    u = Usuario(
        nombre=nombre.strip(),
        documento=(documento or "").strip() or None,
        email=normalizar_email(email),
        contrasena=hash_password(password) if password else "",
        rol=rol,
        estado=estado,
    )
    db.session.add(u)
    db.session.flush()
    perfil_de(u)
    return u


def requiere_jwt(vista):
    @wraps(vista)
    def envoltura(*args, **kwargs):
        encabezado = request.headers.get("Authorization", "")
        esquema, separador, token = encabezado.partition(" ")
        if not separador or esquema.lower() != "bearer" or not token.strip():
            return jsonify({
                "exito": False,
                "mensaje": "Se requiere un token de acceso.",
                "datos": None,
            }), 401
        try:
            carga = jwt.decode(
                token.strip(),
                current_app.config["JWT_SECRETO"],
                algorithms=["HS256"],
                issuer="jasshine",
                options={"require": ["sub", "iss", "iat", "exp"]},
            )
            usuario = db.session.get(Usuario, int(carga["sub"]))
        except (jwt.InvalidTokenError, ValueError, TypeError):
            usuario = None
            carga = None
        if usuario is None or usuario.estado != "activo":
            return jsonify({
                "exito": False,
                "mensaje": "El token no es válido o expiró.",
                "datos": None,
            }), 401
        g.usuario_jwt = usuario
        g.carga_util_jwt = carga
        return vista(*args, **kwargs)
    return envoltura


def requiere_roles_jwt(*roles):
    def decorador(vista):
        @wraps(vista)
        @requiere_jwt
        def envoltura(*args, **kwargs):
            if g.usuario_jwt.rol not in roles:
                return jsonify({
                    "exito": False,
                    "mensaje": "Tu perfil no tiene permiso para realizar esta operación.",
                    "datos": None,
                }), 403
            return vista(*args, **kwargs)
        return envoltura
    return decorador


# --------------------------------------------------------- perfiles vinculados
def perfil_de(usuario):
    """Perfil de Cliente o Empleado de la cuenta (se crea si falta)."""
    if usuario.rol == "cliente":
        p = usuario.cliente
        if p is None:
            p = Cliente(
                id_usuario=usuario.id_usuario,
                nombre=usuario.nombre,
                email=usuario.email,
                telefono="",
            )
            db.session.add(p)
            db.session.flush()
        return p
    if usuario.rol == "empleado":
        p = usuario.empleado
        if p is None:
            p = Empleado(
                id_usuario=usuario.id_usuario, nombre=usuario.nombre, email=usuario.email,
                telefono="", especialidad="Lavador", estado="Disponible",
            )
            db.session.add(p)
            db.session.flush()
        return p
    return None


def sincronizar_perfil(usuario):
    """Mantiene el perfil igual que la cuenta cuando cambia nombre o correo."""
    p = perfil_de(usuario)
    if p is not None:
        p.nombre = usuario.nombre
        p.email = usuario.email


# ---------------------------------------------------------------------- CSRF
def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


def verificar_csrf():
    if request.method == "POST":
        if request.path.startswith("/api/") and request.is_json:
            return
        enviado = request.form.get("csrf_token", "")
        esperado = session.get("_csrf", "")
        if not esperado or not secrets.compare_digest(enviado, esperado):
            abort(400, description="Formulario vencido o inválido. Recarga la página e inténtalo de nuevo.")


# ---------------------------------------------------------------- decoradores
def login_required(vista):
    @wraps(vista)
    def envoltura(*args, **kwargs):
        if usuario_actual() is None:
            flash("Inicia sesión para continuar.", "error")
            return redirect(url_for("auth.login"))
        return vista(*args, **kwargs)
    return envoltura


def roles_requeridos(*roles):
    def decorador(vista):
        @wraps(vista)
        @login_required
        def envoltura(*args, **kwargs):
            if usuario_actual().rol not in roles:
                abort(403)
            return vista(*args, **kwargs)
        return envoltura
    return decorador


# ----------------------------------------------------------------------- menú
# (blueprint, etiqueta, ícono)
NAV = {
    "admin": [
        ("inicio", "Panel general", "panel"),
        ("empleados", "Empleados", "empleados"),
        ("usuarios", "Gestión de usuarios", "usuarios"),
        ("comisiones", "Comisiones", "comisiones"),
        ("agenda", "Agenda", "agenda"),
        ("servicio", "Servicios", "servicios"),
        ("facturacion", "Facturación", "facturacion"),
        ("reportes", "Reportes", "reportes"),
    ],
    "empleado": [
        ("inicio", "Inicio", "inicio"),
        ("agenda", "Mi agenda", "mi-agenda"),
        ("servicio", "Servicio", "servicio"),
        ("recibos", "Mis Recibos", "recibos"),
    ],
    "cliente": [
        ("inicio", "Inicio", "inicio"),
        ("agenda", "Mi agenda", "mi-agenda"),
        ("servicio", "Servicio", "servicio"),
        ("empleados", "Empleados", "empleados"),
        ("recibos", "Mis Recibos", "recibos"),
    ],
}

PANEL_CSS = {
    "admin": "panel-administrador.css",
    "empleado": "panel-empleado.css",
    "cliente": "panel-cliente.css",
}
