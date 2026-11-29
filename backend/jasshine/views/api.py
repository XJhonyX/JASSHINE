from datetime import date, datetime, time, timedelta

from flask import Blueprint, g, jsonify, request
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError, OperationalError

from ..exceptions import (
    ErrorConflicto,
    ErrorNoEncontrado,
    ErrorPermiso,
    ErrorValidacion,
)
from ..models import (
    Comision,
    Empleado,
    Recibo,
    Reserva,
    Servicio,
    Usuario,
    db,
)
from ..security import (
    crear_usuario,
    email_ocupado,
    hash_password,
    normalizar_email,
    requiere_jwt,
    requiere_roles_jwt,
    sincronizar_perfil,
    validar_password,
)

bp = Blueprint("api_crud", __name__, url_prefix="/api")


def respuesta(exito, mensaje, datos=None, codigo=200):
    return jsonify({"exito": exito, "mensaje": mensaje, "datos": datos}), codigo


def cuerpo():
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        raise ErrorValidacion("El cuerpo debe ser un objeto JSON.")
    return datos


def rango_dia(dia):
    inicio = datetime.combine(dia, time.min)
    return inicio, inicio + timedelta(days=1)


def resumen_administrador():
    hoy = date.today()
    inicio, fin = rango_dia(hoy)
    ingresos = sum(
        float(r.total or 0)
        for r in Recibo.query.filter(
            Recibo.fecha_emision >= inicio,
            Recibo.fecha_emision < fin,
            Recibo.estado != "Anulado",
        ).all()
    )
    lavados = Servicio.query.filter(
        Servicio.estado == "Completado",
        Servicio.fecha_fin >= inicio,
        Servicio.fecha_fin < fin,
    ).count()
    pendientes = Servicio.query.filter(Servicio.estado.in_(("En espera", "En curso"))).count()
    comisiones = sum(
        float(c.monto or 0)
        for c in Comision.query.filter(
            Comision.fecha_calculo >= inicio,
            Comision.fecha_calculo < fin,
        ).all()
    )
    return {
        "ingresosHoy": ingresos,
        "lavadosHoy": lavados,
        "pendientes": pendientes,
        "comisionesHoy": comisiones,
        "totales": {
            "usuarios": Usuario.query.count(),
            "empleados": Empleado.query.count(),
            "reservas": Reserva.query.count(),
        },
    }


def usuario_json(usuario):
    return {
        "id": usuario.id_usuario,
        "nombre": usuario.nombre,
        "documento": usuario.documento,
        "correo": usuario.email,
        "rol": usuario.rol,
        "estado": usuario.estado,
    }


def empleado_json(empleado):
    return {
        "id": empleado.id_empleado,
        "nombre": empleado.nombre,
        "correo": empleado.email,
        "telefono": empleado.telefono,
        "especialidad": empleado.especialidad,
        "estado": empleado.estado,
        "idUsuario": empleado.id_usuario,
    }


@bp.route("/dashboard/resumen")
@requiere_jwt
def dashboard_resumen():
    usuario = g.usuario_jwt
    if usuario.rol == "admin":
        datos = resumen_administrador()
    elif usuario.rol == "empleado":
        empleado = usuario.empleado
        hoy = date.today()
        inicio, fin = rango_dia(hoy)
        datos = {
            "lavadosHoy": Servicio.query.filter(
                Servicio.id_empleado == empleado.id_empleado,
                Servicio.estado == "Completado",
                Servicio.fecha_fin >= inicio,
                Servicio.fecha_fin < fin,
            ).count(),
            "pendientes": Servicio.query.filter(
                Servicio.id_empleado == empleado.id_empleado,
                Servicio.estado.in_(("En espera", "En curso")),
            ).count(),
        }
    else:
        cliente = usuario.cliente
        datos = {
            "reservas": Reserva.query.filter_by(id_cliente=cliente.id_cliente).count(),
            "pendientes": Reserva.query.filter(
                Reserva.id_cliente == cliente.id_cliente,
                Reserva.estado.in_(("Pendiente", "Confirmada")),
            ).count(),
        }
    return respuesta(True, "Resumen obtenido.", datos)


@bp.route("/usuarios")
@requiere_roles_jwt("admin")
def listar_usuarios():
    pagina = max(request.args.get("pagina", 1, type=int) or 1, 1)
    por_pagina = min(max(request.args.get("porPagina", 20, type=int) or 20, 1), 100)
    consulta = Usuario.query
    busqueda = (request.args.get("q") or "").strip()
    rol = (request.args.get("rol") or "").strip()
    estado = (request.args.get("estado") or "").strip()
    if busqueda:
        consulta = consulta.filter(or_(
            Usuario.nombre.ilike(f"%{busqueda}%"),
            Usuario.email.ilike(f"%{busqueda}%"),
        ))
    if rol:
        consulta = consulta.filter_by(rol=rol)
    if estado:
        consulta = consulta.filter_by(estado=estado)
    consulta = consulta.order_by(Usuario.id_usuario.asc())
    total = consulta.count()
    paginas = (total + por_pagina - 1) // por_pagina
    registros = consulta.limit(por_pagina).offset((pagina - 1) * por_pagina).all()
    datos = {
        "registros": [usuario_json(u) for u in registros],
        "pagina": pagina,
        "porPagina": por_pagina,
        "total": total,
        "paginas": paginas,
    }
    return respuesta(True, "Usuarios obtenidos.", datos)


