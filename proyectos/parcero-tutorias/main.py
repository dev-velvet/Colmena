"""
Colmena · Parcero - Tutorías (App de Materias)
API REST y aplicación web para tutorías académicas por materias.

Configuración por variables de entorno:
  APP_VERSION             Versión reportada en /salud y /listo (por defecto "1.0.0")
  PORT                    Puerto HTTP (por defecto 8080)
  DB_HOST / DATABASE_URL  Si se definen, usa PostgreSQL; de lo contrario SQLite
  DATA_DIR                Carpeta para SQLite local (por defecto ./datos-locales)
  DIAS_ALERTA_SIN_SESION  Días sin sesión para alertar desatención (por defecto 15)
  SEED_DEMO               Si es "true", carga datos iniciales si la BD está vacía
  CORS_ORIGIN             Origen permitido para CORS (por defecto "*")
"""

from __future__ import annotations

import json
import logging
import os
import sys
import uuid
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import Body, FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

RUTA_BASE = Path(__file__).resolve().parent.parent
if str(RUTA_BASE) not in sys.path:
    sys.path.insert(0, str(RUTA_BASE))


def _cargar_env_si_existe() -> None:
    """Carga variables desde .env en ejecución local sin sobrescribir variables reales del sistema."""
    if "PYTEST_CURRENT_TEST" in os.environ:
        return
    archivo_env = RUTA_BASE / ".env"
    if not archivo_env.is_file():
        return
    for linea in archivo_env.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        clave = clave.strip()
        valor = valor.strip().strip('"').strip("'")
        if clave:
            os.environ.setdefault(clave, valor)


_cargar_env_si_existe()

from db import (
    abrir_conexion,
    ahora_iso,
    cargar_datos_demo,
    inicializar_esquema,
    motor,
    sql,
)

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("parcero-tutorias")

VERSION = os.getenv("APP_VERSION", "1.0.0")
DIAS_ALERTA_SIN_SESION = int(os.getenv("DIAS_ALERTA_SIN_SESION", "15"))
NIVELES_COMPRENSION = {"bajo", "medio", "alto"}

