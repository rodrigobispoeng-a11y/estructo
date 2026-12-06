"""LP.3a: modo Elevação das lajes protendidas, domínio (`estructo/lajes/elevacao_rpu.py`).

Oráculos à mão (cada conta escrita no teste): viga contínua de dois vãos iguais com carga uniforme (M de vão 9qL²/128 a
3L/8 e de apoio −qL²/8; Süssekind, «Curso de análise estrutural», vol. 2, tabelas de vigas contínuas), parábolas do
perfil (vértice, inflexão e tangente), força pela NBR 6118:2023 9.6.1.2.1 b, número de cabos pelas fibras sem tração
(seção retangular, k = h/6) e pelos limites de espaçamento e compressão média de 20.3.2.1 e 20.3.2.3.
"""
from __future__ import annotations

import pytest

from estructo.lajes import elevacao_rpu as el
from estructo.modelo import protensao_lajes as pl

H = 0.20
Q, L = 10.0, 8.0                     # kN/m², m


def _rpu(**kw) -> pl.RegiaoProtensaoUniforme:
    base = dict(nome="RPU 1", pontos=[(0.0, 0.0), (2 * L, 0.0)], largura=2.0, cordoalhas_por_cabo=1, bitola=12.7)
    base.update(kw)
    return pl.RegiaoProtensaoUniforme(**base)


def _continua_2_vaos(x: float) -> float:
    """Momento por metro da viga contínua de dois vãos L com q: reação de extremidade 3qL/8."""
    if x <= L:
        return 3 * Q * L / 8 * x - Q * x * x / 2
    return _continua_2_vaos(2 * L - x)


def _estacoes(fim: float, passo: float = 0.1) -> list[float]:
    return [round(i * passo, 6) for i in range(round(fim / passo) + 1)]


def test_forca_por_cabo_pelo_limite_da_pos_tracao():
    """Ø12,7 CP190 RB, 2 cordoalhas por feixe, perda de 15 %: σpi = min(0,74·1900; 0,82·0,9·1900) = min(1406;
    1402,2) = 1402,2 MPa; Ap = 0,99 cm² (o do `vpro`); P0 = 2·0,99·140,22 = 277,64 kN; Pinf = 0,85·P0 = 235,99 kN."""
    p0, pinf = el.forca_por_cabo(_rpu(cordoalhas_por_cabo=2, perda_estimada=0.15))
    assert p0 == pytest.approx(2 * 0.99 * 140.22, rel=1e-9)
    assert pinf == pytest.approx(0.85 * 277.6356, rel=1e-9)


def test_limites_do_cabo_reproduzem_a_excentricidade_do_tqs():
    """h = 20 cm, Cp = 3,5 cm, Ø12,7: r = 0,635 + 0,15 = 0,785 cm; z = 4,285 e 15,715 cm; e = ±5,715 cm, os ±5,7 do
    perfil da RPU 5 do EST-LAJE-PROT no TQS (D-1153)."""
    z_min, z_max = el.limites_do_cabo(_rpu(), H)
    assert (z_min, z_max) == pytest.approx((4.285, 15.715))
    assert round(10.0 - z_min, 1) == 5.7


def test_pontos_notaveis_da_continua_de_dois_vaos():
    """Baixos a 3L/8 = 3,0 m de cada ponta (máximo 9qL²/128 = 45 kN·m/m), apoio interno no meio (−qL²/8 = −80)."""
    s = _estacoes(2 * L)
    m = [_continua_2_vaos(x) for x in s]
    assert max(m) == pytest.approx(9 * Q * L * L / 128) and min(m) == pytest.approx(-Q * L * L / 8)
    nv = el.pontos_notaveis(s, m, m)
    assert [(p.tipo, p.s) for p in nv] == [("ponta", 0.0), ("baixo", 3.0), ("apoio", 8.0), ("baixo", 13.0),
                                           ("ponta", 16.0)]


def test_perfil_parabolico_nos_pontos_conferidos_a_mao():
    """Perfil da contínua (cm): pontas em z = h/2 = 10; baixos em 4,285; apoio em 15,715; inflexão a 0,10·800 = 80 cm
    do apoio; D = 500 cm do baixo ao apoio.
    - vão de extremidade: z = 4,285 + 5,715·((x − 300)/300)²; em x = 150: 4,285 + 5,715/4 = 5,71375;
    - junto do apoio (u = 800 − x ≤ 80): z = 15,715 − 11,43·u²/(80·500); em u = 40: 15,715 − 0,4572 = 15,2578;
    - entre a inflexão e o baixo: z = 4,285 + 11,43·(500 − u)²/(420·500); em u = 100: 4,285 + 8,70857 = 12,99357;
    - na inflexão: z = 15,715 − 11,43·80/500 = 13,8862, tangente 2·11,43/500 = 0,04572 (subindo para o apoio);
    - simetria em relação ao apoio interno."""
    s = _estacoes(2 * L)
    m = [_continua_2_vaos(x) for x in s]
    cabo = el.perfil_parabolico(el.pontos_notaveis(s, m, m), H, 4.285, 15.715)
    assert [p.x for p in cabo.elevacao] == pytest.approx([0, 300, 720, 800, 880, 1300, 1600])
    assert cabo.z(0) == pytest.approx(10.0) and cabo.z(1600) == pytest.approx(10.0)
    assert cabo.z(150) == pytest.approx(5.71375)
    assert cabo.z(760) == pytest.approx(15.715 - 11.43 * 40 ** 2 / (80 * 500))
    assert cabo.z(700) == pytest.approx(4.285 + 11.43 * 400 ** 2 / (420 * 500))
    assert cabo.z(720) == pytest.approx(13.8862)
    inflexao = next(p for p in cabo.elevacao if p.x == pytest.approx(720))
    import math
    assert math.tan(math.radians(inflexao.theta)) == pytest.approx(0.04572)
    for x in (37.0, 300.0, 512.5, 790.0):
        assert cabo.z(x) == pytest.approx(cabo.z(1600 - x))
    # a cúbica de Hermite reproduz a parábola em todo o trecho (não só nos pontos conferidos)
    for x in range(0, 301, 10):
        assert cabo.z(x) == pytest.approx(4.285 + 5.715 * ((x - 300) / 300) ** 2)


