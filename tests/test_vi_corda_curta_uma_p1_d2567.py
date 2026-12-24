"""D-2567 (22/12/2026, Cobertura do EST-OP-TRANS-16, P8 50 × 60 a 45°; superelemento FOR0008MSE.GRE do TQS V26, Modelo
VI): a linha da laje que corta o pilar por uma corda de até 2 × d/2 da mola G11 tem um nó só no meio da corda (1485),
com um RIGID a cada face (1978 e 3298) e UMA ligação P1 ao nó do pilar (5744). O pórtico prendia as duas faces por
elo rígido ao nó do pilar, além da P1, que não trabalhava.

Caso: quadrado 6 × 6 m, pilares nos cantos, duas lajes de 6 × 3 m e 12 cm (L1 e L2, malha de 0,35 m)
e o P5 40 × 16 em (3; 3), na V5 (eixo y = 3) que as separa: a linha x = 3,15 entra pela face y = 2,92 e sai pela y = 3,08.

Oráculo (à mão; as fórmulas da G11 e da P1 são as da D-186 e da D-1972): corda 0,16 < 1,5 × 0,12 = 0,18, então
d = 0,16 e o nó do meio fica em y = 3,00; k_n/E = 4·(b·d³/12)·Σ/4 = 0,35 × 0,16³/36; J da P1 = 0,10 × 2,4 × k_n."""
import pytest

from estructo.analitico import modelo_vi, portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

K_N = 0.35 * 0.16 ** 3 / 36.0


def _vi(ligacao=1.0):
    ed = Edificio("D-2567", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = "VI"
    fund, piso = ed.pavimentos
    for nome, x, y, b, h in (("P1", 0.0, 0.0, 0.40, 0.40), ("P2", 6.0, 0.0, 0.40, 0.40), ("P3", 0.0, 6.0, 0.40, 0.40),
                             ("P4", 6.0, 6.0, 0.40, 0.40), ("P5", 3.0, 3.0, 0.40, 0.16)):
        p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = b, h
        ed.pilares.append(p)
    for nome, pts in (("V1", [(0.0, 0.0), (6.0, 0.0)]), ("V2", [(0.0, 6.0), (6.0, 6.0)]),
                      ("V3", [(0.0, 0.0), (0.0, 6.0)]), ("V4", [(6.0, 0.0), (6.0, 6.0)])):
        piso.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    piso.vigas.append(el.Viga("V5", b=0.12, h=0.50, pontos=[(0.0, 3.0), (6.0, 3.0)]))
    for nome, y0 in (("L1", 0.0), ("L2", 3.0)):
        piso.lajes.append(el.Laje(nome, contorno=[(0.0, y0), (6.0, y0), (6.0, y0 + 3.0), (0.0, y0 + 3.0)], espessura=0.12))
    proj = Projeto(edificios=[ed])
    proj.criterios = [Criterio("portico_vi_laje_pilar_p1", ligacao, "edifício", ed.id),
                      Criterio("portico_vi_p1_modulo_tangente", 0.0, "edifício", ed.id)]    # D-2628 tem o próprio teste
    vi = modelo_vi.incorporar_lajes(proj, ed, portico.gerar(proj, ed))
    return vi, {n.id: n for n in vi.nos}


def _elos(vi, nos):
    """Pares de pontos (x, y) dos elos de laje a pilar com uma ponta na linha x = 3,15."""
    pares = [frozenset((round(nos[n].x, 3), round(nos[n].y, 3)) for n in (b.no_i, b.no_j)) for b in vi.barras
             if b.tipo == "elo_rigido" and b.origem[0].motivo == "vi_laje_pilar"]
    return {p for p in pares if any(abs(x - 3.15) < 1e-6 for x, _y in p)}


def test_corda_curta_uma_p1_so_e_nenhum_elo_ao_no_do_pilar():
    vi, nos = _vi()
    lig = [b for b in vi.barras if b.origem and b.origem[0].motivo == "vi_laje_pilar_p1"
           and abs(nos[b.no_i].x - 3.15) < 1e-6]
    assert len(lig) == 1
    assert (nos[lig[0].no_i].x, nos[lig[0].no_i].y) == pytest.approx((3.15, 3.0), abs=1e-5)
    assert (nos[lig[0].no_j].x, nos[lig[0].no_j].y) == pytest.approx((3.0, 3.0), abs=1e-9)
    j = {s.id: s.j for s in vi.secoes}[lig[0].secao_id]
    assert j == pytest.approx(0.10 * 2.4 * K_N, rel=1e-3)
    elos = _elos(vi, nos)
    assert not any((3.0, 3.0) in p for p in elos)                 # nada direto ao pilar: tudo pela P1
    assert frozenset({(3.15, 2.92), (3.15, 3.0)}) in elos         # face da mola ao meio
    assert frozenset({(3.15, 2.92), (3.15, 3.08)}) in elos        # face oposta presa à primeira


def test_sem_a_p1_as_faces_seguem_rigidas_ao_pilar():
    vi, nos = _vi(ligacao=0.0)
    elos = _elos(vi, nos)
    assert {frozenset({(3.15, y), (3.0, 3.0)}) for y in (2.92, 3.08)} <= elos
