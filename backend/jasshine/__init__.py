"""JASSHINE — Lavadero Inteligente (aplicación web en Python / Flask)."""
import os
import secrets
from pathlib import Path
from datetime import timedelta

from flask import Flask, render_template
from flask import jsonify, request
from dotenv import load_dotenv
from sqlalchemy.engine import URL
from sqlalchemy.exc import OperationalError

from .helpers import registrar_filtros
from .icons import ICONS
from .models import db
from .security import NAV, PANEL_CSS, csrf_token, usuario_actual, verificar_csrf
from .seed import sembrar_si_vacia
from .exceptions import ErrorAplicacion


def _secret_key(instance_path):
    """Clave para firmar las sesiones: variable de entorno o archivo generado una vez."""
    env = os.environ.get("JASSHINE_SECRET")
    if env:
        return env
    ruta = Path(instance_path) / "secret.key"
    if not ruta.exists():
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(secrets.token_hex(32))
    return ruta.read_text().strip()


def _database_uri():
    uri = os.environ.get("DATABASE_URL")
    if uri:
        if uri.startswith("mysql://"):
            return uri.replace("mysql://", "mysql+pymysql://", 1)
        return uri

    user = os.environ.get("MYSQL_USER")
    database = os.environ.get("MYSQL_DATABASE")
    if not user or not database:
        return None
    return URL.create(
        "mysql+pymysql",
        username=user,
        password=os.environ.get("MYSQL_PASSWORD", ""),
        host=os.environ.get("MYSQL_HOST", "127.0.0.1"),
        port=int(os.environ.get("MYSQL_PORT", "3306")),
        database=database,
        query={"charset": "utf8mb4"},
    ).render_as_string(hide_password=False)


def create_app(config=None):
    project_root = Path(__file__).resolve().parents[2]
    load_dotenv(project_root / ".env", override=False)
    app = Flask(
        __name__,
        instance_relative_config=True,
        instance_path=str(project_root / "instance"),
        template_folder=str(project_root / "frontend" / "templates"),
        static_folder=str(project_root / "frontend" / "static"),
    )
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    app.config.update(
        SECRET_KEY=_secret_key(app.instance_path),
        JWT_SECRETO=(
            os.environ.get("JWT_SECRETO")
            or os.environ.get("JASSHINE_SECRET")
            or _secret_key(app.instance_path)
        ),
        JWT_HORAS_EXPIRACION=int(os.environ.get("JWT_HORAS_EXPIRACION", "2")),
        JWT_DIAS_RECORDAR=int(os.environ.get("JWT_DIAS_RECORDAR", "30")),
        TOKEN_MINUTOS_EXPIRACION=int(os.environ.get("TOKEN_MINUTOS_EXPIRACION", "15")),
        CORREO_MODO=os.environ.get("CORREO_MODO", "consola").lower(),
        SMTP_SERVIDOR=os.environ.get("SMTP_SERVIDOR", ""),
        SMTP_PUERTO=int(os.environ.get("SMTP_PUERTO", "587")),
        SMTP_USUARIO=os.environ.get("SMTP_USUARIO", ""),
        SMTP_CLAVE=os.environ.get("SMTP_CLAVE", ""),
        CORREO_REMITENTE=os.environ.get("CORREO_REMITENTE", ""),
        URL_BASE_APLICACION=os.environ.get("URL_BASE_APLICACION", "http://127.0.0.1:5000"),
        PERMANENT_SESSION_LIFETIME=timedelta(days=30),
        SQLALCHEMY_DATABASE_URI=_database_uri(),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if config:
        app.config.update(config)

    if len(app.config["JWT_SECRETO"]) < 32:
        raise RuntimeError("JWT_SECRETO debe tener al menos 32 caracteres.")
    if app.config["CORREO_MODO"] not in ("consola", "smtp"):
        raise RuntimeError("CORREO_MODO debe ser 'consola' o 'smtp'.")
    if app.config["CORREO_MODO"] == "smtp" and not all(
        app.config[key] for key in ("SMTP_SERVIDOR", "SMTP_USUARIO", "SMTP_CLAVE", "CORREO_REMITENTE")
    ):
        raise RuntimeError("Configura SMTP_SERVIDOR, SMTP_USUARIO, SMTP_CLAVE y CORREO_REMITENTE.")
    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        raise RuntimeError(
            "Falta DATABASE_URL o la configuración MYSQL_USER y MYSQL_DATABASE."
        )
    db.init_app(app)
    registrar_filtros(app)
    app.jinja_env.globals["csrf_token"] = csrf_token

    from .views import registrar_modulos
    registrar_modulos(app)

    app.before_request(verificar_csrf)

    @app.get("/health")
    def health():
        return jsonify({"estado": "ok"}), 200

    @app.context_processor
    def contexto_global():
        u = usuario_actual()
        return {
            "ICONS": ICONS,
            "usuario": u,
            "perfil": (u.cliente or u.empleado) if u else None,
            "csrf_token": csrf_token,
            "NAV": NAV.get(u.rol, []) if u else [],
            "PANEL_CSS": PANEL_CSS.get(u.rol) if u else None,
        }

    def pagina_error(codigo, titulo, mensaje):
        return render_template("error.html", codigo=codigo, titulo=titulo, mensaje=mensaje), codigo

    @app.errorhandler(400)
    def e400(err):
        if request.path.startswith("/api/"):
            return jsonify({
                "exito": False,
                "mensaje": getattr(err, "description", "") or "Solicitud no válida.",
                "datos": None,
            }), 400
        return pagina_error(400, "Solicitud no válida", getattr(err, "description", "") or "No se pudo procesar la solicitud.")

    @app.errorhandler(403)
    def e403(err):
        if request.path.startswith("/api/"):
            return jsonify({
                "exito": False,
                "mensaje": "Tu perfil no tiene permiso para realizar esta operación.",
                "datos": None,
            }), 403
        return pagina_error(403, "Sin acceso", "Tu cuenta no tiene permiso para ver esta sección.")

    @app.errorhandler(404)
    def e404(err):
        if request.path.startswith("/api/"):
            return jsonify({
                "exito": False,
                "mensaje": "El recurso no existe.",
                "datos": None,
            }), 404
        return pagina_error(404, "Página no encontrada", "La página que buscas no existe.")

    @app.errorhandler(OperationalError)
    def error_base_datos(err):
        db.session.rollback()
        if request.path.startswith("/api/"):
            return jsonify({
                "exito": False,
                "mensaje": "La base de datos no está disponible.",
                "datos": None,
            }), 503
        return pagina_error(503, "Base de datos no disponible", "No se pudo conectar con la base de datos.")

    @app.errorhandler(ErrorAplicacion)
    def error_aplicacion(err):
        if request.path.startswith("/api/"):
            return jsonify({
                "exito": False,
                "mensaje": err.mensaje,
                "datos": err.datos,
            }), err.codigo
        return pagina_error(
            err.codigo,
            "Solicitud no válida",
            err.mensaje,
        )

    with app.app_context():
        db.create_all()
        if not app.config.get("SKIP_DATABASE_SEED"):
            sembrar_si_vacia()

    return app
