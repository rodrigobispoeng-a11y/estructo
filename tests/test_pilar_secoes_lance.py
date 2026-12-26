"""U.9c — seções de verificação do lance e combinação que governa (D-226).

Oráculos: a esbeltez, o αb, a dispensa e a curvatura aproximada aplicados à mão (contas no próprio teste, NBR
6118:2023 15.8.2, 15.8.3.3.2 e 11.3.3.4.3); a montagem das seções com números dados (regras da D-226 aplicadas à
mão); e uma propriedade independente do código: com o mesmo N e a mesma direção, o momento maior tem aproveitamento
maior, logo a combinação de momentos 1,5 vezes maiores governa o topo e a base.
"""
import math

import pytest

from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
from estructo.concreto.secao.elu import (
    aproveitamento_n_constante,
    aproveitamentos_n_constante,
)
from estructo.pilares.contrato import EsforcoPilar, LancePilar
from estructo.pilares.obliqua import METODO_CURVATURA
from estructo.pilares.pilar_padrao import ForaDoDominio
from estructo.pilares.secoes_lance import (
    BASE,
    ENVOLTORIA_MINIMA,
    INTERMEDIARIA,
    MAXIMO_1A_ORDEM,
    TOPO,
    DirecaoLance,
    analisar_lance_pilar_padrao,
    secoes_da_combinacao,
    verificar_secoes_lance,
)

B, H = 0.20, 0.50          # B em x, H em y: o momento Mx do núcleo tem altura H


def secao():
    return SecaoConcreto.retangular(Concreto(30), B, H, [Barra(x, y, 20.0) for x in (-0.06, 0.06)
                                                         for y in (-0.21, -0.07, 0.07, 0.21)])


def lance(le=3.0):
    return LancePilar("L1", 3.0, 0.0, le, le, secao())


def esforcos(comb, fator=1.0, n_topo=950.0, n_base=1000.0):
    # rotação 0: Mx do núcleo = −Mx global, My do núcleo = +My global (contrato.EsforcoPilar.no_nucleo)
    return [EsforcoPilar("P1", "L1", "topo", 3.0, comb, N=n_topo, Mx=-40.0 * fator, My=5.0 * fator),
            EsforcoPilar("P1", "L1", "base", 0.0, comb, N=n_base, Mx=20.0 * fator, My=3.0 * fator)]


def test_secoes_do_lance_a_mao():
    """Núcleo: Mx topo 40, base −20 (curvatura dupla); My topo 5, base 3; N topo 950, base 1000; ℓe = 3 m.

    Nd = 1000 kN, fcd = 30 000/1,4 = 21 428,6 kPa, Ac = 0,10 m².
    Direção x (Mx, h = 0,50): λ = 3·√12/0,50 = 20,78; M1d,mín = 1000·(0,015 + 0,03·0,50) = 30; M_A = 40 ≥ 30, logo
      αb = 0,6 + 0,4·(−20/40) = 0,40; e1/h = 40/1000/0,5 = 0,08; λ1 = (25 + 12,5·0,08)/0,40 = 65 → dispensa;
      Md,tot,x = M1d,A = 40 (hipótese conservadora da D-226 para a direção dispensada).
    Direção y (My, h = 0,20): λ = 3·√12/0,20 = 51,96; M1d,mín = 1000·(0,015 + 0,006) = 21 > M_A = 5 → αb = 1
      (caso d); λ1 = 35 (piso) → 2ª ordem; ν = 1000/(0,10·21 428,6) = 0,4667;
      1/r = mín(0,005/(0,20·0,9667), 0,005/0,20) = mín(0,02586; 0,025) = 0,025; M2 = 1000·3²/10·0,025 = 22,5;
      Md,tot,y = 1·21 + 22,5 = 43,5.
    Envoltória mínima: Mxx = 30 (x sem 2ª ordem); Myy = 21 + 22,5 = 43,5 (αb = 1, mínimos nos dois extremos)."""
    secoes, _ = analisar_lance_pilar_padrao(lance(), esforcos("C1"), 0.0, metodo=METODO_CURVATURA,
                                            n_pontos_envoltoria=8, verificar=False)
    por = {}
    for s in secoes:
        por.setdefault(s.estacao, []).append(s)
    (t,), (b,) = por[TOPO], por[BASE]
    assert (t.n, t.mx, t.my) == pytest.approx((950.0, 40.0, 5.0))
    assert (b.n, b.mx, b.my) == pytest.approx((1000.0, -20.0, 3.0))
    assert sorted(s.n for s in por[INTERMEDIARIA]) == [950.0, 1000.0]
    for s in por[INTERMEDIARIA]:
        assert (s.mx, s.my) == pytest.approx((40.0, 43.5))
    env = por[ENVOLTORIA_MINIMA]
    assert len(env) == 16 and {s.n for s in env} == {950.0, 1000.0}
    for s in env:
        assert (s.mx / 30.0) ** 2 + (s.my / 43.5) ** 2 == pytest.approx(1.0)
    assert max(s.mx for s in env) == pytest.approx(30.0) and max(s.my for s in env) == pytest.approx(43.5)
    assert MAXIMO_1A_ORDEM not in por


