"""D-2980 e D-2981 (VI.11f4c, 24/12/2026): duas vigas quase no mesmo eixo, em níveis diferentes.

Oráculo: FOR0006M.GRE, FOR0006MSE.GRE e FOR0001.POR do TQS da OBRA-10 remontada limpa (só no material privado), Superior: V202
(19 × 70, y = 34,1461) e V203 (19 × 30, rebaixada, y = 34,1511), as duas do P101. As lajes L201 e L202 têm a V203 no contorno e
apoiam nela, também a que encontra a V202 antes. No P101 as vigas têm um apoio só, e o eixo da V203 sai dele enviesado: enquanto
passa a menos de 2 mm (precisão de igualar nós) do da V202, as duas têm os mesmos nós.

Caso à mão: vigas VA (19 × 70, y = 3,000) e VB (19 × 30, y = 3,005) de x = 0 a 6, malha de 0,35. No P101, fora do eixo das duas, os
apoios delas são um nó só; no P5 (6; 3) cada uma tem o seu. O afastamento entre os eixos em x é 5 mm · x/6: em x = 2,10, 1,75 mm; em
2,45, 2,04 mm, já acima da precisão de 2 mm. Nos nós comuns y = 3,005 − 0,005 · x/6."""
import pytest

from estructo import criterios as cr
from estructo.analitico import grelha, modelo_vi, portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from tests.test_grelha_pavimento import _gerar, _pilar

LADO = 6.0
DY = 0.005


def _caso(contorno=1.0, comuns=1.0):
    ed = Edificio("Mesmo eixo", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                          Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (LADO, 0.0), (LADO, LADO), (0.0, LADO), (LADO, 3.0)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    _pilar(ed, "P101", 0.0, 2.945, fund, fund, b=0.14, h=0.30)      # fora do eixo das vigas, como na obra
    for nome, h, pts in (("V1", 0.5, [(0.0, 0.0), (LADO, 0.0)]), ("V2", 0.5, [(0.0, LADO), (LADO, LADO)]),
                         ("VA", 0.7, [(0.0, 3.0), (LADO, 3.0)]), ("VB", 0.3, [(0.0, 3.0 + DY), (LADO, 3.0 + DY)])):
        cob.vigas.append(el.Viga(nome, b=0.19, h=h, pontos=pts))
    for nome, y0, y1 in (("L1", 0.0, 3.0 + DY), ("L2", 3.0 + DY, LADO)):
        cob.lajes.append(el.Laje(nome, contorno=[(0.0, y0), (LADO, y0), (LADO, y1), (0.0, y1)], espessura=0.12))
    for k, v in (("grelha_laje_na_viga_do_contorno", contorno), ("grelha_vigas_no_mesmo_eixo_nos_comuns", comuns)):
        proj.criterios.append(Criterio(k, v, "edifício", ed.id))
    return proj, ed, cob


def _nos(s, viga):
    """{x: y} dos nós das barras da viga."""
    return {round(n.x, 3): round(n.y, 6) for b in s.barras if b.origem and b.origem[0].elemento_id == viga.id and
            b.tipo != "grelha_laje" for n in (s.no(b.no_i), s.no(b.no_j))}


DA_MALHA = [round(0.35 * k, 2) for k in range(1, 17)]            # 0,35 a 5,60
COMUNS = [x for x in DA_MALHA if x <= 2.10]


def test_a_laje_apoia_na_viga_do_contorno():
    """L1 encontra a VA (y = 3,000) antes da VB, que é a do contorno: com a D-2980 os nós da malha ficam só na VB."""
    proj, ed, cob = _caso(1.0, 0.0)
    s = _gerar(proj, ed, cob)
    va, vb = (_nos(s, v) for v in cob.vigas[2:])
    assert s.erros == []
    assert all(vb[x] == 3.005 for x in DA_MALHA)
    assert not [x for x in DA_MALHA if x in va]


def test_sem_o_criterio_a_l1_para_na_primeira_viga():
    proj, ed, cob = _caso(0.0, 0.0)
    s = _gerar(proj, ed, cob)
    va, vb = (_nos(s, v) for v in cob.vigas[2:])
    assert all(va[x] == 3.0 and vb[x] == 3.005 for x in DA_MALHA)


def test_nos_comuns_enquanto_os_eixos_ficam_a_menos_de_2_mm():
    proj, ed, cob = _caso()
    s = _gerar(proj, ed, cob)
    va, vb = (_nos(s, v) for v in cob.vigas[2:])
    assert s.erros == [] and COMUNS == [0.35, 0.7, 1.05, 1.4, 1.75, 2.1]
    for x in COMUNS:
        assert va[x] == vb[x] == pytest.approx(3.005 - 0.005 * x / 6, abs=1e-6)
    for x in (x for x in DA_MALHA if x > 2.10):
        assert vb[x] == 3.005 and x not in va


def _vi(comuns):
    proj, ed, cob = _caso(1.0, comuns)
    ed.modelo_estrutural = "VI"
    pav, oc, nv = next(k for k in grelha.grelhas_da_transferencia(ed) if k[0] == cob.id)
    g = grelha.gerar(proj, ed, pav, oc, nv)
    return cob, modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed), grelhas=[(pav, oc, nv, g)], mapas={})


def _da_viga(vi, viga):
    return [b for b in vi.barras if b.tipo == "portico" and b.origem[0].elemento_id == viga.id]


def test_no_portico_as_duas_vigas_passam_pelos_nos_comuns_sem_trecho_rigido():
    """FOR0006MSE.GRE: as barras das duas vão de nó a nó comum. Um trecho rígido de milímetros, diferente em cada viga, punha
    cortantes opostos de centenas de kN nos pedaços curtos."""
    cob, vi = _vi(1.0)
    va, vb = (_da_viga(vi, v) for v in cob.vigas[2:])
    comuns = {n for b in va for n in (b.no_i, b.no_j)} & {n for b in vb for n in (b.no_i, b.no_j)}
    xs = {n.id: round(n.x, 3) for n in vi.nos}
    assert set(COMUNS) <= {xs[n] for n in comuns}
    for b in va + vb:
        for no, off in ((b.no_i, b.offset_i), (b.no_j, b.offset_j)):
            assert not (no in comuns and xs[no] in COMUNS and off is not None)


def test_no_portico_sem_o_criterio_as_vigas_trabalham_separadas():
    cob, vi = _vi(0.0)
    va, vb = (_da_viga(vi, v) for v in cob.vigas[2:])
    xs = {n.id: round(n.x, 3) for n in vi.nos}
    comuns = {n for b in va for n in (b.no_i, b.no_j)} & {n for b in vb for n in (b.no_i, b.no_j)}
    assert not {xs[n] for n in comuns} & set(COMUNS)


@pytest.mark.parametrize("chave", ["grelha_laje_na_viga_do_contorno", "grelha_vigas_no_mesmo_eixo_nos_comuns",
                                   "grelha_transversal_ate_a_vigota", "grelha_trelicada_faixa_curta_sem_barra",
                                   "portico_vi_atravessa_no_central"])
def test_criterios_no_catalogo_como_o_tqs_por_padrao(chave):
    d = cr.POR_CHAVE[chave]
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)


