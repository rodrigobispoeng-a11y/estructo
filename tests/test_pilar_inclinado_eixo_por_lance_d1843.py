"""D-1843 e D-1844 (VI.10b4c, OBRA-3 R02): pilar inclinado com o eixo quebrado por lance e pé no pilar de baixo.

No TQS o P801 («NAS AP16 … INCLINADO») tem uma seção por planta, cada uma no seu ponto: inclinado do Superior ao Hall
e vertical do Hall à Cobertura, com o nó do Hall comum ao P108 (FOR0001.POR, barras 434 e 480). O Estructo o importava
numa reta só da base ao topo, lia a seção do pilar que sobe na planta pelo TOPO do lance (3,4 m longe do P16) e o
pé virava «nasce em viga»: a V114 e a V109 ficavam soltas do P16 e a carga escorria pela V112/V118 ao P21.

Oráculos à mão (geometria analítica elementar, sem dispositivo de norma):

Modelo A: Fundação (0 m), Térreo (3 m), Cobertura (6 m). P1 retangular 0,40 × 0,20, base em (0; 0), topo do lance do
Térreo em (0,80; 0) e do lance da Cobertura também em (0,80; 0) (inclinado só no primeiro lance):
- d(1,5) = 1,5/3 · 0,80 = 0,40; d(3) = 0,80; d(4,5) = 0,80; d(6) = 0,80;
- barras do pórtico: L1 = √(3² + 0,80²) = √9,64 = 3,10483 m; L2 = 3,00 m.

Modelo B: P2 vertical 0,14 × 0,60 (h em y) em (0; 0), da Fundação à Cobertura; P3 inclinado nasce no Térreo sobre o
P2, com o pé em (0; −0,10) e o topo em (0; −3,50) na Cobertura. A seção do P2 no Térreo vai de y = −0,30 a +0,30: o pé
(−0,10) está dentro, então «Pilar, sapata, …» tem apoio; o topo (−3,50) não.

Modelo C: P4 vertical 0,20 × 0,20 em (1,50; 0) e P5 inclinado da Fundação (1,50; 1,00) ao ponto do P4 na Cobertura
(topo (0; −1,00)); P1/P2 nos cantos (0; 0) e (3; 0); V1 de (0; 0) a (3; 0) na Cobertura. Na grelha da Cobertura os
dois chegam sobrepostos: a viga apoia só no vertical (um nó só; com os dois, o segundo apoio ficava sem barra).
"""
from __future__ import annotations

import math

import pytest

from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo import pilar_inclinado as pi


def _pilar(ed, nome, x, y, b, h, nasce, morre, **kw):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=morre.id, **kw)
    el.converter_pilar_antigo(ed, p)   # D-590: montado na convenção antiga
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = b, h
    ed.pilares.append(p)
    return p


