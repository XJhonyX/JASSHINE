-- ============================================================
-- BASE DE DATOS: JASSHINE
-- MOTOR: MySQL / InnoDB
-- Esquema relacional y datos de demostracion para desarrollo.
-- ============================================================

CREATE DATABASE IF NOT EXISTS jasshine
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE jasshine;

-- ============================================================
-- MODULO 1: AUTENTICACION Y PERFILES
-- ============================================================

-- Tabla usuarios: cuentas, credenciales con hash y roles del sistema.
CREATE TABLE IF NOT EXISTS usuarios (
    id_usuario INT NOT NULL AUTO_INCREMENT,
    nombre VARCHAR(100) NOT NULL,
    documento VARCHAR(40) NULL,
    email VARCHAR(150) NOT NULL,
    contrasena VARCHAR(255) NOT NULL DEFAULT '',
    rol VARCHAR(30) NOT NULL,
    estado VARCHAR(20) NOT NULL DEFAULT 'activo',
    PRIMARY KEY (id_usuario),
    UNIQUE KEY uq_usuarios_documento (documento),
    UNIQUE KEY uq_usuarios_email (email)
) ENGINE=InnoDB COMMENT='Cuentas de acceso de JASSHINE';

-- Compatibilidad con instalaciones anteriores que ya tenían usuarios.
SET @base_actual = DATABASE();
SET @agregar_documento = (
    SELECT IF(COUNT(*) = 0,
        'ALTER TABLE usuarios ADD COLUMN documento VARCHAR(40) NULL',
        'SELECT 1')
    FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = @base_actual
      AND TABLE_NAME = 'usuarios'
      AND COLUMN_NAME = 'documento'
);
PREPARE sentencia_documento FROM @agregar_documento;
EXECUTE sentencia_documento;
DEALLOCATE PREPARE sentencia_documento;

SET @crear_indice_documento = (
    SELECT IF(COUNT(*) = 0,
        'ALTER TABLE usuarios ADD UNIQUE KEY uq_usuarios_documento (documento)',
        'SELECT 1')
    FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = @base_actual
      AND TABLE_NAME = 'usuarios'
      AND INDEX_NAME = 'uq_usuarios_documento'
);
PREPARE sentencia_indice_documento FROM @crear_indice_documento;
EXECUTE sentencia_indice_documento;
DEALLOCATE PREPARE sentencia_indice_documento;

