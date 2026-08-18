"""
Configuración centralizada del backend.

Separamos la configuración del código de negocio para que en la sustentación
puedas explicar que el sistema sigue el patrón de separación de responsabilidades:
variables sensibles (contraseña DB) van en .env, no en el código fuente.
"""

import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Parámetros de conexión y comportamiento del servidor."""

    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = os.getenv("DB_PORT", "5432")
    DB_NAME = os.getenv("DB_NAME", "sig_reciclaje")
    DB_USER = os.getenv("DB_USER", "postgres")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "postgres")

    FLASK_PORT = int(os.getenv("FLASK_PORT", "5000"))
    FLASK_DEBUG = os.getenv("FLASK_DEBUG", "1") == "1"

    # Centro geográfico de Riohacha (La Guajira, Colombia)
    RIOHACHA_LAT = 11.5444
    RIOHACHA_LON = -72.9072

    @classmethod
    def database_url(cls) -> str:
        """Cadena de conexión para psycopg2."""
        return (
            f"host={cls.DB_HOST} port={cls.DB_PORT} dbname={cls.DB_NAME} "
            f"user={cls.DB_USER} password={cls.DB_PASSWORD}"
        )
