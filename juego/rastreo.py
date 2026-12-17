"""Tablero y movimientos del minijuego «Rastreo de Hámsters».

El tablero es de 3 filas por 4 columnas: diez gatos y dos hámsters. Cada
movimiento es una oleada: alguien entra por un borde y empuja la línea entera
hacia el lado opuesto, y el del otro extremo sale. Normalmente entra un gato.
Un hámster que sale espera fuera al menos una oleada y vuelve por cualquier
borde menos la casilla por la que salió. Pueden estar los dos fuera, pero en
cada oleada solo un hámster se mueve por el borde (sale o entra, nunca ambos).
La última oleada es siempre un gato que no expulsa a nadie: al final están los dos.
"""
from __future__ import annotations

import random

FILAS = 3
COLUMNAS = 4
CELDAS = 12
HAMSTERS = ("h1", "h2")
LADOS = ("izquierda", "derecha", "arriba", "abajo")


class BoardManager:
    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        self.celdas: list[str] = []

    def inicializar(self) -> None:
        self.celdas = ["G"] * 10 + list(HAMSTERS)
        self.rng.shuffle(self.celdas)

    def get(self, indice: int) -> str:
        return self.celdas[indice]

    def set(self, indice: int, valor: str) -> None:
        self.celdas[indice] = valor

    def instantanea(self) -> list[str]:
        return list(self.celdas)


class HamsterManager:
    def __init__(self, rng: random.Random) -> None:
        self.rng = rng

    def posiciones(self, tablero: BoardManager) -> dict[str, int]:
        halladas = {}
        for indice in range(CELDAS):
            valor = tablero.get(indice)
            if valor in HAMSTERS:
                halladas[valor] = indice
        return halladas


def indices_linea(lado: str, linea: int) -> list[int]:
    """Casillas de la línea en el sentido del empuje: [entrada, ..., salida]."""
    if lado == "izquierda":
        return [linea * COLUMNAS + c for c in range(COLUMNAS)]
    if lado == "derecha":
        return [linea * COLUMNAS + c for c in range(COLUMNAS - 1, -1, -1)]
    if lado == "arriba":
        return [f * COLUMNAS + linea for f in range(FILAS)]
    if lado == "abajo":
        return [f * COLUMNAS + linea for f in range(FILAS - 1, -1, -1)]
    raise ValueError(f"Lado desconocido: {lado}")


class MovementSystem:
    """Desplaza líneas. Un hámster expulsado queda en ``fuera``; entra él (en
    vez de un gato) cuando se llama a ``aplicar`` con ``vuelve=True``."""

    def __init__(self, tablero: BoardManager, hamsters: HamsterManager) -> None:
        self.tablero = tablero
        self.hamsters = hamsters
        self.fuera: list[str] = []

    def aplicar(self, lado: str, linea: int, vuelve: bool = True) -> dict:
        indices = indices_linea(lado, linea)
        entrada, salida = indices[0], indices[-1]
        expulsado = self.tablero.get(salida)
        for i in range(len(indices) - 1, 0, -1):
            self.tablero.set(indices[i], self.tablero.get(indices[i - 1]))
        # Entra el hámster que esperaba fuera si le toca; si no, un gato.
        regresa = self.fuera.pop(0) if vuelve and self.fuera else None
        self.tablero.set(entrada, regresa or "G")
        if expulsado in HAMSTERS:
            self.fuera.append(expulsado)
        entran = [entrada] if regresa else []

        return {
            "lado": lado,
            "linea": linea,
            "entrada": entrada,
            "salida": salida if expulsado in HAMSTERS else None,
            "entran": entran,
        }


class CatSpawner:
    def __init__(self, rng: random.Random) -> None:
        self.rng = rng

    def siguiente(self, valida=None) -> tuple[str, int]:
        """Lado y línea al azar; con ``valida(indices)`` solo una que la cumpla."""
        opciones = [
            (lado, linea)
            for lado in LADOS
            for linea in range(FILAS if lado in ("izquierda", "derecha") else COLUMNAS)
        ]
        if valida:
            opciones = [o for o in opciones if valida(indices_linea(*o))] or opciones
        return self.rng.choice(opciones)


RONDAS_RASTREO = 6
NIVEL_ORDEN = ("facil", "normal", "dificil", "experto")

# observación y movimiento en segundos. «animacion» es lo que tarda un paso de
# casilla; cada oleada son PASOS_OLEADA pasos (el que entra se acerca, empuja,
# el que sale se aleja: static/juegos/rastreo.js), así que
# intervalo >= PASOS_OLEADA × animación + PAUSA_MINIMA_RASTREO.
# «salidas» es el máximo de hámsters que salen (y vuelven) en la ronda.
PASOS_OLEADA = 3
PAUSA_MINIMA_RASTREO = 0.15
OLEADAS_MINIMAS = 7
NIVELES = {
    "facil": {
        "observacion": 3.0, "movimiento": 10.0, "entradas": 7,
        "intervalo": 1.4, "animacion": 0.41, "salidas": 1,
    },
    "normal": {
        "observacion": 2.5, "movimiento": 10.0, "entradas": 8,
        "intervalo": 1.25, "animacion": 0.36, "salidas": 1,
    },
    "dificil": {
        "observacion": 2.0, "movimiento": 11.0, "entradas": 10,
        "intervalo": 1.1, "animacion": 0.31, "salidas": 2,
    },
    "experto": {
        "observacion": 1.5, "movimiento": 12.0, "entradas": 12,
        "intervalo": 1.0, "animacion": 0.28, "salidas": 2,
    },
}
EXTRA_MAXIMO = 4  # rondas más allá de experto que siguen endureciendo


