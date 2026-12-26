"""NLFG.1 (VI.12, D-2271): pórtico com não linearidade física e geométrica (`analitico.nlfg`).

Oráculos:

1. Pilar elástico em balanço (sem armadura: rigidez do modelo), P = 560 kN e H = 8,4 kN de cálculo no topo, L = 3 m,
   EI = 9447,1 kN·m² (`test_estabilidade_favt`). Solução exata da viga-coluna (Timoshenko e Gere, Theory of Elastic
   Stability, 2.ª ed., cap. 1): M_base = H·tan(kL)/k, k² = P/(γf3·EI) (ações ÷ γf3 e efeitos × γf3, 15.3.1).
2. EI da viga pela conta à mão: seção 20 × 50, fck 30, As = 8 cm² a d = 45 cm, N = 0, encurtamento do topo 1,0 ‰.
   Parábola com pico 1,1·fcd = 1,1·30000/1,4 = 23571 kPa e ε2 = 2 ‰: C = 23571·0,20·x·(5/12), braço do topo 0,35·x
   (∫ξσ/∫σ = 0,65). Aço elástico: T = 8e-4·210e6·1e-3·(0,45 − x)/x. Equilíbrio 1964,3·x² + 168·x − 75,6 = 0:
   x = 0,15803 m; σs = 388 MPa (< 434,8); T = 310,4 kN; M = 310,4·(0,45 − 0,0553) = 122,5 kN·m;
   1/r = 1e-3/0,15803 = 6,328e-3 1/m; EI = 19 360 kN·m².
3. Pilar armado em flexão composta oblíqua: balanço de L = 3 m com momentos no topo = metade da barra biapoiada de 6 m com
   momentos iguais nas pontas, pelo método geral de `pilares.metodo_geral_obliquo` (integração da curvatura nó a nó,
   outra formulação, já conferida com a literatura). Tolerância 2 %, fixada antes de rodar.
4. Rigidez de três barras de pilar da sonda EST-TEMP-SONDA no Pórtico NLFG do TQS V25 (24/12/2026, D-2744): 20 × 50, C30,
   6 φ 10 a 4 cm das faces; (N, My, Mz) característicos no meio da barra e (EIy, EIz) lidos do TQS, em tf e m. Tolerância
   3 %: o TQS guarda E em tf/m² com 1 tf = 10 kN (D-2600), 1,97 % abaixo.
"""
import math
from dataclasses import replace

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import nlfg
from estructo.concreto.secao.geometria import Barra, SecaoConcreto
from estructo.concreto.secao.materiais import Concreto
from estructo.fundacoes.blocos import cargas as cb
from estructo.pilares.metodo_geral_obliquo import LeiSecao2D, analisar_barra_obliqua
from test_estabilidade_favt import COMB, EI, L, _modelo

pytestmark = pytest.mark.usefixtures("segunda_ordem_modulo_norma_antes_d2600")


def _bitola(area):
    return 1000 * math.sqrt(4 * area / math.pi)


def _armadura(b, h, d_linha, area, nx, ny):
    """Barras no contorno de um retângulo b (x) por h (y)."""
    x, y = b / 2 - d_linha, h / 2 - d_linha
    pontos = {(round(-x + 2 * x * i / (nx - 1), 6), round(s * y, 6)) for i in range(nx) for s in (-1, 1)}
    pontos |= {(round(s * x, 6), round(-y + 2 * y * i / (ny - 1), 6)) for i in range(ny) for s in (-1, 1)}
    return [Barra(px, py, _bitola(area)) for px, py in sorted(pontos)]


# --- subdivisão -------------------------------------------------------------------------------------------------------
def test_subdivisao_nao_muda_o_elastico():
    s, res = _modelo()
    d, dona = nlfg.subdividir(s, nlfg.CriteriosNLFG())
    assert len(d.barras) == 6 and set(dona.values()) == {s.barras[0].id}          # 3 m em pedaços de 0,5 m
    topo = max(s.nos, key=lambda n: n.z).id
    r2 = cm.resolver_casos(d)
    for caso, r in res.items():
        assert r2[caso].deslocamentos[topo] == pytest.approx(r.deslocamentos[topo], rel=1e-8, abs=1e-12)


