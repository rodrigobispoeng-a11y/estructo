"""S.11e: P-Δ global em dois passos com matriz de rigidez geométrica (ADR-0015, aprovado em 28/11/2026).

Oráculos à mão:

1. Matriz geométrica «corda» da barra (só o termo P-Δ; McGuire, Gallagher e Ziemian, Matrix Structural Analysis,
   2.ª ed., cap. 9, parcela N/L da matriz geométrica): força normal N (tração positiva) acopla as translações
   transversais das pontas com (N/L)·[[1, −1], [−1, 1]].
   Balanço de uma barra, engastado na base, com força horizontal H e compressão P no topo: a rigidez lateral condensada
   (rotação do topo livre) é 3EI/L³ e a geométrica −P/L, logo u = H/(3EI/L³ − P/L) = u1/(1 − P·L²/(3EI)).
   Ex.: E = 30 GPa, I = 4e-4 m⁴, L = 3 m, H = 10 kN, P = 500 kN: 3EI/L³ = 3·12000/27 = 1333,33 kN/m;
   P/L = 166,67 kN/m; u = 10/1166,67 = 0,0085714 m (linear: 0,0075 m).

2. Pilar 20 × 60 de 3 m (`test_estabilidade_favt._modelo`, rigidez de ELU: E = 1,1·Ecs e 0,8·I, EI = 9447,1 kN·m²),
   P = 400 kN e F = 10 kN no topo, combinação 1,4·Permanente + 0,84·Vento:
   passo 1 (verticais × 1,4, lineares): N = −560 kN, sem deslocamento horizontal (P centrado, M = 0);
   passo 2 (vento com K + KG(N)): u = 0,84·10/(3EI/L³ − 560/L) = 8,4/(1049,68 − 186,67) = 0,0097334 m;
   M1 = 0,84·10·3 = 25,2 kN·m; ΔM = 560·u = 5,4507 kN·m; RM2M1 = 1 + ΔM/M1 = 1,2163 (D-372).
   No balanço com as cargas no topo e sem deslocamento das verticais, o P-Δ é exato e igual ao γz: com
   θ = ΔM1/M1 = 560·L²/(3EI) = 0,17783, u = u1/(1 − θ) e RM2M1 = 1 + θ/(1 − θ) = 1/(1 − θ) = γz = 1,2163.
   O momento na base, das forças da barra, é o da posição deformada: 0,84·F·L + N·u.

3. Matriz geométrica consistente (S.11e3f, D-1053; McGuire, Gallagher e Ziemian, cap. 9; Przemieniecki, cap. 15), por
   plano, na ordem (u_i, θ_i, u_j, θ_j): (N/L)·[[6/5, L/10, −6/5, L/10], [L/10, 2L²/15, −L/10, −L²/30], ...].
   Mesmo balanço do oráculo 1 (EI = 12 000 kN·m², L = 3 m, P = 500 kN, H = 10 kN), topo livre (u, θ):
   k_uu = 12EI/L³ − (6/5)·P/L = 5333,33 − 200 = 5133,33 kN/m; k_θθ = 4EI/L − 2PL/15 = 16 000 − 200 = 15 800 kN·m;
   k_uθ = 6EI/L² − P/10 = 8000 − 50 = 7950 kN; u = H·k_θθ/(k_uu·k_θθ − k_uθ²) = 158 000/(81 106 667 − 63 202 500)
   = 0,0088248 m. Conferência pela solução exata da viga-coluna (Timoshenko e Gere, Theory of Elastic Stability,
   2.ª ed., cap. 1, viga-coluna com força lateral): k = √(P/EI) = 0,204124 1/m, kL = 0,612372,
   u = H·(tan kL − kL)/(P·k) = 0,0088264 m; a matriz
   consistente fica a 0,02 % da exata, a «corda» (0,0085714) a 2,9 %. Tolerâncias: 10⁻⁶ contra a conta à mão, 10⁻³
   contra a exata, fixadas antes de rodar.
"""
import math

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import p_delta as pd
from estructo.analitico.solver import nucleo as nu
from estructo.fundacoes.blocos import cargas as cb
from test_estabilidade_favt import COMB, EI, L, _a_mao, _modelo

