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
    email VARCHAR(150) NOT NULL,
    contrasena VARCHAR(255) NOT NULL DEFAULT '',
    rol VARCHAR(30) NOT NULL,
    estado VARCHAR(20) NOT NULL DEFAULT 'activo',
    PRIMARY KEY (id_usuario),
    UNIQUE KEY uq_usuarios_email (email)
) ENGINE=InnoDB COMMENT='Cuentas de acceso de JASSHINE';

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
-- Las contrasenas se almacenan con hashes PBKDF2 generados por Werkzeug.
-- El listado de cuentas y contrasenas de prueba esta en README.md.
-- ============================================================

INSERT INTO usuarios (nombre, email, contrasena, rol, estado) VALUES
    ('Administrador de prueba', 'admin@jasshine.co', 'pbkdf2:sha256:1000000$98YtGw6LVguqcv4R$5e1e68ba48d25bdd1b6d66e4621ddd6a1c1dce070d22127c4918c24e7efe49aa', 'admin', 'activo'),
    ('Cliente de prueba 1', 'cliente1@jasshine.co', 'pbkdf2:sha256:1000000$p0cgbavPB2w1QL0g$2a2e1bc3d9163f9baae8eae020d749997fb62552b1cdfe27f9eb6fa9fd88e799', 'cliente', 'activo'),
    ('Cliente de prueba 2', 'cliente2@jasshine.co', 'pbkdf2:sha256:1000000$jrtc8VcMe7yYeSvw$4eda04e953250cf22d5db8baaebf6d33d602a28d04462d4f73f8d74658dd977c', 'cliente', 'activo'),
    ('Trabajador de prueba 1', 'trabajador1@jasshine.co', 'pbkdf2:sha256:1000000$3Kvc7bGPRW7t3glT$e336fa384830bd8b4bccb967a64bbf92b51bbd6bb9b53cc1f97df85c140670c9', 'empleado', 'activo'),
    ('Trabajador de prueba 2', 'trabajador2@jasshine.co', 'pbkdf2:sha256:1000000$P0CEH3EUgnbu5rGn$6168533a0fd39973d3fa2f58389dd9ed9dee663dc5f208380def3ae045c4bce8', 'empleado', 'activo')
ON DUPLICATE KEY UPDATE
    nombre = VALUES(nombre),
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
