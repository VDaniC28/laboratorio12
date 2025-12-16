-- DROP DATABASE IF EXISTS lab12;
-- Crear base de datos
-- Crear base de datos
CREATE DATABASE IF NOT EXISTS lab12;
USE lab12;

-- Tabla de operadores
CREATE TABLE IF NOT EXISTS operadores (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    cedula VARCHAR(20) UNIQUE NOT NULL,
    email VARCHAR(100),
    telefono VARCHAR(15),
    fecha_contratacion DATE,
    estado ENUM('ACTIVO', 'INACTIVO', 'VACACIONES') DEFAULT 'ACTIVO',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabla de maquinaria
CREATE TABLE IF NOT EXISTS maquinaria (
    id INT AUTO_INCREMENT PRIMARY KEY,
    tipo VARCHAR(50) NOT NULL,
    modelo VARCHAR(100),
    placa VARCHAR(20) UNIQUE NOT NULL,
    estado ENUM('OPERATIVA', 'MANTENIMIENTO', 'INACTIVA') DEFAULT 'OPERATIVA',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabla de asignaciones
CREATE TABLE IF NOT EXISTS asignaciones (
    id INT AUTO_INCREMENT PRIMARY KEY,
    operador_id INT,
    maquinaria_id INT,
    fecha_asignacion DATE,
    turno ENUM('MAÑANA', 'TARDE', 'NOCHE'),
    horas_asignadas INT DEFAULT 8,
    FOREIGN KEY (operador_id) REFERENCES operadores(id),
    FOREIGN KEY (maquinaria_id) REFERENCES maquinaria(id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabla de datos de fatiga
CREATE TABLE IF NOT EXISTS datos_fatiga (
    id INT AUTO_INCREMENT PRIMARY KEY,
    operador_id INT,
    maquinaria_id INT,
    fecha_registro DATETIME,
    nivel_fatiga DECIMAL(3,1), -- 0-10 escala
    ritmo_cardiaco INT,
    horas_trabajo DECIMAL(4,2),
    calidad_sueno DECIMAL(3,1), -- 0-10 escala
    nivel_estres DECIMAL(3,1), -- 0-10 escala
    temperatura_corporal DECIMAL(4,2),
    movimiento_ocular DECIMAL(5,2),
    prediccion_fatiga ENUM('BAJA', 'MEDIA', 'ALTA', 'CRITICA'),
    FOREIGN KEY (operador_id) REFERENCES operadores(id),
    FOREIGN KEY (maquinaria_id) REFERENCES maquinaria(id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tabla de alertas
CREATE TABLE IF NOT EXISTS alertas_fatiga (
    id INT AUTO_INCREMENT PRIMARY KEY,
    operador_id INT,
    maquinaria_id INT,
    tipo_alerta ENUM('ADVERTENCIA', 'PELIGRO', 'CRITICA'),
    mensaje TEXT,
    nivel_fatiga DECIMAL(3,1),
    fecha_alerta DATETIME,
    leida BOOLEAN DEFAULT FALSE,
    accion_tomada TEXT,
    FOREIGN KEY (operador_id) REFERENCES operadores(id),
    FOREIGN KEY (maquinaria_id) REFERENCES maquinaria(id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Insertar datos de ejemplo
INSERT INTO operadores (nombre, cedula, email, telefono, fecha_contratacion) VALUES
('Juan Pérez', '12345678', 'juan@empresa.com', '3001234567', '2023-01-15'),
('María García', '87654321', 'maria@empresa.com', '3007654321', '2023-02-20'),
('Carlos López', '11223344', 'carlos@empresa.com', '3001122334', '2023-03-10');

INSERT INTO maquinaria (tipo, modelo, placa, estado) VALUES
('Excavadora', 'CAT 320D', 'ABC123', 'OPERATIVA'),
('Bulldozer', 'Komatsu D65', 'DEF456', 'OPERATIVA'),
('Cargadora', 'Volvo L120', 'GHI789', 'OPERATIVA');

INSERT INTO asignaciones (operador_id, maquinaria_id, fecha_asignacion, turno) VALUES
(1, 1, CURDATE(), 'MAÑANA'),
(2, 2, CURDATE(), 'TARDE'),
(3, 3, CURDATE(), 'NOCHE');

CREATE USER 'n8n'@'%' IDENTIFIED BY '12345';
GRANT ALL PRIVILEGES ON *.* TO 'n8n'@'%';
FLUSH PRIVILEGES;

-- 1. Elimina al usuario 'n8n' que tiene acceso desde cualquier host ('%').
DROP USER 'n8n'@'%';

-- 2. Asegura que el servidor aplique los cambios inmediatamente.
FLUSH PRIVILEGES;