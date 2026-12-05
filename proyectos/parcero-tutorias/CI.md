# Integración continua de Parcero - Tutorías

Workflow: [`.github/workflows/parcero-tutorias.yml`](../../.github/workflows/parcero-tutorias.yml)
Script de endpoints: [`scripts/revisar_endpoints.py`](scripts/revisar_endpoints.py)

En cada cambio, GitHub Actions revisa lo mismo que después se despliega: la API (Render + Supabase), la imagen Docker (Compose) y la web (Vercel). Si algo falla, el check queda en rojo antes de llegar a `main`.

## Cuándo corre

- En **push** a cualquier rama y en **pull request**, solo si cambia algo en `proyectos/parcero-tutorias/**` o el propio workflow.
- A mano desde **Actions → Parcero · pruebas, endpoints y web → Run workflow**.
- Si llega un push nuevo a la misma rama, la ejecución anterior se cancela.
- Permisos de solo lectura (`contents: read`). No usa secretos y **no despliega nada**: Render y Vercel siguen desplegando por su cuenta.

## Qué revisa

```
pruebas ──┬── endpoints (PostgreSQL)
          └── imagen (Docker)
web (en paralelo)
```

| Job | Qué hace | Equivale a | Tiempo |
|---|---|---|---|
| **Pruebas de la API** | `pytest` sobre `tests/` | las pruebas de siempre | ~15 s |
| **Endpoints sobre PostgreSQL** | levanta un PostgreSQL 16 en el runner, enciende la API con `uvicorn` y corre el script de endpoints | Render + Supabase | ~25 s |
| **Imagen Docker** | `docker build` del `Dockerfile`, enciende el contenedor (SQLite) y corre el mismo script | Docker Compose | ~20 s |
| **Build de la web** | revisa la sintaxis de los `.js`, corre `build.js` como Vercel, comprueba que `dist/` trae cada archivo que pide `index.html` y que `config.js` toma `API_URL` | Vercel | ~5 s |

Los jobs de endpoints e imagen solo arrancan si pasan las pruebas.

La clave de PostgreSQL del workflow (`colmena-ci`) es de prueba: la base existe solo dentro del runner y se borra al terminar.

## Los 26 chequeos de endpoints

`scripts/revisar_endpoints.py` usa solo la librería estándar de Python y sale con código 1 si algo falla.

| Grupo | Petición | Respuesta esperada |
|---|---|---|
| Operación | `GET /salud` | 200, `empresa = Colmena` |
| | `GET /listo` | 200 |
| Web servida por la API | `GET /` | 200, contiene «Colmena · Parcero - Tutorías» |
| | `GET /styles.css`, `/app.js`, `/config.js` | 200 |
| Catálogos | `GET /materias`, `/estudiantes`, `/tutores`, `/tutorias`, `/colmena/alertas` | 200 con campo `total` |
| Materias | `POST /materias` nueva | 201 |
| | `POST /materias` repetida | 409 |
| | `POST /materias` vacía | 400 |
| Estudiantes y tutores | `POST /estudiantes` | 201 |
| | `POST /tutores` con la materia nueva | 201 |
| | `POST /tutores` con materia inexistente | 422 |
| Tutoría completa | `POST /tutorias` | 201 |
| | `GET /tutorias/{id}` | 200 |
| | `POST /tutorias/{id}/sesiones` | 201 |
| | `POST /tutorias/{id}/sesiones` sin compromiso | 422 |
| | `GET /tutorias/{id}/sesiones` | 200 |
| | `PATCH /tutorias/{id}/finalizar` | 200, estado `finalizada` |
| | `PATCH /tutorias/{id}/finalizar` otra vez | 409 |
| | `GET /tutorias/no-existe` | 404 |
| Demo | `POST /colmena/demo` | 200 |

Los datos nuevos llevan un sufijo con la hora (`ci-materia-<hora>`), así que el script puede correr muchas veces sobre la misma base.

## Correrlo en local

Con la API encendida en otra terminal (ver «Arrancarlo en local» en el [README](README.md)):

```bash
cd proyectos/parcero-tutorias
pytest -q
python scripts/revisar_endpoints.py                      # http://127.0.0.1:8080
python scripts/revisar_endpoints.py https://TU-API.onrender.com
```

Ojo: contra la base real, los datos de prueba (`ci-materia-…` con su estudiante, tutor y tutoría finalizada) quedan guardados.

Build de la web igual que en el workflow:

```bash
cd proyectos/parcero-tutorias/web
API_URL=http://localhost:8080 node build.js
```

## Cómo actualizar las pruebas

| Si el equipo… | Hay que… |
|---|---|
| agrega o cambia un endpoint | sumar o ajustar una línea `revisar("MÉTODO", "/ruta", código_esperado, cuerpo)` en `scripts/revisar_endpoints.py`, y su prueba en `tests/test_app.py` |
| cambia un código de respuesta (por ejemplo 400 → 422) | cambiar el número esperado en la línea del script |
| agrega un archivo a la web (`.js`, `.css`, imagen) | sumarlo a la lista de `web/build.js`; si se olvida, el job **Build de la web** falla y dice qué archivo falta |
| cambia el título de la página | actualizar el texto que buscan `tests/test_app.py` y el script en `GET /` |
| sube la versión de Python o Node | cambiar `python-version` o `node-version` en el workflow (hoy 3.12 y 22, igual que el `Dockerfile`) |

## Si un job queda en rojo

1. Abre la ejecución en **Actions** y entra al job en rojo.
2. **Pruebas**: el paso `pytest` muestra la prueba y la línea que falló.
3. **Endpoints / Imagen**: el paso «Revisar endpoints» lista cada chequeo con `[ok ]` o `[FALLA]` y, al final, el código y el mensaje de la API. El paso «Log de la API» (o «Log del contenedor») muestra el error del servidor.
4. **Web**: la anotación apunta a `build.js` y nombra el archivo que falta en `dist/`.

## Nota sobre los workflows del curso

El workflow del curso **Clase 6 · Kubernetes** también se dispara con cambios en `proyectos/**`, así que corre en cada push de este proyecto y tarda unos 11 minutos. No es parte de esta revisión y no se modificó.
