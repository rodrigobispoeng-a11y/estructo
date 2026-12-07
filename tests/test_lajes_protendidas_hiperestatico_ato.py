"""LP.4b: hiperestático no ato (P0, combinações ATOPRO), HIPER na Elevação e forças de alívio de protensão.

Oráculos independentes (conta à mão no próprio teste):
- forças de alívio: as mesmas forças nodais do caso do hiperestático (momentos c e −c nas pontas de cada barra), sem a
  curvatura livre na barra, dão o momento TOTAL da protensão, isostático + hiperestático (Lin & Burns, *Design of
  Prestressed Concrete Structures*, 3ª ed., cap. 10: «total = primário + secundário»). Cabo reto de excentricidade
  constante na contínua de 2 vãos iguais: equivale a momentos M1 nas duas pontas; pela equação dos três momentos
  (Clapeyron), M_A·L + 2·M_B·(2L) + M_C·L = 0 ⇒ M_B = −(M_A + M_C)/4 = −M1/2; total linear de M1 nas pontas a −M1/2 no
  apoio central (o −0,5·P·e de Lin & Burns). Cabo parabólico de flecha a em cada vão: carga para cima w = 8·P·a/L²;
  na contínua de 2 vãos o apoio central recebe w·L²/8 = P·a e o meio do vão, w·L²/8·(−1) + P·a/2 = −P·a/2;
- ato da protensão (NBR 6118:2023, 17.2.4.3.2): força com γp = 1,1, compressão ≤ 0,7·fckj e tração ≤ 1,2 vez a
  resistência média à tração em j dias (fct,m,j = 0,3·fckj^(2/3), 8.2.5; a D-1230 usava fctk,inf, revista na D-1231
  pelo confronto com o TQS, que dá +2,74 MPa com fckj 21); ações do ato só o peso próprio, γf = 1,0; hiperestático no ato com os γ do TQS
  (critérios: 1,0 desfavorável e 0,9 favorável).
"""
from __future__ import annotations

import pytest

from estructo.analitico.solver import nucleo as nu
from estructo.lajes import elevacao_rpu as el
from estructo.lajes import hiperestatico as hp
from estructo.modelo import comandos as cmd
from estructo.modelo import protensao_lajes as pl

L_VAO, N_EL, EI = 8.0, 40, 1.0e5        # m, elementos por vão, kN·m²


def _continua(m1_do_elemento, alivio: bool):
    """Viga de grelha de 2 vãos (apoios em 0, L e 2L). `alivio` False: curvatura livre de M1 em cada elemento (o caso
    do hiperestático, LP.4); True: só as forças nodais equivalentes, +c na ponta i e −c na j de cada elemento
    (`hiperestatico.cargas_de_alivio`)."""
    n = 2 * N_EL
    nos = [(2 * L_VAO * i / n, 0.0, 0.0) for i in range(n + 1)]
    h = 2 * L_VAO / n
    cs = [(0.0, m1_do_elemento(k * h, (k + 1) * h), 0.0) for k in range(n)]
    els = [nu.Elemento(k, k + 1, e=3.0e7, g=1.2e7, a=0.2, iy=EI / 3.0e7, iz=1.0, jt=1e-3, v_ref=(0.0, 0.0, 1.0),
                       engaste=(0.0, 0.0, 0.0) if alivio else cs[k]) for k in range(n)]
    cargas: dict[int, list[float]] = {}
    if alivio:
        for k, c in enumerate(cs):
            for no, sinal in ((k, 1.0), (k + 1, -1.0)):
                acc = cargas.setdefault(no, [0.0] * 6)
                for j in range(3):
                    acc[3 + j] += sinal * c[j]
    ativos = {i: (False, False, True, True, True, False) for i in range(n + 1)}
    rest = {i: (False, False, i in (0, N_EL, n), True, False, False) for i in range(n + 1)}
    return nu.resolver(nu.Problema(nos, els, rest, {k: tuple(v) for k, v in cargas.items()}, {}, ativos))


def _m(r, k_no: int) -> float:
    """M (positivo traciona embaixo) no nó k: −My da ponta j do elemento que chega nele."""
    return -r.esforcos[k_no - 1][10]


