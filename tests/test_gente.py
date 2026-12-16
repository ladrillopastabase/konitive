"""Pruebas de «Contar gente»: generador, secretos y partidas INDIVIDUAL y FIESTA.

Parten 2 o 3 personas, cae una casa y en cada oleada entra y sale gente. Solo
puede salir quien ya estaba dentro, y el total nunca viaja en el estímulo.
"""
from __future__ import annotations

from apoyo import Cliente, cliente_js, levantar_servidor  # primero: deja la raíz del proyecto en sys.path

import asyncio
import time

import websockets

import servidor
from arbitro import nucleo
from arbitro.minijuegos import (
    MINIJUEGOS_SOLO_PANTALLA, SECRETOS_MINI, datos_para_resultado, estimulo_para_mando,
)
from juego.minijuegos import GENTE_MAXIMO, RONDAS_MINI, TABLA_GENTE, generar, generar_gente


async def pausa_corta(sala, segundos):
    await asyncio.sleep(0.01)


nucleo.pausa = pausa_corta
URL = levantar_servidor()


def total(show: dict) -> int:
    return show["inicial"] + sum(o["entran"] - o["salen"] for o in show["oleadas"])


def probar_generador() -> None:
    for ronda in range(1, 12):
        for _ in range(200):
            reto = generar_gente(ronda)
            assert reto["inicial"] in (2, 3), reto
            oleadas_n, maximo, paso = TABLA_GENTE[min((ronda - 1) // 2, len(TABLA_GENTE) - 1)]
            assert len(reto["oleadas"]) == oleadas_n and reto["paso"] == paso, reto
            dentro = reto["inicial"]
            for oleada in reto["oleadas"]:
                assert 0 <= oleada["salen"] <= min(maximo, dentro), reto
                assert 0 <= oleada["entran"] <= maximo, reto
                assert oleada["entran"] + oleada["salen"] > 0, reto
                dentro += oleada["entran"] - oleada["salen"]
                assert 0 <= dentro <= GENTE_MAXIMO, reto
            assert reto["total"] == dentro == total(reto), reto
            fin = reto["intro"] + reto["caida"] + oleadas_n * paso
            assert reto["segundos"] > fin, reto
    assert generar(1, "gente")["oleadas"]


def probar_secretos() -> None:
    reto = generar_gente(5)
    assert SECRETOS_MINI["gente"] == ("total",)
    assert "gente" in MINIJUEGOS_SOLO_PANTALLA
    assert estimulo_para_mando("gente", reto) == {"mira": True}
    assert datos_para_resultado("gente", reto) == {"total": reto["total"]}
    js = cliente_js()
    assert 'registrarMini("gente"' in js and "gente_answer" in js


async def probar_individual() -> None:
    cliente = Cliente(await websockets.connect(URL))
    await cliente.enviar({"type": "individual", "nombre": "Ana", "juegos": ["gente"]})
    await cliente.esperar("room_created")
    vistos = 0
    fin = time.monotonic() + 30
    while time.monotonic() < fin and not cliente.de_tipo("individual_summary"):
        shows = cliente.de_tipo("gente_show")
        writes = cliente.de_tipo("gente_write")
        while vistos < len(writes):
            show, ronda = shows[vistos], writes[vistos]["ronda"]
            assert "total" not in show and show["duracion"] > 0, show
            if ronda == 1:
                # Booleano, negativo o ronda vieja: se ignoran sin feedback.
                for malo in (True, -1, "3"):
                    await cliente.enviar({"type": "gente_answer", "ronda": ronda, "respuesta": malo})
                await cliente.enviar({"type": "gente_answer", "ronda": 99, "respuesta": total(show)})
            respuesta = total(show) + (3 if ronda == 2 else 0)
            await cliente.enviar({"type": "gente_answer", "ronda": ronda, "respuesta": respuesta})
            vistos += 1
        await asyncio.sleep(0.01)

    datos = (await cliente.esperar("individual_summary"))["resumen"]["gente"]
    assert datos["rondas"] == RONDAS_MINI["gente"], datos
    # 3 personas de diferencia = 3 errores (5 s cada uno).
    assert datos["aciertos"] == RONDAS_MINI["gente"] - 1 and datos["errores"] == 3, datos
    assert len(cliente.de_tipo("gente_feedback")) == RONDAS_MINI["gente"]
    assert len(cliente.de_tipo("gente_hide")) == RONDAS_MINI["gente"]
    resultados = cliente.de_tipo("gente_result")
    assert all(r["reto"]["total"] == total(s) for r, s in zip(resultados, cliente.de_tipo("gente_show")))
    await cliente.cerrar()
    while servidor.salas:
        await asyncio.sleep(0.01)
    print("Individual: un error por persona de diferencia, entradas inválidas ignoradas")


async def probar_fiesta_sin_secretos() -> None:
    host = Cliente(await websockets.connect(URL))
    await host.enviar({"type": "fiesta", "nombre": "Pantalla"})
    codigo = (await host.esperar("room_created"))["codigo"]
    mando = Cliente(await websockets.connect(URL))
    await mando.enviar({"type": "join", "nombre": "Beto", "codigo": codigo})
    await mando.esperar("room_joined")
    await host.enviar({"type": "start", "juegos": ["gente"], "ajustes": {"gente": {"rondas": 2}}})

    for ronda in range(2):
        show = await host.esperar("gente_show", desde=ronda)
        assert "oleadas" in show and "total" not in show, show
        show_mando = await mando.esperar("gente_show", desde=ronda)
        assert show_mando.get("mira") is True, show_mando
        assert not {"oleadas", "inicial", "total"} & show_mando.keys(), show_mando
        write = await mando.esperar("gente_write", desde=ronda)
        assert "total" not in write and "oleadas" not in write, write
        await mando.enviar({"type": "gente_answer", "ronda": show["ronda"], "respuesta": total(show)})
        resultado = await mando.esperar("gente_result", desde=ronda)
        assert set(resultado) <= {"type", "ronda"}, resultado

    podio = await host.esperar("podium_update")
    assert len(podio["despues"]) == 1, podio
    for cliente in (host, mando):
        await cliente.cerrar()
    while servidor.salas:
        await asyncio.sleep(0.01)
    print("Fiesta: el mando solo mira; la gente y el total quedan en la pantalla")


async def main() -> None:
    probar_generador()
    print("Generador: solo sale quien está dentro y el total cuadra")
    probar_secretos()
    print("Secretos: el total solo se revela en el informe")
    await probar_individual()
    await probar_fiesta_sin_secretos()
    print("\nOK - Contar gente correcto")


if __name__ == "__main__":
    asyncio.run(main())
