"""T.1b (D-792): laje nervurada com fôrma unidirecional na grelha, como a treliçada (S.5a1, D-190): uma linha por
nervura, a T da nervura com a capa, e na transversal só a capa. Oráculos à mão.

Caso: o da treliçada (`test_grelha_trelicada_s5a`): laje de 3,00 × 2,40 m entre vigas 20 × 50 nos eixos x = 0 e 3,0,
y = 0 e 2,4, fôrma unidirecional de 12 cm (nervuras correndo em x), intereixo 42 cm, vazio de 30 cm embaixo e 33 em
cima, capa 4 cm. A laje é «Nervurada» (o TQS importado: NERV com as medidas de uma direção zeradas, D-521) e tem os
vazios do VNERV: as nervuras ficam entre eles, a meio intereixo do centro de um vazio (hipótese D-792, a mesma regra da
nervurada bidirecional, K.3d8b). Vazio com o centro em y = 0,50 → nervuras em 0,50 − 0,21 = 0,29 (a anterior,
−0,13, fica fora da laje) e a cada 0,42: 0,29, 0,71, 1,13, 1,55, 1,97, 2,39; a de 2,39 cai dentro da V2 (face em
2,30) e não tem barra.
Seção da nervura: a mesma T da vigota do teste da treliçada (A = 0,0294 m², I ≈ 6,6688e-5 m⁴, integrada à parte em
`test_grelha_trelicada_s5a._integrada`); divisor de torção o das nervuras (`grelha_divisor_torcao_nervuras`, 100),
não o da treliçada (200).
"""
import pytest

from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_grelha_pavimento import _gerar, _pilar
from tests.test_grelha_trelicada_s5a import _barra_x, _barra_y, _integrada, _linhas
from tests.test_grelha_trelicada_s5d4 import _no_meio

NERVURAS = [0.29, 0.71, 1.13, 1.55, 1.97]


