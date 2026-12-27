"""PRE.16g (D-3623): barras e laços da viga pré-moldada por dentro do estribo mais grosso da peça, e a costura abaixo das barras de cima."""
import pytest
from test_viga_peca_unica_pre16c import _dados

from estructo.vigas import peca_unica as pv
from estructo.vigas import ponta_pre_moldada as pt


def _secao(b, h):
    return pv.secao_da_peca(((0.0, 0.0), (b, 0.0), (b, h), (0.0, h)), "")


def test_suspensao_mais_grossa_que_o_estribo_recua_barras_e_lacos():
    """20 × 70 com 40 kN/m: estribo ø 5 na alma e suspensão ø 6,3. Barra de baixo ø 16 com o centro a 2,5 + 0,63 + 0,8 = 3,93 cm da face, e o
    laço com 20 − 5 − 1,26 = 13,74 → 13 cm. O tirante do dente assenta no estribo ø 5 dele: 35 + 2,5 + 0,5 + 0,625."""
    r = pv.armar(_dados())
    p = r.pontas[0]
    assert (r.estribo_mm, p.suspensao.phi, p.estribos.phi, r.recuo_mm) == (5.0, 6.3, 5.0, 6.3)
    assert min(b.x for b in r.baixo.barras) == pytest.approx(3.93) and r.baixo.phi == 16.0
    assert {p.tirante.largura_cm, p.costura.largura_cm, p.adicionais.largura_cm} == {13}
    assert p.tirante.y[0] == pytest.approx(0.35 + 0.025 + 0.005 + p.tirante.phi / 2000)


@pytest.mark.parametrize("b, h, q, vao", [(0.30, 0.40, 40.0, 5.0), (0.30, 0.30, 30.0, 4.0), (0.30, 0.50, 40.0, 6.0)])
def test_costura_abaixo_das_barras_de_cima(b, h, q, vao):
    r = pv.armar(_dados(_secao(b, h), q=q, vao=vao, dentes=(None, None), peso=25 * b * h))
    fundo_das_de_cima = h - max(x.prof + x.phi / 20 for x in r.cima.barras) / 100
    for p in r.pontas:
        assert p.costura.y[-1] + p.costura.phi / 2000 <= fundo_das_de_cima + 1e-9
        assert p.costura.area >= p.necessarias["costura"] - 1e-9


def test_faixa_da_costura_encurta_na_ponta_baixa():
    """Do tirante às barras de cima sobram 14 cm; menos meio ø 5 dá 13,75, e na faixa de 20 cm com laços a cada 6,5 eram 4: agora 2, a 6,875."""
    assert pt._costura(0.5, 0.20, 0.30, 0.10, 1.0, 0.065) == (4, 5.0, pytest.approx(0.05))
    n, phi, s = pt._costura(0.5, 0.20, 0.30, 0.10, 0.14, 0.065)
    assert (n, phi, s) == (2, 5.0, pytest.approx(0.06875))
    with pytest.raises(pt.PontaNaoAtende, match="costura"):
        pt._costura(0.5, 0.20, 0.30, 0.10, 0.04, 0.065)


def test_aviso_do_laco_estreito_para_a_dobra():
    """Alma de 12 cm: laço de 5 cm, e o ø 12,5 com pino de 5φ pede 6,25 + 2,5 = 8,75 → 9 cm."""
    x = pt.Laco(1, 12.5, 80, 5, (0.1,))
    assert pt.largura_da_dobra(x) == 9 and pt.largura_da_dobra(pt.Laco(1, 12.5, 80, 9, (0.1,))) is None
