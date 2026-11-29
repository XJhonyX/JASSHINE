class ErrorAplicacion(Exception):
    codigo = 500

    def __init__(self, mensaje, datos=None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.datos = datos


class ErrorValidacion(ErrorAplicacion):
    codigo = 400


class ErrorNoAutorizado(ErrorAplicacion):
    codigo = 401


class ErrorPermiso(ErrorAplicacion):
    codigo = 403


class ErrorNoEncontrado(ErrorAplicacion):
    codigo = 404


class ErrorConflicto(ErrorAplicacion):
    codigo = 409
