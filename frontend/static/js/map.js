/**
 * Lógica del mapa interactivo con Leaflet.js
 *
 * Responsabilidades:
 *   1. Inicializar el mapa centrado en Riohacha.
 *   2. Consumir la API REST del backend (GET /api/puntos, POST /api/optimizar).
 *   3. Dibujar marcadores de puntos y la polilínea de la ruta optimizada.
 *
 * RF4: la ruta se dibuja con color distinto (azul) para diferenciarla de los puntos.
 * En versiones futuras con múltiples vehículos, cada ruta tendrá un color diferente.
 */

// Centro de Riohacha, La Guajira (mismo valor que backend/config.py)
const RIOHACHA = { lat: 11.5444, lon: -72.9072 };
const API_BASE = "";  // Mismo origen (Flask sirve frontend y API)

// Referencias a capas del mapa (para limpiar/redibujar)
let map;
let markersLayer;
let routeLayer;
let puntosActuales = [];

// ---------------------------------------------------------------------------
// Inicialización
// ---------------------------------------------------------------------------

document.addEventListener("DOMContentLoaded", () => {
    initMap();
    cargarPuntos();

    document.getElementById("btn-optimizar").addEventListener("click", optimizarRuta);
});

function initMap() {
    // Crear mapa con tiles de OpenStreetMap (gratuitos, sin API key)
    map = L.map("map").setView([RIOHACHA.lat, RIOHACHA.lon], 14);

    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: '&copy; <a href="https://openstreetmap.org">OpenStreetMap</a>',
        maxZoom: 19,
    }).addTo(map);

    markersLayer = L.layerGroup().addTo(map);
    routeLayer = L.layerGroup().addTo(map);
}

// ---------------------------------------------------------------------------
// Carga de puntos desde el backend
// ---------------------------------------------------------------------------

async function cargarPuntos() {
    const contador = document.getElementById("contador-puntos");

    try {
        const res = await fetch(`${API_BASE}/api/puntos`);
        const data = await res.json();

        if (!res.ok) {
            // Si la BD no está disponible, usar puntos de demostración embebidos
            console.warn("BD no disponible, usando puntos demo:", data.error);
            puntosActuales = PUNTOS_DEMO;
            contador.textContent = `${puntosActuales.length} puntos (modo demo)`;
        } else {
            puntosActuales = data.puntos;
            contador.textContent = `${puntosActuales.length} puntos registrados`;
        }

        dibujarPuntos(puntosActuales);
    } catch (err) {
        contador.textContent = "Error de conexión — usando demo";
        puntosActuales = PUNTOS_DEMO;
        dibujarPuntos(puntosActuales);
    }
}

// ---------------------------------------------------------------------------
// Dibujo de marcadores
// ---------------------------------------------------------------------------

function dibujarPuntos(puntos) {
    markersLayer.clearLayers();

    puntos.forEach((p, index) => {
        const esDeposito = index === 0;
        const icon = L.divIcon({
            className: esDeposito ? "marker-depot" : "marker-punto",
            html: `<div class="marker-label">${index + 1}</div>`,
            iconSize: [28, 28],
            iconAnchor: [14, 14],
        });

        const marker = L.marker([p.latitud, p.longitud], { icon })
            .bindPopup(`<b>${p.nombre || "Punto " + (index + 1)}</b><br>${p.direccion || ""}`);

        markersLayer.addLayer(marker);
    });

    if (puntos.length > 0) {
        const bounds = L.latLngBounds(puntos.map(p => [p.latitud, p.longitud]));
        map.fitBounds(bounds, { padding: [40, 40] });
    }
}

// ---------------------------------------------------------------------------
// Optimización de ruta
// ---------------------------------------------------------------------------

async function optimizarRuta() {
    if (puntosActuales.length < 2) {
        alert("Se necesitan al menos 2 puntos para calcular una ruta.");
        return;
    }

    const btn = document.getElementById("btn-optimizar");
    btn.disabled = true;
    btn.textContent = "Calculando...";

    try {
        const body = {
            puntos: puntosActuales.map(p => ({
                id: p.id,
                nombre: p.nombre,
                latitud: p.latitud,
                longitud: p.longitud,
            })),
            depot_index: 0,
            num_vehicles: 1,
        };

        const res = await fetch(`${API_BASE}/api/optimizar`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
        });

        const resultado = await res.json();
        if (!res.ok) throw new Error(resultado.error || "Error al optimizar");

        dibujarRuta(resultado);
        mostrarMetricas(resultado);
    } catch (err) {
        alert("Error: " + err.message);
    } finally {
        btn.disabled = false;
        btn.textContent = "Calcular ruta óptima";
    }
}

function dibujarRuta(resultado) {
    routeLayer.clearLayers();

    // Polilínea de la ruta optimizada (coordenadas en orden de visita)
    const latlngs = resultado.coordenadas.map(c => [c[0], c[1]]);

    const polyline = L.polyline(latlngs, {
        color: "#2563eb",
        weight: 4,
        opacity: 0.85,
        dashArray: null,
    }).bindPopup("Ruta optimizada (OR-Tools VRP)");

    routeLayer.addLayer(polyline);

    // Flechas de dirección usando círculos numerados en el orden de visita
    resultado.puntos.forEach((p, i) => {
        if (i === 0) return;  // depósito ya marcado
        L.circleMarker([p.latitud, p.longitud], {
            radius: 6,
            color: "#2563eb",
            fillColor: "#fff",
            fillOpacity: 1,
            weight: 2,
        }).bindTooltip(`Parada ${i}`, { permanent: false }).addTo(routeLayer);
    });
}

function mostrarMetricas(resultado) {
    document.getElementById("metricas").classList.remove("hidden");
    document.getElementById("metrica-distancia").textContent =
        `${(resultado.distancia_total_m / 1000).toFixed(2)} km`;
    document.getElementById("metrica-tiempo").textContent =
        `${resultado.tiempo_estimado_min} min`;
    document.getElementById("metrica-puntos").textContent =
        resultado.puntos_cubiertos;
}

// ---------------------------------------------------------------------------
// Puntos de demostración (cuando PostgreSQL no está disponible)
// Permite probar el mapa y el optimizador sin configurar la BD.
// ---------------------------------------------------------------------------

const PUNTOS_DEMO = [
    { id: 1, nombre: "Depósito Municipal", latitud: 11.5444, longitud: -72.9072, direccion: "Zona industrial" },
    { id: 2, nombre: "Plaza de la Paz", latitud: 11.5468, longitud: -72.9051, direccion: "Centro" },
    { id: 3, nombre: "Mercado Nuevo", latitud: 11.5431, longitud: -72.9035, direccion: "Carrera 10" },
    { id: 4, nombre: "Barrio El Centro", latitud: 11.5482, longitud: -72.9098, direccion: "Calle 12" },
    { id: 5, nombre: "Colegio San José", latitud: 11.5410, longitud: -72.9115, direccion: "Los Olivos" },
    { id: 6, nombre: "Hospital Nivel I", latitud: 11.5501, longitud: -72.9020, direccion: "Circunvalar" },
    { id: 7, nombre: "Terminal de Transporte", latitud: 11.5385, longitud: -72.9060, direccion: "Entrada sur" },
];
