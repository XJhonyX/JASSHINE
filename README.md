# JASSHINE — Lavadero Inteligente

Aplicación web en Python / Flask con persistencia en PostgreSQL mediante SQLAlchemy. Flask sirve las plantillas y recursos de `frontend/`.

## Configurar PostgreSQL

1. Crea una base PostgreSQL y copia `.env.example` como `.env`, ajustando `DATABASE_URL`, por ejemplo `postgresql+psycopg://usuario:clave@localhost:5432/jasshine`.
2. Instala dependencias con `pip install -r requirements.txt` y ejecuta `python app.py` o `iniciar.bat`.
3. Codifica como URL los caracteres reservados de la contraseña. Render entrega una URL `postgresql://`; la aplicación la adapta automáticamente al controlador `psycopg`.
4. Genera `JWT_SECRETO` con `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Mantén las claves privadas fuera del repositorio.

La aplicación crea las tablas que falten al iniciar. Para crear el usuario administrador, catálogo y configuración en una base vacía, configura `DATABASE_URL` y ejecuta:

```sh
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f database/Base_de_datos-postgresql.sql
```

El script elimina las cuentas de prueba conocidas del esquema anterior y conserva a los empleados existentes. Si una cuenta de prueba tiene datos vinculados por claves foráneas, PostgreSQL aborta la transacción para proteger esos registros. Este script tampoco copia registros desde una base MySQL existente.

## Cuentas iniciales

El arranque inicial crea el administrador y los seis empleados que ya se venían usando. Los empleados quedan sin contraseña hasta que el administrador se las asigne:

| Rol | Correo | Contraseña |
|---|---|---|
| Administrador | `admin@jasshine.co` | `Admin12345` |
| Empleado | `juan@jasshine.co` | Se asigna después |
| Empleado | `santiago@jasshine.co` | Se asigna después |
| Empleado | `david@jasshine.co` | Se asigna después |
| Empleado | `maria@jasshine.co` | Se asigna después |
| Empleado | `camila@jasshine.co` | Se asigna después |
| Empleado | `luis@jasshine.co` | Se asigna después |

La contraseña se almacena como hash BCrypt. Cámbiala inmediatamente después del primer inicio de sesión.

## Login y recuperación

El formulario usa `POST /api/autenticacion/login`; el identificador puede ser correo o documento. Una respuesta exitosa entrega un JWT HS256 (2 horas, o 30 días con «Recordar este dispositivo») y mantiene la sesión web para entrar al panel. El token se guarda en `sessionStorage` y el perfil protegido se consulta con `Authorization: Bearer <jwt>` en `GET /api/autenticacion/perfil`.

El registro web crea cuentas de cliente, solicita documento y aplica una contraseña con mayúscula, minúscula y número. La API sigue la forma común `{ "exito": bool, "mensaje": "...", "datos": ... }`.

La recuperación utiliza `POST /api/autenticacion/recuperar` y `POST /api/autenticacion/restablecer`. Los tokens aleatorios vencen en 15 minutos, se guarda solo SHA-256 en PostgreSQL y cada enlace sirve una sola vez. Por defecto `CORREO_MODO=consola` imprime el enlace en la terminal; para correo real configura:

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

La aplicación conserva login, CRUD, agenda, cola de lavados, comisiones y recibos. Las placas para agendar deben seguir el formato de cuatro letras y dos números, con el patrón `LLLNNL` (por ejemplo, `RSE15A`). Al finalizar un lavado, calcula la comisión (18 %) y genera el recibo. Las contraseñas se almacenan con hash y los formularios están protegidos contra CSRF.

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

Las pruebas usan SQLite en memoria y no necesitan una instancia PostgreSQL.

## Publicación

Configura `DATABASE_URL`, `JASSHINE_SECRET` y `JWT_SECRETO` en el panel seguro del hosting. Usa HTTPS y ejecuta Flask detrás de un servidor WSGI. No incluyas credenciales en el repositorio.

### Desplegar en Render

El repositorio incluye `render.yaml` para crear el servicio web con un Blueprint. El Blueprint solicita la URL de la base como variable secreta para no crear una base de pago sin tu confirmación.

1. En Render, crea una base **PostgreSQL** en la misma región que el servicio web y copia su **Internal Database URL**.
2. En **Blueprints**, selecciona **New Blueprint** y conecta el repositorio y la rama con estos cambios.
3. Cuando Render solicite variables, pega la URL interna en `DATABASE_URL` y completa `URL_BASE_APLICACION` con el dominio que asignarás al servicio, por ejemplo `https://jasshine.onrender.com`.
4. Render genera `JASSHINE_SECRET` y `JWT_SECRETO`, instala `psycopg` y despliega con Gunicorn. Al arrancar, la aplicación crea las tablas y los datos iniciales si la base está vacía.
5. Si la base ya tenía las cuentas de prueba anteriores, vuelve a ejecutar `database/Base_de_datos-postgresql.sql`. El script elimina solo esas cuentas conocidas, conserva a los seis empleados y no borra información vinculada.

La conexión a una base PostgreSQL Render debe usar la URL interna; no publiques la contraseña ni agregues la URL al repositorio.
