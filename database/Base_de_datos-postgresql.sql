-- ============================================================
-- BASE DE DATOS: JASSHINE
-- MOTOR: PostgreSQL
-- Esquema relacional y datos de demostracion para desarrollo.
-- Ejecutar sobre una base de datos ya creada.
-- ============================================================

BEGIN;

CREATE TABLE IF NOT EXISTS usuarios (
    id_usuario SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    documento VARCHAR(40),
    email VARCHAR(150) NOT NULL,
    contrasena VARCHAR(255) NOT NULL DEFAULT '',
    rol VARCHAR(30) NOT NULL,
    estado VARCHAR(20) NOT NULL DEFAULT 'activo',
    CONSTRAINT uq_usuarios_documento UNIQUE (documento),
    CONSTRAINT uq_usuarios_email UNIQUE (email)
);

CREATE TABLE IF NOT EXISTS tokens_recuperacion (
    id_token SERIAL PRIMARY KEY,
    id_usuario INTEGER NOT NULL REFERENCES usuarios (id_usuario) ON DELETE CASCADE,
    token_hash CHAR(64) NOT NULL,
    fecha_expiracion TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    usado BOOLEAN NOT NULL DEFAULT FALSE,
    CONSTRAINT uq_tokens_recuperacion_hash UNIQUE (token_hash)
);
CREATE INDEX IF NOT EXISTS idx_tokens_recuperacion_usuario ON tokens_recuperacion (id_usuario);

