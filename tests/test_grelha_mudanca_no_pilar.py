"""T.1b3 (Ático do Guilherme-Anna): a mudança de seção (D-411) num vértice da viga que cai dentro do pilar, a 0,04 mm
do nó do apoio, criava um nó próprio e uma barra de 0,04 mm entre ele e o apoio; a grelha não fatorava (pivô quase
nulo em UZ). Dentro do pilar o trecho da viga é um nó só (zona do apoio, G7), então a mudança ali não gera nó.

Caso: V1 de (0; 0) a (9; 0) com vértice em (5; 0); P1 (x = 0), P2 (x = 5,00004) e P3 (x = 9), 20 × 20; trecho 2
alterado para 15/40. Oráculo: o vértice (5,0) fica dentro do P2 (face em 4,90004 a 5,10004), logo nenhum nó da viga
entre as faces do P2 além do nó do apoio; a grelha resolve; as barras à esquerda do apoio são 20/50 e à direita 15/40.
"""
from __future__ import annotations

from test_grelha_pavimento import _pilar

from estructo.analitico import cargas, grelha
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def test_mudanca_de_secao_dentro_do_pilar_nao_cria_no():
    ed = Edificio("G", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    fund, ter = ed.pavimentos
    for i, x in enumerate((0.0, 5.00004, 9.0), start=1):
        _pilar(ed, f"P{i}", x, 0.0, fund, fund)
    v = el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0), (9.0, 0.0)],
                secoes_trecho=[{"trecho": 1, "b": 0.15, "h": 0.40}])
    ter.vigas.append(v)
    s = cargas.carregar_grelha(proj, ed, grelha.gerar(proj, ed, ter.id), ter.id)
    assert s.erros == []
    entre = [n for n in s.nos if 4.90004 < n.x < 5.10004]
    assert len(entre) == 1
    ss.resolver_snapshot(s, s.casos[0].id)
    secoes = {x.id: x for x in s.secoes}
    nos = {n.id: n for n in s.nos}
    for b in s.barras:
        if b.tipo != "grelha_viga":
            continue
        xm = (nos[b.no_i].x + nos[b.no_j].x) / 2
        esperado = (0.20, 0.50) if xm < 5.0 else (0.15, 0.40)
        sec = secoes[b.secao_id]
        assert round(sec.area, 9) == round(esperado[0] * esperado[1], 9), (xm, sec)