def test_desaprumo_desloca_os_nos_com_a_cota():
    s, _ = _modelo()
    d, _ = nlfg.subdividir(s, nlfg.CriteriosNLFG(desaprumo_x=1 / 300))
    z0 = min(n.z for n in s.nos)
    x = {round(n.z - z0, 6): n.x for n in d.nos}
    assert x[3.0] - x[0.0] == pytest.approx(0.01) and x[1.5] - x[0.0] == pytest.approx(0.005)


# --- oráculo 1 --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("gama_f3", [1.0, 1.1])
@pytest.mark.norma("NBR 6118", "15.3.1")
def test_pilar_elastico_contra_a_viga_coluna(gama_f3):
    s, _ = _modelo(M=0.0)
    r = nlfg.analisar(s, [COMB], lambda _s, _b, _o: None, nlfg.CriteriosNLFG(gama_f3=gama_f3))
    c = r.combinacoes[0]
    assert c.erro is None and not c.rigidez and any("NLFG-SEM-ARMADURA" in a for a in r.avisos)
    k = math.sqrt(560.0 / (gama_f3 * EI))
    base = max(abs(e[g]) for e in c.esforcos.values() for g in (4, 5, 10, 11))
    assert base == pytest.approx(8.4 * math.tan(k * L) / k, rel=1e-4)
    # o deslocamento físico é o de M/γf3 com N/γf3: v = (M_base − H·L)/N
    topo = max(s.nos, key=lambda n: n.z).id
    assert c.deslocamentos[topo][0] == pytest.approx((base - 8.4 * L) / 560.0, rel=1e-4)


def test_conversao_do_tf_do_tqs_no_equilibrio():
    """D-2744: com o módulo a 10 kN por tf a coluna tem EI/1,0197, no momento e no deslocamento: v = (M_base − H·L)/N."""
    f = 10.0 / 9.80665
    s, _ = _modelo(M=0.0)
    s = replace(s, hash="", parametros=(*s.parametros, ct.Parametro("segunda_ordem_modulo_tf_tqs", 1.0, "teste")))
    c = nlfg.analisar(s, [COMB], lambda _s, _b, _o: None, nlfg.CriteriosNLFG()).combinacoes[0]
    k = math.sqrt(560.0 * f / (1.1 * EI))
    base = max(abs(e[g]) for e in c.esforcos.values() for g in (4, 5, 10, 11))
    assert base == pytest.approx(8.4 * math.tan(k * L) / k, rel=1e-4)
    topo = max(s.nos, key=lambda n: n.z).id
    assert c.deslocamentos[topo][0] == pytest.approx((base - 8.4 * L) / 560.0, rel=1e-4)


def test_carga_acima_da_critica_e_instavel():
    s, _ = _modelo(P=1.05 * math.pi ** 2 * EI / (4 * L * L) / 1.4, M=0.0)
    r = nlfg.analisar(s, [COMB], lambda _s, _b, _o: None, nlfg.CriteriosNLFG(gama_f3=1.0))
    assert "NLFG-INSTAVEL" in r.combinacoes[0].erro and not r.ok


