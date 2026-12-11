"""D-1818 (11/12/2026, OBRA-9): a viga que muda de seção dentro do pilar tem um vértice do eixo ali, sem mudar a
direção. O apoio da viga no pilar fica na projeção do centro do pilar, não no vértice.

Oráculo: o pórtico do TQS V22 da OBRA-9 (ESPACIAL/FOR0001.POR, pasta privada). A V207 passa de 19/50 a 19/70 dentro
do P104 (19 × 30, centro em x = 13,736; o vértice do eixo está em x = 13,656). As duas barras da V207 chegam ao nó 383,
nas coordenadas do nó 306 do pilar (13,736; −4,6151; 4,08), sem offset; a ligação é a P1 explícita 418 (RIGID tipo 7,
0,10 m, I = 1,708·10⁻⁴) mais o RIGID 419 até o 306. As outras 20 P1 explícitas da obra são o mesmo caso (viga com nó
próprio no centro do pilar). Com a estação no vértice, o Estructo dava ΣM do lance 0,45–4,08 do P104 = 10,1 kN·m
(TQS 13,2) e com a estação no centro dá 13,2.

Caso de teste (à mão): Fundação 0, Piso 1 a 3 m. P1 (0; 0), P2 (3; 0) 40 × 40, P3 (6; 0). VA 19 × 60 com o eixo
(0; 0)–(2,95; 0)–(6; 0) (vértice 5 cm à esquerda do centro do P2). Trecho rígido (seção 5 do pórtico): da face menos
0,3·h = 0,18 m.
- No centro (D-1818): face a 0,20 do centro → 0,20 − 0,18 = 0,02 m dos dois lados: pontas físicas em x = 2,98 e 3,02.
- No vértice (regra antiga): à esquerda a face está a 0,15 do vértice, 0,15 − 0,18 < 0 → trecho nulo, ponta em 2,95;
  à direita a face está a 0,25, 0,25 − 0,18 = 0,07 → ponta em 3,02.
"""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _gerar(modo: float | None, pontos=((0.0, 0.0), (2.95, 0.0), (6.0, 0.0))):
    ed = Edificio("D-1818", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    for nome, x, lado in (("P1", 0.0, 0.20), ("P2", 3.0, 0.40), ("P3", 6.0, 0.20)):
        p = el.Pilar(nome, x=x, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = lado, lado
        ed.pilares.append(p)
    ed.pavimentos[1].vigas.append(el.Viga("VA", b=0.19, h=0.60, pontos=[tuple(q) for q in pontos]))
    crit = [] if modo is None else [Criterio("portico_apoio_no_centro_do_pilar", modo, "edifício", ed.id)]
    return portico.gerar(Projeto(edificios=[ed], criterios=crit), ed)


def _pontas_no_p2(snap):
    """Abscissas x das pontas físicas das barras da VA ligadas ao nó do P2 por offset."""
    offsets = {o.id: o for o in snap.offsets}
    nos = {n.id: n for n in snap.nos}
    xs = []
    for b in snap.barras:
        if not (b.origem and b.origem[0].motivo == "trecho_viga"):
            continue
        for no, off in ((b.no_i, b.offset_i), (b.no_j, b.offset_j)):
            n = nos[no]
            if off and abs(n.x - 3.0) < 1e-6 and abs(n.y) < 1e-6:
                xs.append(round(offsets[off].ponto_fisico[0], 6))
    return sorted(xs)


def test_vertice_alinhado_dentro_do_pilar_apoia_no_centro():
    assert _pontas_no_p2(_gerar(None)) == pytest.approx([2.98, 3.02], abs=1e-9)


def test_regra_antiga_apoia_no_vertice():
    assert _pontas_no_p2(_gerar(0.0)) == pytest.approx([2.95, 3.02], abs=1e-9)


def test_eixo_reto_sem_vertice_nao_muda():
    reto = ((0.0, 0.0), (6.0, 0.0))
    assert _pontas_no_p2(_gerar(None, reto)) == _pontas_no_p2(_gerar(0.0, reto)) == pytest.approx([2.98, 3.02],
                                                                                                   abs=1e-9)
