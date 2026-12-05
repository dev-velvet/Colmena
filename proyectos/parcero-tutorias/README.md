# 👑🐝 Colmena · Parcero - Tutorías (App Web de Materias)

**Tecnología:** Python 3.12 · FastAPI · Uvicorn · SQLite / PostgreSQL · HTML/CSS/JS · pruebas con `pytest` · puerto **8080**

## El negocio

Aplicación web y API de **Colmena** para gestionar tutorías académicas por **materias** y resolver la falta de acompañamiento estudiantil en comunidades de aprendizaje.

## Arrancarlo en local (sin Docker)

```bash
cd proyectos/parcero-tutorias
pip install -r requirements.txt pytest
uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
```

Abre `http://localhost:8080/` para usar la aplicación web o `http://localhost:8080/docs` para explorar la API OpenAPI.

Para cargar datos iniciales automáticamente al arrancar:

```bash
SEED_DEMO=true uvicorn app.main:app --port 8080
```

## Arrancarlo con Docker Compose (API + PostgreSQL)

```bash
cd proyectos/parcero-tutorias
cp .env.ejemplo .env
docker compose up -d --build
```

## Pruebas automáticas

```bash
cd proyectos/parcero-tutorias
pytest -v
```

## Endpoints principales

| Método y ruta | Propósito |
|---|---|
| `GET /` | Aplicación web de Parcero - Tutorías |
| `GET /salud` | Sonda de vida (liveness) |
| `GET /listo` | Sonda de disponibilidad con base de datos (readiness) |
| `POST /materias`, `GET /materias` | Catálogo de materias |
| `POST /estudiantes`, `GET /estudiantes` | Registro de estudiantes |
| `POST /tutores`, `GET /tutores` | Registro y disponibilidad de tutores por materia |
| `POST /tutorias`, `GET /tutorias`, `GET /tutorias/{id}` | Asignación y seguimiento de tutorías |
| `POST /tutorias/{id}/sesiones`, `GET /tutorias/{id}/sesiones` | Registro y consulta de sesiones |
| `PATCH /tutorias/{id}/finalizar` | Finaliza una tutoría y libera el cupo del tutor |
| `GET /colmena/alertas` | Alertas de falta de acompañamiento, atrasos o comprensión baja |
| `POST /colmena/demo` | Carga datos de ejemplo si la base está vacía |
