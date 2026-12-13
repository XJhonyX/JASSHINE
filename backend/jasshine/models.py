"""Modelos relacionales y compatibilidad de consultas para JASSHINE."""
from datetime import datetime
from decimal import Decimal

from flask import abort
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import and_, false, func, or_, true
from sqlalchemy.orm import Query

ROLES = ("admin", "empleado", "cliente")
ROL_LABEL = {"admin": "Administrador", "empleado": "Empleado", "cliente": "Cliente"}
COMISION_PCT = 0.18


class Q:
    """Expresiones pequeñas para conservar el formato de filtros usado por las vistas."""

    def __init__(self, **criteria):
        self.operator = "and"
        self.children = [criteria] if criteria else []

    def _combine(self, other, operator):
        if not isinstance(other, Q):
            return NotImplemented
        if not self.children:
            return other
        if not other.children:
            return self
        combined = Q()
        combined.operator = operator
        combined.children = [self, other]
        return combined

    def __and__(self, other):
        return self._combine(other, "and")

    def __or__(self, other):
        return self._combine(other, "or")

    def expression(self, model):
        expressions = []
        for child in self.children:
            if isinstance(child, Q):
                expression = child.expression(model)
            else:
                expression = _criteria_expression(model, child)
            if expression is not None:
                expressions.append(expression)
        if not expressions:
            return None
        return and_(*expressions) if self.operator == "and" else or_(*expressions)


def _criteria_expression(model, criteria):
    expressions = []
    for key, value in criteria.items():
        field, separator, operation = key.partition("__")
        if field == "pk":
            column = model.__mapper__.primary_key[0]
        else:
            column = getattr(model, field, None)
        if column is None:
            raise ValueError(f"Campo de consulta desconocido: {model.__name__}.{field}")

        operation = operation if separator else "eq"
        if operation == "eq":
            expression = column == value
        elif operation == "ne":
            expression = column != value
        elif operation == "gt":
            expression = column > value
        elif operation == "gte":
            expression = column >= value
        elif operation == "lt":
            expression = column < value
        elif operation == "lte":
            expression = column <= value
        elif operation == "in":
            expression = column.in_(value)
        elif operation == "iexact":
            expression = func.lower(column) == str(value).lower()
        elif operation == "icontains":
            expression = column.ilike(f"%{value}%")
        else:
            raise ValueError(f"Operador de consulta no soportado: {operation}")
        expressions.append(expression)
    return and_(*expressions) if expressions else None


class JasshineQuery(Query):
    """Adapta los filtros existentes al query API de SQLAlchemy."""

    def _model_class(self):
        return self.column_descriptions[0]["entity"]

    def filter(self, *criteria, **kwargs):
        model = self._model_class()
        expressions = []
        for criterion in criteria:
            expression = criterion.expression(model) if isinstance(criterion, Q) else criterion
            if expression is not None:
                expressions.append(expression)
        if kwargs:
            expression = _criteria_expression(model, kwargs)
            if expression is not None:
                expressions.append(expression)
        return super().filter(*expressions) if expressions else self

    def order_by(self, *criteria):
        model = self._model_class()
        columns = []
        for criterion in criteria:
            if isinstance(criterion, str):
                descending = criterion.startswith("-")
                name = criterion[1:] if descending else criterion
                column = getattr(model, name)
                columns.append(column.desc() if descending else column.asc())
            else:
                columns.append(criterion)
        return super().order_by(*columns)

    def update(self, values=None, synchronize_session="evaluate", **kwargs):
        updates = dict(values or {})
        for key, value in kwargs.items():
            if key.startswith("set__"):
                updates[key[len("set__"):]] = value
            else:
                updates[key] = value
        return super().update(updates, synchronize_session=synchronize_session)


class JasshineSQLAlchemy(SQLAlchemy):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._models = []

    def register(self, model):
        self._models.append(model)
        return model

    @staticmethod
    def get_or_404(model, identifier):
        document = db.session.get(model, identifier)
        if document is None:
            abort(404)
        return document


db = JasshineSQLAlchemy(query_class=JasshineQuery)


class Usuario(db.Model):
    __tablename__ = "usuarios"

    id_usuario = db.Column(db.Integer, primary_key=True, autoincrement=True)
    nombre = db.Column(db.String(100), nullable=False)
    documento = db.Column(db.String(40), unique=True)
    email = db.Column(db.String(150), nullable=False, unique=True)
    contrasena = db.Column(db.String(255), nullable=False, default="", server_default="")
    rol = db.Column(db.String(30), nullable=False)
    estado = db.Column(db.String(20), nullable=False, default="activo", server_default="activo")

    @property
    def id(self):
        return self.id_usuario

    @property
    def cliente(self):
        return Cliente.query.filter_by(id_usuario=self.id_usuario).first()

    @property
    def empleado(self):
        return Empleado.query.filter_by(id_usuario=self.id_usuario).first()

    @property
    def primer_nombre(self):
        partes = self.nombre.split()
        return partes[0] if partes else self.nombre

    @property
    def rol_label(self):
        return ROL_LABEL.get(self.rol, self.rol)


