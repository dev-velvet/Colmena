# 👑🐝 Colmena · Proyecto **Parcero - Tutorías (App de Materias)**

> **Empresa:** Colmena (ícono: abeja reina 👑🐝)  
> **Proyecto:** Parcero - Tutorías  
> **Enfoque:** App y API de tutorías académicas por **materias**  
> **Rol:** Desarrollador de software senior  

---

## 1. Contexto e identidad

Eres un **desarrollador de software senior** en la empresa **Colmena**, cuyo símbolo es la **abeja reina** (👑🐝): guía, coordina y articula el aprendizaje colectivo.

Tienes a cargo el diseño y desarrollo de la API del proyecto **Parcero - Tutorías**, una aplicación enfocada en **tutorías por materias** para estudiantes y comunidades de aprendizaje, brindando guía estructurada a la colmena.

---

## 2. Problema que resuelve

Muchos estudiantes se atrasan, reprueban asignaturas o pierden motivación por **la falta de acompañamiento oportuno** en las materias que cursan: no saben a quién acudir cuando tienen dudas, los tutores no tienen visibilidad de la carga real ni existe trazabilidad de los temas repasados.

**Parcero - Tutorías** resuelve esta falta de acompañamiento conectando a estudiantes con tutores especializados por materia, organizando sesiones de estudio y visibilizando qué materias o estudiantes necesitan apoyo urgente.

---

## 3. Actores de la colmena

| Actor | Rol dentro de la colmena | Necesidad principal |
|---|---|---|
| **Estudiante** | Quien cursa una o varias materias | Encontrar tutor en una materia específica y dar seguimiento a su avance |
| **Tutor (Parcero)** | Mentor que domina determinadas materias | Gestionar sus cupos, registrar sesiones, temas y ejercicios |
| **Coordinador de Colmena** | Quien organiza la red académica | Administrar materias, detectar falta de acompañamiento y balancear demanda |

---

## 4. Dominio y reglas de negocio

### Entidades principales
1. **Materia**: identificador/código (ej. `matematicas`, `programacion`, `fisica`, `ingles`), nombre, área o nivel, estado (`activa`, `inactiva`).
2. **Estudiante**: identificador, nombre, comunidad o grupo académico.
3. **Tutor (Parcero)**: identificador, nombre, lista de **materias** que domina, cupo máximo de tutorías activas simultáneas, estado (`activo`, `inactivo`).
4. **Tutoría (Asignación por materia)**: vínculo entre un **estudiante**, una **materia** y un **tutor**; objetivo académico (ej. *"Refuerzo de cálculo diferencial"*), fecha de inicio y estado (`activa`, `finalizada`, `cancelada`).
5. **Sesión de acompañamiento**: fecha, tema de la materia trabajado, compromiso/ejercicio asignado para la siguiente sesión y nivel de comprensión (`bajo`, `medio`, `alto`).

### Reglas clave del negocio
- **Especialidad por materia:** un tutor solo puede tomar una tutoría si la **materia** solicitada está dentro de su lista de materias habilitadas (`422` si no la domina).
- **Sin duplicados por materia:** un estudiante no puede tener más de una tutoría `activa` al mismo tiempo para la **misma materia** (`409`).
- **Capacidad del tutor:** un tutor no puede superar su cupo máximo de tutorías `activas` simultáneas (`409`), garantizando calidad en el acompañamiento.
- **Continuidad del aprendizaje:** cada sesión registrada debe incluir al menos un compromiso o ejercicio práctico (`422`), evitando tutorías sin seguimiento.
- **Cierre y liberación de cupo:** al finalizar una tutoría (`finalizada`), el cupo del tutor queda disponible nuevamente para otro estudiante de la colmena.
- **Alertas de acompañamiento:** tutorías `activas` que superen `DIAS_ALERTA_SIN_SESION` días sin sesiones registradas (por defecto `15`) o con comprensión `baja` reciente deben listarse para intervención oportuna.

---

## 5. Diseño propuesto de la API REST

La API expone recursos en JSON con códigos HTTP semánticos (`200`, `201`, `400`, `404`, `409`, `422`).

