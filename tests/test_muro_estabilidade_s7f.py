"""S.7f: estabilidade do muro integrado com as reações do solo do modelo (`analitico.estabilidade_muro`).

Muro reto de (0; 0) a (4; 0), H = 3,0, h = 0,4, B = 2,0, a = 0,3, t = 0,2 (talão 1,5 m), base sobre o solo (Winkler,
kv de Bowles pela σadm = 200 kPa), malha de 0,5 m; aterro de Rankine γ = 18 kN/m³, φ' = 30° (Ka = 1/3), Hf = 2,6 m;
φ' da base = 30°. Combinação C = PP + Empuxo + Peso do aterro (fatores 1). Oráculo à mão, por metro, pelo método do
plano vertical no fim do talão (Das, *Principles of Foundation Engineering*, 7.ª ed., cap. 8, Rankine):

- pesos e braços em torno da ponta: base 25·0,4·2,0 = 20 kN em x = 1,0; fuste acima da base 25·0,2·2,6 = 13 kN na
  superfície média x = 0,4; aterro sobre o talão 18·2,6·1,5 = 70,2 kN em x = 0,5 + 0,75 = 1,25; N = 103,2 kN;
  ΣW·x = 20 + 5,2 + 87,75 = 112,95 kN·m;
- empuxo no plano pelo talão, de 0 a 3,0 m: E = (1/3)·18·3,0²/2 = 27,0 kN a y = 3,0/3 = 1,0 m do fundo;
- momento em torno da aresta da ponta no fundo: M = 112,95 − 27,0·1,0 = 85,95 kN·m; x_R = M/N = 0,832849;
  e = 1,0 − 0,832849 = 0,167151 m < B/6 (trapézio); e/B = 0,0835756;
- σmáx = 103,2/2,0·(1 + 6·0,167151/2,0) = 77,475 kPa (sem água);
- deslizamento: FS = 103,2·tg 20°/27,0 = 37,5617/27,0 = 1,391175.

O modelo carrega o fuste de h para cima (S.7c): a reação do solo dele dá H = (1/3)·18·2,6²/2 = 20,28 kN e
M = 112,95 − 20,28·(0,4 + 2,6/3) = 87,262 kN·m; a faixa de 0 a h do plano entra na verificação:
ΔE = 6·∫₀^0,4 (3 − y) dy = 6,72 kN e ΔM = 6·∫₀^0,4 (3 − y)·y dy = 1,312 kN·m (27,0 e 85,95, acima).
Segundo oráculo, independente: o motor do MuroCalc (P.6c8a, `verificar_muro`, validado no Ex. 8.1 de Das) no mesmo
muro isolado, que dá o mesmo FS, e/B e σmáx (sem cargas do edifício e sem água, o integrado sem travamento é o
mesmo corpo).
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
                espessura_topo=0.2, espessura_base=0.2, integrado=True, drenagem_eficaz=True, tensao_admissivel=200.0,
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
    (v,) = est.verificar(proj, ed, snap, m, C, rc.deslocamentos)
    assert (v.H, v.M) == (pytest.approx(27.0, rel=1e-6), pytest.approx(85.95, rel=1e-5))
    checks = {c["verificacao"]: c for c in v.checks}
    assert checks["FS deslizamento"]["valor"] == pytest.approx(1.391175, rel=1e-5)
    assert checks["Excentricidade e/B"]["valor"] == pytest.approx(0.0835756, rel=1e-4)
    assert checks["Tensão na base σmáx"]["valor"] == pytest.approx(77.475, rel=1e-5)
    # o motor do MuroCalc no muro isolado (drenagem eficaz: sem água, como o modelo)
    from estructo.fundacoes.muros.estabilidade import verificar_muro
    (iso,) = verificar_muro(ed, m, proj, drenagem_eficaz=True).etapas
    motor = {c["verificacao"]: c for c in iso.checks}
    for nome in ("FS deslizamento", "Excentricidade e/B", "Tensão na base σmáx"):
        assert checks[nome]["valor"] == pytest.approx(motor[nome]["valor"], rel=1e-5), nome
    assert checks["FS tombamento"]["estado"] == me.NAO_APLICAVEL
    assert checks["FS tombamento"]["detalhe"] == est.TOMBAMENTO_BALANCO
    assert v.U == 0.0
    assert checks["FS deslizamento"]["estado"] == me.NAO_ATENDE and v.estado == me.NAO_ATENDE   # 1,39 < 1,5
    assert checks["Excentricidade e/B"]["estado"] == checks["Tensão na base σmáx"]["estado"] == me.ATENDE


def test_subpressao_linear_e_criterios():
    """NA a 1,4 m do fundo (hw = 1,4): U = 10·1,4·2,0/2 = 14 kN/m em x = 2B/3; N' = N − U no deslizamento."""
    _p, ed0, _m, _s = _projeto()
    proj, ed, m, snap = _projeto(nivel_agua=ed0.instancias()[0].cota - 3.0 + 1.4)
    rc = _combinado(snap)
    (r,) = est.reacoes_do_solo(snap, rc.deslocamentos, m)
    (v,) = est.verificar(proj, ed, snap, m, C, rc.deslocamentos)
    assert v.U == pytest.approx(14.0, rel=1e-12)
    fs = {c["verificacao"]: c for c in v.checks}["FS deslizamento"]["valor"]
    assert fs == pytest.approx((r.N - 14.0) * math.tan(math.radians(20.0)) / v.H, rel=1e-9)
    # a faixa de 0 a h com água: σ'v(y) = 18·1,6 + 10·(1,4 − y), u = 10·(1,4 − y); p = σ'v/3 + u
    p = [18.0 * 1.6 / 3 + (10.0 / 3 + 10.0) * (1.4 - y) for y in (0.0, 0.2, 0.4)]
    assert v.H - r.H == pytest.approx(0.4 / 6 * (p[0] + 4 * p[1] + p[2]), rel=1e-9)
    m.tensao_admissivel = 10.0                                   # σadm baixa: a tensão não atende
    (v,) = est.verificar(proj, ed, snap, m, C, rc.deslocamentos)
    assert v.estado == me.NAO_ATENDE
    m.atrito_base = None
    with pytest.raises(ValueError, match="φ'"):
        est.verificar(proj, ed, snap, m, C, rc.deslocamentos)


