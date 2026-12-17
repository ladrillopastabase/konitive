from apoyo import RAIZ, Cliente, cliente_js, levantar_servidor  # primero: deja la raíz del proyecto en sys.path
import random

from juego.minijuegos import JUEGOS_MINI
from arbitro.nucleo import JUEGOS_FIESTA, NOMBRES_JUEGOS
from juego.catalogo import POR_ID
from juego.rastreo import (
    CELDAS, HAMSTERS, LADOS, NIVELES, RONDAS_RASTREO,
    BoardManager, CatSpawner, DifficultyManager, GameManager,
    HamsterManager, MovementSystem, ScoreManager, SelectionManager,
)

BASE = RAIZ

def probar_tablero_arranca_con_10_gatos_y_2_hamsters():
    tablero = BoardManager(random.Random(7))
    tablero.inicializar()
    assert len(tablero.instantanea()) == CELDAS == 12
    assert sorted(tablero.instantanea()) == sorted(["G"] * 10 + list(HAMSTERS))

def probar_desplazamientos_en_los_cuatro_lados():
    for lado in LADOS:
        tablero = BoardManager(random.Random(3))
        hamsters = HamsterManager(random.Random(3))
        tablero.inicializar()
        movimiento = MovementSystem(tablero, hamsters).aplicar(lado, 0)
        assert movimiento["lado"] == lado
        assert len(tablero.instantanea()) == 12
        assert sorted(tablero.instantanea()) == sorted(["G"] * 10 + list(HAMSTERS))

def probar_rastreo_no_duplica_ni_pierde_hamsters_tras_200_entradas():
    rng = random.Random(11)
    tablero, hamsters = BoardManager(rng), HamsterManager(rng)
    tablero.inicializar()
    sistema, spawner = MovementSystem(tablero, hamsters), CatSpawner(rng)
    finales = set()
    for _ in range(200):
        lado, linea = spawner.siguiente()
        sistema.aplicar(lado, linea)
        pos = hamsters.posiciones(tablero)
        assert sorted(list(pos) + sistema.fuera) == sorted(HAMSTERS)
        assert len(set(pos.values())) == len(pos)
        assert len(tablero.instantanea()) == 12
        finales.update(pos.values())
    assert finales <= set(range(12))

def probar_hamster_vuelve_entrando_por_el_borde_de_la_linea():
    from juego.rastreo import indices_linea
    casos = 0
    for semilla in range(200):
        rng = random.Random(semilla)
        tablero, hamsters = BoardManager(rng), HamsterManager(rng)
        tablero.inicializar()
        sistema, spawner = MovementSystem(tablero, hamsters), CatSpawner(rng)
        for _ in range(12):
            lado, linea = spawner.siguiente()
            resultado = sistema.aplicar(lado, linea)
            entrada = indices_linea(lado, linea)[0]
            for celda in resultado["entran"]:
                casos += 1
                # Entra empujando la línea: aparece en su primera casilla.
                assert celda == entrada and tablero.get(celda) in HAMSTERS
            if not resultado["entran"]:
                assert tablero.get(entrada) == "G"
    assert casos > 0

def probar_oleadas_un_hamster_por_vez_en_el_borde():
    from juego.rastreo import indices_linea
    salidas_vistas = dos_fuera = 0
    for nivel in NIVELES:
        for semilla in range(200):
            plan = GameManager.generar(nivel, semilla=semilla)
            movimientos = plan["movimientos"]
            assert len(movimientos) >= 7
            assert len(set(plan["final"].values())) == 2
            # La última oleada es un gato que no expulsa a ningún hámster.
            assert not movimientos[-1]["entran"] and movimientos[-1]["salida"] is None
            fuera = []  # (oleada, casilla de salida), en orden de salida
            salidas = 0
            for i, m in enumerate(movimientos):
                # En una oleada, o sale un hámster o entra uno: nunca ambos.
                assert not (m["entran"] and m["salida"] is not None)
                if m["entran"]:
                    assert fuera, "entra un hámster sin que haya salido uno"
                    oleada, casilla = fuera.pop(0)
                    assert i - oleada >= 2, "vuelve sin esperar fuera una oleada"
                    assert m["entran"] == [indices_linea(m["lado"], m["linea"])[0]]
                    assert m["entran"][0] != casilla, "vuelve por donde salió"
                if m["salida"] is not None:
                    fuera.append((i, m["salida"]))
                    salidas += 1
                    dos_fuera += len(fuera) == 2
            assert not fuera
            assert salidas <= NIVELES[nivel]["salidas"]
            salidas_vistas += salidas
    assert salidas_vistas > 0 and dos_fuera > 0