pytestmark = pytest.mark.usefixtures("segunda_ordem_modulo_norma_antes_d2600")          # D-2600


def _balanco(P, H, consistente=False, direcao=0):
    e, i = 30e6, 4e-4
    el = nu.Elemento(1, 0, e, e / 2.4, 0.12, i, i, 1e-3, v_ref=(1.0, 0.0, 0.0), n_geo=-P, kg_consistente=consistente)
    carga = [0.0] * 6
    carga[direcao] = H
    p = nu.Problema([(0.0, 0.0, 0.0), (0.0, 0.0, 3.0)], [el], restricoes={0: (True,) * 6}, cargas={1: tuple(carga)})
    return nu.resolver(p).deslocamentos[1][direcao]


def test_nucleo_balanco_a_mao():
    assert _balanco(0.0, 10.0) == pytest.approx(0.0075, rel=1e-9)
    assert _balanco(500.0, 10.0) == pytest.approx(10.0 / (3 * 30e6 * 4e-4 / 27 - 500.0 / 3), rel=1e-9)
    assert _balanco(500.0, 10.0) == pytest.approx(0.0085714, rel=1e-4)
    assert _balanco(-500.0, 10.0) < 0.0075                     # tração enrijece


def test_nucleo_rigidez_geometrica():
    kg = nu.rigidez_geometrica(-60.0, 3.0)
    assert kg.shape == (12, 12) and (kg == kg.T).all()
    assert kg[1, 1] == kg[2, 2] == pytest.approx(-20.0) and kg[1, 7] == pytest.approx(20.0)
    assert not kg[0].any() and not kg[3:6].any()             # axial e rotações sem termo


@pytest.mark.parametrize("direcao", [0, 1])
def test_nucleo_balanco_consistente_a_mao(direcao):
    """Oráculo 3, nos dois planos de flexão do pilar (força em X e em Y)."""
    u_mao = 10.0 * 15800.0 / (5133.3333333 * 15800.0 - 7950.0 ** 2)
    assert _balanco(500.0, 10.0, True, direcao) == pytest.approx(u_mao, rel=1e-6)
    k = math.sqrt(500.0 / 12000.0)
    assert _balanco(500.0, 10.0, True, direcao) == pytest.approx(10.0 * (math.tan(3 * k) - 3 * k) / (500.0 * k),
                                                                   rel=1e-3)
    assert _balanco(0.0, 10.0, True, direcao) == pytest.approx(0.0075, rel=1e-9)


def test_nucleo_rigidez_geometrica_consistente():
    L, n = 3.0, -60.0
    kg = nu.rigidez_geometrica(n, L, consistente=True)
    assert (kg == kg.T).all() and not kg[0].any() and not kg[3].any()
    s = n / L
    assert kg[1, 1] == kg[2, 2] == pytest.approx(1.2 * s) and kg[1, 7] == pytest.approx(-1.2 * s)
    assert kg[5, 5] == kg[4, 4] == pytest.approx(s * 2 * L * L / 15) and kg[5, 11] == pytest.approx(-s * L * L / 30)
    # acoplamento translação-giro: plano x-y com +L/10, plano x-z com o sinal de θy trocado
    assert kg[1, 5] == pytest.approx(s * L / 10) and kg[2, 4] == pytest.approx(-s * L / 10)
    # corpo rígido: translação lateral pura não gera força
    for u, r, sinal in ((1, 5, 1.0), (2, 4, -1.0)):
        v = [0.0] * 12
        v[u] = v[u + 6] = 1.0
        assert abs(kg @ v).max() < 1e-12
        # giro rígido (u_j = L·θ, θ_i = θ_j = θ): dá o mesmo binário da «corda», (N/L)·L nas translações, e zero nos
        # giros (a parcela de giro só aparece com curvatura)
        v = [0.0] * 12
        v[u + 6] = L
        v[r] = v[r + 6] = sinal
        f = kg @ v
        assert f[u] == pytest.approx(-n) and f[u + 6] == pytest.approx(n)
        assert abs(f[r]) < 1e-9 and abs(f[r + 6]) < 1e-9


