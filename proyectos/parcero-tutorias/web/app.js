const $ = (id) => document.getElementById(id);
const CONFIG = window.CONFIG || { API_URL: "" };
const API_URL = String(CONFIG.API_URL || "").trim().replace(/\/+$/, "");

const estado = {
  materias: [],
  estudiantes: [],
  tutores: [],
  tutorias: [],
  alertas: [],
  tutoriaActivaId: null,
};

function mostrarMensaje(texto, tipo = "exito") {
  const el = $("toast");
  el.textContent = texto;
  el.className = `toast ${tipo}`;
  el.hidden = false;
  clearTimeout(mostrarMensaje._timer);
  mostrarMensaje._timer = setTimeout(() => {
    el.hidden = true;
  }, 4500);
}

async function api(ruta, opciones = {}) {
  const resp = await fetch(`${API_URL}${ruta}`, opciones);
  const cuerpo = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(cuerpo.error || `Error HTTP ${resp.status}`);
  }
  return cuerpo;
}

async function revisarSalud() {
  try {
    const salud = await api("/salud");
    $("pill-api").className = "pill ok";
    const listo = await api("/listo");
    $("pill-db").className = "pill ok";
    $("footer-info").textContent = `API v${salud.version} · Base de datos: ${listo.base_de_datos}`;
  } catch (err) {
    $("pill-api").className = "pill mal";
    $("pill-db").className = "pill mal";
    $("footer-info").textContent = err.message;
  }
}

function activarTab(nombre) {
  document.querySelectorAll(".tab").forEach((b) => {
    const activa = b.dataset.tab === nombre;
    b.classList.toggle("active", activa);
    if (activa) b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
  });
  document.querySelectorAll(".panel").forEach((p) => {
    p.classList.toggle("active", p.id === `panel-${nombre}`);
  });
}

function elementoVacio(texto) {
  const li = document.createElement("li");
  li.className = "empty";
  li.textContent = texto;
  return li;
}

// Textos legibles para los tipos de alerta que envía la API.
const ETIQUETAS_ALERTA = {
  sin_acompanamiento: "Sin acompañamiento",
  seguimiento_vencido: "Seguimiento vencido",
  comprension_baja: "Comprensión baja",
};

const etiquetaAlerta = (tipo) => ETIQUETAS_ALERTA[tipo] ?? tipo.replaceAll("_", " ");

function crearBadge(texto, clase = "") {
  const span = document.createElement("span");
  span.className = `badge ${clase}`.trim();
  const limpio = String(texto);
  span.textContent = limpio.charAt(0).toUpperCase() + limpio.slice(1);
  return span;
}

function renderKpis() {
  $("kpi-materias").textContent = estado.materias.length;
  const conCupo = estado.tutores.filter((t) => t.estado === "activo" && t.cupos_disponibles > 0).length;
  $("kpi-tutores").textContent = conCupo;
  const activas = estado.tutorias.filter((t) => t.estado === "activa").length;
  $("kpi-tutorias").textContent = activas;
  $("kpi-alertas").textContent = estado.alertas.length;
  $("kpi-alertas").closest(".kpi").classList.toggle("is-alert", estado.alertas.length > 0);
}

function renderAlertas() {
  const ul = $("lista-alertas");
  ul.innerHTML = "";
  if (!estado.alertas.length) {
    ul.append(elementoVacio("Sin alertas pendientes. Toda la colmena cuenta con acompañamiento activo."));
    return;
  }
  for (const a of estado.alertas) {
    const li = document.createElement("li");
    li.className = "list-item";
    const main = document.createElement("div");
    main.className = "item-main";
    const titulo = document.createElement("strong");
    titulo.textContent = a.materia_nombre
      ? `${a.estudiante_nombre} · ${a.materia_nombre}`
      : `${a.estudiante_nombre} (${a.comunidad})`;
    const detalle = document.createElement("span");
    detalle.className = "item-meta";
    detalle.textContent = a.tutor_nombre ? `${a.detalle} Tutor: ${a.tutor_nombre}.` : a.detalle;
    main.append(titulo, detalle);
    li.append(main, crearBadge(etiquetaAlerta(a.tipo), a.severidad));
    ul.append(li);
  }
}

