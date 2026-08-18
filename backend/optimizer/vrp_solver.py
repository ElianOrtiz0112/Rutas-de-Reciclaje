"""
Solucionador VRP (Vehicle Routing Problem) con Google OR-Tools.

Modelo matemático (versión inicial — un solo vehículo):
  - Nodos: puntos de recolección + depósito (punto de partida/retorno).
  - Aristas: distancias entre pares de nodos (matriz de distancias).
  - Objetivo: minimizar la distancia total recorrida visitando todos los puntos.

OR-Tools implementa metaheurísticas y programación por restricciones para
problemas NP-duros como el TSP/VRP. En esta fase usamos RoutingModel con
num_vehicles=1 (equivalente a TSP con depósito fijo).

NOTA PARA LA SUSTENTACIÓN:
  Las distancias se calculan con Haversine (línea recta sobre el elipsoide).
  En una versión futura se puede integrar OSRM/GraphHopper para distancias
  por calles reales, lo cual mejoraría la precisión operativa.
"""

from __future__ import annotations

import math
from typing import Any

from ortools.constraint_solver import pywrapcp, routing_enums_pb2


# Velocidad promedio estimada del vehículo de recolección (km/h)
VELOCIDAD_PROMEDIO_KMH = 25.0


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Distancia en metros entre dos coordenadas GPS usando la fórmula de Haversine.

    Parámetros en grados decimales (WGS84).
    """
    R = 6_371_000  # Radio de la Tierra en metros
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def construir_matriz_distancias(puntos: list[dict[str, Any]]) -> list[list[int]]:
    """
    Construye la matriz de distancias NxN en metros (enteros para OR-Tools).

    'puntos' debe incluir el depósito como índice 0.
    """
    n = len(puntos)
    matriz = [[0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i != j:
                d = haversine_m(
                    puntos[i]["latitud"],
                    puntos[i]["longitud"],
                    puntos[j]["latitud"],
                    puntos[j]["longitud"],
                )
                matriz[i][j] = int(d)
    return matriz


def distancia_ruta(puntos: list[dict[str, Any]], orden: list[int]) -> float:
    """Calcula la distancia total de una ruta dada un orden de visita (índices)."""
    total = 0.0
    for i in range(len(orden) - 1):
        a, b = orden[i], orden[i + 1]
        total += haversine_m(
            puntos[a]["latitud"],
            puntos[a]["longitud"],
            puntos[b]["latitud"],
            puntos[b]["longitud"],
        )
    return total


def tiempo_estimado_min(distancia_m: float) -> float:
    """Convierte distancia en metros a tiempo estimado en minutos."""
    km = distancia_m / 1000.0
    horas = km / VELOCIDAD_PROMEDIO_KMH
    return round(horas * 60, 2)


def optimize_route(
    puntos: list[dict[str, Any]],
    depot_index: int = 0,
    num_vehicles: int = 1,
) -> dict[str, Any]:
    """
    Resuelve el VRP/TSP y devuelve el orden óptimo de visita.

    Parámetros:
        puntos: lista de dicts con 'id', 'latitud', 'longitud' (y opcionalmente 'nombre').
                El primer punto (depot_index) es el depósito: inicio y fin del recorrido.
        depot_index: índice del depósito en la lista (default 0).
        num_vehicles: número de vehículos (default 1 para esta versión inicial).

    Retorna:
        {
            "orden_indices": [0, 3, 1, 2, 0],   # índices en 'puntos'
            "orden_ids": [1, 4, 2, 3, 1],       # IDs de BD si existen
            "distancia_total_m": 4520.5,
            "tiempo_estimado_min": 10.85,
            "coordenadas": [(lat, lon), ...],    # para dibujar en Leaflet
            "puntos_cubiertos": 4
        }
    """
    if len(puntos) < 2:
        return {
            "orden_indices": [0],
            "orden_ids": [puntos[0].get("id")] if puntos else [],
            "distancia_total_m": 0.0,
            "tiempo_estimado_min": 0.0,
            "coordenadas": [(puntos[0]["latitud"], puntos[0]["longitud"])] if puntos else [],
            "puntos_cubiertos": len(puntos),
        }

    matriz = construir_matriz_distancias(puntos)
    n = len(puntos)

    # Crear el modelo de ruteo de OR-Tools
    manager = pywrapcp.RoutingIndexManager(n, num_vehicles, depot_index)
    routing = pywrapcp.RoutingModel(manager)

    def distancia_callback(from_index: int, to_index: int) -> int:
        """Callback que OR-Tools invoca para obtener el costo de cada arista."""
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return matriz[from_node][to_node]

    transit_callback_index = routing.RegisterTransitCallback(distancia_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    # Parámetros de búsqueda: estrategia PATH_CHEAPEST_ARC + metaheurística GUIDED_LOCAL_SEARCH
    search_params = pywrapcp.DefaultRoutingSearchParameters()
    search_params.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    )
    search_params.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    )
    search_params.time_limit.FromSeconds(10)

    solution = routing.SolveWithParameters(search_params)

    if not solution:
        # Fallback: orden original si el solver no encuentra solución
        orden_indices = list(range(n))
    else:
        orden_indices = []
        index = routing.Start(0)
        while not routing.IsEnd(index):
            orden_indices.append(manager.IndexToNode(index))
            index = solution.Value(routing.NextVar(index))
        # Retorno al depósito
        orden_indices.append(manager.IndexToNode(index))

    dist_total = distancia_ruta(puntos, orden_indices)
    coordenadas = [(puntos[i]["latitud"], puntos[i]["longitud"]) for i in orden_indices]
    orden_ids = [puntos[i].get("id", i) for i in orden_indices]

    return {
        "orden_indices": orden_indices,
        "orden_ids": orden_ids,
        "distancia_total_m": round(dist_total, 2),
        "tiempo_estimado_min": tiempo_estimado_min(dist_total),
        "coordenadas": coordenadas,
        "puntos_cubiertos": n - 1 if n > 1 else n,  # excluye retorno al depósito
    }


def compare_routes(
    puntos: list[dict[str, Any]],
    orden_manual: list[int],
    depot_index: int = 0,
) -> dict[str, Any]:
    """
    Compara una ruta manual (orden ingresado por el usuario) contra la optimizada.

    Parámetros:
        puntos: lista de puntos con coordenadas.
        orden_manual: lista de índices en el orden que sigue actualmente el recolector.
        depot_index: índice del depósito.

    Retorna métricas de comparación para el endpoint /api/comparar.
    """
    # Asegurar que la ruta manual inicia y termina en el depósito
    if orden_manual[0] != depot_index:
        orden_manual = [depot_index] + orden_manual
    if orden_manual[-1] != depot_index:
        orden_manual = orden_manual + [depot_index]

    optimizada = optimize_route(puntos, depot_index=depot_index)

    dist_manual = distancia_ruta(puntos, orden_manual)
    dist_opt = optimizada["distancia_total_m"]

    ahorro_pct = 0.0
    if dist_manual > 0:
        ahorro_pct = round(((dist_manual - dist_opt) / dist_manual) * 100, 2)

    tiempo_manual = tiempo_estimado_min(dist_manual)

    return {
        "ruta_manual": {
            "orden_indices": orden_manual,
            "distancia_total_m": round(dist_manual, 2),
            "tiempo_estimado_min": tiempo_manual,
        },
        "ruta_optimizada": optimizada,
        "comparacion": {
            "diferencia_distancia_m": round(dist_manual - dist_opt, 2),
            "ahorro_distancia_pct": ahorro_pct,
            "diferencia_tiempo_min": round(tiempo_manual - optimizada["tiempo_estimado_min"], 2),
        },
    }
