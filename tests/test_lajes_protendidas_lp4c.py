"""LP.4c: forças de alívio e ATOPRO das lajes protendidas iguais às do TQS (confronto da LP.4b no EST-LAJE-PROT).

Oráculos independentes (conta à mão no próprio teste):
- barra bi-engastada com curvatura livre LINEAR (momento c de ci a cj, o «ENGAST» do TQS): as pontas presas não deixam
  a barra deformar; o momento interno é o próprio c(x), linear, e o cortante o equilibra, V = (cj − ci)/L (ΣM numa
  ponta). Deslocamentos nulos;
- viga biapoiada de vão L com cabo parabólico de flecha a (e = −a·4ξ(L − ξ)/L², nulo nos apoios): a carga equivalente
  é w = 8·P·a/L² para cima (Lin & Burns, *Design of Prestressed Concrete Structures*, 3ª ed., cap. 10); isostática,
  o momento no meio é o próprio M1 = −P·a e a flecha para cima é 5·w·L⁴/(384·EI);
- contínua de 2 vãos iguais com o mesmo cabo em cada vão: no apoio central w·L²/8 = P·a (todo hiperestático, M1 = 0
  ali); as forças de alívio (P·e linear por barra, o FORALI do TQS) e o caso do hiperestático (curvatura livre linear)
  dão os MESMOS deslocamentos e momentos que diferem exatamente de M1 (total = isostático + hiperestático);
- ato da protensão: P0 = P∞/(1 − perda) (o TQS: Pinf 11,88 tf, perda 15 % → Pt=0 = 13,98 tf); tração ≤ 1,2·fct,m,j
  com fct,m = 0,3·fck^(2/3) (NBR 6118:2023, 8.2.5 e 17.2.4.3.2): fckj = 21 → 1,2·2,284 = 2,74 MPa, o valor do TQS;
- combinação de flecha: o hiperestático trocado pelas forças de alívio, com o mesmo fator (COMBPROT.DAT do TQS, grupo
  LAJEPRO: o FORALI só nas combinações de flecha).
"""
from __future__ import annotations

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico.solver import nucleo as nu
from estructo.fundacoes.blocos import cargas as cb
from estructo.lajes import elevacao_rpu as el
from estructo.lajes import hiperestatico as hp
from estructo.modelo import protensao_lajes as pl

EI = 1.0e5                 # kN·m²
E = 3.0e7


def _elemento(i, j, ci=0.0, cj=None):
    return nu.Elemento(i, j, e=E, g=1.2e7, a=0.2, iy=EI / E, iz=1.0, jt=1e-3, v_ref=(0.0, 0.0, 1.0),
                       engaste=(0.0, ci, 0.0), engaste_j=None if cj is None else (0.0, cj, 0.0))


def _viga(L, n, apoios, m1_no, alivio: bool):
    """Viga de grelha (UZ, RX, RY ativos) de comprimento L com n elementos, UZ preso nos nós de `apoios`. `m1_no(x)`:
    M1 (kN·m, positivo traciona embaixo; o My da barra engastada vale M1) no nó em x. `alivio` False: curvatura livre
    linear de M1 em cada elemento (o hiperestático); True: só as forças nodais equivalentes do TQS (momento +ci na ponta
    i e −cj na j, cortante (cj − ci)/L para cima na ponta i e para baixo na j), sem curvatura na barra."""
    h = L / n
    nos = [(h * i, 0.0, 0.0) for i in range(n + 1)]
    m = [m1_no(h * i) for i in range(n + 1)]
    els, cargas = [], {}
    for k in range(n):
        if alivio:
            els.append(_elemento(k, k + 1))
            v = (m[k + 1] - m[k]) / h
            for no, sinal, c in ((k, 1.0, m[k]), (k + 1, -1.0, m[k + 1])):
                acc = cargas.setdefault(no, [0.0] * 6)
                acc[4] += sinal * c
                acc[2] += sinal * v
        else:
            els.append(_elemento(k, k + 1, m[k], m[k + 1]))
    ativos = {i: (False, False, True, True, True, False) for i in range(n + 1)}
    rest = {i: (False, False, i in apoios, True, False, False) for i in range(n + 1)}
    r = nu.resolver(nu.Problema(nos, els, rest, {k: tuple(v) for k, v in cargas.items()}, {}, ativos))
    return r, m


