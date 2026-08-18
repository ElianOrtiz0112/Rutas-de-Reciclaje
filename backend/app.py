"""
Servidor Flask — API REST del SIG de rutas de reciclaje.

Endpoints principales:
  GET  /                     → Página del mapa (frontend)
  GET  /api/puntos           → Listar puntos de recolección
  POST /api/puntos           → Registrar un punto
  POST /api/optimizar        → Calcular ruta óptima (VRP, 1 vehículo)
  POST /api/comparar         → Comparar ruta manual vs optimizada

Arquitectura:
  app.py (controlador HTTP) → optimizer/ (lógica de negocio) → models/ (persistencia)
"""

from __future__ import annotations

import os
import sys

# Permite ejecutar desde la raíz del proyecto: python backend/app.py
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from backend.config import Config
from backend.models import database as db
from backend.optimizer import optimize_route, compare_routes

# Rutas al directorio frontend (HTML + estáticos)
FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")

app = Flask(__name__, static_folder=os.path.join(FRONTEND_DIR, "static"))
CORS(app)  # Permite que el frontend consuma la API desde otro puerto si fuera necesario


# ---------------------------------------------------------------------------
# Frontend
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    """Sirve la página principal con el mapa Leaflet."""
    return send_from_directory(FRONTEND_DIR, "index.html")


# ---------------------------------------------------------------------------
# API — Puntos de recolección
# ---------------------------------------------------------------------------

@app.route("/api/puntos", methods=["GET"])
def listar_puntos():
    """
    RF1 (lectura): devuelve todos los puntos de recolección activos.

    Respuesta JSON: { "puntos": [ { id, nombre, latitud, longitud, ... } ] }
    """
    try:
        puntos = db.listar_puntos()
        return jsonify({"puntos": puntos})
    except Exception as e:
        return jsonify({"error": str(e), "hint": "¿Está PostgreSQL en ejecución?"}), 500


@app.route("/api/puntos", methods=["POST"])
def registrar_punto():
    """
    RF1 (escritura): registra un nuevo punto de recolección.

    Body JSON esperado:
    {
        "nombre": "Punto Centro",
        "direccion": "Calle 15 #10-20",
        "latitud": 11.5444,
        "longitud": -72.9072,
        "tipo_residuo": "plastico",
        "frecuencia": "semanal"
    }
    """
    data = request.get_json(force=True)
    required = ["nombre", "latitud", "longitud"]
    missing = [f for f in required if f not in data]
    if missing:
        return jsonify({"error": f"Campos requeridos faltantes: {missing}"}), 400

    try:
        punto = db.crear_punto(
            nombre=data["nombre"],
            latitud=float(data["latitud"]),
            longitud=float(data["longitud"]),
            direccion=data.get("direccion", ""),
            tipo_residuo=data.get("tipo_residuo", "mixto"),
            frecuencia=data.get("frecuencia", "semanal"),
        )
        return jsonify({"punto": punto}), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ---------------------------------------------------------------------------
# API — Optimización de rutas
# ---------------------------------------------------------------------------

def _preparar_puntos(data: dict) -> list[dict]:
    """
    Prepara la lista de puntos para el optimizador.

    Acepta dos modos:
      1. punto_ids: [1, 2, 3] → carga desde la BD
      2. puntos: [{ latitud, longitud, id?, nombre? }, ...] → coordenadas directas
    """
    if "punto_ids" in data:
        puntos = db.obtener_puntos_por_ids(data["punto_ids"])
        if not puntos:
            raise ValueError("No se encontraron puntos con los IDs proporcionados")
        return puntos

    if "puntos" in data:
        return data["puntos"]

    raise ValueError("Debe enviar 'punto_ids' o 'puntos' en el body")


