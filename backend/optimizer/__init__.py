"""Módulo de optimización de rutas (VRP con OR-Tools)."""

from .vrp_solver import optimize_route, compare_routes

__all__ = ["optimize_route", "compare_routes"]
