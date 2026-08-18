"""
Puntos de recolección de ejemplo en Riohacha, La Guajira.

Estos datos son ficticios pero geográficamente plausibles (zona céntrica
y barrios aledaños). Sirven para probar el optimizador sin depender de
datos reales de campo.

Uso:
    python -m backend.data.sample_points
"""

from __future__ import annotations

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from backend.models import database as db

# Coordenadas aproximadas de puntos en Riohacha (WGS84)
PUNTOS_EJEMPLO = [
    {
        "nombre": "Depósito Municipal",
        "direccion": "Zona industrial, Riohacha",
        "latitud": 11.5444,
        "longitud": -72.9072,
        "tipo_residuo": "mixto",
        "frecuencia": "diaria",
    },
    {
        "nombre": "Plaza de la Paz",
        "direccion": "Calle 15 con Carrera 7",
        "latitud": 11.5468,
        "longitud": -72.9051,
        "tipo_residuo": "plastico",
        "frecuencia": "semanal",
    },
    {
        "nombre": "Mercado Nuevo",
        "direccion": "Carrera 10, centro",
        "latitud": 11.5431,
        "longitud": -72.9035,
        "tipo_residuo": "organico",
        "frecuencia": "semanal",
    },
    {
        "nombre": "Barrio El Centro",
        "direccion": "Calle 12 #8-45",
        "latitud": 11.5482,
        "longitud": -72.9098,
        "tipo_residuo": "papel",
        "frecuencia": "quincenal",
    },
    {
        "nombre": "Colegio San José",
        "direccion": "Barrio Los Olivos",
        "latitud": 11.5410,
        "longitud": -72.9115,
        "tipo_residuo": "plastico",
        "frecuencia": "semanal",
    },
    {
        "nombre": "Hospital Nivel I",
        "direccion": "Av. Circunvalar",
        "latitud": 11.5501,
        "longitud": -72.9020,
        "tipo_residuo": "mixto",
        "frecuencia": "semanal",
    },
    {
        "nombre": "Terminal de Transporte",
        "direccion": "Entrada sur Riohacha",
        "latitud": 11.5385,
        "longitud": -72.9060,
        "tipo_residuo": "vidrio",
        "frecuencia": "mensual",
    },
]


def cargar_puntos_ejemplo() -> None:
    """Inserta los puntos de ejemplo en la base de datos."""
    print("Cargando puntos de ejemplo en Riohacha...")
    for p in PUNTOS_EJEMPLO:
        try:
            creado = db.crear_punto(**p)
            print(f"  ✓ {creado['nombre']} (id={creado['id']})")
        except Exception as e:
            print(f"  ✗ {p['nombre']}: {e}")
    print("Listo.")


if __name__ == "__main__":
    cargar_puntos_ejemplo()
