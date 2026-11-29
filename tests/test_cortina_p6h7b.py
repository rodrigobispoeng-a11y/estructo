"""P.6h7b: as reações das lajes que travam a cortina integrada entram no pórtico como carga horizontal (decisão do
Eng. Rodrigo de 28/11/2026, «Reações como carga nas lajes»; D-685 para a repartição na planta).

Caso: subsolo com Térreo (cota 0) e Subsolo 01 (cota −3), quadro de vigas 20 × 50 de 4,00 × 2,50 m com laje e pilares
20 × 20 nos cantos, nascendo na Fundação (−7). Cortina CE1 de (0; −0,5) a (4; −0,5), solo contido à direita do
sentido (+x), isto é, do lado y < 0: a cortina empurra as lajes para +y. H = 6 m: travam o Térreo (z = 0) e o Subsolo
01 (z = 3) (D-684).

Oráculos (estática, à mão):
- força em cada laje F = Rk_m · L, L = 4,00 m, com Rk_m a reação por metro da fase final que a própria cortina dá
  (`dimensionar_cortina`, isolada, já conferida com o MuroCalc no P.6h7a); direção +y (contido → escavado);
- sem diafragma: na planta, ΣFx = 0, ΣFy = F, e o momento em torno da origem Σ(x·Fy − y·Fx) = F · 2,00 (a resultante
  passa no meio do trecho, x = 2,00, y = −0,50, e Fx = 0 não dá braço em y);
- com diafragma (`portico_diafragma_mestre_escravo`): uma carga no mestre (centroide da laje, (2,00; 1,25)) com Fy = F e
  Mz = (2,00 − 2,00)·F − (−0,50 − 1,25)·0 = 0;
- equilíbrio global no solver, caso Empuxo: a soma das reações horizontais dos apoios é −ΣF.
"""
import math

import pytest

from estructo.analitico import cargas, portico
from estructo.analitico.cortina_portico import repartir
from estructo.analitico.solver import snapshot as ss
from estructo.fundacoes.cortinas import dimensionamento as dc
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import cortinas as ct
from estructo.modelo import elementos as el

L = 4.0