def _m(r, k_no: int) -> float:
    """M (positivo traciona embaixo) no nó k: −My da ponta j do elemento que chega nele (`EngastamentoBarra`)."""
    return -r.esforcos[k_no - 1][10]


# --- solver: curvatura livre linear ---------------------------------------------------------------------------------
def test_barra_biengastada_com_curvatura_linear_nao_deforma():
    L, ci, cj = 4.0, -12.0, 30.0
    els = [_elemento(0, 1, ci, cj)]
    presos = (True,) * 6
    r = nu.resolver(nu.Problema([(0.0, 0.0, 0.0), (L, 0.0, 0.0)], els, {0: presos, 1: presos}, {}, {}, {}))
    f = r.esforcos[0]                                       # forças nas pontas, eixos locais (y local = y global)
    assert -f[4] == pytest.approx(ci, rel=1e-12)            # M(0) = −My,i = ci (`nucleo._geometria`, LP.4)
    assert f[10] == pytest.approx(cj, rel=1e-12)            # M(L) = My,j = cj
    assert abs(f[2]) == pytest.approx(abs(cj - ci) / L, rel=1e-12)  # cortante que equilibra o momento linear
    assert f[2] == pytest.approx(-f[8], rel=1e-12)
    assert f[4] + f[10] - L * f[8] == pytest.approx(0.0, abs=1e-9)  # ΣMy na ponta i (ex × F = (0, −Fz, Fy))
    assert all(abs(x) < 1e-12 for d in r.deslocamentos for x in d)


def test_constante_igual_ao_de_antes():
    """engaste_j igual a engaste dá o mesmo resultado da curvatura constante da LP.4."""
    def resolver(cj):
        els = [_elemento(0, 1, -30.0, cj), _elemento(1, 2, -30.0, cj)]
        ativos = {i: (False, False, True, True, True, False) for i in range(3)}
        rest = {i: (False, False, i in (0, 2), True, False, False) for i in range(3)}
        return nu.resolver(nu.Problema([(0.0, 0.0, 0.0), (4.0, 0.0, 0.0), (8.0, 0.0, 0.0)], els, rest, {}, {}, ativos))
    a, b = resolver(None), resolver(-30.0)
    for x, y in zip(a.deslocamentos, b.deslocamentos):
        assert x == pytest.approx(y, abs=1e-15)


# --- forças de alívio como o FORALI do TQS ---------------------------------------------------------------------------
def _parabola(L, p, a):
    def m1(x):
        u = x if x <= L + 1e-9 else x - L
        return -p * a * 4.0 * u * (L - u) / L ** 2
    return m1