CREATE TABLE IF NOT EXISTS clientes (
    id_cliente SERIAL PRIMARY KEY,
    id_usuario INTEGER NOT NULL,
    nombre VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL,
    telefono VARCHAR(20),
    CONSTRAINT uq_clientes_usuario UNIQUE (id_usuario),
    CONSTRAINT fk_clientes_usuario FOREIGN KEY (id_usuario)
        REFERENCES usuarios (id_usuario) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS empleados (
    id_empleado SERIAL PRIMARY KEY,
    id_usuario INTEGER NOT NULL,
    nombre VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL,
    telefono VARCHAR(20),
    especialidad VARCHAR(100),
    estado VARCHAR(30) NOT NULL DEFAULT 'Disponible',
    CONSTRAINT uq_empleados_usuario UNIQUE (id_usuario),
    CONSTRAINT fk_empleados_usuario FOREIGN KEY (id_usuario)
        REFERENCES usuarios (id_usuario) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS vehiculos (
    id_vehiculo SERIAL PRIMARY KEY,
    id_cliente INTEGER NOT NULL REFERENCES clientes (id_cliente),
    tipo VARCHAR(50) NOT NULL DEFAULT 'Moto',
    placa VARCHAR(20) NOT NULL,
    CONSTRAINT uq_vehiculos_placa UNIQUE (placa)
);
CREATE INDEX IF NOT EXISTS idx_vehiculos_cliente ON vehiculos (id_cliente);

CREATE TABLE IF NOT EXISTS tipos_servicio (
    id_tipo_servicio SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    descripcion VARCHAR(255),
    precio DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    duracion_min INTEGER,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT uq_tipos_servicio_nombre UNIQUE (nombre)
);

CREATE TABLE IF NOT EXISTS reservas (
    id_reserva SERIAL PRIMARY KEY,
    id_cliente INTEGER NOT NULL REFERENCES clientes (id_cliente),
    id_vehiculo INTEGER NOT NULL REFERENCES vehiculos (id_vehiculo),
    id_tipo_servicio INTEGER NOT NULL REFERENCES tipos_servicio (id_tipo_servicio),
    id_empleado INTEGER REFERENCES empleados (id_empleado),
    fecha_hora TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    estado VARCHAR(30) NOT NULL DEFAULT 'Pendiente'
);
CREATE INDEX IF NOT EXISTS idx_reservas_cliente ON reservas (id_cliente);
CREATE INDEX IF NOT EXISTS idx_reservas_vehiculo ON reservas (id_vehiculo);
CREATE INDEX IF NOT EXISTS idx_reservas_tipo_servicio ON reservas (id_tipo_servicio);
CREATE INDEX IF NOT EXISTS idx_reservas_empleado ON reservas (id_empleado);

CREATE TABLE IF NOT EXISTS servicios (
    id_servicio SERIAL PRIMARY KEY,
    id_vehiculo INTEGER NOT NULL REFERENCES vehiculos (id_vehiculo),
    id_empleado INTEGER NOT NULL REFERENCES empleados (id_empleado),
    id_reserva INTEGER REFERENCES reservas (id_reserva) ON DELETE SET NULL,
    id_tipo_servicio INTEGER NOT NULL REFERENCES tipos_servicio (id_tipo_servicio),
    fecha_inicio TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_fin TIMESTAMP WITHOUT TIME ZONE,
    tiempo_total INTEGER,
    costo DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    estado VARCHAR(30) NOT NULL DEFAULT 'En espera'
);
CREATE INDEX IF NOT EXISTS idx_servicios_vehiculo ON servicios (id_vehiculo);
CREATE INDEX IF NOT EXISTS idx_servicios_empleado ON servicios (id_empleado);
CREATE INDEX IF NOT EXISTS idx_servicios_reserva ON servicios (id_reserva);
CREATE INDEX IF NOT EXISTS idx_servicios_tipo_servicio ON servicios (id_tipo_servicio);

CREATE TABLE IF NOT EXISTS comisiones (
    id_comision SERIAL PRIMARY KEY,
    id_servicio INTEGER NOT NULL,
    id_empleado INTEGER NOT NULL REFERENCES empleados (id_empleado),
    monto DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    fecha_calculo TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    pagada BOOLEAN NOT NULL DEFAULT FALSE,
    CONSTRAINT uq_comisiones_servicio UNIQUE (id_servicio),
    CONSTRAINT fk_comisiones_servicio FOREIGN KEY (id_servicio)
        REFERENCES servicios (id_servicio) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_comisiones_empleado ON comisiones (id_empleado);

CREATE TABLE IF NOT EXISTS recibos (
    id_recibo SERIAL PRIMARY KEY,
    id_servicio INTEGER NOT NULL,
    fecha_emision TIMESTAMP WITHOUT TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    total DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    email_enviado BOOLEAN NOT NULL DEFAULT FALSE,
    estado VARCHAR(30) NOT NULL DEFAULT 'Pendiente',
    CONSTRAINT uq_recibos_servicio UNIQUE (id_servicio),
    CONSTRAINT fk_recibos_servicio FOREIGN KEY (id_servicio)
        REFERENCES servicios (id_servicio) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS negocio (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(150) NOT NULL,
    correo VARCHAR(150),
    telefono VARCHAR(30),
    direccion VARCHAR(200),
    meta_mensual DECIMAL(12, 2) NOT NULL DEFAULT 0.00
);

CREATE TABLE IF NOT EXISTS preferencias (
    id SERIAL PRIMARY KEY,
    id_usuario INTEGER NOT NULL REFERENCES usuarios (id_usuario) ON DELETE CASCADE,
    clave VARCHAR(60) NOT NULL,
    valor BOOLEAN NOT NULL DEFAULT FALSE,
    CONSTRAINT uq_preferencias_usuario_clave UNIQUE (id_usuario, clave)
);

INSERT INTO usuarios (nombre, documento, email, contrasena, rol, estado) VALUES
    ('Administrador de prueba', '1000000000', 'admin@jasshine.co', '$2b$10$iVRAntmksNZ.VGCrXV23uu1wq/YQwAnJzAxXE2/P47Zus5Is3Y1Yi', 'admin', 'activo'),
    ('Cliente de prueba 1', '1000000001', 'cliente1@jasshine.co', '$2b$10$4Yns/RUIOPI.QWTKEmj7sOeOFAHvZSXoVktQKrKPLXJFMqdUbhlQu', 'cliente', 'activo'),
    ('Cliente de prueba 2', '1000000002', 'cliente2@jasshine.co', '$2b$10$QMMa.HLqf3H3oPenUwGqKOemWVX37B5G3Qb8qYkb9JdyKKfgCnn5i', 'cliente', 'activo'),
    ('Trabajador de prueba 1', '1000000003', 'trabajador1@jasshine.co', '$2b$10$01CD8xdAbh.FhthDviuAzut.Fe1nAq1kEn6aElxVoYbQLS8xaY54G', 'empleado', 'activo'),
    ('Trabajador de prueba 2', '1000000004', 'trabajador2@jasshine.co', '$2b$10$kWapEnjRyrJN.qlDPmKFPuAO/0K.S.7X4eF.PYX9PF6wZ12nE33DW', 'empleado', 'activo')
ON CONFLICT (email) DO UPDATE SET
    nombre = EXCLUDED.nombre,
    documento = EXCLUDED.documento,
    contrasena = EXCLUDED.contrasena,
    rol = EXCLUDED.rol,
    estado = EXCLUDED.estado;

INSERT INTO clientes (id_usuario, nombre, email, telefono)
SELECT id_usuario, 'Cliente de prueba 1', 'cliente1@jasshine.co', '3000000001'
FROM usuarios WHERE email = 'cliente1@jasshine.co'
ON CONFLICT (id_usuario) DO UPDATE SET
    nombre = EXCLUDED.nombre, email = EXCLUDED.email, telefono = EXCLUDED.telefono;

INSERT INTO clientes (id_usuario, nombre, email, telefono)
SELECT id_usuario, 'Cliente de prueba 2', 'cliente2@jasshine.co', '3000000002'
FROM usuarios WHERE email = 'cliente2@jasshine.co'
ON CONFLICT (id_usuario) DO UPDATE SET
    nombre = EXCLUDED.nombre, email = EXCLUDED.email, telefono = EXCLUDED.telefono;

INSERT INTO empleados (id_usuario, nombre, email, telefono, especialidad, estado)
SELECT id_usuario, 'Trabajador de prueba 1', 'trabajador1@jasshine.co',
       '3000000003', 'Lavado general', 'Disponible'
FROM usuarios WHERE email = 'trabajador1@jasshine.co'
ON CONFLICT (id_usuario) DO UPDATE SET
    nombre = EXCLUDED.nombre, email = EXCLUDED.email, telefono = EXCLUDED.telefono,
    especialidad = EXCLUDED.especialidad, estado = EXCLUDED.estado;

INSERT INTO empleados (id_usuario, nombre, email, telefono, especialidad, estado)
SELECT id_usuario, 'Trabajador de prueba 2', 'trabajador2@jasshine.co',
       '3000000004', 'Lavado y detallado', 'Disponible'
FROM usuarios WHERE email = 'trabajador2@jasshine.co'
ON CONFLICT (id_usuario) DO UPDATE SET
    nombre = EXCLUDED.nombre, email = EXCLUDED.email, telefono = EXCLUDED.telefono,
    especialidad = EXCLUDED.especialidad, estado = EXCLUDED.estado;

INSERT INTO vehiculos (id_cliente, tipo, placa)
SELECT c.id_cliente, 'Automovil', 'TST-001'
FROM clientes c JOIN usuarios u ON u.id_usuario = c.id_usuario
WHERE u.email = 'cliente1@jasshine.co'
ON CONFLICT (placa) DO UPDATE SET id_cliente = EXCLUDED.id_cliente, tipo = EXCLUDED.tipo;

INSERT INTO vehiculos (id_cliente, tipo, placa)
SELECT c.id_cliente, 'Motocicleta', 'TST-002'
FROM clientes c JOIN usuarios u ON u.id_usuario = c.id_usuario
WHERE u.email = 'cliente2@jasshine.co'
ON CONFLICT (placa) DO UPDATE SET id_cliente = EXCLUDED.id_cliente, tipo = EXCLUDED.tipo;

INSERT INTO tipos_servicio (nombre, descripcion, precio, duracion_min, activo) VALUES
    ('Lavado basico', 'Lavado exterior', 8000.00, 20, TRUE),
    ('Lavado completo', 'Lavado exterior e interior', 15000.00, 35, TRUE),
    ('Lavado y pulido', 'Lavado y pulido de carroceria', 22000.00, 55, TRUE),
    ('Lavado full', 'Lavado completo y pulido', 25000.00, 70, TRUE)
ON CONFLICT (nombre) DO UPDATE SET
    descripcion = EXCLUDED.descripcion, precio = EXCLUDED.precio,
    duracion_min = EXCLUDED.duracion_min, activo = EXCLUDED.activo;

INSERT INTO negocio (id, nombre, correo, telefono, direccion, meta_mensual)
VALUES (1, 'JASSHINE - Lavadero Inteligente', 'contacto@jasshine.co',
        '+57 311 234 5678', 'Bogota', 5720000.00)
ON CONFLICT (id) DO UPDATE SET
    nombre = EXCLUDED.nombre, correo = EXCLUDED.correo, telefono = EXCLUDED.telefono,
    direccion = EXCLUDED.direccion, meta_mensual = EXCLUDED.meta_mensual;

SELECT setval(pg_get_serial_sequence('negocio', 'id'),
              GREATEST(COALESCE((SELECT MAX(id) FROM negocio), 1), 1));

COMMIT;
