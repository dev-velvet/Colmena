"""Capa de persistencia dual (SQLite local/pruebas o PostgreSQL en nube)."""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone


def usa_postgres() -> bool:
    """Retorna True cuando hay configuración de PostgreSQL en variables de entorno."""
    return bool(os.getenv("DB_HOST") or os.getenv("DATABASE_URL"))


def motor() -> str:
    """Nombre del motor de base de datos activo."""
    return "postgresql" if usa_postgres() else "sqlite"


def sql(consulta: str) -> str:
    """Adapta marcadores posicionales '?' de SQLite a '%s' para PostgreSQL."""
    return consulta.replace("?", "%s") if usa_postgres() else consulta


@contextmanager
def abrir_conexion():
    """Abre y cierra una conexión transaccional a SQLite o PostgreSQL."""
    if usa_postgres():
        import psycopg

        database_url = os.getenv("DATABASE_URL")
        if database_url:
            extra = {"prepare_threshold": None} if ":6543/" in database_url else {}
            con = psycopg.connect(database_url, connect_timeout=10, **extra)
        else:
            host = os.environ["DB_HOST"]
            sslmode_default = "disable" if host in {"db", "localhost", "127.0.0.1"} else "require"
            con = psycopg.connect(
                host=host,
                port=int(os.getenv("DB_PORT", "5432")),
                dbname=os.getenv("DB_NAME", "colmena"),
                user=os.getenv("DB_USER", "colmena"),
                password=os.getenv("DB_PASSWORD", ""),
                sslmode=os.getenv("DB_SSLMODE", sslmode_default),
                connect_timeout=10,
            )
    else:
        carpeta = os.getenv("DATA_DIR", os.path.join(os.getcwd(), "datos-locales"))
        os.makedirs(carpeta, exist_ok=True)
        ruta_db = os.path.join(carpeta, "parcero_tutorias.db")
        con = sqlite3.connect(ruta_db)
        con.execute("PRAGMA foreign_keys = ON")

    try:
        with con:
            yield con
    finally:
        con.close()


def inicializar_esquema() -> None:
    """Crea las tablas del dominio Parcero - Tutorías si aún no existen."""
    sentencias = [
        """
        CREATE TABLE IF NOT EXISTS materias (
            codigo TEXT PRIMARY KEY,
            nombre TEXT NOT NULL,
            area TEXT NOT NULL,
            estado TEXT NOT NULL,
            creado_en TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS estudiantes (
            id TEXT PRIMARY KEY,
            nombre TEXT NOT NULL,
            comunidad TEXT NOT NULL,
            creado_en TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS tutores (
            id TEXT PRIMARY KEY,
            nombre TEXT NOT NULL,
            materias_json TEXT NOT NULL,
            cupo_maximo INTEGER NOT NULL,
            estado TEXT NOT NULL,
            creado_en TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS tutorias (
            id TEXT PRIMARY KEY,
            estudiante_id TEXT NOT NULL REFERENCES estudiantes(id),
            tutor_id TEXT NOT NULL REFERENCES tutores(id),
            materia_codigo TEXT NOT NULL REFERENCES materias(codigo),
            objetivo TEXT NOT NULL,
            estado TEXT NOT NULL,
            creado_en TEXT NOT NULL,
            finalizado_en TEXT
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS sesiones (
            id TEXT PRIMARY KEY,
            tutoria_id TEXT NOT NULL REFERENCES tutorias(id),
            fecha TEXT NOT NULL,
            tema TEXT NOT NULL,
            compromiso TEXT NOT NULL,
            comprension TEXT NOT NULL,
            observaciones TEXT NOT NULL,
            creado_en TEXT NOT NULL
        )
        """,
    ]
    with abrir_conexion() as con:
        for ddl in sentencias:
            con.execute(ddl)


