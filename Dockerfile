# One container serves the whole site: the API and the built frontend, on one address.
FROM node:24-slim AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    BRIEFREADY_ENVIRONMENT=production \
    BRIEFREADY_STATIC_DIR=/srv/static \
    BRIEFREADY_TRUSTED_PROXIES=*
WORKDIR /srv
COPY backend/ ./backend/
RUN pip install --constraint backend/constraints.txt ./backend && rm -rf backend
COPY --from=frontend /frontend/dist ./static
RUN useradd --system briefready
USER briefready
EXPOSE 8000
# Reviews live in memory, so there must be exactly one worker.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --no-server-header"]
