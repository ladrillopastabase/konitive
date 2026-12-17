/* RASTREO DE HÁMSTERS: tablero 4×3, desplazamientos animados y selección de dos casillas. */
"use strict";

const LADOS_RASTREO = ["izquierda", "derecha", "arriba", "abajo"];
const CLASES_ENTRADA = LADOS_RASTREO.map((lado) => `rastreo-entrada-${lado}`);

// Un desplazamiento a la vez: animar() cancela el temporizador anterior y
// detenerTimers() retira cualquier clase o sprite que haya quedado.
// Gato pixel-art (12×11), mismo formato que HAMSTER_PIXELES: orejas en punta.
const GATO_PIXELES = [
  "O..........O",
  "OO........OO",
  "OFO......OFO",
  "OFFOOOOOOFFO",
  "OFFFFFFFFFFO",
  "OFEFFFFFFEFO",
  "OFEFFFFFFEFO",
  "OFFFFNNFFFFO",
  "OFFFBBBBFFFO",
  ".OFFFBBFFFO.",
  "..OOOOOOOO..",
];
const GATO_SVG =
  '<svg viewBox="0 0 12 11" shape-rendering="crispEdges" aria-hidden="true">' +
  GATO_PIXELES.flatMap((fila, y) =>
    [...fila].map((c, x) => (HAMSTER_COLOR[c] ? `<rect x="${x}" y="${y}" width="1.02" height="1.02" fill="${HAMSTER_COLOR[c]}"/>` : ""))
  ).join("") +
  "</svg>";
const GATO_PELAJE = ["#6b7079", "#d4d7dc"];

function dibujoRastreo(hamster) {
  const [pelo, panza] = hamster ? PELAJES[0] : GATO_PELAJE;
  return `<span class="rastreo-ave" style="--pelo:${pelo};--panza:${panza}">${hamster ? AVE_SVG : GATO_SVG}</span>`;
}

// Una oleada son tres pasos de casilla de igual duración (movimiento.duracion):
// 1) el que entra se acerca desde PASOS_FUERA_RASTREO casillas afuera hasta el
// borde, 2) empuja y la línea se desliza con él, 3) el del otro extremo se
// aleja la misma distancia. Todo a velocidad constante.
const PASOS_FUERA_RASTREO = 2;