@bp.route("/usuarios/<int:id_usuario>", methods=["GET"])
@requiere_roles_jwt("admin")
def obtener_usuario(id_usuario):
    usuario = db.session.get(Usuario, id_usuario)
    if usuario is None:
        raise ErrorNoEncontrado("El usuario no existe.")
    return respuesta(True, "Usuario obtenido.", usuario_json(usuario))


@bp.route("/usuarios", methods=["POST"])
@requiere_roles_jwt("admin")
def crear_usuario_api():
    datos = cuerpo()
    nombre = (datos.get("nombre") or "").strip()
    correo = normalizar_email(datos.get("correo"))
    rol = datos.get("rol")
    estado = datos.get("estado") or "activo"
    password = datos.get("clave") or datos.get("password") or ""
    if not nombre:
        raise ErrorValidacion("El nombre es obligatorio.")
    if rol not in ("admin", "empleado", "cliente"):
        raise ErrorValidacion("El rol no es válido.")
    if estado not in ("activo", "inactivo", "suspendida"):
        raise ErrorValidacion("El estado no es válido.")
    error = validar_password(password)
    if error:
        raise ErrorValidacion(error)
    if email_ocupado(correo):
        raise ErrorConflicto("Ya existe una cuenta con ese correo.")
    try:
        usuario = crear_usuario(
            nombre,
            correo,
            password,
            rol,
            estado,
            datos.get("documento"),
        )
        db.session.commit()
    except IntegrityError as err:
        db.session.rollback()
        raise ErrorConflicto("No se pudo crear el usuario por datos duplicados.") from err
    return respuesta(True, "Usuario creado.", usuario_json(usuario), 201)


@bp.route("/usuarios/<int:id_usuario>", methods=["PUT"])
@requiere_roles_jwt("admin")
def actualizar_usuario(id_usuario):
    usuario = db.session.get(Usuario, id_usuario)
    if usuario is None:
        raise ErrorNoEncontrado("El usuario no existe.")
    datos = cuerpo()
    nombre = (datos.get("nombre") or usuario.nombre).strip()
    correo = normalizar_email(datos.get("correo") or usuario.email)
    rol = datos.get("rol") or usuario.rol
    estado = datos.get("estado") or usuario.estado
    if not nombre:
        raise ErrorValidacion("El nombre es obligatorio.")
    if rol not in ("admin", "empleado", "cliente"):
        raise ErrorValidacion("El rol no es válido.")
    if estado not in ("activo", "inactivo", "suspendida"):
        raise ErrorValidacion("El estado no es válido.")
    if usuario.id_usuario == g.usuario_jwt.id_usuario and (
        rol != "admin" or estado != "activo"
    ):
        raise ErrorPermiso("No puedes quitarte el acceso de administrador a ti mismo.")
    if email_ocupado(correo, excepto_id=usuario.id_usuario):
        raise ErrorConflicto("Ya existe una cuenta con ese correo.")
    password = datos.get("clave") or datos.get("password")
    if password:
        error = validar_password(password)
        if error:
            raise ErrorValidacion(error)
    usuario.nombre = nombre
    usuario.email = correo
    usuario.rol = rol
    usuario.estado = estado
    if datos.get("documento") is not None:
        usuario.documento = str(datos["documento"]).strip() or None
    if password:
        usuario.contrasena = hash_password(password)
    try:
        db.session.commit()
    except IntegrityError as err:
        db.session.rollback()
        raise ErrorConflicto("No se pudo actualizar el usuario por datos duplicados.") from err
    return respuesta(True, "Usuario actualizado.", usuario_json(usuario))


@bp.route("/usuarios/<int:id_usuario>", methods=["DELETE"])
@requiere_roles_jwt("admin")
def eliminar_usuario(id_usuario):
    usuario = db.session.get(Usuario, id_usuario)
    if usuario is None:
        raise ErrorNoEncontrado("El usuario no existe.")
    if usuario.id_usuario == g.usuario_jwt.id_usuario:
        raise ErrorPermiso("No puedes eliminar tu propia cuenta.")
    try:
        if usuario.cliente is not None:
            for vehiculo in usuario.cliente.vehiculos:
                db.session.delete(vehiculo)
            db.session.delete(usuario.cliente)
        if usuario.empleado is not None:
            db.session.delete(usuario.empleado)
        db.session.flush()
        db.session.delete(usuario)
        db.session.commit()
    except IntegrityError as err:
        db.session.rollback()
        raise ErrorConflicto("El usuario tiene registros relacionados y no puede eliminarse.") from err
    return respuesta(True, "Usuario eliminado.", {"id": id_usuario})


