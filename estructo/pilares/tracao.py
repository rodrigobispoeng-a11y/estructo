"""D-3131 (VI.11f4h): o lance em tração com o aço do TQS Pilar. Sem Qt; kN, m.

Medido no TQS V26 com 15 pilares 19 × 30 iguais, um esforço variado de cada vez, e conferido em sete lances de obras
processadas no V22: na combinação com Nd de tração, o «ASnec» é 2,0 vezes a armadura do equilíbrio da seção (17.2.2), para
qualquer bitola e distribuição das barras. O manual impresso nas listagens não diz por quê; o resultado equivale a
tracionar o aço com metade de fyd, a favor da segurança e da abertura de fissuras. Com pouco momento, o necessário não
cai no do tirante puro: fica o de um momento mínimo |Nd|·(e_mín + e2) em cada direção, com e_mín da 11.3.3.4.3 e, com
λ > 35, e2 = ℓe²/10 · 0,005/h (15.8.3.3.2 com a curvatura no limite), que a norma só pede no pilar comprimido
(HIPÓTESE: ajusta os quatro casos medidos em ±6 %).
"""
from __future__ import annotations

import math
from dataclasses import replace

LAMBDA_DISPENSA = 35.0         # 15.8.2: o menor λ1
CURVATURA_LIMITE = 0.005       # 15.8.3.3.2: 1/r ≤ 0,005/h
BITOLA_PISO_MM = 3.0           # a menor que a `Barra` aceita


def momento_minimo_na_tracao(n: float, h: float, le: float, m1d_min_coef) -> float:
    """kN·m: |Nd|·(e_mín + e2) numa direção de altura `h` (m) e comprimento equivalente `le` (m)."""
    fixa, da_altura = m1d_min_coef
    e2 = le * le / 10.0 * CURVATURA_LIMITE / h if le * math.sqrt(12.0) / h > LAMBDA_DISPENSA else 0.0
    return abs(n) * (fixa + da_altura * h + e2)


def secoes_na_tracao(secoes, lance, fator_as: float, m1d_min_coef) -> tuple:
    """As `SecaoLance` com o `fator_as` nas de tração (N < 0) e, por combinação e N de tração, as do momento mínimo em
    cada direção. Com `fator_as` = 1 (só o equilíbrio), as mesmas seções."""
    from estructo.pilares.secoes_lance import ENVOLTORIA_MINIMA, SecaoLance

    if fator_as <= 1.0:
        return tuple(secoes)
    ext = lance.secao.extremos()
    h_y, h_x = (float(ext[:, i].max() - ext[:, i].min()) for i in (1, 0))
    saida, vistas = [], set()
    for s in secoes:
        if s.n >= 0.0:
            saida.append(s)
            continue
        saida.append(replace(s, fator_as=fator_as))
        if (s.combinacao, s.n) in vistas:
            continue
        vistas.add((s.combinacao, s.n))
        mx = momento_minimo_na_tracao(s.n, h_y, lance.le_x, m1d_min_coef)
        my = momento_minimo_na_tracao(s.n, h_x, lance.le_y, m1d_min_coef)
        saida += [SecaoLance(s.combinacao, ENVOLTORIA_MINIMA, s.n, a, b, "momento mínimo do pilar tracionado (D-3131)",
                             fator_as=fator_as) for a, b in ((mx, 0.0), (-mx, 0.0), (0.0, my), (0.0, -my))]
    return tuple(saida)


def secao_resistente(secao, fator_as: float):
    """A seção com que se verifica o lance: com `fator_as` > 1, a área de cada barra dividida por ele."""
    if fator_as <= 1.0:
        return secao
    r = math.sqrt(fator_as)
    return replace(secao, barras=[replace(b, bitola_mm=max(b.bitola_mm / r, min(b.bitola_mm, BITOLA_PISO_MM)))
                                  for b in secao.barras])
