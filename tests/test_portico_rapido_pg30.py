"""PG.30 (11/12/2026): pórtico da OBRA-7 mais rápido com o mesmo resultado.

- hash do snapshot: o texto de cada elemento congelado das tuplas grandes guardado pela identidade dele; oráculo
  `_texto_canonico_original` (a conta de antes do PG.16);
- grelha nervurada: «ao lado de um vazio» pelo índice das bases por célula; oráculo: a varredura de todas as bases.
"""
from __future__ import annotations

import random
from dataclasses import replace

import pytest


def _snap():
    from test_fatia_laje import caso
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed, _ter, _laje = caso(lx=3.0, ly=6.0, hv=0.50, h=0.10, carga=3.0)
    return pm.portico_resolvido(proj, ed)[0]


def test_texto_com_itens_guardados_igual_ao_original():
    from estructo.analitico import contrato as ct
    ct._PEDACOS.clear()
    ct._ITENS.clear()
    s = _snap()
    assert ct.texto_canonico(s) == ct._texto_canonico_original(s)
    assert any(chave[0] == "barras" for chave in ct._ITENS)
    # poucas barras trocadas numa tupla nova (como o enrijecido e o VTN): os outros itens vêm guardados
    barras = tuple(replace(b, secao_id=b.secao_id + "x") if k % 7 == 0 else b for k, b in enumerate(s.barras))
    outro = replace(s, barras=barras)
    assert ct.texto_canonico(outro) == ct._texto_canonico_original(outro)
    assert ct.texto_canonico(outro) != ct.texto_canonico(s)
    assert ct.texto_canonico(s) == ct._texto_canonico_original(s)


def test_item_novo_com_o_mesmo_id_nao_usa_o_texto_velho():
    from estructo.analitico import contrato as ct
    ct._PEDACOS.clear()
    ct._ITENS.clear()
    s = _snap()
    ct.texto_canonico(s)
    ct._PEDACOS.clear()
    outra = replace(s, nos=tuple(replace(n, x=n.x + 1.0) for n in s.nos))
    assert ct.texto_canonico(outra) == ct._texto_canonico_original(outra)


@pytest.mark.parametrize("semente", range(10))
def test_indice_das_bases_igual_a_varredura(semente):
    from estructo.analitico import grelha as gr
    rng = random.Random(semente)
    bases = []
    for _ in range(rng.randint(0, 300)):
        x, y = rng.uniform(-3.0, 12.0), rng.uniform(-3.0, 12.0)
        bases.append((x, x + rng.choice((0.47, 0.5, 0.61, 0.0)), y, y + rng.choice((0.47, 0.5, 0.61, -0.1))))
    indice = gr._indice_das_bases(bases)
    pontos = [(rng.uniform(-4.0, 13.0), rng.uniform(-4.0, 13.0)) for _ in range(500)]
    pontos += [(b[0], b[2]) for b in bases[:20]] + [((b[0] + b[1]) / 2, (b[2] + b[3]) / 2) for b in bases[:20]]
    pontos += [(k * gr._CELULA, j * gr._CELULA) for k in range(-2, 5) for j in range(-2, 5)]
    for px, py in pontos:
        todas = any(x0 < px < x1 and y0 < py < y1 for x0, x1, y0, y1 in bases)
        rapida = any(x0 < px < x1 and y0 < py < y1 for x0, x1, y0, y1 in indice.candidatas(px, py))
        assert todas == rapida