def _biapoiada(m_meio: float):
    s = _estacoes(L)
    return s, [4 * m_meio * x * (L - x) / L ** 2 for x in s]


def test_numero_de_cabos_pelos_esforcos():
    """Biapoiada de 8 m, M = 30 kN·m/m no meio, RPU de 2,00 m, 1 cordoalha Ø12,7 por cabo, perda 15 %:
    Pinf = 0,85·0,99·140,22 = 117,995 kN; no meio e = −5,715 cm e k − e = 0,2/6 + 0,05715 = 0,090483 m;
    o pior ponto é o meio (M/(k − e) cresce com 4t(1 − t)): N ≥ 30·2/(117,995·0,090483) = 5,62 → 6.
    Espaçamento máximo min(6·0,20; 1,20) = 1,20 m: N ≥ 2/1,2 − 1 + 1 = 1,67 → 2.
    Compressão média 1 MPa: N ≥ 1000·2·0,2/117,995 = 3,39 → 4. Espaçamento mínimo 5 cm: N ≤ 2/0,05 = 40."""
    s, m = _biapoiada(30.0)
    r = _rpu(pontos=[(0.0, 0.0), (L, 0.0)])
    ev = el.elevacao(r, H, s, m, m)
    assert [(p.tipo, p.s) for p in ev.pontos] == [("ponta", 0.0), ("baixo", 4.0), ("ponta", 8.0)]
    assert ev.pinf == pytest.approx(0.85 * 0.99 * 140.22)
    assert (ev.n_esforcos, ev.n_espacamento_max, ev.n_compressao, ev.n_espacamento_min) == (6, 2, 4, 40)
    assert ev.n_adotado == 6 and not ev.fixado
    assert ev.avisos[0] == "Número de cabos pré-dimensionados em função dos esforços = 6"
    assert "esforços (ADOTADO) = 6" in ev.avisos[1]


def test_numero_de_cabos_pela_compressao_minima_e_pelo_usuario():
    """M = 10 kN·m/m: N pelos esforços = ceil(20/10,676) = 2 < 4 da compressão média de 1 MPa → adota 4.
    Com 3 cabos dados na RPU, vale o do usuário e sai o aviso de 20.3.2.1."""
    s, m = _biapoiada(10.0)
    ev = el.elevacao(_rpu(pontos=[(0.0, 0.0), (L, 0.0)]), H, s, m, m)
    assert (ev.n_esforcos, ev.n_adotado) == (2, 4) and "compressão média de 1 MPa (ADOTADO) = 4" in ev.avisos[1]
    ev = el.elevacao(_rpu(pontos=[(0.0, 0.0), (L, 0.0)], numero_cabos=3), H, s, m, m)
    assert ev.n_adotado == 3 and ev.fixado and "20.3.2.1" in ev.avisos[-1]


def test_mcab_zera_a_tensao_nas_fibras():
    """Mcab,inf e Mcab,sup levam a fibra inferior e a superior a σ = 0, conferido pela tensão da seção retangular
    de 1 m: σinf = −P/A + (M + P·e)/W, σsup = −P/A − (M + P·e)/W, A = h, W = h²/6."""
    s, m = _biapoiada(30.0)
    ev = el.elevacao(_rpu(pontos=[(0.0, 0.0), (L, 0.0)]), H, s, m, m)
    p = ev.p_por_metro
    assert p == pytest.approx(6 * ev.pinf / 2.0)
    for x in (0.0, 1.3, 4.0, 6.7):
        e = ev.excentricidade(x)
        m_inf, m_sup = ev.mcab(x)
        assert -p / H + (m_inf + p * e) / (H * H / 6) == pytest.approx(0.0, abs=1e-9)
        assert -p / H - (m_sup + p * e) / (H * H / 6) == pytest.approx(0.0, abs=1e-9)
    # no meio: Mcab,inf = P·(k − e) = 353,985·0,090483
    assert ev.mcab(4.0)[0] == pytest.approx(6 * 117.99513 / 2 * (0.2 / 6 + 0.05715), rel=1e-6)
