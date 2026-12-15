/* PIEDRA · PAPEL · TIJERA: elegir la mano que gane o pierda según la consigna. */
"use strict";

// Manos en pixel art: "o" es piel, "#" una línea interior; el contorno se
// dibuja solo alrededor de la piel.
const MANOS_PIXEL = {
  piedra: [
    "................",
    "................",
    "................",
    "...oo#oo#oo#oo..",
    "..ooo#oo#oo#ooo.",
    "..ooo#oo#oo#ooo.",
    "..o###########o.",
    "..ooooooooo#ooo.",
    "..ooooooooo#ooo.",
    "..o#########ooo.",
    "...ooooooooooo..",
    "....oooooooooo..",
    "....oooooooooo..",
    "................",
    "................",
    "................",
  ],
  papel: [
    "................",
    ".....oo.oo......",
    "..oo.oo.oo.oo...",
    "..oo.oo.oo.oo...",
    "..oo.oo.oo.oo...",
    "..oo.oo.oo.oo...",
    "..oo.oo.oo.oo...",
    "..oooooooooo..o.",
    "..oooooooooo.oo.",
    "..ooooooooooooo.",
    "..oooooooooooo..",
    "..ooooooooooo...",
    "...oooooooooo...",
    "...oooooooooo...",
    "................",
    "................",
  ],
  tijera: [
    "................",
    "..oo......oo....",
    "..oo......oo....",
    "...oo....oo.....",
    "...oo....oo.....",
    "....oo..oo......",
    "....oo..oo......",
    "...ooooooooo....",
    "...ooooooo#oo...",
    "...ooooooo#oo...",
    "...ooooooooooo..",
    "...oooooooooo...",
    "....oooooooo....",
    "....oooooooo....",
    "................",
    "................",
  ],
};

function manoPixel(mano) {
  const filas = MANOS_PIXEL[mano] || [];
  const piel = (x, y) => (filas[y] || "")[x] === "o";
  let tinta = "", relleno = "";
  filas.forEach((fila, y) => [...fila].forEach((c, x) => {
    const pixel = `M${x} ${y}h1v1h-1z`;
    if (c === "o") relleno += pixel;
    else if (c === "#" || piel(x - 1, y) || piel(x + 1, y) || piel(x, y - 1) || piel(x, y + 1)) tinta += pixel;
  }));
  return `<svg class="ppt-mano" viewBox="0 0 16 16" shape-rendering="crispEdges" aria-hidden="true">` +
    `<path fill="var(--tinta)" d="${tinta}"/><path fill="var(--rosa)" d="${relleno}"/></svg>`;
}

registrarMini("ppt", {
  visual(datos) {
    if (!datos.rival) return "";
    const gana = datos.objetivo === "ganar";
    return `<div class="ppt-visual">
      <div class="ppt-rival" role="img" aria-label="Rival: ${escapeHtml(datos.rival)}">RIVAL${manoPixel(datos.rival)}</div>
      <div class="ppt-consigna ${gana ? "ppt-ganar" : "ppt-perder"}">${gana ? "GANAR" : "PERDER"}</div>
    </div>`;
  },
  estimulo(msg) {
    return [this.visual(msg), '<p class="pista">¡ELIGE!</p>'];
  },
  respuesta(msg, mando) {
    // En FIESTA el mando solo recibe {"mira": true}: la mano del rival y la
    // consigna viven en la pantalla del anfitrión. En INDIVIDUAL llegan en el
    // ppt_write y se muestran aquí mismo.
    $("contenido").innerHTML = panelAmplio(
      '<p class="kicker">ELIGE LA MANO QUE CUMPLA LA CONSIGNA</p>',
      mando ? miraPantallaHtml("MIRA LA PANTALLA · ELIGE TU MANO") : this.visual(msg),
      `<p class="pista">${mando ? "ELIGE TU MANO" : "ELIGE LA MANO"}</p>
      <div class="ppt-botones">
        ${["piedra", "papel", "tijera"].map((mano) =>
          `<button type="button" class="boton ppt-opcion" data-mano="${mano}" aria-label="${mano}">${manoPixel(mano)}</button>`
        ).join("")}
      </div>
      <div class="mini-progreso" id="mini-progreso"></div>`,
      "respuesta-ppt"
    );
    opcionesUnicas("ppt", "mano", msg.ronda);
  },
  correcta(reto) {
    const gana = reto.objetivo === "ganar";
    return `<div class="mini-respuesta ppt-respuesta">
      <div class="ppt-rival" aria-label="Rival: ${escapeHtml(reto.rival || "")}">RIVAL${manoPixel(reto.rival)}</div>
      <div class="ppt-consigna ${gana ? "ppt-ganar" : "ppt-perder"}">${gana ? "GANAR" : "PERDER"}</div>
      <div class="ppt-rival" aria-label="Mano correcta: ${escapeHtml(reto.esperado || "")}">CORRECTA${manoPixel(reto.esperado)}</div>
    </div>`;
  },
});
