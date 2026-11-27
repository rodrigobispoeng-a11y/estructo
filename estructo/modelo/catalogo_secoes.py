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


PREFIXO_SINTETICO = "modelo:"


def secoes_do_modelo(edificio, tipo: str) -> list[tuple[float, float]]:
    """As b × h (m) já usadas no edifício pelos elementos do tipo ("P": lances de pilar; "V": vigas), sem repetir
    (TOLERANCIA), na ordem em que aparecem (decisão do Eng. Rodrigo, 22/11/2026: a lista de seções da barra de opções
    vem do modelo, sem catálogo à parte)."""
    if edificio is None:
        return []
    if tipo == "P":
        pares = [(lc.b, lc.h) for p in getattr(edificio, "pilares", []) for lc in getattr(p, "lances", [])]
    elif tipo == "V":
        pares = [(v.b, v.h) for pav in getattr(edificio, "pavimentos", []) for v in getattr(pav, "vigas", [])]
    else:
        return []
    saida: list[tuple[float, float]] = []
    for b, h in pares:
        if not all(isinstance(x, (int, float)) and x > 0 for x in (b, h)):
            continue
        if not any(abs(b - sb) <= TOLERANCIA and abs(h - sh) <= TOLERANCIA for sb, sh in saida):
            saida.append((float(b), float(h)))
    return saida


def lista_da_barra(secoes, edificio, tipo: str) -> list[tuple[str, str, float, float]]:
    """(nome, id, b, h) de cada seção usada no edifício: a do catálogo com as mesmas dimensões (nome e id dela), ou
    uma entrada só da lista («P 20x40», id `modelo:b:h`) quando o catálogo não a tem."""
    saida = []
    for b, h in secoes_do_modelo(edificio, tipo):
        s = secao_igual(secoes, b, h)
        if s is not None:
            saida.append((s.nome, s.id, b, h))
        else:
            saida.append((f"{tipo} {round(b * 100, 1):g}x{round(h * 100, 1):g}", f"{PREFIXO_SINTETICO}{b:g}:{h:g}", b, h))
    return saida