# --- oráculo 2 --------------------------------------------------------------------------------------------------------
def test_ei_da_viga_a_mao():
    b = 23571.43 * 0.20 * 5 / 12
    x = (-168.0 + math.sqrt(168.0 ** 2 + 4 * b * 75.6)) / (2 * b)
    m = 8e-4 * 210e3 * (0.45 - x) / x * (0.45 - 0.35 * x)
    assert (x, m) == (pytest.approx(0.15803, abs=1e-4), pytest.approx(122.5, abs=0.1))
    secao = SecaoConcreto.retangular(Concreto(30.0), 0.20, 0.50, [Barra(0.0, -0.20, _bitola(8e-4))],
                                     descontar_concreto_nas_barras=False)
    a = nlfg.SecaoArmada(secao, nlfg.VIGA)
    crit = nlfg.CriteriosNLFG()
    sr = nlfg._secao_da_rigidez(a, crit)
    eixos = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    # tração embaixo na barra horizontal com z para cima: o sinal de My que traciona a face −z
    eis = [nlfg.rigidez_da_barra(a, sr, (0.0, s * m, 0.0), eixos, (6e4, 1e4), False, crit) for s in (1.0, -1.0)]
    certos = [e for e in eis if e is not None and e[0] == pytest.approx(m * x / 1e-3, rel=2e-3)]
    assert len(certos) == 1 and certos[0][1] is None                      # a rigidez lateral da viga não muda
    # o sentido tem de ser o do `combinacoes`: viga biapoiada com carga para baixo traciona embaixo
    assert _sentido_da_viga() == (1 if certos[0] is eis[0] else -1)
    assert nlfg.rigidez_da_barra(a, sr, (0.0, 0.5, 0.0), eixos, (6e4, 1e4), False, crit) == (6e4, None)
    # como o TQS: o momento em tf de 9,80665 kN entra na curva a 10 kN por tf, e a EI sai nessa base
    f, sinal = 10.0 / 9.80665, 1.0 if certos[0] is eis[0] else -1.0
    tf = nlfg.rigidez_da_barra(a, sr, (0.0, sinal * m / f, 0.0), eixos, (6e4, 1e4), False, crit, f)
    assert tf[0] == pytest.approx(m * x / 1e-3, rel=2e-3)
    assert nlfg.rigidez_da_barra(a, sr, (0.0, 0.97, 0.0), eixos, (6e4, 1e4), False, crit, f) == (6e4, None)


def _sentido_da_viga() -> int:
    """Sinal do My local no meio de uma barra em x (z para cima) biapoiada com carga −z, pelo próprio núcleo."""
    from estructo.analitico.solver import nucleo as nu
    el = nu.Elemento(0, 1, 3e7, 1.25e7, 0.1, 2e-3, 3e-4, 1e-3, v_ref=(0.0, 0.0, 1.0))
    el2 = replace(el, i=1, j=2)
    p = nu.Problema([(0.0, 0.0, 0.0), (2.0, 0.0, 0.0), (4.0, 0.0, 0.0)], [el, el2],
                    restricoes={0: (True, True, True, True, False, True), 2: (False, True, True, True, False, True)},
                    cargas={1: (0.0, 0.0, -10.0, 0.0, 0.0, 0.0)})
    _L, rot, *_r = nu._geometria(el, p.nos)
    e = nu.resolver(p).esforcos[0]
    assert abs(e[10]) == pytest.approx(10.0)
    return int(math.copysign(1, e[10] * rot[2, 2]))


# --- oráculo 3 --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("obliqua", [True, False])
def test_pilar_armado_contra_o_metodo_geral(obliqua):
    """Pilar 20 × 60 como o de `_modelo`, 10 φ 16; Nd = 500 kN, momentos no topo de 1.ª ordem."""
    n, mxd, myd = 500.0, 60.0 if obliqua else 0.0, 25.0
    s, _ = _modelo(P=n / 1.4)
    topo = max(s.nos, key=lambda q: q.z).id
    nodais = (ct.CargaNodal("P", "Permanente", topo, (0.0, 0.0, -n / 1.4), (mxd / 1.4, myd / 1.4, 0.0), ()),)
    s = ct.com_hash(replace(s, cargas_nodais=nodais))
    b = s.barras[0]
    sec = next(q for q in s.secoes if q.id == b.secao_id)
    dims = dict(sec.dimensoes)
    lx, ly = _lados(s, dims)
    secao = SecaoConcreto.retangular(Concreto(s.materiais[0].fck), lx, ly, _armadura(lx, ly, 0.04, 2.011e-4, 4, 3))
    crit = nlfg.CriteriosNLFG(compr_pilar=0.25, momento_por_gama_f3=True, voltas_rigidez=40)
    comb = cm.CombinacaoAnalise("ELU1", cb.ELU, (("Permanente", 1.4),))
    r = nlfg.analisar(s, [comb], lambda _s, _b, _o: nlfg.SecaoArmada(secao, nlfg.PILAR), crit)
    c = r.combinacoes[0]
    assert c.erro is None and not r.avisos and len(c.rigidez) == 12
    lei = LeiSecao2D(secao, n, 1.1, pico_1_10_fcd=True)
    o = analisar_barra_obliqua(lei, n=n, comprimento=2 * L, mx_base=mxd, mx_topo=mxd, my_base=myd, my_topo=myd)
    base = min(s.nos, key=lambda q: q.z).id
    eb = next(c.esforcos[q.id] for q in r.snapshot.barras if q.no_i == base)
    med = sorted((abs(eb[4]), abs(eb[5])))
    certo = sorted((abs(o.m_max[0]), abs(o.m_max[1])))
    assert certo[1] > 1.03 * myd or certo[0] > 1.03 * mxd                 # há 2.ª ordem para medir
    assert med == pytest.approx(certo, rel=0.02, abs=0.05)


