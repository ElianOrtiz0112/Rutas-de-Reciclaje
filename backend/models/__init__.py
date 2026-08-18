"""Paquete de acceso a datos (PostgreSQL + PostGIS)."""

from .database import get_connection, init_db

__all__ = ["get_connection", "init_db"]