def probar_dificultad_sigue_subiendo_despues_de_experto():
    from juego.rastreo import extra_para_ronda
    assert [extra_para_ronda("facil", r) for r in range(1, 7)] == [0, 0, 0, 0, 1, 2]
    assert extra_para_ronda("experto", 50) == 4
    base = GameManager.generar("experto", semilla=1)["parametros"]
    mas = GameManager.generar("experto", semilla=1, extra=2)["parametros"]
    assert mas["entradas"] > base["entradas"]
    assert mas["intervalo"] == base["intervalo"] and mas["animacion"] == base["animacion"]

def probar_cuatro_niveles_con_parametros_independientes():
    assert tuple(NIVELES) == ("facil", "normal", "dificil", "experto")
    claves = {"observacion", "movimiento", "entradas", "intervalo", "animacion", "salidas"}
    for parametros in NIVELES.values():
        assert set(parametros) == claves
    assert NIVELES["facil"]["entradas"] < NIVELES["experto"]["entradas"]
    assert NIVELES["facil"]["animacion"] > NIVELES["experto"]["animacion"]
    for parametros in NIVELES.values():
        assert parametros["entradas"] * parametros["intervalo"] <= parametros["movimiento"]
        from juego.rastreo import PASOS_OLEADA, PAUSA_MINIMA_RASTREO
        assert parametros["intervalo"] >= round(PASOS_OLEADA * parametros["animacion"] + PAUSA_MINIMA_RASTREO, 2)
        assert parametros["entradas"] >= 7 and parametros["observacion"] <= 3

def probar_nivel_para_ronda_escala_y_top():
    from juego.rastreo import nivel_para_ronda
    assert [nivel_para_ronda("facil", r) for r in range(1, 7)] == [
        "facil", "normal", "dificil", "experto", "experto", "experto",
    ]
    assert [nivel_para_ronda("normal", r) for r in range(1, 5)] == [
        "normal", "dificil", "experto", "experto",
    ]
    assert nivel_para_ronda("experto", 10) == "experto"
    assert nivel_para_ronda("desconocido", 3) == "dificil"
    assert nivel_para_ronda("facil", 0) == "facil"

def probar_seleccion_exige_dos_casillas_distintas():
    seleccion = SelectionManager()
    assert seleccion.registrar(3) is True
    assert seleccion.registrar(3) is False
    assert seleccion.registrar(9) is True
    assert seleccion.registrar(1) is False
    assert seleccion.seleccionadas() == (3, 9)
    assert seleccion.completa() is True

def probar_puntaje_y_generador_son_deterministas():
    assert ScoreManager.evaluar((3, 9), {"h1": 3, "h2": 7}) == {
        "aciertos": 1, "errores": 1, "precision": 50.0,
    }
    a = GameManager.generar("normal", semilla=42)
    b = GameManager.generar("normal", semilla=42)
    assert a == b
    assert RONDAS_RASTREO == 6
    assert len(a["observacion"]) == 12
    assert len(a["movimientos"]) == NIVELES["normal"]["entradas"]
    assert set(a["final"]) == {"h1", "h2"}
    assert len(set(a["final"].values())) == 2
    assert all(m["lado"] in LADOS for m in a["movimientos"])

def probar_rastreo_registrado_como_13a_prueba():
    assert "rastreo" not in JUEGOS_MINI
    assert JUEGOS_FIESTA[-3:] == ("rastreo", "gente", "ppt")
    assert JUEGOS_FIESTA[-1] == "ppt"
    assert NOMBRES_JUEGOS["rastreo"] == "RASTREO DE HÁMSTERS"

def probar_rastreo_contrato_cliente():
    js = cliente_js()
    css = (BASE / "static/estilos.css").read_text(encoding="utf-8")
    assert POR_ID["rastreo"]["dificultades"][-1] == "experto"
    assert (BASE / "static/juegos/rastreo.js").exists()
    assert "rastreo_countdown:" in js
    assert ".rastreo-tablero" in css
    assert "@keyframes rastreo-entrada" in css