def test_alivio_cabo_reto_da_o_momento_total():
    p, e = 500.0, -0.06
    m1 = p * e                                            # −30 kN·m
    alivio = _continua(lambda x0, x1: m1, alivio=True)
    hiper = _continua(lambda x0, x1: m1, alivio=False)
    assert _m(alivio, N_EL) == pytest.approx(-m1 / 2.0, rel=1e-9)              # Clapeyron: −M1/2 no apoio
    assert alivio.esforcos[0][4] == pytest.approx(m1, rel=1e-9)               # M1 na ponta (ponta i: M = +My)
    assert _m(alivio, N_EL) == pytest.approx(_m(hiper, N_EL) + m1, rel=1e-9)  # total = hiperestático + isostático
    # mesmos deslocamentos: as duas representações são a mesma ação
    for a, b in zip(alivio.deslocamentos, hiper.deslocamentos):
        assert a[2] == pytest.approx(b[2], rel=1e-9, abs=1e-12)


def test_alivio_cabo_parabolico_carga_equivalente():
    p, a = 500.0, 0.06

    def m1(x0, x1):
        base = 0.0 if x1 <= L_VAO + 1e-9 else L_VAO
        u0, u1 = x0 - base, x1 - base
        integral = 2 * L_VAO * (u1 ** 2 - u0 ** 2) - 4 * (u1 ** 3 - u0 ** 3) / 3
        return -p * a * integral / L_VAO ** 2 / (u1 - u0)
    r = _continua(m1, alivio=True)
    # o SP/TQS toma o cabo constante no elemento: no nó do apoio o total leva o M1 médio do último elemento, P·a·4ξ(L−ξ)/L²
    # com ξ ≈ L − h/2, ≈ P·a·2h/L (some com h → 0); a tolerância é esse erro de discretização
    h = L_VAO / N_EL
    tol = p * a * 2.0 * h / L_VAO * 1.05
    assert _m(r, N_EL) == pytest.approx(p * a, abs=tol)                         # w·L²/8 = P·a no apoio central
    assert _m(r, N_EL // 2) == pytest.approx(-p * a / 2.0, abs=tol)             # −P·a/2 no meio do vão


# --- combinações especiais (HIPER, ATOPRO, ALÍVIO) ------------------------------------------------------------------
def test_combinacoes_especiais():
    casos = {"PP", "Permanente", hp.CASO, hp.CASO_ATO, hp.CASO_ALIVIO}
    por = {c.nome: (c.finalidade, dict(c.parcelas)) for c in hp.combinacoes_especiais(casos, 1.0, 0.9)}
    assert por[hp.COMBINACAO_HIPER] == (hp.FINALIDADE_HIPER, {hp.CASO: 1.0})
    assert por[hp.COMBINACAO_ATO] == (hp.FINALIDADE_ATO, {"PP": 1.0, hp.CASO_ATO: 1.0})
    assert por[hp.COMBINACAO_ATO + hp.FAVORAVEL] == (hp.FINALIDADE_ATO, {"PP": 1.0, hp.CASO_ATO: 0.9})
    assert por[hp.COMBINACAO_ALIVIO] == (hp.FINALIDADE_ALIVIO, {hp.CASO_ALIVIO: 1.0})
    # sem o caso, sem a combinação; ATOPRO sem o hiperestático do ato = só o peso próprio
    so_pp = {c.nome: dict(c.parcelas) for c in hp.combinacoes_especiais({"PP"}, 1.0, 0.9)}
    assert so_pp == {hp.COMBINACAO_ATO: {"PP": 1.0}}


# --- ato da protensão na Elevação -----------------------------------------------------------------------------------
def test_limites_no_ato():
    lc, lt = el.limites_de_tensao(hp.FINALIDADE_ATO, 35.0, fckj=21.0, compressao_ato=0.7, tracao_ato=1.2)
    assert lc == pytest.approx(0.7 * 21.0)                                        # 14,7 MPa
    # LP.4c (D-1231, revê a D-1230): 1,2·fct,m,j = 1,2·0,3·fckj^(2/3) (17.2.4.3.2 e 8.2.5), o +2,74 MPa do TQS
    assert lt == pytest.approx(1.2 * 0.3 * 21.0 ** (2.0 / 3.0), rel=1e-9)
    assert el.limites_de_tensao(hp.FINALIDADE_HIPER, 35.0) == (None, None)


def test_forca_no_ato_sem_perdas_imediatas():
    """μ = k = 0 e acomodação nula: em t = 0 a força é a do macaco; por metro, n·P0/b; com γp = 1,1 nas tensões."""
    r = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (8.0, 0.0)], largura=2.0, cordoalhas_por_cabo=2)
    sc = el.secao_retangular(0.20, 2.0)
    s = [0.1 * i for i in range(81)]
    ev = el.elevacao(r, [sc] * len(s), s, [10.0] * len(s), [-1.0] * len(s), [10.0] * len(s), [-1.0] * len(s),
                     perdas=(0.0, 0.0, 0.0, 210000.0))
    p0 = ev.n_adotado * ev.p0 / 2.0
    assert el.forca_no_ato(ev, r, {"mu": 0.0, "k": 0.0, "acomodacao": 0.0, "ep": 210000.0}) == \
        pytest.approx(p0, rel=1e-9)
    # Mcab no ato (o «Mcab0 = P0·ei + P0·Wi/S» do painel do EAGLPRO): k = h/6 na retangular
    x = 4.0
    e = ev.excentricidade(x)
    assert ev.mcab(x, 1.1 * p0)[0] == pytest.approx(1.1 * p0 * (0.20 / 6.0 - e), rel=1e-9)


