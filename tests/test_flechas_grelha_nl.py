"""Frente «Flechas por grelha não linear» (28/11/2026): NL.1 (armadura real das lajes nas barras da grelha) e NL.2
(grelha não linear por incrementos de carga, com relaxação; D-820, D-821).

Caso: laje maciça 4,00 × 16,00 m (λ = 4, armada em uma direção, y), h = 10 cm, C30, sobre vigas muito rígidas
(20 × 300, sem peso próprio), peso próprio 2,5 kN/m² + revestimento 4,0 kN/m² (permanente). Quase permanente:
p = 6,5 kN/m² (sem variável).

Oráculo da flecha (cálculo à mão, sem o código do Estructo), faixa de 1 m biapoiada de vão 4,00 m entre os eixos das
vigas, como no S.4c (`test_els_grelha_s4c`), barra a barra da malha:
- M(y) = p·y·(L − y)/2; Ma de cada trecho da malha = o maior |M| nas pontas e no meio (como a grelha faz por barra);
- Ic = b·h³/12; Mr = α·fct,m·Ic/yt, α = 1,5, fct,m = 0,3·fck^(2/3) (17.3.1 e 8.2.5); Ecs = 26 838,4 MPa (C30, 8.2.8);
- estádio II sem As′: b·x²/2 = αe·As·(d − x), III = b·x³/3 + αe·As·(d − x)², αe = 210 000/Ecs (8.3.5);
- As = a armadura detalhada da principal (bitola/espaçamento lidos da armação), d = h − c − ø/2;
- (EI)eq = Ecs·[(Mr/Ma)³·Ic + (1 − (Mr/Ma)³)·III] (17.3.2.1.1);
- flecha no meio por trabalhos virtuais (Timoshenko & Gere): δ = Σ ∫ M·m/(EI)eq dy, m = y/2 até o meio.
A grelha não é a faixa: as barras em x (íntegras) passam a levar parte da carga quando a faixa em y fissura. Tolerância
de 5 %, declarada antes da comparação.
"""
from __future__ import annotations

import math

import pytest
from numpy.polynomial import Polynomial as Pol

from estructo.analitico import els_grelha as eg
from estructo.analitico.solver import snapshot as ss
from estructo.lajes import armadura_grelha as ag
from estructo.lajes import dimensionamento as dm
from estructo.lajes import processamento as lp
from estructo.normas import materiais_6118 as m6118
from estructo.vigas import processamento as vp

from test_fatia_laje import caso

# D-1396: oráculos escritos com o %M1/%M2 antigo (0,90/0,05)
pytestmark = pytest.mark.usefixtures("faixas_d444", "lajes_materiais_classe_antes_d2430", "servico_modulo_norma_antes_d2603",
                                     "grelha_nl_incremental_antes_d2605")   # D-2430

E_C30 = 26838405.317753144          # kN/m² (8.2.8, C30, granito)
X_MEIO = 8.05                        # alinhamento da malha mais perto do meio do vão longo


@pytest.fixture(scope="module")
def pav():
    proj, ed, ter, laje = caso(lx=4.0, ly=16.0, hv=3.0, h=0.10, carga=4.0, peso_vigas=False)
    proc = vp.resolver_grelha(proj, ed, ter.id)
    lajes = lp.processar_pavimento(proj, ed, ter.id, proc=proc)
    qp = next(c for c in proc.combinacoes if c.nome == "QP1")
    return proj, ed, proc, lajes, lajes.lajes[laje.id], qp


def _barra(snap, d, y0, x=X_MEIO):
    for b in snap.barras:
        if b.tipo != "grelha_laje" or ag._direcao(b) != d:
            continue
        ni, nj = snap.no(b.no_i), snap.no(b.no_j)
        if abs(min(ni.x, nj.x) - x) < 1e-3 and abs(min(ni.y, nj.y) - y0) < 1e-3:
            return b
    raise AssertionError(f"barra {d} em y = {y0} não achada")


def _pos(lpr, papel):
    return next(p for p in lpr.armacao.posicoes if p.papel == papel)


def test_armadura_das_barras_a_mao(pav):
    proj, ed, proc, lajes, lpr, qp = pav
    snap = proc.snapshot
    arm, avisos = ag.armaduras_das_lajes(lajes, snap)
    assert avisos == ()
    cob = lpr.dimensionamento.parametros.cobrimento
    pr, sec, neg = _pos(lpr, dm.PRINCIPAL), _pos(lpr, dm.SECUNDARIA), _pos(lpr, dm.NEGATIVA_BORDA)
    assert pr.direcao == "y" and sec.direcao == "x"

    def area(p, largura):                                   # (π·ø²/4)/s × largura, em m²
        return math.pi * (p.bitola / 1000) ** 2 / 4 / p.espacamento * largura

    # barra em y no meio do vão: positivo principal embaixo, nada em cima; CG a c + ø/2
    b = _barra(snap, "y", 1.75)
    a = arm[b.id]
    assert a.as_inf == pytest.approx(area(pr, b.largura_tributaria), rel=1e-9)
    assert a.c_inf == pytest.approx(cob + pr.bitola / 2000)
    assert a.as_sup == 0.0
    # barra em x no meio: a secundária, apoiada na principal (c + ø principal + ø/2)
    b = _barra(snap, "x", 2.10)
    a = arm[b.id]
    assert a.as_inf == pytest.approx(area(sec, b.largura_tributaria), rel=1e-9)
    assert a.c_inf == pytest.approx(cob + pr.bitola / 1000 + sec.bitola / 2000)
    # barra em y junto da borda y0, toda dentro do negativo de borda (até 0,15·lx além da face): As′ do negativo
    b = _barra(snap, "y", 0.35)
    a = arm[b.id]
    assert a.as_sup == pytest.approx(area(neg, b.largura_tributaria), rel=1e-9)
    assert a.c_sup == pytest.approx(cob + neg.bitola / 2000)
    # a barra seguinte passa do fim do negativo: na ponta não há aço em cima, então a menor das pontas é zero
    b = _barra(snap, "y", 0.70)
    assert arm[b.id].as_sup == 0.0