function renderMaterias() {
  const ul = $("lista-materias");
  ul.innerHTML = "";
  if (!estado.materias.length) {
    ul.append(elementoVacio("No hay materias registradas todavía."));
  } else {
    for (const m of estado.materias) {
      const li = document.createElement("li");
      li.className = "list-item";
      const main = document.createElement("div");
      main.className = "item-main";
      const titulo = document.createElement("strong");
      titulo.textContent = m.nombre;
      const meta = document.createElement("span");
      meta.className = "item-meta";
      meta.textContent = `Código: ${m.codigo} · Área: ${m.area}`;
      main.append(titulo, meta);
      li.append(main, crearBadge(m.estado, "ok"));
      ul.append(li);
    }
  }

  // Checks para registrar tutores
  const checks = $("checks-materias-tutor");
  checks.innerHTML = "";
  for (const m of estado.materias) {
    const lbl = document.createElement("label");
    lbl.className = "checkbox-item";
    const input = document.createElement("input");
    input.type = "checkbox";
    input.name = "materias";
    input.value = m.codigo;
    lbl.append(input, document.createTextNode(m.nombre));
    checks.append(lbl);
  }

  // Selectores de materia
  const selForm = $("sel-tuto-materia");
  const prevForm = selForm.value;
  selForm.innerHTML = "";
  selForm.append(new Option("Elige una materia", ""));
  for (const m of estado.materias) {
    selForm.append(new Option(m.nombre, m.codigo));
  }
  if (prevForm) selForm.value = prevForm;

  [$("filtro-tuto-materia"), $("filtro-tutor-materia")].forEach((sel) => {
    const prev = sel.value;
    sel.innerHTML = "";
    sel.append(new Option("Todas las materias", ""));
    for (const m of estado.materias) {
      sel.append(new Option(m.nombre, m.codigo));
    }
    if (prev) sel.value = prev;
  });
}

function renderEstudiantes() {
  const ul = $("lista-estudiantes");
  ul.innerHTML = "";
  if (!estado.estudiantes.length) {
    ul.append(elementoVacio("No hay estudiantes registrados."));
  } else {
    for (const e of estado.estudiantes) {
      const li = document.createElement("li");
      li.className = "list-item";
      const main = document.createElement("div");
      main.className = "item-main";
      const titulo = document.createElement("strong");
      titulo.textContent = e.nombre;
      const meta = document.createElement("span");
      meta.className = "item-meta";
      meta.textContent = `Comunidad: ${e.comunidad} · Tutorías activas: ${e.tutorias_activas}`;
      main.append(titulo, meta);
      li.append(main, crearBadge(e.tutorias_activas > 0 ? "acompañado" : "sin tutoría", e.tutorias_activas > 0 ? "ok" : "media"));
      ul.append(li);
    }
  }

  const sel = $("sel-tuto-estudiante");
  const prev = sel.value;
  sel.innerHTML = "";
  sel.append(new Option("Elige un estudiante", ""));
  for (const e of estado.estudiantes) {
    sel.append(new Option(`${e.nombre} (${e.comunidad})`, e.id));
  }
  if (prev) sel.value = prev;
}

function renderTutores(lista = estado.tutores) {
  const ul = $("lista-tutores");
  ul.innerHTML = "";
  if (!lista.length) {
    ul.append(elementoVacio("No hay tutores para este criterio."));
  } else {
    for (const t of lista) {
      const li = document.createElement("li");
      li.className = "list-item";
      const main = document.createElement("div");
      main.className = "item-main";
      const titulo = document.createElement("strong");
      titulo.textContent = t.nombre;
      const meta = document.createElement("span");
      meta.className = "item-meta";
      meta.textContent = `Materias: ${t.materias.join(", ")} · Carga: ${t.tutorias_activas}/${t.cupo_maximo}`;
      main.append(titulo, meta);
      const badgeClass = t.cupos_disponibles > 0 ? "ok" : "alta";
      li.append(main, crearBadge(`${t.cupos_disponibles} cupos libres`, badgeClass));
      ul.append(li);
    }
  }
  actualizarSelectTutoresParaMateria();
}

