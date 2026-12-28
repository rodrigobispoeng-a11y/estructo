"""VI.11l7 (27/12/2026, D-4175): o negativo sobre a viga de desnível em faixas ao longo da viga, como as FAN do TQS.

Cada laje tem a barra dela (D-4170); o lado inteiro levava o pico do momento. O TQS separa a zona do pico do resto, pela regra do apoio no
mesmo nível (D-2468), só com as linhas da própria laje.

Oráculos:
1. Barras à mão (`armar_continuidade_desnivel`): laje de y = 0 a 2,5 com vigas de 20 cm, vão livre de 0,10 a 2,40. Faixa de 0,10 a 1,90 com
   ø6,3 c/15: a primeira a 7,5 cm da borda, de 0,175 a 1,825 = 1,65 m, 11 espaços, 12 barras. Faixa de 1,90 a 2,40 com ø10 c/10: de 1,95 a
   2,35 = 0,40 m, 5 barras. Faixa de 5 cm com c/15: uma barra no meio.
2. Faixas gravadas pelo TQS V26 num apoio real de 15 cm ao lado de uma laje rebaixada (Mk em tf·m/m e As em cm²/m): 1,9672 e 6,172 nos
   24,7 cm da ponta; 0,8077 e 2,386 nos outros 3,80 m (mínima). As linhas são as da grelha do Estructo no mesmo apoio.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as dm
from estructo.lajes import faixas as fxs
from estructo.lajes import faixas_apoio as fap
from estructo.lajes import memoria as mm
from estructo.lajes import processamento as lp
from estructo.modelo import Criterio

from test_franca_fr4c_negativo_desnivel import _Painel
from test_laje_negativo_no_desnivel_d4170 import _desiguais

# (x, largura, m em kN·m/m, comprimento com tração em cima) das linhas da laje de 15 cm
LINHAS = [(2.10, 0.301, 3.64, 2.10), (2.45, 0.35, 3.34, 1.25), (2.80, 0.35, 3.22, 0.70), (3.15, 0.35, 3.02, 0.50), (3.50, 0.35, 2.74, 0.36),
          (3.85, 0.35, 2.42, 0.28), (4.20, 0.35, 2.04, 0.22), (4.55, 0.35, 1.62, 0.17), (4.90, 0.35, 1.27, 0.12), (5.25, 0.35, 1.46, 0.13),
          (5.60, 0.35, 3.31, 0.73), (5.95, 0.247, 27.20, 0.67)]


def _cam(bitola, s):
    return SimpleNamespace(direcao="x", espacamento=s, bitola=bitola, papel=dm.NEGATIVA_CONTINUIDADE, face=dm.SUPERIOR)


def test_barras_de_cada_faixa_a_mao():
    fina, grossa = _cam(6.3, 0.15), _cam(10.0, 0.10)
    novas = am.armar_continuidade_desnivel(_Painel(0, 4), "x1", _Painel(4, 8), (grossa, fina), 0.02, (0.30, 0.30), 15,
                                           faixas=([(fina, 0.10, 1.90), (grossa, 1.90, 2.40)], ()))
    assert [(p.bitola, p.faixas[0].quantidade, p.faixas[0].lado) for p in novas] == [(6.3, 12, "x1"), (10.0, 5, "x1"), (6.3, 16, "x0")]
    a, b, outra = novas
    assert a.trechos == b.trechos == [6, 99, 15] and outra.trechos == [15, 99, 6]                 # a mesma barra nas faixas da laje
    assert (a.faixas[0].inicio[1], a.faixas[0].fim[1]) == pytest.approx((0.175, 1.825))
    assert (b.faixas[0].inicio[1], b.faixas[0].fim[1]) == pytest.approx((1.95, 2.35))
    assert a.faixas[0].regiao == (0.10, 1.90) and {p.faixas[0].chave for p in novas} == {"x1"}


def test_faixa_mais_estreita_que_meio_espacamento_tem_uma_barra():
    fina = _cam(6.3, 0.15)
    novas = am.armar_continuidade_desnivel(_Painel(0, 4), "x1", _Painel(4, 8), (fina, None), 0.02, (0.30, 0.0), 15,
                                           faixas=([(fina, 0.10, 2.35), (fina, 2.35, 2.40)], ()))
    f = novas[1].faixas[0]
    assert f.quantidade == 1 and f.inicio == f.fim and f.inicio[1] == pytest.approx(2.375)


def test_faixas_do_tqs_no_apoio_real():
    par = dm.ParametrosLaje(fck=30.0, cobrimento=0.025, bitolas=(6.3, 8.0, 10.0), minima_md_min_tqs=True, camadas_tqs=True, materiais_kgf_tqs=True)
    linhas = [fxs.Faixa("y", x, b, m, comprimento=c) for x, b, m, c in LINHAS]
    apoio = fap.agrupar(linhas, fap.Percentuais(), dm.md_minimo(0.15, par))

    def dimensionar(md):
        return dm.dimensionar_no_desnivel(SimpleNamespace(h=0.15), "y0", md, par)
    cam = dimensionar(apoio.md)
    fap.homogeneizar(apoio, cam, dimensionar, 1.0, 0.10)
    (resto, _l, t0, t1), (pico, _p, p0, p1) = apoio.trechos()
    assert (resto, pico) == ("antes", "") and p1 - p0 == pytest.approx(0.247, abs=0.03) and t1 - t0 == pytest.approx(3.80, abs=0.06)
    assert cam.md == pytest.approx(1.4 * 9.80665 * 1.9672, rel=0.02) and cam.as_necessaria == pytest.approx(6.172, rel=0.05)
    lado = apoio.lados["antes"]
    assert lado.as_necessaria == lado.as_min == pytest.approx(2.386, rel=0.05)


@pytest.fixture(scope="module")
def caso():
    proj, ed, ter = _desiguais(-0.60)
    for chave, valor in (("lajes_faixas_negativas_tqs", True), ("lajes_faixas_economia_minima", 0.05)):      # o caso economiza 7,6 %
        proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    return lp.processar_pavimento(proj, ed, ter.id).lajes, ter


def test_cada_laje_agrupa_as_linhas_dela(caso):
    lajes, ter = caso
    l1, l2 = (lajes[q.id] for q in ter.lajes)
    for q, lado in ((l1, "x1"), (l2, "x0")):
        assert q.ok, q.erro
        apoio, cam = q.momentos.apoios[lado], q.dimensionamento.camada(dm.NEGATIVA_CONTINUIDADE, lado)
        assert [f for z in apoio.faixas for f in z.linhas] == sorted(q.momentos.faixas[lado], key=lambda f: f.coord)
        assert cam.md == pytest.approx(apoio.md) and cam.md <= q.momentos.negativo[lado] + 1e-9
        regs = [r for r in fxs.desenho_da_laje(q, 0.35, lajes) if r.chave == lado]
        posicoes = [p for p in l1.armacao.posicoes if p.papel == dm.NEGATIVA_CONTINUIDADE for f in p.faixas if f.lado == lado]
        assert len(regs) == len(posicoes) == 1 + len(apoio.lados)
        assert {(r.bitola, r.espacamento) for r in regs} == {(p.bitola, p.espacamento) for p in posicoes}
        assert len({tuple(p.trechos) for p in posicoes}) == 1
        assert not [a for a in q.avisos if "não aplicada" in a]
    assert l1.momentos.apoios["x1"].lados                                    # o caso separa mesmo


def test_memoria_diz_que_as_linhas_sao_da_laje(caso):
    lajes, ter = caso
    q = lajes[ter.lajes[0].id]
    item = next(i for i in mm.memoria_laje(q, vizinhas=lajes) if i.papel == dm.NEGATIVA_CONTINUIDADE)
    texto = "\n".join(item.linhas)
    assert "só desta laje, D-4175" in texto and "das duas lajes" not in texto and "Md da barra desta laje" not in texto
