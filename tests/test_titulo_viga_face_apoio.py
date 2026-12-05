"""Pedido do Eng. Rodrigo (05/12/2026 11h35 Cuiabá): o título e a dimensão da viga ficam posicionados a partir da FACE
do apoio (pilar ou viga em que ela se apoia), como se a viga começasse de fato nela, e não da ponta do eixo dentro do
pilar.

Oráculos à mão (modelo de `test_tag_inteligente_05_12`): P1 20 × 40 cm no centro (0; 0) → face em x = +0,10 m. V1 de
(0; 0) a (6; 0): o título começa na face + FOLGA_ROTULO_VIGA (0,15) = 0,25 m (antes 0,15, dentro do pilar).
V2 de (3; 0) a (3; 4), apoiada na V1 (14 cm de largura, faces em y = ±0,07): título em y = 0,07 + 0,15 = 0,22 m.
"""
import pytest

from estructo import planta as pl
from tests.test_tag_inteligente_05_12 import _modelo


def _fig(e, pav, nome):
    return next(f for f in pl.figuras_da_planta(e, pav) if f.tipo == "Viga" and f.titulo == nome)


def test_titulo_comeca_na_face_do_pilar_e_da_viga_de_apoio():
    e, tipo = _modelo()
    assert pl.FOLGA_ROTULO_VIGA == pytest.approx(0.15)
    v1 = _fig(e, tipo.id, "V1")
    assert v1.posicao_rotulo[0] == pytest.approx(0.10 + 0.15)
    v2 = _fig(e, tipo.id, "V2")
    assert v2.posicao_rotulo[1] == pytest.approx(0.07 + 0.15)


def test_recuo_ate_a_face():
    quadrado = [(-0.1, -0.2), (0.1, -0.2), (0.1, 0.2), (-0.1, 0.2)]
    assert pl.recuo_ate_a_face((0.0, 0.0), (1.0, 0.0), [quadrado]) == pytest.approx(0.1)
    assert pl.recuo_ate_a_face((0.0, 0.0), (0.0, 1.0), [quadrado]) == pytest.approx(0.2)
    assert pl.recuo_ate_a_face((1.0, 0.0), (1.0, 0.0), [quadrado]) == 0.0          # fora do apoio: sem recuo
    # ponta no canto de um pilar em L: sai pela primeira face cruzada
    l_ = [(0, 0), (0.6, 0), (0.6, 0.2), (0.2, 0.2), (0.2, 0.6), (0, 0.6)]
    assert pl.recuo_ate_a_face((0.1, 0.1), (0.0, 1.0), [l_]) == pytest.approx(0.5)
    assert pl.recuo_ate_a_face((0.1, 0.1), (1.0, 0.0), [l_]) == pytest.approx(0.5)


def test_continuacao_alinhada_nao_e_apoio():
    """Viga que continua outra no mesmo alinhamento (ponta dentro da faixa dela, mas paralela): sem recuo."""
    from estructo.modelo.elementos import Viga
    e, tipo = _modelo()
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    nova = Viga(nome="V9", pontos=[(6.0, 0.0), (9.0, 0.0)], b=v1.b, h=v1.h)
    tipo.vigas.append(nova)
    f = _fig(e, tipo.id, "V9")
    # a ponta (6; 0) está no P2 (face em x = 6,10): recua só até a face do pilar, não ao longo da V1
    assert f.posicao_rotulo[0] == pytest.approx(6.10 + 0.15)
