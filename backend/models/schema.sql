-- =============================================================================
-- Script de creación de base de datos para el SIG de rutas de reciclaje
-- Riohacha, La Guajira, Colombia
--
-- Ejecutar como superusuario de PostgreSQL:
--   createdb sig_reciclaje
--   psql -d sig_reciclaje -f backend/models/schema.sql
--
-- PostGIS permite almacenar geometrías (puntos, líneas) y hacer consultas
-- espaciales (distancias, intersecciones, etc.).
-- =============================================================================

-- Extensión geoespacial (obligatoria para columnas GEOMETRY)
CREATE EXTENSION IF NOT EXISTS postgis;

-- -----------------------------------------------------------------------------
-- Tabla: puntos_recoleccion
-- Representa cada nodo del grafo: un lugar donde se recogen residuos.
-- El campo 'ubicacion' es un POINT (longitud, latitud) en SRID 4326 (WGS84,
-- el mismo sistema que usa GPS y Leaflet).
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS puntos_recoleccion (
    id              SERIAL PRIMARY KEY,
    nombre          VARCHAR(150) NOT NULL,
    direccion       VARCHAR(255),
    latitud         DOUBLE PRECISION NOT NULL,
    longitud        DOUBLE PRECISION NOT NULL,
    ubicacion       GEOMETRY(POINT, 4326) NOT NULL,
    tipo_residuo    VARCHAR(50) NOT NULL DEFAULT 'mixto',
    frecuencia      VARCHAR(30) DEFAULT 'semanal',
    activo          BOOLEAN DEFAULT TRUE,
    creado_en       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_puntos_ubicacion
    ON puntos_recoleccion USING GIST (ubicacion);

-- -----------------------------------------------------------------------------
-- Tabla: vehiculos
-- Define la flota disponible para la recolección (capacidad, tipo).
-- En esta versión inicial usamos un solo vehículo, pero el esquema ya
-- contempla múltiples vehículos para el CVRP futuro.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS vehiculos (
    id              SERIAL PRIMARY KEY,
    placa           VARCHAR(20) UNIQUE NOT NULL,
    capacidad_kg    NUMERIC(10, 2) NOT NULL DEFAULT 500,
    tipo            VARCHAR(50) DEFAULT 'camioneta',
    activo          BOOLEAN DEFAULT TRUE,
    creado_en       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- -----------------------------------------------------------------------------
-- Tabla: rutas_generadas
-- Almacena el resultado de cada ejecución del optimizador.
-- 'orden_visita' es un arreglo JSON con los IDs de puntos en el orden óptimo.
-- 'geometria_ruta' es una LINESTRING que conecta los puntos (para dibujar en mapa).
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS rutas_generadas (
    id                  SERIAL PRIMARY KEY,
    nombre              VARCHAR(100),
    vehiculo_id         INTEGER REFERENCES vehiculos(id),
    orden_visita        JSONB NOT NULL,
    distancia_total_m   NUMERIC(12, 2),
    tiempo_estimado_min NUMERIC(10, 2),
    es_optimizada       BOOLEAN DEFAULT TRUE,
    puntos_cubiertos    INTEGER,
    geometria_ruta      GEOMETRY(LINESTRING, 4326),
    creado_en           TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_rutas_geometria
    ON rutas_generadas USING GIST (geometria_ruta);

-- -----------------------------------------------------------------------------
-- Tabla: comparaciones_rutas
-- Guarda la comparación entre una ruta manual y una optimizada (requisito RF4).
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS comparaciones_rutas (
    id                      SERIAL PRIMARY KEY,
    ruta_manual_id          INTEGER REFERENCES rutas_generadas(id),
    ruta_optimizada_id      INTEGER REFERENCES rutas_generadas(id),
    distancia_manual_m      NUMERIC(12, 2),
    distancia_optimizada_m  NUMERIC(12, 2),
    ahorro_distancia_pct    NUMERIC(5, 2),
    tiempo_manual_min       NUMERIC(10, 2),
    tiempo_optimizado_min   NUMERIC(10, 2),
    creado_en               TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Trigger: actualizar 'ubicacion' automáticamente al insertar/actualizar lat/lon
CREATE OR REPLACE FUNCTION actualizar_ubicacion_punto()
RETURNS TRIGGER AS $$
BEGIN
    NEW.ubicacion := ST_SetSRID(ST_MakePoint(NEW.longitud, NEW.latitud), 4326);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_punto_ubicacion ON puntos_recoleccion;
CREATE TRIGGER trg_punto_ubicacion
    BEFORE INSERT OR UPDATE OF latitud, longitud ON puntos_recoleccion
    FOR EACH ROW EXECUTE PROCEDURE actualizar_ubicacion_punto();

-- Datos iniciales: un vehículo de ejemplo
INSERT INTO vehiculos (placa, capacidad_kg, tipo)
VALUES ('RCH-001', 800, 'camioneta')
ON CONFLICT (placa) DO NOTHING;
