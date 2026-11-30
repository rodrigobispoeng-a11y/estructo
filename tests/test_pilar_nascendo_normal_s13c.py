"""S.13c (D-1055): a carga do pilar que nasce em viga na grelha da planta dele pela normal do pórtico enrijecido, como o
TQS (rodada FRONTEIRA, 29/11/2026: a carga do P7 na V2 do Piso 1 da grelha do TQS é a N do pórtico, 7,97 tf), no lugar
da descida pelas grelhas de cima (D-995, a favor da segurança).

Caso isostático (oráculo à mão, antes do código): Fundação 0, Piso 1 em 3 m, Cobertura em 6 m.
- P1 (0; 0) e P2 (6; 0), 20 × 20, da fundação ao Piso 1; VA (0; 0)–(6; 0), 20 × 50, no Piso 1.
- P3 (3; 0), 20 × 20, nasce na VA (nasce_em = Viga) e vai à cobertura: um lance de 3 m, o único pilar dela.
- Cobertura: VB (1; 0)–(5; 0), 20 × 50, em balanço dos dois lados do P3, com 10 kN/m permanente e 5 kN/m variável.
- Corpo livre da VB com o lance do P3 (Beer e Johnston, *Estática*, 9.ª ed., 4.1): só o P3 apoia a VB, logo a normal
  na base do lance é a carga toda da VB, qualquer que seja a rigidez das barras:
  Permanente 10 × 4,00 = 40,0 kN; Variável 5 × 4,00 = 20,0 kN (compressão).
- A grelha do Piso 1 recebe essas forças no nó do P3 sobre a VA (a VA não tem carga lançada): Σ reações = 40,0 kN no
  Permanente.
"""
import pytest

from estructo.analitico import pilares_nascendo as pn
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.vigas import processamento as pv

from test_pilar_nascendo_carga import _caso as _caso_d995, _pilar, _soma_reacoes


def _caso():
    ed = Edificio("Transição isostática", "Residencial",
                  pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                              Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, piso, cob = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, fund, fund)
    _pilar(ed, "P2", 6.0, 0.0, fund, fund)
    p3 = _pilar(ed, "P3", 3.0, 0.0, piso, piso, nasce_em="Viga")
    piso.vigas.append(el.Viga("VA", b=0.20, h=0.50, pontos=[(0.0, 0.0), (6.0, 0.0)]))
    cob.vigas.append(el.Viga("VB", b=0.20, h=0.50, pontos=[(1.0, 0.0), (5.0, 0.0)],
                             cargas=[el.CargaAplicada("Permanente", 10.0, "parede"),
                                     el.CargaAplicada("Variável", 5.0, "uso")]))
    return proj, ed, piso, p3


def _portico(proj, ed):
    from estructo.aplicacoes import pilares_do_modelo as pm
    return pm.portico_resolvido(proj, ed, "teste")


def _carga_no_piso(proc, pilar, caso):
    cs = [c for c in proc.snapshot.cargas_concentradas if c.origem[0].elemento_id == pilar.id and c.caso == caso]
    assert len(cs) == 1
    return -cs[0].forca[2]


def test_normal_na_base_do_lance_pelo_corpo_livre():
    proj, ed, _piso, p3 = _caso()
    port = _portico(proj, ed)
    assert port.enrijecido is not None                     # a VA é transição (o P3 nasce nela)
    n = pn.normais_do_portico(ed, port)[p3.id]
    assert n["Permanente"] == pytest.approx(40.0, abs=1e-3)
    assert n["Variável"] == pytest.approx(20.0, abs=1e-3)


