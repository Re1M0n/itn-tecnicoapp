# ==============================================================
# ITN Tecnicoapp — imagen Docker
#
# Multi-stage:
#   1. node:build  → compila la interfaz web (web/dist)
#   2. runtime     → Python + FastAPI + código + dist compilado
#
# Motor de base de datos a elección (ver docker-compose.yml):
#   · SQLite (default)   → un archivo en el volumen /app/data
#   · PostgreSQL / MySQL → ITN_DB / DATABASE_URL apuntando al motor
# ==============================================================

# ---------- stage 1: build del frontend (React + Vite) ----------
FROM node:22-alpine AS build-web

WORKDIR /build
COPY web/package.json web/package-lock.json* ./
RUN npm install --no-audit --no-fund

COPY web/ ./
RUN npm run build

# ---------- stage 2: runtime Python ----------
FROM python:3.13-slim

# Zona horaria: la app usa fechas/horas locales (órdenes, tickets, recibos).
# Cambiala con la variable TZ si tu taller está en otra zona.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TZ=America/Argentina/Buenos_Aires \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends tzdata && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Dependencias Python (la CLI solo usa la stdlib; la web necesita estas)
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Código de la app
COPY main.py servidor.py database.py config.py kb.py model.py precios.py \
     reportes.py servicios.py seed.py app.py ui.py saas.py LICENSE ./

# Frontend ya compilado (stage 1)
COPY --from=build-web /build/dist ./web/dist

# Usuario no-root: la app es FOSS y se ejecuta en servidores ajenos.
RUN useradd --create-home --uid 1000 tecnico && \
    mkdir -p /app/data && \
    chown -R tecnico:tecnico /app

USER tecnico

# Exposición y arranque
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/auth', timeout=4)" || exit 1

ENTRYPOINT ["python", "main.py", "--web", "--host", "0.0.0.0", "--port", "8080"]