def test_alivio_biapoiada_parabolico_carga_equivalente():
    L, n, p, a = 8.0, 40, 500.0, 0.06
    r, _m1 = _viga(L, n, (0, n), _parabola(L, p, a), alivio=True)
    w = 8.0 * p * a / L ** 2                                       # 3,75 kN/m para cima
    assert _m(r, n // 2) == pytest.approx(-p * a, rel=1e-9)        # isostática: total = M1 = −P·a no meio
    flecha = 5.0 * w * L ** 4 / (384.0 * EI)                       # para cima
    assert r.deslocamentos[n // 2][2] == pytest.approx(flecha, rel=2e-3)
    assert sum(v[2] for v in r.reacoes) == pytest.approx(0.0, abs=1e-9)    # carga autoequilibrada


def test_alivio_e_hiper_continua_parabolico():
    L, n, p, a = 8.0, 80, 500.0, 0.06
    m1 = _parabola(L, p, a)
    alivio, m = _viga(2 * L, n, (0, n // 2, n), m1, alivio=True)
    hiper, _ = _viga(2 * L, n, (0, n // 2, n), m1, alivio=False)
    # P·e linear entre os nós: o erro é o da poligonal inscrita na parábola, bem menor que o da média constante (LP.4b)
    assert _m(alivio, n // 2) == pytest.approx(p * a, rel=2e-3)                 # w·L²/8 = P·a no apoio central
    assert _m(hiper, n // 2) == pytest.approx(p * a, rel=2e-3)                  # M1 = 0 ali: todo hiperestático
    assert _m(alivio, n // 4) == pytest.approx(-p * a / 2.0, rel=5e-3)          # −P·a + P·a/2 no meio do vão
    for k in range(1, n + 1):                                                    # total = hiperestático + isostático
        assert _m(alivio, k) == pytest.approx(_m(hiper, k) + m[k], abs=1e-6)
    for x, y in zip(alivio.deslocamentos, hiper.deslocamentos):                  # a mesma ação
        assert x[2] == pytest.approx(y[2], rel=1e-9, abs=1e-12)


def test_momentos_nas_pontas_da_barra():
    """P·e nos dois nós da barra (m1 linear da RPU de 0 a 8 m) × largura dentro × |cos θ|."""
    r = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (8.0, 0.0)], largura=1.0)
    r.hiperestatico = {"s": [0.0, 8.0], "m1": [0.0, -8.0]}
    r.hiperestatico_calculado = True
    assert hp.momentos_nas_pontas(r, (2.0, 0.0), (4.0, 0.0), 0.5) == pytest.approx((-1.0, -2.0), rel=1e-9)
    assert hp.momentos_nas_pontas(r, (4.0, 0.0), (2.0, 0.0), 0.5) == pytest.approx((-2.0, -1.0), rel=1e-9)
    assert hp.momentos_nas_pontas(r, (7.0, 0.0), (9.0, 0.0), 0.5) == pytest.approx((-3.5, 0.0), rel=1e-9)  # fim do cabo
    assert hp.momentos_nas_pontas(r, (2.0, 2.0), (4.0, 2.0), 0.5) == (0.0, 0.0)                           # fora


# --- combinações de flecha -------------------------------------------------------------------------------------------
def test_flecha_troca_hiper_pelo_alivio():
    qp = cm.CombinacaoAnalise("QP", cb.QUASE_PERMANENTE, (("PP", 1.0), ("Q", 0.3), (hp.CASO, 1.0)), "")
    elu = cm.CombinacaoAnalise("ELU1", cb.ELU, (("PP", 1.4), (hp.CASO, 1.2)), "")
    f = hp.qp_de_flecha([elu, qp])
    assert dict(f.parcelas) == {"PP": 1.0, "Q": 0.3, hp.CASO_ALIVIO: 1.0}
    assert f.nome == "QP"
    sem = cm.CombinacaoAnalise("QP", cb.QUASE_PERMANENTE, (("PP", 1.0),), "")
    assert hp.de_flecha(sem) is sem
    assert hp.qp_de_flecha([elu]) is None


# --- ato da protensão ------------------------------------------------------------------------------------------------
def test_forca_no_ato_p0_pela_perda_estimada():
    r = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (8.0, 0.0)], largura=2.0, cordoalhas_por_cabo=2,
                                   perda_estimada=0.15)
    sc = el.secao_retangular(0.20, 2.0)
    s = [0.1 * i for i in range(81)]
    ev = el.elevacao(r, [sc] * len(s), s, [10.0] * len(s), [-1.0] * len(s), [10.0] * len(s), [-1.0] * len(s))
    assert el.forca_no_ato(ev, r) == pytest.approx(ev.p_por_metro / 0.85, rel=1e-12)
    assert 11.88 / 0.85 == pytest.approx(13.98, abs=5e-3)          # o painel ATOPRO do TQS (tf por cordoalha)


def test_limite_de_tracao_no_ato_pelo_fctm():
    lc, lt = el.limites_de_tensao(hp.FINALIDADE_ATO, 35.0, fckj=21.0, compressao_ato=0.7, tracao_ato=1.2)
    assert lc == pytest.approx(14.7)
    assert lt == pytest.approx(1.2 * 0.3 * 21.0 ** (2.0 / 3.0), rel=1e-12)
    assert lt == pytest.approx(2.74, abs=5e-3)                      # o +2,74 MPa do TQS


def test_ato_com_extremos_na_largura():
    assert el.criterios_de_momento(hp.FINALIDADE_ATO, {}) == ("Máximo", "Máximo")
    assert el.criterios_de_momento(cb.QUASE_PERMANENTE, {}) == ("Máximo", "Médio")
    assert el.criterios_de_momento(cb.FREQUENTE, {"momento_positivo": "Médio"}) == ("Médio", "Médio")
    pos, neg = el.criterios_de_momento(hp.FINALIDADE_ATO, {})
    assert el.momentos_de_projeto([-10.0, 5.0], [-2.0, 8.0], [-30.29, 1.0], pos, neg) == [-30.29, 8.0]


# --- no edifício-exemplo: a flecha leva o cabo -----------------------------------------------------------------------
from test_lajes_protendidas_hiperestatico_ato import exemplo  # noqa: F401  (fixture)


def test_flecha_da_grelha_com_as_forcas_de_alivio(exemplo):  # noqa: F811
    """A quase permanente da flecha resolvida num caso só (`els_grelha._caso_da_combinacao`) dá, por superposição, a
    soma ponderada dos casos resolvidos, inclusive as forças de alívio (antes elas e os engastamentos ficavam de fora e
    a flecha da laje protendida saía sem o cabo)."""
    from estructo.analitico import els_grelha as eg
    from estructo.analitico.solver import snapshot as ss
    from estructo.lajes import hiperestatico as hp_
    from estructo.modelo import comandos as cmd
    from estructo.vigas import processamento as vp
    proj, ed, pav, _rpu, g, central = exemplo
    for ident, campos in hp_.calcular(g, ed, pav, central, "06/12/2026").alteracoes:
        cmd.aplicar(ed, cmd.alterar(ed, ident, **campos))
    g2 = vp.resolver_grelha(proj, ed, pav.id)
    qp = hp_.qp_de_flecha(g2.combinacoes)
    assert hp_.CASO_ALIVIO in dict(qp.parcelas) and hp_.CASO not in dict(qp.parcelas)
    sk = eg._caso_da_combinacao(g2.snapshot, qp)
    assert any(x.caso == qp.nome for x in sk.cargas_nodais)
    r = ss.resolver_snapshot(sk, qp.nome)
    for no in list(r.deslocamentos)[:: max(1, len(r.deslocamentos) // 30)]:
        soma = sum(f * g2.resultados[c].deslocamentos[no][2] for c, f in qp.parcelas)
        assert r.deslocamentos[no][2] == pytest.approx(soma, rel=1e-6, abs=1e-9)
    # a modal continua só com as cargas (massa)
    sm = eg._caso_da_combinacao(g2.snapshot, qp, protensao=False)
    assert not any(x.caso == qp.nome for x in sm.cargas_nodais)


def test_fator_do_hiperestatico_criterio(exemplo):  # noqa: F811
    """D-1231 (decisão do Eng. Rodrigo, 06/12/2026): padrão P·e inteiro (fator 1,0); o critério escala o m1 gravado
    (com 0,636 igualaria o ENGAST do TQS)."""
    from estructo import criterios as cr
    from estructo.lajes import hiperestatico as hp_
    _proj, ed, pav, _rpu, g, central = exemplo
    assert cr.valor_efetivo("lajes_prot_fator_hiperestatico", (), ed.norma).valor == 1.0
    a = hp_.calcular(g, ed, pav, central).alteracoes[0][1]["hiperestatico"]
    b = hp_.calcular(g, ed, pav, {**central, "fator_hiperestatico": 0.636}).alteracoes[0][1]["hiperestatico"]
    assert any(abs(x) > 1e-3 for x in a["m1"])
    assert all(y == pytest.approx(0.636 * x, abs=2e-4) for x, y in zip(a["m1"], b["m1"]))
