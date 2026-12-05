"""Revisa los endpoints de Colmena · Parcero - Tutorías contra una API encendida.

Uso:
    python scripts/revisar_endpoints.py                     # http://127.0.0.1:8080
    python scripts/revisar_endpoints.py https://mi-api.onrender.com

Recorre el flujo completo: salud, web, catálogos, alta de materia, estudiante,
tutor y tutoría, registro de sesión, alertas y cierre. Crea datos con un sufijo
único, así que puede correr varias veces sobre la misma base.
Solo usa la librería estándar de Python. Sale con código 1 si algo falla.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8080").rstrip("/")
SUFIJO = str(int(time.time()))
fallos: list[str] = []


def pedir(metodo: str, ruta: str, cuerpo: dict | None = None) -> tuple[int, str]:
    datos = json.dumps(cuerpo).encode("utf-8") if cuerpo is not None else None
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo)
    if datos is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=15) as res:
            return res.status, res.read().decode("utf-8")
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode("utf-8")


def revisar(metodo: str, ruta: str, esperado: int, cuerpo: dict | None = None, contiene: str | None = None):
    """Hace la petición, compara el código HTTP y devuelve el JSON (o None)."""
    codigo, texto = pedir(metodo, ruta, cuerpo)
    ok = codigo == esperado and (contiene is None or contiene in texto)
    marca = "ok " if ok else "FALLA"
    print(f"[{marca}] {metodo:<5} {ruta:<40} {codigo} (esperado {esperado})")
    if not ok:
        detalle = texto[:200].replace("\n", " ")
        fallos.append(f"{metodo} {ruta}: {codigo} · {detalle}")
        return None
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        return None


print(f"Revisando {BASE}\n")

# Operación
salud = revisar("GET", "/salud", 200)
if salud and salud.get("empresa") != "Colmena":
    fallos.append("/salud no responde con empresa 'Colmena'")
revisar("GET", "/listo", 200)

# App web servida por la API
revisar("GET", "/", 200, contiene="Colmena · Parcero - Tutorías")
for archivo in ("/styles.css", "/app.js", "/config.js"):
    revisar("GET", archivo, 200)

# Catálogos
for ruta in ("/materias", "/estudiantes", "/tutores", "/tutorias", "/colmena/alertas"):
    datos = revisar("GET", ruta, 200)
    if datos is not None and "total" not in datos:
        fallos.append(f"{ruta} no trae el campo 'total'")

# Flujo completo con datos nuevos
materia = f"ci-materia-{SUFIJO}"
revisar("POST", "/materias", 201, {"codigo": materia, "nombre": "Materia CI", "area": "Pruebas"})
revisar("POST", "/materias", 409, {"codigo": materia, "nombre": "Repetida"})
revisar("POST", "/materias", 400, {"codigo": "", "nombre": ""})

estudiante = revisar("POST", "/estudiantes", 201, {"nombre": f"Estudiante CI {SUFIJO}", "comunidad": "CI"})
tutor = revisar("POST", "/tutores", 201, {"nombre": f"Tutor CI {SUFIJO}", "materias": [materia], "cupo_maximo": 1})
revisar("POST", "/tutores", 422, {"nombre": "Sin materia", "materias": ["no-existe"], "cupo_maximo": 1})

if estudiante and tutor:
    tutoria = revisar(
        "POST",
        "/tutorias",
        201,
        {
            "estudiante_id": estudiante["id"],
            "tutor_id": tutor["id"],
            "materia_codigo": materia,
            "objetivo": "Revisión automática",
        },
    )
    if tutoria:
        tid = tutoria["id"]
        revisar("GET", f"/tutorias/{tid}", 200)
        revisar(
            "POST",
            f"/tutorias/{tid}/sesiones",
            201,
            {"tema": "Prueba CI", "compromiso": "Repasar", "comprension": "medio"},
        )
        revisar("POST", f"/tutorias/{tid}/sesiones", 422, {"tema": "Sin compromiso", "compromiso": ""})
        revisar("GET", f"/tutorias/{tid}/sesiones", 200)
        revisar("PATCH", f"/tutorias/{tid}/finalizar", 200, contiene="finalizada")
        revisar("PATCH", f"/tutorias/{tid}/finalizar", 409)

revisar("GET", "/tutorias/no-existe", 404)
revisar("POST", "/colmena/demo", 200)

print()
if fallos:
    print(f"{len(fallos)} revisión(es) fallaron:")
    for f in fallos:
        print(f"  - {f}")
    sys.exit(1)
print("Todos los endpoints responden como se espera.")