def _edificio():
    ed = Edificio("Inclinado", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                          Pavimento("Térreo", 3.0, 3.0, "Térreo"),
                                                          Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    return Projeto(edificios=[ed]), ed


def _quebrado():
    proj, ed = _edificio()
    fund, ter, cob = ed.pavimentos
    p = _pilar(ed, "P1", 0.0, 0.0, 0.40, 0.20, fund, ter, insercao="Centro", inclinado=True, topo_dx=0.80)
    lances = {lc.pavimento_id: lc for lc in p.lances}
    assert set(lances) == {ter.id, cob.id}
    lances[ter.id].dx_topo, lances[ter.id].dy_topo = 0.80, 0.0
    lances[cob.id].dx_topo, lances[cob.id].dy_topo = 0.80, 0.0
    p.eixo_por_lance = True
    pi.atualizar(ed, p)
    return proj, ed, p, lances, ter, cob


def test_eixo_quebrado_segue_os_pontos_de_cada_lance():
    _, ed, p, lances, ter, cob = _quebrado()
    assert pi.deslocamento_em(ed, p, 1.5) == pytest.approx((0.40, 0.0))
    assert pi.deslocamento_em(ed, p, 3.0) == pytest.approx((0.80, 0.0))
    assert pi.deslocamento_em(ed, p, 4.5) == pytest.approx((0.80, 0.0))
    assert pi.deslocamento_em(ed, p, 6.0) == pytest.approx((0.80, 0.0))
    # as bases encadeiam os topos e o topo do pilar é o do último lance
    assert (lances[cob.id].dx, lances[cob.id].dy) == pytest.approx((0.80, 0.0))
    assert (p.topo_dx, p.topo_dy) == pytest.approx((0.80, 0.0))
    pi.atualizar(ed, p)                                   # idempotente
    assert (lances[ter.id].dx_topo, lances[cob.id].dx_topo) == pytest.approx((0.80, 0.80))


def test_reta_continua_sem_o_eixo_por_lance():
    _, ed, p, lances, ter, cob = _quebrado()
    pi.mover_ponta(p, "topo", 0.0, 0.0)                   # ajustar uma ponta volta à reta da base ao topo (D-576)
    pi.atualizar(ed, p)
    assert not p.eixo_por_lance
    assert pi.deslocamento_em(ed, p, 3.0) == pytest.approx((0.40, 0.0))


def test_portico_liga_os_pontos_de_cada_planta():
    from estructo.analitico import portico
    proj, ed, p, *_ = _quebrado()
    s = portico.gerar(proj, ed)
    assert [e for e in s.erros if "P1" in str(e)] == []
    barras = s.barras_de(p.id)
    pontos = sorted({(round(n.x, 6), round(n.y, 6), round(n.z, 6)) for b in barras
                     for n in (s.no(b.no_i), s.no(b.no_j))}, key=lambda q: q[2])
    assert pontos == [(0.0, 0.0, 0.0), (0.8, 0.0, 3.0), (0.8, 0.0, 6.0)]
    comprimentos = sorted(math.dist((s.no(b.no_i).x, s.no(b.no_i).y, s.no(b.no_i).z),
                                    (s.no(b.no_j).x, s.no(b.no_j).y, s.no(b.no_j).z)) for b in barras)
    assert comprimentos == pytest.approx([3.0, 3.10483], abs=1e-5)


def test_pe_do_inclinado_sobre_o_pilar_de_baixo():
    from estructo.modelo.consistencia_planta import apoio_do_pilar
    _, ed = _edificio()
    fund, ter, cob = ed.pavimentos
    _pilar(ed, "P2", 0.0, 0.0, 0.14, 0.60, fund, ter, insercao="Centro")
    p3 = _pilar(ed, "P3", 0.0, -0.10, 0.14, 0.40, ter, ter, insercao="Centro", inclinado=True, topo_dy=-3.40)
    assert [lc.pavimento_id for lc in p3.lances] == [cob.id] and p3.nasce_pavimento_id == ter.id
    pi.atualizar(ed, p3)
    p3.nasce_em = el.APOIOS_PILAR[3]
    assert apoio_do_pilar(ed, p3)                         # o pé (0; −0,10) dentro do P2 (−0,30 ≤ y ≤ 0,30)
    p3.y = -1.00                                          # pé fora do P2: sem apoio
    pi.atualizar(ed, p3)
    assert not apoio_do_pilar(ed, p3)


def test_grelha_apoia_so_no_vertical_quando_o_inclinado_chega_sobre_ele():
    from estructo.analitico import grelha
    proj, ed = _edificio()
    fund, ter, cob = ed.pavimentos
    for nome, x in (("P1", 0.0), ("P2", 3.0)):
        _pilar(ed, nome, x, 0.0, 0.20, 0.20, fund, ter, insercao="Centro")
    _pilar(ed, "P4", 1.50, 0.0, 0.20, 0.20, fund, ter, insercao="Centro")
    p5 = _pilar(ed, "P5", 1.50, 1.00, 0.20, 0.20, fund, ter, insercao="Centro", inclinado=True, topo_dy=-1.00)
    pi.atualizar(ed, p5)
    cob.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (3.0, 0.0)]))
    s = grelha.gerar(proj, ed, cob.id, 1)
    assert [d.codigo for d in s.erros] == []
    nomes = {p.id: p.nome for p in ed.pilares}
    apoiados = sorted({nomes[o.elemento_id] for v in s.vinculos for o in v.origem if o.elemento_id in nomes})
    assert apoiados == ["P1", "P2", "P4"]
    aviso = next(d for d in s.diagnosticos if d.codigo == "K3-SOBRE-PILAR")
    assert aviso.elemento_id == p5.id and "P4" in aviso.mensagem
