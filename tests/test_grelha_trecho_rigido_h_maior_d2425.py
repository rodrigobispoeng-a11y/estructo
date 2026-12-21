"""D-2425 (21/12/2026, geometria especial da obra-padrão, Tipo, V1 no P2; FOR0004M.GRE do TQS V26): na grelha, no
pilar em que a viga contínua muda de altura, o trecho rígido dos dois lados sai da MAIOR altura (critério
`grelha_trecho_rigido_h_maior`), como o pórtico (D-1973). No .GRE a barra flexível do vão 1 (h = 0,40) começa em
5,900 = face 5,75 + 0,3 × 0,50 (h do vão 2), e o RELGER dá DEPEV 0,10 ao P2 dos dois lados.

Caso: V1 contínua sobre P1 (0; 0), P2 (3; 0) e P3 (6; 0); P2 com 0,50 ao longo da viga (faces 2,75 e 3,25), P1 e P3
30 × 30; trecho 1 com 14/25 e trecho 2 com 14/40.

Oráculo (à mão, trecho rígido do eixo do pilar até a face menos 0,3·h, NBR 6118:2023 14.6.2.1):
- P2, lado do trecho 1: face 2,75 + 0,3 × 0,40 = 2,87 com o critério; 2,75 + 0,3 × 0,25 = 2,825 sem ele;
- P2, lado do trecho 2: 3,25 − 0,3 × 0,40 = 3,13 nos dois casos.
"""
import pytest

from estructo.analitico import grelha
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _pontas(regra):
    ed = Edificio("D-2425", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    fund, piso = ed.pavimentos
    for nome, x, bx in (("P1", 0.0, 0.30), ("P2", 3.0, 0.50), ("P3", 6.0, 0.30)):
        p = el.Pilar(nome, x=x, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = bx, 0.30
        ed.pilares.append(p)
    v = el.Viga("V1", b=0.14, h=0.25, pontos=[(0.0, 0.0), (3.0, 0.0), (6.0, 0.0)])
    v.secoes_trecho = [{"trecho": 0, "b": 0.14, "h": 0.25}, {"trecho": 1, "b": 0.14, "h": 0.40}]
    piso.vigas.append(v)
    proj = Projeto(edificios=[ed])
    proj.criterios = [Criterio("grelha_trecho_rigido_h_maior", regra, "edifício", ed.id)]
    g = grelha.gerar(proj, ed, piso.id)
    nos = {n.id: n for n in g.nos}
    pontas = []
    for b in g.barras:
        if b.tipo == "elo_rigido" and any(o.motivo == "trecho_rigido_viga" for o in b.origem):
            xs = sorted((nos[b.no_i].x, nos[b.no_j].x))
            if 2.7 < xs[0] < 3.3 and 2.7 < xs[1] < 3.3:
                pontas.append(xs[0] if xs[1] == pytest.approx(3.0) else xs[1])
    return sorted(round(x, 4) for x in pontas)


@pytest.mark.parametrize("regra, lado_trecho_1", [(1.0, 2.87), (0.0, 2.825)])
def test_trecho_rigido_pela_maior_altura_no_pilar_do_degrau(regra, lado_trecho_1):
    assert _pontas(regra) == pytest.approx([lado_trecho_1, 3.13], abs=1e-6)