const AnimationController = {
  temporizador: null,
  sprites: [],
  detener() {
    if (this.temporizador) clearTimeout(this.temporizador);
    this.temporizador = null;
    this.sprites.forEach(([sprite, animacion]) => {
      animacion.cancel();
      sprite.remove();
    });
    this.sprites = [];
    $("contenido")?.querySelectorAll(".rastreo-casilla").forEach((celda) => {
      CLASES_ENTRADA.forEach((clase) => celda.classList.remove(clase));
    });
  },
  animar(movimiento) {
    this.detener();
    if (!movimiento || !LADOS_RASTREO.includes(movimiento.lado)) return;
    const tablero = $("rastreo-tablero");
    if (!tablero) return;
    const duracion = Math.max(0, Number(movimiento.duracion) || 0);
    // La línea se desliza en el paso del medio: espera a que llegue el que entra.
    const acercarse = duracion * (PASOS_FUERA_RASTREO - 1);
    tablero.style.setProperty("--rastreo-duracion", `${duracion}s`);
    tablero.style.setProperty("--rastreo-retraso", `${acercarse}s`);
    const linea = Number(movimiento.linea);
    const clase = `rastreo-entrada-${movimiento.lado}`;
    const horizontal = movimiento.lado === "izquierda" || movimiento.lado === "derecha";
    const celdas = [...tablero.querySelectorAll(".rastreo-casilla")];
    const afectadas = celdas.filter((_, i) =>
      horizontal ? Math.floor(i / 4) === linea : i % 4 === linea
    );
    afectadas.forEach((celda) => celda.classList.add(clase));
    this.temporizador = setTimeout(() => {
      afectadas.forEach((celda) => celda.classList.remove(clase));
      this.temporizador = null;
    }, (acercarse + duracion) * 1000);
    if (duracion <= 0 || typeof tablero.animate !== "function") return;
    // Una oleada: entra uno por el borde (el hámster que salió antes, o un
    // gato) y empuja la línea; el del otro extremo sale. Todo a paso constante.
    const indices = afectadas.map((celda) => celdas.indexOf(celda));
    if (movimiento.lado === "derecha" || movimiento.lado === "abajo") indices.reverse();
    const entrada = indices[0];
    const salida = indices[indices.length - 1];
    const entraHamster = Array.isArray(movimiento.entran) && movimiento.entran.includes(entrada);
    const saleHamster = movimiento.salida === salida;
    this.animarSalida(tablero, celdas[salida], movimiento.lado, duracion, saleHamster);
    this.animarEntrada(tablero, celdas[entrada], movimiento.lado, duracion, entraHamster);
  },
  sprite(tablero, celda, fotogramas, duracion, hamster, retraso = 0) {
    const sprite = document.createElement("span");
    sprite.className = "rastreo-hamster";
    sprite.innerHTML = dibujoRastreo(hamster);
    // En % del tablero: si el tablero cambia de tamaño (barra del navegador
    // en el celular), el sprite sigue sobre su casilla.
    const pct = (valor, total) => `${(100 * valor / total).toFixed(3)}%`;
    sprite.style.left = pct(celda.offsetLeft, tablero.clientWidth);
    sprite.style.top = pct(celda.offsetTop, tablero.clientHeight);
    sprite.style.width = pct(celda.offsetWidth, tablero.clientWidth);
    sprite.style.height = pct(celda.offsetHeight, tablero.clientHeight);
    tablero.appendChild(sprite);
    const animacion = sprite.animate(fotogramas, {
      duration: duracion * 1000, delay: retraso * 1000, fill: "both", easing: "linear",
    });
    const par = [sprite, animacion];
    this.sprites.push(par);
    animacion.finished.then(() => {
      sprite.remove();
      this.sprites = this.sprites.filter((p) => p !== par);
    }).catch(() => {});
  },
  // desplazar(n): transform de n casillas en el sentido del empuje. Un paso es
  // el ancho (o alto) del sprite, que es el de la casilla, más el hueco.
  empuje(tablero, lado) {
    const hueco = parseFloat(getComputedStyle(tablero).columnGap) || 0;
    const [x, y] = { izquierda: [1, 0], derecha: [-1, 0], arriba: [0, 1], abajo: [0, -1] }[lado];
    const eje = (signo, n) => `calc(${signo * n * 100}% + ${signo * n * hueco}px)`;
    return (n) => `translate(${eje(x, n)}, ${eje(y, n)})`;
  },
  reducido: () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches,
  // El del extremo espera en su casilla hasta que la línea lo empuja y se
  // aleja PASOS_FUERA_RASTREO casillas, desvaneciéndose al final.
  animarSalida(tablero, origen, lado, duracion, hamster) {
    const desplazar = this.empuje(tablero, lado);
    const lejos = PASOS_FUERA_RASTREO;
    const retraso = duracion * (lejos - 1);
    const fotogramas = this.reducido()
      ? [{ opacity: 1 }, { opacity: 0 }]
      : [
          { transform: desplazar(0), opacity: 1 },
          { transform: desplazar(lejos - .5), opacity: 1, offset: (lejos - .5) / lejos },
          { transform: desplazar(lejos), opacity: 0 },
        ];
    this.sprite(tablero, origen, fotogramas, duracion * lejos, hamster, retraso);
  },
  // El que entra viene desde PASOS_FUERA_RASTREO casillas afuera, empuja hasta
  // su casilla, se queda a la vista mientras el otro se aleja y se tapa con «?».
  animarEntrada(tablero, destino, lado, duracion, hamster) {
    const desplazar = this.empuje(tablero, lado);
    const lejos = PASOS_FUERA_RASTREO;
    // Dura lo mismo que la oleada entera: acercarse, empujar y que el otro se aleje.
    const pasos = lejos * 2 - 1;
    const total = duracion * pasos;
    const llegada = lejos / pasos;
    const fotogramas = this.reducido()
      ? [{ opacity: 0 }, { opacity: 1, offset: llegada }, { opacity: 0 }]
      : [
          { transform: desplazar(-lejos), opacity: 0 },
          { transform: desplazar(.5 - lejos), opacity: 1, offset: .5 / pasos },
          { transform: desplazar(0), opacity: 1, offset: llegada },
          { transform: desplazar(0), opacity: 1, offset: .85 },
          { transform: desplazar(0), opacity: 0 },
        ];
    this.sprite(tablero, destino, fotogramas, total, hamster);
  },
};