def probar_rastreo_cliente_reutiliza_sprite_y_fases():
    js = cliente_js()
    css = (BASE / "static/estilos.css").read_text(encoding="utf-8")
    assert "HAMSTER_PIXELES" in js and "AVE_SVG" in js
    assert "PELAJES[0]" in js
    assert "rastreo_hide" in js and "rastreo_result" in js
    assert "rastreo_answer" in js and "rastreo_move" in js
    assert "AnimationController" in js
    assert ".rastreo-casilla" in css
    assert "calc(-100% - var(--v-1))" in css and "calc(100% + var(--v-1))" in css

def probar_rastreo_deslizamiento_suave_de_linea():
    css = (BASE / "static/estilos.css").read_text(encoding="utf-8")
    bloque = css[css.index("/* Un paso exacto de casilla"):css.index("/* Triángulos:")]
    assert "steps(1, end)" not in bloque
    assert "animation-timing-function: linear" in bloque  # velocidad constante
    assert "var(--rastreo-duracion" in bloque
    assert "outline: 3px solid var(--rosa-borde)" in bloque
    for lado in ("izquierda", "derecha", "arriba", "abajo"):
        assert f"animation-name: rastreo-entrada-{lado};" in bloque
    assert "@keyframes rastreo-aviso-reducido" in bloque
    media = css.split("@media (prefers-reduced-motion: reduce)", 1)[1].split("@media", 1)[0]
    assert "rastreo-aviso-reducido" in media

def probar_rastreo_salida_y_reaparicion_en_el_plan():
    # La primera semilla con un hámster que sale y vuelve.
    movimientos = next(
        plan["movimientos"]
        for plan in (GameManager.generar("normal", semilla=n) for n in range(100))
        if any(m["entran"] for m in plan["movimientos"])
    )
    for movimiento in movimientos:
        assert set(movimiento) == {"lado", "linea", "duracion", "salida", "entran"}
        assert movimiento["salida"] is None or 0 <= movimiento["salida"] < CELDAS
        assert all(0 <= c < CELDAS for c in movimiento["entran"])
        assert "h1" not in movimiento and "h2" not in movimiento

def probar_rastreo_cliente_animacion_salida_y_reaparicion():
    js = cliente_js()
    css = (BASE / "static/estilos.css").read_text(encoding="utf-8")
    codigo = (BASE / "arbitro/rastreo.py").read_text(encoding="utf-8")
    assert ".rastreo-hamster" in css and "pointer-events: none" in css
    tablero_css = css[css.index(".rastreo-tablero {"):css.index(".rastreo-casilla {")]
    assert "position: relative" in tablero_css
    assert "movimiento.salida" in js and "movimiento.entran" in js
    assert "sprite.animate(" in js
    assert "prefers-reduced-motion" in js
    assert '"salida": movimiento["salida"]' in codigo
    assert '"entran": movimiento["entran"]' in codigo

def probar_rastreo_cliente_muestra_nivel():
    js = cliente_js()
    inicio = js.index("rastreo_countdown:")
    bloque = js[inicio:js.index("}),", inicio)]
    assert "msg.dificultad" in bloque
    inicio = js.index("function mostrarRastreo(msg, fase)")
    bloque = js[inicio:js.index("function configurarSeleccionRastreo", inicio)]
    assert "msg.dificultad" in bloque
    assert "FASES_RASTREO[fase]" in bloque

def probar_resumen_individual_rastreo_y_final_sin_ids():
    js = cliente_js()
    codigo = (BASE / "arbitro/rastreo.py").read_text(encoding="utf-8")
    inicio = js.index("function mostrarResumenIndividual")
    bloque = js[inicio : js.index("\n}", inicio)]
    assert "nombreJuego(clave)" in bloque
    detalle = bloque.split("const detalle =", 1)[1].split("return `<div", 1)[0]
    assert 'clave in MINIJUEGOS || clave === "rastreo"' in detalle
    assert "PRECISIÓN ${dato.precision ?? 0}%" in detalle
    assert "PUNTUACIÓN ${numero(dato.puntuacion)}" not in detalle
    assert "VICTORIAS ${dato.victorias ?? 0} · RONDAS ${dato.rondas ?? 0}" in detalle
    assert '"final": list(plan["final"].values())' in codigo
    assert '"final": dict(plan["final"])' not in codigo

