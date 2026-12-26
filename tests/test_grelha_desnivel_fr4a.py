"""FR.4a (procedimento França 9504, D-1065, D-1164): engastamento da laje na viga de desnível, na grelha.

Regra (critério `grelha_desnivel_engaste`, desligado por padrão = como o TQS, D-1065): com ele ligado, a ponta da
linha de laje que chega a uma viga com outra laje do outro lado em nível diferente fica
- articulada (rótula no eixo da viga) com desnível ≤ 20 cm (`grelha_desnivel_limite_articulado`);
- com engaste parcial δ = 0,70 (`grelha_desnivel_fator_engaste`) acima disso.

Oráculos à mão:
1. Fator de fixação de Monforton e Wu (J. Struct. Div. ASCE 89 (ST6), 1963): δ = 1 / (1 + 3EI/(K·L)). Na viga de vão
   L com a ponta A presa a uma mola K e a ponta B apoiada, sob carga uniforme q, a compatibilidade da rotação em A
   (rotação da biapoiada q·L³/(24EI) menos a do momento M·L/(3EI) igual a M/K) dá M_A = δ·q·L²/8.
   L = 4,00 m, q = 10 kN/m, δ = 0,70: M_A = 0,70 · 10 · 16 / 8 = 14,00 kN·m (engastada: 20,00 kN·m).
2. Trecho da face ao eixo de 0,10 m com fator fi = 1 e a mola em série (flexibilidades em série, Ghali, Neville e
   Brown, *Structural Analysis*, 6.ª ed., cap. 6): f_eq = 0,10 / (0,10 + L·(1 − δ)/(3δ)).
   L = 4, δ = 0,70: L·(1 − δ)/(3δ) = 4 · 0,30 / 2,10 = 0,571429; f_eq = 0,10 / 0,671429 = 0,148936.
"""
from __future__ import annotations

import math

import pytest
from test_grelha_pavimento import _de_tipo, _gerar, _pilar, _pontos

from estructo import criterios as cr
from estructo.analitico import grelha
from estructo.analitico.solver import nucleo as nu
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.analitico.portico import ROTULA_Y

# D-2239: oráculos com a ponta plastificada de 0,01 cm (leitura da D-377)
pytestmark = pytest.mark.usefixtures("viga_apoiada_rotula_antes_d2302", "ponta_equivalente_antes_d2303", "plastificado_antes_d2239")


def test_formula_do_fator_a_mao():
    assert grelha.fator_com_engaste_parcial(1.0, 0.10, 4.0, 0.70) == pytest.approx(0.148936, abs=1e-6)
    assert grelha.fator_com_engaste_parcial(0.5, 0.10, 4.0, 1.0) == 0.5          # contínuo: não muda
    # com o fator do G12 (fi < 1) em série: 0,10 / (0,10/0,5 + 0,571429) = 0,129630
    assert grelha.fator_com_engaste_parcial(0.5, 0.10, 4.0, 0.70) == pytest.approx(0.129630, abs=1e-6)


@pytest.mark.parametrize("delta", [0.70, 0.40, 0.95])
def test_mola_da_o_momento_de_monforton_e_wu(delta):
    """Barra de 4 m engastada em A por um trecho curto (c = 1 mm) com o fator equivalente da mola e apoiada em B,
    q = 10 kN/m: M_A = δ·q·L²/8 (oráculo 1). O erro do trecho finito é da ordem de c/L."""
    L, c, q = 4.0, 0.001, 10.0
    E, b, h = 25e6, 1.0, 0.12
    i = b * h ** 3 / 12
    f = grelha.fator_com_engaste_parcial(1.0, c, L, delta)
    nos = [(0.0, 0.0, 0.0), (c, 0.0, 0.0), (L, 0.0, 0.0)]
    els = [nu.Elemento(0, 1, E, E / 2.4, b * h, i * f, i * f, 1e-6, q=(0.0, 0.0, -q)),
           nu.Elemento(1, 2, E, E / 2.4, b * h, i, i, 1e-6, q=(0.0, 0.0, -q))]
    restr = {0: (True,) * 6, 1: (True, True, False, True, False, True),
             2: (True, True, True, True, False, True)}
    r = nu.resolver(nu.Problema(nos, els, restricoes=restr))
    assert abs(r.reacoes[0][4]) == pytest.approx(delta * q * L ** 2 / 8, rel=2e-3)