function actualizarSelectTutoresParaMateria() {
  const mat = $("sel-tuto-materia").value;
  const sel = $("sel-tuto-tutor");
  const prev = sel.value;
  sel.innerHTML = "";
  sel.append(new Option("Elige un tutor", ""));
  const candidatos = mat
    ? estado.tutores.filter((t) => t.materias.includes(mat))
    : estado.tutores;
  for (const t of candidatos) {
    sel.append(new Option(`${t.nombre} (${t.cupos_disponibles} cupos)`, t.id));
  }
  if (prev && candidatos.some((t) => t.id === prev)) {
    sel.value = prev;
  }
}

function renderTutorias() {
  const ul = $("lista-tutorias");
  ul.innerHTML = "";
  if (!estado.tutorias.length) {
    ul.append(elementoVacio("No hay tutorías registradas."));
    return;
  }
  for (const t of estado.tutorias) {
    const li = document.createElement("li");
    li.className = "list-item";
    const main = document.createElement("div");
    main.className = "item-main";
    const titulo = document.createElement("strong");
    titulo.textContent = `${t.materia_nombre} · ${t.estudiante_nombre}`;
    const meta = document.createElement("span");
    meta.className = "item-meta";
    meta.textContent = `Tutor: ${t.tutor_nombre} · Sesiones: ${t.total_sesiones} · Objetivo: ${t.objetivo}`;
    main.append(titulo, meta);

    const actions = document.createElement("div");
    actions.className = "item-actions";
    actions.append(crearBadge(t.estado, t.estado === "activa" ? "ok" : "media"));

    const btnSesiones = document.createElement("button");
    btnSesiones.type = "button";
    btnSesiones.className = "btn-small";
    btnSesiones.textContent = "Sesiones";
    btnSesiones.addEventListener("click", () => abrirDetalleTutoria(t.id));
    actions.append(btnSesiones);

    if (t.estado === "activa") {
      const btnFin = document.createElement("button");
      btnFin.type = "button";
      btnFin.className = "btn-small";
      btnFin.textContent = "Finalizar";
      btnFin.addEventListener("click", () => finalizarTutoria(t.id));
      actions.append(btnFin);
    }

    li.append(main, actions);
    ul.append(li);
  }
}

async function abrirDetalleTutoria(id) {
  try {
    const t = await api(`/tutorias/${id}`);
    estado.tutoriaActivaId = id;
    $("detalle-tutoria").hidden = false;
    $("detalle-titulo").textContent = `${t.materia_nombre} · ${t.estudiante_nombre}`;
    $("detalle-subtitulo").textContent = `Tutor: ${t.tutor_nombre} · Estado: ${t.estado} · Objetivo: ${t.objetivo}`;

    const ul = $("lista-sesiones");
    ul.innerHTML = "";
    if (!t.sesiones.length) {
      ul.append(elementoVacio("Aún no se han registrado sesiones para esta tutoría."));
    } else {
      for (const s of t.sesiones) {
        const li = document.createElement("li");
        li.className = "list-item";
        const main = document.createElement("div");
        main.className = "item-main";
        const titulo = document.createElement("strong");
        titulo.textContent = `${s.fecha} · ${s.tema}`;
        const meta = document.createElement("span");
        meta.className = "item-meta";
        meta.textContent = `Compromiso: ${s.compromiso}${s.observaciones ? ` · Nota: ${s.observaciones}` : ""}`;
        main.append(titulo, meta);
        li.append(main, crearBadge(`comprensión: ${s.comprension}`, s.comprension === "bajo" ? "alta" : "ok"));
        ul.append(li);
      }
    }
    $("form-sesion").querySelector("button").disabled = t.estado !== "activa";
  } catch (err) {
    mostrarMensaje(err.message, "error");
  }
}

async function finalizarTutoria(id) {
  try {
    await api(`/tutorias/${id}/finalizar`, { method: "PATCH" });
    mostrarMensaje("Tutoría finalizada y cupo del tutor liberado.");
    await cargarTodo();
    if (estado.tutoriaActivaId === id) {
      await abrirDetalleTutoria(id);
    }
  } catch (err) {
    mostrarMensaje(err.message, "error");
  }
}

async function cargarTutoriasFiltradas() {
  const params = new URLSearchParams();
  const mat = $("filtro-tuto-materia").value;
  const est = $("filtro-tuto-estado").value;
  if (mat) params.set("materia", mat);
  if (est) params.set("estado", est);
  const qs = params.toString() ? `?${params.toString()}` : "";
  const res = await api(`/tutorias${qs}`);
  estado.tutorias = res.tutorias;
  renderTutorias();
}

