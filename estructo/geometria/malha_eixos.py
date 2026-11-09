"""Malha de eixos (pedido de 09/11/2026 22h42): eixos de locação gerados por espaçamentos em X e em Y, com giro em
volta da origem. Sem Qt. Geometria elementar: posição acumulada dos espaçamentos e rotação p' = o + R(φ)(p − o).

Convenção (hipótese D-47): os eixos perpendiculares a X (verticais, espaçados ao longo de X) numeram 1, 2, 3…; os
perpendiculares a Y (horizontais) recebem letras A, B, C…; cada um passa a extensão dada além do primeiro e do último
eixo da outra direção.
"""
from __future__ import annotations

import math
import re

Ponto = tuple[float, float]


def ler_espacamentos(texto: str) -> list[float]:
    """ "3*5 4,5" → [5, 5, 5, 4,5] (m). Separadores: espaço ou ponto e vírgula; vírgula decimal. Inválido: ValueError."""
    saida: list[float] = []
    for parte in re.split(r"[\s;]+", texto.strip()):
        if not parte:
            continue
        n, _, valor = parte.rpartition("*")
        vezes = int(n) if n else 1
        v = float(valor.replace(",", "."))
        if vezes < 1 or not math.isfinite(v) or v <= 0:
            raise ValueError(parte)
        saida += [v] * vezes
    return saida


def proximo_nome(nome: str) -> str:
    """1 → 2, 9 → 10; A → B, Z → AA, AZ → BA; outro texto: acrescenta "'"."""
    if nome.isdigit():
        return str(int(nome) + 1)
    if nome.isalpha() and nome.isupper():
        letras = list(nome)
        k = len(letras) - 1
        while k >= 0 and letras[k] == "Z":
            letras[k] = "A"
            k -= 1
        if k < 0:
            return "A" + "".join(letras)
        letras[k] = chr(ord(letras[k]) + 1)
        return "".join(letras)
    return nome + "'"


def nomes(primeiro: str, n: int) -> list[str]:
    saida = [primeiro] if n > 0 else []
    while len(saida) < n:
        saida.append(proximo_nome(saida[-1]))
    return saida


def malha(origem: Ponto, espacos_x: list[float], espacos_y: list[float], angulo: float = 0.0, extensao: float = 1.0,
          primeiro_x: str = "1", primeiro_y: str = "A") -> list[tuple[str, Ponto, Ponto]]:
    """(nome, início, fim) de cada eixo. Sem espaçamento numa direção, essa direção tem um eixo só na origem."""
    xs = [0.0]
    for d in espacos_x:
        xs.append(xs[-1] + d)
    ys = [0.0]
    for d in espacos_y:
        ys.append(ys[-1] + d)
    c, s = math.cos(angulo), math.sin(angulo)

    def girado(u: float, v: float) -> Ponto:
        x, y = origem[0] + c * u - s * v, origem[1] + s * u + c * v
        return (round(x, 12) + 0.0, round(y, 12) + 0.0)
    saida = []
    for nome, x in zip(nomes(primeiro_x, len(xs)), xs):
        saida.append((nome, girado(x, ys[0] - extensao), girado(x, ys[-1] + extensao)))
    for nome, y in zip(nomes(primeiro_y, len(ys)), ys):
        saida.append((nome, girado(xs[0] - extensao, y), girado(xs[-1] + extensao, y)))
    return saida