# --- no edifício-exemplo -----------------------------------------------------------------------------------------
@pytest.fixture
def exemplo():
    from test_lajes_protendidas_hiperestatico import CHAVES

    from estructo import criterios as cr
    from estructo.vigas import processamento as vp
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    pav.protendido = True
    la = pav.lajes[0]
    xs, ys = [p[0] for p in la.contorno], [p[1] for p in la.contorno]
    my = round((min(ys) + max(ys)) / 2, 2)
    rpu = pl.RegiaoProtensaoUniforme(nome="RPU 1", pontos=[(round(min(xs) + 0.5, 2), my), (round(max(xs) - 0.5, 2), my)],
                                     largura=2.0, cordoalhas_por_cabo=2)
    pav.rpus.append(rpu)
    g = vp.resolver_grelha(proj, ed, pav.id)
    chaves = (*CHAVES, "mu", "k", "acomodacao", "ep", "gama_p_ato", "fckj", "compressao_ato", "tracao_ato",
              "gama_hiper_ato_favoravel", "gama_hiper_ato_desfavoravel")
    central = {k: cr.valor_efetivo(f"lajes_prot_{k}", (), ed.norma).valor for k in chaves}
    return proj, ed, pav, rpu, g, central


def test_ato_e_alivio_na_grelha(exemplo):
    from estructo.analitico import combinacoes as cm
    from estructo.lajes import detalhar_rpus as dt
    from estructo.vigas import processamento as vp
    proj, ed, pav, rpu, g, central = exemplo
    res = hp.calcular(g, ed, pav, central, "06/12/2026")
    for ident, campos in res.alteracoes:
        cmd.aplicar(ed, cmd.alterar(ed, ident, **campos))
    d = rpu.hiperestatico
    # no ato: P0 = P∞/(1 − perda estimada), o «Pt=0» do TQS (LP.4c, D-1231); com o P0 de 15 tf por cordoalha do
    # TQS (D-1271) o Pt=0 é a MAIOR força depois do atrito e da acomodação (13,98 tf = a maior da listagem de perdas
    # da RPU 3 do EST-LAJE-PROT), abaixo da força do macaco; m1 no ato proporcional
    assert d["p_ato"] == pytest.approx(d["p"] / (1.0 - rpu.perda_estimada), rel=1e-4)
    assert d["p_ato"] < d["n"] * el.forca_por_cabo(rpu)[0] / rpu.largura
    assert all(b == pytest.approx(a * d["p_ato"] / d["p"], abs=1e-3) for a, b in zip(d["m1"], d["m1_ato"]))
    g2 = vp.resolver_grelha(proj, ed, pav.id)
    for caso in (hp.CASO, hp.CASO_ATO, hp.CASO_ALIVIO):
        assert caso in g2.resultados
        assert sum(v[2] for v in g2.resultados[caso].reacoes.values()) == pytest.approx(0.0, abs=1e-6)
    # o ato e o alívio não entram nas combinações de projeto (só o hiperestático em P∞, LP.4)
    assert all(hp.CASO_ATO not in dict(c.parcelas) and hp.CASO_ALIVIO not in dict(c.parcelas) for c in g2.combinacoes)
    snap = g2.snapshot
    eng = {e.barra_id: e for e in snap.engastamentos if e.caso == hp.CASO}
    assert eng and {e.barra_id for e in snap.engastamentos if e.caso == hp.CASO_ATO} == set(eng)
    # alívio = hiperestático + isostático em cada barra com o cabo; P·e LINEAR na barra (LP.4c, o ENGAST do TQS): a
    # diferença vai de M1 no nó i a M1 no nó j; mesmos deslocamentos
    rh, ra = g2.resultados[hp.CASO], g2.resultados[hp.CASO_ALIVIO]
    barras = {b.id: b for b in snap.barras}
    import math
    assert any(e.momento_j is not None for e in eng.values())
    for bid, e in list(eng.items())[:40]:
        mi = math.sqrt(sum(v * v for v in e.momento))             # |M1| nas pontas (o vetor é M1 × y local)
        mj = mi if e.momento_j is None else math.sqrt(sum(v * v for v in e.momento_j))
        difs = [float(cm.esforcos_na_estacao(snap, ra, est)[4]) - float(cm.esforcos_na_estacao(snap, rh, est)[4])
                for est in cm.estacoes(snap, bid)]
        assert abs(difs[0]) == pytest.approx(mi, rel=1e-6, abs=1e-6)               # My alívio − My hiper = −M1
        assert abs(difs[-1]) == pytest.approx(mj, rel=1e-6, abs=1e-6)
        no = barras[bid].no_i
        assert ra.deslocamentos[no][2] == pytest.approx(rh.deslocamentos[no][2], rel=1e-6, abs=1e-9)
    # o alívio são forças nodais autoequilibradas: forças verticais de desvio e momentos só onde P·e muda de barra
    ali = [x for x in snap.cargas_nodais if x.caso == hp.CASO_ALIVIO]
    assert any(abs(x.forca[2]) > 1e-6 for x in ali)
    assert sum(x.forca[2] for x in ali) == pytest.approx(0.0, abs=1e-6)
    # combinações especiais pela grelha, com os γ do ato dos critérios
    esp = {c.nome: dict(c.parcelas) for c in hp.combinacoes_especiais(set(g2.resultados), 1.0, 0.9)}
    assert esp[hp.COMBINACAO_ATO] == {"PP": 1.0, hp.CASO_ATO: 1.0}
    # Elevação: HIPER, ATOPRO e ALÍVIO na lista; o perfil e o número de cabos não mudam por causa delas
    env, ev, c = dt.elevacao_completa(g2, ed, pav, rpu, central)
    for nome in (hp.COMBINACAO_HIPER, hp.COMBINACAO_ATO, hp.COMBINACAO_ALIVIO):
        assert nome in env.combinacoes
    assert dt.finalidades_da_elevacao(g2, env)[env.combinacoes.index(hp.COMBINACAO_ATO)] == hp.FINALIDADE_ATO
    env0 = env.subconjunto([k.nome for k in g2.combinacoes])
    assert ev.n_adotado == dt.elevacao_completa(g2, ed, pav, rpu, central, especiais=False)[1].n_adotado
    k_hip, k_ali = env.combinacoes.index(hp.COMBINACAO_HIPER), env.combinacoes.index(hp.COMBINACAO_ALIVIO)
    # ao longo da RPU, na faixa: alívio − hiperestático = o isostático P∞·e (o mesmo m1 gravado), longe das pontas
    meio = len(env.s) // 2
    m1 = hp._interpolar(d["s"], d["m1"], env.s[meio] - env.s[0])
    assert env.por_metro(k_ali)[meio] - env.por_metro(k_hip)[meio] == pytest.approx(m1, rel=0.08, abs=0.3)
    assert env0.combinacoes == [k.nome for k in g2.combinacoes]
    # tensões no ato: força com γp e limites do ato
    assert dt.forca_da_combinacao(ev, rpu, hp.FINALIDADE_ATO, c) == pytest.approx(1.1 * d["p_ato"], rel=1e-4)
    assert dt.forca_da_combinacao(ev, rpu, "quase permanente", c) is None
    # o relatório de tensões excedidas verifica o ATOPRO com γp·P0 e os limites do ato
    fins = dt.finalidades_da_elevacao(g2, env, c)
    exc = dt.tensoes_excedidas(ev, env, fins, 35.0, {**c, "tracao_ato": 0.0, "compressao_ato": 0.0}, rpu)
    assert any(x.combinacao == hp.COMBINACAO_ATO for x in exc)
    assert not any(x.finalidade in (hp.FINALIDADE_HIPER, hp.FINALIDADE_ALIVIO) for x in exc)
