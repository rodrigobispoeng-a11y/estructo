"""U.11d2 (D-4530): faixas da 15.9.3 do pilar «Discretizado» com os esforços de cada lâmina no pórtico.

Oráculo do pórtico, à mão: U de alma 1,60 × 0,20 e abas 0,80 × 0,20 (lâminas L1 = 1,60 × 0,20; L2 = L3 = 0,60 × 0,20),
H = 3,0 m, base engastada, força P = 100 kN em +y no topo (eixo de simetria da U: sem torção).
A = 0,32 + 2·0,12 = 0,56; eixo da alma em v = 0,10 e das abas em 0,50: centroide (0,32·0,10 + 0,24·0,50)/0,56 = 19/70 m;
d1 = 0,10 − 19/70 = −6/35 e d2 = 0,50 − 19/70 = 8/35.
I = Σ Iᵢ próprios em v = 1,6·0,2³/12 + 2·0,2·0,6³/12 = 0,0010667 + 0,0072 = 0,0082667; S = Σ Aᵢ·dᵢ² = 0,32·(6/35)² +
0,24·(8/35)² = 0,0094041 + 0,0125388 = 0,0219429.
Lâminas ligadas só no topo e na base por corpos rígidos (D-363). Com a curvatura de todas igual a κ(z), linear:
- equilíbrio: E·I·κ(z) + M_N = P·(H − z), M_N = Σ Nᵢ·dᵢ constante na altura (não há ligação no meio);
- giro do topo θ = H·(κt + κb)/2 e alongamento relativo das lâminas = θ·dᵢ: |Nᵢ| = E·Aᵢ·dᵢ·θ/H, M_N = E·S·(κt + κb)/2.
Somando o topo e a base: E·I·(κt + κb) + E·S·(κt + κb) = P·H, logo M_N = P·H·S/(2·(I + S)) e |Nᵢ| = P·H·Aᵢ·dᵢ/(2·(I + S)).
E·I·κt = −M_N e E·I·κb = P·H − M_N; cada lâmina leva Iᵢ/I disso.
Pela seção inteira (Navier), a base teria o dobro de Nᵢ e o topo, com momento resultante nulo, nada.
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.analitico import combinacoes as cbn
from estructo.analitico import portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Pavimento
from estructo.modelo import elementos as el
from estructo.pilares import dimensionamento as dm
from estructo.pilares import pilar_parede as pp
from estructo.pilares.contrato import EsforcoLamina, EsforcoPilar
from estructo.pilares.laminas import laminas_da_secao, laminas_do_pilar
from estructo.pilares.opcoes import OpcoesPilar
from tests.test_pilar_parede_discretizado_u11d import TESTE, _com_carga
from tests.test_portico_espacial import _pilar, _projeto

H, P = 3.0, 100.0
ABAS = [(1.6, 0.2), (0.8, 0.2), (0.8, 0.2)]
A = {"L1": 0.32, "L2": 0.12, "L3": 0.12}
D = {"L1": -6 / 35, "L2": 8 / 35, "L3": 8 / 35}
I_V = {"L1": 1.6 * 0.2 ** 3 / 12, "L2": 0.2 * 0.6 ** 3 / 12, "L3": 0.2 * 0.6 ** 3 / 12}
I, S = sum(I_V.values()), sum(A[k] * D[k] ** 2 for k in A)
M_N = P * H * S / (2 * (I + S))


def _u(parede="Discretizado", angulo=0.0):
    proj, ed = _projeto([Pavimento("Fundação", 0.0, H, "Fundação"), Pavimento("Cobertura", H, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    p = _pilar(ed, "P1", 0.0, 0.0, 0.2, 0.2, fund, fund, forma="Em U")
    for lc in p.lances:
        el.definir_abas(p, lc, ABAS)
    p.pilar_parede, p.angulo = parede, angulo
    return proj, ed, p


def _esforcos(proj, ed, **carga):
    snap = _com_carga(portico.gerar(proj, ed), **carga)
    return cbn.esforcos_de_pilares(snap, {"Teste": ss.resolver_snapshot(snap, "Teste")}, [TESTE])


def _elu(esforcos, n_mais=0.0):
    """As mesmas forças como combinação de ELU, com `n_mais` kN de compressão repartidos pela área (carga centrada)."""
    return [replace(e, estado_limite="ELU", N=e.N + n_mais, laminas=e.laminas and tuple(
        replace(x, estado_limite="ELU", N=x.N + n_mais * A[x.lamina] / 0.56) for x in e.laminas)) for e in esforcos]


def test_faixas_de_uma_lamina_pela_figura_15_5():
    """Lâmina 1,20 × 0,20 (faixas de 0,60), N = 600, M_plano = 60, M_fora = 12: n_d(s) = 500 + 12·60·s/1,2³ =
    500 + 416,667·s kN/m; faixa [0; 0,6]: 300 + 416,667·0,18 = 375; a outra, 225 kN. Myid = −12·0,60/1,20 = −6 kN·m
    (M_fora > 0 comprime a face −2). Com o fator 1,25, tudo × 1,25."""
    (lam,) = laminas_da_secao("Retangular", 1.2, 0.2)
    e = EsforcoLamina("P", "L", "L1", "topo", 3.0, "C1", N=600.0, M_plano=60.0, M_fora=12.0)
    fs = pp.esforcos_das_faixas_por_lamina([lam], {"L1": e})
    assert [f.n for f in fs] == pytest.approx([225.0, 375.0]) and [f.m for f in fs] == pytest.approx([-6.0, -6.0])
    assert [f.n for f in pp.esforcos_das_faixas_por_lamina([lam], {"L1": e}, 1.25)] == pytest.approx([281.25, 468.75])


@pytest.mark.parametrize("angulo", [0.0, math.radians(30.0)])
def test_flexao_pura_da_as_faixas_da_secao_inteira(angulo):
    """Momento no topo: curvatura uniforme, a seção trabalha inteira (Navier) e as duas repartições são a mesma, com os
    sinais do núcleo; vale para qualquer ângulo do pilar."""
    proj, ed, p = _u(angulo=angulo)
    lams = laminas_do_pilar(p, p.lances[0])
    for e in _esforcos(proj, ed, momento=(70.0, 100.0, 0.0)):
        inteira = pp.esforcos_das_faixas(lams, *e.no_nucleo(math.degrees(angulo)))
        lamina = pp.esforcos_das_faixas_por_lamina(lams, {x.lamina: x for x in e.laminas})
        assert [f.n for f in lamina] == pytest.approx([f.n for f in inteira], rel=1e-4, abs=1e-4)
        assert [f.m for f in lamina] == pytest.approx([f.m for f in inteira], rel=1e-4, abs=1e-4)
        assert max(abs(f.m) for f in inteira) > 0.5


def test_forca_no_topo_as_laminas_do_portico_nao_sao_as_da_secao_inteira():
    proj, ed, _p = _u()
    por = {e.estacao: e for e in _esforcos(proj, ed, forca=(0.0, P, 0.0))}
    assert (por["topo"].Mx, por["topo"].My) == pytest.approx((0.0, 0.0), abs=1e-6)
    for est, soma in (("topo", -M_N), ("base", P * H - M_N)):
        lam = {x.lamina: x for x in por[est].laminas}
        for k in A:                                     # a força em +y comprime o lado +v
            assert lam[k].N == pytest.approx(P * H * A[k] * D[k] / (2 * (I + S)), rel=1e-3), (est, k)
            momento = lam[k].M_plano if k != "L1" else -lam[k].M_fora
            assert momento == pytest.approx(soma * I_V[k] / I, rel=1e-3), (est, k)


def test_demandas_do_lance_com_as_forcas_da_lamina_e_a_tracao():
    """Com a força P e sem carga vertical, a alma inteira (faixas L1) fica tracionada: N1 = −P·H·0,32·(6/35)/(2·(I + S)) =
    −272,4 kN, 90,8 em cada uma das 3 faixas de 0,533 m. Pela seção inteira, essa tração não virava demanda de faixa."""
    proj, ed, p = _u()
    es = _elu(_esforcos(proj, ed, forca=(0.0, P, 0.0)))
    lance = p.lances[-1]
    loc = dm.efeitos_localizados(p, lance, H)
    def faixas(opcoes):
        return dm.demandas_das_faixas(p, lance, es, loc, 30000 / 1.4, H, opcoes, 30.0)
    novas = faixas(OpcoesPilar())
    alma = [d.faixa for d in novas if d.faixa.lamina == "L1"]
    n1 = -P * H * 0.32 * (6 / 35) / (2 * (I + S))
    assert n1 == pytest.approx(-272.4, abs=0.05)
    assert len(alma) == 6 and all(f.ni == pytest.approx(n1 / 3, rel=1e-3) and f.dispensada for f in alma)
    assert all(d.faixa.ni > 0.0 for d in faixas(OpcoesPilar(faixas_do_portico=False)))
    # aba (uma faixa de 0,60): o N da lâmina, metade do da seção inteira na base
    aba = [d.faixa.ni for d in novas if d.faixa.lamina == "L2"]
    assert aba == pytest.approx([P * H * 0.12 * (8 / 35) / (2 * (I + S))], rel=1e-3)


def test_barra_unica_e_no_interno_ficam_com_a_secao_inteira():
    proj, ed, p = _u("Não")
    es = _elu(_esforcos(proj, ed, forca=(0.0, P, 0.0)))
    assert all(e.laminas is None for e in es)
    assert dm._combinacoes_por_lamina(p, p.lances[-1], es, OpcoesPilar()) == {}
    proj, ed, p = _u()
    es = _elu(_esforcos(proj, ed, forca=(0.0, P, 0.0)))
    assert set(dm._combinacoes_por_lamina(p, p.lances[-1], es, OpcoesPilar())) == {"T"}
    assert dm._combinacoes_por_lamina(p, p.lances[-1], es, OpcoesPilar(faixas_do_portico=False)) == {}
    meio = replace(es[0], estacao="intermediaria", cota=1.5)
    assert dm._combinacoes_por_lamina(p, p.lances[-1], [*es, meio], OpcoesPilar()) == {}


def test_n_quase_permanente_vai_pela_area_da_lamina():
    """D-3512 por lâmina: a faixa com λ > 90 leva a fluência do N quase permanente da lâmina dela. Duas lâminas de
    1,20 × 0,10 (faixas de 0,30), ℓ = 3,0 (λ = 103,9): com N_qp = 400 na L1, cada faixa dela tem 400/4 = 100 kN, o
    mesmo que uma lâmina sozinha com N_qp = 400."""
    from estructo.pilares.laminas import LaminaPilar
    lams = [LaminaPilar("L1", 0.0, 0.0, 1.2, 0.0, 0.10), LaminaPilar("L2", 0.05, 0.05, 0.05, 1.25, 0.10)]
    es = {k: EsforcoLamina("P", "L", k, "topo", 3.0, "C1", N=600.0) for k in ("L1", "L2")}
    kw = dict(nm1r=True, fluencia_phi=2.5, fck=30.0)
    def md(quais, n_qp):
        fs = pp.esforcos_das_faixas_por_lamina(quais, es)
        ver = pp.dispensa_efeitos_localizados(quais, 3.0)
        return {(f.lamina, f.indice): f.md_tot for f in pp.segunda_ordem_das_faixas(fs, fs, ver, 3e4 / 1.4, 3.0,
                                                                                   n_qp=n_qp, **kw)}
    duas, sozinha = md(lams, {"L1": 400.0, "L2": 100.0}), md(lams[:1], 400.0)
    assert duas["L1", 1] == pytest.approx(sozinha["L1", 1]) and duas["L2", 1] < duas["L1", 1]


@pytest.mark.lento
def test_pilar_em_u_dimensionado_por_lamina():
    """O lance inteiro com N = 3000 e P = 500 kN: o arranjo escolhido passa em todas as faixas com os esforços das lâminas, e o
    escolhido só pela seção inteira (o de antes) não passa nelas."""
    proj, ed, p = _u()
    p.cobrimento = 0.03
    es = _elu(_esforcos(proj, ed, forca=(0.0, 500.0, 0.0)), n_mais=3000.0)
    (r,) = dm.dimensionar_pilares(ed, es, opcoes=OpcoesPilar()).values()
    (antes,) = dm.dimensionar_pilares(ed, es, opcoes=OpcoesPilar(faixas_do_portico=False)).values()
    assert r.ok and antes.ok and not antes.faixas
    assert {d.faixa.lamina for d in r.faixas} == {"L1", "L2", "L3"}
    filtro = dm.filtro_do_lance(p, es[0].lance, r.faixas, r.escolha.secao.concreto)
    assert filtro(r.escolha.secao) is None
    assert "15.9.3" in filtro(antes.escolha.secao)


def _dimensionar(forma, abas, n=900.0, t=0.0, h=3.0, **opcoes):
    """Pilar «Discretizado» com N centrado repartido pela área das lâminas e, na combinação, o momento torsor `t`."""
    from tests.test_pilar_dimensionamento_modelo import _modelo
    ed, p, pav = _modelo(forma, abas=abas)
    p.cobrimento, p.pilar_parede = 0.03, "Discretizado"
    lams = laminas_do_pilar(p, p.lance(pav.id))
    area = sum(x.area for x in lams)
    es = [EsforcoPilar(p.id, pav.id, est, z, "C1", N=n, T=t, laminas=tuple(
        EsforcoLamina(p.id, pav.id, x.id, est, z, "C1", N=n * x.area / area) for x in lams))
        for est, z in (("base", 0.0), ("topo", h))]
    return dm.dimensionar_pilares(ed, es, opcoes=OpcoesPilar(**opcoes))[(p.id, pav.id)]


def test_t_que_nao_e_pilar_parede_fica_sem_segunda_ordem_localizada():
    """T de abas 0,80 × 0,20: mesa de 0,80 = 4 × 0,20, não é pilar-parede (14.4.2.4), com λi = 3,46·3,0/0,20 = 51,9 ≥ 35 na mesa.
    As faixas entram só com o M1d,mín: Md,tot = Ni·(0,015 + 0,03·0,20) = 0,021·Ni. Com ℓ = 5,4 m (λ = 93,5), sem recusa."""
    for h in (3.0, 5.4):
        r = _dimensionar("Em T", [(0.8, 0.2), (0.8, 0.2)], h=h)
        assert not isinstance(r, Exception), r
        assert r.ok and not r.localizados.pilar_parede and not r.localizados.dispensa and not r.efeito_localizado
        assert r.faixas and all(d.faixa.md_tot == pytest.approx(0.021 * d.faixa.ni) for d in r.faixas)


def test_torcao_descontada_nas_faixas_das_laminas():
    """D-4531: com T = 40 kN·m, a Asl de torção sai das barras também nas faixas e o lance atende sem a pendência."""
    r = _dimensionar("Em L", [(0.8, 0.2), (0.8, 0.2)], n=1500.0, t=40.0)
    assert r.torcao_no_arranjo and r.faixas and r.faixas_sem_torcao and r.ok, r.pendencias
    # sem as faixas do pórtico, o lance também atende: a mudança não cria pendência
    assert _dimensionar("Em L", [(0.8, 0.2), (0.8, 0.2)], n=1500.0, t=40.0, faixas_do_portico=False).ok


def test_torcao_com_a_faixa_governando_o_arranjo():
    """L 0,80 × 0,20 com N = 1500 kN, 1400 kN deles passados da L1 para a L2, e T = 40 kN·m só em C1. O arranjo sai das faixas
    (a seção inteira pede menos) e, com a Asl da torção descontada à parte das barras, cada faixa de cada combinação passa."""
    from estructo.pilares.transversal_poligonal import secao_sem_torcao_poligonal
    from tests.test_pilar_dimensionamento_modelo import _modelo
    ed, p, pav = _modelo("Em L", abas=[(0.8, 0.2), (0.8, 0.2)])
    p.cobrimento, p.pilar_parede = 0.03, "Discretizado"
    lams = laminas_do_pilar(p, p.lance(pav.id))
    area = sum(x.area for x in lams)
    es = [EsforcoPilar(p.id, pav.id, est, z, c, N=1500.0, T=t, laminas=tuple(
        EsforcoLamina(p.id, pav.id, x.id, est, z, c, N=1500.0 * x.area / area + d, M_plano=s * 20.0, M_fora=s * 3.0)
        for x, d in zip(lams, (-1400.0, 1400.0), strict=True)))
        for c, t in (("C1", 40.0), ("C2", 0.0)) for est, z, s in (("base", 0.0, 1), ("topo", 3.0, -1))]
    (r,) = dm.dimensionar_pilares(ed, es, opcoes=OpcoesPilar()).values()
    (inteira,) = dm.dimensionar_pilares(ed, es, opcoes=OpcoesPilar(faixas_do_portico=False)).values()
    assert r.ok and r.faixas_sem_torcao and set(r.torcao_no_arranjo) == {"C1"}
    assert r.escolha.arranjo.area > 1.2 * inteira.escolha.arranjo.area
    sec = r.escolha.secao
    filtro = dm.filtro_do_lance(p, pav.id, r.faixas, sec.concreto)
    for d in r.faixas:
        s = secao_sem_torcao_poligonal(sec, *r.torcao_no_arranjo["C1"]) if d.combinacao == "C1" else sec
        assert pp.primeira_falha_das_faixas(filtro.laminas, filtro._barras(s), (d,), filtro.concreto)[0] is None


def test_filtro_com_torcao_desconta_so_na_combinacao_dela():
    """Lâmina 0,60 × 0,20 (uma faixa), 4 φ20 e tração de 400 kN: 4·3,1416·43,478 = 546,4 kN resistem. Com a torção
    consumindo metade da área, 273,2 kN não resistem, e só na combinação que tem torção."""
    from estructo.concreto.secao.geometria import Barra, SecaoConcreto
    from estructo.concreto.secao.materiais import Concreto
    (lam,) = laminas_da_secao("Retangular", 0.6, 0.2)
    conc = Concreto(30.0)
    sec = SecaoConcreto.retangular(conc, 0.6, 0.2, [Barra(x, y, 20.0) for x in (-0.25, 0.25) for y in (-0.06, 0.06)])
    faixa = pp.SegundaOrdemFaixa("L1", 1, 0.6, 0.2, 0.0, 0.0, -400.0, 0.0, 0.0, 1.0, True, 0.0)
    filtro = dm.FiltroFaixas([lam], (pp.DemandaFaixa("A", faixa), pp.DemandaFaixa("B", faixa)), conc, 0.0)
    assert filtro(sec) is None

    def metade(secao, fator):
        return replace(secao, barras=[replace(b, bitola_mm=b.bitola_mm * fator ** 0.5) for b in secao.barras])
    com = filtro.com_torcao({"B": (0.5,)}, metade)
    assert "(B; 15.9.3)" in com(sec) and com.ultima == 1 and "(B; 15.9.3)" in com.previa(sec)
    assert filtro(sec) is None and filtro.ultima is None


def test_sem_lamina_o_contrato_nao_muda():
    assert EsforcoPilar("P", "L", "topo", 3.0, "C1").laminas is None