def _oraculo(p, L, h, as_m, d):
    b = 1.0
    ic = b * h ** 3 / 12
    fct = 0.3 * 30 ** (2 / 3) * 1000
    mr = 1.5 * fct * ic / (h / 2)
    ae = 210e6 / E_C30
    x = (-ae * as_m + math.sqrt((ae * as_m) ** 2 + 2 * b * ae * as_m * d)) / b
    i2 = b * x ** 3 / 3 + ae * as_m * (d - x) ** 2
    M = Pol([0.0, p * L / 2, -p / 2])
    malha = [0.0, 0.10, 0.35, 0.70, 1.05, 1.40, 1.75, 2.10, 2.45, 2.80, 3.15, 3.50, 3.85, 3.90, 4.00]
    delta = 0.0
    for a, c in zip(malha, malha[1:]):
        ma = max(abs(M(t)) for t in (a, (a + c) / 2, c))
        r3 = (mr / ma) ** 3 if ma > mr else 1.0
        ei = E_C30 * (r3 * ic + (1 - r3) * i2)
        for u, v in ((a, min(c, L / 2)), (max(a, L / 2), c)):        # m(y) troca de ramo no meio
            if v <= u:
                continue
            m = Pol([0.0, 0.5]) if v <= L / 2 else Pol([L / 2, -0.5])
            prim = (M * m).integ()
            delta += (prim(v) - prim(u)) / ei
    return delta


def _flecha_meio(snap, res):
    return max(-res.deslocamentos[n.id][2] for n in snap.nos if abs(n.x - X_MEIO) < 1e-3 and 0.5 < n.y < 3.5)


def _flecha_relativa(snap, res):
    """A flecha do meio relativa à corda das vigas de borda (y = 0 e y = 4), no mesmo alinhamento: o oráculo é a faixa
    entre apoios fixos, e as vigas de 16 m também descem (no longo prazo, com a fluência, ainda mais)."""
    bordas = [-res.deslocamentos[n.id][2] for n in snap.nos if abs(n.x - X_MEIO) < 1e-3 and min(n.y, 4.0 - n.y) < 1e-6]
    assert len(bordas) == 2
    return _flecha_meio(snap, res) - sum(bordas) / 2


def test_incremental_com_armadura_real_bate_com_faixa_a_mao(pav):
    proj, ed, proc, lajes, lpr, qp = pav
    arm, _ = ag.armaduras_das_lajes(lajes, proc.snapshot)
    nl = eg.resolver_incremental(proc.snapshot, qp, proj, ed, arm, etapas=1)
    pr = _pos(lpr, dm.PRINCIPAL)
    as_m = math.pi * (pr.bitola / 1000) ** 2 / 4 / pr.espacamento
    d = 0.10 - lpr.dimensionamento.parametros.cobrimento - pr.bitola / 2000
    oraculo = _oraculo(6.5, 4.0, 0.10, as_m, d)
    assert oraculo == pytest.approx(0.02568, abs=0.0001)             # a conta de cima: 25,7 mm
    assert _flecha_relativa(nl.snapshot, nl.resultado) == pytest.approx(oraculo, rel=0.05)


def test_fatores_coerentes_com_os_momentos_finais(pav):
    """O fator de cada barra no fim é o de Branson do momento final dela (a definição da solução; a secante travada
    pelo ciclo da D-404 para longe disso)."""
    proj, ed, proc, lajes, lpr, qp = pav
    arm, _ = ag.armaduras_das_lajes(lajes, proc.snapshot)
    nl = eg.resolver_incremental(proc.snapshot, qp, proj, ed, arm, etapas=1)
    pr = eg._preparar(proc.snapshot, qp, proj, ed, arm)
    calc = eg._Calculo(pr.s0, *pr.calc_args)
    novos = calc.novos(nl.snapshot, nl.resultado)
    assert max(abs(novos[b] - nl.fatores[b]) for b in novos) < 1e-3


def test_etapas_curva_carga_flecha(pav):
    proj, ed, proc, lajes, lpr, qp = pav
    arm, _ = ag.armaduras_das_lajes(lajes, proc.snapshot)
    nl = eg.resolver_incremental(proc.snapshot, qp, proj, ed, arm, etapas=4)
    fr = [e.fracao for e in nl.etapas]
    w = [e.flecha_maxima for e in nl.etapas]
    assert fr == pytest.approx([0.25, 0.50, 0.75, 1.0])
    assert all(b > a for a, b in zip(w, w[1:]))
    # 1ª etapa (1,6 kN/m², M = 3,25 < Mr = 7,24 kN·m/m): ainda íntegra, linear: w = λ·w_linear
    lin = ss.resolver_snapshot(eg._caso_da_combinacao(proc.snapshot, qp), qp.nome)
    w_lin = max(-d[2] for d in lin.deslocamentos.values())
    assert w[0] == pytest.approx(0.25 * w_lin, rel=1e-6)
    # fissurada, a curva fica acima da reta linear (a rigidez cai com a carga)
    assert w[-1] > 2.0 * w_lin
    assert w[-1] == pytest.approx(max(-d[2] for d in nl.resultado.deslocamentos.values()), rel=1e-9)