@pytest.mark.norma("NBR 6118", "15.7.3")
def test_dois_passos_no_pilar():
    s, r = _modelo(P=400.0, M=0.0, F=10.0)
    res = pd.resolver_combinacao(s, r, COMB)
    k = 3 * EI / L ** 3
    assert k == pytest.approx(1049.68, rel=1e-5)
    u = 8.4 / (k - 560.0 / L)
    assert u == pytest.approx(0.0097334, rel=1e-4)
    topo = max(s.nos, key=lambda n: n.z).id
    assert res.deslocamentos[topo][0] == pytest.approx(u, rel=1e-9)
    assert res.normais == pytest.approx({next(iter(res.normais)): -560.0}, rel=1e-9)
    assert res.m1 == pytest.approx(25.2, rel=1e-9)
    assert res.delta_m == pytest.approx(560.0 * u, rel=1e-9)
    assert res.rm2m1 == pytest.approx(1 + 560.0 * u / 25.2, rel=1e-9)
    # no balanço com a carga no topo o P-Δ é a série geométrica exata do γz: RM2M1 = γz
    u1 = 8.4 * L ** 3 / (3 * EI)
    assert res.rm2m1 == pytest.approx(1 / (1 - 560.0 * u1 / 25.2), rel=1e-9)
    # o momento na base sai da posição deformada: 0,84·F·L + N·u
    [esf] = res.esforcos.values()
    assert max(abs(esf[k]) for k in (4, 5, 10, 11)) == pytest.approx(25.2 + 560.0 * u, rel=1e-6)


def test_dois_passos_no_pilar_com_a_matriz_consistente_e_o_padrao():
    """Oráculo 3 no pilar do oráculo 2 (EI = 9447,1 kN·m², N = −560 kN, H = 8,4 kN), pelo snapshot, e o padrão do
    critério `p_delta_matriz_consistente` (D-1053) é a consistente."""
    from test_estabilidade_favt import _pilar_isolado
    assert {x.chave: x.valor for x in _pilar_isolado().parametros}["p_delta_matriz_consistente"] == 1.0
    s, r = _modelo(P=400.0, M=0.0, F=10.0, consistente=True)
    res = pd.resolver_combinacao(s, r, COMB)
    kuu = 12 * EI / L ** 3 - 1.2 * 560.0 / L
    ktt = 4 * EI / L - 2 * 560.0 * L / 15
    kut = 6 * EI / L ** 2 - 560.0 / 10
    u = 8.4 * ktt / (kuu * ktt - kut ** 2)
    topo = max(s.nos, key=lambda n: n.z).id
    assert res.deslocamentos[topo][0] == pytest.approx(u, rel=1e-9)
    assert res.rm2m1 == pytest.approx(1 + 560.0 * u / 25.2, rel=1e-9)
    # a consistente deixa o pilar mais flexível que a «corda» (oráculo 3: mais perto da exata)
    assert u > 8.4 / (3 * EI / L ** 3 - 560.0 / L)


def test_sem_verticais_e_linear():
    s, r = _modelo(P=400.0, M=0.0, F=10.0)
    so_vento = cm.CombinacaoAnalise("ELU9", cb.ELU, (("Vento 0°", 1.4),))
    res = pd.resolver_combinacao(s, r, so_vento)
    topo = max(s.nos, key=lambda n: n.z).id
    assert res.deslocamentos[topo][0] == pytest.approx(14.0 * L ** 3 / (3 * EI), rel=1e-9)
    assert res.rm2m1 == pytest.approx(1.0)