def _caso(diafragma=False, integrado=True):
    ed = Edificio("Subsolo", "Residencial", pavimentos=[Pavimento("Fundação", -7.0, 1.0, "Fundação"),
                                                        Pavimento("Subsolo 01", -3.0, 4.0, "Subsolo"),
                                                        Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    proj = Projeto(edificios=[ed])
    for pav in ed.pavimentos[1:]:
        eixos = {"V1": [(0.0, 0.0), (4.0, 0.0)], "V2": [(0.0, 2.5), (4.0, 2.5)],
                 "V3": [(0.0, 0.0), (0.0, 2.5)], "V4": [(4.0, 0.0), (4.0, 2.5)]}
        for nome, pts in eixos.items():
            pav.vigas.append(el.Viga(nome, id=f"{nome}-{pav.nome}", b=0.20, h=0.50, pontos=pts))
        pav.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)], espessura=0.12))
    fund, topo = ed.pavimentos[0], ed.pavimentos[2]
    for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0), (4.0, 2.5), (0.0, 2.5)), start=1):
        p = el.Pilar(f"P{i}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=topo.id)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.20
        ed.pilares.append(p)
    c = ct.CortinaEstacas(nome="CE1", id="CE1", pontos=[(0.0, -0.5), (L, -0.5)], lado_contido="Direito",
                          tipologia="Justaposta", diametro=0.60, espacamento=0.60, altura_escavacao=6.0, gama=18.0,
                          phi=math.radians(30.0), coesao=0.0, sobrecarga=10.0, metodo="Rankine", integrado=integrado,
                          largura_viga=0.80)
    topo.cortinas.append(c)
    if diafragma:
        proj.criterios.append(Criterio("portico_diafragma_mestre_escravo", 1.0, "edifício", ed.id))
    return proj, ed, c


def _reacoes_da_cortina(proj, ed, c):
    """{cota da planta: F (kN)} pela própria cortina isolada."""
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None, r.erro
    fase = [f for f in r.trechos[0].analise["resumo"]["fases"] if f.get("final")][-1]
    return {0.0 - x["cota"]: x["Rk_m"] * L for x in fase["reacoes"]}


def _por_planta(snap):
    z = {n.id: n.z for n in snap.nos}
    xy = {n.id: (n.x, n.y) for n in snap.nos}
    saida = {}
    for k in snap.cargas_nodais:
        if k.origem[0].motivo != "reacao_laje_cortina":
            continue
        assert k.caso == "Empuxo"
        cota = round(z[k.no], 6)
        fx, fy, m = saida.get(cota, (0.0, 0.0, 0.0))
        x, y = xy[k.no]
        saida[cota] = (fx + k.forca[0], fy + k.forca[1], m + x * k.forca[1] - y * k.forca[0] + k.momento[2])
    return saida


def test_sem_diafragma_forca_e_momento_de_cada_laje():
    proj, ed, c = _caso()
    F = _reacoes_da_cortina(proj, ed, c)
    assert sorted(F) == [-3.0, 0.0]
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert not snap.diafragmas
    por = _por_planta(snap)
    assert sorted(por) == [-3.0, 0.0]
    for cota, f in F.items():
        fx, fy, m = por[cota]
        assert fx == pytest.approx(0.0, abs=1e-6)
        assert fy == pytest.approx(f, rel=1e-6)
        assert m == pytest.approx(f * 2.0, rel=1e-6)
    assert "Empuxo" in {k.id for k in snap.casos}
    assert any(d.codigo == "P6H7-CORTINA-REACOES" and d.gravidade == "aviso" for d in snap.diagnosticos)


def test_com_diafragma_no_mestre():
    proj, ed, c = _caso(diafragma=True)
    F = _reacoes_da_cortina(proj, ed, c)
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    mestres = {d.mestre for d in snap.diafragmas}
    nodais = [k for k in snap.cargas_nodais if k.origem[0].motivo == "reacao_laje_cortina"]
    assert len(nodais) == 2 and {k.no for k in nodais} <= mestres
    for k in nodais:
        no = snap.no(k.no)
        assert (no.x, no.y) == pytest.approx((2.0, 1.25))
        assert k.forca[0] == pytest.approx(0.0, abs=1e-9) and k.forca[1] == pytest.approx(F[round(no.z, 6)], rel=1e-6)
        assert k.momento[2] == pytest.approx(0.0, abs=1e-6)


def test_equilibrio_no_solver():
    proj, ed, c = _caso()
    F = _reacoes_da_cortina(proj, ed, c)
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    r = ss.resolver_snapshot(snap, "Empuxo")
    rx = sum(v[0] for v in r.reacoes.values())
    ry = sum(v[1] for v in r.reacoes.values())
    assert rx == pytest.approx(0.0, abs=1e-6)
    assert ry == pytest.approx(-sum(F.values()), rel=1e-6)


def test_cortina_nao_integrada_nao_carrega_o_portico():
    proj, ed, _c = _caso(integrado=False)
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert not [k for k in snap.cargas_nodais if k.origem[0].motivo == "reacao_laje_cortina"]
    assert "Empuxo" not in {k.id for k in snap.casos}


def test_repartir_e_estaticamente_equivalente():
    """Força (3; −5) em (7; 2) repartida em três nós: soma e momento em torno da origem iguais aos da força."""
    nos = {"a": (0.0, 0.0), "b": (4.0, 0.0), "c": (1.0, 3.0)}
    p = repartir(nos, 7.0, 2.0, 3.0, -5.0)
    assert sum(v[0] for v in p.values()) == pytest.approx(3.0)
    assert sum(v[1] for v in p.values()) == pytest.approx(-5.0)
    m = sum(nos[k][0] * v[1] - nos[k][1] * v[0] for k, v in p.items())
    assert m == pytest.approx(7.0 * -5.0 - 2.0 * 3.0)
