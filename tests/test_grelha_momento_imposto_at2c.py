"""AT.2c (14/12/2026, D-2295): engastamento parcial da grelha do TQS por MOMENTO IMPOSTO na ponta da viga.

Rodada AT.2b no TQS V26 (EST-ART-AT2, -E10, -E05, -F05, -FLE): na grelha, o momento de cada ponta de viga no pilar é
M = f·M_el, com M_el o da grelha toda contínua (f = 1). f é o fator de flexão da articulação em trecho («ARE/ARD ENG f»)
e, sem ela, o «Engastamento parcial de vigas» (ENGVIG) dos critérios da grelha (1 de fábrica; 0,900 no modelo da ponte). Não é mola: o resto do modelo vê uma
rótula na ponta com o par ±f·M_el (na ponta da barra e no nó).

Solver (`BarraAnalitica.momento_imposto_i/j` = (f,)): 1.ª passada elástica → M_el; 2.ª com a ponta rotulada na flexão
em torno do y local, o momento f·M_el aplicado na ponta da barra e −f·M_el no nó.

Oráculo à mão (tabela clássica de engastamento perfeito e viga engastada-apoiada; Timoshenko e Gere, *Mechanics of
Materials*; Gere e Weaver, *Analysis of Framed Structures*): viga A–M–B de vão L = 2a, A e B engastados, carga P no
meio M (nó livre só em Z e nos giros).
- elástica: M_A = M_B = P·L/8;
- com f na ponta A da barra A–M: M_A = f·P·L/8; em B, a engastada-apoiada com carga no meio dá 3·P·L/16 no engaste e
  o momento m = f·P·L/8 na ponta rotulada leva m/2 ao engaste (coeficiente de transmissão 1/2): M_B = 3·P·L/16 − m/2.
  Com f = 1 volta P·L/8; com f = 0, 3·P·L/16.
"""
import pytest

from estructo.analitico import contrato as ct
from estructo.analitico.solver import snapshot as ss

ENGASTE = (True,) * 6
A_MEIO = 2.0
L = 2 * A_MEIO
P = 10.0
IY = 2.0e-3


def _org(ident, motivo):
    return (ct.OrigemAnalitica(f"E-{ident}", 1, motivo, None, 1, 1, "teste"),)


def _esforcos(imposto_i=()):
    nos = [ct.NoAnalitico(n, x, 0.0, 0.0, ct.TODOS_GL, "1", "P", 1, _org(n, "no"))
           for n, x in (("A", 0.0), ("M", A_MEIO), ("B", L))]
    barras = tuple(ct.BarraAnalitica(i, "grelha_viga", a, b, (0.0, 0.0, 1.0), "S", "M", "euler_bernoulli",
                                     (False,) * 6, (False,) * 6, None, None, None, None,
                                     (("ELS", (1.0, 1.0, 1.0, 1.0)),), "Viga", _org(i, "barra"),
                                     momento_imposto_i=mi)
                   for i, a, b, mi in (("B1", "A", "M", imposto_i), ("B2", "M", "B", ())))
    so_z_e_giros = (True, True, False, False, False, True)
    vinc = (ct.Vinculo("VA", "A", ENGASTE, (), "", False, _org("VA", "apoio")),
            ct.Vinculo("VM", "M", so_z_e_giros, (), "", False, _org("VM", "apoio")),
            ct.Vinculo("VB", "B", ENGASTE, (), "", False, _org("VB", "apoio")))
    snap = ct.AnalysisSnapshot(ct.VERSAO_ESQUEMA, 1, "h", "IV", "teste", (), tuple(nos), barras,
                               (ct.SecaoAnalitica("S", "Retangular", 0.1, IY, IY, 0.0, 0.0, IY, False, ()),),
                               (ct.MaterialAnalitico("M", 30.0),), (), vinc, (ct.ConjuntoRigidez("ELS", "teste"),), (),
                               casos=(ct.CasoAnalise("C", "ELS"),),
                               cargas_nodais=(ct.CargaNodal("N1", "C", "M", (0.0, 0.0, -P), (0.0, 0.0, 0.0),
                                                            _org("N1", "carga")),))
    r = ss.resolver_snapshot(ct.com_hash(snap), "C")
    return abs(r.esforcos["B1"][4]), abs(r.esforcos["B2"][10]), r


