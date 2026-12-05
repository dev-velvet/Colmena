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

## Despliegue en la nube: Render (API) + Vercel (Frontend)

### 1. API en Render
1. Crea un **Web Service** en Render conectado a tu repositorio (`https://github.com/dev-velvet/Colmena`).
2. Configura:
   - **Root Directory:** `proyectos/parcero-tutorias`
   - **Runtime:** `Python 3`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path:** `/salud`
3. Agrega las variables de entorno en **Environment**:
   - `APP_VERSION` = `1.0.0`
   - `SEED_DEMO` = `true`
   - `DIAS_ALERTA_SIN_SESION` = `15`
   - `DATABASE_URL` = tu cadena de PostgreSQL (de Render Postgres o Supabase Session Pooler; si se omite usa SQLite local efímero)
   - `CORS_ORIGIN` = `*` (luego reemplázalo por la URL exacta de Vercel)

### 2. Frontend en Vercel

Antes: la API de Render ya debe responder en `https://TU-API.onrender.com/salud`.

1. En Vercel: **Add New → Project** e importa el repositorio `dev-velvet/Colmena`.
2. En **Configure Project**:
   - **Root Directory:** `proyectos/parcero-tutorias/web` (botón **Edit**).
   - **Framework Preset:** `Other`.
   - **Build Command** y **Output Directory:** déjalos como vienen. Vercel los toma de `web/vercel.json` (`node build.js` → `dist`).
3. En **Environment Variables** agrega, para Production y Preview:
   - `API_URL` = `https://TU-API.onrender.com` (sin `/` al final).
4. Pulsa **Deploy**. Vercel publica `main` como producción y cada rama o PR como preview.
5. En Render, cambia `CORS_ORIGIN` por la URL de Vercel (por ejemplo `https://colmena-tutorias.vercel.app`). Acepta varias separadas por coma. Las previews tienen otra URL: si las van a usar, agrégalas o deja `*`.

**Cómo saber que quedó bien**

- `https://TU-WEB.vercel.app/config.js` muestra tu `API_URL`.
- En la cabecera, **API** y **Base de datos** salen en verde y el tablero carga datos.

`build.js` escribe `API_URL` en `dist/config.js` al construir. Si cambias la variable, haz **Redeploy**.

**Si algo falla**

| Síntoma | Causa | Arreglo |
|---|---|---|
| API y Base de datos en rojo; la consola dice CORS | `CORS_ORIGIN` no incluye la URL de Vercel | Agrégala en Render (se reinicia solo) |
| `config.js` trae `API_URL: ""` | Falta la variable o no se hizo Redeploy | Agrégala y haz Redeploy |
| La primera carga tarda cerca de un minuto | El plan gratis de Render se duerme sin tráfico | Espera y recarga |
| Un `.js` o `.css` da 404 | No está en la lista de `web/build.js` | Agrégalo (el CI lo detecta, ver [CI.md](CI.md)) |

## Pruebas automáticas

```bash
cd proyectos/parcero-tutorias
pytest -v
```

Para revisar todos los endpoints contra una API encendida (local o Render):

```bash
python scripts/revisar_endpoints.py                      # http://127.0.0.1:8080
python scripts/revisar_endpoints.py https://TU-API.onrender.com
```

Ojo: el script crea datos de prueba (una materia `ci-materia-…` con su estudiante, tutor y tutoría finalizada). Contra la base real, quedan guardados.

GitHub Actions corre todo esto en cada cambio de esta carpeta: pruebas, endpoints sobre PostgreSQL, imagen Docker y build de la web. Qué revisa cada job, los 26 chequeos y cómo actualizarlos: [CI.md](CI.md).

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
