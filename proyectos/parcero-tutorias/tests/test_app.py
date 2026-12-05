"""Pruebas de Colmena · Parcero - Tutorías (App Web y API de Materias)."""

from __future__ import annotations

import importlib
import inspect
import json
import os
import sys
from datetime import date, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.params import Param
from fastapi.responses import FileResponse, JSONResponse
from fastapi.routing import APIRoute

RAIZ_PROYECTO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if RAIZ_PROYECTO not in sys.path:
    sys.path.insert(0, RAIZ_PROYECTO)


class _RespuestaSync:
    """Adaptador de respuesta compatible con peticiones síncronas."""

    def __init__(self, status_code: int, body: bytes = b"", text: str = ""):
        self.status_code = status_code
        self.body = body
        self.text = text

    def json(self):
        return json.loads(self.body.decode("utf-8"))


class _ClienteFastAPISync:
    """Despachador síncrono sobre rutas FastAPI (sin socketpair/event loop)."""

    def __init__(self, app):
        self.app = app

    def request(self, method: str, url: str, json_body: dict | None = None):
        parsed = urlsplit(url)
        scope = {"type": "http", "method": method.upper(), "path": parsed.path}
        query_params = {k: v[0] for k, v in parse_qs(parsed.query).items()}

        for route in self.app.routes:
            if not isinstance(route, APIRoute):
                continue
            match, child_scope = route.matches(scope)
            if match.name != "FULL":
                continue

            kwargs = dict(child_scope.get("path_params", {}))
            sig = inspect.signature(route.endpoint)
            for pname, param in sig.parameters.items():
                if pname in kwargs:
                    continue
                if pname == "datos":
                    kwargs[pname] = json_body if json_body is not None else {}
                elif pname in query_params:
                    val = query_params[pname]
                    kwargs[pname] = int(val) if param.annotation is int else val
                elif isinstance(param.default, Param):
                    kwargs[pname] = param.default.default
                elif param.default is not inspect.Parameter.empty:
                    kwargs[pname] = param.default

            res = route.endpoint(**kwargs)
            if isinstance(res, JSONResponse):
                return _RespuestaSync(res.status_code, res.body, res.body.decode("utf-8"))
            if isinstance(res, FileResponse):
                with open(res.path, "r", encoding="utf-8") as fh:
                    txt = fh.read()
                return _RespuestaSync(200, txt.encode("utf-8"), txt)
            status = route.status_code or 200
            raw = json.dumps(res, ensure_ascii=False).encode("utf-8")
            return _RespuestaSync(status, raw, raw.decode("utf-8"))

        raise AssertionError(f"Ruta no encontrada: {method} {url}")

    def get(self, url: str):
        return self.request("GET", url)

    def post(self, url: str, json: dict | None = None):
        return self.request("POST", url, json_body=json)

    def patch(self, url: str, json: dict | None = None):
        return self.request("PATCH", url, json_body=json)