def test_sem_fissura_igual_ao_linear(pav):
    proj, ed, proc, lajes, lpr, qp = pav
    leve = type(qp)(qp.nome, qp.finalidade, tuple((c, f * 0.2) for c, f in qp.parcelas), qp.regra)
    nl = eg.resolver_incremental(proc.snapshot, leve, proj, ed, {}, etapas=3)
    lin = ss.resolver_snapshot(eg._caso_da_combinacao(proc.snapshot, leve), leve.nome)
    assert all(f == 1.0 for f in nl.fatores.values())
    assert _flecha_meio(nl.snapshot, nl.resultado) == pytest.approx(_flecha_meio(nl.snapshot, lin), rel=1e-9)


def test_parametros_invalidos(pav):
    proj, ed, proc, lajes, lpr, qp = pav
    with pytest.raises(ValueError):
        eg.resolver_incremental(proc.snapshot, qp, proj, ed, {}, etapas=0)
    with pytest.raises(ValueError):
        eg.resolver_incremental(proc.snapshot, qp, proj, ed, {}, relaxacao=1.5)


def test_mr_do_oraculo():
    # Mr = 1,5 · 2,896 MPa · (1 · 0,1³/12) / 0,05 = 7,24 kN·m/m
    fct = m6118.resistencia_tracao_media(30.0, "NBR 6118:2023")
    assert 1.5 * fct * 1000 * (0.1 ** 3 / 12) / 0.05 == pytest.approx(7.2412, rel=1e-4)


def test_converge_com_a_taxa_minima(pav):
    """Sem armadura informada (taxa mínima, D-189) a laje fissura muito mais; a relaxação de Aitken converge em poucas
    iterações (a relaxação fixa levava mais de 60) e a flecha fica acima da com a armadura real."""
    proj, ed, proc, lajes, lpr, qp = pav
    arm, _ = ag.armaduras_das_lajes(lajes, proc.snapshot)
    real = eg.resolver_incremental(proc.snapshot, qp, proj, ed, arm, etapas=1)
    minima = eg.resolver_incremental(proc.snapshot, qp, proj, ed, {}, etapas=1)
    assert minima.iteracoes <= 30
    assert _flecha_meio(minima.snapshot, minima.resultado) > 1.2 * _flecha_meio(real.snapshot, real.resultado)


# ---------------------------------------------------------------- L.6d: flecha diferida (17.3.2.1.2, Tabela 17.1)

from estructo.lajes import flecha_diferida as fd          # noqa: E402



def test_alfa_f_a_mao():
    # sem a idade: Δξ = 2 − 0 (hipótese conservadora); ρ′ = 0 → αf = 2
    assert fd.alfa_f(0.0, None) == pytest.approx(2.0)
    assert fd.alfa_f(0.0, 0.0) == pytest.approx(2.0)
    # t0 = 1 mês: ξ(1) = 0,68·0,996¹·1^0,32 = 0,67728 (Tabela 17.1 dá 0,68); Δξ = 1,32272; ρ′ = 0,5 % → 1 + 50·0,005 = 1,25
    assert fd.alfa_f(0.005, 1.0) == pytest.approx((2 - 0.68 * 0.996) / 1.25, rel=1e-12)
    # t0 = 2 meses: ξ(2) = 0,68·0,996²·2^0,32 = 0,8421 (Tabela 17.1 arredonda: 0,84)
    assert 2 - fd.alfa_f(0.0, 2.0) == pytest.approx(0.84, abs=0.005)
    af, at = fd.flecha_total(0.010, 0.0, None)
    assert (af, at) == (pytest.approx(2.0), pytest.approx(0.030))
    with pytest.raises(ValueError):
        fd.alfa_f(0.0, 70.0)
    with pytest.raises(ValueError):
        fd.alfa_f(-0.001, None)


def test_rho_linha_no_no_a_mao(pav):
    proj, ed, proc, lajes, lpr, qp = pav
    snap = proc.snapshot
    arm, _ = ag.armaduras_das_lajes(lajes, snap)
    neg, pr = _pos(lpr, dm.NEGATIVA_BORDA), _pos(lpr, dm.PRINCIPAL)
    cob = lpr.dimensionamento.parametros.cobrimento
    # nó (8,05; 0,70): as barras em y dos dois lados; a de cima (0,70–1,05) passa do fim do negativo → ρ′ = 0
    b = _barra(snap, "y", 0.35)
    no = b.no_j if abs(snap.no(b.no_j).y - 0.70) < 1e-6 else b.no_i
    assert fd.rho_linha_no_no(snap, arm, no, "y") == 0.0
    # nó (8,05; 0,35): as duas barras em y ficam dentro do negativo: ρ′ = (π·ø²/4/s)/(1 m · d), d = h − c − ø/2 da principal
    no = b.no_i if abs(snap.no(b.no_i).y - 0.35) < 1e-6 else b.no_j
    d = 0.10 - (cob + pr.bitola / 2000)
    esperado = math.pi * (neg.bitola / 1000) ** 2 / 4 / neg.espacamento / d
    assert fd.rho_linha_no_no(snap, arm, no, "y") == pytest.approx(esperado, rel=1e-9)
    # no meio do vão, sem negativo: ρ′ = 0 e αf = 2 (sem a idade)
    b = _barra(snap, "y", 1.75)
    assert fd.rho_linha_no_no(snap, arm, b.no_j, "y") == 0.0


