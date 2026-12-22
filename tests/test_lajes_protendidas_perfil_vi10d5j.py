"""VI.10d5j (D-1612): vão extremo em que o M− vence o M+ não desce.

OBRA-4 ROOFTOP RPU 10: no vão extremo de 3,1 m a envoltória máxima chega a +10 kN·m/m, mas a mínima chega a −15 nos
mesmos pontos; o projetista deixa o cabo no alto e o perfil automático o levava ao fundo (tração no topo acima de
fctm). Regra: entre os pontos do vão com M+ relevante (≥ %M(+)·maior |M|), o M+ tem de vencer o |M−| em pelo menos
metade deles. Pico isolado de M− (TIPO RPU 14: +90/−125 num ponto só, M+ dominante no resto) não muda nada.
Oráculos montados à mão nos próprios testes."""
from __future__ import annotations

import pytest

from estructo.lajes import perfil_cabo as pc

ZC, ZB, ZA = 10.0, 4.285, 15.715
S = [round(0.1 * i, 6) for i in range(121)]          # 0 a 12 m
C = pc.CriteriosDetalhamento(baixo_no_pico=True, conferir_apoios=True)


def _baixos(nts):
    return [x for x, t in nts if t == "baixo"]


def test_vao_extremo_dominado_pelo_negativo_fica_no_alto():
    """Apoio em 3,0 m. Vão 0–3: M máx = +10, M mín = −15 (maior |M| da RPU = 40 no vão 3–12 → %M(+) = 0,15·40 = 6;
    os pontos do vão 1 com M+ ≥ 6 perdem todos para o M−). Vão 2 com +40/0: desce normalmente."""
    m = [10.0 if x < 3.0 else 40.0 for x in S]
    m_min = [-15.0 if x < 3.0 else 0.0 for x in S]
    cabo, nts = pc.perfil_detalhado(12.0, [3.0], ZC, ZB, ZA, C, s=S, m=m, m_min=m_min)
    b = _baixos(nts)
    assert not any(x < 3.0 for x in b)
    assert any(x > 3.0 for x in b)
    assert min(cabo.z(x * 100.0) for x in (0.5, 1.0, 1.5, 2.0, 2.5)) > ZC - 1e-6
    # sem a envoltória mínima (TQS, D-1610) o vão desce
    _c, nts_tqs = pc.perfil_detalhado(12.0, [3.0], ZC, ZB, ZA, C, s=S, m=m)
    assert any(x < 3.0 for x in _baixos(nts_tqs))


def test_pico_isolado_de_negativo_nao_impede_o_baixo():
    """Mesmo vão, M máx = +10 e M mín = 0, salvo um ponto (1,5 m) com +30/−45: só 1 dos 21+ pontos relevantes perde."""
    m = [10.0 if x < 3.0 else 40.0 for x in S]
    m_min = [0.0 for _ in S]
    i = S.index(1.5)
    m[i], m_min[i] = 30.0, -45.0
    _cabo, nts = pc.perfil_detalhado(12.0, [3.0], ZC, ZB, ZA, C, s=S, m=m, m_min=m_min)
    assert any(x < 3.0 for x in _baixos(nts))


@pytest.mark.parametrize("perde", [10, 11])
def test_metade_empata_a_favor_do_positivo(perde):
    """20 pontos relevantes no vão 1 (0,1 a 2,0 m; folga de ponta 0): com 10 perdendo ainda desce; com 11, não."""
    m = [(10.0 if 0.05 < x < 2.05 else 0.0) if x < 3.0 else 40.0 for x in S]
    m_min = [0.0 for _ in S]
    rel = [k for k, x in enumerate(S) if 0.05 < x < 2.05]
    assert len(rel) == 20
    for k in rel[:perde]:
        m_min[k] = -15.0
    _cabo, nts = pc.perfil_detalhado(12.0, [3.0], ZC, ZB, ZA, C, s=S, m=m, m_min=m_min)
    assert any(x < 3.0 for x in _baixos(nts)) is (perde == 10)