def test_combinacao_que_governa():
    """C2 tem os momentos de C1 vezes 1,5 com os mesmos N: no topo e na base (mesmo N, mesma direção) governa C2.
    A governante de cada estação é a de maior aproveitamento, igual ao da chamada isolada."""
    _, r = analisar_lance_pilar_padrao(lance(), esforcos("C1") + esforcos("C2", 1.5), 0.0,
                                       metodo=METODO_CURVATURA, n_pontos_envoltoria=8)
    gov = r.por_estacao()
    assert gov[TOPO].secao.combinacao == "C2" and gov[BASE].secao.combinacao == "C2"
    g = r.governante()
    assert g.aproveitamento == max(v.aproveitamento for v in r.verificadas)
    assert g.aproveitamento == pytest.approx(aproveitamento_n_constante(secao(), g.secao.n, g.secao.mx, g.secao.my))
    assert r.ok == all(v.aproveitamento <= 1.0 for v in r.verificadas)


def test_secoes_com_carga_no_vao_e_metodo_geral():
    """Regras da D-226 com números dados (à mão):
    x: extremos 10 e 10, M1d,A = 12 (com o mínimo), Md,tot = 20 → M2 = 8; vão 18 → máximo de 1ª ordem 18 + 8 = 26;
       método geral nos extremos 8,44 (topo, menor que 10: fica 10) e −13 (base, maior: fica −13);
    y: extremos −4 e 2 (sinal do M1d,A negativo), Md,tot 9, sem vão → no máximo de 1ª ordem entra −9."""
    dx = DirecaoLance(10.0, 10.0, 12.0, 20.0, m_vao=18.0, m_topo_geral=8.44, m_base_geral=-13.0)
    dy = DirecaoLance(-4.0, 2.0, 4.0, 9.0)
    ss = secoes_da_combinacao("C1", n_topo=500.0, n_base=500.0, dir_x=dx, dir_y=dy)
    por = {s.estacao: s for s in ss}
    assert len(ss) == 4                                   # N igual: uma intermediária e um máximo de 1ª ordem
    assert (por[TOPO].mx, por[TOPO].my) == pytest.approx((10.0, -4.0))
    assert (por[BASE].mx, por[BASE].my) == pytest.approx((-13.0, 2.0))
    assert (por[INTERMEDIARIA].mx, por[INTERMEDIARIA].my) == pytest.approx((20.0, -9.0))
    assert (por[MAXIMO_1A_ORDEM].mx, por[MAXIMO_1A_ORDEM].my) == pytest.approx((26.0, -9.0))
    # vão com momento negativo: M2 soma no mesmo sentido (−18 − 8)
    dxn = DirecaoLance(10.0, 10.0, 12.0, 20.0, m_vao=-18.0)
    s = next(s for s in secoes_da_combinacao("C1", n_topo=500.0, n_base=500.0, dir_x=dxn, dir_y=dy)
             if s.estacao == MAXIMO_1A_ORDEM)
    assert s.mx == pytest.approx(-26.0)


