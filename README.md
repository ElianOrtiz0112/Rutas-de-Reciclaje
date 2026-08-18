# SIG — Optimización de Rutas de Reciclaje (Riohacha)

Sistema de información geográfica para optimizar rutas de recolección de residuos reciclables en Riohacha, La Guajira, Colombia.

**Enfoque académico:** ingeniería de software, modelado de grafos, optimización combinatoria (VRP) y SIG.

## Estructura del proyecto

```
sig-rutas-reciclaje-riohacha/
├── backend/
│   ├── app.py              # Servidor Flask (API REST)
│   ├── config.py           # Configuración (.env)
│   ├── models/
│   │   ├── database.py     # Acceso a PostgreSQL + PostGIS
│   │   └── schema.sql      # Script de creación de tablas
│   ├── optimizer/
│   │   └── vrp_solver.py   # Algoritmo VRP con OR-Tools
│   └── data/
│       └── sample_points.py # Puntos de ejemplo en Riohacha
├── frontend/
│   ├── index.html          # Mapa Leaflet
│   └── static/
│       ├── js/map.js       # Lógica del mapa y llamadas API
│       └── css/styles.css
├── docs/                   # Diagramas y notas del anteproyecto
├── requirements.txt
└── .env.example
```

## Requisitos

- Python 3.10+
- PostgreSQL 14+ con extensión [PostGIS](https://postgis.net/)
- (Opcional) Git

## Instalación

### 1. Clonar / entrar al proyecto

```bash
cd Projects/sig-rutas-reciclaje-riohacha
python -m venv .venv

# Windows
.venv\Scripts\activate

# Linux/macOS
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configurar base de datos

```bash
# Crear base de datos
createdb sig_reciclaje

# Habilitar PostGIS y crear tablas
psql -d sig_reciclaje -f backend/models/schema.sql
```

### 3. Variables de entorno

```bash
copy .env.example .env   # Windows
# cp .env.example .env   # Linux/macOS
```

Editar `.env` con tu usuario y contraseña de PostgreSQL.

### 4. Cargar datos de ejemplo (opcional)

```bash
python -m backend.data.sample_points
```

### 5. Ejecutar el servidor

```bash
python backend/app.py
```

Abrir en el navegador: **http://localhost:5000**

> **Modo demo:** si PostgreSQL no está configurado, el mapa usa 7 puntos embebidos y el optimizador funciona igual vía `/api/optimizar`.

## API REST

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/api/puntos` | Listar puntos de recolección |
| POST | `/api/puntos` | Registrar un punto |
| POST | `/api/optimizar` | Calcular ruta óptima (VRP) |
| POST | `/api/comparar` | Comparar ruta manual vs optimizada |

### Ejemplo: optimizar ruta

```bash
curl -X POST http://localhost:5000/api/optimizar \
  -H "Content-Type: application/json" \
  -d "{\"puntos\": [{\"latitud\": 11.5444, \"longitud\": -72.9072}, {\"latitud\": 11.5468, \"longitud\": -72.9051}]}"
```

## Decisiones de diseño (para la sustentación)

1. **Grafo:** cada punto de recolección es un nodo; las aristas son distancias Haversine entre pares de coordenadas.
2. **Algoritmo:** OR-Tools `RoutingModel` con 1 vehículo (TSP con depósito). Metaheurística GUIDED_LOCAL_SEARCH.
3. **Distancias:** Haversine (línea recta). Futuro: integrar OSRM para distancias por calles.
4. **PostGIS:** almacena geometrías POINT y LINESTRING en SRID 4326 (WGS84, compatible con GPS/Leaflet).
5. **Arquitectura en capas:** `app.py` (HTTP) → `optimizer/` (negocio) → `models/` (persistencia).

## Próximos pasos sugeridos

- [ ] CVRP con múltiples vehículos y restricciones de capacidad
- [ ] Distancias por red vial (OSRM / OpenRouteService)
- [ ] Autenticación y roles de usuario
- [ ] Exportar rutas a GPX/KML

## Licencia

Proyecto académico — Universidad (práctica de grado).