LIMPIEZAS.push(() => AnimationController.detener());

/* ---------- Rastreo de hámsters: tablero, fases y selección ---------- */
const FASES_RASTREO = {
  observacion: "FASE 01 · OBSERVA",
  movimiento: "FASE 02 · SIGUE LAS CASILLAS",
  identificacion: "FASE 03 · SEÑALA DOS HÁMSTERS",
};

function tableroRastreoHtml({ valores, mostrarAves, interactiva, seleccion = [], marcas = {} }) {
  return `<div class="rastreo-tablero" id="rastreo-tablero">${Array.from({ length: 12 }, (_, i) => {
    const valor = mostrarAves && Array.isArray(valores) ? valores[i] : null;
    // Los hámsters (PELAJES[0]) y los gatos llenan el resto de casillas.
    const contenido = valor ? dibujoRastreo(valor !== "G") : "?";
    const clases = [
      "rastreo-casilla",
      seleccion.includes(i) ? "seleccionada" : "",
      marcas[i] || "",
    ].filter(Boolean).join(" ");
    return `<button type="button" class="${clases}" data-celda="${i}" ${interactiva ? "" : "disabled"}>${contenido}</button>`;
  }).join("")}</div>`;
}

function mostrarRastreo(msg, fase) {
  detenerTimers();
  const kicker = (FASES_RASTREO[fase] || FASES_RASTREO.movimiento) +
    (msg.dificultad ? ` · ${String(msg.dificultad).toUpperCase()}` : "");
  if (esMandoFiesta()) {
    if (fase === "identificacion") {
      $("etiqueta-ronda").textContent = `RONDA ${String(msg.ronda || 0).padStart(2, "0")}`;
      $("titulo-juego").textContent = "RASTREO DE HÁMSTERS";
      $("contenido").innerHTML = panelAmplio(
        `<p class="kicker">${kicker}</p>`,
        '<p class="rastreo-mando-pista">ELIGE DOS NÚMEROS</p>',
        `<div class="rastreo-numeros">${Array.from({ length: 12 }, (_, i) =>
          `<button type="button" class="rastreo-numero" data-celda="${i}">${i + 1}</button>`).join("")}</div>`,
        "respuesta-rastreo rastreo-mando"
      );
      configurarSeleccionRastreo(msg);
      return;
    }
    mostrarEspera(
      "MIRA LA PANTALLA",
      fase === "observacion" ? "¡OBSERVA!" : "¡SIGUE LAS CASILLAS!",
      "El tablero aparece solo en la pantalla del anfitrión."
    );
    return;
  }

  const pantalla = esPantallaFiesta();
  const observa = fase === "observacion";
  const interactiva = fase === "identificacion" && !pantalla;
  const abajo =
    (msg.duracion ? '<div class="barra-tiempo"><div id="barra-tiempo"></div></div>' : "");
  $("contenido").innerHTML = panelAmplio(
    `<p class="kicker">${kicker}</p>`,
    tableroRastreoHtml({ valores: msg.tablero || [], mostrarAves: observa, interactiva }),
    abajo,
    `respuesta-rastreo rastreo-${fase}${pantalla ? " pantalla-espectadora" : ""}`
  );
  if (interactiva) configurarSeleccionRastreo(msg);
  if (msg.duracion) barraTiempo(msg.duracion);
}

