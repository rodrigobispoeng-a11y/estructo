"""K.3d5m (D-1079, 30/11/2026): o detalhamento da nervurada põe as barras nos eixos das nervuras da fôrma, não nas
linhas da grelha.

Com a faixa maciça de borda da grelha (`grelha_nervurada_faixa_borda` = 1, D-1058) a linha entre a face e o primeiro
vazio fica no meio da faixa, e não no eixo da nervura de borda. O detalhamento leva o momento, o cortante e a largura
dessa linha para a nervura de borda da fôrma.

Oráculo à mão, sem o código do Estructo: o caso do `test_fatia_laje_nervurada` (laje 6,0 × 5,0, vigas 20 cm nos eixos,
faces x = 0,10 e 5,90; fôrma ATEX 61/21, intereixo 0,61, vazio de baixo 0,52). Os 9 vazios em x estão centrados no
vão: c_i = 3,00 + (i − 4)·0,61 → 0,56 … 5,44. O eixo da nervura fica a meio intereixo do centro do vazio:
0,56 − 0,305 = 0,255 e 5,44 + 0,305 = 5,745; as nervuras em y ficam em 0,255 + 0,61·j, j = 0 … 9.
A faixa maciça vai da face 0,10 à borda do 1º vazio, 0,56 − 0,26 = 0,30; a linha da grelha dela fica em 0,20.
A soma de m·largura das linhas da grelha no eixo e fora dele é o Md da nervura de borda (equilíbrio da faixa).
"""
from __future__ import annotations

import pytest

from estructo.lajes import nervurada as nv
from estructo.lajes import processamento as lpr
from estructo.modelo import Criterio
from tests.test_fatia_laje_nervurada import caso

pytestmark = pytest.mark.usefixtures("vigas_sem_mesa_na_nervurada", "borda_da_nervurada_em_t_antes_d2640")

EIXOS_Y = [round(0.255 + 0.61 * j, 3) for j in range(10)]


def _processar(faixa_borda: float):
    proj, ed, cob = caso()
    proj.criterios.append(Criterio("grelha_nervurada_faixa_borda", faixa_borda, "edifício", ed.id))
    lp = lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id]
    assert lp.ok, lp.erro
    return lp, cob.lajes[0]


def test_eixos_das_nervuras_saem_dos_vazios():
    _proj, _ed, cob = caso()
    eixos = nv.eixos_das_nervuras(cob.lajes[0].nervura, "y", 0.61)
    dentro = [round(e, 3) for e in eixos if 0.10 < e < 5.90]
    assert dentro == EIXOS_Y


@pytest.mark.parametrize("faixa_borda", [0.0, 1.0])
def test_barras_nos_eixos_da_forma(faixa_borda):
    lp, _laje = _processar(faixa_borda)
    assert [round(n.coord, 3) for n in lp.nervurada.nervuras["y"]] == EIXOS_Y


@pytest.mark.usefixtures("faixa_nervurada_na_base_antes_d2333", "nervuras_sem_faixas_antes_d2641")
def test_faixa_de_borda_vai_para_a_nervura_de_borda():
    lp, _laje = _processar(1.0)
    faixas = lp.momentos.faixas["y"]
    # a grelha tem a linha no meio da faixa maciça (0,10 a 0,30) e não no eixo 0,255
    assert any(abs(f.coord - 0.20) < 1e-3 for f in faixas)
    assert not any(abs(f.coord - 0.255) < 1e-3 for f in faixas)
    for borda, lado in ((EIXOS_Y[0], -1), (EIXOS_Y[-1], 1)):
        linhas = [f for f in faixas if (f.coord - borda) * lado > -1e-3 and 0.1 - 1e-6 < f.coord < 5.9 + 1e-6]
        assert linhas
        n = next(x for x in lp.nervurada.nervuras["y"] if abs(x.coord - borda) < 1e-3)
        g = lp.momentos.agrupamentos.get("y")
        zona = {id(f) for f in g.zona_max} if g is not None and g.faixas else None
        m = [max(f.m, 0.0) if zona is None else (g.md_zona_max if id(f) in zona else g.md_demais) for f in linhas]
        assert n.md == pytest.approx(sum(mi * f.largura for mi, f in zip(m, linhas)), rel=1e-9)
        assert n.largura == pytest.approx(sum(f.largura for f in linhas), rel=1e-9)
