"""
Capa de acceso a PostgreSQL + PostGIS.

Responsabilidades:
  - Abrir/cerrar conexiones a la base de datos.
  - CRUD básico para puntos de recolección, vehículos y rutas generadas.
  - Construir geometrías PostGIS (POINT, LINESTRING) desde coordenadas.

En la sustentación puedes explicar que esta capa implementa el patrón
Repository: el optimizador y los endpoints no escriben SQL directamente.
"""

from __future__ import annotations

import json
from contextlib import contextmanager
from typing import Any

import psycopg2
import psycopg2.extras

from backend.config import Config


@contextmanager
def get_connection():
    """
    Context manager que entrega una conexión y la cierra al terminar.

    Uso:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
    """
    conn = psycopg2.connect(Config.database_url())
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Ejecuta el script schema.sql para crear tablas e índices."""
    schema_path = __file__.replace("database.py", "schema.sql")
    with open(schema_path, encoding="utf-8") as f:
        sql = f.read()
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)


# ---------------------------------------------------------------------------
# Puntos de recolección
# ---------------------------------------------------------------------------

def crear_punto(
    nombre: str,
    latitud: float,
    longitud: float,
    direccion: str = "",
    tipo_residuo: str = "mixto",
    frecuencia: str = "semanal",
) -> dict[str, Any]:
    """Inserta un punto de recolección y devuelve el registro creado."""
    sql = """
        INSERT INTO puntos_recoleccion
            (nombre, direccion, latitud, longitud, ubicacion, tipo_residuo, frecuencia)
        VALUES
            (%s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s, %s)
        RETURNING id, nombre, direccion, latitud, longitud, tipo_residuo, frecuencia
    """
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                sql,
                (nombre, direccion, latitud, longitud, longitud, latitud, tipo_residuo, frecuencia),
            )
            return dict(cur.fetchone())


def listar_puntos(activos_only: bool = True) -> list[dict[str, Any]]:
    """Devuelve todos los puntos de recolección registrados."""
    filtro = "WHERE activo = TRUE" if activos_only else ""
    sql = f"""
        SELECT id, nombre, direccion, latitud, longitud, tipo_residuo, frecuencia
        FROM puntos_recoleccion
        {filtro}
        ORDER BY id
    """
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql)
            return [dict(row) for row in cur.fetchall()]


def obtener_puntos_por_ids(ids: list[int]) -> list[dict[str, Any]]:
    """Obtiene puntos específicos por su lista de IDs (para optimización por zona)."""
    if not ids:
        return []
    sql = """
        SELECT id, nombre, direccion, latitud, longitud, tipo_residuo, frecuencia
        FROM puntos_recoleccion
        WHERE id = ANY(%s) AND activo = TRUE
        ORDER BY id
    """
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, (ids,))
            return [dict(row) for row in cur.fetchall()]


# ---------------------------------------------------------------------------
# Vehículos
# ---------------------------------------------------------------------------

def listar_vehiculos() -> list[dict[str, Any]]:
    """Lista vehículos activos de la flota."""
    sql = """
        SELECT id, placa, capacidad_kg, tipo
        FROM vehiculos
        WHERE activo = TRUE
        ORDER BY id
    """
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql)
            return [dict(row) for row in cur.fetchall()]


# ---------------------------------------------------------------------------
# Rutas generadas
# ---------------------------------------------------------------------------

def guardar_ruta(
    orden_visita: list[int],
    distancia_total_m: float,
    tiempo_estimado_min: float,
    coordenadas: list[tuple[float, float]],
    nombre: str = "Ruta optimizada",
    vehiculo_id: int | None = None,
    es_optimizada: bool = True,
) -> dict[str, Any]:
    """
    Persiste una ruta calculada en la base de datos.

    'coordenadas' es una lista de (lat, lon) en el orden de visita;
    PostGIS construye una LINESTRING para visualización en el mapa.
    """
    # WKT: LineString(lon lat, lon lat, ...) — PostGIS usa (X=lon, Y=lat)
    wkt_coords = ", ".join(f"{lon} {lat}" for lat, lon in coordenadas)
    wkt = f"LINESTRING({wkt_coords})"

    sql = """
        INSERT INTO rutas_generadas
            (nombre, vehiculo_id, orden_visita, distancia_total_m,
             tiempo_estimado_min, es_optimizada, puntos_cubiertos, geometria_ruta)
        VALUES
            (%s, %s, %s, %s, %s, %s, %s, ST_GeomFromText(%s, 4326))
        RETURNING id, nombre, orden_visita, distancia_total_m, tiempo_estimado_min,
                  es_optimizada, puntos_cubiertos
    """
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                sql,
                (
                    nombre,
                    vehiculo_id,
                    json.dumps(orden_visita),
                    distancia_total_m,
                    tiempo_estimado_min,
                    es_optimizada,
                    len(orden_visita),
                    wkt,
                ),
            )
            return dict(cur.fetchone())


def guardar_comparacion(
    ruta_manual_id: int,
    ruta_optimizada_id: int,
    distancia_manual_m: float,
    distancia_optimizada_m: float,
    tiempo_manual_min: float,
    tiempo_optimizado_min: float,
) -> dict[str, Any]:
    """Registra la comparación entre ruta manual y optimizada."""
    ahorro = 0.0
    if distancia_manual_m > 0:
        ahorro = ((distancia_manual_m - distancia_optimizada_m) / distancia_manual_m) * 100

    sql = """
        INSERT INTO comparaciones_rutas
            (ruta_manual_id, ruta_optimizada_id, distancia_manual_m, distancia_optimizada_m,
             ahorro_distancia_pct, tiempo_manual_min, tiempo_optimizado_min)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING *
    """
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(
                sql,
                (
                    ruta_manual_id,
                    ruta_optimizada_id,
                    distancia_manual_m,
                    distancia_optimizada_m,
                    round(ahorro, 2),
                    tiempo_manual_min,
                    tiempo_optimizado_min,
                ),
            )
            return dict(cur.fetchone())
