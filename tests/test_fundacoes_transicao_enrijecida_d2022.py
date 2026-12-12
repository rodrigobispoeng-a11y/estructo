"""D-2022 (C5, fundações da OBRA-3): sapatas e blocos na envoltória do pórtico com a transição enrijecida e do VTN.

Oráculo do modelo (TQS V22, OBRA-3 R02, ESPACIAL/FLCARRPO.LST): o grupo ELU2 «Verificações de estado limite último -
Pilares e fundações» reúne as combinações 11/12 (casos 1–5, os principais, com a viga de transição × MULETR) e 23/24
(casos 7–10, VTN); FUNDAC/PRESAP.LST carrega as sapatas só com 11, 12, 23 e 24 (S2: N 27,02 tf na 11, 22,98 na 23).
Não há um terceiro pórtico elástico. Com o critério `fundacoes_envoltoria_elastico_com_transicao` desligado (como o
TQS), o elástico só fica com as combinações que o enrijecido não monta (P-Δ), como nos pilares (D-2020); ligado (padrão
até a decisão do Eng. Rodrigo, hipótese conservadora da D-2022), o elástico inteiro continua e o enrijecido se soma.

Caso à mão (o mesmo de `test_pilar_nascendo_carga`): Fundação 0, Piso 1 em 3 m, Cobertura em 6 m; P1 (0; 0) e P2
(6; 0) da fundação ao Piso 1; P4 (3; 4) da fundação à cobertura; P3 (3; 0) nasce na VA (0; 0)–(6; 0) do Piso 1 e vai
à cobertura; VB (3; 0)–(3; 4) na cobertura com 10 kN/m permanente.
- Equilíbrio vertical do caso Permanente: só a parede da VB, 10 kN/m × 4,00 m = 40,0 kN nas bases de P1, P2 e P4.
- Simetria da VA em torno do P3: P1 e P2 recebem o mesmo.
- A VA enrijecida desce menos sob o P3, que passa a tomar mais da VB: P1 + P2 no enrijecido > no elástico, e menos
  que os 40,0 kN da VB inteira.
"""
from __future__ import annotations

import pytest

from estructo.analitico import combinacoes as cm
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

SUF = pm.SUFIXO_ENRIJECIDO


def _pilar(ed, nome, x, y, nasce, morre, **kw):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=morre.id, **kw)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.20
    ed.pilares.append(p)
    return p


def _como_tqs(proj, ed):
    proj.criterios.append(Criterio("fundacoes_envoltoria_elastico_com_transicao", False, "edifício", ed.id))


