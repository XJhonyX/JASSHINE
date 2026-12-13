# JASSHINE — Lavadero Inteligente

Aplicación web en Python / Flask con persistencia en MySQL mediante SQLAlchemy. El esquema y los datos de demostración están en [database/Base_de_datos-workbench.sql](database/Base_de_datos-workbench.sql). Flask sirve las plantillas y recursos de `frontend/`.

## Crear la base de datos desde cero

Ejecuta [database/Base_de_datos-workbench.sql](database/Base_de_datos-workbench.sql). Este script contiene el esquema completo con todas las tablas y columnas:

```powershell
mysql -u root -p jasshine < database/Base_de_datos-workbench.sql
```

En MySQL Workbench, abre el archivo, selecciona todo y ejecuta el script.

## Configurar MySQL

1. Copia `.env.example` como `.env` y ajusta las credenciales de tu servidor MySQL.
2. Ejecuta `database/Base_de_datos-workbench.sql` desde MySQL Workbench para crear el esquema y los datos de prueba. También puedes crear la base y dejar que la aplicación genere las tablas al iniciar.
3. Instala dependencias con `pip install -r requirements.txt` y ejecuta `python app.py` o `iniciar.bat`.

La aplicación acepta `DATABASE_URL` (por ejemplo, `mysql+pymysql://usuario:clave@127.0.0.1:3306/jasshine?charset=utf8mb4`) o estas variables separadas:

```powershell
$env:MYSQL_HOST = "127.0.0.1"
$env:MYSQL_PORT = "3306"
$env:MYSQL_USER = "root"
$env:MYSQL_PASSWORD = 
$env:MYSQL_DATABASE = "jasshine"
$env:JASSHINE_SECRET = "reemplaza-por-una-clave-aleatoria-larga"
$env:JWT_SECRETO = "genera-un-secreto-aleatorio-de-32-caracteres-o-mas"
python app.py
```

Si la contraseña contiene caracteres reservados al usar `DATABASE_URL`, codifícalos para URL. Genera `JWT_SECRETO` con `python -c "import secrets; print(secrets.token_urlsafe(48))"`. La aplicación crea las tablas que falten. En una base existente ejecuta el SQL para agregar `usuarios.documento` antes de usar este login. Para un entorno público, cambia las contraseñas de demostración y configura claves privadas para las sesiones y JWT.

## Usuarios de prueba

El SQL crea un administrador, dos clientes y dos trabajadores. Las contraseñas están guardadas como hashes en la base:

| Rol | Correo | Contraseña |
|---|---|---|
| Administrador | `admin@jasshine.co` | `Admin12345` |
| Cliente | `cliente1@jasshine.co` | `Cliente12345` |
| Cliente | `cliente2@jasshine.co` | `Cliente22345` |
| Trabajador | `trabajador1@jasshine.co` | `Trabajador12345` |
| Trabajador | `trabajador2@jasshine.co` | `Trabajador22345` |

Son cuentas exclusivamente para desarrollo y pruebas; no las uses en producción. Las contraseñas se almacenan con BCrypt costo 10.

## Login y recuperación

El formulario usa `POST /api/autenticacion/login`; el identificador puede ser correo o documento. Una respuesta exitosa entrega un JWT HS256 (2 horas, o 30 días con «Recordar este dispositivo») y mantiene la sesión web para entrar al panel. El token se guarda en `sessionStorage` y el perfil protegido se consulta con `Authorization: Bearer <jwt>` en `GET /api/autenticacion/perfil`.

El registro web crea cuentas de cliente, solicita documento y aplica una contraseña con mayúscula, minúscula y número. La API sigue la forma común `{ "exito": bool, "mensaje": "...", "datos": ... }`.

La recuperación utiliza `POST /api/autenticacion/recuperar` y `POST /api/autenticacion/restablecer`. Los tokens aleatorios vencen en 15 minutos, se guarda solo SHA-256 en MySQL y cada enlace sirve una sola vez. Por defecto `CORREO_MODO=consola` imprime el enlace en la terminal; para correo real configura:

```dotenv
CORREO_MODO=smtp
SMTP_SERVIDOR=smtp.gmail.com
SMTP_PUERTO=587
SMTP_USUARIO=tu-correo
SMTP_CLAVE=tu-clave-de-aplicacion
CORREO_REMITENTE=JASSHINE <tu-correo>
URL_BASE_APLICACION=https://tu-dominio
```

Mantén las credenciales SMTP y `JWT_SECRETO` fuera del repositorio.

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

### Desplegar en Render

El repositorio incluye `render.yaml` para crear el servicio web con un Blueprint.

1. Prepara una base MySQL accesible desde internet y ejecuta `database/Base_de_datos-workbench.sql`.
2. Sube los cambios a GitHub.
3. En Render, abre **Blueprints**, selecciona **New Blueprint** y conecta el repositorio.
4. Define estas variables cuando Render las solicite:
   - `DATABASE_URL`: URL completa en formato `mysql+pymysql://usuario:clave@host:3306/jasshine?charset=utf8mb4`. Codifica caracteres reservados de la contraseña.
   - `URL_BASE_APLICACION`: URL pública que Render asignará al servicio, por ejemplo `https://jasshine.onrender.com`.
5. Render genera automáticamente `JASSHINE_SECRET` y `JWT_SECRETO` y despliega con Gunicorn.

Render no ofrece MySQL administrado de forma nativa. Para Render PostgreSQL habría que migrar el proyecto y añadir el controlador correspondiente.