def test_tracao_recusas_e_varredura_unica():
    # combinação de tração: sem 2ª ordem nem envoltória mínima; intermediária com o maior momento de 1ª ordem
    ss, _ = analisar_lance_pilar_padrao(lance(), esforcos("T", n_topo=-200.0, n_base=-150.0), 0.0,
                                        metodo=METODO_CURVATURA, verificar=False)
    assert {s.estacao for s in ss} == {TOPO, BASE, INTERMEDIARIA}
    for s in (s for s in ss if s.estacao == INTERMEDIARIA):
        assert (s.mx, s.my) == pytest.approx((40.0, 5.0))
    # λ > 90 numa direção: o pilar-padrão recusa (fica para o método geral)
    with pytest.raises(ForaDoDominio):
        analisar_lance_pilar_padrao(lance(le=6.0), esforcos("C1"), 0.0, metodo=METODO_CURVATURA, verificar=False)
    # topo sem base: recusa
    with pytest.raises(ValueError):
        analisar_lance_pilar_padrao(lance(), esforcos("C1")[:1], 0.0, metodo=METODO_CURVATURA, verificar=False)
    # a varredura única dá o mesmo que as chamadas isoladas
    pts = [(30.0, 0.0), (0.0, 20.0), (-25.0, 12.0), (0.0, 0.0)]
    s = secao()
    assert aproveitamentos_n_constante(s, 800.0, pts) == pytest.approx(
        [aproveitamento_n_constante(s, 800.0, mx, my) for mx, my in pts])
    assert all(math.isinf(u) for u in aproveitamentos_n_constante(s, 1e6, pts))


def test_verificar_secoes_agrupa_por_n():
    dx, dy = DirecaoLance(30.0, -10.0, 30.0, 30.0), DirecaoLance(5.0, 5.0, 21.0, 25.0)
    ss = secoes_da_combinacao("C1", n_topo=900.0, n_base=950.0, dir_x=dx, dir_y=dy)
    r = verificar_secoes_lance(secao(), ss)
    for v in r.verificadas:
        assert v.aproveitamento == pytest.approx(aproveitamento_n_constante(secao(), v.secao.n, v.secao.mx,
                                                                            v.secao.my))


def test_carga_no_vao_pelo_contrato_e_dominio():
    """Intermediária na meia altura com Mx global −50 (núcleo +50) e My 4 (= (5 + 3)/2, na reta dos extremos).
    x: a reta entre topo 40 e base −20 dá 10 no meio; 50 ≠ 10 → carga no lance em x, αb = 1 (15.8.2 b);
       λ = 20,78 < λ1 = 25 + 12,5·0,08 = 26 → dispensa; Md,tot,x = M1d,A = 40, M2 = 0 → máximo de 1ª ordem 50 + 0 = 50.
    y: sem carga (na reta); Md,tot,y = 43,5 (conta do primeiro teste) → no máximo de 1ª ordem entra 43,5."""
    vao = EsforcoPilar("P1", "L1", "intermediaria", 1.5, "C1", N=975.0, Mx=-50.0, My=4.0)
    ss, _ = analisar_lance_pilar_padrao(lance(), [*esforcos("C1"), vao], 0.0, metodo=METODO_CURVATURA,
                                        n_pontos_envoltoria=4, verificar=False)
    mx1 = [s for s in ss if s.estacao == MAXIMO_1A_ORDEM]
    assert len(mx1) == 2
    for s in mx1:
        assert (s.mx, s.my) == pytest.approx((50.0, 43.5))
    # fora do domínio da 15.8.3.3.5: armadura assimétrica e seção não retangular
    assim = SecaoConcreto.retangular(Concreto(30), B, H, [Barra(x, y, 20.0) for x in (-0.06, 0.06)
                                                          for y in (-0.21, 0.21)] + [Barra(0.0, 0.21, 20.0)])
    circ = SecaoConcreto.circular(Concreto(30), 0.40, [Barra(0.15 * math.cos(k * math.pi / 3),
                                                             0.15 * math.sin(k * math.pi / 3), 20.0) for k in range(6)])
    for s in (assim, circ):
        with pytest.raises(ForaDoDominio):
            analisar_lance_pilar_padrao(LancePilar("L1", 3.0, 0.0, 3.0, 3.0, s), esforcos("C1"), 0.0,
                                        metodo=METODO_CURVATURA, verificar=False)