def _lados(s, dims):
    """Lados do pilar em X e Y da planta, pelas inércias da barra (v_ref e Iy/Iz)."""
    b = s.barras[0]
    r = next(iter(cm.resolver_casos(s).values()))
    y = r.eixos[b.id][1]
    sec = next(q for q in s.secoes if q.id == b.secao_id)
    maior, menor = max(dims.values()), min(v for v in dims.values() if v > 0)
    assert sec.area == pytest.approx(maior * menor)
    # Iy grande: o lado maior é ao longo de z local; z local é o eixo da planta que não é o y
    ao_longo_de_x = (abs(y[0]) < 0.5) == (sec.iy > sec.iz)
    return (maior, menor) if ao_longo_de_x else (menor, maior)


# --- lei como o TQS e verificação -------------------------------------------------------------------------------------
def test_leitura_em_md_da_ei_menor_que_em_md_sobre_gama_f3():
    secao = SecaoConcreto.retangular(Concreto(30.0), 0.60, 0.20, _armadura(0.60, 0.20, 0.04, 2.011e-4, 4, 3))
    a = nlfg.SecaoArmada(secao, nlfg.PILAR)
    eixos = ((0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))
    ei = []
    for por_gama in (False, True):
        crit = nlfg.CriteriosNLFG(momento_por_gama_f3=por_gama)
        sr = nlfg._secao_da_rigidez(a, crit)
        ei.append(nlfg.rigidez_da_barra(a, sr, (-300.0, 40.0, 0.0), eixos, (3e4, 3e5), False, crit))
    assert ei[0][0] < ei[1][0] < 3e4 and ei[0][1] == ei[1][1] == 3e5       # direção sem momento: EIc


@pytest.mark.parametrize("n, my, mz, eiy, eiz", [(4.8556, 0.5613, 0.3272, 2253.2, 334.84),
                                                 (11.7846, 3.2831, 0.0014, 1316.8, 984.0),
                                                 (24.6054, 0.5276, 0.0009, 4834.4, 984.0)])