async function cargarTutoresFiltrados() {
  const mat = $("filtro-tutor-materia").value;
  const qs = mat ? `?materia=${encodeURIComponent(mat)}` : "";
  const res = await api(`/tutores${qs}`);
  renderTutores(res.tutores);
}

async function cargarTodo() {
  const [mRes, eRes, tRes, tuRes, alRes] = await Promise.all([
    api("/materias"),
    api("/estudiantes"),
    api("/tutores"),
    api("/tutorias"),
    api("/colmena/alertas"),
  ]);
  estado.materias = mRes.materias;
  estado.estudiantes = eRes.estudiantes;
  estado.tutores = tRes.tutores;
  estado.tutorias = tuRes.tutorias;
  estado.alertas = alRes.alertas;

  renderKpis();
  renderAlertas();
  renderMaterias();
  renderEstudiantes();
  renderTutores();
  renderTutorias();
}

document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => activarTab(btn.dataset.tab));
});

$("sel-tuto-materia").addEventListener("change", actualizarSelectTutoresParaMateria);
$("filtro-tuto-materia").addEventListener("change", cargarTutoriasFiltradas);
$("filtro-tuto-estado").addEventListener("change", cargarTutoriasFiltradas);
$("filtro-tutor-materia").addEventListener("change", cargarTutoresFiltrados);
$("btn-cerrar-detalle").addEventListener("click", () => {
  $("detalle-tutoria").hidden = true;
  estado.tutoriaActivaId = null;
});
$("btn-refrescar-alertas").addEventListener("click", cargarTodo);

$("btn-demo").addEventListener("click", async () => {
  try {
    const res = await api("/colmena/demo", { method: "POST" });
    mostrarMensaje(res.mensaje);
    await cargarTodo();
  } catch (err) {
    mostrarMensaje(err.message, "error");
  }
});

$("form-materia").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const datos = Object.fromEntries(new FormData(ev.target));
  try {
    await api("/materias", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(datos),
    });
    ev.target.reset();
    mostrarMensaje("Materia registrada en la colmena.");
    await cargarTodo();
  } catch (err) {
    mostrarMensaje(err.message, "error");
  }
});

$("form-estudiante").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const datos = Object.fromEntries(new FormData(ev.target));
  try {
    await api("/estudiantes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(datos),
    });
    ev.target.reset();
    mostrarMensaje("Estudiante registrado.");
    await cargarTodo();
  } catch (err) {
    mostrarMensaje(err.message, "error");
  }
});

$("form-tutor").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const fd = new FormData(ev.target);
  const materias = fd.getAll("materias");
  const payload = {
    nombre: fd.get("nombre"),
    materias,
    cupo_maximo: Number(fd.get("cupo_maximo")),
  };
  try {
    await api("/tutores", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    ev.target.reset();
    mostrarMensaje("Tutor (Parcero) registrado.");
    await cargarTodo();
  } catch (err) {
    mostrarMensaje(err.message, "error");
  }
});

$("form-tutoria").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const datos = Object.fromEntries(new FormData(ev.target));
  try {
    await api("/tutorias", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(datos),
    });
    ev.target.reset();
    mostrarMensaje("Tutoría asignada exitosamente.");
    await cargarTodo();
  } catch (err) {
    mostrarMensaje(err.message, "error");
  }
});

$("form-sesion").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  if (!estado.tutoriaActivaId) return;
  const datos = Object.fromEntries(new FormData(ev.target));
  try {
    await api(`/tutorias/${estado.tutoriaActivaId}/sesiones`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(datos),
    });
    ev.target.reset();
    $("sesion-fecha").value = new Date().toISOString().slice(0, 10);
    mostrarMensaje("Sesión de acompañamiento guardada.");
    await cargarTodo();
    await abrirDetalleTutoria(estado.tutoriaActivaId);
  } catch (err) {
    mostrarMensaje(err.message, "error");
  }
});

(async function iniciar() {
  $("sesion-fecha").value = new Date().toISOString().slice(0, 10);
  await revisarSalud();
  try {
    await cargarTodo();
  } catch (err) {
    mostrarMensaje(err.message, "error");
  }
})();
