"""S.5a1: grelha da laje treliçada unidirecional (vigotas do catálogo, transversal só pela capa; D-190). Oráculos à mão.

Caso: laje treliçada de 3,00 × 2,40 m (eixos das vigas 20 × 50 em x = 0 e 3,0, y = 0 e 2,4; pilares 20 × 20 nos
cantos), fôrma unidirecional de 12 cm (vigotas correndo em x da fôrma), intereixo 42 cm, enchimento de 30 cm embaixo e
33 em cima (vigota com nervura de 12 cm embaixo e 9 em cima), capa 4 cm (espessura 16 cm).

Linhas das vigotas (hipótese D-190): a primeira a meio intereixo do bordo do contorno, depois a cada intereixo:
y = 0,21 + k·0,42 dentro de [0; 2,4] → 0,21, 0,63, 1,05, 1,47, 1,89, 2,31; a de 2,31 fica dentro da faixa da viga V2
(face em 2,30) e não tem barra, e a de 1,89 leva a faixa até a face: largura 0,21 + 0,41 = 0,62.
Linhas transversais (só a capa) no espaçamento do critério `grelha_espacamento_trelicada` (0,35, origem 0, como a
malha da maciça): x = 0,35, 0,70, …, 2,80 (x = 0 e 3,0 caem nas vigas).

Seção T da vigota: inércia conferida por integração numérica da largura b(z) da seção (trapézio de 0,12 a 0,09 em
0 ≤ z ≤ 0,12, capa de 0,42 em 0,12 ≤ z ≤ 0,16), independente das fórmulas do trapézio de `formas_nervura`:
A = ∫ b dz, zc = ∫ b z dz / A, I = ∫ b (z − zc)² dz. À mão: A = 0,0126 + 0,0168 = 0,0294 m², zc = 0,10449 m,
I ≈ 6,6688e-5 m⁴ (trapézio 1,5017e-5 + 0,0126·0,047347² ; capa 2,24e-6 + 0,0168·0,035510²).
"""
import pytest

from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_grelha_pavimento import _de_tipo, _direcao, _gerar, _pilar, _pontos

pytestmark = pytest.mark.usefixtures("plastifica_face_ao_eixo", "trelicada_antes_da_s5d3",
                                         "nervurada_plastifica_antes_d2300")  # D-2300: G12 na planta nervurada   # D-377, S.5d3: regra anterior

VIGOTAS = [0.21, 0.63, 1.05, 1.47, 1.89]   # a de 2,31 cai dentro da V2 (face em 2,30): sem barra


def _integrada():
    """A, zc e I da seção T da vigota por soma de faixas finas (regra do ponto médio, 20 000 faixas)."""
    n, h, capa = 20000, 0.12, 0.04
    faixas = []
    for i in range(n):
        z = (i + 0.5) * h / n
        faixas.append((0.12 + (0.09 - 0.12) * z / h, z, h / n))
    for i in range(n):
        faixas.append((0.42, h + (i + 0.5) * capa / n, capa / n))
    a = sum(b * dz for b, _z, dz in faixas)
    zc = sum(b * z * dz for b, z, dz in faixas) / a
    i = sum(b * dz * ((z - zc) ** 2 + dz ** 2 / 12) for b, z, dz in faixas)
    return a, zc, i


