"""S.7e: esforços do muro integrado por faixa (`analitico.esforcos_muro`), conferidos por estática (cálculo à mão).

Muro reto de (0; 0) a (L; 0), H = 3,0, h = 0,4, B = 2,0, a = 0,3, t = 0,2 (prismático), malha de 0,125 m
(critério `muros_malha_tamanho`): o esforço no centro da casca converge com O(h²) para o valor da seção (com 0,5 m o
momento do fuste no empuxo fica 3 % acima; com 0,125 m, menos de 1 %), por isso a malha fina e as tolerâncias abaixo.

1. Fuste com a base engastada (balanço vertical de y = h = 0,4 a H = 3,0; média ao longo dos 4 m do muro),
   aterro de Rankine com γ = 18 kN/m³, φ' = 30° (Ka = 1/3), q = 10 kPa, na altura y do centro da casca:
   - sobrecarga (pressão Ka·q = 3,333 kPa uniforme): V = Ka·q·(H − y), M = Ka·q·(H − y)²/2 (tração no aterro);
   - empuxo (pressão Ka·γ·(H − y) = 6·(H − y)): V = 6·(H − y)²/2, M = 6·(H − y)³/6;
   - peso próprio: N = −25·0,2·(H − y) (compressão).
2. Base sobre o solo (Winkler, kv = 500 kN/m³ pelo critério `muros_kv`, base quase rígida: λ = (4EI/kv)^¼ ≈ 5,7 m
   > B), só o peso próprio, por metro: base 25·0,4·2,0 = 20 kN em x = 1,0; fuste acima da base 25·0,2·2,6 = 13 kN na
   superfície média, x_m = a + t/2 = 0,4 (o fuste no modelo começa no plano médio da base; o balanço do caso dá
   33 kN/m, sem contar duas vezes). Resultante 33 kN em x_R = (20·1,0 + 13·0,4)/33 = 0,76364, excentricidade
   e = 1,0 − x_R = 0,23636 < B/6: tensão linear de base rígida (Das, *Principles of Foundation Engineering*, 7.ª ed.,
   cap. 8) σ = 33/2·(1 ± 6e/B) = 28,200 (ponta) e 4,800 kPa (talão). Na seção x (da ponta), as cargas do lado da
   ponta: V(x) = ∫₀ˣ (σ − 10) dξ − 13·[x > 0,4] e M(x) = ∫₀ˣ (σ − 10)(x − ξ) dξ − 13·(x − 0,4)·[x > 0,4], com o
   peso da base 25·0,4 = 10 kPa (M > 0 traciona a face inferior; V > 0 para cima).
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import cargas, esforcos_muro as esm, portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import muros as mu
from estructo.modelo.empuxo import Empuxo

H = 3.0
TAMANHO = 0.125


def _muro(lado="Direito", engastada=True, kv=None, L=4.0):
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo")])
    ed.empuxo = Empuxo(metodo="Rankine", gama=18.0, gama_sat=20.0, phi=math.radians(30.0), coesao=0.0,
                       delta=math.radians(20.0), sobrecarga=10.0, nivel_agua=None)
    m = mu.Muro(nome="M1", pontos=[(0.0, 0.0), (L, 0.0)], altura=H, altura_base=0.4, largura_base=2.0, ponta=0.3,
                espessura_topo=0.2, espessura_base=0.2, integrado=True, drenagem_eficaz=True, tensao_admissivel=200.0, lado_aterro=lado)
    ed.pavimentos[0].muros.append(m)
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("muros_malha_tamanho", TAMANHO, "edifício", ed.id))
    if engastada:
        proj.criterios.append(Criterio("muros_base_engastada", 1.0, "edifício", ed.id))
    if kv is not None:
        proj.criterios.append(Criterio("muros_kv", kv, "edifício", ed.id))
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert snap.erros == []
    return snap, m


def _no_meio(lista, parte, s=2.0):
    """As cascas da parte na faixa que contém a abscissa s (meio do muro de 4 m)."""
    return [e for e in lista if e.parte == parte and e.s[0] < s <= e.s[1]]


def _por_fileira(lista, parte, L=4.0):
    """{intervalo: (Σ n·Δs, Σ m·Δs, Σ v·Δs)/L}: a média ao longo do muro, que a estática da parte acima da seção dá
    exata (as pontas do muro são livres; a faixa do meio de um muro curto leva um pouco mais que a média, efeito de
    placa perto do engaste: até 4 % no pé com L = 4 m)."""
    saida = {}
    for e in lista:
        if e.parte == parte:
            ds = e.s[1] - e.s[0]
            acc = saida.setdefault(e.intervalo, [0.0, 0.0, 0.0])
            acc[0] += e.n * ds / L
            acc[1] += e.m * ds / L
            acc[2] += e.v * ds / L
    return saida


@pytest.mark.parametrize("lado", ["Direito", "Esquerdo"])
def test_fuste_em_balanco_sob_o_aterro(lado):
    snap, m = _muro(lado)
    sobre = esm.esforcos_do_muro(snap, ss.resolver_snapshot(snap, "Sobrecarga no aterro").cascas, m)
    empuxo = esm.esforcos_do_muro(snap, ss.resolver_snapshot(snap, "Empuxo").cascas, m)
    pp = esm.esforcos_do_muro(snap, ss.resolver_snapshot(snap, "PP").cascas, m)
    linhas = _no_meio(sobre, "fuste")
    assert len(linhas) == len({e.intervalo for e in linhas}) > 10
    assert all(e.trecho == 0 for e in sobre)
    total = sum(e.s[1] - e.s[0] for e in sobre if e.intervalo == linhas[0].intervalo)
    assert total == pytest.approx(4.0)
    for iv, (n, mm, v) in _por_fileira(sobre, "fuste").items():
        z = H - sum(iv) / 2.0
        assert v == pytest.approx(10.0 / 3.0 * z, rel=0.01, abs=0.02)
        assert mm == pytest.approx(10.0 / 3.0 * z ** 2 / 2.0, rel=0.015, abs=0.02)
        assert n == pytest.approx(0.0, abs=1e-6)
    for iv, (n, mm, v) in _por_fileira(empuxo, "fuste").items():
        z = H - sum(iv) / 2.0
        assert v == pytest.approx(6.0 * z ** 2 / 2.0, rel=0.01, abs=0.02)
        assert mm == pytest.approx(6.0 * z ** 3 / 6.0, rel=0.015, abs=0.02)
    for iv, (n, mm, v) in _por_fileira(pp, "fuste").items():
        assert n == pytest.approx(-25.0 * 0.2 * (H - sum(iv) / 2.0), rel=0.01)
        assert mm == pytest.approx(0.0, abs=1e-6)
    assert not [e for e in sobre if e.parte == "base"]          # base engastada: sem cascas de base


@pytest.mark.parametrize("lado", ["Direito", "Esquerdo"])
def test_base_sobre_o_solo_ponta_e_talao(lado):
    snap, m = _muro(lado, engastada=False, kv=500.0)
    assert cargas.balanco(snap)["PP"][0] == pytest.approx(33.0 * 4.0, rel=1e-9)
    base = _no_meio(esm.esforcos_do_muro(snap, ss.resolver_snapshot(snap, "PP").cascas, m), "base")
    e_ = 1.0 - (20.0 * 1.0 + 13.0 * 0.4) / 33.0
    s0, s1 = 33.0 / 2.0 * (1 + 6 * e_ / 2.0), 33.0 / 2.0 * (1 - 6 * e_ / 2.0)
    a, b = s0 - 10.0, (s1 - s0) / 2.0                 # σ − 10 = a + b·ξ

    def v_ponta(x):
        return a * x + b * x ** 2 / 2.0 - (13.0 if x > 0.4 else 0.0)

    def m_ponta(x):
        return a * x ** 2 / 2.0 + b * x ** 3 / 6.0 - (13.0 * (x - 0.4) if x > 0.4 else 0.0)

    assert [round(e.intervalo[0], 6) for e in base] == sorted(round(e.intervalo[0], 6) for e in base)
    assert base[0].intervalo[0] == 0.0 and base[-1].intervalo[1] == pytest.approx(2.0)
    for e in base:
        x = sum(e.intervalo) / 2.0
        assert e.v == pytest.approx(v_ponta(x), abs=0.05)
        assert e.m == pytest.approx(m_ponta(x), abs=0.03)
    # ponta: tração embaixo e cortante para cima; talão: tração em cima (peso maior que a tensão do solo)
    assert max(e.m for e in base if e.intervalo[1] <= 0.5) > 1.0
    assert min(e.m for e in base if e.intervalo[0] >= 0.5) < -0.6


def test_envoltoria_por_trecho_e_fileira():
    snap, m = _muro()
    listas = [esm.esforcos_do_muro(snap, ss.resolver_snapshot(snap, c).cascas, m)
              for c in ("Empuxo", "Sobrecarga no aterro")]
    env = esm.envoltoria(listas)
    fileiras = {e.intervalo for e in listas[0] if e.parte == "fuste"}
    assert {(x.parte, x.trecho, x.intervalo) for x in env} == {("fuste", 0, iv) for iv in fileiras}
    pe = min(env, key=lambda x: x.intervalo)
    todos = [e for lista in listas for e in lista if e.intervalo == pe.intervalo]
    assert pe.m == (min(e.m for e in todos), max(e.m for e in todos))
    assert pe.v == (min(e.v for e in todos), max(e.v for e in todos))
    # a do pé vem do empuxo (o maior momento) e fica acima da média estática 6·z³/6 (z = H − y do centro)
    z = H - sum(pe.intervalo) / 2.0
    assert pe.m[1] >= z ** 3


def test_muro_em_l_separa_os_trechos():
    """Muro em L (de (0; 0) a (4; 0) a (4; 4)): as cascas vão ao trecho delas, com as abscissas do início do trecho."""
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo")])
    m = mu.Muro(nome="M1", pontos=[(0.0, 0.0), (4.0, 0.0), (4.0, 4.0)], altura=H, altura_base=0.4, largura_base=2.0,
                ponta=0.3, espessura_topo=0.2, espessura_base=0.2, integrado=True, drenagem_eficaz=True, tensao_admissivel=200.0)
    ed.pavimentos[0].muros.append(m)
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("muros_base_engastada", 1.0, "edifício", ed.id))
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    es = esm.esforcos_do_muro(snap, ss.resolver_snapshot(snap, "PP").cascas, m)
    por = {k: [e for e in es if e.trecho == k] for k in (0, 1)}
    assert len(por[0]) == len(por[1]) > 0
    for k in (0, 1):
        assert min(e.s[0] for e in por[k]) == pytest.approx(0.0, abs=0.15)
        assert max(e.s[1] for e in por[k]) == pytest.approx(4.0, abs=0.15)


@pytest.mark.parametrize("lado", ["Direito", "Esquerdo"])
def test_muro_em_l_com_base_trecho_pela_malha_e_simetria(lado):
    """Muro em L de (0; 0) a (4; 0) a (4; 4), base sobre o solo (aterro à direita: talão do lado de fora do vértice).
    Cada casca vai ao trecho em que a malha a montou (antes, as cascas da base junto ao vértice iam ao prolongamento do
    outro trecho, com s além de 4 e a direção da seção errada), e s fica entre 0 e 4. O L é simétrico pela reta x + y = 4 (a reflexão leva um trecho no outro, com o aterro do
    mesmo lado), então a envoltória do empuxo por fileira é a mesma nos dois trechos."""
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo")])
    ed.empuxo = Empuxo(metodo="Rankine", gama=18.0, gama_sat=20.0, phi=math.radians(30.0), coesao=0.0,
                       delta=math.radians(20.0), sobrecarga=10.0, nivel_agua=None)
    m = mu.Muro(nome="M1", pontos=[(0.0, 0.0), (4.0, 0.0), (4.0, 4.0)], altura=H, altura_base=0.4, largura_base=2.0,
                ponta=0.3, espessura_topo=0.2, espessura_base=0.2, integrado=True, drenagem_eficaz=True, tensao_admissivel=200.0,
                lado_aterro=lado)
    ed.pavimentos[0].muros.append(m)
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("muros_malha_tamanho", 0.25, "edifício", ed.id))
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert snap.erros == []
    es = esm.esforcos_do_muro(snap, ss.resolver_snapshot(snap, "Empuxo").cascas, m)
    for e in es:
        assert 0.0 <= e.s[0] <= e.s[1] <= 4.0
    assert len([e for e in es if e.trecho == 0]) == len([e for e in es if e.trecho == 1])
    env = {(x.parte, x.trecho, x.intervalo): x for x in esm.envoltoria([es])}
    for (parte, k, iv), x in env.items():
        if k == 0:
            y = env[(parte, 1, iv)]
            assert x.m == pytest.approx(y.m, abs=1e-6)
            assert x.v == pytest.approx(y.v, abs=1e-6)
            assert x.n == pytest.approx(y.n, abs=1e-6)
