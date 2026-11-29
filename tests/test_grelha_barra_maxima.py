"""K.3d6a: comprimento máximo das barras da grelha (CRITGRE do TQS: 1 m para vigas e lajes; D-97). Oráculos à mão.

A barra mais longa que o máximo é dividida em n = teto(L / máximo) partes iguais, como no FOR0003M.GRE do Mod-Padrão
(trecho de 2,15 m em três de 0,717 m). Caso de `test_grelha_pavimento._caso` (vigas 20 × 50 nos bordos de 4,00 × 2,50,
pilares nos cantos), aqui sem a laje: as vigas só têm os nós dos pilares.
"""
import math

import pytest

from estructo.analitico.grelha import LIVRE, _divididos
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

from test_grelha_pavimento import _caso, _de_tipo, _direcao, _gerar, _grau, _pilar, _pontos

pytestmark = pytest.mark.usefixtures("plastifica_face_ao_eixo")      # D-377: oráculos da regra anterior


def _comprimentos(s, barras):
    return sorted(round(math.dist(*_pontos(s, b)), 6) for b in barras)


def _so_vigas():
    proj, ed, cob, laje = _caso(plastifica=False)
    cob.lajes.remove(laje)
    return proj, ed, cob


def test_vigas_divididas_em_partes_iguais():
    """V1 e V2 (4,00 entre os nós dos pilares): teto(4,00 / 1) = 4 partes de 1,00. V3 e V4 (2,50): teto(2,5) = 3
    partes de 0,8333. 14 barras de viga; sem o máximo (critério 0), 4."""
    proj, ed, cob = _so_vigas()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    vigas = _de_tipo(s, "grelha_viga")
    assert _comprimentos(s, vigas) == pytest.approx([2.5 / 3] * 6 + [1.0] * 8, abs=1e-6)
    proj.criterios.append(Criterio("grelha_barra_maxima", 0.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert _comprimentos(s, _de_tipo(s, "grelha_viga")) == pytest.approx([2.5, 2.5, 4.0, 4.0], abs=1e-6)


def test_trechos_das_partes_e_rotulas():
    """Cada parte leva o seu trecho do eixo físico (as cargas da viga vão por ele, K.4b2): os trechos de V1 são (0; 1),
    (1; 2), (2; 3), (3; 4). Máximo 1,5: V1 em teto(4 / 1,5) = 3 partes de 1,3333."""
    proj, ed, cob = _so_vigas()
    v1 = next(v for v in cob.vigas if v.nome == "V1")
    s = _gerar(proj, ed, cob)
    trechos = sorted(b.origem[0].intervalo for b in _de_tipo(s, "grelha_viga") if b.origem[0].elemento_id == v1.id)
    assert trechos == [pytest.approx((k, k + 1.0), abs=1e-6) for k in range(4)]
    proj.criterios.append(Criterio("grelha_barra_maxima", 1.5, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    trechos = sorted(b.origem[0].intervalo for b in _de_tipo(s, "grelha_viga") if b.origem[0].elemento_id == v1.id)
    assert [t[1] - t[0] for t in trechos] == pytest.approx([4 / 3] * 3, abs=1e-6)


def test_malha_da_laje_ja_dentro_do_maximo():
    """Com a laje e malha de 1,00 (o espaçamento da maciça vai até 1 m), as barras de laje ficam iguais com e sem o
    máximo: 17 (oráculo do `test_laje_retangular_malha_nos_e_barras`)."""
    proj, ed, cob, _laje = _caso(plastifica=False)
    assert len(_de_tipo(_gerar(proj, ed, cob), "grelha_laje")) == 17
    proj.criterios.append(Criterio("grelha_barra_maxima", 0.0, "edifício", ed.id))
    assert len(_de_tipo(_gerar(proj, ed, cob), "grelha_laje")) == 17


def test_divididos():
    """[0; 2,15] com máximo 1 → 3 partes (0,71667); [0; 1; 1,5] fica igual; máximo 0 não divide."""
    assert _divididos([0.0, 2.15], 1.0) == pytest.approx([0.0, 2.15 / 3, 4.3 / 3, 2.15])
    assert _divididos([0.0, 1.0, 1.5], 1.0) == pytest.approx([0.0, 1.0, 1.5])
    assert _divididos([0.0, 3.0], 0.0) == [0.0, 3.0]


def _linha_x1(s):
    return [b for b in _de_tipo(s, "grelha_laje") if _direcao(s, b) == "y" and abs(_pontos(s, b)[0][0] - 1.0) < 1e-9]


def test_barras_de_laje_divididas():
    """Malha 1,00 sem G12, máximo 0,4. Linha x = 1 (do eixo da V1, y = 0, ao eixo da V2, y = 2,5) com nós em y = 0, 1,
    2, 2,5: 1,0 → teto(2,5) = 3 partes de 0,3333 (duas vezes) e 0,5 → 2 de 0,25: 8 barras. Linhas em y = 1 e 2, de x = 0
    a 4: 4 × 3 = 12 cada. Total 3 × 8 + 2 × 12 = 48 barras de laje (17 sem o máximo). Comprimento total igual (3 × 2,5 +
    2 × 4 = 15,5) e a soma de largura × comprimento também (a largura da parte é a da linha); nenhuma ponta livre."""
    proj, ed, cob, _laje = _caso(plastifica=False)
    s0 = _gerar(proj, ed, cob)
    proj.criterios.append(Criterio("grelha_barra_maxima", 0.4, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    lajes = _de_tipo(s, "grelha_laje")
    assert len(lajes) == 48
    assert _comprimentos(s, _linha_x1(s)) == pytest.approx([0.25, 0.25] + [1 / 3] * 6, abs=1e-6)
    assert sum(math.dist(*_pontos(s, b)) for b in lajes) == pytest.approx(15.5, abs=1e-6)
    area = lambda g: sum(b.largura_tributaria * math.dist(*_pontos(g, b)) for b in _de_tipo(g, "grelha_laje"))  # noqa: E731
    assert area(s) == pytest.approx(area(s0), abs=1e-6)
    apoios = {v.no for v in s.vinculos}
    assert [n for n, g in _grau(s).items() if g == 1 and n not in apoios] == []


def test_tocos_plastificados_ficam_inteiros():
    """G12 ligado, máximo 0,4. Linha x = 1: toco do eixo da V1 à face (0 a 0,1), 0,1 a 1 (0,9 → 3 × 0,3), 1 a 2 (3 ×
    0,3333), 2 a 2,4 (0,4, inteira) e toco da face ao eixo da V2 (2,4 a 2,5). Os dois tocos de 0,1 seguem
    plastificados."""
    proj, ed, cob, _laje = _caso()
    proj.criterios.append(Criterio("grelha_barra_maxima", 0.4, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    linha = _linha_x1(s)
    assert _comprimentos(s, linha) == pytest.approx([0.1, 0.1, 0.3, 0.3, 0.3] + [1 / 3] * 3 + [0.4], abs=1e-6)
    tocos = [b for b in linha if b.origem[0].motivo == "malha_y_plastificada"]
    assert _comprimentos(s, tocos) == pytest.approx([0.1, 0.1], abs=1e-6)


def test_viga_inclinada_dividida_no_eixo():
    """V4 a 45° de (4, 0) a (6,5; 2,5) (geometria de `test_viga_inclinada_recebe_as_barras_de_laje`): nós (5, 1) e (6,
    2) dão trechos de 1,4142, 1,4142 e 0,7071; com 1 m, 2 + 2 + 1 = 5 partes de 0,7071, todas no eixo (x − y = 4), com
    trechos seguidos de 0 a 3,5355 e sem rótula no meio."""
    ed = Edificio("Grelha", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    proj.criterios.append(Criterio("grelha_espacamento_macica", 1.0, "edifício", ed.id))
    for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (6.5, 2.5), (0.0, 2.5)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    for nome, pts in (("V1", [(0.0, 0.0), (4.0, 0.0)]), ("V2", [(0.0, 2.5), (6.5, 2.5)]),
                      ("V3", [(0.0, 0.0), (0.0, 2.5)]), ("V4", [(4.0, 0.0), (6.5, 2.5)])):
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    cob.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (4.0, 0.0), (6.5, 2.5), (0.0, 2.5)], espessura=0.12))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    v4 = next(v for v in cob.vigas if v.nome == "V4")
    barras = s.barras_de(v4.id)
    assert _comprimentos(s, barras) == pytest.approx([math.sqrt(0.5)] * 5, abs=1e-6)
    assert all(abs(x - y - 4.0) < 1e-6 for b in barras for x, y in _pontos(s, b))
    trechos = sorted(b.origem[0].intervalo for b in barras)
    assert trechos[0][0] == pytest.approx(0.0) and trechos[-1][1] == pytest.approx(2.5 * math.sqrt(2), abs=1e-6)
    assert all(a[1] == pytest.approx(b[0], abs=1e-6) for a, b in zip(trechos, trechos[1:]))
    partes = sorted(barras, key=lambda b: b.origem[0].intervalo)
    assert all(b.liberacoes_j == LIVRE for b in partes[:-1]) and all(b.liberacoes_i == LIVRE for b in partes[1:])
