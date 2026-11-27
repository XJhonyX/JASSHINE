# JASSHINE — Lavadero Inteligente

Aplicación web en Python / Flask con persistencia en MySQL mediante SQLAlchemy. El esquema y los datos de demostración están en [database/Base_de_datos-workbench.sql](database/Base_de_datos-workbench.sql). Flask sirve las plantillas y recursos de `frontend/`.

## Configurar MySQL

1. Copia `.env.example` como `.env` y ajusta las credenciales de tu servidor MySQL.
2. Ejecuta `database/Base_de_datos-workbench.sql` desde MySQL Workbench para crear el esquema y los datos de prueba. También puedes crear la base y dejar que la aplicación genere las tablas al iniciar.
3. Instala dependencias con `pip install -r requirements.txt` y ejecuta `python app.py` o `iniciar.bat`.

La aplicación acepta `DATABASE_URL` (por ejemplo, `mysql+pymysql://usuario:clave@127.0.0.1:3306/jasshine?charset=utf8mb4`) o estas variables separadas:

```powershell
$env:MYSQL_HOST = "127.0.0.1"
$env:MYSQL_PORT = "3306"
$env:MYSQL_USER = "jasshine_app"
$env:MYSQL_PASSWORD = "tu-clave"
$env:MYSQL_DATABASE = "jasshine"
$env:JASSHINE_SECRET = "reemplaza-por-una-clave-aleatoria-larga"
python app.py
```

Si la contraseña contiene caracteres reservados al usar `DATABASE_URL`, codifícalos para URL. La aplicación crea las tablas que falten. Para un entorno público, cambia las contraseñas de demostración y configura una clave privada para las sesiones.

## Usuarios de prueba

El SQL crea un administrador, dos clientes y dos trabajadores. Las contraseñas están guardadas como hashes en la base:

| Rol | Correo | Contraseña |
|---|---|---|
| Administrador | `admin@jasshine.co` | `Admin12345` |
| Cliente | `cliente1@jasshine.co` | `Cliente12345` |
| Cliente | `cliente2@jasshine.co` | `Cliente22345` |
| Trabajador | `trabajador1@jasshine.co` | `Trabajador12345` |
| Trabajador | `trabajador2@jasshine.co` | `Trabajador22345` |

Son cuentas exclusivamente para desarrollo y pruebas; no las uses en producción.

## Funciones

La aplicación conserva login, CRUD, agenda, cola de lavados, comisiones y recibos. Al finalizar un lavado, calcula la comisión (18 %) y genera el recibo. Las contraseñas se almacenan con hash y los formularios están protegidos contra CSRF.

## Cómo iniciar

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Abre http://127.0.0.1:5000.

## Pruebas

```powershell
pip install -r requirements-dev.txt
python -m pytest -q
```

Las pruebas usan SQLite en memoria y no necesitan una instancia MySQL.

## Publicación

Configura `DATABASE_URL` o `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD` y `MYSQL_DATABASE`, además de `JASSHINE_SECRET`, en el panel seguro del hosting. Usa un usuario MySQL con permisos mínimos, activa HTTPS y ejecuta Flask detrás de un servidor WSGI. No incluyas credenciales en el repositorio.
