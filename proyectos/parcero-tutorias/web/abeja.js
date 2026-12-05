/*
 * Abeja de la cabecera (decorativa).
 * Vuela en forma de ∞ por la franja de la marca y deja un rastro punteado.
 * No recibe clics, los lectores de pantalla la ignoran y respeta la opción
 * "reducir movimiento" del sistema.
 */
(function abejaCabecera() {
  const cabecera = document.querySelector(".topbar");
  const franja = document.querySelector(".topbar-inner");
  if (!cabecera || !franja) return;

  const VELOCIDAD = 110; // px por segundo
  const LARGO_RASTRO = 280; // px de rastro visible detrás de la abeja
  const PUNTOS_RUTA = 360; // más puntos = curva más suave
  const MARGEN_X = 40;
  const MARGEN_Y = 24;
  const INCLINACION_MAX = 28; // grados
  const ANCHO = 46;
  const ALTO = 38;

  // Dibujo con volumen: degradados para el cuerpo, la cabeza y las alas.
  const DIBUJO = `
    <defs>
      <radialGradient id="abeja-cuerpo" cx="0.38" cy="0.3" r="0.8">
        <stop offset="0" stop-color="#ffe7a1"/>
        <stop offset="0.4" stop-color="#f2a900"/>
        <stop offset="1" stop-color="#9a6500"/>
      </radialGradient>
      <radialGradient id="abeja-sombra" cx="0.4" cy="0.35" r="0.75">
        <stop offset="0.55" stop-color="#000" stop-opacity="0"/>
        <stop offset="1" stop-color="#000" stop-opacity="0.35"/>
      </radialGradient>
      <radialGradient id="abeja-cabeza" cx="0.35" cy="0.3" r="0.8">
        <stop offset="0" stop-color="#7a7a7a"/>
        <stop offset="0.5" stop-color="#2e2e2e"/>
        <stop offset="1" stop-color="#101010"/>
      </radialGradient>
      <linearGradient id="abeja-ala" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#ffffff" stop-opacity="0.95"/>
        <stop offset="1" stop-color="#d6ecff" stop-opacity="0.5"/>
      </linearGradient>
      <clipPath id="abeja-recorte"><ellipse cx="-3" cy="4" rx="14" ry="10.5"/></clipPath>
    </defs>
    <g class="bee-body">
      <g class="bee-wing bee-wing--back">
        <ellipse cx="-6" cy="-9" rx="6.5" ry="10" transform="rotate(-28 -6 -9)"
          fill="url(#abeja-ala)" stroke="#fff" stroke-opacity="0.7" stroke-width="0.6"/>
      </g>
      <path d="M-16.5 2.5 -22.5 5l6 2.5z" fill="#1e1e1e" stroke="#fff8ec" stroke-opacity="0.35" stroke-width="0.5"/>
      <ellipse cx="-3" cy="4" rx="14" ry="10.5" fill="url(#abeja-cuerpo)"/>
      <g clip-path="url(#abeja-recorte)" fill="#1e1e1e">
        <path d="M-10 -8q-3 12 0 24h4.5q-3-12 0-24z"/>
        <path d="M-1 -8q-3 12 0 24h4.5q-3-12 0-24z"/>
      </g>
      <ellipse cx="-3" cy="4" rx="14" ry="10.5" fill="url(#abeja-sombra)"/>
      <ellipse cx="-7" cy="-1.5" rx="5" ry="2.2" fill="#fff" opacity="0.45"/>
      <path d="M13 -4.5q1-6 5-8.5M10.5 -4.5q-0.5-6 2-9.5" fill="none" stroke="#d9cbb0" stroke-width="1.1" stroke-linecap="round"/>
      <circle cx="18.2" cy="-13" r="1.5" fill="#d9cbb0"/>
      <circle cx="12.6" cy="-14.2" r="1.4" fill="#d9cbb0"/>
      <circle cx="12.5" cy="2" r="7" fill="url(#abeja-cabeza)" stroke="#fff8ec" stroke-opacity="0.35" stroke-width="0.6"/>
      <ellipse cx="10.3" cy="-1.5" rx="2.2" ry="1.2" fill="#fff" opacity="0.3"/>
      <circle cx="15" cy="0.5" r="2.4" fill="#fff"/>
      <circle cx="15.7" cy="0.6" r="1.25" fill="#111"/>
      <circle cx="16.1" cy="0.1" r="0.45" fill="#fff"/>
      <path d="M14.5 5.2q1.6 1.1 3-0.2" fill="none" stroke="#f2a900" stroke-width="0.8" stroke-linecap="round"/>
      <g class="bee-wing bee-wing--front">
        <ellipse cx="1" cy="-10" rx="7" ry="11" transform="rotate(18 1 -10)"
          fill="url(#abeja-ala)" stroke="#fff" stroke-opacity="0.7" stroke-width="0.6"/>
      </g>
    </g>`;

  const capa = document.createElement("div");
  capa.className = "bee-flight";
  capa.setAttribute("aria-hidden", "true");
  capa.innerHTML = `
    <svg class="bee-trail">
      <defs>
        <mask id="abeja-ventana" maskUnits="userSpaceOnUse"><path class="bee-trail-window"/></mask>
      </defs>
      <path class="bee-trail-path" mask="url(#abeja-ventana)"/>
    </svg>
    <svg class="bee" viewBox="-24 -22 48 40" width="${ANCHO}" height="${ALTO}">${DIBUJO}</svg>`;
  cabecera.prepend(capa);

  const lienzo = capa.querySelector(".bee-trail");
  const ruta = capa.querySelector(".bee-trail-path");
  const ventana = capa.querySelector(".bee-trail-window");
  const abeja = capa.querySelector(".bee");
  const cuerpo = capa.querySelector(".bee-body");

  let largo = 0;
  let rastro = 0;
  let recorrido = 0;
  let inclinacion = 0;
  let ultimo = null;

  /** Traza el ∞ con el tamaño actual de la cabecera. */
  function construirRuta() {
    const ancho = cabecera.clientWidth;
    const alto = franja.offsetHeight;
    capa.style.height = `${alto}px`;
    lienzo.setAttribute("width", ancho);
    lienzo.setAttribute("height", alto);

    const cx = ancho / 2;
    const cy = alto / 2;
    const ax = Math.max(cx - MARGEN_X, 40);
    const ay = Math.max(cy - MARGEN_Y, 12);

    const puntos = [];
    for (let i = 0; i <= PUNTOS_RUTA; i++) {
      const t = (i / PUNTOS_RUTA) * Math.PI * 2;
      puntos.push(`${(cx + ax * Math.sin(t)).toFixed(1)} ${(cy + ay * Math.sin(2 * t)).toFixed(1)}`);
    }
    const d = `M${puntos.join("L")}`;

    const avance = largo ? recorrido / largo : 0.08;
    ruta.setAttribute("d", d);
    ventana.setAttribute("d", d);
    largo = ruta.getTotalLength();
    recorrido = avance * largo;
    rastro = Math.min(LARGO_RASTRO, largo * 0.35);
    ventana.style.strokeDasharray = `${rastro} ${largo - rastro}`;
  }

  /** Ubica la abeja en la ruta, mirando hacia donde vuela. */
  function pintar(segundos) {
    const p = ruta.getPointAtLength(recorrido);
    const q = ruta.getPointAtLength((recorrido + 2) % largo);
    const haciaIzquierda = q.x < p.x;

    let objetivo = (Math.atan2(q.y - p.y, q.x - p.x) * 180) / Math.PI;
    if (haciaIzquierda) objetivo -= 180;
    if (objetivo > 180) objetivo -= 360;
    if (objetivo < -180) objetivo += 360;
    objetivo = Math.max(-INCLINACION_MAX, Math.min(INCLINACION_MAX, objetivo));

    // Suaviza la inclinación para que los giros no se vean bruscos.
    inclinacion += (objetivo - inclinacion) * Math.min(1, segundos * 6);

    abeja.style.transform =
      `translate(${p.x - ANCHO / 2}px, ${p.y - ALTO / 2}px) rotate(${inclinacion.toFixed(2)}deg)`;
    cuerpo.classList.toggle("is-left", haciaIzquierda);
    ventana.style.strokeDashoffset = `${rastro - recorrido}`;
  }

  function cuadro(ahora) {
    const segundos = ultimo === null ? 0 : Math.min((ahora - ultimo) / 1000, 0.05);
    ultimo = ahora;
    recorrido = (recorrido + VELOCIDAD * segundos) % largo;
    pintar(segundos);
    requestAnimationFrame(cuadro);
  }

  construirRuta();

  const sinMovimiento = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (sinMovimiento) {
    // Abeja quieta y sin rastro.
    ventana.style.strokeDasharray = `0 ${largo}`;
    inclinacion = 0;
    pintar(1);
    new ResizeObserver(() => {
      construirRuta();
      ventana.style.strokeDasharray = `0 ${largo}`;
      pintar(1);
    }).observe(franja);
    return;
  }

  new ResizeObserver(construirRuta).observe(franja);
  requestAnimationFrame(cuadro);
})();