# ---------------------------------------------------------------- L.6e: fluência dentro da grelha (módulo efetivo)

def test_coeficiente_de_fluencia_da_tabela_8_2():
    # Tabela 8.2 (NBR 6118:2023): U = 75 %, 2Ac/u = 20 cm, t0 = 30 dias → φ = 2,2; 60 cm → 2,0
    assert fd.coeficiente_fluencia(75.0, 20.0, 30.0) == pytest.approx(2.2)
    assert fd.coeficiente_fluencia(75.0, 60.0, 30.0) == pytest.approx(2.0)
    # 40 cm, no meio: 2,1; laje de 10 cm: a reta de 20 a 60 estendida: 2,2 + 0,2·10/40 = 2,25 (D-823)
    assert fd.coeficiente_fluencia(75.0, 40.0, 30.0) == pytest.approx(2.1)
    assert fd.coeficiente_fluencia(75.0, 10.0, 30.0) == pytest.approx(2.25)


def test_fluencia_na_grelha_bate_com_faixa_a_mao(pav):
    """Longo prazo pelo módulo efetivo: a mesma faixa de 1 m do oráculo de cima com Ec,ef = Ecs/(1 + φ) e
    αe = Es/Ec,ef (Ghali, Favre e Elbadry, 3ª ed., cap. 2); Mr com fct,m (não muda). φ = 2,25 (U = 75 %, h = 10 cm,
    t0 = 30 dias, teste acima). Tolerância de 5 %, declarada antes."""
    proj, ed, proc, lajes, lpr, qp = pav
    arm, _ = ag.armaduras_das_lajes(lajes, proc.snapshot)
    phi = 2.25
    nl = eg.resolver_incremental(proc.snapshot, qp, proj, ed, arm, etapas=1, fluencia=phi)
    pr = _pos(lpr, dm.PRINCIPAL)
    as_m = math.pi * (pr.bitola / 1000) ** 2 / 4 / pr.espacamento
    d = 0.10 - lpr.dimensionamento.parametros.cobrimento - pr.bitola / 2000
    global E_C30
    e0 = E_C30
    try:
        E_C30 = e0 / (1 + phi)
        oraculo = _oraculo(6.5, 4.0, 0.10, as_m, d)
    finally:
        E_C30 = e0
    w = _flecha_relativa(nl.snapshot, nl.resultado)
    assert w == pytest.approx(oraculo, rel=0.05)
    # o aço não flui: o total fica abaixo de (1 + φ) vezes a imediata
    ai = _flecha_relativa(nl.snapshot, eg.resolver_incremental(proc.snapshot, qp, proj, ed, arm, etapas=1).resultado)
    assert ai < w < (1 + phi) * ai
    with pytest.raises(ValueError):
        eg.resolver_incremental(proc.snapshot, qp, proj, ed, arm, fluencia=-0.1)


@pytest.mark.usefixtures("padroes_antes_da_d2240")     # AT.2 (D-2241): o αf da norma
def test_diferida_pelos_criterios():
    from estructo.modelo import Criterio, Edificio, Obra, Projeto
    ed = Edificio("E")
    proj = Projeto(obra=Obra("X"), edificios=[ed])
    d = fd.diferida_pelos_criterios(proj, ed)
    assert (d.metodo, d.t0_meses, d.umidade) == (fd.ALFA_F, None, 70.0)
    # sem a idade: t0 = 5 dias (borda da tabela); U = 70 %: entre 55 e 75; laje de 10 cm (2Ac/u = h, extrapolada)
    # à mão pela Tabela 8.2, t0 = 5 dias: 20 cm → 3,9 + (2,8 − 3,9)·15/20 = 3,075; 60 cm → 3,3 + (2,4 − 3,3)·0,75 = 2,625
    # 10 cm → 3,075 + (3,075 − 2,625)·10/40 = 3,1875
    assert fd.espessura_ficticia_laje_cm(0.10) == pytest.approx(10.0)
    assert d.phi(10.0) == pytest.approx(3.1875)
    proj.criterios = [Criterio("flecha_diferida_metodo", fd.FLUENCIA_NA_GRELHA, "edifício", ed.id),
                      Criterio("flecha_idade_t0", 1.0, "edifício", ed.id),
                      Criterio("fluencia_umidade", 75.0, "edifício", ed.id)]
    d = fd.diferida_pelos_criterios(proj, ed)
    # t0 = 1 mês = 30 dias, U = 75 %, 20 cm: 2,2 (Tabela 8.2)
    assert (d.metodo, d.t0_meses) == (fd.FLUENCIA_NA_GRELHA, 1.0) and d.phi(20.0) == pytest.approx(2.2)


# ---------------------------------------------------------------- L.6f: treliçada e nervurada