def test_instavel():
    s, r = _modelo(P=4000.0, M=0.0, F=10.0)            # 1,4·4000/3 = 1866,7 > 3EI/L³ = 1049,7: flambagem
    with pytest.raises(pd.Instavel):
        pd.resolver_combinacao(s, r, COMB)


def test_momento_m_entra_no_passo_1():
    """Com o momento M no topo, as verticais já deslocam no passo 1; o passo 2 soma o vento com a rigidez geométrica."""
    s, r = _modelo(P=400.0, M=5.0, F=10.0)
    res = pd.resolver_combinacao(s, r, COMB)
    topo = max(s.nos, key=lambda n: n.z).id
    u_m = 1.4 * 5.0 * L ** 2 / (2 * EI)
    u = 8.4 / (3 * EI / L ** 3 - 560.0 / L)
    assert res.deslocamentos[topo][0] == pytest.approx(u_m + u, rel=1e-9)
    assert math.isfinite(res.rm2m1)


@pytest.mark.parametrize("M, modo, calcula", [(5.0, "γz > 1,3", True), (-5.0, "γz > 1,3", False),
                                             (-5.0, "sempre", True), (5.0, "nunca", False)])
def test_criterio_no_relatorio(M, modo, calcula):
    """15.7.2: com γz de cálculo 1,337 (M = +5) a majoração 0,95·γz não vale e o P-Δ entra no padrão; com 1,116
    (M = −5) só com «sempre»."""
    from estructo.analitico import estabilidade as es
    s, r = _modelo(M=M)
    [ln] = es.relatorio_combinacoes(s, r, [COMB], gama_q=1.4)
    [ln2] = es.com_p_delta(s, r, [ln], {COMB.nome: COMB}, modo)
    assert (ln2.rm2m1 is not None) is calcula
    if calcula:
        assert ln2.rm2m1 == pytest.approx(pd.resolver_combinacao(s, r, COMB).rm2m1, rel=1e-12)
        assert ln2.rm2m1 > 1.0
        assert any("RM2M1" in n.texto for n in es.explicar_combinacao(ln2).percorrer())
    with pytest.raises(ValueError):
        es.com_p_delta(s, r, [ln], {}, "outro")


def test_relatorio_do_edificio_com_p_delta_sempre():
    from estructo.analitico import estabilidade as es
    from estructo.modelo import Criterio
    from test_estabilidade_alfa import _balanco
    proj, ed = _balanco()
    proj.criterios.append(Criterio("p_delta_aplicar", "sempre", "edifício", ed.id))
    rel = es.do_edificio(proj, ed)
    assert rel.combinacoes and all(ln.rm2m1 is not None for ln in rel.combinacoes)
    for ln in rel.combinacoes:            # pilar centrado e baixo: RM2M1 perto do γz de cálculo
        assert ln.rm2m1 == pytest.approx(ln.gama_z, abs=0.01)


@pytest.mark.parametrize("metodo", ["banda", "superlu"])
def test_instavel_nos_dois_caminhos_do_nucleo(metodo):
    """Revisor (28/11): na SuperLU o pivô negativo passava. Balanço com Iy ≠ Iz e N = −5000 kN: 5000/3 = 1666,7 passa
    a rigidez lateral fraca 3·30e6·4e-4/27 = 1333,3 (flambagem) mas não a forte (5333,3); a carga quase toda na direção
    forte dá trabalho positivo, e mesmo assim a matriz é indefinida."""
    e = 30e6
    el = nu.Elemento(1, 0, e, e / 2.4, 0.12, 4e-4, 1.6e-3, 1e-3, v_ref=(1.0, 0.0, 0.0), n_geo=-5000.0)
    p = nu.Problema([(0.0, 0.0, 0.0), (0.0, 0.0, 3.0)], [el], restricoes={0: (True,) * 6},
                    cargas={1: (0.1, 10.0, 0.0, 0.0, 0.0, 0.0)})
    with pytest.raises(nu.Mecanismo):
        nu.resolver(p, metodo)
    p.elementos[0] = nu.Elemento(1, 0, e, e / 2.4, 0.12, 4e-4, 1.6e-3, 1e-3, v_ref=(1.0, 0.0, 0.0), n_geo=-1000.0)
    assert nu.resolver(p, metodo).deslocamentos[1][1] > 0.0          # abaixo da flambagem: resolve


