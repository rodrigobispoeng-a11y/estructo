"""VI.11z26 (D-2355, 16/12/2026): o peso próprio da nervurada bidirecional na grelha fixo por seção, como o FOR*M.GRE
do TQS V26 (critério `grelha_pp_nervurada_tqs`, ligado no padrão pelo Eng. Rodrigo em 19/12/2026).

Achado (obra-padrão, Piso 2, L9, e 10 sondas da ponte; dados só no material privado): a nervura leva
(e²·h − V)·γ/e²·e/2 com V o volume do vazio da tabela do fabricante (Atex 610 N125 H25 C5: 0,050 m³ → 0,126 tf/m) e
a faixa maciça de borda o resto de 1,01 × γ·(A·h − n·V) (0,206 tf/m na L9).

Oráculo à mão no caso do `test_grelha_nervurada` (laje 2,60 × 1,95, h 0,25, fôrma C65: intereixo 0,65 nas duas
direções, vazio 0,60 embaixo e 0,56 em cima, altura 0,21; 2 vazios inteiros), γ = 25 kN/m³, sem enchimento, volume
da tabela V = 0,065 m³:
- vazio calculado (prismatoide): 0,21/6 · (0,60² + 4 · 0,58² + 0,56²) = 0,035 · 2,0192 = 0,070672 m³;
- laje média da célula: q = (25 · 0,65² · 0,25 − 25 · 0,065)/0,65² = (2,640625 − 1,625)/0,4225 = 2,403846 kN/m²;
  nervura: q · e/2 com e o intereixo (0,65: 0,78125 kN/m), também na nervura de mesa mais larga junto da faixa de
  borda (VI.11z30, D-2358: no FOR0004M.GRE da obra-padrão as 36 nervuras de mesa 0,662 levam o 0,126 das demais);
- total: 1,01 · [somatório + 25 · 2 · (0,070672 − 0,065)] = 1,01 · (somatório + 0,2836) kN.
"""
import math

import pytest

from estructo.analitico import cargas as cg
from estructo.cargas import somatorios as som
from estructo.modelo import Criterio
from estructo.modelo import formas_nervura as fn
from tests.test_grelha_nervurada import _caso
from tests.test_grelha_pavimento import _gerar

V_TABELA = 0.065
Q_AREA = (25.0 * 0.65 ** 2 * 0.25 - 25.0 * V_TABELA) / 0.65 ** 2


def _pp(ligado=True, fator=None, tabela=V_TABELA):
    proj, ed, cob, laje = _caso()
    from dataclasses import replace
    laje.nervura.forma = replace(laje.nervura.forma, volume_vazio=tabela)
    proj.criterios.append(Criterio("grelha_pp_nervurada_tqs", bool(ligado), "edifício", ed.id))
    if fator is not None:
        proj.criterios.append(Criterio("grelha_pp_nervurada_fator_total_tqs", fator, "edifício", ed.id))
    s = cg.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    barras = {b.id: b for b in s.barras}
    secoes = {x.id: x for x in s.secoes}
    saida = []
    for c in s.cargas:
        b = barras[c.barra_id]
        if c.caso == "PP" and b.tipo == "grelha_laje":
            ni, nj = s.no(b.no_i), s.no(b.no_j)
            sec = secoes[b.secao_id]
            saida.append((sec.forma, dict(sec.dimensoes), -c.q[2], math.dist((ni.x, ni.y), (nj.x, nj.y))))
    total = cg._totais(som.somar(proj, ed, cob.id, 1))[(laje.id, "PP")]
    return saida, total


def test_oraculo_a_mao():
    assert fn.volume_do_vazio(_caso()[3].nervura.forma) == pytest.approx(0.070672, rel=1e-9)
    assert pytest.approx(2.403846, rel=1e-6) == Q_AREA
    assert Q_AREA * 0.65 / 2 == pytest.approx(0.78125, rel=1e-9)


