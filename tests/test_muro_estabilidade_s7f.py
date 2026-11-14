"""S.7f: estabilidade do muro integrado com as reações do solo do modelo (`analitico.estabilidade_muro`).

Muro reto de (0; 0) a (4; 0), H = 3,0, h = 0,4, B = 2,0, a = 0,3, t = 0,2 (talão 1,5 m), base sobre o solo (Winkler,
kv de Bowles pela σadm = 200 kPa), malha de 0,5 m; aterro de Rankine γ = 18 kN/m³, φ' = 30° (Ka = 1/3), Hf = 2,6 m;
φ' da base = 30°. Combinação C = PP + Empuxo + Peso do aterro (fatores 1). Oráculo à mão, por metro (Das, cap. 8),
pelo equilíbrio do corpo do muro (a mola só pode devolver o que as cargas pedem):

- pesos e braços em torno da ponta: base 25·0,4·2,0 = 20 kN em x = 1,0; fuste acima da base 25·0,2·2,6 = 13 kN na
  superfície média x = 0,4; aterro sobre o talão 18·2,6·1,5 = 70,2 kN em x = 0,5 + 0,75 = 1,25; N = 103,2 kN;
  ΣW·x = 20 + 5,2 + 87,75 = 112,95 kN·m;
- empuxo E = (1/3)·18·2,6²/2 = 20,28 kN a y = 0,4 + 2,6/3 = 1,26667 m do fundo; H = 20,28 kN (o solo segura);
- momento em torno da aresta da ponta no fundo: M = 112,95 − 20,28·1,26667 = 87,2620 kN·m; x_R = M/N = 0,845562;
  e = 1,0 − 0,845562 = 0,154438 m < B/6 (trapézio); e/B = 0,077219;
- σmáx = 103,2/2,0·(1 + 6·0,154438/2,0) = 75,5070 kPa (sem água);
- deslizamento: FS = 103,2·0,363970/20,28 = 37,5617/20,28 = 1,85216.
"""
from __future__ import annotations

import math

import pytest

from estructo.analitico import cargas, portico
from estructo.analitico import estabilidade_muro as est
from estructo.analitico import etapas_muro as et
from estructo.analitico.combinacoes import CombinacaoAnalise, combinar
from estructo.analitico.solver import snapshot as ss
from estructo.fundacoes.muros.motor import estabilidade as me
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo import muros as mu
from estructo.modelo.empuxo import Empuxo

C = CombinacaoAnalise("C", "característica", (("PP", 1.0), ("Empuxo", 1.0), ("Peso do aterro", 1.0)))


def _projeto(laje=False, nivel_agua=None):
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo")])
    ed.empuxo = Empuxo(metodo="Rankine", gama=18.0, gama_sat=20.0, phi=math.radians(30.0), coesao=0.0,
                       delta=math.radians(20.0), sobrecarga=0.0, nivel_agua=nivel_agua)
    m = mu.Muro(nome="M1", pontos=[(0.0, 0.0), (4.0, 0.0)], altura=3.0, altura_base=0.4, largura_base=2.0, ponta=0.3,
                espessura_topo=0.2, espessura_base=0.2, integrado=True, tensao_admissivel=200.0,
                atrito_base=math.radians(30.0), lado_aterro="Direito")
    ed.pavimentos[0].muros.append(m)
    if laje:
        ed.pavimentos[0].lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0)],
                                              espessura=0.12))
    proj = Projeto(edificios=[ed])
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert snap.erros == []
    return proj, ed, m, snap


def _combinado(snap):
    return combinar({c: ss.resolver_snapshot(snap, c) for c, _f in C.parcelas}, C)


def test_reacoes_e_verificacoes_contra_o_calculo_a_mao():
    proj, ed, m, snap = _projeto()
    rc = _combinado(snap)
    (r,) = est.reacoes_do_solo(snap, rc.deslocamentos, m)
    assert (r.ocorrencia, r.trecho, r.comprimento) == (1, 0, pytest.approx(4.0))
    assert r.N == pytest.approx(103.2, rel=1e-6)
    assert r.H == pytest.approx(20.28, rel=1e-6)
    assert r.M == pytest.approx(87.2620, rel=1e-5)
    (v,) = est.verificar(proj, ed, snap, m, "C", rc.deslocamentos)
    checks = {c["verificacao"]: c for c in v.checks}
    assert checks["FS deslizamento"]["valor"] == pytest.approx(1.85216, rel=1e-5)
    assert checks["Excentricidade e/B"]["valor"] == pytest.approx(0.077219, rel=1e-4)
    assert checks["Tensão na base σmáx"]["valor"] == pytest.approx(75.5070, rel=1e-5)
    assert checks["FS tombamento"]["estado"] == me.NAO_APLICAVEL
    assert checks["FS tombamento"]["detalhe"] == est.TOMBAMENTO_BALANCO
    assert v.U == 0.0 and v.estado == me.ATENDE