def probar_documentacion_incluye_rastreo():
    readme = (BASE / "README.md").read_text(encoding="utf-8")
    producto = (BASE / "PRODUCT.md").read_text(encoding="utf-8")
    assert "RASTREO DE HÁMSTERS" in readme
    assert "14 pruebas" in readme or "las 14" in readme
    assert "diez minijuegos" in readme
    assert "python tests/test_rastreo.py" in readme
    assert "RASTREO DE HÁMSTERS" in producto

import asyncio, json, threading, time
import uvicorn, websockets
import servidor
from arbitro import nucleo
from arbitro import rastreo as arbitro_rastreo

async def pausa_corta(sala, segundos):
    await asyncio.sleep(0.01)

nucleo.pausa = pausa_corta
arbitro_rastreo.TIEMPO_IDENTIFICACION = 1.0
URL = levantar_servidor()


async def probar_rastreo_individual_y_seleccion_invalida():
    cliente = Cliente(await websockets.connect(URL))
    await cliente.enviar({"type": "individual", "nombre": "RASTREO", "juegos": ["rastreo"]})
    await cliente.esperar("room_created")
    show = await cliente.esperar("rastreo_show")
    assert len(show["tablero"]) == 12
    assert "final" not in show and "h1" not in show
    await cliente.esperar("rastreo_hide")
    await cliente.esperar("rastreo_write")
    movimientos = cliente.de_tipo("rastreo_move")
    assert len(movimientos) == NIVELES["facil"]["entradas"]
    for malo in (99, -1, True, "3", None):
        await cliente.enviar({"type": "rastreo_answer", "ronda": show["ronda"], "celda": malo})
    await cliente.enviar({"type": "rastreo_answer", "ronda": show["ronda"] + 1, "celda": 0})
    assert not cliente.de_tipo("rastreo_feedback")
    await cliente.enviar({"type": "rastreo_answer", "ronda": show["ronda"], "celda": 0})
    primero = await cliente.esperar("rastreo_feedback")
    assert primero["celda"] == 0 and primero["completa"] is False
    assert isinstance(primero["acierto"], bool)
    await cliente.enviar({"type": "rastreo_answer", "ronda": show["ronda"], "celda": 0})
    await cliente.enviar({"type": "rastreo_answer", "ronda": show["ronda"], "celda": 1})
    await cliente.enviar({"type": "rastreo_answer", "ronda": show["ronda"], "celda": 2})
    resultado = await cliente.esperar("rastreo_result")
    feedbacks = cliente.de_tipo("rastreo_feedback")
    assert [f["celda"] for f in feedbacks] == [0, 1] and feedbacks[1]["completa"] is True
    assert resultado["seleccion"] == [0, 1]
    await cliente.cerrar()
    while servidor.salas:
        await asyncio.sleep(0.01)


async def probar_rastreo_movimientos_secuenciales():
    cliente = Cliente(await websockets.connect(URL))
    await cliente.enviar({"type": "individual", "nombre": "SEC", "juegos": ["rastreo"]})
    await cliente.esperar("rastreo_show")
    await cliente.esperar("rastreo_write")
    movimientos = cliente.de_tipo("rastreo_move")
    assert [m["indice"] for m in movimientos] == list(range(1, len(movimientos) + 1))
    assert all(m["duracion"] > 0 and m["lado"] in LADOS for m in movimientos)
    await cliente.cerrar()
    while servidor.salas:
        await asyncio.sleep(0.01)


async def probar_rastreo_fiesta_mandos_sin_posiciones():
    host = Cliente(await websockets.connect(URL))
    await host.enviar({"type": "fiesta", "nombre": "Pantalla"})
    codigo = (await host.esperar("room_created"))["codigo"]
    mando = Cliente(await websockets.connect(URL))
    await mando.enviar({"type": "join", "nombre": "Ana", "codigo": codigo})
    await mando.esperar("room_joined")
    await host.enviar({
        "type": "start", "juegos": ["rastreo"],
        "ajustes": {"rastreo": {"rondas": 1, "dificultad": "experto"}},
    })
    await host.esperar("rastreo_show")
    await mando.esperar("rastreo_show")
    await mando.esperar("rastreo_write")
    host_movimientos = host.de_tipo("rastreo_move")
    mando_movimientos = mando.de_tipo("rastreo_move")
    assert host_movimientos and len(host_movimientos) == len(mando_movimientos)
    assert all("salida" in m and "entran" in m for m in host_movimientos)
    assert all("salida" not in m and "entran" not in m for m in mando_movimientos)
    for mensaje in mando.recibidos:
        if mensaje["type"].startswith("rastreo_"):
            assert "tablero" not in mensaje and "final" not in mensaje
            assert "h1" not in mensaje and "h2" not in mensaje
    for cliente in (host, mando):
        await cliente.cerrar()
    while servidor.salas:
        await asyncio.sleep(0.01)