# --- na grelha do pavimento ------------------------------------------------------------------------------------------
def _caso(rebaixo_l2: float, ligado: bool = True):
    """Duas lajes maciças de 4,00 × 2,50 m (L1 em x de 0 a 4, L2 de 4 a 8), vigas 20 × 50 no contorno e a V5 no meio
    (x = 4), pilares 20 × 20 nos cantos e nas pontas da V5; L2 rebaixada `rebaixo_l2`."""
    ed = Edificio("Desnível", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                         Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    proj.criterios.append(Criterio("grelha_espacamento_macica", 0.5, "edifício", ed.id))
    if ligado:
        proj.criterios.append(Criterio("grelha_desnivel_engaste", 1.0, "edifício", ed.id))
    for i, (x, y) in enumerate(((0, 0), (4, 0), (8, 0), (0, 2.5), (4, 2.5), (8, 2.5)), start=1):
        _pilar(ed, f"P{i}", float(x), float(y), fund, fund)
    eixos = {"V1": [(0.0, 0.0), (8.0, 0.0)], "V2": [(0.0, 2.5), (8.0, 2.5)], "V3": [(0.0, 0.0), (0.0, 2.5)],
             "V4": [(8.0, 0.0), (8.0, 2.5)], "V5": [(4.0, 0.0), (4.0, 2.5)]}
    for nome, pts in eixos.items():
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    cob.lajes.append(el.Laje("L1", tipo="Maciça", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)],
                             espessura=0.12))
    cob.lajes.append(el.Laje("L2", tipo="Maciça", contorno=[(4.0, 0.0), (8.0, 0.0), (8.0, 2.5), (4.0, 2.5)],
                             espessura=0.12, rebaixo=rebaixo_l2))
    return proj, ed, cob


def _tocos_na_v5(s):
    """Trechos da face ao eixo das barras de laje em x que chegam à V5 (um nó em x = 4)."""
    saida = []
    for b in _de_tipo(s, "grelha_laje"):
        (xa, ya), (xb, yb) = _pontos(s, b)
        if abs(ya - yb) < 1e-9 and 0.0 < ya < 2.5 and (abs(xa - 4.0) < 1e-9 or abs(xb - 4.0) < 1e-9) \
                and b.origem[0].motivo.startswith("malha_x"):
            saida.append(b)
    return saida


def _lib_no_eixo(s, b):
    (xa, _), _ = _pontos(s, b)
    return b.liberacoes_i if abs(xa - 4.0) < 1e-9 else b.liberacoes_j


def test_padrao_e_continuo_como_o_tqs():
    proj, ed, cob = _caso(0.10, ligado=False)
    assert cr.valor_efetivo("grelha_desnivel_engaste", proj.criterios, ed.norma, edificio=ed.id).valor == 0.0
    s = _gerar(proj, ed, cob)
    tocos = _tocos_na_v5(s)
    assert tocos and all(not any(_lib_no_eixo(s, b)) for b in tocos)
    assert not [d for d in s.diagnosticos if d.codigo.startswith("K3-DESNIVEL")]


def test_desnivel_ate_20_cm_articula():
    proj, ed, cob = _caso(0.10)
    s = _gerar(proj, ed, cob)
    tocos = _tocos_na_v5(s)
    # 4 linhas em y = 0,5, 1,0, 1,5 e 2,0 (malha de 0,5 m dentro das faces), uma de cada laje: 8 trechos
    assert len(tocos) == 8
    assert all(_lib_no_eixo(s, b) == ROTULA_Y for b in tocos)
    avisos = [d for d in s.diagnosticos if d.codigo == "K3-DESNIVEL"]
    assert len(avisos) == 2 and all("articulado" in d.mensagem for d in avisos)


def test_desnivel_de_20_cm_exatos_ainda_articula():
    s = _gerar(*_caso(0.20))
    assert all(_lib_no_eixo(s, b) == ROTULA_Y for b in _tocos_na_v5(s))


def test_desnivel_acima_de_20_cm_engaste_parcial():
    proj, ed, cob = _caso(0.30)
    s = _gerar(proj, ed, cob)
    tocos = _tocos_na_v5(s)
    assert len(tocos) == 8 and all(not any(_lib_no_eixo(s, b)) for b in tocos)
    # sem desnível, o mesmo trecho: fator do G12 (ponta de 0,01 cm com divisor 40 nos 0,10 m)
    fi_g12 = 0.10 / 0.1039
    base = {round(dict(b.modificadores)["grelha"][1], 9) for b in _tocos_na_v5(_gerar(*_caso(0.0)))}
    assert base == {round(fi_g12, 9)}
    # vão da linha: do eixo da V3 (x = 0) ao da V5 (x = 4), e do da V5 ao da V4 (x = 8): L = 4,00 m
    esperado = 0.10 / (0.10 / fi_g12 + 4.0 * 0.30 / 2.10)
    assert all(dict(b.modificadores)["grelha"][1] == pytest.approx(esperado, abs=1e-9) for b in tocos)
    assert all(math.isclose(dict(b.modificadores)["grelha"][1], dict(b.modificadores)["grelha"][2]) for b in tocos)


