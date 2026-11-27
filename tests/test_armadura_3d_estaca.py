"""Estaca no 3D (frente «Detalhe de armadura em 3D», P.4e3d2c, 24/11/2026): a armação do FundaCalc (D-254) colocada
em 3D pela geometria do detalhe. Oráculos à mão no próprio teste."""
import math

import pytest

from estructo.colisao import colocacao as co
from estructo.colisao import ocorrencias as oc
from estructo.fundacoes.estacas import detalhe as de


@pytest.fixture(scope="module")
def e40():
    doc, _res, _ra = de.documento(de.Estaca(0.40, 12.0))
    return doc, co.do_documento(doc)


def _raio_meio_lado(b):
    """Distância do eixo ao meio de um lado do polígono (o raio do círculo inscrito)."""
    (x0, y0, _), (x1, y1, _) = b.pontos[0], b.pontos[1]
    return math.hypot((x0 + x1) / 2, (y0 + y1) / 2)


def test_geometria_da_armacao_a_mao(e40):
    """Hélice contínua ø40, L = 12 m, armação mínima do FundaCalc: 6 ø12,5, estribo ø6,3 C/15, c = 4,5 cm, 4 m de
    armadura com cone de 1 m. À mão (cm):
    - eixo do estribo r_est = 20 − 4,5 − 0,63/2 = 15,185; das barras r_bar = 15,185 − 0,315 − 0,625 = 14,245;
    - arranque 40ø = 50; ponta das barras no cone r_ponta = 0,6 · 14,245 = 8,547 → 8,5 (ao mm);
    - estribos N1 do fundo do bloco até −(400 − 100) = −300, a cada 15: ⌊300/15⌋ + 1 = 21."""
    doc, c = e40
    n2 = sorted((b for b in c.barras if b.marca == 2), key=lambda b: b.id)
    assert len(n2) == 6 and all(b.bitola == 12.5 for b in n2)
    b = n2[0]                                             # a 1ª em −90°
    assert b.pontos[0] == pytest.approx((0.0, -0.14245, 0.50), abs=1e-9)
    assert b.pontos[1] == pytest.approx((0.0, -0.14245, -3.00), abs=1e-9)
    assert b.pontos[2] == pytest.approx((0.0, -0.085, -4.00), abs=1e-9)
    n1 = [b for b in c.barras if b.marca == 1]
    assert len(n1) == 21 and all(b.fechada and b.bitola == 6.3 for b in n1)
    assert sorted(round(b.pontos[0][2], 9) for b in n1) == pytest.approx([-0.15 * k for k in range(20, -1, -1)])
    assert all(_raio_meio_lado(b) == pytest.approx(0.15185, abs=1e-9) for b in n1)
    assert len(n1[0].pontos) == 6 * 8                     # 8 lados por vão entre barras, como o pilar circular


def test_anel_do_cone_encosta_na_barra_inclinada(e40):
    """N5 em z = −3,15: t = (315 − 300)/100 = 0,15; barra no raio 14,245 − (14,245 − 8,5) · 0,15 = 13,38325;
    tg α = 5,745/100, cos α = 1/√(1 + 0,05745²) = 0,9983541; o anel no raio 13,38325 + 0,94/0,9983541 = 14,324800
    (na perpendicular à barra inclinada, a (6,3 + 12,5)/2 = 9,4 mm do eixo dela)."""
    _doc, c = e40
    n5 = [b for b in c.barras if b.marca == 5]
    assert len(n5) == 6
    a = next(b for b in n5 if abs(b.pontos[0][2] + 3.15) < 1e-9)
    assert _raio_meio_lado(a) == pytest.approx(0.14324800, abs=1e-8)


def test_estaca_sem_conflito_grave(e40):
    _doc, c = e40
    assert [o for o in oc.verificar(c.barras, c.hospedeiros, c.contatos) if o.severidade != "leve"] == []


def test_estaca_curta_mostra_os_achados_do_detalhe():
    """ø30 com 3 m (armadura integral até a ponta): o 3D acusa, sem esconder, o que vem do detalhe do FundaCalc: as
    barras chegam à ponta da estaca (C3 no fundo). Sem reforço em X: estaca com menos de 4 m não leva enrijecedor
    (Eng. Rodrigo, 24/11/2026)."""
    doc, _res, _ra = de.documento(de.Estaca(0.30, 3.0))
    c = co.do_documento(doc)
    assert not [b for b in c.barras if b.marca == 3]
    occ = [o for o in oc.verificar(c.barras, c.hospedeiros, c.contatos) if o.severidade != "leve"]
    tipos = {(o.classe, tuple(sorted(i.split("#")[0] for i in o.ids))) for o in occ}
    assert tipos == {("C3", ("N2", "estaca")), ("C3", ("N4", "estaca"))}


@pytest.mark.parametrize("comprimento,tem_x", [(3.99, False), (4.0, True)])
def test_reforco_em_x_so_a_partir_de_4_m(comprimento, tem_x):
    """Regra do escritório (Eng. Rodrigo, 24/11/2026): estaca com menos de 4 m não leva o enrijecedor em X (N3)."""
    from estructo.fundacoes.estacas.fundacalc import dxf_armadura as dx
    _doc, res, ra = de.documento(de.Estaca(0.30, comprimento))
    assert (dx.detalhe(res, ra).n_x > 0) is tem_x
    assert any(p.pos == "3" for p in dx.posicoes(res, ra)) is tem_x
