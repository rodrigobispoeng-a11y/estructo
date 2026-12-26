"""LP.4: hiperestático de protensão das lajes protendidas na grelha (curvatura livre por barra, o método do TQS).

Oráculos independentes (conta à mão no próprio teste):
- viga contínua de 2 vãos iguais L com cabo RETO de excentricidade constante (M1 = P·e constante): retirado o apoio
  central, a viga de 2L com momentos M1 nas pontas tem flecha no meio M1·(2L)²/(8EI); o apoio devolve R com
  R·(2L)³/(48EI) igual a ela ⇒ R = 3·M1/L e o hiperestático no apoio central vale R·2L/4 = 1,5·|M1|, com o sinal
  contrário ao de M1 (Lin & Burns, *Design of Prestressed Concrete Structures*, 3ª ed., cap. 10: o momento final no
  apoio é −0,5·P·e);
- a mesma viga com cabo PARABÓLICO em cada vão, e = −a·4x(L − x)/L² (nulo nos apoios): carga equivalente para cima
  w = 8·P·a/L²; na contínua de 2 vãos o momento no apoio central é w·L²/8 = P·a (positivo, a carga é para cima) e,
  com M1 = 0 no apoio, é todo hiperestático;
- combinações: NBR 6118:2023, 11.7.1 e tabela 11.1 (γp 1,2 desfavorável e 0,9 favorável no ELU; 1,0 em serviço);
- mapeamento na barra: m1 linear (Simpson exato), largura dentro da faixa por interseção de intervalos e |cos θ|.
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico.solver import nucleo as nu
from estructo.fundacoes.blocos import cargas as cb
from estructo.lajes import hiperestatico as hp
from estructo.modelo import comandos as cmd
from estructo.modelo import protensao_lajes as pl

L_VAO, N_EL, EI = 8.0, 40, 1.0e5        # m, elementos por vão, kN·m²
CHAVES = ("compressao_qp", "tracao_qp", "compressao_freq", "tracao_freq", "mu", "k", "acomodacao", "ep", "inflexao",
          "momento_positivo", "momento_negativo", "espacamento_max_h", "espacamento_min", "reto_vao", "semi_extremo",
          "reto_ativa", "reto_passiva", "curvatura_minima", "m_positivo", "cordoalhas_por_cabo", "apoios",
          "inflexao_momento_nulo", "wk_lim", "eta_b", "c_passiva_sup", "c_passiva_inf", "bitola_passiva",
          "fyk_passiva", "gama_hiper_favoravel", "gama_hiper_desfavoravel")


def _continua(m1_do_elemento):
    """Viga de grelha de 2 vãos (apoios em 0, L e 2L, UZ preso), N_EL elementos por vão, curvatura livre de M1 do
    elemento k (M positivo traciona embaixo; o esforço My da barra engastada vale M1, `EngastamentoBarra`)."""
    n = 2 * N_EL
    nos = [(2 * L_VAO * i / n, 0.0, 0.0) for i in range(n + 1)]
    h = 2 * L_VAO / n
    els = [nu.Elemento(k, k + 1, e=3.0e7, g=1.2e7, a=0.2, iy=EI / 3.0e7, iz=1.0, jt=1e-3, v_ref=(0.0, 0.0, 1.0),
                       engaste=(0.0, m1_do_elemento(k * h, (k + 1) * h), 0.0)) for k in range(n)]
    ativos = {i: (False, False, True, True, True, False) for i in range(n + 1)}
    rest = {i: (False, False, i in (0, N_EL, n), True, False, False) for i in range(n + 1)}
    return nu.resolver(nu.Problema(nos, els, rest, {}, {}, ativos)), n


def _momento_no_apoio_central(r) -> float:
    """M (positivo traciona embaixo) no nó do apoio central: −My da ponta j do elemento que chega nele."""
    return -r.esforcos[N_EL - 1][10]


def test_cabo_reto_hiperestatico_1_5_pe():
    p, e = 500.0, -0.06                   # kN, m (abaixo do CG)
    m1 = p * e                            # −30 kN·m
    r, n = _continua(lambda x0, x1: m1)
    assert _momento_no_apoio_central(r) == pytest.approx(-1.5 * m1, rel=1e-9)      # +45: o apoio puxa para baixo
    assert _momento_no_apoio_central(r) + m1 == pytest.approx(-0.5 * m1, rel=1e-9)  # final −0,5·P·e (Lin & Burns)
    # nas pontas o hiperestático é nulo e varia linear até o apoio central
    assert r.esforcos[0][4] == pytest.approx(0.0, abs=1e-9)
    assert r.esforcos[N_EL // 2][4] == pytest.approx(-1.5 * m1 * 0.5, rel=1e-9)
    # autoequilibrado: as reações somam zero; o cabo abaixo do CG levanta os vãos (flecha para cima)
    assert sum(v[2] for v in r.reacoes) == pytest.approx(0.0, abs=1e-9)
    assert r.deslocamentos[N_EL // 2][2] > 0.0


def test_cabo_parabolico_hiperestatico_igual_p_a():
    p, a = 500.0, 0.06

    def m1(x0, x1):
        """Média exata de P·e no elemento, e = −a·4ξ(L − ξ)/L², ξ medido do apoio à esquerda do vão."""
        base = 0.0 if x1 <= L_VAO + 1e-9 else L_VAO
        u0, u1 = x0 - base, x1 - base
        integral = 2 * L_VAO * (u1 ** 2 - u0 ** 2) - 4 * (u1 ** 3 - u0 ** 3) / 3     # ∫4ξ(L − ξ) dξ
        return -p * a * integral / L_VAO ** 2 / (u1 - u0)
    r, _n = _continua(m1)
    assert _momento_no_apoio_central(r) == pytest.approx(p * a, rel=2e-3)          # wL²/8 = P·a


# --- combinações ---------------------------------------------------------------------------------------------------
def test_combinacoes_com_hiperestatico():
    combs, _ = cm.combinacoes(["PP", "Permanente", "Variável"], cb.Coeficientes(1.4, 1.0, 1.4), (0.5, 0.4, 0.3))
    novas = hp.combinacoes_com_hiperestatico(combs, 1.2, 0.9)
    por = {c.nome: dict(c.parcelas) for c in novas}
    assert por["ELU1"] == {"PP": 1.4, "Permanente": 1.4, "Variável": 1.4, hp.CASO: 1.2}
    assert por["ELU1" + hp.FAVORAVEL] == {"PP": 1.4, "Permanente": 1.4, "Variável": 1.4, hp.CASO: 0.9}
    assert por["QP1"] == {"PP": 1.0, "Permanente": 1.0, "Variável": 0.3, hp.CASO: 1.0}
    assert por["CAR1"][hp.CASO] == 1.0 and por["FREQ1"][hp.CASO] == 1.0
    elu = [c.finalidade == cb.ELU for c in novas]
    assert len(novas) == len(combs) + sum(1 for c in combs if c.finalidade == cb.ELU)
    # as favoráveis ficam logo depois da última de ELU (as de serviço seguem na ordem de antes)
    k = max(i for i, x in enumerate(elu) if x)
    assert novas[k].nome.endswith(hp.FAVORAVEL) and not any(elu[k + 1:])


# --- mapeamento da RPU nas barras ------------------------------------------------------------------------------------
def _rpu_com_m1(m1, largura=2.0):
    r = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (10.0, 0.0)], largura=largura, hiperestatico_calculado=True)
    r.hiperestatico = {"s": [0.0, 10.0], "m1": list(m1)}
    return r


def test_momento_da_barra_media_largura_e_angulo():
    """m1 linear de −10 a +10 kN·m/m em 10 m: na barra de 2 a 4 m a média é −10 + 20·3/10 = −4; faixa tributária de
    0,5 m toda dentro da RPU de 2 m: M1 = −4·0,5 = −2 kN·m. Barra em y = 0,9 com 0,5 m: dentro de −0,25..+1,0
    ⇒ 0,35 m. Barra a 30°: |cos| = 0,866; a 60°: fora (> 45°). Barra fora das pontas: nada."""
    r = _rpu_com_m1((-10.0, 10.0))
    assert hp.momento_da_barra(r, (2.0, 0.0), (4.0, 0.0), 0.5) == pytest.approx(-2.0, rel=1e-9)
    assert hp.momento_da_barra(r, (4.0, 0.0), (2.0, 0.0), 0.5) == pytest.approx(-2.0, rel=1e-9)    # o sentido não muda
    assert hp.momento_da_barra(r, (2.0, 0.9), (4.0, 0.9), 0.5) == pytest.approx(-4.0 * 0.35, rel=1e-9)
    assert hp.momento_da_barra(r, (2.0, 2.0), (4.0, 2.0), 0.5) == 0.0
    c30 = math.cos(math.radians(30.0))
    a, b = (5.0 - c30, -0.5), (5.0 + c30, 0.5)                     # barra de 2 m a 30°, meio em (5; 0): média 0
    assert hp.momento_da_barra(_rpu_com_m1((8.0, 8.0)), a, b, 0.5) == pytest.approx(8.0 * 0.5 * c30, rel=1e-9)
    assert hp.momento_da_barra(_rpu_com_m1((8.0, 8.0)), (5.0, -0.8), (5.0 + 0.9, 0.8), 0.5) == 0.0
    assert hp.momento_da_barra(_rpu_com_m1((8.0, 8.0)), (10.5, 0.0), (12.0, 0.0), 0.5) == 0.0


def test_snapshot_sem_engastamento_tem_o_mesmo_hash():
    """O campo novo só entra no texto canônico quando tem engastamento (os hashes guardados não mudam)."""
    from test_solver_snapshot import _grelha_v1
    s = _grelha_v1()
    assert ct.texto_canonico(s) == ct._texto_canonico_original(s)
    assert '"engastamentos"' not in ct.texto_canonico(s)


# --- no edifício-exemplo -----------------------------------------------------------------------------------------
@pytest.fixture
def exemplo():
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
    g = vp.resolver_grelha(proj, ed, pav.id, automatico=False)     # D-2103: a do editor (sem o do processamento)
    central = {k: cr.valor_efetivo(f"lajes_prot_{k}", (), ed.norma).valor for k in CHAVES}
    return proj, ed, pav, rpu, g, central


def test_calcular_hiperestatico_entra_na_grelha_das_lajes(exemplo):
    from estructo.analitico import grelha
    from estructo.vigas import processamento as vp
    proj, ed, pav, rpu, g, central = exemplo
    assert hp.CASO not in g.resultados and any("RPU 1" in a for a in g.avisos)
    res = hp.calcular(g, ed, pav, central, "06/12/2026")
    assert [x.nome for x in res.rpus] == ["RPU 1"] and any("não detalhada" in a for a in res.avisos)
    for ident, campos in res.alteracoes:
        cmd.aplicar(ed, cmd.alterar(ed, ident, **campos))
    assert rpu.hiperestatico_calculado and len(rpu.hiperestatico["s"]) == len(rpu.hiperestatico["m1"]) > 2
    # m1 = p·e nas estações (p da elevação)
    assert res.rpus[0].p_por_metro == pytest.approx(rpu.hiperestatico["p"], rel=1e-3)
    g2 = vp.resolver_grelha(proj, ed, pav.id)
    assert hp.CASO in g2.resultados and not any("RPU 1" in a for a in g2.avisos)
    eng = g2.snapshot.engastamentos
    eng = [e for e in eng if e.caso == hp.CASO]           # LP.4b: o do ato vem junto, com o caso dele
    assert eng and all(e.caso in (hp.CASO, hp.CASO_ATO) for e in g2.snapshot.engastamentos)
    barras = {b.id: b for b in g2.snapshot.barras}
    assert all(barras[e.barra_id].tipo == "grelha_laje" for e in eng)
    elu1 = dict(g2.combinacao("ELU1").parcelas)
    assert elu1[hp.CASO] == pytest.approx(1.2) and dict(g2.combinacao("ELU1" + hp.FAVORAVEL).parcelas)[hp.CASO] == \
        pytest.approx(0.9)
    # autoequilibrado: as reações verticais do caso somam zero
    r = g2.resultados[hp.CASO]
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(0.0, abs=1e-6)
    # a grelha da transferência ao pórtico não leva o hiperestático (como o TQS V26)
    assert all(c.id != hp.CASO for c in grelha.carregada(proj, ed, pav.id).casos)
    # mudar a RPU desliga a marca: o caso sai e volta o aviso
    cmd.aplicar(ed, cmd.alterar(ed, rpu.id, largura=2.5, hiperestatico_calculado=False))
    g3 = vp.resolver_grelha(proj, ed, pav.id, automatico=False)
    assert hp.CASO not in g3.resultados and any("RPU 1" in a for a in g3.avisos)
    # D-2103: fora do editor, a grelha das lajes leva o do processamento, como o caso HIPER do .GRE do TQS
    g4 = vp.resolver_grelha(proj, ed, pav.id)
    assert hp.CASO in g4.resultados and any("RPU 1" in a and "pelo processamento" in a for a in g4.avisos)


def test_hiperestatico_vai_e_volta_no_arquivo(exemplo, tmp_path):
    from estructo.modelo import arquivo_provisorio as ap
    proj, ed, pav, rpu, g, central = exemplo
    cmd.aplicar(ed, cmd.alterar(ed, rpu.id, hiperestatico={"s": [0.0, 1.0], "m1": [-1.5, 2.5], "p": 300.0},
                                hiperestatico_calculado=True))
    lido = ap.abrir(ap.salvar(proj, tmp_path / "hip.estr"))
    r2 = next(p for p in lido.edificios[0].pavimentos if p.id == pav.id).rpus[0]
    assert r2.hiperestatico == {"s": [0.0, 1.0], "m1": [-1.5, 2.5], "p": 300.0} and r2.hiperestatico_calculado