def _caso(angulo=0.0, forma=None, nervura=True, lx=3.0, ly=2.4):
    ed = Edificio("Treliçada", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                          Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (lx, 0.0), (lx, ly), (0.0, ly)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    for nome, pts in (("V1", [(0.0, 0.0), (lx, 0.0)]), ("V2", [(0.0, ly), (lx, ly)]),
                      ("V3", [(0.0, 0.0), (0.0, ly)]), ("V4", [(lx, 0.0), (lx, ly)])):
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    forma = forma or FormaNervura("TR12", "Teste", "unidirecional", 0.12, 0.42, 0.30, 0.33)
    laje = el.Laje("L1", tipo="Treliçada", contorno=[(0.0, 0.0), (lx, 0.0), (lx, ly), (0.0, ly)], espessura=0.16,
                   nervura=el.NervuraLaje(forma, 0.04, angulo, 0.0) if nervura else None)
    cob.lajes.append(laje)
    return proj, ed, cob, laje


def _linhas(s, direcao):
    k = 1 if direcao == "x" else 0
    return sorted({round(_pontos(s, b)[0][k], 6) for b in _de_tipo(s, "grelha_laje") if _direcao(s, b) == direcao})


def _barra_x(s, y, x0, x1):
    for b in _de_tipo(s, "grelha_laje"):
        (xa, ya), (xb, yb) = _pontos(s, b)
        if _direcao(s, b) == "x" and abs(ya - y) < 1e-6 and {round(xa, 6), round(xb, 6)} == {x0, x1}:
            return b
    raise AssertionError(f"sem barra em y = {y} de {x0} a {x1}")


def _barra_y(s, x, y0, y1):
    for b in _de_tipo(s, "grelha_laje"):
        (xa, ya), (xb, yb) = _pontos(s, b)
        if _direcao(s, b) == "y" and abs(xa - x) < 1e-6 and {round(ya, 6), round(yb, 6)} == {y0, y1}:
            return b
    raise AssertionError(f"sem barra em x = {x} de {y0} a {y1}")


def test_linhas_das_vigotas_e_da_capa():
    proj, ed, cob, _laje = _caso()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert _linhas(s, "x") == VIGOTAS
    assert _linhas(s, "y") == [round(0.35 * k, 6) for k in range(1, 9)]


def test_secao_da_vigota_e_da_capa():
    proj, ed, cob, _laje = _caso()
    s = _gerar(proj, ed, cob)
    secoes = {x.id: x for x in s.secoes}
    a, _zc, i = _integrada()
    assert a == pytest.approx(0.0294, rel=1e-9) and i == pytest.approx(6.6688e-5, rel=1e-4)   # conta à mão
    vigota = _barra_x(s, 1.05, 1.05, 1.4)
    sec = secoes[vigota.secao_id]
    assert vigota.largura_tributaria == pytest.approx(0.42)
    assert sec.forma == "T_nervura"
    assert sec.iy == pytest.approx(i, rel=1e-6) and sec.area == pytest.approx(a, rel=1e-6)
    assert dict(vigota.modificadores)["grelha"][3] == pytest.approx(1 / 200)    # divisor da treliçada (NERVURA.DAT)
    capa = _barra_y(s, 1.4, 1.05, 1.47)
    sec = secoes[capa.secao_id]
    assert capa.largura_tributaria == pytest.approx(0.35)
    assert sec.forma == "Retangular" and sec.iy == pytest.approx(0.35 * 0.04 ** 3 / 12, rel=1e-12)
    assert dict(capa.modificadores)["grelha"][3] == pytest.approx(1 / 6)       # G1 das lajes


def test_criterios_da_trelicada():
    proj, ed, cob, _laje = _caso()
    proj.criterios += [Criterio("grelha_divisor_torcao_trelicadas", 50.0, "edifício", ed.id),
                       Criterio("grelha_espacamento_trelicada", 0.50, "edifício", ed.id)]
    s = _gerar(proj, ed, cob)
    assert _linhas(s, "y") == [0.5, 1.0, 1.5, 2.0, 2.5]
    assert _linhas(s, "x") == VIGOTAS                                   # as vigotas não mudam
    assert dict(_barra_x(s, 1.05, 1.0, 1.5).modificadores)["grelha"][3] == pytest.approx(1 / 50)


def test_forma_girada_90_graus():
    """Vigotas correndo em y da planta: linhas x = 0,21 + k·0,42 até 3,0; capa em y = 0,35·k."""
    proj, ed, cob, _laje = _caso(angulo=90.0)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert _linhas(s, "y") == [0.21, 0.63, 1.05, 1.47, 1.89, 2.31, 2.73]
    assert _linhas(s, "x") == [round(0.35 * k, 6) for k in range(1, 7)]
    secoes = {x.id: x for x in s.secoes}
    assert secoes[_barra_y(s, 1.05, 1.05, 1.4).secao_id].forma == "T_nervura"
    assert secoes[_barra_x(s, 1.05, 1.05, 1.47).secao_id].iy == pytest.approx(0.35 * 0.04 ** 3 / 12, rel=1e-12)


def test_sem_regra_e_erro():
    for kw in ({"nervura": False}, {"angulo": 30.0},
               {"forma": FormaNervura("B", "Teste", "bidirecional", 0.12, 0.42, 0.30, 0.33, 0.42, 0.30, 0.33)}):
        proj, ed, cob, _laje = _caso(**kw)
        assert "K3-TIPO-LAJE" in {d.codigo for d in _gerar(proj, ed, cob).erros}, kw
    proj, ed, cob, laje = _caso()
    laje.nervura.capa = 0.0
    assert "K3-TIPO-LAJE" in {d.codigo for d in _gerar(proj, ed, cob).erros}


def test_largura_da_ultima_vigota_vai_ate_a_face():
    proj, ed, cob, _laje = _caso()
    s = _gerar(proj, ed, cob)
    assert _barra_x(s, 1.89, 1.05, 1.4).largura_tributaria == pytest.approx(0.62)
    assert _barra_x(s, 0.21, 1.05, 1.4).largura_tributaria == pytest.approx(0.21 + 0.11)   # face da V1 em 0,10


def test_grelha_resolve_e_vigotas_levam_a_carga():
    """A carga vai sobretudo pelas vigotas às vigas V3/V4 (vão 2,4 m): a flecha no meio da V3 é maior que a no meio da
    V1 (vão 3,0 m, que só recebe a capa), embora a V1 seja mais longa e as seções sejam iguais."""
    from estructo.analitico import cargas as cg
    from estructo.analitico.solver import snapshot as ss
    proj, ed, cob, laje = _caso()
    laje.cargas.append(el.CargaAplicada("Variável", 2.0))
    s = cg.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    r = ss.resolver_snapshot(s, "Variável")

    def uz(x, y):
        no = min(s.nos, key=lambda n: (n.x - x) ** 2 + (n.y - y) ** 2)
        return r.deslocamentos[no.id][2]
    assert abs(uz(0.0, 1.2)) > 2 * abs(uz(1.5, 0.0))