def _caso(angulo=0.0, centro=(1.5, 0.50), vazios=True):
    ed = Edificio("Nervurada", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                          Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (3.0, 0.0), (3.0, 2.4), (0.0, 2.4)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    for nome, pts in (("V1", [(0.0, 0.0), (3.0, 0.0)]), ("V2", [(0.0, 2.4), (3.0, 2.4)]),
                      ("V3", [(0.0, 0.0), (0.0, 2.4)]), ("V4", [(3.0, 0.0), (3.0, 2.4)])):
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    forma = FormaNervura("LDF L1", "TQS (LDF)", "unidirecional", 0.12, 0.42, 0.30, 0.33)
    vs = [el.VazioLaje(centro, 0.0, 0.0)] if vazios else []
    laje = el.Laje("L1", tipo="Nervurada", contorno=[(0.0, 0.0), (3.0, 0.0), (3.0, 2.4), (0.0, 2.4)], espessura=0.16,
                   nervura=el.NervuraLaje(forma, 0.04, angulo, 0.0, vs))
    cob.lajes.append(laje)
    return proj, ed, cob


def test_nervuras_entre_os_vazios_e_capa_na_transversal():
    proj, ed, cob = _caso()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert _linhas(s, "x") == NERVURAS
    assert _linhas(s, "y") == [round(0.35 * k, 6) for k in range(1, 9)]


def test_secao_e_divisor_das_nervuras():
    proj, ed, cob = _caso()
    s = _gerar(proj, ed, cob)
    secoes = {x.id: x for x in s.secoes}
    a, _zc, i = _integrada()
    nervura = _barra_x(s, 1.13, 1.05, 1.4)
    assert secoes[nervura.secao_id].forma == "T_nervura"
    assert secoes[nervura.secao_id].iy == pytest.approx(i, rel=1e-6)
    assert secoes[nervura.secao_id].area == pytest.approx(a, rel=1e-6)
    assert dict(nervura.modificadores)["grelha"][3] == pytest.approx(1 / 100)      # divisor das nervuras
    capa = _barra_y(s, 1.4, 1.13, 1.55)
    assert secoes[capa.secao_id].iy == pytest.approx(0.35 * 0.04 ** 3 / 12, rel=1e-12)


def test_sem_vazio_a_primeira_a_meio_intereixo_do_bordo():
    """Sem o VNERV, a regra da treliçada (D-190): 0,21 + k·0,42."""
    proj, ed, cob = _caso(vazios=False)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert _linhas(s, "x") == [0.21, 0.63, 1.05, 1.47, 1.89]


def test_girada_90_graus():
    """Nervuras correndo em y: vazio com o centro em x = 0,50 → x = 0,29 + k·0,42; 2,81 ainda antes da face da V4
    (2,90), 3,23 fora."""
    proj, ed, cob = _caso(angulo=90.0, centro=(0.50, 1.2))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert _linhas(s, "y") == [0.29, 0.71, 1.13, 1.55, 1.97, 2.39, 2.81]


def test_girada_89_999_graus_igual_a_90_d1222():
    """D-1222 (hipótese): 89,999° conta como 90° (mesmas linhas da test_girada_90_graus)."""
    proj, ed, cob = _caso(angulo=89.999, centro=(0.50, 1.2))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert _linhas(s, "y") == [0.29, 0.71, 1.13, 1.55, 1.97, 2.39, 2.81]


# --- VI.11e3e4 (D-2550): com as peças (fôrma com comprimento), só as faixas maciças nas pontas das nervuras ------------
# FOR0003M.GRE do TQS V26 (EST-OP-LAJES-UNI2, lajes de 5 × 5 m, 7 peças de 60 cm entre faces de viga a 0,075 e 4,925):
# nenhuma transversal no vão e duas faixas de (4,85 − 7 · 0,60)/2 = 0,325 m de largura e a espessura da laje, a
# 0,075 + 0,325/2 = 0,2375 m do eixo das vigas. No caso daqui: faces em x = 0,10 e 2,90 e 4 peças de 0,60 com os
# centros em 0,60, 1,20, 1,80 e 2,40 (de 0,30 a 2,70): sobra de 0,20 em cada ponta, faixas em 0,20 e 2,80.
def _caso_com_pecas(angulo=0.0):
    proj, ed, cob = _caso(angulo=angulo)
    n = cob.lajes[0].nervura
    n.forma.comprimento = 0.60
    n.vazios = [el.VazioLaje((x, round(0.50 + 0.42 * k, 6)), 0.0, 0.0) for k in range(4) for x in (0.60, 1.20, 1.80, 2.40)]
    return proj, ed, cob


def test_com_as_pecas_so_as_faixas_macicas_das_pontas():
    proj, ed, cob = _caso_com_pecas()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert _linhas(s, "x") == NERVURAS
    assert _linhas(s, "y") == [0.2, 2.8]
    secoes = {x.id: x for x in s.secoes}
    faixa = _barra_y(s, 0.2, 1.13, 1.55)
    assert secoes[faixa.secao_id].iy == pytest.approx(0.20 * 0.16 ** 3 / 12, rel=1e-9)      # a espessura inteira
    assert dict(faixa.modificadores)["grelha"][3] == pytest.approx(1 / 100)


def test_nervura_com_as_pecas_e_o_retangulo_sem_a_mesa():
    """Seção 4 do FOR0003M.GRE: retângulo b 12 × h 30, bf 0. Aqui b médio (0,12 + 0,09)/2 = 0,105 e h 0,16:
    I = 0,105 · 0,16³/12 = 3,584e-5 m⁴, também na nervura junto da borda (largura tributária maior)."""
    proj, ed, cob = _caso_com_pecas()
    s = _gerar(proj, ed, cob)
    secoes = {x.id: x for x in s.secoes}
    for y in NERVURAS:
        nervura = _no_meio(s, y)
        assert secoes[nervura.secao_id].iy == pytest.approx(3.584e-5, rel=1e-6)
        assert dict(nervura.modificadores)["grelha"][3] == pytest.approx(1 / 100)


def test_faixas_das_pontas_desligadas_voltam_as_linhas_da_capa():
    proj, ed, cob = _caso_com_pecas()
    proj.criterios.append(Criterio("grelha_nervurada_uni_faixas_tqs", 0.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert _linhas(s, "y") == [round(0.35 * k, 6) for k in range(1, 9)]


def test_pecas_cortadas_nas_pontas():
    """Peça da ponta de 0,30 m com o centro em 0,45 (de 0,30 a 0,60): a faixa é a do caso inteiro, 0,30 − 0,10 = 0,20 de
    largura, em 0,20. Com ela começando em 0,50, mais de um intereixo (0,42) do contorno: a malha da capa (sem medida)."""
    proj, ed, cob = _caso_com_pecas()
    n = cob.lajes[0].nervura
    n.vazios = [el.VazioLaje((x, round(0.50 + 0.42 * k, 6)), mx, 0.0) for k in range(4)
                for x, mx in ((0.45, 0.30), (0.90, 0.0), (1.50, 0.0), (2.10, 0.0), (2.55, 0.30))]
    assert _linhas(_gerar(proj, ed, cob), "y") == [0.2, 2.8]
    n.vazios = [v for v in n.vazios if v.centro[0] > 0.5] + \
               [el.VazioLaje((0.55, round(0.50 + 0.42 * k, 6)), 0.10, 0.0) for k in range(4)]     # de 0,50 a 0,60
    assert _linhas(_gerar(proj, ed, cob), "y") == CAPA


CAPA = [round(0.35 * k, 6) for k in range(1, 9)]


def test_furo_ou_peca_que_falta_mantem_as_linhas_da_capa():
    """D-2550: sem transversais, a nervura entre dois furos alinhados ficaria solta (mecanismo) e a cortada, em balanço."""
    proj, ed, cob = _caso_com_pecas()
    laje = cob.lajes[0]
    laje.furos = [[(x, 1.0), (x + 0.3, 1.0), (x + 0.3, 1.3), (x, 1.3)] for x in (0.8, 1.9)]
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert set(CAPA) <= set(_linhas(s, "y"))
    laje.furos = []
    laje.nervura.vazios.pop(5)
    assert _linhas(_gerar(proj, ed, cob), "y") == CAPA


def test_pecas_de_face_a_face_sem_faixa():
    """Peças de 0,70 m de 0,10 a 2,90 (as faces): sem sobra, sem faixa."""
    proj, ed, cob = _caso_com_pecas()
    n = cob.lajes[0].nervura
    n.forma.comprimento = 0.70
    n.vazios = [el.VazioLaje((x, round(0.50 + 0.42 * k, 6)), 0.0, 0.0) for k in range(4) for x in (0.45, 1.15, 1.85, 2.55)]
    s = _gerar(proj, ed, cob)
    assert s.erros == [] and _linhas(s, "y") == []
