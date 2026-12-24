"""PRE.16b (24/12/2026): armadura única do pilar pré-moldado.

Oráculo à mão, peça 40 × 40 com 15,00 m: q = 25 × 0,16 = 4,00 kN/m.
- saque com alças a 0,20·L = 3,00 m: negativo 4 × 9/2 = 18,0; positivo 4 × 225/8 − 4 × 15 × 3/2 = 112,5 − 90 = 22,5 kN·m;
- levantamento pelo furo a 2,55 m do topo: negativo 4 × 6,5025/2 = 13,005; reação no pé 4 × 15 × (7,5 − 2,55)/12,45 =
  23,8554 kN; positivo 23,8554²/8 = 71,135 kN·m.
"""
import math

import pytest

from estructo.pilares import peca_unica as pu
from estructo.pilares.arranjos import ArranjoRetangular


def test_momentos_no_saque():
    assert pu.momentos_no_saque(4.0, 15.0, 3.0) == pytest.approx((18.0, 22.5))
    assert pu.momentos_no_saque(4.0, 15.0, 5.0) == pytest.approx((50.0, 0.0))          # o meio também negativo


def test_momentos_no_levantamento():
    assert pu.momentos_no_levantamento(4.0, 15.0, 2.55) == pytest.approx((13.005, 71.135), abs=1e-3)
    # viga biapoiada quando o furo está no topo: q·L²/8
    assert pu.momentos_no_levantamento(4.0, 15.0, 0.0)[1] == pytest.approx(112.5)


def test_momento_resistente_armadura_simples_a_mao():
    """25 × 50, d = 45, 4 ø 16 (8,042 cm²), C25, CA-50: fcd·0,85 = 15,179 MPa; fyd = 434,783 MPa; F = 349,67 kN;
    0,8·x = 349,67/(15 178,6 × 0,25) = 0,092150 m; M = 349,67 × (0,45 − 0,046075) = 141,24 kN·m."""
    a = 4 * math.pi * 0.016 ** 2 / 4
    assert pu.momento_resistente(0.25, 0.50, [(0.45, a)], 25.0) == pytest.approx(141.24, abs=0.05)


def test_momento_resistente_confere_com_o_nucleo_de_flexao_composta():
    """Outro caminho: a parábola-retângulo da `concreto.secao`, integração exata; os dois diagramas da 17.2.2 diferem pouco."""
    from estructo.concreto.secao import Concreto, SecaoConcreto
    from estructo.concreto.secao.elu import momento_resistente
    arr = ArranjoRetangular(4, 3, 20.0)
    barras = arr.barras(0.40, 0.50, cobrimento=0.03, estribo_mm=6.3)
    r = momento_resistente(SecaoConcreto.retangular(Concreto(30.0), 0.40, 0.50, barras), 0.0, math.pi / 2)
    meu = pu.momento_resistente(0.40, 0.50, [(0.25 - x.y, x.area) for x in barras], 30.0)
    assert meu == pytest.approx(math.hypot(r.mx, r.my), rel=0.02)


def test_tensao_no_aco_a_mao():
    """25 × 50, d = 45, 8,042 cm², fck 25: Ecs = 0,8625 × 28 000 = 24 150 MPa, n = 8,6957; n·As = 69,93 cm²;
    12,5·x² = 69,93·(45 − x) → x = 13,3160 cm; z = 45 − x/3 = 40,5613 cm; M = 50 kN·m → σs = 5000/(8,042 × 40,5613) =
    15,328 kN/cm² = 153,3 MPa."""
    a = 4 * math.pi * 0.016 ** 2 / 4
    assert pu.tensao_no_aco(50.0, 0.25, 0.50, [(0.45, a)], 25.0) == pytest.approx(153.3, abs=0.2)


def _dados(comprimento=15.0, **kw):
    q = 25 * 0.16
    fases = pu.fases_da_peca(q, comprimento, 0.2 * comprimento, 0.17 * comprimento, 12.0, 28.0)
    return pu.DadosPeca(0.40, 0.40, comprimento, 0.025, fases, **kw)


def test_fases_do_arranjo():
    """MSd do levantamento = 71,135 × 1,5 × 1,3 = 138,71 kN·m; do saque = 22,5 × 1,95 = 43,875 kN·m."""
    v = pu.verificar_fases(ArranjoRetangular(4, 4, 25.0), _dados(), 8.0)
    assert [(x.fase.nome, x.face) for x in v] == [("saque e transporte", "h"), ("saque e transporte", "b"),
                                                  ("levantamento", "h"), ("levantamento", "b")]
    assert (v[0].msd, v[2].msd) == pytest.approx((43.875, 138.71), abs=0.01)
    assert all(x.atende and x.limite == 250.0 for x in v)


def test_filtro_recusa_pelo_levantamento():
    motivo = pu.FiltroPeca(_dados(), 5.0)(ArranjoRetangular(2, 2, 20.0))
    assert motivo is not None and motivo.startswith("levantamento")


class _R:
    def __init__(self, arranjo):
        self.escolha = self
        self.arranjo = arranjo


def test_arranjo_unico_vale_para_todos_os_lances():
    """Lances sintéticos: o de baixo aceita qualquer um dos três arranjos; o de cima recusa o segundo. O único comum acima do
    primeiro é o terceiro."""
    leve, medio, pesado = (ArranjoRetangular(3, 3, f) for f in (20.0, 25.0, 32.0))
    aceita = {"baixo": (medio, pesado), "cima": (leve, pesado)}

    def dimensionar(k, filtro):
        for a in aceita[k]:
            if filtro(a) is None:
                return _R(a)
        raise ValueError("nenhum")
    res = pu.arranjo_unico(("baixo", "cima"), dimensionar, pu.FiltroPeca(_dados(3.0), 5.0))
    assert {r.arranjo for r in res.values()} == {pesado}


def test_barra_de_doze_metros_com_traspasse():
    """15,00 m menos 2 × 2,5 cm = 1495 cm: 1200 da base e, com 100 cm de traspasse, 1495 − 1100 = 395 em cima."""
    a, b = pu.cortar_barra(15.0, 0.025, 100)
    assert (a.inicio, a.comprimento_cm) == (pytest.approx(0.025), 1200)
    assert (b.inicio, b.comprimento_cm) == (pytest.approx(11.025), 395)
    assert [x.comprimento_cm for x in pu.cortar_barra(8.0, 0.03, 80)] == [794]


def test_faixas_de_estribos():
    """Trechos vizinhos iguais viram um só: 2,5 a 400 cm c/ 20 = 397,5/20 → 20; 400 a 597,5 c/ 10 = 19,75 → 20, mais o do fim."""
    f = pu.faixas_de_estribos([(0.0, 2.0, 20.0), (2.0, 4.0, 20.0), (4.0, 6.0, 10.0)], 6.0, 0.025)
    assert [(x.s0, x.s1, x.espacamento_cm, x.quantidade) for x in f] == [
        (0.025, 4.0, 20.0, 20), (4.0, pytest.approx(5.975), 10.0, 21)]


def test_cortante_do_icamento():
    """Saque: maior de q·a = 12 e q·(L/2 − a) = 18 kN; × 1,95 = 35,1 kN."""
    (_f, v, vc), _ = pu.cortante_do_icamento(_dados())
    assert v == pytest.approx(35.1)
    assert vc > v
