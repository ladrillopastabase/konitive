"""Servidor de Konitive: salas, conexiones y despacho de mensajes.

Arrancar con::

    python servidor.py

El arbitraje de cada juego vive en el paquete ``arbitro``.
"""
from __future__ import annotations

import io
import json
import time
import traceback
import uuid
from pathlib import Path

import qrcode
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from qrcode.image.svg import SvgPathImage

from juego.catalogo import CATALOGO
from juego.minijuegos import JUEGOS_ESCRITURA, JUEGOS_MINI
from arbitro.nucleo import (
    JUEGOS_FIESTA,
    Jugador,
    Sala,
    SalirSala,
    difundir_rol,
    emitir_podium,
    emitir_progreso_vivo,
    filas_avance_respuestas,
    ip_local,
    lanzar,
    leer_ajustes_fiesta,
    RONDAS_FIESTA,
    RONDAS_INDIVIDUAL_DEFECTO,
    nuevo_codigo,
    participantes,
    salas,
)
from arbitro.clasico import (
    ESCRITURA,
    bucle_partida,
    difundir_conteos,
    procesar_caracter,
)
from arbitro.cajas import bucle_cajas
from arbitro.operaciones import bucle_operaciones
from arbitro.minijuegos import manejar_respuesta_mini
from arbitro.rastreo import manejar_respuesta_rastreo
from arbitro.sesiones import bucle_fiesta, bucle_individual


BASE = Path(__file__).parent
ESTATICO = BASE / "static"
MAX_MANDOS = 8
# Tope de salas abiertas a la vez: evita que alguien llene la memoria creando
# salas en bucle si el servidor queda expuesto a Internet.
MAX_SALAS = 200
TIPOS_RESPUESTA_MINI = {
    **{f"{j}_answer": j for j in JUEGOS_MINI if j not in JUEGOS_ESCRITURA},
    **{f"{j}_digit": j for j in JUEGOS_ESCRITURA},
}
# Botón «otra tanda» de los modos de una persona: mensaje -> (modo, bucle).
REINICIOS = {
    "cajas_restart": ("cajas", bucle_cajas),
    "operaciones_restart": ("operaciones", bucle_operaciones),
    "individual_restart": ("individual", bucle_individual),
}
PUERTO = 6767
app = FastAPI(title="Konitive - Laboratorio de Atención")
app.mount("/static", StaticFiles(directory=ESTATICO), name="static")
# El CSS y el JS pesan ~200 KB sin comprimir; con gzip bajan a menos de una cuarta parte.
app.add_middleware(GZipMiddleware, minimum_size=1000)


@app.middleware("http")
async def sin_cache(request, siguiente):
    """Que el navegador (y Cloudflare) revaliden siempre: nada de JS viejo con HTML nuevo."""
    respuesta = await siguiente(request)
    respuesta.headers["Cache-Control"] = "no-cache"
    return respuesta


