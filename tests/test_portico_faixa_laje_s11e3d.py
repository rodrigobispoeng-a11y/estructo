"""S.11e3d (D-1050): pilar sem viga no piso fica preso no plano do piso por faixas da laje, como no pórtico do Modelo IV
do TQS. Oráculos:

1. Ligação (por construção): na planta só de laje lisa, o primeiro pilar (ordem por x e y) é a semente e os outros ganham
   até duas faixas até os já presos (o mais perto e o mais perto a mais de 45° dele), com o caminho sobre a laje; a
   seção é o painel da laje no plano: A = L·h e Iz = h·L³/12, Iy = J = 0. Pilar com viga não ganha faixa; abertura no
   caminho corta a faixa (laje em L também); a divisa entre duas lajes não corta; o critério em 0 e o diafragma por
   nó mestre desligam as faixas; IP.2 (D-1371, substitui o Q5): a base do pilar que nasce na laje ganha o apoio
   vertical e faixas da laje, e o pórtico deixa de ter o erro de mecanismo.
2. Dois pilares iguais em balanço (laje lisa, sem viga), força F em X no topo de um deles, na linha da faixa. A faixa
   é rígida no eixo (E·A/L = E·h = E·0,12 contra a rigidez lateral do pilar 3·E·I/H³ = 3·E·(0,2⁴/12)/3³ ≈ E·1,5·10⁻⁵,
   razão < 2·10⁻⁴) e passa pelos dois nós, sem binário. Os dois topos andam juntos e cada base reage −F/2 (cálculo à mão:
   mesma rigidez, mesmo deslocamento). Tolerância 10⁻³, fixada antes de rodar. Sem a faixa: o pilar carregado leva F
   inteiro e o outro nada.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

H_LAJE = 0.12
F = 10.0


def _modelo(pontos, vigas=(), aberturas=(), criterio=None, mestre=None):
    ed = Edificio("Faixa", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso", 3.0, 3.0, "Tipo")])
    fund, piso = ed.pavimentos
    for i, (x, y) in enumerate(pontos, start=1):
        p = el.Pilar(f"P{i}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.20
        ed.pilares.append(p)
    for nome, pts in vigas:
        piso.vigas.append(el.Viga(nome, id=nome, b=0.20, h=0.50, pontos=pts))
    laje = el.Laje("L1", contorno=[(-1.0, -1.0), (11.0, -1.0), (11.0, 6.0), (-1.0, 6.0)], espessura=H_LAJE)
    piso.lajes.append(laje)
    for c in aberturas:
        piso.aberturas.append(el.Abertura(contorno=c, laje_id=laje.id))
    proj = Projeto(edificios=[ed])
    # D-2018: estes testes são da regra da D-1050 (ordem de x e y, segunda a mais de 45°); a ordem do TQS tem os seus
    proj.criterios.append(Criterio("portico_faixa_ordem_tqs", 0.0, "edifício", ed.id))
    # D-2539: e com a seção da D-1050 (painel da laje); a da barra de diafragma do TQS tem o teste dela
    proj.criterios.append(Criterio("portico_faixa_secao_tqs", 0.0, "edifício", ed.id))
    if criterio is not None:
        proj.criterios.append(Criterio("portico_faixa_laje_pilar_solto", criterio, "edifício", ed.id))
    if mestre is not None:
        proj.criterios.append(Criterio("portico_diafragma_mestre_escravo", mestre, "edifício", ed.id))
    return proj, ed


def _faixas(s):
    return [b for b in s.barras if b.origem and b.origem[0].motivo == "faixa_laje_pilar_solto"]


def _ponta(s, b):
    return tuple(sorted(((s.no(n).x, s.no(n).y) for n in (b.no_i, b.no_j))))


def test_semente_e_duas_faixas_pelo_mais_perto_e_a_mais_de_45_graus():
    proj, ed = _modelo([(0.0, 0.0), (5.0, 0.0), (10.0, 0.0), (5.0, 4.0)])
    s = portico.gerar(proj, ed)
    assert s.erros == []
    pares = sorted(_ponta(s, b) for b in _faixas(s))
    # ordem x, y: P1 (0, 0) semente; P2 (5, 0) liga ao P1, o único preso; P4 (5, 4) liga ao P2 (4 m) e ao P1 (6,40 m,
    # cos = 4/6,40 = 0,625 < cos 45°); P3 (10, 0) liga ao P2 (5 m) e só: P4 a 6,40 m tem cos = 5/6,40 = 0,78 e P1 é
    # colinear
    assert pares == sorted([((0.0, 0.0), (5.0, 0.0)), ((5.0, 0.0), (5.0, 4.0)), ((0.0, 0.0), (5.0, 4.0)),
                            ((5.0, 0.0), (10.0, 0.0))])
    secoes = {x.id: x for x in s.secoes}
    for b in _faixas(s):
        (xa, ya), (xb, yb) = _ponta(s, b)
        comp = ((xb - xa) ** 2 + (yb - ya) ** 2) ** 0.5
        sec = secoes[b.secao_id]
        assert (sec.area, sec.iz, sec.iy, sec.j) == pytest.approx((comp * H_LAJE, H_LAJE * comp ** 3 / 12, 0.0, 0.0))
        assert all(s.no(n).z == pytest.approx(3.0) for n in (b.no_i, b.no_j))
    assert any(d.codigo == "S11-FAIXA-LAJE" for d in s.diagnosticos)


def test_pilar_com_viga_nao_ganha_faixa_e_serve_de_apoio():
    proj, ed = _modelo([(0.0, 0.0), (5.0, 0.0), (10.0, 0.0)], vigas=[("V1", [(0.0, 0.0), (5.0, 0.0)])])
    s = portico.gerar(proj, ed)
    assert sorted(_ponta(s, b) for b in _faixas(s)) == [((5.0, 0.0), (10.0, 0.0))]


def test_abertura_no_caminho_corta_a_faixa_com_aviso():
    furo = [(1.0, -0.5), (4.0, -0.5), (4.0, 0.5), (1.0, 0.5)]
    proj, ed = _modelo([(0.0, 0.0), (5.0, 0.0)], aberturas=[furo])
    s = portico.gerar(proj, ed)
    assert _faixas(s) == []
    assert any(d.codigo == "S11-FAIXA-LAJE" and "sem caminho" in d.mensagem for d in s.diagnosticos)


@pytest.mark.parametrize("criterio, mestre", [(0.0, None), (None, 1.0)])
def test_criterio_e_diafragma_por_no_mestre_desligam(criterio, mestre):
    proj, ed = _modelo([(0.0, 0.0), (5.0, 0.0)], criterio=criterio, mestre=mestre)
    assert _faixas(portico.gerar(proj, ed)) == []


def _base_fx(proj, ed):
    s = portico.gerar(proj, ed)
    topo = {round(s.no(n).x, 6): n for n in {x.id for x in s.nos} if s.no(n).z == pytest.approx(3.0)
            and abs(s.no(n).y) < 1e-9}
    snap = replace(s, casos=(ct.CasoAnalise("H", "ELU_horizontal"),),
                   cargas_nodais=(ct.CargaNodal("FH", "H", topo[5.0], (F, 0.0, 0.0), (0.0, 0.0, 0.0),
                                                (ct.OrigemAnalitica("T", 1, "carga", None, 0, 1, "teste"),)),))
    r = ss.resolver_snapshot(ct.com_hash(snap), "H")
    return {round(s.no(v.no).x, 6): r.reacoes[v.no][0] for v in s.vinculos}


def test_dois_pilares_iguais_dividem_a_forca_pela_faixa():
    proj, ed = _modelo([(0.0, 0.0), (5.0, 0.0)])
    fx = _base_fx(proj, ed)
    assert fx[0.0] == pytest.approx(-F / 2, rel=1e-3)
    assert fx[5.0] == pytest.approx(-F / 2, rel=1e-3)
    proj0, ed0 = _modelo([(0.0, 0.0), (5.0, 0.0)], criterio=0.0)
    fx0 = _base_fx(proj0, ed0)
    assert fx0[5.0] == pytest.approx(-F, rel=1e-9)
    assert abs(fx0[0.0]) < 1e-9


def test_faixa_atravessa_a_divisa_entre_duas_lajes():
    proj, ed = _modelo([(0.0, 0.0), (5.0, 0.0)])
    piso = ed.pavimentos[1]
    piso.lajes[:] = [el.Laje("L1", contorno=[(-1.0, -1.0), (2.5, -1.0), (2.5, 1.0), (-1.0, 1.0)], espessura=H_LAJE),
                     el.Laje("L2", contorno=[(2.5, -1.0), (6.0, -1.0), (6.0, 1.0), (2.5, 1.0)], espessura=H_LAJE)]
    assert [_ponta(portico.gerar(proj, ed), b) for b in _faixas(portico.gerar(proj, ed))] == [((0.0, 0.0), (5.0, 0.0))]


def test_laje_em_l_sem_caminho_pela_laje_nao_liga():
    proj, ed = _modelo([(0.0, 0.0), (4.0, 4.0)])
    # L: braço em x (0..5, −1..1) e braço em y (3..5, −1..5); a reta de (0, 0) a (4, 4) sai da laje perto de (1,5; 1,5)
    ed.pavimentos[1].lajes[0].contorno = [(-1.0, -1.0), (5.0, -1.0), (5.0, 5.0), (3.0, 5.0), (3.0, 1.0), (-1.0, 1.0)]
    s = portico.gerar(proj, ed)
    assert _faixas(s) == [] and any("sem caminho" in d.mensagem for d in s.diagnosticos)


def test_pilar_que_nasce_na_laje_ganha_apoio_vertical_e_faixas():
    """IP.2 (D-1371, substitui o Q5): a base do pilar que nasce em laje tem o apoio vertical da laje e faixas no plano;
    sem mecanismo."""
    ed = Edificio("F", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("P1", 3.0, 3.0, "Tipo"), Pavimento("P2", 6.0, 3.0, "Tipo")])
    f, p1, p2 = ed.pavimentos
    for i, (x, y, nasce, nasce_em) in enumerate([(0, 0, f, None), (5, 0, f, None), (0, 4, f, None),
                                                 (2.5, 2, p1, "Laje")], start=1):
        p = el.Pilar(f"P{i}", x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=p1.id)
        if nasce_em:
            p.nasce_em = nasce_em
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.20
        ed.pilares.append(p)
    for pv in (p1, p2):
        pv.lajes.append(el.Laje("L", contorno=[(-1, -1), (6, -1), (6, 5), (-1, 5)], espessura=H_LAJE))
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("portico_mola_da_laje", 0.0, "edifício", ed.id))   # D-1371 sem a D-1372
    s = portico.gerar(proj, ed)
    assert not any(d.codigo == "K2-SEM-APOIO" for d in s.erros)
    base = {n.id for n in s.nos if abs(n.x - 2.5) < 1e-9 and abs(n.z - 3.0) < 1e-9}
    assert any({b.no_i, b.no_j} & base for b in _faixas(s))
    assert any(v.no in base and v.restricoes == (False, False, True, False, False, False) for v in s.vinculos)
