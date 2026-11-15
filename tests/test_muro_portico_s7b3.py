"""S.7b3: muro integrado no gerador do pórtico (cascas, critérios muros_*, peso próprio, conectividade). Oráculos à mão:

- peso do muro reto de seção retangular (sem dente): γ·(B·h + t·(H − h))·L, com γ do critério do concreto armado; o
  balanço do caso PP e a reação do solo (Σ solo_z·área nas cascas retangulares da base, exata) dão esse valor;
- kv de Bowles pela tensão admissível do muro: 40·3·σadm (D-195).
"""
from __future__ import annotations

import pytest

from estructo.analitico import cargas, portico
from estructo.analitico.solver import casca as cs
from estructo.analitico.solver import snapshot as ss
from estructo.cargas import somatorios as som
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import muros as mu


def _projeto(integrado=True, drenagem_eficaz=True, sigma=200.0, criterios=(), repeticoes=1, dente=False):
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Subsolo", 0.0, 3.0, "Subsolo")])
    ed.pavimentos[0].repeticoes = repeticoes
    m = mu.Muro(nome="M1", pontos=[(0.0, 0.0), (4.0, 0.0)], altura=3.0, altura_base=0.4, largura_base=2.0, ponta=0.3,
                espessura_topo=0.2, espessura_base=0.2, dfs=0.0, integrado=integrado, drenagem_eficaz=True, tensao_admissivel=sigma,
                dente=dente)
    ed.pavimentos[0].muros.append(m)
    proj = Projeto(edificios=[ed], criterios=list(criterios))
    return proj, ed, m


def test_muro_isolado_nao_entra():
    proj, ed, _m = _projeto(integrado=False)
    s = portico.gerar(proj, ed)
    assert s.cascas == ()


def test_muro_integrado_peso_e_reacao_do_solo():
    proj, ed, m = _projeto()
    s = portico.gerar(proj, ed)
    assert s.erros == [] and len(s.cascas) > 0
    assert any(d.codigo == "S7-MURO-PARCIAL" for d in s.diagnosticos)
    base = [c for c in s.cascas if c.trabalho == "muro_base"]
    assert all(c.apoio_elastico == (24000.0, 24000.0) for c in base)       # 40·3·200 (Bowles, D-195), kh = kv
    elu = dict(base[0].modificadores)
    assert elu["ELS"] == (1.0, 1.0) and elu["ELU_horizontal"][0] == 1.0
    sc = cargas.carregar_portico(proj, ed, s)
    gama = som.peso_especifico(proj, ed)
    peso = gama * (2.0 * 0.4 + 0.2 * (3.0 - 0.4)) * 4.0
    assert cargas.balanco(sc)["PP"][0] == pytest.approx(peso, rel=1e-9)
    r = ss.resolver_snapshot(sc, "PP")
    nos = {n.id: n for n in sc.nos}
    soma = 0.0
    for c in base:
        xs = [nos[n].x for n in c.nos]
        ys = [nos[n].y for n in c.nos]
        area = (max(xs) - min(xs)) * (max(ys) - min(ys))
        soma += r.cascas[c.id][cs.ESFORCOS.index("solo_z")] * area
    assert soma == pytest.approx(peso, rel=1e-6)


def test_sem_tensao_admissivel_recusa_e_kv_do_criterio_resolve():
    proj, ed, m = _projeto(sigma=None)
    s = portico.gerar(proj, ed)
    assert [d.codigo for d in s.erros] == ["S7-MURO-SOLO"]
    proj, ed, m = _projeto(sigma=None)
    proj.criterios.append(Criterio("muros_kv", 30000.0, "elemento", m.id))
    s = portico.gerar(proj, ed)
    assert s.erros == []
    assert {c.apoio_elastico for c in s.cascas if c.trabalho == "muro_base"} == {(30000.0, 30000.0)}


def test_base_engastada_por_opcao():
    proj, ed, m = _projeto()
    proj.criterios.append(Criterio("muros_base_engastada", 1.0, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert s.erros == []
    assert not [c for c in s.cascas if c.trabalho == "muro_base"]
    assert len(s.vinculos) == 9 and all(all(v.restricoes) for v in s.vinculos)
    assert any(d.codigo == "S7-MURO-ENGASTE" for d in s.diagnosticos)


def test_pavimento_repetido_gera_um_muro_por_ocorrencia():
    proj, ed, _m = _projeto(repeticoes=2)
    s = portico.gerar(proj, ed)
    um, _e, _m2 = _projeto()
    n1 = len(portico.gerar(um, _e).cascas)
    assert len(s.cascas) == 2 * n1 and len({c.id for c in s.cascas}) == 2 * n1


def test_dente_avisa_que_o_peso_fica_fora():
    proj, ed, _m = _projeto(dente=True)
    sc = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    assert any(d.codigo == "S7-MURO-DENTE" for d in sc.diagnosticos)