def test_elastica_sem_momento_imposto():
    ma, mb, _r = _esforcos()
    assert (ma, mb) == (pytest.approx(P * L / 8, rel=1e-9), pytest.approx(P * L / 8, rel=1e-9))


@pytest.mark.parametrize("f", [0.0, 0.5, 0.9, 1.0])
def test_momento_imposto_na_ponta(f):
    ma, mb, _r = _esforcos((f,))
    assert ma == pytest.approx(f * P * L / 8, rel=1e-9, abs=1e-9)
    assert mb == pytest.approx(3 * P * L / 16 - f * P * L / 16, rel=1e-9)


def test_equilibrio_das_reacoes():
    _ma, _mb, r = _esforcos((0.5,))
    assert sum(r.reacoes[n][2] for n in ("A", "B", "M")) == pytest.approx(P, rel=1e-9)


def test_hash_igual_sem_momento_imposto():
    base = ct.BarraAnalitica("B", "grelha_viga", "A", "M", (0.0, 0.0, 1.0), "S", "M", "euler_bernoulli",
                             (False,) * 6, (False,) * 6, None, None, None, None, (), "", ())
    assert "momento_imposto" not in ct._texto_do_item("barras", base)


# --- na grelha do pavimento: V1 contínua nos pilares P1, P2 e P3 (o mesmo arranjo da rodada AT.2b) ---------------------

