/* CONTAR GENTE: cae una casa sobre 2 o 3 personas y, en oleadas, entra gente
   por la izquierda y sale por la derecha. Hay que decir cuántos quedan dentro. */
"use strict";

const PERSONA_SVG = `<svg viewBox="0 0 20 40" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round">
  <circle cx="10" cy="6" r="4.5"/><path d="M10 11v15M3 21l7-6 7 6M10 26l-6 12M10 26l6 12"/></g></svg>`;
const CASA_SVG = `<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
  <path d="M8 42h84v58H8z" fill="var(--papel-oscuro)"/>
  <path d="M40 64h20v36H40z" fill="var(--papel-claro)"/>
  <path d="M8 42v58h84V42M40 100V64h20v36" fill="none" stroke="var(--tinta)"
    stroke-width="2.5" vector-effect="non-scaling-stroke"/>
  <path d="M3 42 50 3l47 39z" fill="var(--rosa)" stroke="var(--tinta)" stroke-width="2.5"
    stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>`;

function personasGenteHtml(cantidad) {
  return `<div class="gente-persona">${PERSONA_SVG}</div>`.repeat(Math.max(0, cantidad));
}

// Campo con la casa en el suelo. Con «total» la casa se levanta y se ve quién quedó.
function campoGenteHtml(total = null) {
  const abierta = total !== null;
  return `<div class="campo-gente ${abierta ? "abierta" : ""}" id="campo-gente">
    ${abierta ? `<div class="gente-dentro">${personasGenteHtml(Math.min(total, 30))}</div>` : ""}
    <div class="gente-casa">${CASA_SVG}</div>
  </div>`;
}

// Todo es desplazamiento horizontal (transform), con los tiempos que manda el servidor.
function animarGente(msg) {
  const campo = $("campo-gente");
  if (!campo) return;
  const ancho = campo.clientWidth;
  const ms = (s) => Math.max(0, Number(s) || 0) * 1000;
  const en = (fraccion) => `translateX(${(fraccion * ancho).toFixed(1)}px) translateX(-50%)`;
  const persona = (fraccion, andando) => {
    const el = document.createElement("div");
    el.className = `gente-persona suelta${andando ? " andando" : ""}`;
    el.innerHTML = PERSONA_SVG;
    el.style.transform = en(fraccion);
    campo.appendChild(el);
    return el;
  };

  const inicial = Math.min(3, Math.max(0, Number(msg.inicial) || 0));
  for (let i = 0; i < inicial; i++) persona(0.5 + (i - (inicial - 1) / 2) * 0.08, false);

  // La casa cae desde arriba del campo y tapa a los de dentro.
  campo.querySelector(".gente-casa").animate(
    [{ transform: "translateX(-50%) translateY(-220%)" }, { transform: "translateX(-50%) translateY(0)" }],
    { delay: ms(msg.intro), duration: ms(msg.caida), easing: "ease-in", fill: "backwards" }
  );

  // Cada oleada: los que entran van del borde izquierdo a la casa y los que
  // salen, de la casa al borde derecho, al mismo tiempo y algo escalonados.
  const paso = Number(msg.paso) || 1.5;
  const comienzo = ms(msg.intro) + ms(msg.caida);
  const andar = (desde, hasta, retraso) =>
    persona(hasta, true).animate(
      [{ transform: en(desde), opacity: 1 }, { transform: en(hasta), opacity: 1 }],
      { delay: retraso, duration: ms(paso * 0.65), easing: "linear", fill: "forwards" }
    );
  (Array.isArray(msg.oleadas) ? msg.oleadas : []).forEach((oleada, i) => {
    const inicio = comienzo + ms(paso * i);
    const escalon = (j) => inicio + ms(paso * 0.15 * j);
    for (let j = 0; j < Math.min(5, Number(oleada.entran) || 0); j++) {
      andar(-0.08, 0.5 + (j % 2 ? 0.03 : -0.03), escalon(j));
    }
    for (let j = 0; j < Math.min(5, Number(oleada.salen) || 0); j++) {
      andar(0.5, 1.08, escalon(j));
    }
  });
}

registrarMini("gente", {
  // Mientras se responde, la pantalla deja la casa cerrada a la vista.
  visual: () => campoGenteHtml(),
  estimulo(msg) {
    return [this.visual(msg), '<div class="barra-tiempo"><div id="barra-tiempo"></div></div>'];
  },
  alMostrar: animarGente,
  respuesta(msg, mando) {
    $("contenido").innerHTML = panelAmplio(
      `<p class="kicker">${mando ? "MIRA LA PANTALLA · CONTAR GENTE" : `CONTAR GENTE · ${etiquetaRonda(msg)}`}</p>`,
      mando ? miraPantallaHtml("¿CUÁNTOS HAY DENTRO?") : this.visual(msg),
      `<p class="pista">¿CUÁNTOS HAY DENTRO?</p>
      ${STEPPER_HTML}
      <button id="btn-responder" class="boton rojo">CONFIRMAR</button>
      <div class="mini-progreso" id="mini-progreso"></div>`,
      "respuesta-gente"
    );
    stepperConteo((valor) => enviar({ type: "gente_answer", ronda: msg.ronda, respuesta: valor }));
  },
  correcta: (reto) => `${campoGenteHtml(Number(reto.total) || 0)}
    <div class="mini-respuesta">DENTRO HABÍA <b>${numero(reto.total || 0)} ${reto.total === 1 ? "PERSONA" : "PERSONAS"}</b></div>`,
});
