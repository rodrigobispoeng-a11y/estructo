"""D-1973 (11/12/2026, OBRA-9, V201 no P1 do Superior; FOR0001.POR do TQS V22): no pilar em que a viga contínua muda
de altura, o trecho rígido dos dois lados sai da MAIOR altura (critério `portico_trecho_rigido_h_maior`).

Caso: V1 contínua sobre P1 (0; 0), P2 (3; 0) e P3 (6; 0), pilares 30 × 30, trecho 1 com 14/25 e trecho 2 com 14/40.

Oráculo (à mão, trecho rígido = meia largura do pilar − 0,3·h, NBR 6118:2023 14.6.2.1 / CRITPOR do TQS):
- P2, lado do trecho 1: 0,15 − 0,3 × 0,40 = 0,03 com o critério (h maior); 0,15 − 0,3 × 0,25 = 0,075 sem ele;
- P2, lado do trecho 2: 0,03 nos dois casos; P1 (só o trecho 1): 0,075; P3 (só o trecho 2): 0,03.
"""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _offsets(regra):
    ed = Edificio("D-1973", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    fund, piso = ed.pavimentos
    for nome, x in (("P1", 0.0), ("P2", 3.0), ("P3", 6.0)):
        p = el.Pilar(nome, x=x, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.30, 0.30
        ed.pilares.append(p)
    v = el.Viga("V1", b=0.14, h=0.25, pontos=[(0.0, 0.0), (3.0, 0.0), (6.0, 0.0)])
    v.secoes_trecho = [{"trecho": 0, "b": 0.14, "h": 0.25}, {"trecho": 1, "b": 0.14, "h": 0.40}]
    piso.vigas.append(v)
    proj = Projeto(edificios=[ed])
    proj.criterios = [Criterio("portico_trecho_rigido_h_maior", regra, "edifício", ed.id)]
    s = portico.gerar(proj, ed)
    offsets = {o.id: o for o in s.offsets}
    saida = {}
    for b in s.barras:
        if b.origem[0].motivo != "trecho_viga":
            continue
        for o in (b.offset_i, b.offset_j):
            if o is not None and offsets[o].motivo == "ligacao_viga_pilar":
                saida[round(offsets[o].ponto_fisico[0], 4)] = offsets[o].vetor[0]
    return saida


@pytest.mark.parametrize("regra, lado_trecho_1", [(1.0, -0.03), (0.0, -0.075)])
def test_trecho_rigido_pela_maior_altura_no_pilar_do_degrau(regra, lado_trecho_1):
    o = _offsets(regra)
    no_p2 = sorted(v for k, v in o.items() if 2.8 < k < 3.2)
    assert no_p2 == pytest.approx(sorted([lado_trecho_1, 0.03]), abs=1e-6)
    assert [v for k, v in o.items() if k < 0.2] == pytest.approx([0.075], abs=1e-6)
    assert [v for k, v in o.items() if k > 5.8] == pytest.approx([-0.03], abs=1e-6)