def _momentos_nos_pilares(fator, balanco=False):
    """{(barra, ponta): My} das pontas de V1 nos pilares, no primeiro caso da grelha (peso próprio)."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_articulacao_trecho_at1 import _edificio

    from estructo.analitico import cargas as cg
    from estructo.analitico import grelha
    from estructo.modelo import Criterio
    proj, ed, cob, v = _edificio()
    if balanco:                                     # V1 segue 1,5 m além do P3, em balanço
        v.pontos = [*v.pontos, (8.5, 0.0)]
    if fator is not None:
        proj.criterios.append(Criterio("grelha_engaste_parcial_vigas", fator, "edifício", ed.id))
    snap = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, cob.id, 1), cob.id, 1)
    r = ss.resolver_snapshot(snap, snap.casos[0].id)
    saida = {}
    for b in snap.barras:
        if b.tipo != "grelha_viga":
            continue
        s0, s1 = b.origem[0].intervalo
        for ponta, s in ((0, s0), (1, s1)):
            if any(abs(s - x) < 0.01 for x in (0.0, 3.0, 7.0)):
                saida[(round(s, 2), ponta)] = r.esforcos[b.id][4 + 6 * ponta]
    return saida, snap


def test_grelha_pontas_nos_pilares_valem_f_vezes_o_elastico():
    """A regra da rodada AT.2b: com 0,9 (o CRITGRE do modelo da ponte), cada ponta de viga no pilar tem 0,9 × o momento
    da grelha elástica (o padrão 1, o de fábrica do TQS); com 0,5, metade (EST-ART-E05 × E10: −1,151 = 0,5 × −2,301)."""
    elastico, snap_el = _momentos_nos_pilares(None)
    assert not any(b.momento_imposto_i or b.momento_imposto_j for b in snap_el.barras)
    assert len(elastico) == 4 and all(abs(m) > 1e-6 for m in elastico.values())
    for f in (0.9, 0.5):
        parcial, _snap = _momentos_nos_pilares(f)
        assert parcial.keys() == elastico.keys()
        for chave, m_el in elastico.items():
            assert parcial[chave] == pytest.approx(f * m_el, rel=1e-6)


def test_pontas_junto_do_balanco_ficam_sem_fator():
    """Ajuda do TQS (ENGVIG, critério 30016) e o .GRE do EST-TESTE-FRONTEIRA (V2 no P6 com balanço depois): as pontas
    no apoio ao lado de um balanço ficam contínuas."""
    _m, snap = _momentos_nos_pilares(0.9, balanco=True)
    vigas = [b for b in snap.barras if b.tipo == "grelha_viga"]
    no_p3 = [b for b in vigas if abs(b.origem[0].intervalo[1] - 7.0) < 0.01 or abs(b.origem[0].intervalo[0] - 7.0) < 0.01]
    assert no_p3 and not any(b.momento_imposto_i or b.momento_imposto_j for b in no_p3)
    no_p1 = [b for b in vigas if abs(b.origem[0].intervalo[0]) < 0.01]
    assert no_p1[0].momento_imposto_i == (0.9,)


def _barras_com(fator, ajuste):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_articulacao_trecho_at1 import _edificio

    from estructo.analitico import grelha
    from estructo.modelo import Criterio
    proj, ed, cob, v = _edificio()
    proj.criterios.append(Criterio("grelha_engaste_parcial_vigas", fator, "edifício", ed.id))
    ajuste(v)
    snap = grelha.gerar(proj, ed, cob.id, 1)
    return {(round(b.origem[0].intervalo[0], 2), round(b.origem[0].intervalo[1], 2)): b
            for b in snap.barras if b.tipo == "grelha_viga"}


def _no(barras, s, ponta):
    return next(b for (s0, s1), b in barras.items() if abs((s1 if ponta else s0) - s) < 0.05)


def test_fator_dado_na_ponta_vence_o_criterio():
    """Rodada AT.2c (EST-ART-E10, ENGVIG 0,9): «ARE ENG 1.00» na ponta dá o momento elástico; o engaste parcial da
    ponta da viga (D-2010, «ARE ENG 0.50» depois do 1P1 na EST-ART-E05) vale como o fator daquela ponta."""
    def ajuste(v):
        v.articulacoes = [{"s": 3.0, "lado": "inicio", "flexao": 1.0}]
        v.fixidez_inicio = 0.5
    barras = _barras_com(0.9, ajuste)
    assert not _no(barras, 3.0, 0).momento_imposto_i                     # ENG 1.00: elástico
    assert _no(barras, 3.0, 1).momento_imposto_j == (0.9,)               # o outro lado do P2: o critério
    assert _no(barras, 0.0, 0).momento_imposto_i == (0.5,)               # ponta da viga com a fixidez 0,5
    assert _no(barras, 7.0, 1).momento_imposto_j == (0.9,)


def test_fator_zero_e_rotula_tambem_na_passada_elastica():
    """Rodada AT.2c (EST-ART-FLE): com a flexão 0 no P2, o P1 do TQS é 0,9 × o elástico COM a rótula no P2 (−0,085 =
    0,9 × −0,094): a ponta com fator 0 é liberação na barra, não momento imposto sobre o modelo contínuo."""
    def ajuste(v):
        v.articulacoes = [{"s": 3.0, "lado": "fim", "flexao": 0.0}, {"s": 3.0, "lado": "inicio", "flexao": 0.0}]
    barras = _barras_com(0.9, ajuste)
    assert _no(barras, 3.0, 1).liberacoes_j[4] and _no(barras, 3.0, 0).liberacoes_i[4]
    assert not _no(barras, 3.0, 1).momento_imposto_j and not _no(barras, 3.0, 0).momento_imposto_i
    assert _no(barras, 0.0, 0).momento_imposto_i == (0.9,)


@pytest.mark.parametrize("sobra", (0.145, 0.25))
def test_ponta_curta_alem_do_apoio_e_balanco(sobra):
    """D-2296: a ponta que passa do apoio 11 cm (V715 da Reserva) ou 14,5 cm (V802 do Lazer) da OBRA-8 tem barra própria no
    .GRE do TQS V26, sem fator nela nem do outro lado do apoio. Com o fator, essa barra girava livre na passada elástica e a
    grelha parava em mecanismo. Aqui a V1 segue `sobra` além do P3 e a grelha tem de resolver."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_articulacao_trecho_at1 import _edificio

    from estructo.analitico import cargas as cg
    from estructo.analitico import grelha
    from estructo.modelo import Criterio
    proj, ed, cob, v = _edificio()
    v.pontos = [*v.pontos, (7.0 + sobra, 0.0)]
    proj.criterios.append(Criterio("grelha_engaste_parcial_vigas", 0.9, "edifício", ed.id))
    snap = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, cob.id, 1), cob.id, 1)
    vigas = [b for b in snap.barras if b.tipo == "grelha_viga"]
    ponta = [b for b in vigas if b.origem[0].intervalo[0] >= 7.0 - 0.005]
    assert len(ponta) == 1
    junto = [*ponta, *(b for b in vigas if abs(b.origem[0].intervalo[1] - 7.0) < 0.01)]
    assert len(junto) == 2 and not any(b.momento_imposto_i or b.momento_imposto_j for b in junto)
    assert next(b for b in vigas if abs(b.origem[0].intervalo[0]) < 0.01).momento_imposto_i == (0.9,)
    ss.resolver_snapshot(snap, snap.casos[0].id)          # antes: Mecanismo