class TokenRecuperacion(db.Model):
    __tablename__ = "tokens_recuperacion"

    id_token = db.Column(db.Integer, primary_key=True, autoincrement=True)
    id_usuario = db.Column(
        db.Integer, db.ForeignKey("usuarios.id_usuario", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    token_hash = db.Column(db.String(64), nullable=False, unique=True)
    fecha_expiracion = db.Column(db.DateTime, nullable=False)
    usado = db.Column(db.Boolean, nullable=False, default=False, server_default=false())


class Cliente(db.Model):
    __tablename__ = "clientes"

    id_cliente = db.Column(db.Integer, primary_key=True, autoincrement=True)
    id_usuario = db.Column(
        db.Integer, db.ForeignKey("usuarios.id_usuario", ondelete="CASCADE"),
        nullable=False, unique=True,
    )
    nombre = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), nullable=False)
    telefono = db.Column(db.String(20))

    @property
    def id(self):
        return self.id_cliente

    @property
    def usuario(self):
        return db.session.get(Usuario, self.id_usuario)

    @property
    def vehiculos(self):
        return Vehiculo.query.filter_by(id_cliente=self.id_cliente).order_by("id_vehiculo").all()

    @property
    def reservas(self):
        return Reserva.query.filter_by(id_cliente=self.id_cliente).all()


class Vehiculo(db.Model):
    __tablename__ = "vehiculos"

    id_vehiculo = db.Column(db.Integer, primary_key=True, autoincrement=True)
    id_cliente = db.Column(
        db.Integer, db.ForeignKey("clientes.id_cliente"), nullable=False,
    )
    tipo = db.Column(db.String(50), nullable=False, default="Moto", server_default="Moto")
    placa = db.Column(db.String(20), nullable=False, unique=True)

    @property
    def cliente(self):
        return db.session.get(Cliente, self.id_cliente)


class Empleado(db.Model):
    __tablename__ = "empleados"

    id_empleado = db.Column(db.Integer, primary_key=True, autoincrement=True)
    id_usuario = db.Column(
        db.Integer, db.ForeignKey("usuarios.id_usuario", ondelete="CASCADE"),
        nullable=False, unique=True,
    )
    nombre = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), nullable=False)
    telefono = db.Column(db.String(20))
    especialidad = db.Column(db.String(100))
    estado = db.Column(db.String(30), nullable=False, default="Disponible", server_default="Disponible")

    @property
    def id(self):
        return self.id_empleado

    @property
    def usuario(self):
        return db.session.get(Usuario, self.id_usuario)

    @property
    def cargo(self):
        return self.especialidad or "Lavador"

    @property
    def en_operacion(self):
        return self.estado in ("Disponible", "En servicio")


class TipoServicio(db.Model):
    __tablename__ = "tipos_servicio"

    id_tipo_servicio = db.Column(db.Integer, primary_key=True, autoincrement=True)
    nombre = db.Column(db.String(100), nullable=False, unique=True)
    descripcion = db.Column(db.String(255))
    precio = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"), server_default="0.00")
    duracion_min = db.Column(db.Integer)
    activo = db.Column(db.Boolean, nullable=False, default=True, server_default=true())


class Reserva(db.Model):
    __tablename__ = "reservas"

    id_reserva = db.Column(db.Integer, primary_key=True, autoincrement=True)
    id_cliente = db.Column(db.Integer, db.ForeignKey("clientes.id_cliente"), nullable=False)
    id_vehiculo = db.Column(db.Integer, db.ForeignKey("vehiculos.id_vehiculo"), nullable=False)
    id_tipo_servicio = db.Column(
        db.Integer, db.ForeignKey("tipos_servicio.id_tipo_servicio"), nullable=False,
    )
    id_empleado = db.Column(db.Integer, db.ForeignKey("empleados.id_empleado"))
    fecha_hora = db.Column(db.DateTime, nullable=False)
    estado = db.Column(db.String(30), nullable=False, default="Pendiente", server_default="Pendiente")

    @property
    def cliente(self):
        return db.session.get(Cliente, self.id_cliente)

    @property
    def vehiculo(self):
        return db.session.get(Vehiculo, self.id_vehiculo)

    @property
    def tipo(self):
        return db.session.get(TipoServicio, self.id_tipo_servicio)

    @property
    def empleado(self):
        return db.session.get(Empleado, self.id_empleado) if self.id_empleado else None

    @property
    def servicio(self):
        return Servicio.query.filter_by(id_reserva=self.id_reserva).first()