async def manejar_mensaje(sala: Sala, jugador: Jugador, mensaje: dict) -> None:
    tipo = mensaje.get("type")

    if tipo == "start":
        if (
            jugador.id != sala.host_id
            or sala.fase != "lobby"
            or sala.tarea is not None
        ):
            return
        # La sala de dos también juega una lista con podio; sin "juegos" queda
        # el duelo clásico de HÁMSTERS y PALABRAS al mejor de 3.
        con_lista = sala.modo == "fiesta" or "juegos" in mensaje
        if sala.modo != "fiesta" and len(sala.jugadores) < 2:
            return
        if con_lista:
            # Lista de juegos y ajustes del lobby; "juego" suelto sigue valiendo.
            juegos = mensaje.get("juegos")
            if juegos is None and mensaje.get("juego") is not None:
                juegos = [mensaje.get("juego")]
            lista, ajustes = leer_ajustes_fiesta(juegos, mensaje.get("ajustes"))
            if not lista or not participantes(sala):
                return
            sala.juegos_fiesta = lista
            sala.ajustes_fiesta = ajustes
        sala.reiniciar_marcador()
        sala.juego_fiesta = None
        sala.cancelada = False
        sala.evento_cancelar.clear()
        sala.fase = "jugando"
        if con_lista:
            sala.tarea = lanzar(bucle_fiesta(sala))
        else:
            sala.tarea = lanzar(bucle_partida(sala))

    elif tipo == "finish_fiesta":
        if (
            sala.modo in ("fiesta", "partida")
            and not sala.practica
            and jugador.id == sala.host_id
            and sala.fase == "lobby"
            and sala.tarea is None
        ):
            await emitir_podium(sala, final=True)

    elif tipo == "restart":
        if sala.fase == "fin" and jugador.id == sala.host_id:
            sala.tarea = None
            sala.fase = "lobby"
            if sala.modo == "fiesta":
                jugadores = sala.nombres()
                await difundir_rol(
                    sala,
                    "pantalla",
                    {
                        "type": "back_to_lobby",
                        "marcador": sala.marcador(),
                        "jugadores": jugadores,
                        "host": sala.host_id,
                    },
                )
                await difundir_rol(
                    sala,
                    "mando",
                    {
                        "type": "back_to_lobby",
                        "jugadores": jugadores,
                        "host": sala.host_id,
                    },
                )
            else:
                await sala.difundir({"type": "back_to_lobby", "marcador": sala.marcador()})

    elif tipo in ("bird_tally", "bird_answer") and sala.fase in ("pajaros", "desempate"):
        if sala.modo == "fiesta" and jugador.rol != "mando":
            return
        conteo = mensaje.get("count")
        token = mensaje.get("token")
        # Tras confirmar ya no se aceptan cuentas en vivo ni otra respuesta.
        if (
            isinstance(conteo, int)
            and 0 <= conteo <= 200
            and "momento_respuesta" in sala.datos
            and (token is None or token == sala.datos.get("conteo_token"))
            and jugador.id not in sala.conteos_confirmados
            and jugador.id not in sala.respuestas
        ):
            sala.conteos_vivos[jugador.id] = conteo
            if tipo == "bird_answer":
                sala.conteos_confirmados.add(jugador.id)
                sala.respuestas[jugador.id] = (conteo, time.monotonic())
            await difundir_conteos(sala)
            if len(sala.respuestas) >= len(participantes(sala)):
                sala.evento_respuestas.set()

    elif tipo == "cajas_answer" and sala.fase == "cajas":
        if sala.modo == "fiesta" and jugador.rol != "mando":
            return
        conteo = mensaje.get("count")
        if (
            isinstance(conteo, int)
            and 0 <= conteo <= 200
            and sala.datos.get("momento_respuesta") is not None
            and jugador.id not in sala.respuestas
        ):
            sala.respuestas[jugador.id] = (conteo, time.monotonic())
            if sala.modo == "fiesta":
                # Solo se proyecta que ya contestó; el número elegido es secreto.
                await emitir_progreso_vivo(
                    sala,
                    "cajas",
                    filas_avance_respuestas(sala, sala.respuestas),
                    sala.datos.get("ronda"),
                )
            if len(sala.respuestas) >= len(participantes(sala)):
                sala.evento_respuestas.set()

    elif tipo in REINICIOS:
        modo, bucle = REINICIOS[tipo]
        if sala.modo == modo and sala.fase == "fin" and jugador.id == sala.host_id:
            sala.resultados_individual = {}
            sala.cancelada = False
            sala.evento_cancelar.clear()
            sala.fase = "jugando"
            sala.tarea = lanzar(bucle(sala))

    elif tipo == "rastreo_answer":
        await manejar_respuesta_rastreo(sala, jugador, mensaje)

    elif tipo in TIPOS_RESPUESTA_MINI:
        await manejar_respuesta_mini(sala, jugador, mensaje, TIPOS_RESPUESTA_MINI[tipo])

    elif tipo in ESCRITURA:
        await procesar_caracter(sala, jugador, mensaje, ESCRITURA[tipo])

    elif tipo == "continue_practice":
        if sala.practica and sala.fase == "resumen":
            sala.fase = "jugando"
            sala.evento_continuar.set()

    elif tipo == "leave":
        raise SalirSala()


