"""Vistas web y API REST de autenticación."""
from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, session, url_for

from ..auth_service import (
    MENSAJE_RECUPERACION,
    MENSAJE_LOGIN_FALLIDO,
    correo_valido,
    iniciar_sesion_api,
    registrar_cliente,
    restablecer_contrasena,
    solicitar_recuperacion,
)
from ..models import Q, ROLES, Usuario, db
from ..security import (
    cerrar_sesion,
    crear_usuario,
    email_ocupado,
    iniciar_sesion,
    normalizar_email,
    requiere_jwt,
    usuario_actual,
    validar_password,
    verificar_password,
)

bp = Blueprint("auth", __name__)

def _responder_json(exito, mensaje, datos=None, codigo_estado=200):
    return jsonify({"exito": exito, "mensaje": mensaje, "datos": datos}), codigo_estado


def _leer_json():
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        return None
    return {
        clave: valor.strip() if isinstance(valor, str) and "clave" not in clave.lower() else valor
        for clave, valor in datos.items()
    }


@bp.post("/api/autenticacion/registro")
def api_registro():
    datos = _leer_json()
    if datos is None:
        return _responder_json(False, "El cuerpo de la solicitud debe ser JSON.", codigo_estado=400)
    exito, mensaje, codigo = registrar_cliente(datos)
    usuario = usuario_actual() if exito else None
    respuesta = {"usuario": {
        "idUsuario": usuario.id_usuario,
        "nombreCompleto": usuario.nombre,
        "tipoUsuario": usuario.rol,
        "correo": usuario.email,
    }} if usuario else None
    return _responder_json(exito, mensaje, respuesta, codigo)


@bp.post("/api/autenticacion/login")
def api_login():
    datos = _leer_json()
    if datos is None:
        return _responder_json(False, "El cuerpo de la solicitud debe ser JSON.", codigo_estado=400)
    exito, mensaje, contenido, codigo = iniciar_sesion_api(datos)
    return _responder_json(exito, mensaje, contenido, codigo)


@bp.post("/api/autenticacion/recuperar")
def api_recuperar():
    datos = _leer_json()
    if datos is None:
        return _responder_json(False, "El cuerpo de la solicitud debe ser JSON.", codigo_estado=400)
    correo = str(datos.get("correo", ""))
    if not correo_valido(correo) or len(correo) > 150:
        return _responder_json(False, "Escribe un correo electrónico válido.", codigo_estado=400)
    solicitar_recuperacion(correo)
    return _responder_json(True, MENSAJE_RECUPERACION)


@bp.post("/api/autenticacion/restablecer")
def api_restablecer():
    datos = _leer_json()
    if datos is None:
        return _responder_json(False, "El cuerpo de la solicitud debe ser JSON.", codigo_estado=400)
    exito, mensaje, codigo = restablecer_contrasena(
        str(datos.get("token", "")),
        str(datos.get("nuevaClave", "")),
        str(datos.get("confirmarClave", "")),
    )
    return _responder_json(exito, mensaje, codigo_estado=codigo)


@bp.get("/api/autenticacion/perfil")
@requiere_jwt
def api_perfil():
    usuario = g.usuario_jwt
    return _responder_json(True, "Perfil consultado.", {
        "idUsuario": usuario.id_usuario,
        "nombreCompleto": usuario.nombre,
        "tipoUsuario": usuario.rol,
        "correo": usuario.email,
        "backend": "Python · Flask",
    })


@bp.route("/login", methods=["GET", "POST"])
def login():
    if usuario_actual():
        return redirect(url_for("inicio.index"))

    email, rol, error = "", "", None
    if request.method == "POST":
        email = request.form.get("email", "")
        password = request.form.get("password", "")
        rol = request.form.get("rol", "")
        if rol not in ROLES:
            rol = ""

        if not rol:
            error = "Por favor selecciona tu tipo de usuario antes de ingresar."
        else:
            identificador = email.strip()
            if "@" in identificador:
                criterio = Q(email__iexact=normalizar_email(identificador))
            else:
                criterio = Q(documento=identificador)
            usuario = Usuario.query.filter(criterio).first()
            valido = usuario is not None and usuario.estado == "activo" and usuario.rol == rol
            if valido and verificar_password(usuario, password):
                db.session.commit()
                iniciar_sesion(usuario)
                return redirect(url_for("inicio.index"))
            db.session.rollback()
            error = MENSAJE_LOGIN_FALLIDO

    return render_template("auth/login.html", email=email, rol=rol, error=error)


@bp.route("/registro", methods=["GET", "POST"])
def registro():
    if usuario_actual():
        return redirect(url_for("inicio.index"))

    nombre, email, error = "", "", None
    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        email = request.form.get("email", "")
        password = request.form.get("password", "")
        if not nombre:
            error = "Escribe tu nombre completo."
        elif email_ocupado(email):
            error = "Ya existe una cuenta con ese correo."
        else:
            error = validar_password(password)
        if error is None:
            # La cuenta que se crea aquí es la que queda con la sesión iniciada.
            usuario = crear_usuario(nombre, email, password, "cliente")
            db.session.commit()
            iniciar_sesion(usuario)
            flash(f"¡Bienvenido, {usuario.primer_nombre}! Tu cuenta fue creada.", "ok")
            return redirect(url_for("inicio.index"))

    return render_template("auth/registro.html", nombre=nombre, email=email, error=error)


@bp.route("/recuperar", methods=["GET", "POST"])
def recuperar():
    if request.method == "POST":
        correo = request.form.get("email", "")
        solicitar_recuperacion(correo)
        flash(MENSAJE_RECUPERACION, "info")
        return redirect(url_for("auth.recuperar"))
    return render_template("auth/recuperar.html")


@bp.get("/restablecer")
def restablecer_page():
    return render_template("auth/restablecer.html", token=request.args.get("token", ""))


@bp.route("/logout", methods=["POST"])
def logout():
    cerrar_sesion()
    return redirect(url_for("public.index"))