def test_topo_travado_tombamento_nao_se_aplica():
    """Laje só sobre este muro: o topo é travado (empuxo em repouso, K0 = 0,5, D-198), mas a laje não tem outro apoio
    horizontal, então todo o empuxo do fuste volta ao solo: 0,5·18·2,6²/2 = 30,42 kN/m; com a faixa de 0 a h,
    0,5·18·3,0²/2 = 40,5 kN/m."""
    proj, ed, m, snap = _projeto(laje=True)
    travadas = set(et.topos_travados(snap, m.id))
    assert travadas == {1}
    rc = _combinado(snap)
    (v,) = est.verificar(proj, ed, snap, m, C, rc.deslocamentos, travadas=travadas)
    assert {c["verificacao"]: c for c in v.checks}["FS tombamento"]["detalhe"] == est.TOMBAMENTO_TRAVADO
    assert v.reacao.H == pytest.approx(30.42, rel=1e-6)
    assert v.H == pytest.approx(0.5 * 18.0 * 3.0 ** 2 / 2.0, rel=1e-6)          # K0 também na faixa de 0 a h


def test_base_engastada_nao_tem_reacao_do_solo():
    from estructo.modelo import Criterio
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo")])
    m = mu.Muro(nome="M1", pontos=[(0.0, 0.0), (4.0, 0.0)], integrado=True, drenagem_eficaz=True, tensao_admissivel=200.0)
    ed.pavimentos[0].muros.append(m)
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("muros_base_engastada", 1.0, "edifício", ed.id))
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert est.reacoes_do_solo(snap, ss.resolver_snapshot(snap, "PP").deslocamentos, m) == []


def test_muro_em_l_fecha_o_equilibrio_vertical_por_trecho():
    """Muro em L (dois trechos): Σ N·L dos trechos = a carga vertical do caso PP (`cargas.balanco`), equilíbrio."""
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo")])
    m = mu.Muro(nome="M1", pontos=[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)], altura=3.0, altura_base=0.4,
                largura_base=2.0, ponta=0.3, espessura_topo=0.2, espessura_base=0.2, integrado=True, drenagem_eficaz=True,
                tensao_admissivel=200.0, atrito_base=math.radians(30.0), lado_aterro="Direito")
    ed.pavimentos[0].muros.append(m)
    proj = Projeto(edificios=[ed])
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    rs = est.reacoes_do_solo(snap, ss.resolver_snapshot(snap, "PP").deslocamentos, m)
    assert [r.trecho for r in rs] == [0, 1]
    assert sum(r.N * r.comprimento for r in rs) == pytest.approx(cargas.balanco(snap)["PP"][0], rel=1e-6)


def test_na_dentro_da_base_ainda_da_subpressao():
    """NA a 0,2 m do fundo (dentro da base, abaixo do topo): U = 10·0,2·2,0/2 = 2,0 kN/m."""
    _p, ed0, _m, _s = _projeto()
    proj, ed, m, snap = _projeto(nivel_agua=ed0.instancias()[0].cota - 3.0 + 0.2)
    (v,) = est.verificar(proj, ed, snap, m, C, _combinado(snap).deslocamentos)
    assert v.U == pytest.approx(2.0, rel=1e-12)