async def probar_rastreo_dificultad_sube_por_ronda():
    cliente = Cliente(await websockets.connect(URL))
    await cliente.enviar({"type": "individual", "nombre": "SUBE", "juegos": ["rastreo"]})
    await cliente.esperar("rastreo_show")
    while len(cliente.de_tipo("rastreo_result")) < RONDAS_RASTREO:
        await asyncio.sleep(0.01)
    assert [m["dificultad"] for m in cliente.de_tipo("rastreo_countdown")] == [
        "facil", "normal", "dificil", "experto", "experto", "experto",
    ]
    por_ronda = {}
    for m in cliente.de_tipo("rastreo_move"):
        por_ronda.setdefault(m["ronda"], []).append(m)
    # Pasado experto sigue sumando dos entradas por ronda.
    assert [len(por_ronda[r]) for r in range(1, RONDAS_RASTREO + 1)] == [
        NIVELES[n]["entradas"] for n in ("facil", "normal", "dificil", "experto")
    ] + [NIVELES["experto"]["entradas"] + 2, NIVELES["experto"]["entradas"] + 4]
    await cliente.cerrar()
    while servidor.salas:
        await asyncio.sleep(0.01)


async def probar_rastreo_fiesta_escalera_desde_base():
    host = Cliente(await websockets.connect(URL))
    await host.enviar({"type": "fiesta", "nombre": "Pantalla"})
    codigo = (await host.esperar("room_created"))["codigo"]
    mando = Cliente(await websockets.connect(URL))
    await mando.enviar({"type": "join", "nombre": "Ana", "codigo": codigo})
    await mando.esperar("room_joined")
    await host.enviar({
        "type": "start", "juegos": ["rastreo"],
        "ajustes": {"rastreo": {"rondas": 4, "dificultad": "normal"}},
    })
    while len(host.de_tipo("rastreo_result")) < 4:
        await asyncio.sleep(0.01)
    assert [m["dificultad"] for m in host.de_tipo("rastreo_countdown")] == [
        "normal", "dificil", "experto", "experto",
    ]
    for mensaje in mando.recibidos:
        if mensaje["type"].startswith("rastreo_"):
            assert "tablero" not in mensaje and "final" not in mensaje
            assert "salida" not in mensaje and "entran" not in mensaje
            assert "h1" not in mensaje and "h2" not in mensaje
    for cliente in (host, mando):
        await cliente.cerrar()
    while servidor.salas:
        await asyncio.sleep(0.01)


async def main():
    probar_tablero_arranca_con_10_gatos_y_2_hamsters()
    probar_desplazamientos_en_los_cuatro_lados()
    probar_rastreo_no_duplica_ni_pierde_hamsters_tras_200_entradas()
    probar_hamster_vuelve_entrando_por_el_borde_de_la_linea()
    probar_oleadas_un_hamster_por_vez_en_el_borde()
    probar_dificultad_sigue_subiendo_despues_de_experto()
    probar_cuatro_niveles_con_parametros_independientes()
    probar_nivel_para_ronda_escala_y_top()
    probar_seleccion_exige_dos_casillas_distintas()
    probar_puntaje_y_generador_son_deterministas()
    probar_rastreo_registrado_como_13a_prueba()
    probar_rastreo_contrato_cliente()
    probar_rastreo_cliente_reutiliza_sprite_y_fases()
    probar_rastreo_deslizamiento_suave_de_linea()
    probar_rastreo_salida_y_reaparicion_en_el_plan()
    probar_rastreo_cliente_animacion_salida_y_reaparicion()
    probar_rastreo_cliente_muestra_nivel()
    probar_resumen_individual_rastreo_y_final_sin_ids()
    probar_documentacion_incluye_rastreo()
    await probar_rastreo_individual_y_seleccion_invalida()
    await probar_rastreo_movimientos_secuenciales()
    await probar_rastreo_fiesta_mandos_sin_posiciones()
    await probar_rastreo_dificultad_sube_por_ronda()
    await probar_rastreo_fiesta_escalera_desde_base()
    print("\nOK - Rastreo de hamsters correcto")

if __name__ == "__main__":
    asyncio.run(main())