def _barra_no_meio(snap, laje_id, d, coord_t, u):
    """A barra de laje na direção d cujo alinhamento transversal é coord_t e que contém a coordenada u."""
    k = 0 if d == "x" else 1
    for b in snap.barras:
        if b.tipo != "grelha_laje" or b.origem[0].elemento_id != laje_id or ag._direcao(b) != d:
            continue
        ni, nj = snap.no(b.no_i), snap.no(b.no_j)
        a, c = sorted(((ni.x, ni.y)[k], (nj.x, nj.y)[k]))
        if abs((ni.x, ni.y)[1 - k] - coord_t) < 1e-3 and a <= u <= c:
            return b
    raise AssertionError("barra não achada")


def test_trelicada_banzo_e_adicional_por_vigota():
    from test_fatia_laje_trelicada import _duas
    proj, ed, pav = _duas()
    proc = vp.resolver_grelha(proj, ed, pav.id)
    lajes = lp.processar_pavimento(proj, ed, pav.id, proc=proc)
    l1 = next(x for x in lajes.lajes.values() if x.nome == "L1")
    tr = l1.trelicada
    arm, avisos = ag.armaduras_das_lajes(lajes, proc.snapshot)
    assert avisos == ()
    v = min(tr.vigotas, key=lambda q: abs(q.coord - 1.5))
    b = _barra_no_meio(proc.snapshot, l1.laje_id, tr.direcao, v.coord, 2.0)
    # à mão: (2 fios do banzo + adicional) por vigota, a cada intereixo, vezes a largura tributária da barra
    as_vigota = 2 * math.pi * (tr.trelica.phi_inferior / 1000) ** 2 / 4
    n, phi = v.adicional
    as_vigota += n * math.pi * (phi / 1000) ** 2 / 4 if n else 0.0
    a = arm[b.id]
    assert a.as_inf == pytest.approx(as_vigota / tr.secao.intereixo * b.largura_tributaria, rel=1e-9)
    assert a.c_inf == pytest.approx(l1.dimensionamento.parametros.cobrimento + tr.trelica.phi_inferior / 2000)
    qp = next(c for c in proc.combinacoes if c.nome == "QP1")
    nl = eg.resolver_incremental(proc.snapshot, qp, proj, ed, arm, etapas=1)
    assert nl.iteracoes <= 30


@pytest.mark.usefixtures("borda_da_nervurada_em_t_antes_d2640")
def test_nervurada_barras_por_nervura():
    from test_fatia_laje_nervurada import caso as caso_nervurada
    proj, ed, pav = caso_nervurada()
    proc = vp.resolver_grelha(proj, ed, pav.id)
    lajes = lp.processar_pavimento(proj, ed, pav.id, proc=proc)
    l1 = next(iter(lajes.lajes.values()))
    arm, avisos = ag.armaduras_das_lajes(lajes, proc.snapshot)
    assert avisos == ()
    cob = l1.dimensionamento.parametros.cobrimento
    inf = [p for p in l1.armacao.posicoes if p.face == dm.INFERIOR]
    baixo = inf[0]                                     # a do menor vão (y), embaixo
    cima = next(p for p in inf if p.direcao != baixo.direcao)
    for pos, c in ((baixo, cob + baixo.bitola / 2000), (cima, cob + baixo.bitola / 1000 + cima.bitola / 2000)):
        # a nervura da barra representativa da posição (as das bordas podem ter outra bitola)
        k = 0 if pos.direcao == "x" else 1
        b = _barra_no_meio(proc.snapshot, l1.laje_id, pos.direcao, pos.faixas[0].eixo[0][1 - k], 2.5)
        # à mão: n barras por nervura a cada intereixo (0,61 m), vezes a largura tributária
        esperado = pos.por_nervura * math.pi * (pos.bitola / 1000) ** 2 / 4 / pos.espacamento * b.largura_tributaria
        assert arm[b.id].as_inf == pytest.approx(esperado, rel=1e-9)
        assert arm[b.id].c_inf == pytest.approx(c)


# ---------------------------------------------------------------- L.6g: uma grelha não linear por pavimento


@pytest.mark.usefixtures("padroes_antes_da_d2240")     # AT.2 (D-2241): o αf da norma
def test_flechas_das_vigas_numa_grelha_so(monkeypatch):
    """Com o critério padrão, o processamento resolve a grelha não linear UMA vez por pavimento, e a flecha de cada viga
    é a da grelha com o aço real de todas (a mesma conta da viga isolada com essas armaduras juntas)."""
    from estructo.vigas import servico as sv
    proj, ed, ter, laje = caso(lx=3.0, ly=6.0, hv=0.50, h=0.10, carga=3.0)
    chamadas = []
    original = eg.resolver_pelo_criterio

    def contar(*a, **k):
        chamadas.append(1)
        return original(*a, **k)
    monkeypatch.setattr(eg, "resolver_pelo_criterio", contar)
    proc = vp.processar_pavimento(proj, ed, ter.id)
    assert len(chamadas) == 1
    vigas = [v for v in proc.vigas.values() if v.ok]
    assert len(vigas) == 4 and all(v.flechas for v in vigas)
    # conferência: a grelha com a união das armaduras, a viga V1 lida nela
    # L.6j: com o aço real das lajes também
    arm = vp.armaduras_das_lajes(proc, proj, ed, 1)
    assert arm and all(b.tipo == "grelha_laje" for b in proc.snapshot.barras if b.id in arm)
    for v in vigas:
        arm.update(sv.armaduras_da_grelha(proc.snapshot, v.viga_id, v.armacao, v.dimensionamento, ocorrencia=1))
    qp = next(c for c in proc.combinacoes if c.nome == "QP1")
    nl = original(proc.snapshot, qp, proj, ed, arm)
    v1 = next(v for v in vigas if v.nome == "V1")
    esperado = sv.flechas(sv.deformada_da_viga(nl, v1.viga_id), v1.entrada)
    assert [f.ai_absoluta for f in v1.flechas] == pytest.approx([f.ai_absoluta for f in esperado], rel=1e-9)