def test_subpressao_linear_e_criterios():
    """NA a 1,4 m do fundo (hw = 1,4): U = 10·1,4·2,0/2 = 14 kN/m em x = 2B/3; N' = N − U no deslizamento."""
    _p, ed0, _m, _s = _projeto()
    proj, ed, m, snap = _projeto(nivel_agua=ed0.instancias()[0].cota - 3.0 + 1.4)
    rc = _combinado(snap)
    (r,) = est.reacoes_do_solo(snap, rc.deslocamentos, m)
    (v,) = est.verificar(proj, ed, snap, m, "C", rc.deslocamentos)
    assert v.U == pytest.approx(14.0, rel=1e-12)
    fs = {c["verificacao"]: c for c in v.checks}["FS deslizamento"]["valor"]
    assert fs == pytest.approx((r.N - 14.0) * math.tan(math.radians(20.0)) / r.H, rel=1e-9)
    m.tensao_admissivel = 10.0                                   # σadm baixa: a tensão não atende
    (v,) = est.verificar(proj, ed, snap, m, "C", rc.deslocamentos)
    assert v.estado == me.NAO_ATENDE
    m.atrito_base = None
    with pytest.raises(ValueError, match="φ'"):
        est.verificar(proj, ed, snap, m, "C", rc.deslocamentos)


def test_topo_travado_tombamento_nao_se_aplica():
    """Laje só sobre este muro: o topo é travado (empuxo em repouso, K0 = 0,5, D-198), mas a laje não tem outro apoio
    horizontal, então todo o empuxo volta ao solo: H = 0,5·18·2,6²/2 = 30,42 kN/m."""
    proj, ed, m, snap = _projeto(laje=True)
    travadas = set(et.topos_travados(snap, m.id))
    assert travadas == {1}
    rc = _combinado(snap)
    (v,) = est.verificar(proj, ed, snap, m, "C", rc.deslocamentos, travadas=travadas)
    assert {c["verificacao"]: c for c in v.checks}["FS tombamento"]["detalhe"] == est.TOMBAMENTO_TRAVADO
    assert v.reacao.H == pytest.approx(30.42, rel=1e-6)


def test_base_engastada_nao_tem_reacao_do_solo():
    from estructo.modelo import Criterio
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo")])
    m = mu.Muro(nome="M1", pontos=[(0.0, 0.0), (4.0, 0.0)], integrado=True, tensao_admissivel=200.0)
    ed.pavimentos[0].muros.append(m)
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("muros_base_engastada", 1.0, "edifício", ed.id))
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert est.reacoes_do_solo(snap, ss.resolver_snapshot(snap, "PP").deslocamentos, m) == []


def test_muro_em_l_fecha_o_equilibrio_vertical_por_trecho():
    """Muro em L (dois trechos): Σ N·L dos trechos = a carga vertical do caso PP (`cargas.balanco`), equilíbrio."""
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo")])
    m = mu.Muro(nome="M1", pontos=[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)], altura=3.0, altura_base=0.4,
                largura_base=2.0, ponta=0.3, espessura_topo=0.2, espessura_base=0.2, integrado=True,
                tensao_admissivel=200.0, atrito_base=math.radians(30.0), lado_aterro="Direito")
    ed.pavimentos[0].muros.append(m)
    proj = Projeto(edificios=[ed])
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    rs = est.reacoes_do_solo(snap, ss.resolver_snapshot(snap, "PP").deslocamentos, m)
    assert [r.trecho for r in rs] == [0, 1]
    assert sum(r.N * r.comprimento for r in rs) == pytest.approx(cargas.balanco(snap)["PP"][0], rel=1e-6)