# Mensaje inicial -> (opciones de la sala, bucle que arranca solo o None si hay lobby).
SALAS_NUEVAS = {
    "create": ({}, None),
    "practice": ({"practica": True}, bucle_partida),
    "cajas": ({"modo": "cajas"}, bucle_cajas),
    "fiesta": ({"modo": "fiesta", "capacidad": MAX_MANDOS + 1}, None),
    "operaciones": ({"modo": "operaciones", "capacidad": 1}, bucle_operaciones),
    "individual": (
        {
            "modo": "individual",
            "capacidad": 1,
            "practica": True,
            "secuencia_individual": True,
        },
        bucle_individual,
    ),
}


@app.get("/")
async def indice() -> FileResponse:
    return FileResponse(ESTATICO / "index.html")


@app.get("/api/health")
async def salud() -> dict:
    return {
        "ok": True,
        "salas": len(salas),
        "modelo": "emnist_model.onnx",
        "digitos": "mnist_model.onnx",
    }


# El catálogo llega como script clásico antes que el cliente: así CATALOGO ya
# existe cuando se pintan el selector y la lista de FIESTA, sin fetch.
CATALOGO_JS = f"const CATALOGO = {json.dumps(CATALOGO, ensure_ascii=False)};\n"


@app.get("/api/catalogo.js")
async def catalogo_js() -> Response:
    return Response(CATALOGO_JS, media_type="text/javascript; charset=utf-8")


@app.get("/api/red")
async def datos_red() -> dict:
    return {"ip": ip_local(), "puerto": PUERTO}


@app.get("/api/qr")
async def codigo_qr(texto: str = "") -> Response:
    if not texto or len(texto) > 500:
        return Response(status_code=400)
    imagen = qrcode.make(
        texto, image_factory=SvgPathImage, box_size=6, border=2
    )
    buffer = io.BytesIO()
    imagen.save(buffer)
    return Response(buffer.getvalue(), media_type="image/svg+xml")