def ahora_iso() -> str:
    """Timestamp UTC ISO-8601 con precisión de segundos."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def cargar_datos_demo() -> dict[str, int]:
    """Inserta un conjunto inicial de materias, estudiantes, tutores y tutorías si está vacío."""
    inicializar_esquema()
    with abrir_conexion() as con:
        total_materias = con.execute("SELECT COUNT(*) FROM materias").fetchone()[0]
        if total_materias > 0:
            return {"insertados": 0}

        ahora = datetime.now(timezone.utc)
        ts = ahora.isoformat(timespec="seconds")
        hace_20_dias = (ahora - timedelta(days=20)).date().isoformat()
        hace_2_dias = (ahora - timedelta(days=2)).date().isoformat()

        materias = [
            ("matematicas", "Matemáticas y Cálculo", "Ciencias Básicas", "activa", ts),
            ("programacion", "Programación y Lógica", "Tecnología", "activa", ts),
            ("bases-datos", "Bases de Datos", "Tecnología", "activa", ts),
            ("ingles", "Inglés Comunicativo", "Idiomas", "activa", ts),
            ("fisica", "Física Aplicada", "Ciencias Básicas", "activa", ts),
        ]
        for m in materias:
            con.execute(
                sql("INSERT INTO materias (codigo, nombre, area, estado, creado_en) VALUES (?, ?, ?, ?, ?)"),
                m,
            )

        est_1 = str(uuid.uuid4())[:8]
        est_2 = str(uuid.uuid4())[:8]
        est_3 = str(uuid.uuid4())[:8]
        estudiantes = [
            (est_1, "Camila Ríos", "Comunidad Norte", ts),
            (est_2, "Mateo Gómez", "Semillero Tech", ts),
            (est_3, "Sofía Herrera", "Comunidad Sur", ts),
        ]
        for e in estudiantes:
            con.execute(
                sql("INSERT INTO estudiantes (id, nombre, comunidad, creado_en) VALUES (?, ?, ?, ?)"),
                e,
            )

        tut_1 = str(uuid.uuid4())[:8]
        tut_2 = str(uuid.uuid4())[:8]
        tutores = [
            (tut_1, "Valentina Castro", json.dumps(["programacion", "bases-datos"]), 3, "activo", ts),
            (tut_2, "Andrés Molina", json.dumps(["matematicas", "fisica"]), 2, "activo", ts),
        ]
        for t in tutores:
            con.execute(
                sql(
                    "INSERT INTO tutores (id, nombre, materias_json, cupo_maximo, estado, creado_en) "
                    "VALUES (?, ?, ?, ?, ?, ?)"
                ),
                t,
            )

        tuto_1 = str(uuid.uuid4())[:8]
        tuto_2 = str(uuid.uuid4())[:8]
        tutorias = [
            (tuto_1, est_1, tut_1, "programacion", "Dominar funciones y listas en Python", "activa", ts, None),
            (
                tuto_2,
                est_2,
                tut_2,
                "matematicas",
                "Refuerzo de derivadas e integrales",
                "activa",
                (ahora - timedelta(days=21)).isoformat(timespec="seconds"),
                None,
            ),
        ]
        for tu in tutorias:
            con.execute(
                sql(
                    "INSERT INTO tutorias (id, estudiante_id, tutor_id, materia_codigo, objetivo, estado, creado_en, finalizado_en) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
                ),
                tu,
            )

        sesiones = [
            (
                str(uuid.uuid4())[:8],
                tuto_1,
                hace_2_dias,
                "Estructuras de control y bucles",
                "Resolver 5 ejercicios de ciclos con listas",
                "alto",
                "Excelente participación",
                ts,
            ),
            (
                str(uuid.uuid4())[:8],
                tuto_2,
                hace_20_dias,
                "Límites y continuidad",
                "Practicar guía de 8 ejercicios de límites",
                "bajo",
                "Requiere acompañamiento más frecuente",
                ts,
            ),
        ]
        for s in sesiones:
            con.execute(
                sql(
                    "INSERT INTO sesiones (id, tutoria_id, fecha, tema, compromiso, comprension, observaciones, creado_en) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
                ),
                s,
            )

    return {"insertados": 1}