@pytest.mark.usefixtures("padroes_antes_da_d2240")     # AT.2 (D-2241): o αf da norma
def test_flechas_uma_grelha_por_viga_continua_como_opcao(monkeypatch):
    from estructo.modelo import Criterio
    proj, ed, ter, laje = caso(lx=3.0, ly=6.0, hv=0.50, h=0.10, carga=3.0)
    proj.criterios = [Criterio("grelha_nl_escopo", vp.POR_VIGA, "edifício", ed.id)]
    chamadas = []
    original = eg.resolver_pelo_criterio
    monkeypatch.setattr(eg, "resolver_pelo_criterio", lambda *a, **k: chamadas.append(1) or original(*a, **k))
    proc = vp.processar_pavimento(proj, ed, ter.id)
    assert len(chamadas) == sum(1 for v in proc.vigas.values() if v.ok)


def test_vigas_com_a_fluencia_na_grelha():
    """L.6i (D-826): com «Fluência na grelha», a flecha total da viga é a da grelha do longo prazo (módulo efetivo).
    φ à mão: a peça mais fina é a laje de 10 cm (vigas T 20 × 50: 2Ac/u de 12,3 e 13,0 cm); U = 75 %, t0 = 1 mês
    (30 dias): φ = 2,2 + (2,2 − 2,0)·10/40 = 2,25 (Tabela 8.2, estendida abaixo de 20 cm, D-823)."""
    from estructo.lajes import flecha_diferida as fdf
    from estructo.modelo import Criterio
    from estructo.vigas import servico as sv
    proj, ed, ter, laje = caso(lx=3.0, ly=6.0, hv=0.50, h=0.10, carga=3.0)
    proj.criterios = [Criterio("flecha_diferida_metodo", fdf.FLUENCIA_NA_GRELHA, "edifício", ed.id),
                      Criterio("flecha_idade_t0", 1.0, "edifício", ed.id),
                      Criterio("fluencia_umidade", 75.0, "edifício", ed.id)]
    proc = vp.processar_pavimento(proj, ed, ter.id)
    assert vp.espessura_ficticia_cm(proc.snapshot) == pytest.approx(10.0)
    v1 = next(v for v in proc.vigas.values() if v.nome == "V1")
    arm = vp.armaduras_das_lajes(proc, proj, ed, 1)
    for v in proc.vigas.values():
        if v.ok:
            arm.update(sv.armaduras_da_grelha(proc.snapshot, v.viga_id, v.armacao, v.dimensionamento, ocorrencia=1))
    qp = next(c for c in proc.combinacoes if c.nome == "QP1")
    longo = eg.resolver_incremental(proc.snapshot, qp, proj, ed, arm, etapas=1, fluencia=2.25)
    esperado = sv.flechas(sv.deformada_da_viga(longo, v1.viga_id), v1.entrada)
    for f, e in zip(v1.flechas, esperado):
        assert f.at == pytest.approx(e.ai, rel=1e-9)
        assert f.at > f.ai and any("módulo efetivo" in a for a in f.avisos)


# ---------------------------------------------------------------- L.6k: curva carga × flecha


def test_curva_carga_flecha_do_pavimento():
    """Fissuração no meio do vão da laje 4 × 16 m (h = 10 cm, sem variável: QP = 6,5 kN/m²): à mão, m = p·lx²/8 atinge
    Mr = 7,24 kN·m/m com p = 8·7,24/16 = 3,62 kN/m², fração 0,557: as etapas até 0,5 seguem a reta linear (a grelha
    leva ~4 % a mais de momento que a faixa, então a 1ª etapa acima de 0,5 já se afasta)."""
    from estructo.analitico import curva_carga_flecha as ccf
    proj, ed, ter, laje = caso(lx=4.0, ly=16.0, hv=3.0, h=0.10, carga=4.0, peso_vigas=False)
    proc = vp.processar_pavimento(proj, ed, ter.id)
    c = ccf.curva_carga_flecha(proc, proj, ed)
    assert c.pontos[0] == ccf.PontoCurva(0.0, 0.0, 0.0) and len(c.pontos) == 11
    assert [p.fracao for p in c.pontos[1:]] == pytest.approx([k / 10 for k in range(1, 11)])
    for p in c.pontos[1:6]:                                   # até 0,5: íntegra
        assert p.flecha == pytest.approx(p.flecha_linear, rel=1e-6)
    assert c.fracao_fissuracao == pytest.approx(0.6)
    assert c.pontos[-1].flecha > 2.0 * c.pontos[-1].flecha_linear
    assert all(b.flecha > a.flecha for a, b in zip(c.pontos, c.pontos[1:]))


# ---------------------------------------------------------------- L.6l: fluência por elemento (D-828)


