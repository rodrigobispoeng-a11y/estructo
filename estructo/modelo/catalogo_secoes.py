"""Seção usada no lançamento entra no catálogo do projeto (MOD-17, pedido do Eng. Rodrigo, 09/11/2026). Sem Qt.

O usuário não precisa cadastrar a seção antes de lançar pilar ou viga: a seção b × h usada no lançamento entra
sozinha na janela de Seções, sem duplicar. Seção igual = mesma forma (retangular) e mesmas dimensões, a menos de
TOLERANCIA (dimensões digitadas em cm com uma casa: 0,1 mm separa sem confundir arredondamento de ponto flutuante).
"""
from __future__ import annotations

import re

from estructo.modelo import Secao

TOLERANCIA = 1e-4          # m


def secao_igual(secoes, b: float, h: float) -> Secao | None:
    """Primeira seção retangular do catálogo com as mesmas dimensões b × h (m), ou None."""
    for s in secoes:
        p = s.parametros
        if (s.forma == "retangular" and "b" in p and "h" in p
                and abs(p["b"] - b) <= TOLERANCIA and abs(p["h"] - h) <= TOLERANCIA):
            return s
    return None


def nome_da_secao(prefixo: str, b: float, h: float, numero: int = 1) -> str:
    """"P01 20x50", "V03 14x40": prefixo do tipo com o número da seção (dois dígitos) e as dimensões em cm (resposta
    do Eng. Rodrigo de 09/11/2026 à D-38)."""
    return f"{prefixo}{numero:02d} {round(b * 100, 1):g}x{round(h * 100, 1):g}"


def proximo_numero(secoes, prefixo: str) -> int:
    """Próximo número livre do tipo: o maior "P<n>" do catálogo mais um."""
    numeros = [int(m.group(1)) for s in secoes if (m := re.match(rf"{re.escape(prefixo)}(\d+)\b", s.nome))]
    return max(numeros, default=0) + 1


def secao_do_lancamento(secoes, b: float, h: float, prefixo: str) -> tuple[Secao, bool]:
    """A seção do catálogo igual a b × h, ou uma nova (ainda não incluída na lista). Devolve (seção, nova)."""
    existente = secao_igual(secoes, b, h)
    if existente is not None:
        return existente, False
    nomes = {s.nome for s in secoes}
    numero = proximo_numero(secoes, prefixo)
    nome = nome_da_secao(prefixo, b, h, numero)
    while nome in nomes:                     # não repete um nome do catálogo
        numero += 1
        nome = nome_da_secao(prefixo, b, h, numero)
    return Secao(nome, "retangular", {"b": float(b), "h": float(h)}), True