def test_instavel_pela_superlu_no_snapshot():
    s, r = _modelo(P=4000.0, M=0.0, F=10.0)
    with pytest.raises(pd.Instavel):
        pd.resolver_combinacao(s, r, COMB, metodo="superlu")


# --- S.11e2: o P-Δ no dimensionamento (esforços dos pilares) ---
def _base(esfs):
    [e] = [x for x in esfs if x.estacao == "base"]
    return e


def test_dimensionamento_acima_de_1_3_usa_o_p_delta():
    """M = +5: γz de cálculo 1,337 > 1,3. Antes recusado (S6-SEGUNDA-ORDEM-RECUSADA); no padrão «γz > 1,3» os esforços
    vêm do P-Δ: momento na base = 1,4·M (passo 1, linear) + 0,84·F·L + N·u_h (passo 2), à mão."""
    s, r = _modelo(P=400.0, M=5.0, F=10.0)
    with pytest.raises(ValueError, match="S6-SEGUNDA-ORDEM-RECUSADA"):
        _g, mapa, ext, _av = pd.segunda_ordem(s, r, [COMB], modo="nunca")
        cm.esforcos_de_pilares(s, ext, [COMB], mapa)
    _g, mapa, ext, av = pd.segunda_ordem(s, r, [COMB])
    assert not av and mapa["ELU1"][0] is not None and "P-Δ" in mapa["ELU1"][0].regra
    u_h = 8.4 / (3 * EI / L ** 3 - 560.0 / L)
    e = _base(cm.esforcos_de_pilares(s, ext, [COMB], mapa))
    assert e.segunda_ordem_global and e.gama_z == pytest.approx(mapa["ELU1"][1])
    assert e.N == pytest.approx(560.0, rel=1e-9)
    assert math.hypot(e.Mx, e.My) == pytest.approx(7.0 + 25.2 + 560.0 * u_h, rel=1e-6)
    assert set(ext) - set(r) == {pd.chave("ELU1", "Vento 0°")}        # os resultados lineares ficam intactos


def test_dimensionamento_sempre_substitui_o_0_95_gama_z():
    """M = −5: γz 1,116, no padrão vale 0,95·γz; com «sempre» os horizontais não são majorados e entra o P-Δ."""
    s, r = _modelo(P=400.0, M=-5.0, F=10.0)
    _g, mapa_gz, ext_gz, _ = pd.segunda_ordem(s, r, [COMB])
    assert "0,95·γz" in mapa_gz["ELU1"][0].regra and ext_gz == r
    _g, mapa, ext, _ = pd.segunda_ordem(s, r, [COMB], modo="sempre")
    assert "P-Δ" in mapa["ELU1"][0].regra and "0,95" not in mapa["ELU1"][0].regra
    u_h = 8.4 / (3 * EI / L ** 3 - 560.0 / L)
    e = _base(cm.esforcos_de_pilares(s, ext, [COMB], mapa))
    # a base: o vento com P-Δ (+) e o momento das verticais (−7) em sentidos opostos
    assert math.hypot(e.Mx, e.My) == pytest.approx(25.2 + 560.0 * u_h - 7.0, rel=1e-6)
    with pytest.raises(ValueError):
        pd.segunda_ordem(s, r, [COMB], modo="outro")


