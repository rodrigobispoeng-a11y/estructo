"""γn da laje maciça em balanço com menos de 19 cm (NBR 6118:2023, 13.2.4.1 e Tabela 13.2; D-4172). Sem Qt; m.

γn = 1,95 − 0,05·h (h em cm), nos esforços solicitantes de cálculo. Como o TQS (medido nas faixas FAN/FAP de 13 lajes de quatro obras):
- é balanço a laje maciça com 30 % ou mais do contorno em bordo livre (critério `lajes_balanco_fracao_livre`); a nervurada e a treliçada, não;
- o γn vale na laje inteira, nas duas faces, e também no momento mínimo de cálculo.
- bordo livre é o que não corre sobre viga, muro ou cortina nem está num pilar; a junta com outra laje, sem viga embaixo, conta como livre;
- a rampa e a laje marcada como patamar de escada (`Laje.patamar`) não são balanço, como no TQS. A sem marca segue a regra dos 30 %, a
  favor da segurança: na OBRA-4 o TQS trata como balanço o patamar que não tem a marca no LDF."""
from __future__ import annotations

import dataclasses
import math

H_SEM_GAMA_N = 0.19      # m (Tabela 13.2)
H_MINIMA = 0.10          # m, a menor laje em balanço da norma


def gama_n(h: float) -> float:
    """γn da Tabela 13.2 para a espessura `h`. Abaixo de 10 cm a norma não dá valor (não admite a laje): segue a mesma reta, mais alta."""
    return max(1.0, 1.95 - 5.0 * h) if h < H_SEM_GAMA_N - 1e-9 else 1.0


def fracao_livre(laje, pavimento, pilares=()) -> float:
    """Fração do contorno da `laje` (lida da ocorrência) em bordo livre. `pilares`: os polígonos das seções na planta."""
    from shapely import STRtree
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union

    from estructo.lajes import volvente
    from estructo.modelo import contorno_lajes as cl
    pts = [tuple(map(float, q[:2])) for q in laje.contorno]
    if len(pts) < 3 or laje.rampa or laje.patamar:
        return 0.0
    linha = LineString([*pts, pts[0]])
    if linha.length <= 1e-6:
        return 0.0
    faixas = cl._faixas_laterais(pavimento.vigas, ())
    apoiado = cl.apoio_por_lado(pts, faixas)
    lados = list(zip(pts, pts[1:] + pts[:1]))
    folga = cl.FOLGA_APOIO
    outros = [Polygon(p).buffer(folga) for p in pilares if len(p) >= 3]
    outros += [LineString(eixo).buffer(meia + folga) for _motivo, eixo, meia in volvente._linhas_rigidas(pavimento) if len(eixo) > 1]
    arvore = STRtree(outros) if outros else None
    livre = 0.0
    for (a, b), sobre_viga in zip(lados, apoiado):
        comprimento = math.dist(a, b)
        resto = comprimento - sobre_viga
        if resto <= folga:
            continue
        lado = LineString([a, b])
        perto = [outros[i] for i in arvore.query(lado)] if arvore is not None else []
        nos_outros = lado.intersection(unary_union(perto)).length if perto else 0.0
        livre += max(resto - nos_outros, 0.0)
    return livre / linha.length


def com_gama_n(proc, valor: float):
    """A grelha resolvida `proc` com os fatores das combinações de ELU multiplicados por `valor`: os esforços de cálculo saem com o γn."""
    from estructo.fundacoes.blocos import cargas as cb
    if valor <= 1.0:
        return proc
    combinacoes = [dataclasses.replace(c, parcelas=tuple((caso, f * valor) for caso, f in c.parcelas)) if c.finalidade == cb.ELU else c
                   for c in proc.combinacoes]
    return dataclasses.replace(proc, combinacoes=combinacoes)


__all__ = ["H_MINIMA", "H_SEM_GAMA_N", "com_gama_n", "fracao_livre", "gama_n"]
