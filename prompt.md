# Prompt: Zonda – Plataforma Colaborativa de Alertas Ciudadanas para la Provincia de Salta

Actuá como un **Staff Software Engineer**, **Product Designer UX/UI**, **Arquitecto de Software** y **Especialista en GIS (Mapas)**. Diseñá y desarrollá una aplicación web moderna, extremadamente rápida y optimizada llamada **Zonda**, cuyo objetivo es que cualquier ciudadano de la provincia de Salta pueda reportar en segundos focos de incendio ocasionados por el viento Zonda u otras emergencias urbanas.

La prioridad absoluta es:

- velocidad
- simplicidad
- bajo consumo de recursos
- excelente experiencia móvil
- escalabilidad futura

No generes un MVP improvisado. Diseñá una aplicación con arquitectura limpia, mantenible y preparada para crecer.

---

# Objetivo

Crear una plataforma colaborativa donde cualquier persona pueda:

- reportar incendios
- reportar postes caídos
- reportar árboles caídos
- reportar cables con tensión
- reportar humo
- reportar cortes de ruta
- reportar accidentes
- reportar cortes de energía
- reportar cualquier situación de emergencia causada por fenómenos climáticos.

Todo debe visualizarse en un mapa en tiempo real.

La aplicación se llamará:

# 🌬️ Zonda

**Slogan:**  
> Reportá. Alertá. Ayudá.

---

# Público objetivo

Toda la población de la provincia de Salta.

Debe funcionar especialmente bien para:

- Celulares Android
- iPhone
- Conexiones lentas
- Usuarios poco tecnológicos

Debe poder usarse literalmente en menos de 10 segundos.

---

# Stack tecnológico

## Frontend

- React
- Vite
- TypeScript
- TailwindCSS
- React Query
- React Router
- Leaflet
- OpenStreetMap
- PWA

## Backend

- Python
- FastAPI
- SQLAlchemy
- SQLite3
- Uvicorn

## Base de datos

SQLite3

No usar PostgreSQL, Redis, Kafka ni RabbitMQ.

Debe ejecutarse correctamente en un VPS de:

- 2 vCPU
- 4 GB RAM

---

# Principios

- Mobile First
- Performance extrema
- Arquitectura limpia
- Bajo consumo de CPU y memoria
- Mínimas dependencias
- Código mantenible

---

# Diseño

Inspiración:

- Google Maps
- Waze
- Apple Maps

Características:

- Modo claro
- Modo oscuro
- Glassmorphism sutil
- Animaciones suaves
- Botones grandes
- UX intuitiva

---

# Pantalla principal

Al ingresar:

- Mostrar directamente el mapa.
- Solicitar permiso de ubicación.
- Centrar automáticamente si el usuario acepta.
- Si no acepta, mostrar la provincia de Salta completa.
- Mostrar reportes existentes.
- Botón flotante para crear un reporte.

---

# Mapa

- Leaflet
- OpenStreetMap
- Zoom
- Arrastrar
- Buscar dirección
- Tocar o mantener presionado para crear un reporte

---

# Reportes

Categorías:

- 🔥 Incendio
- 🌲 Incendio forestal
- 🏠 Incendio urbano
- 💨 Humo
- ⚡ Poste caído
- 🌳 Árbol caído
- 🔌 Cable con tensión
- 🚧 Corte de calle
- 🛣 Corte de ruta
- 🚗 Accidente
- 🔦 Corte de energía
- 🐄 Animal suelto
- ❗ Otro

Cada categoría con color e ícono propio.

---

# Flujo de creación

Formulario rápido con:

- Categoría
- Descripción
- Foto (opcional)
- Gravedad
- Dirección
- Latitud
- Longitud

Gravedad:

- Bajo
- Medio
- Alto
- Crítico

---

# Datos almacenados

- Fecha
- Hora
- Coordenadas
- Dirección
- Estado
- Hash de IP
- Confirmaciones
- Votos de resolución

---

# Estados

- Pendiente
- Verificado
- Resuelto
- Descartado

---

# Colaboración

Botones:

- Yo también lo veo
- Ya fue resuelto

---

# Actualización

Polling inteligente cada 20 segundos.

---

# Filtros

- Categoría
- Última hora
- Últimas 24 horas
- Todos

---

# Compartir

Cada reporte tendrá URL pública.

---

# Panel administrativo

`/admin`

Funciones:

- Login
- Buscar
- Editar
- Eliminar
- Cambiar estado
- Exportar CSV

---

# API REST

- GET /reports
- POST /reports
- GET /reports/{id}
- PUT /reports/{id}
- DELETE /reports/{id}
- POST /reports/{id}/confirm
- POST /reports/{id}/resolve
- GET /stats
- GET /categories
- GET /health

---

# Modelo SQLite

## reports

- id
- category
- description
- severity
- latitude
- longitude
- address
- photo
- status
- confirmations
- resolved_votes
- created_at
- updated_at

## categories

- id
- name
- icon
- color

## admin

- id
- username
- password_hash

---

# Seguridad

- Rate limiting
- Validación
- Sanitización
- bcrypt o Argon2
- Límite de imágenes
- Security headers

---

# PWA

- Service Worker
- Manifest
- Instalación Android/iPhone
- Push Notifications
- Funcionamiento offline
- Sincronización automática

---

# Notificaciones

Permitir alertas por:

- Incendios cercanos
- Postes caídos
- Cortes
- Viento Zonda

Filtros:

- Radio
- Ciudad
- Categoría

---

# Optimización

- Lazy Loading
- Code Splitting
- Brotli/Gzip
- Cache HTTP
- ETags
- Imágenes comprimidas
- Lighthouse 100

---

# Extras

- Anti-spam por proximidad
- Clustering de marcadores
- Reverse Geocoding
- Deep Links
- SEO
- Logs estructurados
- Backups automáticos
- Variables de entorno
- Tests unitarios
- README completo
- Despliegue con Nginx + systemd

---

# Escalabilidad futura

Preparar arquitectura para:

- Login Google
- Login Apple
- IA para detectar incendios
- Mapas de calor
- Integración con Bomberos
- Defensa Civil
- Policía
- Datos meteorológicos
- Geofencing
- API pública
- Analítica avanzada

---

# Resultado esperado

Construir una aplicación lista para producción, moderna, rápida, escalable y optimizada para ejecutarse eficientemente en un VPS con **2 vCPU y 4 GB de RAM**, enfocada en brindar a la comunidad de Salta una herramienta confiable para reportar y visualizar emergencias en tiempo real.
