"""MET.37d: o montante do apoio da tesoura com o perfil do banzo, em U aberto para dentro, e o canto com cada banzo em chanfro. Oráculos à mão.

Banzos U 150 × 60 × 3,00, com o eixo a 30 mm das costas. No canto de ângulo θ entre os eixos, o corte na bissetriz leva as costas 30/tan(θ/2) mm além do
nó: 30 mm no de baixo (90°) e 30/tan(47,855°) = 27,15 mm no de cima, com o banzo a 10 % (90° + 5,711°). O nó fica no eixo dos dois."""
import math

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco.conjuntos_soldados import faces_do_perfil
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_macros_metalicas_met20d import _completo, _galpao, _tesoura
from tests.test_tesoura_em_u_met37 import _dentro

U = "U 150 × 60 × 3,00"
EM_CIMA = 30 / math.tan((math.pi / 2 + math.atan(0.1)) / 2)


def _com(**v):
    return _completo(**{"alma": cj.AUTOMATICA, "perfil_apoio": cj.IGUAL_AO_BANZO, **v})[:2]


@pytest.fixture(scope="module")
def obra():
    p, e = _com()
    (m,) = fb.fabricacao(e, p.criterios).trelicas
    return e, dict(m.peca.perfis)


def _do_apoio(e):
    return [b for b in e.barras_metalicas if b.funcao == "Montante" and min(abs(b.inicio[0]), abs(b.inicio[0] - 12.0)) < 1e-6]


def test_perfil_do_banzo_aberto_para_dentro(obra):
    e, _c = obra
    montantes = _do_apoio(e)
    assert len(montantes) == 8 and {b.perfil for b in montantes} == {U}
    for b in montantes:
        _s, abre, _v = bm.eixos_locais(b.inicio, b.fim, b.angulo)
        assert abre == pytest.approx((1.0 if b.inicio[0] < 6 else -1.0, 0.0, 0.0), abs=1e-9)


def test_padrao_e_escolha():
    assert cj.padroes(cj.TESOURA)["perfil_apoio"] == cj.IGUAL_AO_BANZO
    _p, e = _galpao()
    _tesoura(e, alma=cj.AUTOMATICA, perfil_apoio=cj.OUTRO_PERFIL, montante_do_apoio="W 200 × 15,0")
    assert {b.perfil for b in _do_apoio(e)} == {"W 200 × 15,0"}


def test_a_tesoura_gravada_antes_guarda_o_perfil():
    """Os parâmetros de antes trazem o perfil do montante e não a escolha."""
    v = cj.conferir(cj.TESOURA, {"montante_do_apoio": "W 150 × 22,5"})
    assert v["perfil_apoio"] == cj.OUTRO_PERFIL and cj.conferir(cj.TESOURA, {})["perfil_apoio"] == cj.IGUAL_AO_BANZO


def test_chanfro_nos_quatro_cantos(obra):
    _e, c = obra
    assert c["BI1"].comprimento == pytest.approx(12000 + 2 * 30, abs=0.01)
    for k in ("BS1", "BS2"):
        assert c[k].comprimento == pytest.approx(6000 * math.sqrt(1.01) + EM_CIMA, abs=0.01)
    for k in ("M1", "M9"):
        assert c[k].comprimento == pytest.approx(500 + 30 + EM_CIMA, abs=0.01)
        angulos = sorted(math.degrees(math.asin(abs(n[0]))) for n in c[k].pontas)
        assert angulos == pytest.approx([45.0, math.degrees(math.pi / 2 + math.atan(0.1)) / 2], abs=0.01)


