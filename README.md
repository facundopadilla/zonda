# Zonda

![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.111%2B-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18.3-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.6-3178C6?logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-5.4-646CFF?logo=vite&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-WAL-07405E?logo=sqlite&logoColor=white)
![PWA](https://img.shields.io/badge/PWA-ready-5A0FC8?logo=pwa&logoColor=white)

Zonda es una app web para que cualquier vecino de Salta reporte en segundos un incendio o un
peligro durante un evento de viento Zonda, con un mapa en vivo que combina reportes ciudadanos y
focos de calor satelitales de NASA FIRMS. Pensada para levantarse rápido, sin infraestructura
pesada, en un único VPS chico.

**"Reportá. Alertá. Ayudá."**

## Qué hace

- Reporte anónimo con foto, severidad y ubicación (GPS o mapa) en 14 categorías.
- Mapa en vivo filtrable por categoría, antigüedad y estado, con confirmación comunitaria (3 votos
  resuelve un reporte).
- Focos satelitales NASA FIRMS superpuestos al mapa.
- POIs de bomberos, policía y veterinarias.
- Historial de incendios (línea de tiempo pública de altas/bajas de focos y reportes).
- Notificaciones push (Web Push / VAPID) y PWA instalable, optimizada para conexiones lentas.
- Panel admin con login JWT, edición/borrado y exportación a CSV.

## Stack

| Capa | Tecnología |
|------|------------|
| Backend | FastAPI, SQLAlchemy, SQLite (WAL), uvicorn |
| Frontend | React, Vite, TypeScript, Tailwind, Leaflet, PWA |
| Auth admin | JWT (HS256) + bcrypt |
| Notificaciones | Web Push vía `pywebpush` (VAPID) |
| Infra | VPS único, nginx + systemd |

## Levantar en local

### Backend

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp env.example.txt .env   # completar ZONDA_SECRET_KEY, ZONDA_ADMIN_USERNAME, ZONDA_ADMIN_PASSWORD
uvicorn app.main:app --reload --port 8000
```

Detalle completo de setup, variables de entorno y tests: [`backend/README.md`](backend/README.md).

### Frontend

```bash
cd frontend
npm install
npm run dev   # http://localhost:5173, con proxy /api -> http://localhost:8000
```

### Tests

```bash
cd backend && pytest
cd frontend && npm test
```

## Deploy

Un único VPS (Ubuntu 22.04+) con nginx sirviendo el frontend compilado y haciendo de proxy a
uvicorn (systemd, 2 workers), SQLite como única base de datos.

```bash
VPS_HOST=<ip-o-dominio> VPS_USER=deploy ./deploy/deploy.sh
```

El script es idempotente. Configuración de nginx/systemd/backups en [`deploy/`](deploy/).

## Documentación

- [`PRODUCT.md`](PRODUCT.md) — a quién sirve y por qué, principios de producto.
- [`DESIGN.md`](DESIGN.md) — sistema visual (temas, tipografía, layout, motion).
- [`backend/README.md`](backend/README.md) — setup, variables de entorno y tests del backend.