@pytest.fixture()
def cliente(tmp_path, monkeypatch):
    monkeypatch.delenv("DB_HOST", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("SEED_DEMO", raising=False)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("APP_VERSION", "test-1.0")
    monkeypatch.setenv("DIAS_ALERTA_SIN_SESION", "15")

    import app.main as modulo

    modulo = importlib.reload(modulo)
    modulo.inicializar_esquema()
    return _ClienteFastAPISync(modulo.app)


def crear_base_ejemplo(cliente) -> dict:
    """Crea materias, estudiantes y tutor básicos para las pruebas."""
    r_m1 = cliente.post("/materias", json={"codigo": "matematicas", "nombre": "Matemáticas", "area": "Ciencias"})
    assert r_m1.status_code == 201
    r_m2 = cliente.post("/materias", json={"codigo": "ingles", "nombre": "Inglés", "area": "Idiomas"})
    assert r_m2.status_code == 201

    e1 = cliente.post("/estudiantes", json={"nombre": "Ana Pérez", "comunidad": "Norte"}).json()
    e2 = cliente.post("/estudiantes", json={"nombre": "Luis Gómez", "comunidad": "Sur"}).json()
    t1 = cliente.post(
        "/tutores",
        json={"nombre": "Carlos Tutor", "materias": ["matematicas"], "cupo_maximo": 1},
    ).json()
    return {"e1": e1, "e2": e2, "t1": t1}


def test_app_web_y_estaticos(cliente):
    r_html = cliente.get("/")
    assert r_html.status_code == 200
    assert "Colmena · Parcero - Tutorías" in r_html.text

    assert cliente.get("/styles.css").status_code == 200
    assert cliente.get("/app.js").status_code == 200
    assert cliente.get("/config.js").status_code == 200


def test_salud_y_listo(cliente):
    r_salud = cliente.get("/salud")
    assert r_salud.status_code == 200
    assert r_salud.json()["empresa"] == "Colmena"
    assert r_salud.json()["version"] == "test-1.0"

    r_listo = cliente.get("/listo")
    assert r_listo.status_code == 200
    assert r_listo.json()["base_de_datos"] == "sqlite"


def test_materias_y_duplicados(cliente):
    r1 = cliente.post("/materias", json={"codigo": "programacion", "nombre": "Programación", "area": "Tech"})
    assert r1.status_code == 201

    r_dup = cliente.post("/materias", json={"codigo": "programacion", "nombre": "Otra"})
    assert r_dup.status_code == 409

    r_bad = cliente.post("/materias", json={"codigo": "", "nombre": ""})
    assert r_bad.status_code == 400


def test_validacion_tutor_materia_y_cupo(cliente):
    cliente.post("/materias", json={"codigo": "fisica", "nombre": "Física"})

    r_sin_mat = cliente.post("/tutores", json={"nombre": "Laura", "materias": ["inexistente"], "cupo_maximo": 2})
    assert r_sin_mat.status_code == 422

    r_cupo_mal = cliente.post("/tutores", json={"nombre": "Laura", "materias": ["fisica"], "cupo_maximo": 0})
    assert r_cupo_mal.status_code == 422

    r_ok = cliente.post("/tutores", json={"nombre": "Laura", "materias": ["fisica"], "cupo_maximo": 2})
    assert r_ok.status_code == 201
    assert cliente.get("/tutores?materia=fisica").json()["total"] == 1
    assert cliente.get("/tutores?materia=quimica").json()["total"] == 0


def test_reglas_tutoria_especialidad_duplicado_cupo_y_finalizar(cliente):
    datos = crear_base_ejemplo(cliente)
    e1, e2, t1 = datos["e1"], datos["e2"], datos["t1"]

    r_esp = cliente.post(
        "/tutorias",
        json={
            "estudiante_id": e1["id"],
            "tutor_id": t1["id"],
            "materia_codigo": "ingles",
            "objetivo": "Conversación",
        },
    )
    assert r_esp.status_code == 422

    r_ok = cliente.post(
        "/tutorias",
        json={
            "estudiante_id": e1["id"],
            "tutor_id": t1["id"],
            "materia_codigo": "matematicas",
            "objetivo": "Álgebra lineal",
        },
    )
    assert r_ok.status_code == 201
    tuto_id = r_ok.json()["id"]

    r_dup = cliente.post(
        "/tutorias",
        json={
            "estudiante_id": e1["id"],
            "tutor_id": t1["id"],
            "materia_codigo": "matematicas",
            "objetivo": "Repetida",
        },
    )
    assert r_dup.status_code == 409

    r_cupo = cliente.post(
        "/tutorias",
        json={
            "estudiante_id": e2["id"],
            "tutor_id": t1["id"],
            "materia_codigo": "matematicas",
            "objetivo": "Cálculo",
        },
    )
    assert r_cupo.status_code == 409

    r_fin = cliente.patch(f"/tutorias/{tuto_id}/finalizar")
    assert r_fin.status_code == 200
    assert r_fin.json()["estado"] == "finalizada"

    r_e2 = cliente.post(
        "/tutorias",
        json={
            "estudiante_id": e2["id"],
            "tutor_id": t1["id"],
            "materia_codigo": "matematicas",
            "objetivo": "Cálculo",
        },
    )
    assert r_e2.status_code == 201


def test_sesiones_y_alertas_acompanamiento(cliente):
    datos = crear_base_ejemplo(cliente)
    e1, t1 = datos["e1"], datos["t1"]

    tuto = cliente.post(
        "/tutorias",
        json={
            "estudiante_id": e1["id"],
            "tutor_id": t1["id"],
            "materia_codigo": "matematicas",
            "objetivo": "Derivadas",
        },
    ).json()

    r_sin_comp = cliente.post(
        f"/tutorias/{tuto['id']}/sesiones",
        json={"tema": "Límites", "compromiso": "", "comprension": "medio"},
    )
    assert r_sin_comp.status_code == 422

    hace_20_dias = (date.today() - timedelta(days=20)).isoformat()
    r_ses = cliente.post(
        f"/tutorias/{tuto['id']}/sesiones",
        json={
            "fecha": hace_20_dias,
            "tema": "Límites",
            "compromiso": "Guía de 5 ejercicios",
            "comprension": "bajo",
        },
    )
    assert r_ses.status_code == 201

    alertas = cliente.get("/colmena/alertas").json()["alertas"]
    tipos = {a["tipo"] for a in alertas}
    assert "sin_acompanamiento" in tipos
    assert "seguimiento_vencido" in tipos
    assert "comprension_baja" in tipos

    cliente.patch(f"/tutorias/{tuto['id']}/finalizar")
    r_cerrada = cliente.post(
        f"/tutorias/{tuto['id']}/sesiones",
        json={"tema": "Integrales", "compromiso": "Estudiar"},
    )
    assert r_cerrada.status_code == 409


def test_cargar_demo(cliente):
    r = cliente.post("/colmena/demo")
    assert r.status_code == 200
    assert r.json()["insertados"] == 1
    assert cliente.get("/materias").json()["total"] == 5
    assert cliente.get("/tutores").json()["total"] == 2
    assert cliente.get("/tutorias").json()["total"] == 2