@app.websocket("/ws")
async def websocket(ws: WebSocket) -> None:
    await ws.accept()
    sala: Sala | None = None
    jugador: Jugador | None = None

    try:
        mensaje = await ws.receive_json()
        tipo = mensaje.get("type")
        nombre = str(mensaje.get("nombre", "Paciente")).strip()[:14] or "Paciente"

        if tipo in SALAS_NUEVAS:
            if len(salas) >= MAX_SALAS:
                await ws.send_json(
                    {"type": "error", "mensaje": "Servidor lleno, prueba en un rato"}
                )
                return
            opciones, bucle = SALAS_NUEVAS[tipo]
            seleccion: list[str] = []
            ajustes: dict = {}
            if tipo == "individual":
                juegos = mensaje.get("juegos")
                if not isinstance(juegos, list) or not juegos:
                    await ws.send_json({"type": "error", "mensaje": "Elige al menos un juego"})
                    return
                # El orden canónico es el de la portada, sin duplicados.
                seleccion = [j for j in JUEGOS_FIESTA if j in juegos]
                if not seleccion:
                    await ws.send_json(
                        {"type": "error", "mensaje": "Elige al menos un juego válido"}
                    )
                    return
                # Ajustes por juego (rondas y dificultad), igual que en fiesta.
                # Si el cliente no envía ajustes, usar las rondas por defecto de cada juego.
                ajustes_entrante = mensaje.get("ajustes")
                if not isinstance(ajustes_entrante, dict):
                    ajustes_entrante = {}
                for juego in seleccion:
                    dato = ajustes_entrante.get(juego)
                    if not isinstance(dato, dict):
                        dato = {}
                    if "rondas" not in dato:
                        dato["rondas"] = RONDAS_INDIVIDUAL_DEFECTO.get(juego, RONDAS_FIESTA)
                    if "dificultad" not in dato:
                        dato["dificultad"] = "facil"
                    ajustes_entrante[juego] = dato
                _, ajustes = leer_ajustes_fiesta(seleccion, ajustes_entrante)
            codigo = nuevo_codigo()
            sala = Sala(
                codigo=codigo,
                host_id=str(uuid.uuid4()),
                juegos_individual=seleccion,
                ajustes_fiesta=ajustes,
                **opciones,
            )
            salas[codigo] = sala
            rol = "pantalla" if sala.modo == "fiesta" else "jugador"
            jugador = Jugador(id=sala.host_id, nombre=nombre, ws=ws, rol=rol)
            sala.jugadores[jugador.id] = jugador
            await jugador.enviar(
                {
                    "type": "room_created",
                    "codigo": codigo,
                    "id": jugador.id,
                    "jugadores": sala.nombres(),
                    "host": sala.host_id,
                    "modo": sala.modo,
                    "practica": sala.practica,
                    "capacidad": sala.capacidad,
                    "juegos": seleccion,
                }
            )
            if bucle is not None:
                # Modos de una sola persona: la partida arranca sin lobby.
                sala.fase = "jugando"
                sala.tarea = lanzar(bucle(sala))
        elif tipo == "join":
            codigo = str(mensaje.get("codigo", "")).strip().upper()
            sala = salas.get(codigo)
            if sala is None:
                await ws.send_json({"type": "error", "mensaje": "Esa sala no existe"})
                return
            if len(sala.jugadores) >= sala.capacidad:
                await ws.send_json({"type": "error", "mensaje": "La sala está llena"})
                return
            if sala.fase != "lobby":
                await ws.send_json({"type": "error", "mensaje": "La partida ya empezó"})
                return
            rol = "mando" if sala.modo == "fiesta" else "jugador"
            jugador = Jugador(id=str(uuid.uuid4()), nombre=nombre, ws=ws, rol=rol)
            sala.jugadores[jugador.id] = jugador
            await jugador.enviar(
                {
                    "type": "room_joined",
                    "codigo": codigo,
                    "id": jugador.id,
                    "jugadores": sala.nombres(),
                    "host": sala.host_id,
                    "modo": sala.modo,
                    "rol": rol,
                    "capacidad": sala.capacidad,
                }
            )
            await sala.difundir(
                {
                    "type": "player_joined",
                    "jugadores": sala.nombres(),
                }
            )
        else:
            await ws.send_json({"type": "error", "mensaje": "Mensaje inicial desconocido"})
            return

        # Tras el túnel de Cloudflare todos llegan desde 127.0.0.1; la IP real
        # viene en CF-Connecting-IP.
        ip = ws.headers.get("cf-connecting-ip") or (ws.client.host if ws.client else "?")
        print(f"[{sala.codigo}] {jugador.nombre} ({jugador.rol}) desde {ip}", flush=True)

        while True:
            datos = await ws.receive_json()
            if isinstance(datos, dict):
                await manejar_mensaje(sala, jugador, datos)

    except (SalirSala, WebSocketDisconnect):
        pass
    except Exception:
        traceback.print_exc()
    finally:
        if sala and jugador:
            sala.jugadores.pop(jugador.id, None)
            jugador.conectado = False
            # Si un mando se cae en fiesta, la partida sigue: solo se actualiza
            # la lista de conectados. Si se va la pantalla, sí se cancela todo.
            mando_fiesta = sala.modo == "fiesta" and jugador.rol == "mando"
            if not mando_fiesta and sala.fase not in ("lobby", "fin"):
                sala.cancelada = True
                sala.evento_cancelar.set()
            await sala.difundir(
                {
                    "type": "player_left"
                    if mando_fiesta or sala.fase in ("lobby", "fin", "resumen")
                    else "opponent_left",
                    "nombre": jugador.nombre,
                    "jugadores": sala.nombres(),
                }
            )
            if not sala.jugadores:
                salas.pop(sala.codigo, None)


if __name__ == "__main__":
    import uvicorn

    # Un dibujo válido (20 trazos x 400 puntos) cabe de sobra en 256 KB.
    uvicorn.run(app, host="0.0.0.0", port=PUERTO, ws_max_size=256 * 1024)
