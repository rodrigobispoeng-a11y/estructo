"""S.3c-1: mola G11 ligado (apoio elástico independente da barra de laje no pilar) pela fórmula que o TQS V22 grava no
.GRE (deduzida dos arquivos do Mod-Padrão na pasta privada, Cobertura e Tipo: 5 apoios distintos, 3 números cada,
batem a 4 algarismos; hipótese medida, D-186; o CT-D1 confirma).

O que o .GRE mostra: a barra de laje para na face do pilar; uma barra RIGID leva da face a um nó dentro do pilar, a
d/2 da face (d = corda do pilar na direção da barra); o nó tem a mola de um "pilar fictício" de largura b (a largura
da barra de laje) e comprimento d, com o lance acima tomado igual ao de baixo quando o pilar continua (Σ = 2/L) e
só o de baixo no topo do pilar (Σ = 1/L; seis apoios de topo na Cobertura do Mod-Padrão):
- giro em torno do eixo da barra: 4·E·(d·b³/12)·Σ/divisor de rotação G11 (4);
- giro de flexão da barra: 4·E·(b·d³/12)·Σ/4;
- translação em Z: E·b·d/L/divisor em Z G11 (4).
A barra que atravessa o pilar (as duas faces na mesma linha) tem um nó só no meio, ligado às duas faces.
CT-D1-0 (.GRE do Tipo e da Cobertura, D-186): d = mín(corda; 1,5·h), h a altura da barra de laje: com laje de 0,12 e
pilares de 0,20 a 0,30, o nó fica a 0,09 da face (d = 0,18); no Mod-Padrão, pilar de 0,40 com nervurada de 0,25,
d = 0,375 e duas molas (uma por face), sem ligação. Aqui as lajes têm 0,12: d = 0,18 nos pilares de 0,20.

No Estructo a mola vai ao nó da face, com o braço rígido r (da face ao nó do meio) levado para ela (corpo rígido,
Beer e Johnston): w_meio = w_face + θx·r_y − θy·r_x, K_face = Tᵀ·K_meio·T.

Conta à mão (C30 granito: Ecs = (0,8 + 0,2·30/80)·5600·√30 MPa, NBR 6118:2023 8.2.8), pilares 20 × 20, lance de baixo
L = 3,00 m e nenhum acima.
"""
import math

import numpy as np
import pytest

from estructo.analitico import cargas, grelha
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.analitico.solver import snapshot as ss
from test_grelha_pavimento import _caso, _gerar, _no_em, _pilar

ECS = (0.8 + 0.2 * 30 / 80) * 5600 * math.sqrt(30) * 1000      # kN/m²
GLS = ("UZ", "RX", "RY")


def _matriz(s, v):
    """Matriz 3 × 3 (UZ, RX, RY) do vínculo, em kN/m, kN e kN·m/rad, pelo adaptador do solver."""
    e = ss.modulos(next(m.fck for m in s.materiais if m.id == v.mola_regra.material_id))[0]
    k = np.zeros((3, 3))
    for a, b, c in v.mola_regra.coeficientes:
        i, j = GLS.index(a), GLS.index(b)
        k[i, j] += e * c
        if i != j:
            k[j, i] += e * c
    return k


def _esperada(b, d, L, t, r, continua=False):
    """Mola do nó do meio nos eixos da barra (t ao longo dela, n perpendicular), levada aos eixos globais e à face."""
    soma = (2.0 if continua else 1.0) / L
    k_t = 4 * ECS * (d * b ** 3 / 12) * soma / 4
    k_n = 4 * ECS * (b * d ** 3 / 12) * soma / 4
    k_z = ECS * b * d / L / 4
    n = (-t[1], t[0])
    rot = k_t * np.outer(t, t) + k_n * np.outer(n, n)
    meio = np.zeros((3, 3))
    meio[0, 0] = k_z
    meio[1:, 1:] = rot
    T = np.array([[1.0, r[1], -r[0]], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])
    return T.T @ meio @ T


def _vinculo_em(s, x, y):
    (no,) = _no_em(s, x, y)
    (v,) = [v for v in s.vinculos if v.no == no.id]
    return v