def test_rigidez_do_pilar_como_o_tqs(n, my, mz, eiy, eiz):
    tf, md = 9.80665, 1.4 * 9.80665
    barras = [Barra(x, y, 10.0) for x in (-0.21, 0.0, 0.21) for y in (-0.06, 0.06)]
    a = nlfg.SecaoArmada(SecaoConcreto.retangular(Concreto(30.0), 0.50, 0.20, barras), nlfg.PILAR)
    # seção com 50 cm em X: o momento em torno de Y (My) é o da direção rígida
    eixos = ((0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (-1.0, 0.0, 0.0))
    crit = nlfg.CriteriosNLFG()
    bruta = (6150.0 * tf, 984.0 * tf)
    ei = nlfg.rigidez_da_barra(a, nlfg._secao_da_rigidez(a, crit), (-n * md, my * md, mz * md), eixos, bruta, False, crit)
    assert ei == (pytest.approx(eiy * tf, rel=0.03), pytest.approx(eiz * tf, rel=0.03))


def test_verificacao_acusa_a_ruptura():
    s, _ = _modelo(P=500.0, M=0.0, F=10.0)
    comb = COMB
    secao = lambda area: SecaoConcreto.retangular(Concreto(s.materiais[0].fck), *_lados(s, dict(s.secoes[0].dimensoes)),
                                                  _armadura(*_lados(s, dict(s.secoes[0].dimensoes)), 0.04, area, 4, 3))
    forte = nlfg.analisar(s, [comb], lambda _s, _b, _o: nlfg.SecaoArmada(secao(4.9e-4), nlfg.PILAR))
    assert forte.ok and 0.0 < max(forte.combinacoes[0].aproveitamento.values()) <= 1.0
    s2, _ = _modelo(P=500.0, M=0.0, F=60.0)
    fraco = nlfg.analisar(s2, [comb], lambda _s, _b, _o: nlfg.SecaoArmada(secao(0.5e-4), nlfg.PILAR))
    assert not fraco.ok


# --- edifício ---------------------------------------------------------------------------------------------------------
def test_viga_leva_a_lateral_do_modelo_e_o_pilar_as_duas():
    """A inércia lateral da viga é critério do pórtico (diafragma): a rigidez pela armadura não a toca."""
    s, _ = _modelo()
    b = replace(s.barras[0], modificadores=(("ELU_vertical", (1.0, 0.4, 2000.0, 0.01)),))
    s = replace(s, barras=(b,))
    ei = {b.id: (100.0, 50.0)}
    (_c, f), = nlfg._com_rigidez(s, {b.id: (25.0, None)}, ei).barras[0].modificadores
    assert f == (1.0, 0.25, 2000.0, 0.01)
    (_c, f), = nlfg._com_rigidez(s, {b.id: (25.0, 25.0)}, ei).barras[0].modificadores
    assert f == (1.0, 0.25, 0.5, 0.01)


def test_um_quadrante_da_envoltoria_minima_na_secao_simetrica():
    sim = SecaoConcreto.retangular(Concreto(30.0), 0.60, 0.20, _armadura(0.60, 0.20, 0.04, 2.011e-4, 4, 3))
    a = nlfg.SecaoArmada(sim, nlfg.PILAR)
    assert nlfg._duas_simetrias(sim)
    crit, memo = nlfg.CriteriosNLFG(), {}
    um = nlfg._aproveitamento(a.secao, a.tipo, 900.0, 0.0, 0.0, crit, memo)
    from estructo.concreto.secao.elu import aproveitamento_n_constante
    from estructo.pilares.esbeltez import envoltoria_minima, momento_minimo
    todos = envoltoria_minima(momento_minimo(900.0, 0.20), momento_minimo(900.0, 0.60), 16)
    assert um == pytest.approx(max(aproveitamento_n_constante(sim, 900.0, x, y) for x, y in todos), rel=1e-6)
    assim = replace(sim, barras=sim.barras[:-1])
    assert not nlfg._duas_simetrias(assim)


@pytest.fixture(scope="module")
def predio():
    from test_fatia_pilar_2 import caso

    from estructo import execucao_global as eg
    proj, ed = caso()
    r = eg.executar(proj, ed, ("grelhas", "portico", "vigas", "pilares"))
    assert r.ok, r.erros
    return proj, ed, r


def test_secoes_do_edificio_na_posicao_da_barra(predio):
    """Oráculo: as inércias da seção armada, projetadas nos eixos locais da barra, são as Iy e Iz da seção do pórtico (lidas
    da geometria do modelo por outro caminho); a área de aço da viga é a soma das barras do detalhe que passam no ponto."""
    import numpy as np

    from estructo.analitico import nlfg_edificio as ne
    _proj, ed, r = predio
    snap, res = r.pilares.portico[0], r.pilares.portico[1]
    d, dona = nlfg.subdividir(snap, nlfg.CriteriosNLFG())
    secoes = ne.SecoesDoEdificio(ed, r.pilares.resultados, r.vigas, snap)
    eixos = next(iter(cm.resolver_casos(d).values())).eixos
    por_id, vistos = {q.id: q for q in d.secoes}, {nlfg.PILAR: 0, nlfg.VIGA: 0}
    for b in d.barras:
        tipo = nlfg.tipo_da_barra(b)
        if tipo is None:
            continue
        a = secoes(d, b, dona[b.id])
        assert a is not None and a.tipo == tipo and a.secao.barras
        vistos[tipo] += 1
        assert np.allclose(a.secao.centroide, 0.0, atol=1e-9)
        if tipo == nlfg.PILAR:
            _a, _sx, _sy, ixx, iyy, ixy = a.secao.momentos_de_area()
            va, vb = nlfg._versores(a, eixos[b.id])
            # Mx gira em torno de a e My em torno de b: I em torno de um eixo e = a²·Ixx + b²·Iyy + 2ab·Ixy
            for e, certo in ((eixos[b.id][1], por_id[b.secao_id].iy), (eixos[b.id][2], por_id[b.secao_id].iz)):
                ca, cb_ = float(np.dot(e, va)), float(np.dot(e, vb))
                assert ca * ca * ixx + cb_ * cb_ * iyy + 2 * ca * cb_ * ixy == pytest.approx(certo, rel=0.02)
        else:
            # todo o aço da seção existe no detalhe da viga
            vp = r.vigas[d.no(b.no_j).planta_id].vigas[b.origem[0].elemento_id]
            assert {q.bitola_mm for q in a.secao.barras} <= {q.phi for q in vp.armacao.barras} | {
                q.phi for q in vp.armacao.dobradas}
            assert len(a.secao.barras) >= 4
    assert min(vistos.values()) > 0


def test_edificio_do_processamento_global(predio):
    from estructo.analitico import nlfg_edificio as ne
    proj, ed, r = predio
    port, passos = r.pilares.portico, []
    saida = ne.analisar(proj, ed, r.pilares.resultados, r.vigas, port, lambda k, n: passos.append((k, n)))
    elu = [c.nome for c in port[2] if c.finalidade == cb.ELU]
    assert [c.combinacao for c in saida[0].combinacoes] == elu
    assert len(saida) == (1 if getattr(port, "vtn", None) is None else 2)
    assert passos[-1] == (len(elu) * len(saida),) * 2
    if len(saida) == 2:
        assert saida[1].combinacoes[0].combinacao == elu[0] + ne.SUFIXO_VTN
    for s in saida:
        assert not any("SEM-ARMADURA" in a for a in s.avisos) and all(c.erro is None for c in s.combinacoes)
        # a NLF tira rigidez das vigas (fissuradas) mais do que dos pilares comprimidos
        assert 0.0 < s.media(nlfg.VIGA) < s.media(nlfg.PILAR) <= 1.0 + 1e-9
        # equilíbrio: a normal dos pilares na base é a carga vertical da combinação, com e sem NLF
        base = min(n.z for n in s.snapshot.nos)
        for c in s.combinacoes[:2]:
            pes = [b.id for b in s.snapshot.barras if s.tipos.get(b.id) == nlfg.PILAR
                   and abs(s.snapshot.no(b.no_i).z - base) < 1e-6]
            fim, ini = (sum(e[b][0] for b in pes) for e in (c.esforcos, c.esforcos_iniciais))
            assert fim == pytest.approx(ini, rel=2e-3)


# --- achados da revisão ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("obliqua", [True, False])
def test_pilar_com_iyz_resolve_com_um_fator_so(obliqua):
    """Seção com produto de inércia: o solver só aceita o mesmo fator em Iy e Iz, dígito a dígito."""
    s, _ = _modelo(P=300.0)
    b = s.barras[0]
    s = ct.com_hash(replace(s, secoes=tuple(replace(q, iyz=0.2 * min(q.iy, q.iz)) if q.id == b.secao_id else q
                                            for q in s.secoes)))
    lados = _lados(s, dict(s.secoes[0].dimensoes))
    secao = SecaoConcreto.retangular(Concreto(s.materiais[0].fck), *lados, _armadura(*lados, 0.04, 2.011e-4, 4, 3))
    r = nlfg.analisar(s, [COMB], lambda _s, _b, _o: nlfg.SecaoArmada(secao, nlfg.PILAR),
                      nlfg.CriteriosNLFG(curva_obliqua=obliqua))
    c = r.combinacoes[0]
    assert c.erro is None and len(c.rigidez) == 6
    for bid, (ey, ez) in c.rigidez.items():
        assert ey / r.ei_bruta[bid][0] == pytest.approx(ez / r.ei_bruta[bid][1], rel=1e-9)


def test_pico_dentro_da_barra_da_viga_entra_na_verificacao(predio):
    """Oráculo: a subdivisão mais fina, em que as pontas dos pedaços varrem o vão. Neste prédio a verificação passa de 1 nos
    apoios extremos: o negativo grosso escalonado começa reto na seção do apoio (D-2745)."""
    from estructo.analitico import nlfg_edificio as ne
    _proj, ed, r = predio
    snap = r.pilares.portico[0]
    elu = [c for c in r.pilares.portico[2] if c.finalidade == cb.ELU][:1]
    pior = []
    for compr in (1.0, 0.25):
        s = nlfg.analisar(snap, elu, ne.SecoesDoEdificio(ed, r.pilares.resultados, r.vigas, snap),
                          nlfg.CriteriosNLFG(compr_viga=compr))
        assert s.ok == (not s.combinacoes[0].rompidas) and not s.fora
        pior.append(max(a for b, a in s.combinacoes[0].aproveitamento.items() if s.tipos[b] == nlfg.VIGA))
    assert pior[0] == pytest.approx(pior[1], rel=0.10)


def test_pedacos_levam_o_lance_da_barra_original(predio):
    """Lances com cota em meio centímetro: o arredondamento da cota não pode mandar um pedaço para o lance de baixo."""
    from estructo.analitico import nlfg_edificio as ne
    _proj, ed, r = predio
    snap = r.pilares.portico[0]
    snap = replace(snap, nos=tuple(replace(n, z=n.z * 3.755 / 3.0) for n in snap.nos))
    d, dona = nlfg.subdividir(snap, nlfg.CriteriosNLFG())
    secoes = ne.SecoesDoEdificio(ed, r.pilares.resultados, r.vigas, snap)
    lance_de = {b.id: ch for ch, bs in cm._barras_de_pilar(snap).items() for b in bs}
    vistos = 0
    for b in d.barras:
        if nlfg.tipo_da_barra(b) == nlfg.PILAR:
            assert secoes(d, b, dona[b.id]).secao is r.pilares.resultados[lance_de[dona[b.id]]].escolha.secao
            vistos += 1
    assert vistos > len(lance_de)


def test_sem_armadura_nao_atesta():
    s, _ = _modelo()
    r = nlfg.analisar(s, [COMB], lambda _s, _b, _o: None)
    assert not r.ok and len(r.fora) == 6


def test_ancoragem_reta_reduz_a_barra_e_o_gancho_nao():
    from types import SimpleNamespace as N

    from estructo.analitico import nlfg_edificio as ne
    b = N(s0=0.0, s1=4.0, phi=16.0, face="inferior", qtd=1, gancho_e=0.0, gancho_d=20.0, ancorada_e=False,
          ancorada_d=False)
    arm = N(barras=[b], marca=lambda _b: 1)
    f = lambda s: ne._fracoes_ancoradas(arm, s, lambda _phi, _face: 0.80)[1]
    assert (f(0.1), f(0.4), f(0.8), f(2.0), f(3.9)) == ([0.0], [pytest.approx(0.5)], [1.0], [1.0], [1.0])


def test_emenda_por_traspasse_conta_peca_por_peca():
    """Duas peças da mesma marca com 0,8 m de traspasse (9,4 a 10,2 m) e ℓb = 0,76 m. À mão, em s = 9,5: a primeira está a
    0,70 m da ponta reta, 0,70/0,76 = 0,921; a segunda a 0,10 m, menos que 0,3·ℓb: zero. No meio, 0,40/0,76 nas duas."""
    from types import SimpleNamespace as N

    from estructo.analitico import nlfg_edificio as ne
    com = dict(phi=16.0, face="inferior", qtd=2, ancorada_e=False, ancorada_d=False)
    pecas = [N(s0=0.0, s1=10.2, gancho_e=20.0, gancho_d=0.0, **com), N(s0=9.4, s1=19.6, gancho_e=0.0, gancho_d=20.0, **com)]
    arm = N(barras=pecas, marca=lambda _b: 1)
    f = lambda s: ne._fracoes_ancoradas(arm, s, lambda _phi, _face: 0.76)[1]
    assert f(9.5) == pytest.approx([0.70 / 0.76] * 2 + [0.0] * 2)
    assert f(9.8) == pytest.approx([0.40 / 0.76] * 4)
    assert f(9.3) == [1.0, 1.0]


def test_positivo_no_meio_da_barra(predio):
    """Viga de 5 m em cinco barras: o pico do positivo cai no meio da terceira. Oráculo: barras de 0,5 m, com nó no pico.
    Seção com pouco aço embaixo e muito em cima, para o positivo mandar."""
    _proj, _ed, r = predio
    snap = r.pilares.portico[0]
    elu = [c for c in r.pilares.portico[2] if c.finalidade == cb.ELU][:1]
    barras = [Barra(x, -0.20, 12.5) for x in (-0.06, 0.06)] + [Barra(x, 0.20, 32.0) for x in (-0.06, 0.06)]
    a = nlfg.SecaoArmada(SecaoConcreto.retangular(Concreto(30.0), 0.20, 0.50, barras), nlfg.VIGA)
    pior = []
    for compr, estacoes in ((1.0, ()), (0.5, ()), (1.0, ((0.0, a.secao), (1.0, a.secao)))):
        s = nlfg.analisar(snap, elu, lambda _s, b, _o, e=estacoes: replace(a, estacoes=e)
                          if nlfg.tipo_da_barra(b) == nlfg.VIGA else None, nlfg.CriteriosNLFG(compr_viga=compr))
        pior.append(max(s.combinacoes[0].aproveitamento.values()))
    assert pior[0] == pytest.approx(pior[1], rel=0.02)
    assert pior[2] < 0.95 * pior[1]                       # só com as pontas o pico se perde


def test_viga_de_transicao_sem_armadura_volta_a_rigidez_dela():
    """O enrijecido (inércia das vigas × fator nas verticais) só dá os esforços iniciais; na 2ª ordem a viga sem EI pela
    armadura usa a inércia do elástico. Viga em balanço: a flecha final é a do elástico."""
    s, _ = _modelo(M=0.0)
    b = s.barras[0]
    o = replace(b.origem[0], motivo="", papel="barra")
    viga = ct.com_hash(replace(s, barras=(replace(b, origem=(o,)),)))
    rijo = ct.com_hash(replace(viga, barras=(replace(viga.barras[0], modificadores=tuple(
        (c, (f[0], 50 * f[1], 50 * f[2], f[3])) for c, f in viga.barras[0].modificadores)),)))
    topo = max(s.nos, key=lambda n: n.z).id
    crit = nlfg.CriteriosNLFG(nlg=False)
    u = [nlfg.analisar(q, [COMB], lambda _s, _b, _o: None, crit, elastico=e).combinacoes[0].deslocamentos[topo][0]
         for q, e in ((viga, None), (rijo, viga), (rijo, None))]
    assert u[1] == pytest.approx(u[0], rel=1e-9) and u[2] == pytest.approx(u[0] / 50, rel=1e-6)