RUTA_WEB = RUTA_BASE / "web"


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Inicializa el esquema de base de datos al arrancar la aplicación."""
    try:
        inicializar_esquema()
        if os.getenv("SEED_DEMO", "").lower() == "true":
            cargar_datos_demo()
        log.info("Base de datos inicializada con motor: %s", motor())
    except Exception as exc:  # noqa: BLE001 - /listo reportará indisponibilidad si la BD aún no inicia
        log.warning("No se pudo inicializar esquema (%s): %s", motor(), exc)
    yield


app = FastAPI(
    title="Colmena · Parcero - Tutorías",
    description="API para tutorías académicas por materias en comunidades de aprendizaje.",
    version=VERSION,
    lifespan=lifespan,
)

cors_origin = os.getenv("CORS_ORIGIN", "*")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in cors_origin.split(",") if o.strip()] or ["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

if RUTA_WEB.exists():
    app.mount("/static", StaticFiles(directory=str(RUTA_WEB)), name="static")


def respuesta_error(mensaje: str, estado_http: int, **extra):
    """Construye una respuesta JSON uniforme de error."""
    cuerpo = {"error": mensaje, **extra}
    return JSONResponse(status_code=estado_http, content=cuerpo)


def normalizar_codigo(texto: str) -> str:
    """Normaliza códigos de materia a minúsculas y guiones simples."""
    return texto.strip().lower().replace(" ", "-")


def leer_tutor_con_carga(con, fila) -> dict:
    """Convierte una fila de tutores en diccionario enriquecido con cupos disponibles."""
    tid, nombre, materias_json, cupo_maximo, estado, creado_en = fila
    materias = json.loads(materias_json)
    activas = con.execute(
        sql("SELECT COUNT(*) FROM tutorias WHERE tutor_id = ? AND estado = 'activa'"),
        (tid,),
    ).fetchone()[0]
    return {
        "id": tid,
        "nombre": nombre,
        "materias": materias,
        "cupo_maximo": cupo_maximo,
        "tutorias_activas": activas,
        "cupos_disponibles": max(0, cupo_maximo - activas),
        "estado": estado,
        "creado_en": creado_en,
    }


def leer_tutoria_enriquecida(con, fila) -> dict:
    """Construye el objeto completo de una tutoría con nombres legibles y sesiones."""
    tid, est_id, tut_id, mat_cod, objetivo, estado, creado_en, finalizado_en = fila
    est = con.execute(
        sql("SELECT nombre, comunidad FROM estudiantes WHERE id = ?"), (est_id,)
    ).fetchone()
    tut = con.execute(sql("SELECT nombre FROM tutores WHERE id = ?"), (tut_id,)).fetchone()
    mat = con.execute(sql("SELECT nombre FROM materias WHERE codigo = ?"), (mat_cod,)).fetchone()
    resumen = con.execute(
        sql("SELECT COUNT(*), MAX(fecha) FROM sesiones WHERE tutoria_id = ?"),
        (tid,),
    ).fetchone()
    ultima_comp = con.execute(
        sql("SELECT comprension FROM sesiones WHERE tutoria_id = ? ORDER BY fecha DESC, creado_en DESC LIMIT 1"),
        (tid,),
    ).fetchone()

    return {
        "id": tid,
        "estudiante_id": est_id,
        "estudiante_nombre": est[0] if est else est_id,
        "estudiante_comunidad": est[1] if est else "",
        "tutor_id": tut_id,
        "tutor_nombre": tut[0] if tut else tut_id,
        "materia_codigo": mat_cod,
        "materia_nombre": mat[0] if mat else mat_cod,
        "objetivo": objetivo,
        "estado": estado,
        "total_sesiones": resumen[0],
        "ultima_sesion": resumen[1],
        "ultima_comprension": ultima_comp[0] if ultima_comp else None,
        "creado_en": creado_en,
        "finalizado_en": finalizado_en,
    }


# ------------------------------------------------------------------ App Web
@app.get("/", include_in_schema=False)
def inicio_web():
    """Sirve la aplicación web principal de Colmena · Parcero - Tutorías."""
    indice = RUTA_WEB / "index.html"
    if not indice.exists():
        return JSONResponse({"mensaje": "Parcero - Tutorías API activa. Visita /docs"})
    return FileResponse(str(indice))


@app.get("/styles.css", include_in_schema=False)
def estilos_web():
    """Sirve la hoja de estilos de la app web."""
    return FileResponse(str(RUTA_WEB / "styles.css"), media_type="text/css")


@app.get("/app.js", include_in_schema=False)
def script_web():
    """Sirve el JavaScript principal de la app web."""
    return FileResponse(str(RUTA_WEB / "app.js"), media_type="application/javascript")


@app.get("/config.js", include_in_schema=False)
def config_web():
    """Sirve la configuración por defecto cuando el frontend corre junto a la API."""
    return FileResponse(str(RUTA_WEB / "config.js"), media_type="application/javascript")


# ---------------------------------------------------------- Operación y salud
@app.get("/salud")
def salud():
    """Sonda de vida (liveness): el proceso HTTP está activo."""
    return {
        "estado": "ok",
        "servicio": "parcero-tutorias",
        "empresa": "Colmena",
        "icono": "👑🐝",
        "version": VERSION,
    }


@app.get("/listo")
def listo():
    """Sonda de disponibilidad (readiness): valida conexión real con la base de datos."""
    try:
        inicializar_esquema()
        with abrir_conexion() as con:
            con.execute("SELECT 1")
        return {
            "estado": "listo",
            "version": VERSION,
            "base_de_datos": motor(),
        }
    except Exception as exc:  # noqa: BLE001 - el operador necesita diagnóstico
        log.warning("Base de datos no disponible: %s", exc)
        return respuesta_error("Base de datos no disponible", 503, estado="no_listo")


# ------------------------------------------------------------------ Materias
@app.post("/materias", status_code=201)
def crear_materia(datos: dict = Body(default_factory=dict)):
    """Registra una materia nueva en el catálogo de la colmena."""
    codigo = normalizar_codigo(str(datos.get("codigo") or ""))
    nombre = str(datos.get("nombre") or "").strip()
    area = str(datos.get("area") or "General").strip() or "General"

    if not codigo or not nombre:
        return respuesta_error("Los campos 'codigo' y 'nombre' son obligatorios", 400)

    inicializar_esquema()
    with abrir_conexion() as con:
        existe = con.execute(
            sql("SELECT 1 FROM materias WHERE codigo = ?"), (codigo,)
        ).fetchone()
        if existe:
            return respuesta_error(f"La materia '{codigo}' ya está registrada", 409)

        creado_en = ahora_iso()
        con.execute(
            sql("INSERT INTO materias (codigo, nombre, area, estado, creado_en) VALUES (?, ?, ?, ?, ?)"),
            (codigo, nombre, area, "activa", creado_en),
        )

    return {
        "codigo": codigo,
        "nombre": nombre,
        "area": area,
        "estado": "activa",
        "creado_en": creado_en,
    }


@app.get("/materias")
def listar_materias(
    area: str | None = Query(default=None),
    estado: str | None = Query(default=None),
):
    """Lista las materias registradas con filtros opcionales por área o estado."""
    inicializar_esquema()
    clausulas = []
    params: list[str] = []
    if area:
        clausulas.append("LOWER(area) = LOWER(?)")
        params.append(area.strip())
    if estado:
        clausulas.append("LOWER(estado) = LOWER(?)")
        params.append(estado.strip())

    where = f"WHERE {' AND '.join(clausulas)}" if clausulas else ""
    with abrir_conexion() as con:
        filas = con.execute(
            sql(f"SELECT codigo, nombre, area, estado, creado_en FROM materias {where} ORDER BY nombre"),
            tuple(params),
        ).fetchall()

    materias = [
        {"codigo": f[0], "nombre": f[1], "area": f[2], "estado": f[3], "creado_en": f[4]}
        for f in filas
    ]
    return {"materias": materias, "total": len(materias)}


# --------------------------------------------------------------- Estudiantes
@app.post("/estudiantes", status_code=201)
def crear_estudiante(datos: dict = Body(default_factory=dict)):
    """Registra un estudiante perteneciente a una comunidad o grupo."""
    nombre = str(datos.get("nombre") or "").strip()
    comunidad = str(datos.get("comunidad") or "Comunidad General").strip() or "Comunidad General"

    if not nombre:
        return respuesta_error("El campo 'nombre' es obligatorio", 400)

    inicializar_esquema()
    eid = str(uuid.uuid4())[:8]
    creado_en = ahora_iso()
    with abrir_conexion() as con:
        con.execute(
            sql("INSERT INTO estudiantes (id, nombre, comunidad, creado_en) VALUES (?, ?, ?, ?)"),
            (eid, nombre, comunidad, creado_en),
        )
    return {"id": eid, "nombre": nombre, "comunidad": comunidad, "creado_en": creado_en}


@app.get("/estudiantes")
def listar_estudiantes(comunidad: str | None = Query(default=None)):
    """Lista estudiantes registrados junto con su conteo de tutorías activas."""
    inicializar_esquema()
    params: list[str] = []
    where = ""
    if comunidad:
        where = "WHERE LOWER(comunidad) = LOWER(?)"
        params.append(comunidad.strip())

    with abrir_conexion() as con:
        filas = con.execute(
            sql(f"SELECT id, nombre, comunidad, creado_en FROM estudiantes {where} ORDER BY nombre"),
            tuple(params),
        ).fetchall()
        estudiantes = []
        for eid, nombre, com, creado_en in filas:
            activas = con.execute(
                sql("SELECT COUNT(*) FROM tutorias WHERE estudiante_id = ? AND estado = 'activa'"),
                (eid,),
            ).fetchone()[0]
            estudiantes.append(
                {
                    "id": eid,
                    "nombre": nombre,
                    "comunidad": com,
                    "tutorias_activas": activas,
                    "creado_en": creado_en,
                }
            )
    return {"estudiantes": estudiantes, "total": len(estudiantes)}


# ------------------------------------------------------------------ Tutores
@app.post("/tutores", status_code=201)
def crear_tutor(datos: dict = Body(default_factory=dict)):
    """Registra un tutor (parcero) indicando las materias que domina y su cupo máximo."""
    nombre = str(datos.get("nombre") or "").strip()
    materias_raw = datos.get("materias") or []
    cupo_maximo = datos.get("cupo_maximo")

    if not nombre:
        return respuesta_error("El campo 'nombre' es obligatorio", 400)
    if not isinstance(materias_raw, list) or not materias_raw:
        return respuesta_error("El tutor debe tener al menos una materia válida en 'materias'", 422)
    if not isinstance(cupo_maximo, int) or isinstance(cupo_maximo, bool) or cupo_maximo < 1:
        return respuesta_error("El campo 'cupo_maximo' debe ser un entero mayor que 0", 422)

    materias = list(dict.fromkeys(normalizar_codigo(str(m)) for m in materias_raw if str(m).strip()))
    if not materias:
        return respuesta_error("El tutor debe tener al menos una materia válida", 422)

    inicializar_esquema()
    with abrir_conexion() as con:
        for cod in materias:
            existe = con.execute(
                sql("SELECT 1 FROM materias WHERE codigo = ? AND estado = 'activa'"),
                (cod,),
            ).fetchone()
            if not existe:
                return respuesta_error(f"Materia no registrada o inactiva: '{cod}'", 422)

        tid = str(uuid.uuid4())[:8]
        creado_en = ahora_iso()
        con.execute(
            sql(
                "INSERT INTO tutores (id, nombre, materias_json, cupo_maximo, estado, creado_en) "
                "VALUES (?, ?, ?, ?, ?, ?)"
            ),
            (tid, nombre, json.dumps(materias), cupo_maximo, "activo", creado_en),
        )

    return {
        "id": tid,
        "nombre": nombre,
        "materias": materias,
        "cupo_maximo": cupo_maximo,
        "tutorias_activas": 0,
        "cupos_disponibles": cupo_maximo,
        "estado": "activo",
        "creado_en": creado_en,
    }


@app.get("/tutores")
def listar_tutores(materia: str | None = Query(default=None)):
    """Lista tutores y su carga actual, con filtro opcional por código de materia."""
    inicializar_esquema()
    filtro_materia = normalizar_codigo(materia) if materia else None
    with abrir_conexion() as con:
        filas = con.execute(
            "SELECT id, nombre, materias_json, cupo_maximo, estado, creado_en FROM tutores ORDER BY nombre"
        ).fetchall()
        tutores = [leer_tutor_con_carga(con, f) for f in filas]

    if filtro_materia:
        tutores = [t for t in tutores if filtro_materia in t["materias"]]

    return {"tutores": tutores, "total": len(tutores)}


# ------------------------------------------------------------------ Tutorías
@app.post("/tutorias", status_code=201)
def crear_tutoria(datos: dict = Body(default_factory=dict)):
    """Asigna un tutor a un estudiante para acompañar una materia específica."""
    est_id = str(datos.get("estudiante_id") or "").strip()
    tut_id = str(datos.get("tutor_id") or "").strip()
    mat_cod = normalizar_codigo(str(datos.get("materia_codigo") or ""))
    objetivo = str(datos.get("objetivo") or "").strip()

    if not est_id or not tut_id or not mat_cod or not objetivo:
        return respuesta_error(
            "Los campos 'estudiante_id', 'tutor_id', 'materia_codigo' y 'objetivo' son obligatorios",
            400,
        )

    inicializar_esquema()
    with abrir_conexion() as con:
        est = con.execute(sql("SELECT id FROM estudiantes WHERE id = ?"), (est_id,)).fetchone()
        if not est:
            return respuesta_error("Estudiante no encontrado", 404)

        mat = con.execute(
            sql("SELECT codigo, estado FROM materias WHERE codigo = ?"), (mat_cod,)
        ).fetchone()
        if not mat:
            return respuesta_error("Materia no encontrada", 404)
        if mat[1] != "activa":
            return respuesta_error(f"La materia '{mat_cod}' está inactiva", 422)

        tut_fila = con.execute(
            sql("SELECT id, nombre, materias_json, cupo_maximo, estado, creado_en FROM tutores WHERE id = ?"),
            (tut_id,),
        ).fetchone()
        if not tut_fila:
            return respuesta_error("Tutor no encontrado", 404)

        tutor = leer_tutor_con_carga(con, tut_fila)
        if tutor["estado"] != "activo":
            return respuesta_error("El tutor no está activo", 422)

        # Regla de negocio: el tutor debe dominar la materia solicitada.
        if mat_cod not in tutor["materias"]:
            return respuesta_error(
                f"El tutor '{tutor['nombre']}' no tiene habilitada la materia '{mat_cod}'",
                422,
            )

        # Regla de negocio: sin tutorías activas duplicadas para la misma materia y estudiante.
        duplicada = con.execute(
            sql(
                "SELECT id FROM tutorias WHERE estudiante_id = ? AND materia_codigo = ? AND estado = 'activa'"
            ),
            (est_id, mat_cod),
        ).fetchone()
        if duplicada:
            return respuesta_error(
                f"El estudiante ya tiene una tutoría activa para la materia '{mat_cod}'",
                409,
            )

        # Regla de negocio: respetar el cupo máximo del tutor.
        if tutor["cupos_disponibles"] <= 0:
            return respuesta_error(
                f"El tutor '{tutor['nombre']}' alcanzó su cupo máximo ({tutor['cupo_maximo']})",
                409,
            )

        tid = str(uuid.uuid4())[:8]
        creado_en = ahora_iso()
        con.execute(
            sql(
                "INSERT INTO tutorias (id, estudiante_id, tutor_id, materia_codigo, objetivo, estado, creado_en, finalizado_en) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
            ),
            (tid, est_id, tut_id, mat_cod, objetivo, "activa", creado_en, None),
        )
        fila_nueva = con.execute(
            sql(
                "SELECT id, estudiante_id, tutor_id, materia_codigo, objetivo, estado, creado_en, finalizado_en "
                "FROM tutorias WHERE id = ?"
            ),
            (tid,),
        ).fetchone()
        resultado = leer_tutoria_enriquecida(con, fila_nueva)

    log.info("TutoriaCreada id=%s materia=%s", tid, mat_cod)
    return resultado


@app.get("/tutorias")
def listar_tutorias(
    materia: str | None = Query(default=None),
    estado: str | None = Query(default=None),
    estudiante_id: str | None = Query(default=None),
    tutor_id: str | None = Query(default=None),
):
    """Lista tutorías con filtros opcionales por materia, estado, estudiante o tutor."""
    inicializar_esquema()
    clausulas = []
    params: list[str] = []

    if materia:
        clausulas.append("materia_codigo = ?")
        params.append(normalizar_codigo(materia))
    if estado:
        clausulas.append("LOWER(estado) = LOWER(?)")
        params.append(estado.strip())
    if estudiante_id:
        clausulas.append("estudiante_id = ?")
        params.append(estudiante_id.strip())
    if tutor_id:
        clausulas.append("tutor_id = ?")
        params.append(tutor_id.strip())

    where = f"WHERE {' AND '.join(clausulas)}" if clausulas else ""
    with abrir_conexion() as con:
        filas = con.execute(
            sql(
                f"SELECT id, estudiante_id, tutor_id, materia_codigo, objetivo, estado, creado_en, finalizado_en "
                f"FROM tutorias {where} ORDER BY creado_en DESC"
            ),
            tuple(params),
        ).fetchall()
        tutorias = [leer_tutoria_enriquecida(con, f) for f in filas]

    return {"tutorias": tutorias, "total": len(tutorias)}


@app.get("/tutorias/{tutoria_id}")
def detalle_tutoria(tutoria_id: str):
    """Consulta el detalle de una tutoría y su historial de sesiones."""
    inicializar_esquema()
    with abrir_conexion() as con:
        fila = con.execute(
            sql(
                "SELECT id, estudiante_id, tutor_id, materia_codigo, objetivo, estado, creado_en, finalizado_en "
                "FROM tutorias WHERE id = ?"
            ),
            (tutoria_id,),
        ).fetchone()
        if not fila:
            return respuesta_error("Tutoría no encontrada", 404)

        tutoria = leer_tutoria_enriquecida(con, fila)
        sesiones_filas = con.execute(
            sql(
                "SELECT id, tutoria_id, fecha, tema, compromiso, comprension, observaciones, creado_en "
                "FROM sesiones WHERE tutoria_id = ? ORDER BY fecha ASC, creado_en ASC"
            ),
            (tutoria_id,),
        ).fetchall()

    tutoria["sesiones"] = [
        {
            "id": s[0],
            "tutoria_id": s[1],
            "fecha": s[2],
            "tema": s[3],
            "compromiso": s[4],
            "comprension": s[5],
            "observaciones": s[6],
            "creado_en": s[7],
        }
        for s in sesiones_filas
    ]
    return tutoria


@app.post("/tutorias/{tutoria_id}/sesiones", status_code=201)
def registrar_sesion(tutoria_id: str, datos: dict = Body(default_factory=dict)):
    """Registra una sesión de estudio dentro de una tutoría activa."""
    fecha_txt = str(datos.get("fecha") or date.today().isoformat()).strip()
    tema = str(datos.get("tema") or "").strip()
    compromiso = str(datos.get("compromiso") or "").strip()
    comprension = str(datos.get("comprension") or "medio").strip().lower()
    observaciones = str(datos.get("observaciones") or "").strip()

    try:
        fecha_sesion = date.fromisoformat(fecha_txt)
    except ValueError:
        return respuesta_error("El campo 'fecha' debe tener formato AAAA-MM-DD", 422)

    if not tema:
        return respuesta_error("El campo 'tema' es obligatorio", 422)
    # Regla de negocio: evitar tutorías sin seguimiento exigiendo un compromiso concreto.
    if not compromiso:
        return respuesta_error("Cada sesión debe incluir al menos un compromiso o ejercicio", 422)
    if comprension not in NIVELES_COMPRENSION:
        return respuesta_error("El campo 'comprension' debe ser 'bajo', 'medio' o 'alto'", 422)

    inicializar_esquema()
    with abrir_conexion() as con:
        fila = con.execute(
            sql("SELECT estado FROM tutorias WHERE id = ?"), (tutoria_id,)
        ).fetchone()
        if not fila:
            return respuesta_error("Tutoría no encontrada", 404)
        if fila[0] != "activa":
            return respuesta_error("No se pueden registrar sesiones en una tutoría cerrada", 409)

        sid = str(uuid.uuid4())[:8]
        creado_en = ahora_iso()
        con.execute(
            sql(
                "INSERT INTO sesiones (id, tutoria_id, fecha, tema, compromiso, comprension, observaciones, creado_en) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
            ),
            (
                sid,
                tutoria_id,
                fecha_sesion.isoformat(),
                tema,
                compromiso,
                comprension,
                observaciones,
                creado_en,
            ),
        )

    log.info("SesionRegistrada id=%s tutoria=%s comprension=%s", sid, tutoria_id, comprension)
    return {
        "id": sid,
        "tutoria_id": tutoria_id,
        "fecha": fecha_sesion.isoformat(),
        "tema": tema,
        "compromiso": compromiso,
        "comprension": comprension,
        "observaciones": observaciones,
        "creado_en": creado_en,
    }


@app.get("/tutorias/{tutoria_id}/sesiones")
def listar_sesiones(tutoria_id: str):
    """Lista las sesiones de una tutoría ordenadas cronológicamente."""
    inicializar_esquema()
    with abrir_conexion() as con:
        existe = con.execute(sql("SELECT 1 FROM tutorias WHERE id = ?"), (tutoria_id,)).fetchone()
        if not existe:
            return respuesta_error("Tutoría no encontrada", 404)

        filas = con.execute(
            sql(
                "SELECT id, tutoria_id, fecha, tema, compromiso, comprension, observaciones, creado_en "
                "FROM sesiones WHERE tutoria_id = ? ORDER BY fecha ASC, creado_en ASC"
            ),
            (tutoria_id,),
        ).fetchall()

    sesiones = [
        {
            "id": s[0],
            "tutoria_id": s[1],
            "fecha": s[2],
            "tema": s[3],
            "compromiso": s[4],
            "comprension": s[5],
            "observaciones": s[6],
            "creado_en": s[7],
        }
        for s in filas
    ]
    return {"sesiones": sesiones, "total": len(sesiones)}


@app.patch("/tutorias/{tutoria_id}/finalizar")
def finalizar_tutoria(tutoria_id: str):
    """Finaliza una tutoría activa y libera el cupo del tutor."""
    inicializar_esquema()
    with abrir_conexion() as con:
        fila = con.execute(
            sql("SELECT estado FROM tutorias WHERE id = ?"), (tutoria_id,)
        ).fetchone()
        if not fila:
            return respuesta_error("Tutoría no encontrada", 404)
        if fila[0] != "activa":
            return respuesta_error(f"La tutoría ya está en estado '{fila[0]}'", 409)

        fin = ahora_iso()
        con.execute(
            sql("UPDATE tutorias SET estado = 'finalizada', finalizado_en = ? WHERE id = ?"),
            (fin, tutoria_id),
        )
        fila_act = con.execute(
            sql(
                "SELECT id, estudiante_id, tutor_id, materia_codigo, objetivo, estado, creado_en, finalizado_en "
                "FROM tutorias WHERE id = ?"
            ),
            (tutoria_id,),
        ).fetchone()
        tutoria = leer_tutoria_enriquecida(con, fila_act)

    log.info("TutoriaFinalizada id=%s", tutoria_id)
    return tutoria


# ----------------------------------------------------------- Alertas y Demo
@app.get("/colmena/alertas")
def alertas_acompanamiento(
    dias_umbral: int = Query(default=DIAS_ALERTA_SIN_SESION, ge=1),
):
    """Detecta estudiantes sin tutoría activa, seguimientos vencidos o comprensión baja."""
    inicializar_esquema()
    hoy = date.today()
    alertas: list[dict] = []

    with abrir_conexion() as con:
        # 1) Estudiantes registrados sin ninguna tutoría activa
        est_sin_tuto = con.execute(
            """
            SELECT e.id, e.nombre, e.comunidad
            FROM estudiantes e
            WHERE NOT EXISTS (
                SELECT 1 FROM tutorias t WHERE t.estudiante_id = e.id AND t.estado = 'activa'
            )
            ORDER BY e.nombre
            """
        ).fetchall()
        for eid, nombre, comunidad in est_sin_tuto:
            alertas.append(
                {
                    "tipo": "sin_acompanamiento",
                    "severidad": "media",
                    "estudiante_id": eid,
                    "estudiante_nombre": nombre,
                    "comunidad": comunidad,
                    "detalle": "El estudiante aún no tiene una tutoría activa asignada.",
                }
            )

        # 2) Tutorías activas con seguimiento vencido o última sesión en nivel bajo
        activas = con.execute(
            "SELECT id, estudiante_id, tutor_id, materia_codigo, objetivo, estado, creado_en, finalizado_en "
            "FROM tutorias WHERE estado = 'activa'"
        ).fetchall()
        for fila in activas:
            t = leer_tutoria_enriquecida(con, fila)
            fecha_ref_txt = t["ultima_sesion"] or t["creado_en"][:10]
            try:
                fecha_ref = date.fromisoformat(fecha_ref_txt[:10])
                dias_sin_sesion = (hoy - fecha_ref).days
            except ValueError:
                dias_sin_sesion = 0

            if dias_sin_sesion >= dias_umbral:
                alertas.append(
                    {
                        "tipo": "seguimiento_vencido",
                        "severidad": "alta",
                        "tutoria_id": t["id"],
                        "materia_codigo": t["materia_codigo"],
                        "materia_nombre": t["materia_nombre"],
                        "estudiante_nombre": t["estudiante_nombre"],
                        "tutor_nombre": t["tutor_nombre"],
                        "dias_sin_sesion": dias_sin_sesion,
                        "detalle": f"Lleva {dias_sin_sesion} días sin sesión registrada (umbral: {dias_umbral}).",
                    }
                )

            if t["ultima_comprension"] == "bajo":
                alertas.append(
                    {
                        "tipo": "comprension_baja",
                        "severidad": "alta",
                        "tutoria_id": t["id"],
                        "materia_codigo": t["materia_codigo"],
                        "materia_nombre": t["materia_nombre"],
                        "estudiante_nombre": t["estudiante_nombre"],
                        "tutor_nombre": t["tutor_nombre"],
                        "detalle": "La última sesión reportó nivel de comprensión bajo; conviene reforzar.",
                    }
                )

    return {"alertas": alertas, "total": len(alertas), "dias_umbral": dias_umbral}


@app.post("/colmena/demo")
def cargar_demo():
    """Carga datos iniciales de ejemplo cuando la base de datos está vacía."""
    resultado = cargar_datos_demo()
    return {
        "estado": "ok",
        "mensaje": "Datos de ejemplo cargados" if resultado["insertados"] else "La base ya tenía datos",
        **resultado,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="[IP_ADDRESS]", port=int(os.getenv("PORT", "8080")))
    