function configurarSeleccionRastreo(msg) {
  const botones = [...$("contenido").querySelectorAll("[data-celda]")];
  let elegidas = 0;
  // Cada toque viaja solo: el servidor responde al instante si había hámster.
  botones.forEach((boton) => {
    boton.addEventListener("click", () => {
      if (elegidas >= 2 || boton.disabled) return;
      elegidas += 1;
      boton.disabled = true;
      boton.classList.add("seleccionada");
      if (elegidas === 2) botones.forEach((b) => (b.disabled = true));
      enviar({ type: "rastreo_answer", ronda: msg.ronda, celda: Number(boton.dataset.celda) });
    });
  });
}

function marcarToqueRastreo(msg) {
  const boton = $("contenido")?.querySelector(`[data-celda="${Number(msg.celda)}"]`);
  if (boton) {
    boton.classList.remove("seleccionada");
    boton.classList.add(msg.acierto ? "acierto" : "fallo");
    if (boton.classList.contains("rastreo-casilla")) boton.innerHTML = dibujoRastreo(msg.acierto);
  }
  if (msg.completa) aviso(msg.aciertos === 2 ? "¡LOS DOS HÁMSTERS!" : `${msg.aciertos || 0} DE 2 · BIEN`);
}

function mostrarResultadoRastreo(msg) {
  detenerTimers();
  const posiciones = Object.values(msg.reto?.final || {});
  const seleccion = Array.isArray(msg.seleccion) ? msg.seleccion : [];
  const marcas = {};
  seleccion.forEach((i) => (marcas[i] = posiciones.includes(i) ? "acierto" : "fallo"));
  const valores = Array.from({ length: 12 }, (_, i) => (posiciones.includes(i) ? "h" : "G"));
  $("contenido").innerHTML = panelAmplio(
    `<p class="kicker">RASTREO DE HÁMSTERS · RONDA ${String(msg.ronda || 0).padStart(2, "0")}</p>`,
    tableroRastreoHtml({ valores, mostrarAves: true, interactiva: false, seleccion, marcas }),
    `<p class="pista">Los hámsters y los gatos al descubierto; el contorno señala tu elección.</p>
     <div class="rastreo-metricas">
       <div><b>${Number(msg.aciertos) || 0} / 2</b><span>ACIERTOS</span></div>
       <div><b>${Number(msg.precision) || 0}%</b><span>PRECISIÓN</span></div>
       <div><b>${numero(msg.puntuacion)}</b><span>PUNTUACIÓN</span></div>
     </div>`,
    "respuesta-rastreo resultado-rastreo"
  );
}

registrarMensajes({
  rastreo_countdown: (msg) =>
    mostrarCuentaPrevia(msg, {
      kicker: `FASE 01 · PREPARA LA VISTA · ${String(msg.dificultad || "facil").toUpperCase()}`,
      pie: "RASTREA DOS HÁMSTERS",
      glifo: "◎",
    }),
  rastreo_show: (msg) => mostrarRastreo(msg, "observacion"),
  rastreo_hide: (msg) => {
    AnimationController.detener();
    mostrarRastreo(msg, "movimiento");
  },
  rastreo_move: (msg) => AnimationController.animar(msg),
  rastreo_write: (msg) => mostrarRastreo(msg, "identificacion"),
  rastreo_feedback: (msg) => {
    if (msg.pid === yoId) marcarToqueRastreo(msg);
  },
  rastreo_result: (msg) => {
    if (!resultadoSoloEnPantalla()) mostrarResultadoRastreo(msg);
  },
  rastreo_over: avisarFinPrueba,
});