def test_nervura_pela_tabela_e_faixa_com_o_resto_do_total(resto_uniforme_antes_d2421):
    cargas, total = _pp()
    nervuras = [(d, q) for forma, d, q, _l in cargas if forma == "T_nervura"]
    faixas = {round(q, 9) for forma, _d, q, _l in cargas if forma != "T_nervura"}
    assert nervuras and faixas
    for d, q in nervuras:
        assert q == pytest.approx(Q_AREA * 0.65 / 2, rel=1e-9) == pytest.approx(0.78125, rel=1e-9)    # D-2358
    assert len(faixas) == 1                                       # a faixa: uma carga só, uniforme
    assert sum(q * c for _f, _d, q, c in cargas) == pytest.approx(1.01 * (total + 25.0 * 2 * (0.070672 - V_TABELA)),
                                                                  rel=1e-6)


def test_fator_do_total_e_sem_tabela_o_volume_calculado():
    cargas, total = _pp(fator=1.0, tabela=0.0)
    assert sum(q * c for _f, _d, q, c in cargas) == pytest.approx(total, rel=1e-9)
    q_calc = (25.0 * 0.65 ** 2 * 0.25 - 25.0 * 0.070672) / 0.65 ** 2
    for forma, d, q, _l in cargas:
        if forma == "T_nervura":
            assert q == pytest.approx(q_calc * d["intereixo"] / 2, rel=1e-6)                 # D-2358


def test_desligado_fica_o_volume_de_cada_barra():
    cargas, total = _pp(ligado=False)
    assert sum(q * c for _f, _d, q, c in cargas) == pytest.approx(total, rel=1e-9)
    assert any(forma == "T_nervura" and q != pytest.approx(Q_AREA * d["largura"] / 2, rel=1e-3)
               for forma, d, q, _l in cargas)


def test_criterios_no_catalogo():
    from estructo import criterios as cr
    assert cr.valor_efetivo("grelha_pp_nervurada_tqs", [], "NBR 6118:2023").valor is True    # ligado em 19/12/2026
    assert cr.valor_efetivo("grelha_pp_nervurada_fator_total_tqs", [], "NBR 6118:2023").valor == pytest.approx(1.01)


def test_ldf_le_o_volume_do_vazio_no_iner():
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    from estructo.tqs.ldf import ler_ldf
    from tests.test_importar_ldf import BASE, FATOR, TOPO
    com = TOPO.replace("LNY 6.00 DNY 60.00 LSY 10.00", "LNY 6.00 DNY 60.00 LSY 10.00 INER 55538.00 55538.00 50000.00")
    assert com != TOPO
    for texto, esperado in ((com, 0.05), (TOPO, 0.0)):
        e, _avisos = edificio_de_ldf("Teste", [PlantaTQS("Topo", "Cobertura", 3.0, 2.0, ler_ldf(texto, FATOR)),
                                               PlantaTQS("Base", "Fundação", 0.0, 3.0, ler_ldf(BASE, FATOR))], 25.0)
        lt2 = next(la for p in e.pavimentos for la in p.lajes if la.nome == "LT2")
        assert lt2.nervura.forma.volume_vazio == pytest.approx(esperado, rel=1e-9)


def test_volume_da_tabela_de_outra_forma_vale_o_calculado():
    """D-3858: o INER da OBRA-6 traz 0,106 m³ (Atex 800) num vazio de cerca de 0,47² · 0,25 = 0,055 m³."""
    com, _t = _pp(tabela=0.106)
    sem, _t = _pp(tabela=0.0)
    assert [c[2] for c in com] == [c[2] for c in sem]
    obra6 = fn.FormaNervura("x", "TQS (LDF)", "bidirecional", 0.25, 0.61, 0.485, 0.455, 0.61, 0.485, 0.455, volume_vazio=0.106)
    assert fn.volume_da_tabela(obra6) == 0.0
    obra6.volume_vazio = 0.05
    assert fn.volume_da_tabela(obra6) == 0.05
    # nervura: 2,5 · (0,3721 · 0,30 − V) / 0,3721 · 0,305 = 0,115 a 0,116 tf/m, a carga do FOR0005M.GRE
    q = 2.5 * (0.3721 * 0.30 - fn.volume_do_vazio(obra6)) / 0.3721 * 0.305
    assert q == pytest.approx(0.116, abs=6e-4)
    for tabela, avisa in ((0.106, True), (V_TABELA, False), (0.0, False)):
        proj, ed, cob, laje = _caso()
        laje.nervura.forma.volume_vazio = tabela
        s = cg.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
        assert any(d.codigo == "K4-VOLUME-FORMA" for d in s.diagnosticos) is avisa
