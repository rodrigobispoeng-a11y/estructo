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



def _alinhamentos(valores: list[float], distancia_maxima: float) -> list[float]:
    """Pedido do Eng. Rodrigo (21/11/2026): um pilar afastado mais que a distância máxima do alinhamento corrente cria
    um eixo novo. Valores ordenados; o grupo vai do primeiro valor até primeiro + distância máxima. O eixo passa na
    coordenada do maior número de pilares do grupo (empate: a menor), para ficar sobre pilares (hipótese D-452)."""
    grupos: list[list[float]] = []
    for v in sorted(valores):
        if grupos and v - grupos[-1][0] <= distancia_maxima + 1e-9:
            grupos[-1].append(v)
        else:
            grupos.append([v])
    saida = []
    for g in grupos:
        contagem: dict[float, int] = {}
        for v in g:
            chave = round(v, 3)                         # mm: mesma coordenada
            contagem[chave] = contagem.get(chave, 0) + 1
        saida.append(min(contagem, key=lambda c: (-contagem[c], c)))
    return saida


def malha_pelos_pontos(pontos: list[Ponto], distancia_maxima: float = 1.5,
                       angulo: float = 0.0) -> tuple[Ponto, list[float], list[float]]:
    """Malha sobre os pilares existentes (21/11/2026): os centros, levados ao sistema girado de `angulo`, dão os
    alinhamentos em X (eixos verticais) e em Y (horizontais). Devolve (origem, espaçamentos em X, espaçamentos em Y),
    prontos para `malha(origem, ex, ey, angulo)`: a origem volta ao sistema global, p = R(φ)·(u, v). Sem pontos:
    ValueError."""
    if not pontos:
        raise ValueError("sem pilares")
    c, s = math.cos(angulo), math.sin(angulo)
    locais = [(c * x + s * y, -s * x + c * y) for x, y in pontos]       # R(−φ)·p
    us = _alinhamentos([p[0] for p in locais], distancia_maxima)
    vs = _alinhamentos([p[1] for p in locais], distancia_maxima)

    def espacos(v: list[float]) -> list[float]:
        return [round(b - a, 9) for a, b in zip(v, v[1:])]
    u0, v0 = us[0], vs[0]
    origem = (round(c * u0 - s * v0, 9) + 0.0, round(s * u0 + c * v0, 9) + 0.0)
    return origem, espacos(us), espacos(vs)
