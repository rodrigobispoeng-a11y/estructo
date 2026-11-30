"""S.11e3g (D-1054, Eng. Rodrigo 30/11/2026): verticais em dois pórticos, como o TQS (principal e VTN).

Oráculo à mão (encurtamento elástico de barra com força axial, Beer e Johnston, *Resistência dos Materiais*, 3.ª ed.,
2.8: δ = P·L/(E·A)): pilar 20 × 40 de 3 m engastado na base, força vertical P = 500 kN no topo, caso do conjunto
ELU_vertical. E do pórtico = 1,1·Ecs do C30 (NBR 6118:2023, 8.2.8, granito: Eci = 5600·√30 = 30 672,46 MPa,
αi = 0,875, Ecs = 26 838,4 MPa; 1,1·Ecs = 29 522,3 MPa, D-261), A = 0,08 m²:
- pórtico principal, área × max(MULAXI = 3, MULETR = 10) = 10: δ = 500·3/(29 522 300·0,08·10) = 6,3511·10⁻⁵ m;
- VTN, área × MULAXI = 3: δ = 500·3/(29 522 300·0,08·3) = 2,11704·10⁻⁴ m;
- critério `portico_vtn` = 0: só × 3 no principal, sem VTN.
Tolerância 10⁻⁶ (conta fechada), fixada antes de rodar.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import portico
from estructo.analitico import vtn as vt
from estructo.analitico.solver import snapshot as ss
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

P, H, A = 500.0, 3.0, 0.08
E = 5600 * 30 ** 0.5 * (0.8 + 0.2 * 30 / 80) * 1.1 * 1000.0          # kN/m²


def _snap(**criterios):
    ed = Edificio("T", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, H, "Fundação"),
                                                  Pavimento("Piso", H, 3.0, "Tipo")])
    fund = ed.pavimentos[0]
    p = el.Pilar("P1", x=0.0, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.40
    ed.pilares.append(p)
    proj = Projeto(edificios=[ed])
    for k, v in criterios.items():
        proj.criterios.append(Criterio(k, v, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert s.erros == []
    topo = max(s.nos, key=lambda n: n.z).id
    o = (ct.OrigemAnalitica("T", 1, "carga", None, 0, 1, "teste"),)
    s = ct.com_hash(replace(s, casos=(ct.CasoAnalise("PP", "ELU_vertical", "teste"),
                                      ct.CasoAnalise("V", "ELU_horizontal", "teste", tipo=cb.VENTO)),
                            cargas=(), cargas_concentradas=(),
                            cargas_nodais=(ct.CargaNodal("P", "PP", topo, (0.0, 0.0, -P), (0.0, 0.0, 0.0), o),
                                           ct.CargaNodal("F", "V", topo, (10.0, 0.0, 0.0), (0.0, 0.0, 0.0), o))))
    return s, topo


def test_principal_x10_e_vtn_x3_pelo_encurtamento():
    s, topo = _snap()
    r = cm.resolver_casos(s)
    assert vt.fatores(s) == (10.0, 3.0)
    assert r["PP"].deslocamentos[topo][2] == pytest.approx(-P * H / (E * A * 10), rel=1e-6)
    assert -P * H / (E * A * 10) == pytest.approx(-6.3511e-5, rel=1e-4)
    s2 = vt.portico_vtn(s)
    r2 = vt.resolver_vtn(s, r, s2, ss.resolver_snapshot)
    assert r2["PP"].deslocamentos[topo][2] == pytest.approx(-P * H / (E * A * 3), rel=1e-6)
    assert -P * H / (E * A * 3) == pytest.approx(-2.11704e-4, rel=1e-4)
    # o horizontal é o mesmo nos dois (área × 1 no ELU_horizontal), com o hash do VTN para a superposição
    assert r2["V"].deslocamentos == r["V"].deslocamentos and r2["V"].hash_snapshot == s2.hash
    assert any(x.chave == "vtn" for x in s2.parametros)


def test_criterio_desligado_volta_ao_mulaxi_sem_vtn():
    s, topo = _snap(portico_vtn=0.0)
    assert vt.fatores(s) is None and vt.portico_vtn(s) is None
    assert cm.resolver_casos(s)["PP"].deslocamentos[topo][2] == pytest.approx(-P * H / (E * A * 3), rel=1e-6)


def test_muletr_nao_maior_que_mulaxi_nao_cria_vtn():
    s, _ = _snap(portico_transicao_multiplicador=3.0)
    assert vt.portico_vtn(s) is None


def test_pilares_tomam_a_envoltoria_com_o_vtn_e_o_p_delta_so_no_principal():
    s, _ = _snap()
    r = cm.resolver_casos(s)
    vtn = (vt.portico_vtn(s), None)
    vtn = (vtn[0], vt.resolver_vtn(s, r, vtn[0], ss.resolver_snapshot))
    c1 = cm.CombinacaoAnalise("ELU1", cb.ELU, (("PP", 1.4),))
    c2 = cm.CombinacaoAnalise("ELU2", cb.ELU, (("PP", 1.4), ("V", 0.84)))
    pdelta = cm.CombinacaoAnalise("ELU2", cb.ELU, (("PP", 1.4), ("ELU2|V P-Δ", 0.84)))
    avisos = []
    ext = pm.esforcos_do_vtn(vtn, [c1, c2], {"ELU2": (pdelta, 1.2)}, avisos)
    assert {e.combinacao for e in ext} == {"ELU1 (VTN)"}
    assert any("D-1054" in a for a in avisos)
    # isostático: a normal é a mesma nos dois pórticos (só o encurtamento muda)
    base = min(ext, key=lambda e: e.cota)
    assert abs(base.N) == pytest.approx(1.4 * P, rel=1e-6)


def test_combinacao_majorada_pelo_gama_z_fica_na_envoltoria_do_vtn():
    s, _ = _snap()
    r = cm.resolver_casos(s)
    s2 = vt.portico_vtn(s)
    vtn = (s2, vt.resolver_vtn(s, r, s2, ss.resolver_snapshot))
    c2 = cm.CombinacaoAnalise("ELU2", cb.ELU, (("PP", 1.4), ("V", 0.84)))
    maj = cm.CombinacaoAnalise("ELU2", cb.ELU, (("PP", 1.4), ("V", 0.84 * 1.1)))
    avisos = []
    ext = pm.esforcos_do_vtn(vtn, [c2], {"ELU2": (maj, 1.1579)}, avisos)
    assert {e.combinacao for e in ext} == {"ELU2 (VTN)"} and avisos == []
    assert all(e.segunda_ordem_global for e in ext)
    # isostático: o momento na base é o do vento majorado, 0,84·1,1·10·3 (o VTN só muda as verticais)
    base = min(ext, key=lambda e: e.cota)
    assert max(abs(base.Mx), abs(base.My)) == pytest.approx(0.84 * 1.1 * 10.0 * 3.0, rel=1e-6)


def test_fundacao_toma_as_combinacoes_do_vtn_menos_as_do_p_delta():
    """S.11e3g2: as ações na fundação também saem do VTN, com o nome marcado; no pilar isostático a normal na base é
    1,4·P nos dois pórticos (à mão) e o momento do vento majorado pelo γz é 0,84·1,1·F·H; a do P-Δ fica de fora."""
    s, _ = _snap()
    r = cm.resolver_casos(s)
    s2 = vt.portico_vtn(s)
    vtn = (s2, vt.resolver_vtn(s, r, s2, ss.resolver_snapshot))
    c1 = cm.CombinacaoAnalise("ELU1", cb.ELU, (("PP", 1.4),))
    c2 = cm.CombinacaoAnalise("ELU2", cb.ELU, (("PP", 1.4), ("V", 0.84)))
    c3 = cm.CombinacaoAnalise("ELU3", cb.ELU, (("PP", 1.4), ("V", 0.84)))
    mapa = {"ELU2": (cm.CombinacaoAnalise("ELU2", cb.ELU, (("PP", 1.4), ("V", 0.84 * 1.1))), 1.1579),
            "ELU3": (cm.CombinacaoAnalise("ELU3", cb.ELU, (("PP", 1.4), ("ELU3|V P-Δ", 0.84))), 1.2)}
    cv, mv, fora = pm.combinacoes_do_vtn(vtn, [c1, c2, c3], mapa)
    assert [c.nome for c in cv] == ["ELU1 (VTN)", "ELU2 (VTN)"] and fora == ["ELU3"]
    assert set(mv) == {"ELU2 (VTN)"} and mv["ELU2 (VTN)"][0].nome == "ELU2 (VTN)"
    acoes = cm.acoes_na_fundacao(s2, vtn[1], cv, mv)
    (e1,) = acoes["ELU1 (VTN)"].values()
    (e2,) = acoes["ELU2 (VTN)"].values()
    assert e1.N == pytest.approx(1.4 * P, rel=1e-6)
    assert max(abs(e2.Mx), abs(e2.My)) == pytest.approx(0.84 * 1.1 * 10.0 * H, rel=1e-6)
    assert pm.combinacoes_do_vtn(None, [c1], {}) == ([], {}, [])