@app.route("/api/optimizar", methods=["POST"])
def optimizar_ruta():
    """
    RF2: recibe una zona (lista de puntos) y devuelve la ruta óptima.

    Body JSON:
    {
        "punto_ids": [1, 2, 3, 4],       // opción A: IDs en BD
        "puntos": [ { "latitud": ..., "longitud": ..., "id": 1 }, ... ],  // opción B
        "depot_index": 0,                 // índice del depósito (default 0)
        "num_vehicles": 1,                // vehículos (default 1)
        "guardar": false                  // si true, persiste en BD
    }

    Respuesta: orden de visita, distancia, tiempo, coordenadas para el mapa.
    """
    data = request.get_json(force=True)

    try:
        puntos = _preparar_puntos(data)
        depot_index = int(data.get("depot_index", 0))
        num_vehicles = int(data.get("num_vehicles", 1))

        resultado = optimize_route(puntos, depot_index=depot_index, num_vehicles=num_vehicles)

        # Enriquecer respuesta con nombres de puntos
        resultado["puntos"] = [
            {
                "id": puntos[i].get("id"),
                "nombre": puntos[i].get("nombre", f"Punto {i}"),
                "latitud": puntos[i]["latitud"],
                "longitud": puntos[i]["longitud"],
            }
            for i in resultado["orden_indices"]
        ]

        if data.get("guardar"):
            ruta_db = db.guardar_ruta(
                orden_visita=[p.get("id", i) for i, p in enumerate(puntos)],
                distancia_total_m=resultado["distancia_total_m"],
                tiempo_estimado_min=resultado["tiempo_estimado_min"],
                coordenadas=resultado["coordenadas"],
                es_optimizada=True,
            )
            resultado["ruta_id"] = ruta_db["id"]

        return jsonify(resultado)

    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/comparar", methods=["POST"])
def comparar_rutas():
    """
    RF3: compara una ruta manual contra la ruta optimizada.

    Body JSON:
    {
        "puntos": [ ... ] o "punto_ids": [ ... ],
        "orden_manual": [0, 2, 1, 3, 0],   // índices en el orden actual
        "depot_index": 0,
        "guardar": false
    }
    """
    data = request.get_json(force=True)

    if "orden_manual" not in data:
        return jsonify({"error": "Campo 'orden_manual' es requerido"}), 400

    try:
        puntos = _preparar_puntos(data)
        depot_index = int(data.get("depot_index", 0))
        orden_manual = [int(i) for i in data["orden_manual"]]

        resultado = compare_routes(puntos, orden_manual, depot_index=depot_index)

        if data.get("guardar"):
            # Guardar ambas rutas y la comparación en BD
            coords_manual = [(puntos[i]["latitud"], puntos[i]["longitud"]) for i in orden_manual]
            ruta_manual = db.guardar_ruta(
                orden_visita=[puntos[i].get("id", i) for i in orden_manual],
                distancia_total_m=resultado["ruta_manual"]["distancia_total_m"],
                tiempo_estimado_min=resultado["ruta_manual"]["tiempo_estimado_min"],
                coordenadas=coords_manual,
                nombre="Ruta manual",
                es_optimizada=False,
            )
            ruta_opt = db.guardar_ruta(
                orden_visita=resultado["ruta_optimizada"]["orden_ids"],
                distancia_total_m=resultado["ruta_optimizada"]["distancia_total_m"],
                tiempo_estimado_min=resultado["ruta_optimizada"]["tiempo_estimado_min"],
                coordenadas=resultado["ruta_optimizada"]["coordenadas"],
                nombre="Ruta optimizada",
                es_optimizada=True,
            )
            comparacion_db = db.guardar_comparacion(
                ruta_manual_id=ruta_manual["id"],
                ruta_optimizada_id=ruta_opt["id"],
                distancia_manual_m=resultado["ruta_manual"]["distancia_total_m"],
                distancia_optimizada_m=resultado["ruta_optimizada"]["distancia_total_m"],
                tiempo_manual_min=resultado["ruta_manual"]["tiempo_estimado_min"],
                tiempo_optimizado_min=resultado["ruta_optimizada"]["tiempo_estimado_min"],
            )
            resultado["comparacion_id"] = comparacion_db["id"]

        return jsonify(resultado)

    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ---------------------------------------------------------------------------
# Punto de entrada
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print(f"Servidor SIG Rutas Reciclaje — http://localhost:{Config.FLASK_PORT}")
    print(f"Centro del mapa: Riohacha ({Config.RIOHACHA_LAT}, {Config.RIOHACHA_LON})")
    app.run(host="0.0.0.0", port=Config.FLASK_PORT, debug=Config.FLASK_DEBUG)
