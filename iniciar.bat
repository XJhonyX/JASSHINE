@echo off
rem JASSHINE - inicia la aplicación en Windows (crea el entorno la primera vez)
cd /d "%~dp0"
if "%DATABASE_URL%"=="" if "%MYSQL_USER%"=="" if not exist ".env" (
  echo ERROR: configura MySQL antes de iniciar.
  echo Define DATABASE_URL o MYSQL_USER y MYSQL_DATABASE en .env o como variables de entorno.
  exit /b 1
)
if not exist .venv\Scripts\python.exe (
  echo Creando entorno de Python...
  py -m venv .venv
)
.venv\Scripts\python.exe -m pip install -r requirements.txt -q
echo.
echo JASSHINE listo en http://127.0.0.1:5000   (Ctrl+C para detener)
.venv\Scripts\python.exe app.py