@pytest.mark.parametrize("no_fundo", (False, True))
def test_fator_no_pilar_largo_vai_ao_fim_do_trecho_rigido(no_fundo):
    """D-2298 (FOR0003M.GRE da OBRA-8, TQS V26): a V6 do Térreo entra 0,905 m no pilar-parede (barra 16 em x = 29,228, a
    0,3·h da face) e a barra traz .9000E+00 nessa ponta. O pilar largo não tira o fator da viga: nem quando a barra começa
    depois do trecho rígido, longe do centro do pilar, nem quando a viga é desenhada até o fundo dele (não há barra além do
    apoio, logo não é balanço). P3 de 2,00 m ao longo da viga, com o centro em x = 7,0: face em 6,0 e
    a barra (h = 0,40) termina em 6,0 + 0,3·h = 6,12."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_articulacao_trecho_at1 import _edificio

    from estructo.analitico import grelha
    from estructo.modelo import Criterio
    proj, ed, cob, v = _edificio()
    p3 = next(p for p in ed.pilares if p.nome == "P3")
    for lc in p3.lances:
        lc.b, lc.h = 2.00, 0.20
    if no_fundo:
        v.pontos = [*v.pontos[:-1], (7.95, 0.0)]
    proj.criterios.append(Criterio("grelha_engaste_parcial_vigas", 0.9, "edifício", ed.id))
    snap = grelha.gerar(proj, ed, cob.id, 1)
    vigas = [b for b in snap.barras if b.tipo == "grelha_viga" and b.origem[0].elemento_id == v.id]
    ultima = max(vigas, key=lambda b: b.origem[0].intervalo[1])
    assert ultima.origem[0].intervalo[1] == pytest.approx(6.12)
    assert ultima.momento_imposto_j == (0.9,)
    assert not any(b.liberacoes_j[4] or b.liberacoes_i[4] for b in vigas)


def test_balanco_do_pilar_com_a_ponta_desenhada_pouco_dentro_dele():
    """OBRA-8, Tipo 2, V326 no P9: a viga em balanço é desenhada até logo depois da face do pilar, e o apoio da grelha fica
    além da ponta desenhada (D-2031), com a barra passando da abscissa final do eixo. Segue balanço, sem fator: com ele a
    barra girava solta. À mão: M no apoio = p·c²/2, com c do apoio à ponta livre."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_articulacao_trecho_at1 import _edificio

    from estructo.analitico import cargas as cg
    from estructo.analitico import grelha
    from estructo.modelo import Criterio
    proj, ed, cob, v = _edificio()
    p3 = next(p for p in ed.pilares if p.nome == "P3")
    for lc in p3.lances:
        lc.b, lc.h = 2.00, 0.20
    v.pontos = [(4.50, 0.0), (6.02, 0.0)]                # balanço de 1,50 m, desenhado 2 cm para dentro do P3 (face em 6,0)
    proj.criterios.append(Criterio("grelha_engaste_parcial_vigas", 0.9, "edifício", ed.id))
    snap = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, cob.id, 1), cob.id, 1)
    vigas = [b for b in snap.barras if b.tipo == "grelha_viga"]
    assert max(b.origem[0].intervalo[1] for b in vigas) > 1.52 + 0.05          # o apoio passou da ponta desenhada
    assert not any(b.momento_imposto_i or b.momento_imposto_j for b in vigas)
    r = ss.resolver_snapshot(snap, "PP")
    no = {n.id: n for n in snap.nos}[next(v_.no for v_ in snap.vinculos if v_.origem[0].elemento_id == p3.id)]
    c = no.x - 4.50
    maior = max(max(abs(e[4]), abs(e[10])) for e in r.esforcos.values())
    assert maior == pytest.approx(25 * 0.14 * 0.40 * c ** 2 / 2, rel=1e-6)