def test_dimensionamento_instavel_fica_recusado():
    s, r = _modelo(P=4000.0, M=0.0, F=10.0)
    _g, mapa, _ext, av = pd.segunda_ordem(s, r, [COMB])
    assert mapa["ELU1"][0] is None and any(a.startswith("S11-PDELTA-INSTAVEL") for a in av)


def test_nucleo_portico_com_viga_rigida():
    """Pórtico de dois pilares engastados na base com viga muito rígida no topo (à mão): cada pilar bi-engastado com
    translação relativa tem rigidez lateral 12EI/h³ e a geométrica da corda −P/h, logo u = H/(2·12EI/h³ − 2P/h).
    E = 30 GPa, I = 4e-4 m⁴, h = 3 m, H = 20 kN, P = 600 kN por pilar: 12EI/h³ = 5333,3; P/h = 200;
    u = 20/(10666,7 − 400) = 0,0019481 m (linear 0,001875). A conta supõe pilares sem encurtamento axial (senão o
    tombamento gira a viga): área 100 m² nos pilares do modelo."""
    e, i = 30e6, 4e-4
    nos = [(0.0, 0.0, 0.0), (4.0, 0.0, 0.0), (0.0, 0.0, 3.0), (4.0, 0.0, 3.0)]
    pil = [nu.Elemento(a, b, e, e / 2.4, 100.0, i, i, 1e-3, v_ref=(1.0, 0.0, 0.0), n_geo=-600.0)
           for a, b in ((0, 2), (1, 3))]
    viga = nu.Elemento(2, 3, e, e / 2.4, 10.0, 10.0, 10.0, 10.0, v_ref=(0.0, 0.0, 1.0))
    p = nu.Problema(nos, pil + [viga], restricoes={0: (True,) * 6, 1: (True,) * 6},
                    cargas={2: (20.0, 0.0, 0.0, 0.0, 0.0, 0.0)})
    u = nu.resolver(p).deslocamentos[2][0]
    assert u == pytest.approx(20.0 / (2 * 12 * e * i / 27 - 2 * 600.0 / 3), rel=1e-4)
    assert u == pytest.approx(0.0019481, rel=1e-4)


def _topo(esfs):
    [e] = [x for x in esfs if x.estacao == "topo"]
    return e


@pytest.mark.parametrize("M", [0.0, 5.0])
def test_dimensionamento_topo_do_balanco(M):
    """Revisor (28/11): no topo livre o momento é só o aplicado (1,4·M, à mão), o binário N·u não pode aparecer ali;
    na base, 1,4·M + 0,84·F·L + N·u_h."""
    s, r = _modelo(P=400.0, M=M, F=10.0)
    _g, mapa, ext, _ = pd.segunda_ordem(s, r, [COMB], modo="sempre")
    esfs = cm.esforcos_de_pilares(s, ext, [COMB], mapa)
    u_h = 8.4 / (3 * EI / L ** 3 - 560.0 / L)
    assert math.hypot(_topo(esfs).Mx, _topo(esfs).My) == pytest.approx(1.4 * M, abs=1e-9)
    assert math.hypot(_base(esfs).Mx, _base(esfs).My) == pytest.approx(1.4 * M + 25.2 + 560.0 * u_h, rel=1e-6)


def test_estacao_no_meio_da_barra_com_p_delta():
    """No meio do balanço (x = L/2 a partir do topo, ponta i): M = 0,84·F·L/2 + N·(u_topo − u_meio_corda) com a corda
    linear entre as pontas: N·u_h/2 (matriz «corda»: o deslocamento da barra entre as pontas é a reta)."""
    s, r = _modelo(P=400.0, M=0.0, F=10.0)
    res = pd.resolver_combinacao(s, r, COMB)
    [(chave, rh)] = res.extras.items()
    b = next(iter(rh.esforcos))
    est = cm.Estacao(b, L / 2, "esq")
    v = cm.esforcos_na_estacao(s, rh, est)
    u_h = 10.0 / (3 * EI / L ** 3 - 560.0 / L)
    assert math.hypot(v[4], v[5]) == pytest.approx(10.0 * L / 2 + 560.0 * u_h / 2, rel=1e-6)