def test_grelha_do_piso_recebe_a_normal_do_portico():
    proj, ed, piso, p3 = _caso()
    proc = pv.resolver_grelha(proj, ed, piso.id, 1, portico=_portico(proj, ed))
    assert _carga_no_piso(proc, p3, "Permanente") == pytest.approx(40.0, abs=1e-3)
    assert _carga_no_piso(proc, p3, "Variável") == pytest.approx(20.0, abs=1e-3)
    assert _soma_reacoes(proc, "Permanente") == pytest.approx(40.0, abs=1e-3)
    codigos = {d.codigo for d in proc.snapshot.diagnosticos}
    assert "K4-NASCENDO" in codigos and "K4-NASCENDO-DESCIDA" not in codigos


def test_hiperestatico_a_grelha_leva_a_mesma_normal_do_portico_enrijecido():
    """No caso do D-995 (VB entre o P3 e o P4) a normal depende das rigidezes: a grelha leva a do pórtico enrijecido,
    caso a caso (a do PP inclui o peso do lance, que está na barra)."""
    proj, ed, piso, _cob, p3, _va, _vb = _caso_d995()
    port = _portico(proj, ed)
    n = pn.normais_do_portico(ed, port)[p3.id]
    proc = pv.resolver_grelha(proj, ed, piso.id, 1, portico=port)
    for caso in ("PP", "Permanente"):
        assert _carga_no_piso(proc, p3, caso) == pytest.approx(n[caso], abs=1e-6)
    assert n["Permanente"] != pytest.approx(20.0, abs=1e-2)   # a descida (D-995) daria 20,0 kN


def test_criterio_0_mantem_a_descida():
    proj, ed, piso, _cob, p3, _va, _vb = _caso_d995()
    proj.criterios.append(Criterio("grelha_transicao_normal_portico", 0.0, "edifício", ed.id))
    proc = pv.resolver_grelha(proj, ed, piso.id, 1, portico=_portico(proj, ed))
    assert _carga_no_piso(proc, p3, "Permanente") == pytest.approx(20.0, abs=1e-3)   # 10 × 4 / 2 (D-995)
    assert "K4-NASCENDO-DESCIDA" not in {d.codigo for d in proc.snapshot.diagnosticos}


def test_sem_portico_a_descida_avisada():
    proj, ed, piso, _cob, p3, _va, _vb = _caso_d995()
    proc = pv.resolver_grelha(proj, ed, piso.id, 1)
    assert _carga_no_piso(proc, p3, "Permanente") == pytest.approx(20.0, abs=1e-3)
    assert "K4-NASCENDO-DESCIDA" in {d.codigo for d in proc.snapshot.diagnosticos}


def test_sem_transicao_enrijecida_usa_o_portico_principal():
    """MULETR = 1: sem o segundo pórtico, a normal é a do principal (no isostático, a mesma carga da VB)."""
    proj, ed, piso, p3 = _caso()
    proj.criterios.append(Criterio("portico_transicao_multiplicador", 1.0, "edifício", ed.id))
    port = _portico(proj, ed)
    assert port.enrijecido is None
    assert pn.normais_do_portico(ed, port)[p3.id]["Permanente"] == pytest.approx(40.0, abs=1e-3)


def test_processamento_global_leva_a_normal_do_portico_a_grelha():
    """O global resolve o pórtico antes das grelhas (serial) e a planta do pilar nascendo sai pela normal dele."""
    from estructo import execucao_global as eg
    proj, ed, piso, p3 = _caso()
    r = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"])
    proc = r.vigas[piso.id]
    assert _carga_no_piso(proc, p3, "Permanente") == pytest.approx(40.0, abs=1e-3)
    assert "K4-NASCENDO-DESCIDA" not in {d.codigo for d in proc.snapshot.diagnosticos}


def test_global_com_processos_refaz_a_planta_com_o_portico():
    """Com processos, as grelhas rodam sem o pórtico; a planta do pilar nascendo refaz com ele pronto."""
    from estructo import execucao_global as eg
    proj, ed, piso, p3 = _caso()
    r = eg.executar(proj, ed, eg.DIMENSIONAR["vigas"], processos=2)
    assert _carga_no_piso(r.vigas[piso.id], p3, "Permanente") == pytest.approx(40.0, abs=1e-3)