def _caso():
    ed = Edificio("Transição", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                          Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                                                          Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, piso, cob = ed.pavimentos
    p1 = _pilar(ed, "P1", 0.0, 0.0, fund, fund)
    p2 = _pilar(ed, "P2", 6.0, 0.0, fund, fund)
    p4 = _pilar(ed, "P4", 3.0, 4.0, fund, piso)
    _pilar(ed, "P3", 3.0, 0.0, piso, piso, nasce_em="Viga")
    piso.vigas.append(el.Viga("VA", b=0.20, h=0.50, pontos=[(0.0, 0.0), (6.0, 0.0)]))
    cob.vigas.append(el.Viga("VB", b=0.20, h=0.50, pontos=[(3.0, 0.0), (3.0, 4.0)],
                             cargas=[el.CargaAplicada("Permanente", 10.0, "parede")]))
    return proj, ed, p1, p2, p4


@pytest.fixture(scope="module")
def caso():
    proj, ed, p1, p2, p4 = _caso()
    port = pm.portico_resolvido(proj, ed, "teste")
    _como_tqs(proj, ed)
    return proj, ed, p1, p2, p4, port


def test_fundacao_toma_o_enrijecido_e_o_vtn_sem_o_elastico(caso):
    proj, ed, p1, p2, p4, port = caso
    assert port.enrijecido is not None and port.vtn is not None
    snap, res, combs, _av = port
    perm = cm.CombinacaoAnalise("G", "característica", (("Permanente", 1.0),))
    todas, acoes = pm.acoes_das_fundacoes(proj, ed, port, snap, res, [perm], {}, [])
    assert [c.nome for c in todas] == ["G" + SUF, "G (VTN)"]          # o elástico sai: o enrijecido monta a G
    enr, vtn = acoes["G" + SUF], acoes["G (VTN)"]
    # equilíbrio à mão: 40,0 kN da VB nas bases, nos dois pórticos
    assert sum(enr[p.id].N for p in (p1, p2, p4)) == pytest.approx(40.0, abs=1e-6)
    assert sum(vtn[p.id].N for p in (p1, p2, p4)) == pytest.approx(40.0, abs=1e-6)
    assert enr[p1.id].N == pytest.approx(enr[p2.id].N, rel=1e-6)                      # simetria da VA
    elastico = cm.acoes_na_fundacao(snap, res, [perm])["G"]
    assert elastico[p1.id].N + elastico[p2.id].N < enr[p1.id].N + enr[p2.id].N < 40.0


def test_combinacao_do_p_delta_fica_no_elastico_e_criterio_devolve_o_elastico(caso):
    proj, ed, p1, _p2, _p4, port = caso
    snap, res, _combs, _av = port
    c1 = cm.CombinacaoAnalise("ELU1", "ELU", (("Permanente", 1.4),))
    c2 = cm.CombinacaoAnalise("ELU2", "ELU", (("Permanente", 1.4),))
    # a ELU2 só existe com um caso do P-Δ (do elástico): o enrijecido e o VTN não a montam
    res_pd = {**res, "ELU2|Permanente P-Δ": res["Permanente"]}
    mapa = {"ELU2": (cm.CombinacaoAnalise("ELU2", "ELU", (("ELU2|Permanente P-Δ", 1.4),)), 1.2)}
    avisos: list = []
    todas, acoes = pm.acoes_das_fundacoes(proj, ed, port, snap, res_pd, [c1, c2], mapa, avisos)
    assert [c.nome for c in todas] == ["ELU2", "ELU1" + SUF, "ELU1 (VTN)"]
    assert set(acoes) == {c.nome for c in todas}
    assert any("P-Δ" in a for a in avisos)
    # sim (padrão da D-2022 até a decisão): o elástico inteiro também entra
    antes = list(proj.criterios)
    proj.criterios[:] = [Criterio("fundacoes_envoltoria_elastico_com_transicao", True, "edifício", ed.id)]
    try:
        todas, _ = pm.acoes_das_fundacoes(proj, ed, port, snap, res_pd, [c1, c2], mapa, [])
    finally:
        proj.criterios[:] = antes
    assert [c.nome for c in todas] == ["ELU1", "ELU2", "ELU1" + SUF, "ELU1 (VTN)"]


def test_padrao_conservador_mantem_o_elastico_e_soma_o_enrijecido():
    """D-2022 (padrão sim até a decisão): a envoltória só ganha combinações; nenhuma do elástico sai."""
    proj, ed, *_ = _caso()
    port = pm.portico_resolvido(proj, ed, "teste")
    snap, res, combs, _av = port
    todas, _ = pm.acoes_das_fundacoes(proj, ed, port, snap, res, combs[:1], {}, [])
    assert [c.nome for c in todas] == [combs[0].nome, combs[0].nome + SUF, combs[0].nome + " (VTN)"]


def test_sem_transicao_nada_muda(caso):
    proj, ed, _p1, _p2, _p4, port = caso
    snap, res, combs, _av = port

    class SoVtn(tuple):
        enrijecido = None
        vtn = port.vtn
    todas, _ = pm.acoes_das_fundacoes(proj, ed, SoVtn(port), snap, res, combs[:2], {}, [])
    assert [c.nome for c in todas] == [combs[0].nome, combs[1].nome, combs[0].nome + " (VTN)",
                                       combs[1].nome + " (VTN)"]


def test_sapata_recebe_as_combinacoes_enrijecidas(caso):
    from estructo.fundacoes.sapatas import processamento as sp
    proj, ed, p1, _p2, _p4, port = caso
    snap, res, combs, _av = port
    fund = ed.pavimentos[0]
    s = el.Sapata("S1", origem=(0.0, 0.0), contorno=[(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)],
                  pilares=[p1.id])
    fund.sapatas.append(s)
    try:
        por = sp.combinacoes_das_sapatas(ed, snap, res, combs, {}, vtn=port.vtn, enrijecido=port.enrijecido,
                                         projeto=proj)
    finally:
        fund.sapatas.remove(s)
    nomes = {c.nome for c in por[s.id]}
    assert any(n.endswith(SUF) for n in nomes) and any(n.endswith(" (VTN)") for n in nomes)
    assert not any(n == c.nome for c in combs for n in nomes)          # o enrijecido monta todas: sem o elástico
