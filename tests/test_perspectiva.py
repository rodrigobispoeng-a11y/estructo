"""G.10 (DOC-12): perspectivas da estrutura, a geometria da câmera e o estilo. Sem VTK.

Oráculos por cálculo manual:
- Isométrica verdadeira: elevação atan(1/√2) = 35,2644°; da quina frontal esquerda (azimute 225°) a direção do alvo
  para a câmera é (−1, −1, 1)/√3 (cos 35,26° · cos 225° = 0,8165 · (−0,7071) = −0,5774 = −1/√3).
- Base da vista frontal esquerda: direita = f × cima com f = −d o sentido do olhar = (1, −1, 0)/√2 (horizontal);
  cima = z projetado no plano da vista, z − (z·d)·d = (0, 0, 1) − (1/3)(−1, −1, 1) = (1/3, 1/3, 2/3) → (1, 1, 2)/√6
  (componente vertical cos 35,26° = 0,8165 = 2/√6).
- Cubo unitário (0..1)³ visto da frontal esquerda: u = (x − y)/√2 vai de −1/√2 a 1/√2 → largura √2 = 1,4142;
  v = (x + y + 2z)/√6 vai de 0 a 4/√6 → altura 4/√6 = 1,6330 (o hexágono da isométrica, largura · altura
  conhecidas: √2 × 2·√(2/3)).
- Coluna 0,2 × 0,2 × 30 m: v só cresce com z (2/√6 · 30 = 24,49 m); largura (0,2 + 0,2)/√2 = 0,283 m.
- Escala: vista de 40 × 60 m numa área de 500 × 700 mm: 1:100 dá 400 × 600 mm (cabe); 1:75 daria 533 mm (não).
  Livre de 5 em 5: largura pede 40 000/500 = 80, altura 60 000/700 = 85,7 → 1:90.
- Pixels: 100 mm a 300 dpi = 100/25,4 · 300 = 1181,1 → 1182.
"""
import math

import pytest

from estructo import perspectiva as pv
from estructo.geometria.solidos import Prisma


def test_isometrica_da_quina_frontal_esquerda():
    assert pv.ELEVACAO_ISOMETRICA == pytest.approx(35.26439, abs=1e-5)
    d = pv.direcao_da_vista("Frontal esquerda")
    r3 = 1 / math.sqrt(3)
    assert d == pytest.approx((-r3, -r3, r3))
    direita, cima = pv.base_da_vista(d)
    assert direita == pytest.approx((1 / math.sqrt(2), -1 / math.sqrt(2), 0.0))
    r6 = 1 / math.sqrt(6)
    assert cima == pytest.approx((r6, r6, 2 * r6))


def test_quatro_quinas_olham_para_o_centro():
    """Cada quina vê duas fachadas: o sinal de x e de y da direção diz de que lado a câmera está."""
    sinais = {v: tuple(math.copysign(1, c) for c in pv.direcao_da_vista(v)[:2]) for v in pv.VISTAS}
    assert sinais == {"Frontal esquerda": (-1, -1), "Frontal direita": (1, -1),
                      "Posterior direita": (1, 1), "Posterior esquerda": (-1, 1)}


def test_extensao_do_cubo_unitario():
    cubo = [(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)]
    u0, v0, u1, v1 = pv.extensao_projetada(cubo, "Frontal esquerda")
    assert (u1 - u0, v1 - v0) == pytest.approx((math.sqrt(2), 4 / math.sqrt(6)))
    # o mesmo tamanho de qualquer quina (cubo simétrico)
    for v in pv.VISTAS:
        e = pv.extensao_projetada(cubo, v)
        assert (e[2] - e[0], e[3] - e[1]) == pytest.approx((math.sqrt(2), 4 / math.sqrt(6)))


def test_extensao_da_coluna_pelos_prismas():
    p = Prisma("P1:t:1", "P1", "Pilar", "t", 1, ((0, 0), (0.2, 0), (0.2, 0.2), (0, 0.2)), z0=0.0, z1=30.0)
    pts = pv.vertices_dos_prismas([p])
    assert len(pts) == 8
    u0, v0, u1, v1 = pv.extensao_projetada(pts, "Frontal direita")
    assert u1 - u0 == pytest.approx(0.4 / math.sqrt(2))
    # altura: 30 m · 2/√6 mais a planta (0,2 + 0,2)/√6
    assert v1 - v0 == pytest.approx(30 * 2 / math.sqrt(6) + 0.4 / math.sqrt(6))


def test_escala_que_cabe_e_pixels():
    assert pv.escala_que_cabe(40, 60, 500, 700) == 100
    assert pv.escala_que_cabe(40, 60, 600, 900) == 75
    assert pv.escala_que_cabe(4000, 6000, 500, 700) == max(pv.ESCALAS)
    # escala livre de 5 em 5: 40 000/500 = 80 e 60 000/700 = 85,7 → 1:90
    assert pv.escala_que_cabe(40, 60, 500, 700, passo=5) == 90
    assert pv.pixels(100, 300) == 1182
    assert pv.pixels(25.4, 300) == 300
    with pytest.raises(ValueError):
        pv.escala_que_cabe(1, 1, 0, 10)


def test_cor_da_face_esquematico_como_a_referencia():
    e = pv.estilo_pre_definido("Esquemático")
    assert pv.cor_da_face((0, 0, 1), "Laje", e) == "#D4D4BF"
    assert pv.cor_da_face((0, 0, -1), "Viga", e) == "#D4D4BF"
    assert pv.cor_da_face((1, 0, 0), "Pilar", e) == "#9F9F9F"
    assert pv.cor_da_face((0, -1, 0), "Pilar", e) == "#828282"
    assert pv.cor_da_face((0, 0, 1), "Estaca", e) == pv.COR_FUNDACAO_REF
    assert not e.sombras and not e.oclusao and e.textura == "Nenhuma"


def test_estilo_valida_e_volta_do_dict():
    e = pv.estilo_pre_definido("Realista")
    assert e.validar() == []
    assert e.sombras and e.oclusao and e.textura == "Concreto granular"   # escolha de 27/11/2026
    f = pv.EstiloPerspectiva.de_dict(e.para_dict())
    assert f == e
    ruim = pv.EstiloPerspectiva(estilo="X", cores={"Lajes": "vermelho"}, sol_altura=2.0, dpi=1000, textura="?")
    assert len(ruim.validar()) == 5
    # grupo que falta no dado antigo volta com a cor padrão (a do escritório, folha 001 da OBRA-3)
    assert pv.EstiloPerspectiva.de_dict({"cores": {"Lajes": "#FFFFFF"}}).cor("Estaca") == pv.COR_TOPO_ESCRITORIO


def test_sol_unitario_e_na_direcao_pedida():
    e = pv.EstiloPerspectiva(sol_azimute=90.0, sol_altura=30.0, sol_na_vista=False)
    assert pv.sol(e, "Frontal esquerda") == pytest.approx((0.0, math.cos(math.radians(30)), 0.5))
    # acompanhando a vista: 225° + 90° = 315° → (cos 30°·cos 315°, cos 30°·sin 315°, 0,5)
    e.sol_na_vista = True
    c = math.cos(math.radians(30)) / math.sqrt(2)
    assert pv.sol(e, "Frontal esquerda") == pytest.approx((c, -c, 0.5))