def test_fluencia_por_elemento_phi_de_cada_peca(pav):
    """φ à mão pelo 2Ac/u de cada peça (8.2.11; Tabela 8.2 estendida abaixo de 20 cm, D-823), U = 75 %, t0 = 30 dias:
    - laje h = 10 cm: 2Ac/u = 10 cm → φ = 2,2 + (2,2 − 2,0)·(20 − 10)/40 = 2,25;
    - vigas T 20 × 300 com aba de 1,60 × 0,10 (mesa colaborante): Ac = 0,2·3,0 + 1,6·0,1 = 0,76 m²,
      u = 2·(0,2 + 3,0 + 1,6) = 9,6 m (contorno todo, com o fundo da aba), 2Ac/u = 0,1583 m = 15,83 cm →
      φ = 2,2 + 0,2·(20 − 15,833)/40 = 2,22083 (as vigas de 16 m); as de 4 m, com aba de 0,40: Ac = 0,64 m²,
      u = 7,2 m, 17,78 cm, φ = 2,21111."""
    from estructo.lajes import flecha_diferida as fdf
    proj, ed, proc, lajes, lpr, qp = pav
    dif = fdf.Diferida(fdf.FLUENCIA_NA_GRELHA, 1.0, 75.0, fdf.PHI_POR_ELEMENTO)
    phi = vp.fluencia_por_barra(proc.snapshot, dif)
    tipos = {b.id: b.tipo for b in proc.snapshot.barras}
    lajes_phi = [v for k, v in phi.items() if tipos.get(k) == "grelha_laje"]
    vigas_phi = [v for k, v in phi.items() if tipos.get(k) == "grelha_viga"]
    assert lajes_phi and vigas_phi
    assert lajes_phi == pytest.approx([2.25] * len(lajes_phi))
    assert sorted({round(v, 9) for v in vigas_phi}) == pytest.approx(
        [2.2 + 0.2 * (20 - 2 * 0.64 / 7.2 * 100) / 40, 2.2 + 0.2 * (20 - 2 * 0.76 / 9.6 * 100) / 40])
    assert vp.espessura_ficticia_cm(proc.snapshot) == pytest.approx(10.0)


def test_fluencia_por_elemento_bate_com_faixa_a_mao(pav):
    """Com φ = 2,25 na laje e 2,21 a 2,22 nas vigas, a flecha relativa às vigas é a da faixa à mão com Ec,ef da laje (o
    mesmo oráculo do longo prazo de cima, 55,2 mm; 5 %). O φ uniforme em dicionário dá o mesmo que o φ único, e o
    dicionário vazio, o curto prazo."""
    from estructo.lajes import flecha_diferida as fdf
    proj, ed, proc, lajes, lpr, qp = pav
    arm, _ = ag.armaduras_das_lajes(lajes, proc.snapshot)
    phi = vp.fluencia_por_barra(proc.snapshot, fdf.Diferida(fdf.FLUENCIA_NA_GRELHA, 1.0, 75.0, fdf.PHI_POR_ELEMENTO))
    nl = eg.resolver_incremental(proc.snapshot, qp, proj, ed, arm, etapas=1, fluencia=phi)
    pr = _pos(lpr, dm.PRINCIPAL)
    as_m = math.pi * (pr.bitola / 1000) ** 2 / 4 / pr.espacamento
    d = 0.10 - lpr.dimensionamento.parametros.cobrimento - pr.bitola / 2000
    global E_C30
    e0 = E_C30
    try:
        E_C30 = e0 / (1 + 2.25)
        oraculo = _oraculo(6.5, 4.0, 0.10, as_m, d)
    finally:
        E_C30 = e0
    assert _flecha_relativa(nl.snapshot, nl.resultado) == pytest.approx(oraculo, rel=0.05)
    # as vigas fluem menos: a flecha absoluta fica abaixo da do φ único da peça mais fina
    unico = eg.resolver_incremental(proc.snapshot, qp, proj, ed, arm, etapas=1, fluencia=2.25)
    assert _flecha_meio(nl.snapshot, nl.resultado) < _flecha_meio(unico.snapshot, unico.resultado)
    uniforme = eg.resolver_incremental(proc.snapshot, qp, proj, ed, arm, etapas=1,
                                       fluencia={x.id: 2.25 for x in proc.snapshot.barras + proc.snapshot.vinculos})
    assert _flecha_meio(uniforme.snapshot, uniforme.resultado) == pytest.approx(
        _flecha_meio(unico.snapshot, unico.resultado), rel=1e-9)
    vazio = eg.resolver_incremental(proc.snapshot, qp, proj, ed, arm, etapas=1, fluencia={})
    curto = eg.resolver_incremental(proc.snapshot, qp, proj, ed, arm, etapas=1)
    assert _flecha_meio(vazio.snapshot, vazio.resultado) == pytest.approx(
        _flecha_meio(curto.snapshot, curto.resultado), rel=1e-12)
    with pytest.raises(ValueError):
        eg.resolver_incremental(proc.snapshot, qp, proj, ed, arm, fluencia={"x": -1.0})