class Servicio(db.Model):
    __tablename__ = "servicios"

    id_servicio = db.Column(db.Integer, primary_key=True, autoincrement=True)
    id_vehiculo = db.Column(db.Integer, db.ForeignKey("vehiculos.id_vehiculo"), nullable=False)
    id_empleado = db.Column(db.Integer, db.ForeignKey("empleados.id_empleado"), nullable=False)
    id_reserva = db.Column(db.Integer, db.ForeignKey("reservas.id_reserva"))
    id_tipo_servicio = db.Column(
        db.Integer, db.ForeignKey("tipos_servicio.id_tipo_servicio"), nullable=False,
    )
    fecha_inicio = db.Column(
        db.DateTime, nullable=False, default=datetime.now, server_default=db.func.now(),
    )
    fecha_fin = db.Column(db.DateTime)
    tiempo_total = db.Column(db.Integer)
    costo = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"), server_default="0.00")
    estado = db.Column(db.String(30), nullable=False, default="En espera", server_default="En espera")

    @property
    def vehiculo(self):
        return db.session.get(Vehiculo, self.id_vehiculo)

    @property
    def empleado(self):
        return db.session.get(Empleado, self.id_empleado)

    @property
    def tipo(self):
        return db.session.get(TipoServicio, self.id_tipo_servicio)

    @property
    def reserva(self):
        return db.session.get(Reserva, self.id_reserva) if self.id_reserva else None

    @property
    def comision(self):
        return Comision.query.filter_by(id_servicio=self.id_servicio).first()

    @property
    def recibo(self):
        return Recibo.query.filter_by(id_servicio=self.id_servicio).first()


class Comision(db.Model):
    __tablename__ = "comisiones"

    id_comision = db.Column(db.Integer, primary_key=True, autoincrement=True)
    id_servicio = db.Column(
        db.Integer, db.ForeignKey("servicios.id_servicio", ondelete="CASCADE"),
        nullable=False, unique=True,
    )
    id_empleado = db.Column(db.Integer, db.ForeignKey("empleados.id_empleado"), nullable=False)
    monto = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"), server_default="0.00")
    fecha_calculo = db.Column(
        db.DateTime, nullable=False, default=datetime.now, server_default=db.func.now(),
    )
    pagada = db.Column(db.Boolean, nullable=False, default=False, server_default=false())

    @property
    def servicio(self):
        return db.session.get(Servicio, self.id_servicio)

    @property
    def empleado(self):
        return db.session.get(Empleado, self.id_empleado)


class Recibo(db.Model):
    __tablename__ = "recibos"

    id_recibo = db.Column(db.Integer, primary_key=True, autoincrement=True)
    id_servicio = db.Column(
        db.Integer, db.ForeignKey("servicios.id_servicio", ondelete="CASCADE"),
        nullable=False, unique=True,
    )
    fecha_emision = db.Column(
        db.DateTime, nullable=False, default=datetime.now, server_default=db.func.now(),
    )
    total = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"), server_default="0.00")
    email_enviado = db.Column(db.Boolean, nullable=False, default=False, server_default=false())
    estado = db.Column(db.String(30), nullable=False, default="Pendiente", server_default="Pendiente")

    @property
    def servicio(self):
        return db.session.get(Servicio, self.id_servicio)


class Negocio(db.Model):
    __tablename__ = "negocio"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    nombre = db.Column(db.String(150), nullable=False)
    correo = db.Column(db.String(150))
    telefono = db.Column(db.String(30))
    direccion = db.Column(db.String(200))
    meta_mensual = db.Column(db.Numeric(12, 2), nullable=False, default=Decimal("0.00"), server_default="0.00")


class Preferencia(db.Model):
    __tablename__ = "preferencias"
    __table_args__ = (
        db.UniqueConstraint("id_usuario", "clave", name="uq_preferencias_usuario_clave"),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    id_usuario = db.Column(
        db.Integer, db.ForeignKey("usuarios.id_usuario", ondelete="CASCADE"), nullable=False,
    )
    clave = db.Column(db.String(60), nullable=False)
    valor = db.Column(db.Boolean, nullable=False, default=False, server_default=false())


for _model in (
    Usuario, Cliente, Vehiculo, Empleado, TipoServicio, Reserva, Servicio,
    Comision, Recibo, Negocio, Preferencia,
):
    db.register(_model)