# --- S.11e4: a 2ª ordem global nas ações na fundação (D-374) ---
def _acao(acoes, nome="ELU1"):
    [e] = acoes[nome].values()
    return e


def test_fundacao_recebe_o_p_delta():
    """M = +5 (γz 1,337 > 1,3): a ação do pilar no apoio é a reação da base com o P-Δ, à mão como no pilar:
    N = 1,4·400 = 560 kN e momento = 1,4·M + 0,84·F·L + N·u_h; V = 0,84·F = 8,4 kN (a horizontal não muda no
    P-Δ em dois passos: o equilíbrio da barra na posição deformada só mexe no momento)."""
    s, r = _modelo(P=400.0, M=5.0, F=10.0)
    _g, mapa, ext, _av = pd.segunda_ordem(s, r, [COMB])
    u_h = 8.4 / (3 * EI / L ** 3 - 560.0 / L)
    e = _acao(cm.acoes_na_fundacao(s, ext, [COMB], mapa))
    assert e.N == pytest.approx(560.0, rel=1e-9)
    assert math.hypot(e.Vx, e.Vy) == pytest.approx(8.4, rel=1e-9)
    assert math.hypot(e.Mx, e.My) == pytest.approx(7.0 + 25.2 + 560.0 * u_h, rel=1e-6)
    # sem o mapa: 1ª ordem, como antes (compatível com quem não passa a 2ª ordem)
    e1 = _acao(cm.acoes_na_fundacao(s, r, [COMB]))
    assert math.hypot(e1.Mx, e1.My) == pytest.approx(7.0 + 25.2, rel=1e-6)


def test_fundacao_recebe_o_0_95_gama_z_e_caracteristica_fica_em_1a_ordem():
    """M = −5 (γz 1,116): a horizontal de cálculo vem majorada por 0,95·γz (15.7.2), momento na base
    = 0,95·γz·0,84·F·L − 1,4·5; a combinação fora do mapa (característica, só a permanente, porque no modelo de teste
    o vento está no conjunto de rigidez de ELU) fica como antes: M = 5."""
    s, r = _modelo(P=400.0, M=-5.0, F=10.0)
    car = cm.CombinacaoAnalise("CAR1", cb.CARACTERISTICA, (("Permanente", 1.0),))
    _g, mapa, ext, _av = pd.segunda_ordem(s, r, [COMB])
    gz = _a_mao(400.0, -5.0, 10.0)[-1]                              # γz de cálculo à mão, 1/(1 − ΔMd/M1d)
    assert gz == pytest.approx(1.116, abs=1e-3) and mapa["ELU1"][1] == pytest.approx(gz, rel=1e-9)
    acoes = cm.acoes_na_fundacao(s, ext, [COMB, car], mapa)
    assert math.hypot(*(_acao(acoes).Mx, _acao(acoes).My)) == pytest.approx(0.95 * gz * 25.2 - 7.0, rel=1e-6)
    assert math.hypot(_acao(acoes, "CAR1").Mx, _acao(acoes, "CAR1").My) == pytest.approx(5.0, rel=1e-9)


def test_fundacao_recusa_sem_2a_ordem_valida():
    s, r = _modelo(P=400.0, M=5.0, F=10.0)
    _g, mapa, ext, _av = pd.segunda_ordem(s, r, [COMB], modo="nunca")
    with pytest.raises(ValueError, match="S6-SEGUNDA-ORDEM-RECUSADA"):
        cm.acoes_na_fundacao(s, ext, [COMB], mapa)