def test_nada_bate_no_canto_e_os_do_meio_ficam(obra):
    _e, c = obra
    meio = math.atan(0.1)
    for a, b, x, z, banzo in (("M1", "BS1", 0, 6500, (math.cos(meio), math.sin(meio))), ("M1", "BI1", 0, 6000, (1, 0)),
                              ("M9", "BS2", 12000, 6500, (-math.cos(meio), math.sin(meio))), ("M9", "BI1", 12000, 6000, (-1, 0))):
        # cada um fica do seu lado do plano da bissetriz, e os dois chegam a ele
        n = np.array((banzo[0], banzo[1] - (1 if z == 6000 else -1)))
        lados = [[float((q[0] - x) * n[0] + (q[2] - z) * n[1]) for fa in faces_do_perfil(c[k]) for w in fa for q in [c[k].ponto(*w)]] for k in (a, b)]
        assert max(lados[0]) == pytest.approx(0, abs=0.01) and min(lados[1]) == pytest.approx(0, abs=0.01), (a, b)
    for a, b in (("D1", "M1"), ("D1", "BS1"), ("D8", "M9"), ("D8", "BS2")):
        assert not _dentro(c[a], c[b]), (a, b)
    cos = 1 / math.sqrt(1.01)
    assert c["M2"].comprimento == pytest.approx(650 + 24 + 24 / cos + 2.54, abs=0.2)          # como em test_tesoura_em_u_met37


def test_banzos_diferentes_nao_chanfram():
    """O de baixo mais largo não fecha o canto com o montante: ele entra nas mesas até o fim da dobra, a 37,5 − 2·3 = 31,5 mm do nó."""
    p, e = _com(banzo_inferior="U 200 × 75 × 3,00")
    for m in fb.fabricacao(e, p.criterios).trelicas:
        c = dict(m.peca.perfis)
        assert c["BI1"].comprimento == pytest.approx(12000, abs=0.01)
        assert c["M1"].comprimento == pytest.approx(500 + 31.5 + EM_CIMA, abs=0.01)


def test_diagonais_iguais_na_quebra_do_banzo_inferior():
    """Com o banzo inferior paralelo ao superior, as duas diagonais do nó do meio são espelhadas."""
    p, e = _com(inferior=cj.PARALELO)
    (m,) = fb.fabricacao(e, p.criterios).trelicas
    c = {k: x.comprimento for k, x in m.peca.perfis}
    for i in range(1, 5):
        assert c[f"D{i}"] == pytest.approx(c[f"D{9 - i}"], abs=0.01)
    assert c["D4"] == pytest.approx(c["D3"], abs=0.01)


def test_folha_com_a_nota_do_chanfro():
    from estructo.aplicacoes import metalica_desenho as md
    p, e = _com()
    textos = " ".join(o.anotacao.texto or "" for d in md.documentos(e, p.criterios)[0] for o in d.objetos if o.anotacao is not None)
    assert "cortados em chanfro" in textos and "48° / 45°" in textos


@pytest.mark.parametrize("altura, escala", [(0.3, 10), (0.5, 10), (1.0, 10), (1.5, 15)])
def test_cortes_em_1_para_10(altura, escala):
    """Pedido do Eng. Rodrigo de 01/01/2027: 1:10 sempre que os 125 mm da folha bastam; 1,5 m + 0,15 pedem 1:15."""
    from estructo.aplicacoes import metalica_desenho as md
    p, e = _galpao()
    _tesoura(e, alma=cj.AUTOMATICA, perfil_apoio=cj.IGUAL_AO_BANZO, contorno=cj.PARALELOS, altura=altura)
    (d,) = (d for d in md.documentos(e, p.criterios)[0] if str(d.aplicacao.get("marca", "")).startswith("TS"))
    textos = [o.anotacao.texto for o in d.objetos if o.anotacao is not None]
    assert textos.count(f"ESCALA 1:{escala}") == 2


def test_cortes_na_mesma_escala():
    """Apoio de 0,90 m, que caberia em 1:10 (0,975 m), e o do 1º nó, de 0,90 + 0,3·1,5 = 1,35 m, que pede 1:15: os dois em 1:15."""
    from estructo.aplicacoes import metalica_desenho as md
    p, e = _galpao()
    _tesoura(e, alma=cj.AUTOMATICA, perfil_apoio=cj.IGUAL_AO_BANZO, altura=0.9, inclinacao=0.3)
    (d,) = (d for d in md.documentos(e, p.criterios)[0] if str(d.aplicacao.get("marca", "")).startswith("TS"))
    textos = [o.anotacao.texto for o in d.objetos if o.anotacao is not None]
    assert textos.count("ESCALA 1:15") == 2 and "ESCALA 1:10" not in textos