def test_so_a_viga_entre_lajes_de_niveis_diferentes():
    """As vigas de borda (V1 a V4) não têm laje do outro lado: seguem contínuas (hipótese da D-1164)."""
    s = _gerar(*_caso(0.10))
    rotulas = [b for b in _de_tipo(s, "grelha_laje") if ROTULA_Y in (b.liberacoes_i, b.liberacoes_j)]
    assert rotulas and all(4.0 in (_pontos(s, b)[0][0], _pontos(s, b)[1][0]) for b in rotulas)


def test_mesmo_nivel_nao_muda_nada():
    ligado = _gerar(*_caso(0.0))
    desligado = _gerar(*_caso(0.0, ligado=False))
    def resumo(s):      # os ids dos nós levam o hash do projeto (critérios diferentes): comparar por coordenadas
        return sorted((_pontos(s, b), b.liberacoes_i, b.liberacoes_j, b.modificadores) for b in s.barras)
    assert resumo(ligado) == resumo(desligado)


def _momento_no_eixo_v5(rebaixo, ligado=True):
    """Momento à flexão (kN·m) na ponta sobre o eixo da V5 do trecho da L1 na linha y = 1,0, no caso PP."""
    from estructo.analitico import cargas
    from estructo.analitico.solver import snapshot as ss
    proj, ed, cob = _caso(rebaixo, ligado)
    s = cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    r = ss.resolver_snapshot(s, "PP")
    b = next(b for b in _tocos_na_v5(s) if _pontos(s, b)[0][1] == 1.0 and min(_pontos(s, b)[0][0],
                                                                                   _pontos(s, b)[1][0]) < 4.0)
    e = r.esforcos[b.id]
    return abs(e[4] if abs(_pontos(s, b)[0][0] - 4.0) < 1e-9 else e[10])


def test_solucao_articulado_zera_e_parcial_reduz_o_negativo():
    """No solver: articulado, o momento no eixo da V5 é nulo; com δ = 0,70 fica entre o articulado e o contínuo."""
    continuo = _momento_no_eixo_v5(0.30, ligado=False)
    parcial = _momento_no_eixo_v5(0.30)
    articulado = _momento_no_eixo_v5(0.10)
    assert continuo > 0.1
    assert articulado == pytest.approx(0.0, abs=1e-6)
    assert 0.0 < parcial < continuo
    # registro (não é oráculo): com a torção da V5 e a L2, o momento no eixo fica perto de 0,58 do contínuo (D-1164)
    assert 0.5 < parcial / continuo < 0.7


def _caso_balanco(rebaixo):
    """L1 de 4,00 × 2,50 com quatro vigas; L2 em balanço de 1,50 m só na V5 (x = 4), rebaixada `rebaixo`."""
    ed = Edificio("Sacada", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    proj.criterios.append(Criterio("grelha_espacamento_macica", 0.5, "edifício", ed.id))
    proj.criterios.append(Criterio("grelha_desnivel_engaste", 1.0, "edifício", ed.id))
    for i, (x, y) in enumerate(((0, 0), (4, 0), (0, 2.5), (4, 2.5)), start=1):
        _pilar(ed, f"P{i}", float(x), float(y), fund, fund)
    for nome, pts in {"V1": [(0.0, 0.0), (4.0, 0.0)], "V2": [(0.0, 2.5), (4.0, 2.5)],
                      "V3": [(0.0, 0.0), (0.0, 2.5)], "V5": [(4.0, 0.0), (4.0, 2.5)]}.items():
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    cob.lajes.append(el.Laje("L1", tipo="Maciça", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)],
                             espessura=0.12))
    cob.lajes.append(el.Laje("L2", tipo="Maciça", contorno=[(4.0, 0.0), (5.5, 0.0), (5.5, 2.5), (4.0, 2.5)],
                             espessura=0.12, rebaixo=rebaixo))
    return proj, ed, cob


@pytest.mark.parametrize("rebaixo", [0.10, 0.30])
def test_sacada_em_balanco_fica_continua(rebaixo):
    """Revisor (RV FR.4a): a sacada rebaixada vive do engaste; articulada, virava mecanismo. Nem ela nem a L1 recebem
    a regra (D-1164), e a grelha resolve."""
    from estructo.analitico import cargas
    from estructo.analitico.solver import snapshot as ss
    proj, ed, cob = _caso_balanco(rebaixo)
    s = _gerar(proj, ed, cob)
    assert not [b for b in _de_tipo(s, "grelha_laje") if ROTULA_Y in (b.liberacoes_i, b.liberacoes_j)]
    assert not [d for d in s.diagnosticos if d.codigo == "K3-DESNIVEL"]
    ss.resolver_snapshot(cargas.carregar_grelha(proj, ed, s, cob.id), "PP")


