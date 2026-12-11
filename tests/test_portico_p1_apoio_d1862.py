"""VI.10d9f (D-1862, .POR e .RSX do pórtico do TQS V26 da OBRA-4, vigas de equilíbrio V801–V803 nos blocos BE2–BE4): a
viga apoiada direto na fundação (D-1674) passa contínua pelo nó da planta, ligado ao apoio por UM trecho P1 de 0,10 m.

Oráculo à mão (fórmula do P1 da D-188, `mola_p1`): apoio 70 × 70, Σ(1/L) = 1/pé-direito de baixo = 1/3,00 (lance
fictício da G7, D-1674), REDMOL 1,0, fator do pórtico 1,1 (D-261), fator 0,75:
    I = 0,75 · 0,70 · 0,70³ / 12 / 3,00 / 1,0 / 1,1 = 0,0054564 m⁴
(no TQS, com 3,11 m: 0,75 · 0,7 · 0,343 / 12 / 3,11 / 1,1 = 0,004386; .POR 0,4385E−02.) Rigidez ao giro da viga em
torno do x do bloco = a da torção do P1 do TQS, fator_torcao · G · I / L = 1,4 · (E/2,4) · I / 0,10 (G = E/2,4,
ν = 0,2, NBR 6118:2023 8.2.9; 839 da OBRA-4: 22,81 tf·m / 2,53e−4 rad, 0,5 % da fórmula)."""
import pytest

from estructo.modelo import Obra, Projeto
from tests.test_tqs_apoio_na_planta import CIMA_DOIS_BLOCOS, _importar

I_MAO = 0.75 * 0.70 * 0.70 ** 3 / 12.0 / 3.00 / 1.0 / 1.1


def _modelo():
    e, _ = _importar(CIMA_DOIS_BLOCOS)
    return e, Projeto(obra=Obra("IP1"), edificios=[e])


def test_ligacao_p1_do_apoio_na_planta():
    from estructo.analitico import portico
    e, proj = _modelo()
    p8 = next(p for p in e.pilares if p.nome == "P8")
    snap = portico.gerar(proj, e)
    assert not [d for d in snap.diagnosticos if d.gravidade == "erro"], snap.diagnosticos
    (lig,) = [b for b in snap.barras if b.origem[0].elemento_id == p8.id]
    assert lig.origem[0].motivo == "ligacao_apoio"
    a, b = snap.no(lig.no_i), snap.no(lig.no_j)
    assert (a.x, a.y, a.z, b.x, b.y, b.z) == pytest.approx((0.0, 3.0, 2.9, 0.0, 3.0, 3.0))
    s = next(x for x in snap.secoes if x.id == lig.secao_id)
    assert s.iy == pytest.approx(I_MAO, rel=1e-6)                     # em torno do y do bloco: a flexão do P1, E·I/L
    assert s.iz == pytest.approx(1.4 / 2.4 * I_MAO, rel=1e-6)         # em torno do x do bloco: G·1,4·I/L = E·iz/L
    assert s.j == pytest.approx(2.4 * I_MAO, rel=1e-6)
    (v,) = [x for x in snap.vinculos if any(o.elemento_id == p8.id for o in x.origem)]
    assert v.no == lig.no_i                                           # o vínculo fica no nó de baixo
    # a V3 chega ao nó de cima (o da planta), sem P1 próprio
    v3 = [x for x in snap.barras if x.tipo == "portico" and lig.no_j in (x.no_i, x.no_j) and x is not lig]
    assert v3 and all(x.mola_i is None and x.mola_j is None for x in v3)


def test_giro_da_viga_no_apoio_tem_a_rigidez_do_p1_do_tqs():
    """V3 de 4 m entre os dois blocos (ANG 0: x do bloco = −y global, a V3 ao longo de x gira em torno de y): o momento
    que o apoio recebe dividido pelo giro relativo entre o nó da viga e o do apoio = 1,4·G·I/0,10."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.normas import materiais_6118 as m6118
    e, proj = _modelo()
    p8 = next(p for p in e.pilares if p.nome == "P8")
    snap, res, _c, _av = pm.portico_resolvido(proj, e)
    (lig,) = [b for b in snap.barras if b.origem[0].elemento_id == p8.id]
    mat = next(m for m in snap.materiais if m.id == lig.material_id)
    e_mod = m6118.modulo_secante(mat.fck) * 1000.0 * mat.fator_e     # kN/m² (MPa × 1000)
    k = 1.4 * (e_mod / 2.4) * I_MAO / 0.10
    r = res["PP"]
    m_apoio = r.reacoes[lig.no_i][4]                                    # MY no apoio (kN·m)
    giro = r.deslocamentos[lig.no_j][4] - r.deslocamentos[lig.no_i][4]
    assert abs(m_apoio) > 0.1
    assert abs(m_apoio / giro) == pytest.approx(k, rel=0.02)