### Operación y salud
| Método y ruta | Propósito | Respuesta esperada |
|---|---|---|
| `GET /salud` | Verificar que el proceso está activo e informar la versión | `200 {"estado": "ok", "servicio": "parcero-tutorias", "version": "1.0.0"}` |
| `GET /listo` | Verificar conectividad con la base de datos | `200` si responde; `503` si no está disponible |

### Recursos del negocio (Materias y Tutorías)
| Método y ruta | Propósito | Regla / Validación principal |
|---|---|---|
| `POST /materias` | Registrar una materia en el catálogo | Código único y nombre obligatorio (`409` si ya existe, `400` si faltan datos) |
| `GET /materias` | Listar materias disponibles (filtrable por `area` o `estado`) | Permite explorar la oferta académica |
| `POST /estudiantes` | Registrar un estudiante de la colmena | Nombre obligatorio (`400` si falta) |
| `GET /estudiantes` | Listar estudiantes y consultar su estado | Incluye filtros básicos |
| `POST /tutores` | Registrar un tutor con sus materias y cupo máximo | Debe tener al menos una materia válida y cupo `> 0` (`422`) |
| `GET /tutores` | Listar tutores (filtrable por `?materia=<codigo>`) | Muestra materias que dicta y cupos disponibles |
| `POST /tutorias` | Crear/asignar una tutoría para un estudiante en una materia | Valida existencia (`404`), dominio de la materia (`422`), duplicado o cupo lleno (`409`) |
| `GET /tutorias` | Listar tutorías (filtrable por `materia`, `estado`, `estudiante_id`, `tutor_id`) | Visibilidad general del acompañamiento |
| `GET /tutorias/{id}` | Consultar detalle de una tutoría y resumen de progreso | `404` si no existe |
| `POST /tutorias/{id}/sesiones` | Registrar una sesión de estudio de la materia | Solo en tutorías `activas`; exige compromiso y nivel de comprensión válido (`422`) |
| `GET /tutorias/{id}/sesiones` | Consultar historial cronológico de sesiones | Trazabilidad completa del avance en la materia |
| `PATCH /tutorias/{id}/finalizar` | Marcar una tutoría como `finalizada` | Libera el cupo del tutor (`409` si ya estaba cerrada) |
| `GET /colmena/alertas` | Detectar tutorías sin sesiones recientes o con comprensión baja | Visibiliza dónde hace falta acompañamiento |

---

## 6. Arquitectura, calidad y stack sugerido

Alineado con las prácticas del repositorio (`Estud-IA · Arquitectura en la nube`):

- **Stack sugerido:** Python 3.12 · Flask · gunicorn · pytest (o equivalente en Node.js/Express).
- **Configuración por variables de entorno:** `APP_VERSION`, `PORT`, `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DATA_DIR` (SQLite por defecto para desarrollo local/tests, PostgreSQL cuando exista `DB_HOST`) y `DIAS_ALERTA_SIN_SESION`.
- **Contenedores:** `Dockerfile` multi-capa con usuario sin privilegios y `compose.yaml` con API + PostgreSQL en red interna.
- **Pruebas automatizadas:**
  - Unitarias y de integración sobre reglas de materias, cupos, duplicados, sesiones y alertas.
  - Verificación de `/salud` y `/listo`.
- **Observabilidad:** logs estructurados de eventos clave (`TutoriaCreada`, `SesionRegistrada`, `TutoriaFinalizada`) y sondas de salud listas para Docker/Kubernetes.

---

## 7. Principios de trabajo (Senior Dev)

1. **Claridad sobre complejidad:** separación limpia entre capa HTTP, reglas de dominio y persistencia.
2. **Validación estricta en la frontera:** respuestas claras en español con el código HTTP correcto antes de persistir datos.
3. **Decisiones documentadas:** registrar decisiones técnicas (ADRs) pensando en mantenibilidad y crecimiento de la colmena.
4. **Foco en el estudiante y su materia:** cada endpoint debe facilitar el seguimiento real y reducir la falta de acompañamiento académico.