@pytest.mark.norma("NBR 6118", "15.3.1")
def test_kg_com_n_sobre_gama_f3_d1961():
    """D-1961 (Eng. Rodrigo, 11/12/2026): 15.3.1, análise não linear com as ações × γf/γf3 e os efeitos × γf3.
    Oráculo à mão no pilar do oráculo 2 («corda», EI = 9447,1 kN·m², L = 3 m, P = 400 kN, F = 10 kN, 1,4·P + 0,84·F):
    ações ÷ γf3: N = −560/1,1 = −509,09 kN e H = 8,4/1,1 = 7,6364 kN;
    u' = 7,6364/(3EI/L³ − 509,09/L) = 7,6364/(1049,68 − 169,70) = 0,0086778 m; efeitos × γf3: u = 1,1·u' = 0,0095455 m
    (= 8,4/(3EI/L³ − 509,09/L): o caso horizontal é linear com o N fixo, só a KG muda);
    M2' = M1/γf3 + (560/1,1)·u'; × γf3: M2 = M1 + 560·u' (o mesmo que M1 + (N/γf3)·u), ΔM = 560·u' = 4,8596 kN·m;
    M1 = 25,2 kN·m; RM2M1 = 1,19284 (N cheio: 1,2163).
    Com θ = (560/1,1)·L²/(3EI) = 0,16166: RM2M1 = 1/(1 − θ), a série do γz = 1/(1 − (γf/γf3)·M2/M1) da 15.5.3 com
    as cargas características. O N listado continua o de cálculo (−560); o momento na base, das barras, é M1 + ΔM."""
    s, r = _modelo(P=400.0, M=0.0, F=10.0, gama_f3=1.1)
    res = pd.resolver_combinacao(s, r, COMB)
    k = 3 * EI / L ** 3
    u_linha = (8.4 / 1.1) / (k - (560.0 / 1.1) / L)
    u = 1.1 * u_linha
    assert u == pytest.approx(0.0095455, rel=1e-4)
    topo = max(s.nos, key=lambda n: n.z).id
    assert res.deslocamentos[topo][0] == pytest.approx(u, rel=1e-9)
    assert res.normais == pytest.approx({next(iter(res.normais)): -560.0}, rel=1e-9)
    assert res.delta_m == pytest.approx(560.0 * u_linha, rel=1e-9)
    assert res.delta_m == pytest.approx(4.8596, rel=1e-4)
    assert res.rm2m1 == pytest.approx(1 + 560.0 * u_linha / 25.2, rel=1e-9)
    theta = (560.0 / 1.1) * L ** 2 / (3 * EI)
    assert res.rm2m1 == pytest.approx(1 / (1 - theta), rel=1e-9)
    [esf] = res.esforcos.values()
    assert max(abs(esf[j]) for j in (4, 5, 10, 11)) == pytest.approx(25.2 + 560.0 * u_linha, rel=1e-6)
    assert "N/γf3 = N/1.10" in res.combinacao_p_delta.regra
    # γf3 = 1 volta ao oráculo 2 (N cheio)
    s1, r1 = _modelo(P=400.0, M=0.0, F=10.0, gama_f3=1.0)
    assert pd.resolver_combinacao(s1, r1, COMB).rm2m1 == pytest.approx(1 + 560.0 * 8.4 / (k - 560.0 / L) / 25.2,
                                                                       rel=1e-9)


def test_gama_f3_padrao_e_snapshot_antigo_d1961():
    """O padrão do critério `p_delta_gama_f3` é 1,1 (15.3.1) e chega ao snapshot; sem o parâmetro (snapshot antigo), 1."""
    from dataclasses import replace as rep
    from test_estabilidade_favt import _pilar_isolado
    s = _pilar_isolado()
    assert {x.chave: x.valor for x in s.parametros}["p_delta_gama_f3"] == pytest.approx(1.1)
    assert pd.gama_f3(s) == pytest.approx(1.1)
    assert pd.gama_f3(rep(s, parametros=tuple(x for x in s.parametros if x.chave != "p_delta_gama_f3"))) == 1.0
