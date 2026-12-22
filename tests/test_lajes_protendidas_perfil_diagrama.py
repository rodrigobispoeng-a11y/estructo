"""VI.10d5h (D-1610): perfil automático do cabo pelo diagrama de momentos (critério do Eng. Rodrigo, 10/12/2026: o
Mcab cobre o diagrama dentro de tensões, fissuração e perdas). Duas regras, ligadas nos critérios da Central:
- ponto baixo do vão no pico do M+ da envoltória (`perfil_cabo._baixo_no_pico`);
- apoios da planta conferidos pelo momento negativo, e apoio novo onde só o diagrama mostra negativo forte
  (`elevacao_rpu.apoios_conferidos`).

Oráculo: viga contínua de dois vãos iguais L com carga uniforme q, M(x) = 3qLx/8 − qx²/2 (Süssekind, «Curso de
análise estrutural», vol. 2): M+ máximo em x = 3L/8 (dM/dx = 3qL/8 − qx = 0), M(apoio) = −qL²/8.
"""
from __future__ import annotations

import pytest

from estructo.lajes import elevacao_rpu as el
from estructo.lajes import perfil_cabo as pc

ZC, ZB, ZA = 10.0, 4.285, 15.715          # cm: CG, baixo e alto da laje de 20 cm (D-1153)
S = [round(0.1 * i, 6) for i in range(161)]


def _m(x: float, q: float = 10.0, L: float = 8.0) -> float:
    return 3 * q * L / 8 * x - q * x * x / 2 if x <= L else _m(2 * L - x, q, L)


M = [_m(x) for x in S]


def test_pico_positivo_do_vao():
    """3L/8 = 3,0 m no 1º vão e 16 − 3 = 13,0 m no 2º; trecho sem M > 0 → None."""
    assert pc._pico_positivo(S, M, 0.0, 8.0) == pytest.approx(3.0)
    assert pc._pico_positivo(S, M, 8.0, 16.0) == pytest.approx(13.0)
    assert pc._pico_positivo(S, [-1.0] * len(S), 0.0, 8.0) is None


def test_baixo_no_pico_do_m_positivo_nos_vaos_extremos():
    """Com a regra, o baixo de cada vão extremo vai a 3,0 m da ponta (o pico do M+), dentro dos limites
    lo = 0 + 0,5 (reto) + 2,0 (curvatura) = 2,5 e hi = 8 − 2,0 = 6,0; sem ela (TQS), a %B·L = 4,0 m.
    O cabo fica no fundo (z = 4,285) no baixo."""
    c = pc.CriteriosDetalhamento(baixo_no_pico=True)
    cabo, nts = pc.perfil_detalhado(16.0, [8.0], ZC, ZB, ZA, c, s=S, m=M)
    assert [x for x, t in nts if t == "baixo"] == pytest.approx([3.0, 13.0])
    assert cabo.z(300.0) == pytest.approx(ZB) and cabo.z(1300.0) == pytest.approx(ZB)
    _cabo, nts_tqs = pc.perfil_detalhado(16.0, [8.0], ZC, ZB, ZA, pc.CriteriosDetalhamento(), s=S, m=M)
    assert [x for x, t in nts_tqs if t == "baixo"] == pytest.approx([4.0, 12.0])


def test_baixo_no_pico_respeita_a_curvatura_minima():
    """Pico a 1,0 m da ponta (diagrama deslocado): o baixo para em lo = 0,5 + 2,0 = 2,5 m."""
    m = [_m(x + 2.0) if x <= 6.0 else _m(x) for x in S]          # pico de 30x − 5x² em x + 2 = 3 → x = 1
    assert pc._pico_positivo(S, m, 0.0, 8.0) == pytest.approx(1.0)
    c = pc.CriteriosDetalhamento(baixo_no_pico=True)
    _cabo, nts = pc.perfil_detalhado(16.0, [8.0], ZC, ZB, ZA, c, s=S, m=m)
    assert [x for x, t in nts if t == "baixo"][0] == pytest.approx(2.5)


def test_apoios_conferidos_pelo_diagrama():
    """Envoltória mínima = M da contínua (maior |M| = qL²/8 = 80 em x = 8). Fração 0,15 → −12; apoio novo
    pede 2 × 0,15 × 80 = −24.
    - apoio da planta em 8,0 (M = −80): fica;
    - apoio da planta em 3,0 (M = +45, sem negativo a 0,5 m): sai (o cabo desceria ali);
    - apoio do diagrama em 8,0: é o mesmo da planta (menos de 1 m);
    Segundo caso, planta sem apoio: o do diagrama em 8,0 (−80 < −24, longe 2 m das pontas) entra."""
    assert el.apoios_conferidos([3.0, 8.0], [8.0], S, M, 0.15, 2.0) == [8.0]
    assert el.apoios_conferidos([], [8.0], S, M, 0.15, 2.0) == [8.0]


def test_apoio_novo_fraco_ou_na_ponta_nao_entra():
    """Negativo de −20 em x = 5 (mais que −12, menos que −24): não entra; mínimo forte em 1,0 m (dentro da folga de
    2 m da ponta): não entra; dois mínimos fortes a 1,4 m um do outro: só o mais negativo."""
    m = [0.0] * len(S)
    i5, i1, i9, i104 = S.index(5.0), S.index(1.0), S.index(9.0), S.index(10.4)
    m[i5], m[i1], m[i9], m[i104] = -20.0, -80.0, -40.0, -60.0
    assert el.apoios_conferidos([], [1.0, 5.0], S, m, 0.15, 2.0) == []
    assert el.apoios_conferidos([], [9.0, 10.4], S, m, 0.15, 2.0) == [10.4]


def test_elevacao_usa_os_apoios_conferidos():
    """Pela elevação inteira (RPU de 16 m, laje de 20 cm): planta com apoios em 3,0 e 8,0; com a conferência só o de
    8,0 vira ponto alto do perfil; sem ela (TQS), os dois."""
    from estructo.modelo import protensao_lajes as pl
    rpu = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (16.0, 0.0)], largura=1.0)
    com = pc.CriteriosDetalhamento(baixo_no_pico=True, conferir_apoios=True)
    ev = el.elevacao(rpu, 0.20, S, M, M, detalhamento=com, apoios=[3.0, 8.0])
    assert [p.s for p in ev.pontos if p.tipo == "apoio"] == pytest.approx([8.0])
    ev_tqs = el.elevacao(rpu, 0.20, S, M, M, detalhamento=pc.CriteriosDetalhamento(), apoios=[3.0, 8.0])
    assert [p.s for p in ev_tqs.pontos if p.tipo == "apoio"] == pytest.approx([3.0, 8.0])