def test_vigas_com_fluencia_por_elemento():
    """Pelo critério `fluencia_escopo` = «Um φ por elemento», a grelha do longo prazo das vigas usa o φ de cada peça e
    o aviso dá a faixa. À mão (U = 75 %, t0 = 30 dias): vigas T 20 × 50 com aba 0,60 × 0,10: Ac = 0,16 m²,
    u = 2·(0,2 + 0,5 + 0,6) = 2,6 m, 2Ac/u = 12,31 cm, φ = 2,2 + 0,2·(20 − 12,31)/40 = 2,2385; com aba 0,30:
    Ac = 0,13, u = 2,0, 13,0 cm, φ = 2,235; laje 10 cm: 2,25."""
    from estructo.lajes import flecha_diferida as fdf
    from estructo.modelo import Criterio
    proj, ed, ter, laje = caso(lx=3.0, ly=6.0, hv=0.50, h=0.10, carga=3.0)
    base = [Criterio("flecha_diferida_metodo", fdf.FLUENCIA_NA_GRELHA, "edifício", ed.id),
            Criterio("flecha_idade_t0", 1.0, "edifício", ed.id),
            Criterio("fluencia_umidade", 75.0, "edifício", ed.id)]
    proj.criterios = base
    unico = vp.processar_pavimento(proj, ed, ter.id)
    proj.criterios = base + [Criterio("fluencia_escopo", fdf.PHI_POR_ELEMENTO, "edifício", ed.id)]
    elem = vp.processar_pavimento(proj, ed, ter.id)
    v_u = next(v for v in unico.vigas.values() if v.nome == "V1")
    v_e = next(v for v in elem.vigas.values() if v.nome == "V1")
    dif = fdf.diferida_pelos_criterios(proj, ed)
    phi = vp.fluencia_por_barra(elem.snapshot, dif)
    tipos = {b.id: b.tipo for b in elem.snapshot.barras}
    vigas_phi = sorted({round(v, 6) for k, v in phi.items() if tipos.get(k) == "grelha_viga"})
    assert vigas_phi == pytest.approx([2.235, 2.2 + 0.2 * (20 - 0.32 / 2.6 * 100) / 40])
    for a, b in zip(v_u.flechas, v_e.flechas):
        assert b.ai == pytest.approx(a.ai, rel=1e-12)
        assert b.at <= a.at * (1 + 1e-9)
        assert any("φ por elemento de 2.2" in x and "a 2.25" in x for x in b.avisos)


# ---------------------------------------------------------------- L.6m: desempenho sem mudar o resultado


def test_cache_do_estadio2_da_o_mesmo_fator_bit_a_bit(pav):
    """O cache da inércia III (L.6m) devolve o mesmo fator, bit a bit, que a bisseção feita de novo, para momentos
    diferentes na mesma barra (o estádio II não depende do momento), e guarda uma entrada por seção e sentido."""
    proj, ed, proc, lajes, lpr, qp = pav
    arm, _ = ag.armaduras_das_lajes(lajes, proc.snapshot)
    pr = eg._preparar(proc.snapshot, qp, proj, ed, arm)
    bid = next(b for b in arm if b in pr.alvo)
    sec_cm, escala = pr.alvo[bid]
    cache, memoria_mr = {}, {}
    for my in (-3.0, -5.0, -9.0, 4.0, 8.0):
        sem = eg.fator_branson(sec_cm, escala, my, True, 30.0, ed.norma, E_C30, arm[bid], 0.0015, 0.03)
        com = eg.fator_branson(sec_cm, escala, my, True, 30.0, ed.norma, E_C30, arm[bid], 0.0015, 0.03, cache)
        assert com == sem
        # RR.35: o Mr guardado por seção e sentido dá o mesmo fator, bit a bit
        com_mr = eg.fator_branson(sec_cm, escala, my, True, 30.0, ed.norma, E_C30, arm[bid], 0.0015, 0.03, cache,
                                  memoria_mr)
        assert repr(com_mr) == repr(sem)
    assert 1 <= len(cache) <= 2
    assert len(memoria_mr) == 2


def test_memoria_da_geometria_no_solver_da_o_mesmo_resultado(pav):
    """L.6m2: com as memórias do solver vazias (geometria, eixos e elementos) ou já cheias, a grelha não linear dá o mesmo
    resultado bit a bit, e as matrizes guardadas são só de leitura."""
    import numpy as np
    from estructo.analitico.solver import nucleo as nu
    from estructo.analitico.solver import snapshot as sn
    proj, ed, proc, lajes, lpr, qp = pav

    def rodar():
        r = eg.resolver_incremental(proc.snapshot, qp, proj, ed, None, etapas=2)
        return r.fatores, {k: tuple(map(float, v)) for k, v in r.resultado.deslocamentos.items()}
    # FL.1: a memória da rigidez também (com ela cheia por outro teste do mesmo processo, a geometria não era pedida)
    for memoria in (nu._MEMORIA_GEOMETRIA, sn._MEMORIA_EIXOS, nu._MEMORIA_ELEMENTOS, nu._MEMORIA_RIGIDEZ):
        memoria.clear()
    frio = rodar()
    assert nu._MEMORIA_RIGIDEZ and sn._MEMORIA_EIXOS
    assert rodar() == frio
    rg = next(iter(nu._MEMORIA_RIGIDEZ.values()))                 # PG.80: em lote, a geometria sai com a rigidez
    f = next(iter(nu._MEMORIA_ELEMENTOS.values())).f
    _L, rot, t, gl = nu._geometria(nu.Elemento(0, 1, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0), [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)])
    for m in (rg.rot, rg.t, rg.gl, f, rot, t, gl):
        with pytest.raises(ValueError):
            m[0] = 1.0