-- Tabla tokens_recuperacion: almacena únicamente el hash de cada enlace temporal.
CREATE TABLE IF NOT EXISTS tokens_recuperacion (
    id_token INT NOT NULL AUTO_INCREMENT,
    id_usuario INT NOT NULL,
    token_hash CHAR(64) NOT NULL,
    fecha_expiracion DATETIME NOT NULL,
    usado BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (id_token),
    UNIQUE KEY uq_tokens_recuperacion_hash (token_hash),
    KEY idx_tokens_recuperacion_usuario (id_usuario),
    CONSTRAINT fk_tokens_recuperacion_usuario FOREIGN KEY (id_usuario)
        REFERENCES usuarios (id_usuario) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='Tokens de recuperación de un solo uso';

-- Tabla clientes: perfil asociado a una cuenta de usuario.
CREATE TABLE IF NOT EXISTS clientes (
    id_cliente INT NOT NULL AUTO_INCREMENT,
    id_usuario INT NOT NULL,
    nombre VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL,
    telefono VARCHAR(20) NULL,
    PRIMARY KEY (id_cliente),
    UNIQUE KEY uq_clientes_usuario (id_usuario),
    CONSTRAINT fk_clientes_usuario FOREIGN KEY (id_usuario)
        REFERENCES usuarios (id_usuario) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='Perfiles de clientes';

-- Tabla empleados: perfil laboral asociado a una cuenta de usuario.
CREATE TABLE IF NOT EXISTS empleados (
    id_empleado INT NOT NULL AUTO_INCREMENT,
    id_usuario INT NOT NULL,
    nombre VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL,
    telefono VARCHAR(20) NULL,
    especialidad VARCHAR(100) NULL,
    estado VARCHAR(30) NOT NULL DEFAULT 'Disponible',
    PRIMARY KEY (id_empleado),
    UNIQUE KEY uq_empleados_usuario (id_usuario),
    CONSTRAINT fk_empleados_usuario FOREIGN KEY (id_usuario)
        REFERENCES usuarios (id_usuario) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='Perfiles de trabajadores';

-- ============================================================
-- MODULO 2: VEHICULOS Y CATALOGO DE SERVICIOS
-- ============================================================

-- Tabla vehiculos: vehiculos registrados por clientes.
CREATE TABLE IF NOT EXISTS vehiculos (
    id_vehiculo INT NOT NULL AUTO_INCREMENT,
    id_cliente INT NOT NULL,
    tipo VARCHAR(50) NOT NULL DEFAULT 'Moto',
    placa VARCHAR(20) NOT NULL,
    PRIMARY KEY (id_vehiculo),
    UNIQUE KEY uq_vehiculos_placa (placa),
    KEY idx_vehiculos_cliente (id_cliente),
    CONSTRAINT fk_vehiculos_cliente FOREIGN KEY (id_cliente)
        REFERENCES clientes (id_cliente)
) ENGINE=InnoDB COMMENT='Vehiculos de los clientes';

-- Tabla tipos_servicio: catalogo, precio y duracion de cada lavado.
CREATE TABLE IF NOT EXISTS tipos_servicio (
    id_tipo_servicio INT NOT NULL AUTO_INCREMENT,
    nombre VARCHAR(100) NOT NULL,
    descripcion VARCHAR(255) NULL,
    precio DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    duracion_min INT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id_tipo_servicio),
    UNIQUE KEY uq_tipos_servicio_nombre (nombre)
) ENGINE=InnoDB COMMENT='Catalogo de servicios de lavado';

-- ============================================================
-- MODULO 3: RESERVAS Y SERVICIOS
-- ============================================================

-- Tabla reservas: citas de clientes para un vehiculo y un servicio.
CREATE TABLE IF NOT EXISTS reservas (
    id_reserva INT NOT NULL AUTO_INCREMENT,
    id_cliente INT NOT NULL,
    id_vehiculo INT NOT NULL,
    id_tipo_servicio INT NOT NULL,
    id_empleado INT NULL,
    fecha_hora DATETIME NOT NULL,
    estado VARCHAR(30) NOT NULL DEFAULT 'Pendiente',
    PRIMARY KEY (id_reserva),
    KEY idx_reservas_cliente (id_cliente),
    KEY idx_reservas_vehiculo (id_vehiculo),
    KEY idx_reservas_tipo_servicio (id_tipo_servicio),
    KEY idx_reservas_empleado (id_empleado),
    CONSTRAINT fk_reservas_cliente FOREIGN KEY (id_cliente)
        REFERENCES clientes (id_cliente),
    CONSTRAINT fk_reservas_vehiculo FOREIGN KEY (id_vehiculo)
        REFERENCES vehiculos (id_vehiculo),
    CONSTRAINT fk_reservas_tipo_servicio FOREIGN KEY (id_tipo_servicio)
        REFERENCES tipos_servicio (id_tipo_servicio),
    CONSTRAINT fk_reservas_empleado FOREIGN KEY (id_empleado)
        REFERENCES empleados (id_empleado)
) ENGINE=InnoDB COMMENT='Reservas de lavado';

-- Tabla servicios: cola y registro de lavados ejecutados.
CREATE TABLE IF NOT EXISTS servicios (
    id_servicio INT NOT NULL AUTO_INCREMENT,
    id_vehiculo INT NOT NULL,
    id_empleado INT NOT NULL,
    id_reserva INT NULL,
    id_tipo_servicio INT NOT NULL,
    fecha_inicio DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_fin DATETIME NULL,
    tiempo_total INT NULL,
    costo DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    estado VARCHAR(30) NOT NULL DEFAULT 'En espera',
    PRIMARY KEY (id_servicio),
    KEY idx_servicios_vehiculo (id_vehiculo),
    KEY idx_servicios_empleado (id_empleado),
    KEY idx_servicios_reserva (id_reserva),
    KEY idx_servicios_tipo_servicio (id_tipo_servicio),
    CONSTRAINT fk_servicios_vehiculo FOREIGN KEY (id_vehiculo)
        REFERENCES vehiculos (id_vehiculo),
    CONSTRAINT fk_servicios_empleado FOREIGN KEY (id_empleado)
        REFERENCES empleados (id_empleado),
    CONSTRAINT fk_servicios_reserva FOREIGN KEY (id_reserva)
        REFERENCES reservas (id_reserva) ON DELETE SET NULL,
    CONSTRAINT fk_servicios_tipo_servicio FOREIGN KEY (id_tipo_servicio)
        REFERENCES tipos_servicio (id_tipo_servicio)
) ENGINE=InnoDB COMMENT='Lavados en cola o completados';

-- ============================================================
-- MODULO 4: FINANZAS Y CONFIGURACION
-- ============================================================

-- Tabla comisiones: valor generado para el trabajador por cada servicio.
CREATE TABLE IF NOT EXISTS comisiones (
    id_comision INT NOT NULL AUTO_INCREMENT,
    id_servicio INT NOT NULL,
    id_empleado INT NOT NULL,
    monto DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    fecha_calculo DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    pagada BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (id_comision),
    UNIQUE KEY uq_comisiones_servicio (id_servicio),
    KEY idx_comisiones_empleado (id_empleado),
    CONSTRAINT fk_comisiones_servicio FOREIGN KEY (id_servicio)
        REFERENCES servicios (id_servicio) ON DELETE CASCADE,
    CONSTRAINT fk_comisiones_empleado FOREIGN KEY (id_empleado)
        REFERENCES empleados (id_empleado)
) ENGINE=InnoDB COMMENT='Comisiones de los trabajadores';

-- Tabla recibos: cobros asociados a los servicios.
CREATE TABLE IF NOT EXISTS recibos (
    id_recibo INT NOT NULL AUTO_INCREMENT,
    id_servicio INT NOT NULL,
    fecha_emision DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    total DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    email_enviado BOOLEAN NOT NULL DEFAULT FALSE,
    estado VARCHAR(30) NOT NULL DEFAULT 'Pendiente',
    PRIMARY KEY (id_recibo),
    UNIQUE KEY uq_recibos_servicio (id_servicio),
    CONSTRAINT fk_recibos_servicio FOREIGN KEY (id_servicio)
        REFERENCES servicios (id_servicio) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='Recibos y estado de pago';

-- Tabla negocio: datos generales y meta mensual del lavadero.
CREATE TABLE IF NOT EXISTS negocio (
    id INT NOT NULL AUTO_INCREMENT,
    nombre VARCHAR(150) NOT NULL,
    correo VARCHAR(150) NULL,
    telefono VARCHAR(30) NULL,
    direccion VARCHAR(200) NULL,
    meta_mensual DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    PRIMARY KEY (id)
) ENGINE=InnoDB COMMENT='Informacion del negocio';

-- Tabla preferencias: opciones personales configurables por usuario.
CREATE TABLE IF NOT EXISTS preferencias (
    id INT NOT NULL AUTO_INCREMENT,
    id_usuario INT NOT NULL,
    clave VARCHAR(60) NOT NULL,
    valor BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (id),
    UNIQUE KEY uq_preferencias_usuario_clave (id_usuario, clave),
    CONSTRAINT fk_preferencias_usuario FOREIGN KEY (id_usuario)
        REFERENCES usuarios (id_usuario) ON DELETE CASCADE
) ENGINE=InnoDB COMMENT='Preferencias por usuario';

-- ============================================================
-- DATOS DE PRUEBA
-- Las contrasenas se almacenan con BCrypt, costo 10.
-- El listado de cuentas y contrasenas de prueba esta en README.md.
-- ============================================================

INSERT INTO usuarios (nombre, documento, email, contrasena, rol, estado) VALUES
    ('Administrador de prueba', '1000000000', 'admin@jasshine.co', '$2b$10$iVRAntmksNZ.VGCrXV23uu1wq/YQwAnJzAxXE2/P47Zus5Is3Y1Yi', 'admin', 'activo'),
    ('Cliente de prueba 1', '1000000001', 'cliente1@jasshine.co', '$2b$10$4Yns/RUIOPI.QWTKEmj7sOeOFAHvZSXoVktQKrKPLXJFMqdUbhlQu', 'cliente', 'activo'),
    ('Cliente de prueba 2', '1000000002', 'cliente2@jasshine.co', '$2b$10$QMMa.HLqf3H3oPenUwGqKOemWVX37B5G3Qb8qYkb9JdyKKfgCnn5i', 'cliente', 'activo'),
    ('Trabajador de prueba 1', '1000000003', 'trabajador1@jasshine.co', '$2b$10$01CD8xdAbh.FhthDviuAzut.Fe1nAq1kEn6aElxVoYbQLS8xaY54G', 'empleado', 'activo'),
    ('Trabajador de prueba 2', '1000000004', 'trabajador2@jasshine.co', '$2b$10$kWapEnjRyrJN.qlDPmKFPuAO/0K.S.7X4eF.PYX9PF6wZ12nE33DW', 'empleado', 'activo')
ON DUPLICATE KEY UPDATE
    nombre = VALUES(nombre),
    documento = VALUES(documento),
    contrasena = VALUES(contrasena),
    rol = VALUES(rol),
    estado = VALUES(estado);

-- Perfiles de los dos clientes de prueba.
INSERT INTO clientes (id_usuario, nombre, email, telefono)
SELECT id_usuario, 'Cliente de prueba 1', 'cliente1@jasshine.co', '3000000001'
FROM usuarios WHERE email = 'cliente1@jasshine.co'
ON DUPLICATE KEY UPDATE nombre = VALUES(nombre), email = VALUES(email), telefono = VALUES(telefono);

INSERT INTO clientes (id_usuario, nombre, email, telefono)
SELECT id_usuario, 'Cliente de prueba 2', 'cliente2@jasshine.co', '3000000002'
FROM usuarios WHERE email = 'cliente2@jasshine.co'
ON DUPLICATE KEY UPDATE nombre = VALUES(nombre), email = VALUES(email), telefono = VALUES(telefono);

-- Perfiles de los dos trabajadores de prueba.
INSERT INTO empleados (id_usuario, nombre, email, telefono, especialidad, estado)
SELECT id_usuario, 'Trabajador de prueba 1', 'trabajador1@jasshine.co',
       '3000000003', 'Lavado general', 'Disponible'
FROM usuarios WHERE email = 'trabajador1@jasshine.co'
ON DUPLICATE KEY UPDATE nombre = VALUES(nombre), email = VALUES(email),
    telefono = VALUES(telefono), especialidad = VALUES(especialidad), estado = VALUES(estado);

INSERT INTO empleados (id_usuario, nombre, email, telefono, especialidad, estado)
SELECT id_usuario, 'Trabajador de prueba 2', 'trabajador2@jasshine.co',
       '3000000004', 'Lavado y detallado', 'Disponible'
FROM usuarios WHERE email = 'trabajador2@jasshine.co'
ON DUPLICATE KEY UPDATE nombre = VALUES(nombre), email = VALUES(email),
    telefono = VALUES(telefono), especialidad = VALUES(especialidad), estado = VALUES(estado);

-- Vehiculos asociados a las cuentas de prueba de cliente.
INSERT INTO vehiculos (id_cliente, tipo, placa)
SELECT c.id_cliente, 'Automovil', 'TST-001'
FROM clientes c JOIN usuarios u ON u.id_usuario = c.id_usuario
WHERE u.email = 'cliente1@jasshine.co'
ON DUPLICATE KEY UPDATE id_cliente = VALUES(id_cliente), tipo = VALUES(tipo);

INSERT INTO vehiculos (id_cliente, tipo, placa)
SELECT c.id_cliente, 'Motocicleta', 'TST-002'
FROM clientes c JOIN usuarios u ON u.id_usuario = c.id_usuario
WHERE u.email = 'cliente2@jasshine.co'
ON DUPLICATE KEY UPDATE id_cliente = VALUES(id_cliente), tipo = VALUES(tipo);

-- Servicios de ejemplo para que el catalogo este listo con los usuarios demo.
INSERT INTO tipos_servicio (nombre, descripcion, precio, duracion_min, activo) VALUES
    ('Lavado basico', 'Lavado exterior', 8000.00, 20, TRUE),
    ('Lavado completo', 'Lavado exterior e interior', 15000.00, 35, TRUE),
    ('Lavado y pulido', 'Lavado y pulido de carroceria', 22000.00, 55, TRUE),
    ('Lavado full', 'Lavado completo y pulido', 25000.00, 70, TRUE)
ON DUPLICATE KEY UPDATE descripcion = VALUES(descripcion), precio = VALUES(precio),
    duracion_min = VALUES(duracion_min), activo = VALUES(activo);

-- Datos iniciales del lavadero.
INSERT INTO negocio (id, nombre, correo, telefono, direccion, meta_mensual)
VALUES (1, 'JASSHINE - Lavadero Inteligente', 'contacto@jasshine.co',
        '+57 311 234 5678', 'Bogota', 5720000.00)
ON DUPLICATE KEY UPDATE nombre = VALUES(nombre), correo = VALUES(correo),
    telefono = VALUES(telefono), direccion = VALUES(direccion),
    meta_mensual = VALUES(meta_mensual);

-- ============================================================
-- FIN DEL SCRIPT
-- ============================================================