def nivel_para_ronda(base: str, ronda: int) -> str:
    """Nivel de una ronda: escalera desde ``base``, con tope en experto."""
    indice = NIVEL_ORDEN.index(base) if base in NIVEL_ORDEN else 0
    return NIVEL_ORDEN[min(len(NIVEL_ORDEN) - 1, indice + max(0, ronda - 1))]


def extra_para_ronda(base: str, ronda: int) -> int:
    """Rondas jugadas ya en experto: cada una suma entradas y velocidad."""
    indice = NIVEL_ORDEN.index(base) if base in NIVEL_ORDEN else 0
    return min(EXTRA_MAXIMO, max(0, indice + ronda - len(NIVEL_ORDEN)))


class DifficultyManager:
    @staticmethod
    def obtener(nivel: str) -> dict:
        if not isinstance(nivel, str) or nivel not in NIVELES:
            return NIVELES["facil"]
        return NIVELES[nivel]


class SelectionManager:
    def __init__(self) -> None:
        self._casillas: list[int] = []

    def registrar(self, celda: int) -> bool:
        if isinstance(celda, bool) or not isinstance(celda, int):
            return False
        if not 0 <= celda < CELDAS:
            return False
        if celda in self._casillas or len(self._casillas) >= 2:
            return False
        self._casillas.append(celda)
        return True

    def seleccionadas(self) -> tuple[int, ...]:
        return tuple(self._casillas)

    def completa(self) -> bool:
        return len(self._casillas) == 2


class ScoreManager:
    @staticmethod
    def evaluar(seleccion: tuple[int, ...], posiciones: dict[str, int]) -> dict:
        aciertos = len(set(seleccion) & set(posiciones.values()))
        return {
            "aciertos": aciertos,
            "errores": 2 - aciertos,
            "precision": 100 * aciertos / 2,
        }


class GameManager:
    """Plan de una ronda: observación, entradas y posiciones finales."""

    def __init__(
        self, nivel: str = "normal", semilla: int | None = None, extra: int = 0
    ) -> None:
        self.parametros = dict(DifficultyManager.obtener(nivel))
        # Más allá de experto solo suben las oleadas: la velocidad no cambia.
        self.parametros["entradas"] += 2 * extra
        self.parametros["movimiento"] += 2 * extra * self.parametros["intervalo"]
        rng = random.Random(semilla)
        self.rng = rng
        self.tablero = BoardManager(rng)
        self.hamsters = HamsterManager(rng)
        self.movimiento = MovementSystem(self.tablero, self.hamsters)
        self.spawner = CatSpawner(rng)
        self.tablero.inicializar()
        self.observacion = self.tablero.instantanea()
        self.movimientos: list[dict] = []
        self.final: dict[str, int] = {}
        self._entradas = 0
        self._salidas = 0
        # Por cada hámster fuera (mismo orden que movimiento.fuera): la oleada
        # desde la que puede volver y la casilla por la que salió.
        self._pendientes: list[tuple[int, int]] = []

    def fase_actual(self) -> str:
        if self.final:
            return "final"
        if self._entradas:
            return "movimientos"
        return "observacion"

    def avanzar(self) -> dict | None:
        if self._entradas >= self.parametros["entradas"]:
            self.final = dict(self.hamsters.posiciones(self.tablero))
            return None
        oleada = self._entradas + 1
        total = self.parametros["entradas"]
        tablero = self.tablero
        no_expulsa = lambda indices: tablero.get(indices[-1]) not in HAMSTERS
        # Oleadas que quedan antes de la última (que siempre es un gato).
        quedan = total - oleada
        pendientes = self._pendientes
        if pendientes and (oleada >= pendientes[0][0] or quedan <= len(pendientes)):
            # Vuelve el primero que salió: por un borde distinto de su salida y
            # sin expulsar al otro en la misma oleada.
            salio_por = pendientes.pop(0)[1]
            lado, linea = self.spawner.siguiente(
                lambda indices: no_expulsa(indices) and indices[0] != salio_por
            )
            resultado = self.movimiento.aplicar(lado, linea, vuelve=True)
        else:
            # Puede salir uno si quedan salidas y hay oleadas para que todos
            # los de fuera esperen una y vuelvan antes de la última.
            puede_salir = (
                self._salidas < self.parametros["salidas"]
                and quedan - 2 >= len(pendientes) + 1
            )
            lado, linea = self.spawner.siguiente(None if puede_salir else no_expulsa)
            resultado = self.movimiento.aplicar(lado, linea, vuelve=False)
            if resultado["salida"] is not None:
                self._salidas += 1
                pendientes.append((oleada + self.rng.randint(2, 3), resultado["salida"]))
        # La pantalla necesita por dónde se va un hámster y dónde vuelven los
        # que estaban fuera; nunca el id interno, que no cruza la capa de juego.
        entrada = {
            "lado": lado,
            "linea": linea,
            "duracion": self.parametros["animacion"],
            "salida": resultado["salida"],
            "entran": resultado["entran"],
        }
        self.movimientos.append(entrada)
        self._entradas += 1
        if self._entradas == self.parametros["entradas"]:
            self.final = dict(self.hamsters.posiciones(self.tablero))
        return dict(entrada)

    @classmethod
    def generar(
        cls, nivel: str = "normal", semilla: int | None = None, extra: int = 0
    ) -> dict:
        partida = cls(nivel, semilla, extra)
        while partida.fase_actual() != "final":
            partida.avanzar()
        return {
            "observacion": list(partida.observacion),
            "movimientos": [dict(m) for m in partida.movimientos],
            "final": dict(partida.final),
            "parametros": dict(partida.parametros),
        }