def _caso_inclinado(bv, eixo):
    """Quadrado de 6 m com a V5 na diagonal (45°), L1 abaixo e L2 acima dela, rebaixada 10 cm; contorno na face
    (deslocado b/2·√2 ao longo dos lados) ou no eixo."""
    ed = Edificio("Inclinada", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                          Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    proj.criterios.append(Criterio("grelha_espacamento_macica", 0.5, "edifício", ed.id))
    proj.criterios.append(Criterio("grelha_desnivel_engaste", 1.0, "edifício", ed.id))
    for i, (x, y) in enumerate(((0, 0), (6, 0), (0, 6), (6, 6)), start=1):
        _pilar(ed, f"P{i}", float(x), float(y), fund, fund)
    for nome, pts in {"V1": [(0.0, 0.0), (6.0, 0.0)], "V2": [(0.0, 6.0), (6.0, 6.0)], "V3": [(0.0, 0.0), (0.0, 6.0)],
                      "V4": [(6.0, 0.0), (6.0, 6.0)], "V5": [(0.0, 0.0), (6.0, 6.0)]}.items():
        cob.vigas.append(el.Viga(nome, b=bv if nome == "V5" else 0.20, h=0.50, pontos=pts))
    o = 0.0 if eixo else bv / 2 * math.sqrt(2)
    cob.lajes.append(el.Laje("L1", tipo="Maciça", contorno=[(o, 0.0), (6.0, 0.0), (6.0, 6.0 - o)], espessura=0.12))
    cob.lajes.append(el.Laje("L2", tipo="Maciça", contorno=[(0.0, o), (6.0 - o, 6.0), (0.0, 6.0)], espessura=0.12,
                             rebaixo=0.10))
    return proj, ed, cob


@pytest.mark.parametrize("bv", [0.20, 0.40])
@pytest.mark.parametrize("eixo", [False, True])
def test_viga_inclinada_larga_acha_a_laje_do_outro_lado(bv, eixo):
    """Revisor (RV FR.4a): o passo até a laje do outro lado é b/2 / sen θ; com 40 cm a 45° e contorno na face o ponto
    caía dentro da viga e o desnível passava calado."""
    s = _gerar(*_caso_inclinado(bv, eixo))
    assert len([d for d in s.diagnosticos if d.codigo == "K3-DESNIVEL"]) == 2
    assert [b for b in _de_tipo(s, "grelha_laje") if ROTULA_Y in (b.liberacoes_i, b.liberacoes_j)]


@pytest.mark.parametrize("g12", [True, False])
@pytest.mark.parametrize("eixo", [True, False])
def test_direcao_y_e_rotula_sem_momento(g12, eixo):
    """Lajes empilhadas em y (V5 em y = 4), G12 ligado ou não, contorno no eixo ou na face (nos dois a faixa da viga
    corta a linha e sobra o trecho da face ao eixo): no solver, momento nulo em toda rótula."""
    from estructo.analitico import cargas
    from estructo.analitico.solver import snapshot as ss
    ed = Edificio("Y", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    proj.criterios.append(Criterio("grelha_espacamento_macica", 0.5, "edifício", ed.id))
    proj.criterios.append(Criterio("grelha_desnivel_engaste", 1.0, "edifício", ed.id))
    if not g12:
        proj.criterios.append(Criterio("grelha_plastifica_lajes_vigas", 0.0, "edifício", ed.id))
    for i, (x, y) in enumerate(((0, 0), (0, 4), (0, 8), (2.5, 0), (2.5, 4), (2.5, 8)), start=1):
        _pilar(ed, f"P{i}", float(x), float(y), fund, fund)
    for nome, pts in {"V1": [(0.0, 0.0), (0.0, 8.0)], "V2": [(2.5, 0.0), (2.5, 8.0)], "V3": [(0.0, 0.0), (2.5, 0.0)],
                      "V4": [(0.0, 8.0), (2.5, 8.0)], "V5": [(0.0, 4.0), (2.5, 4.0)]}.items():
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    f = 0.0 if eixo else 0.1
    cob.lajes.append(el.Laje("L1", tipo="Maciça", contorno=[(0.0, 0.0), (2.5, 0.0), (2.5, 4 - f), (0.0, 4 - f)],
                             espessura=0.12))
    cob.lajes.append(el.Laje("L2", tipo="Maciça", contorno=[(0.0, 4 + f), (2.5, 4 + f), (2.5, 8.0), (0.0, 8.0)],
                             espessura=0.12, rebaixo=0.10))
    s = cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    rot = [b for b in _de_tipo(s, "grelha_laje") if ROTULA_Y in (b.liberacoes_i, b.liberacoes_j)]
    assert len(rot) == 8                     # 4 linhas em x = 0,5 … 2,0, uma de cada laje
    r = ss.resolver_snapshot(s, "PP")
    for b in rot:
        e = r.esforcos[b.id]
        assert abs(e[4] if b.liberacoes_i == ROTULA_Y else e[10]) == pytest.approx(0.0, abs=1e-6)