@bp.route("/empleados")
@requiere_jwt
def listar_empleados():
    consulta = Empleado.query
    busqueda = (request.args.get("q") or "").strip()
    estado = (request.args.get("estado") or "").strip()
    if busqueda:
        consulta = consulta.filter(or_(
            Empleado.nombre.ilike(f"%{busqueda}%"),
            Empleado.email.ilike(f"%{busqueda}%"),
            Empleado.especialidad.ilike(f"%{busqueda}%"),
        ))
    if estado:
        consulta = consulta.filter_by(estado=estado)
    empleados = consulta.order_by(Empleado.id_empleado.asc()).all()
    return respuesta(True, "Empleados obtenidos.", [empleado_json(e) for e in empleados])


@bp.route("/empleados/<int:id_empleado>", methods=["GET"])
@requiere_jwt
def obtener_empleado(id_empleado):
    empleado = db.session.get(Empleado, id_empleado)
    if empleado is None:
        raise ErrorNoEncontrado("El empleado no existe.")
    return respuesta(True, "Empleado obtenido.", empleado_json(empleado))


@bp.route("/empleados", methods=["POST"])
@requiere_roles_jwt("admin")
def crear_empleado_api():
    datos = cuerpo()
    nombre = (datos.get("nombre") or "").strip()
    correo = normalizar_email(datos.get("correo"))
    password = datos.get("clave") or datos.get("password") or ""
    estado = datos.get("estado") or "Disponible"
    if not nombre:
        raise ErrorValidacion("El nombre es obligatorio.")
    if estado not in ("Disponible", "En servicio", "Descansando", "Inactivo"):
        raise ErrorValidacion("El estado no es válido.")
    error = validar_password(password)
    if error:
        raise ErrorValidacion(error)
    if email_ocupado(correo):
        raise ErrorConflicto("Ya existe una cuenta con ese correo.")
    try:
        usuario = crear_usuario(nombre, correo, password, "empleado")
        empleado = usuario.empleado
        empleado.telefono = (datos.get("telefono") or "").strip()
        empleado.especialidad = (datos.get("especialidad") or "Lavador").strip()
        empleado.estado = estado
        if estado == "Inactivo":
            usuario.estado = "inactivo"
        db.session.commit()
    except IntegrityError as err:
        db.session.rollback()
        raise ErrorConflicto("No se pudo crear el empleado por datos duplicados.") from err
    return respuesta(True, "Empleado creado.", empleado_json(empleado), 201)


@bp.route("/empleados/<int:id_empleado>", methods=["PUT"])
@requiere_roles_jwt("admin")
def actualizar_empleado(id_empleado):
    empleado = db.session.get(Empleado, id_empleado)
    if empleado is None:
        raise ErrorNoEncontrado("El empleado no existe.")
    datos = cuerpo()
    nombre = (datos.get("nombre") or empleado.nombre).strip()
    correo = normalizar_email(datos.get("correo") or empleado.email)
    estado = datos.get("estado") or empleado.estado
    if not nombre:
        raise ErrorValidacion("El nombre es obligatorio.")
    if estado not in ("Disponible", "En servicio", "Descansando", "Inactivo"):
        raise ErrorValidacion("El estado no es válido.")
    if email_ocupado(correo, excepto_id=empleado.id_usuario):
        raise ErrorConflicto("Ya existe una cuenta con ese correo.")
    password = datos.get("clave") or datos.get("password")
    if password:
        error = validar_password(password)
        if error:
            raise ErrorValidacion(error)
    empleado.nombre = nombre
    empleado.email = correo
    empleado.telefono = (datos.get("telefono") or empleado.telefono or "").strip()
    empleado.especialidad = (datos.get("especialidad") or empleado.especialidad or "Lavador").strip()
    empleado.estado = estado
    empleado.usuario.nombre = nombre
    empleado.usuario.email = correo
    empleado.usuario.estado = "inactivo" if estado == "Inactivo" else "activo"
    if password:
        empleado.usuario.contrasena = hash_password(password)
    sincronizar_perfil(empleado.usuario)
    try:
        db.session.commit()
    except IntegrityError as err:
        db.session.rollback()
        raise ErrorConflicto("No se pudo actualizar el empleado por datos duplicados.") from err
    return respuesta(True, "Empleado actualizado.", empleado_json(empleado))


@bp.route("/empleados/<int:id_empleado>", methods=["DELETE"])
@requiere_roles_jwt("admin")
def eliminar_empleado(id_empleado):
    empleado = db.session.get(Empleado, id_empleado)
    if empleado is None:
        raise ErrorNoEncontrado("El empleado no existe.")
    usuario = empleado.usuario
    try:
        db.session.delete(empleado)
        db.session.flush()
        db.session.delete(usuario)
        db.session.commit()
    except IntegrityError as err:
        db.session.rollback()
        raise ErrorConflicto("El empleado tiene registros relacionados y no puede eliminarse.") from err
    return respuesta(True, "Empleado eliminado.", {"id": id_empleado})
