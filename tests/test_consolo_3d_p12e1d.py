"""P.12e1d: as barras do consolo no visualizador «Ferros em 3D».

Oráculo: contas à mão no consolo de 40 × 40, 30 + 20 cm, cobrimento 3 cm, 30 + 10 tf (4 ø20, 4 laços ø10, 3 estribos ø8)."""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import replace

import pytest

from estructo.aplicacoes import consolo_desenho as cd
from estructo.colisao import consolo_3d as c3
from estructo.colisao import ocorrencias as oc
from estructo.colisao import realista
from estructo.concreto import consolo as cs

BASE = cs.DadosConsolo("CS1", 0.40, 0.40, 0.30, 0.20, 0.22, 0.40, 0.03, 25.0, 300.0, 100.0, 0.0, 30.0)
FRETADA = cs.DadosAlmofada(0.25, 0.30, 0.008, camadas=3)


@pytest.fixture(scope="module")
def r():
    return cs.calcular(BASE)


def _peca(barras, nome):
    return [b for b in barras if b.id.split("#")[1].startswith(nome)]


def test_quantidades_e_posicoes_do_detalhe(r):
    barras, _h, _c = c3.barras_consolo(r)
    assert (r.n, r.camadas_cost, r.n_transv) == (4, 4, 3)
    assert Counter(b.marca for b in barras) == {n: i.n for n, i in enumerate(cd.itens(r), 1)}
    assert {b.marca: b.bitola for b in barras} == {n: i.phi for n, i in enumerate(cd.itens(r), 1)}


def test_tirante_na_altura_util_com_a_dobra_do_detalhe(r):
    """d = 50 − 3 − 1 = 46 cm; ponta a 3 cm da ponta do consolo; altura externa da dobra igual à cotada no detalhe."""
    tir = _peca(c3.barras_consolo(r)[0], "tirante")
    pe, canto, ponta = tir[0].pontos
    assert canto[2] == ponta[2] == pytest.approx(0.46) and ponta[0] == pytest.approx(0.37)
    assert canto[2] + 0.01 - pe[2] == pytest.approx(cd.itens(r)[0].medidas[1] / 100)
    assert tir[0].pontos[2][1] == pytest.approx(-tir[-1].pontos[2][1])


def test_estribo_por_cima_do_tirante_com_o_cobrimento_menor(r):
    """D-2253: ramo de cima encostado no tirante, cobrimento 3,0 − 0,8 = 2,2 cm, avisado em cada estribo (C3)."""
    barras, hosp, contatos = c3.barras_consolo(r)
    topo = max(p[2] for p in _peca(barras, "estribo")[0].pontos)
    assert 0.50 - topo - 0.004 == pytest.approx(0.022)
    graves = [o for o in oc.verificar(barras, hosp, tuple(contatos)) if o.severidade != "leve"]
    assert [o.classe for o in graves] == ["C3"] * 3


@pytest.mark.parametrize("muda", [{}, {"h_ponta": 0.5, "h_misula": 0.0}, {"b": 0.6, "fg": 500.0}, {"cobrimento": 0.02},
                                  {"h_misula": 0.4, "comprimento": 0.45}, {"fg": 60.0, "fq": 20.0}])
def test_barras_dentro_do_concreto_e_sem_interpenetracao(muda):
    barras, hosp, contatos = c3.barras_consolo(cs.calcular(replace(BASE, almofada=None, **muda)))
    assert not [o.mensagem for o in oc.verificar(barras, hosp, tuple(contatos)) if o.classe in ("C1", "C5")]


def test_estribos_abertos_com_ganchos(r):
    """Rodrigo, 26/12/2026: nenhum estribo é um anel fechado; o cobrimento é o mesmo de antes (D-2253) e nada se cruza."""
    barras, hosp, contatos = c3.barras_consolo(r)
    abertos = realista.da_peca(barras, hosp, contatos)
    assert any(b.fechada for b in barras) and not any(b.fechada for b in abertos)

    def graves(quais):
        return sorted((o.ids, round(o.distancia, 4)) for o in oc.verificar(quais, hosp, tuple(contatos)) if o.severidade != "leve")
    assert graves(abertos) == graves(barras)


@pytest.mark.parametrize("muda", [{"b": 0.6, "h_misula": 0.3, "cobrimento": 0.04, "fg": 500.0, "fq": 20.0, "comprimento": 0.4},
                                  {"b": 0.2, "h_misula": 0.3, "fg": 150.0, "fq": 20.0, "comprimento": 0.5}])
def test_sem_lugar_para_o_gancho_o_estribo_fica_fechado(muda):
    """Peça apertada: o gancho não entra onde cruzaria outra barra nem onde tiraria cobrimento."""
    barras, hosp, contatos = c3.barras_consolo(cs.calcular(replace(BASE, almofada=None, **muda)))
    abertos = realista.da_peca(barras, hosp, contatos)
    assert any(b.fechada for b in abertos)

    def menor(quais):
        return min((o.distancia for o in oc.cobrimentos(quais, hosp) if o.severidade != "leve"), default=math.inf)
    assert menor(abertos) >= menor(barras) - 1e-6
    assert not [o.mensagem for o in oc.verificar(abertos, hosp, tuple(contatos)) if o.classe in ("C1", "C5")]


def test_almofada_fretada_com_as_chapas(r):
    """3 camadas: 4 chapas; a de cima termina 2,5 mm abaixo do topo, a 50 + 4,1 cm da base."""
    pecas = c3.almofada(cs.calcular(replace(BASE, almofada=FRETADA)))
    assert len(pecas) == 5 and pecas[0].z1 == pytest.approx(0.541)
    assert pecas[-1].z1 == pytest.approx(0.5385) and pecas[-1].contorno[0][0] == pytest.approx(0.22 - 0.125 + 0.005)
    assert len(c3.almofada(r)) == 1 and c3.almofada(cs.calcular(replace(BASE, almofada=None))) == []


def test_botao_da_calculadora(qtbot):
    from estructo_ui.janelas.calculadora_consolo import CalculadoraConsolo
    j = CalculadoraConsolo(calcular_ao_abrir=False)
    qtbot.addWidget(j)
    assert j.abrir_3d() is None and "Calcular" in j.erro.text()
    j.calcular()
    j.botao_3d.click()
    v = j.janela_3d
    assert {b.id for b in v.sessao.barras} == {b.id for b in c3.barras_consolo(j.resultado)[0]}
    assert "almofada:elastomero" in {p.id for p in v.vista.cena.prismas()}
    assert v.motivo_sem_aceitar and "TQS" not in j.botao_3d.toolTip()
    j.h_ponta.setValue(35)
    assert j.abrir_3d() is None                      # as entradas mudaram: primeiro o Calcular
    v.close()