def test_g11_canto_de_laje_lisa_conta_a_mao():
    """Malha de 0,50 m sem vigas: a linha x = 0 (contorno, largura 0,25) chega à face do P1 em (0; 0,1) vindo de +y.
    Corda do pilar na direção −y: 0,20 (de y = 0,1 a −0,1) > 1,5 × 0,12 = 0,18: d = 0,18, braço r = (0; −0,09)."""
    proj, ed, cob, _laje = _caso(espacamento=0.5, vigas=(), plastifica=False)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    v = _vinculo_em(s, 0.0, 0.1)
    assert v.restricoes == (False,) * 6 and "G11" in v.mola_regra.regra
    assert (v.mola_regra.redmol, v.mola_regra.redmol_z) == (4.0, 4.0)
    esperado = _esperada(0.25, 0.18, 3.0, (0.0, -1.0), (0.0, -0.09))
    assert np.allclose(_matriz(s, v), esperado, rtol=1e-9, atol=1e-6)
    # números à mão (topo do pilar, Σ = 1/3): k_z = E·0,25·0,18/3/4; flexão (em torno de X) = E·0,25·0,18³/12/3 +
    # k_z·0,09²; UZ–RX = k_z·(−0,09); giro em torno da barra (Y) = E·0,18·0,25³/12/3
    k_z = ECS * 0.045 / 12
    assert _matriz(s, v)[0, 0] == pytest.approx(k_z, rel=1e-9)
    assert _matriz(s, v)[1, 1] == pytest.approx(ECS * 0.25 * 0.18 ** 3 / 12 / 3 + k_z * 0.0081, rel=1e-9)
    assert _matriz(s, v)[0, 1] == pytest.approx(-0.09 * k_z, rel=1e-9)
    assert _matriz(s, v)[2, 2] == pytest.approx(ECS * 0.18 * 0.25 ** 3 / 12 / 3, rel=1e-9)


def _elos(s):
    return {tuple(sorted(((round(s.no(b.no_i).x, 6), round(s.no(b.no_i).y, 6)),
                          (round(s.no(b.no_j).x, 6), round(s.no(b.no_j).y, 6))))) for b in s.barras
            if b.tipo == "elo_rigido"}


def _por_face(proj, ed):
    """D-1070: o P5 no meio da laje, sem viga, vai por padrão ao nó no centroide (test_grelha_pilar_na_laje); estes
    testes medem o G11 por face (D-186), que fica com o critério desligado e vale no pilar com viga."""
    proj.criterios.append(Criterio("grelha_pilar_sem_viga_no_centroide", 0.0, "edifício", ed.id))
    # D-1931: idem para a linha que atravessa o pilar (com ou sem viga); estes testes medem o G11 por face (D-186)
    proj.criterios.append(Criterio("grelha_linha_atravessa_pilar_no_centroide", 0.0, "edifício", ed.id))


def test_g11_linha_que_atravessa_o_pilar_curto_tem_um_apoio_so():
    """P5 16 × 16 em (1,2; 1,2) dentro da laje de 0,12, malha de 35 cm: corda 0,16 ≤ 1,5 × 0,12 = 0,18. A linha
    x = 1,2 chega às faces (1,2; 1,12) e (1,2; 1,28), a y = 1,2 às faces (1,12; 1,2) e (1,28; 1,2). Como no .GRE
    (Mod-Padrão, pilares de 0,14): um apoio por linha (no nó da face de menor coordenada, com o braço até o
    centroide), as duas faces ligadas por elo rígido; 2 apoios e 2 elos no P5. Largura das barras: a linha x = 1,2
    tem as vizinhas em 1,05 e 1,40 (malha de 35 cm a partir de 0): 0,075 + 0,10 = 0,175."""
    proj, ed, cob, _laje = _caso(espacamento=None, plastifica=False)
    _por_face(proj, ed)
    p5 = _pilar(ed, "P5", 1.2, 1.2, ed.pavimentos[0], ed.pavimentos[0], b=0.16, h=0.16)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    do_p5 = [v for v in s.vinculos if v.origem[0].elemento_id == p5.id]
    assert len(do_p5) == 2
    assert _elos(s) == {((1.12, 1.2), (1.28, 1.2)), ((1.2, 1.12), (1.2, 1.28))}
    larguras = {round(b.largura_tributaria, 9) for b in s.barras if b.tipo == "grelha_laje"
                and any(abs(s.no(n).x - 1.2) < 1e-9 and abs(s.no(n).y - y) < 1e-9 for n in (b.no_i, b.no_j)
                        for y in (1.12, 1.28))}
    assert larguras == {0.175}
    v = _vinculo_em(s, 1.2, 1.12)                   # sobe para +y: braço até o centroide (0; +0,08)
    assert np.allclose(_matriz(s, v), _esperada(0.175, 0.16, 3.0, (0.0, 1.0), (0.0, 0.08)), rtol=1e-9, atol=1e-6)
    v = _vinculo_em(s, 1.12, 1.2)
    assert np.allclose(_matriz(s, v), _esperada(0.175, 0.16, 3.0, (1.0, 0.0), (0.08, 0.0)), rtol=1e-9, atol=1e-6)


