"""Pruebas de Colmena · Parcero - Tutorías (App Web y API de Materias)."""

from __future__ import annotations

import asyncio
import importlib
import os
import sys
from datetime import date, timedelta

import httpx
import pytest

RAIZ_PROYECTO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if RAIZ_PROYECTO not in sys.path:
    sys.path.insert(0, RAIZ_PROYECTO)


class _ClienteASGI:
    """Cliente síncrono sobre httpx.ASGITransport para ejecutar FastAPI sin portal bloqueante."""

    def __init__(self, app):
        self.app = app

    def request(self, method: str, url: str, **kwargs):
        async def _call():
            transport = httpx.ASGITransport(app=self.app)
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
                return await ac.request(method, url, **kwargs)

        return asyncio.run(_call())

    def get(self, url: str, **kwargs):
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs):
        return self.request("POST", url, **kwargs)

    def patch(self, url: str, **kwargs):
        return self.request("PATCH", url, **kwargs)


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
    return _ClienteASGI(modulo.app)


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

    assert cliente.get("/static/styles.css").status_code == 200
    assert cliente.get("/static/app.js").status_code == 200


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

    # Tutor no domina inglés -> 422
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

    # Asignación válida -> 201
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

    # Duplicado misma materia y estudiante -> 409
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

    # Cupo del tutor lleno -> 409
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

    # Finalizar tutoría libera el cupo del tutor
    r_fin = cliente.patch(f"/tutorias/{tuto_id}/finalizar")
    assert r_fin.status_code == 200
    assert r_fin.json()["estado"] == "finalizada"

    # Ahora sí puede tomar al segundo estudiante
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
    e1, e2, t1 = datos["e1"], datos["e2"], datos["t1"]

    tuto = cliente.post(
        "/tutorias",
        json={
            "estudiante_id": e1["id"],
            "tutor_id": t1["id"],
            "materia_codigo": "matematicas",
            "objetivo": "Derivadas",
        },
    ).json()

    # Exige compromiso -> 422
    r_sin_comp = cliente.post(
        f"/tutorias/{tuto['id']}/sesiones",
        json={"tema": "Límites", "compromiso": "", "comprension": "medio"},
    )
    assert r_sin_comp.status_code == 422

    # Sesión antigua con comprensión baja -> genera alertas de seguimiento_vencido y comprension_baja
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
    assert "sin_acompanamiento" in tipos  # e2 no tiene tutoría
    assert "seguimiento_vencido" in tipos  # sesión hace 20 días (> 15)
    assert "comprension_baja" in tipos  # comprensión baja

    # Finalizar impide nuevas sesiones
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