def test_g11_pilar_mais_largo_que_1_5_h_tem_uma_mola_por_face():
    """P5 20 × 20 em (1,2; 1,2): corda 0,20 > 0,18, então, como no .GRE do Mod-Padrão (pilar de 0,40, nervurada de
    0,25: dois nós a 0,1875 das faces), cada face tem a sua mola com d = 0,18 e braço de 0,09, sem elo entre elas:
    4 apoios no P5. Face (1,2; 1,3) desce para −y: braço (0; −0,09)."""
    proj, ed, cob, _laje = _caso(espacamento=None, plastifica=False)
    _por_face(proj, ed)
    p5 = _pilar(ed, "P5", 1.2, 1.2, ed.pavimentos[0], ed.pavimentos[0])
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert len([v for v in s.vinculos if v.origem[0].elemento_id == p5.id]) == 4
    assert _elos(s) == set()
    v = _vinculo_em(s, 1.2, 1.1)
    assert np.allclose(_matriz(s, v), _esperada(0.175, 0.18, 3.0, (0.0, 1.0), (0.0, 0.09)), rtol=1e-9, atol=1e-6)
    v = _vinculo_em(s, 1.2, 1.3)
    assert np.allclose(_matriz(s, v), _esperada(0.175, 0.18, 3.0, (0.0, -1.0), (0.0, -0.09)), rtol=1e-9, atol=1e-6)


def test_laje_lisa_com_g11_resolve_com_equilibrio():
    """Com a fórmula, a laje lisa com os critérios padrão resolve: soma das reações = peso da laje (25 × 0,12 ×
    (4,00 × 2,50 − 4 × 0,10 × 0,10) = 29,88 kN, o quarto de cada pilar de canto dentro do contorno sai)."""
    proj, ed, cob, _laje = _caso(vigas=(), plastifica=False)
    g = cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    erros, _avisos = ss.capacidades(g, "PP")
    assert erros == []
    r = ss.resolver_snapshot(g, "PP")
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(25 * 0.12 * (10.0 - 0.04), rel=1e-9)


def test_g11_pilar_que_continua_toma_o_lance_de_cima_igual_ao_de_baixo():
    """Pilares 20 × 20 da Fundação (0) até o Tipo (3,0 a 5,5): na grelha do Tipo, lance de baixo 3,00 m e de cima 2,50 m.
    Como no .GRE (Cobertura do Mod-Padrão, lances de 2,8 e 2,3): Σ = 2/3,00, não 1/3,00 + 1/2,50. Laje lisa 4,00 × 2,50,
    malha de 0,50 m: a linha x = 0 chega à face do P1 em (0; 0,1), b = 0,25, d = 0,20."""
    ed = Edificio("G", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Tipo", 3.0, 2.5, "Tipo"),
                                                  Pavimento("Cobertura", 5.5, 2.5, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, tipo, _cob = ed.pavimentos
    proj.criterios.append(Criterio("grelha_espacamento_macica", 0.5, "edifício", ed.id))
    proj.criterios.append(Criterio("grelha_plastifica_lajes_vigas", 0.0, "edifício", ed.id))
    for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, tipo)
    tipo.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)], espessura=0.12))
    s = grelha.gerar(proj, ed, tipo.id)
    assert s.erros == []
    v = _vinculo_em(s, 0.0, 0.1)
    esperado = _esperada(0.25, 0.18, 3.0, (0.0, -1.0), (0.0, -0.09), continua=True)
    assert np.allclose(_matriz(s, v), esperado, rtol=1e-9, atol=1e-6)
    assert _matriz(s, v)[2, 2] == pytest.approx(2 * ECS * 0.18 * 0.25 ** 3 / 12 / 3, rel=1e-9)
