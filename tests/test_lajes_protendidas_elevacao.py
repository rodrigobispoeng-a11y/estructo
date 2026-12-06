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
    cabo = el.perfil_parabolico(el.pontos_notaveis(s, m, m), 10.0, 4.285, 15.715)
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


def test_mcab_do_cabo_do_lado_da_excentricidade():
    """Linha verde do TQS (Rodrigo, 06/12/2026): uma curva só, Pinf·(|e| + k) do lado do cabo: positiva onde o cabo
    está abaixo do CG (fibra inferior), negativa onde está acima (fibra superior). Contínua de dois vãos: no baixo
    (e = −5,715 cm) = Pinf·(0,05715 + 0,0333); no apoio (e = +5,715) = −Pinf·(0,05715 + 0,0333)."""
    s = _estacoes(2 * L)
    m = [_continua_2_vaos(x) for x in s]
    ev = el.elevacao(_rpu(), H, s, m, m)
    p, k = ev.p_por_metro, H / 6
    assert ev.mcab_do_cabo(3.0) == pytest.approx(p * (0.05715 + k))
    assert ev.mcab_do_cabo(8.0) == pytest.approx(-p * (0.05715 + k))
    assert ev.mcab_do_cabo(3.0) == ev.mcab(3.0)[0] and ev.mcab_do_cabo(8.0) == ev.mcab(8.0)[1]


# --- seção variável na largura da RPU (Eng. Rodrigo, 06/12/2026) ----------------------------------------------------
def _laje(x0, y0, x1, y1, h, rebaixo=0.0, nervura=None):
    from estructo.modelo.elementos import Laje
    return Laje(contorno=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)], espessura=h, rebaixo=rebaixo, nervura=nervura)


def test_secao_composta_de_dois_retangulos_conferida_a_mao():
    """1 m × 20 cm e 1 m × 10 cm, topos alinhados: A = 0,30 m²; CG = (0,2·(−0,10) + 0,1·(−0,05))/0,3 = −0,08333 m;
    I = 0,2³/12 + 0,2·0,016667² + 0,1³/12 + 0,1·0,033333² = 0,00091667 m⁴; ki = I/((CG − fundo)·A) =
    0,00091667/(0,116667·0,3) = 0,026190 m; ks = I/((topo − CG)·A) = 0,00091667/(0,083333·0,3) = 0,036667 m."""
    sc = el.Secao([(1.0, 0.0, 0.20), (1.0, 0.0, 0.10)])
    assert sc.area == pytest.approx(0.30)
    assert sc.cg == pytest.approx(-0.083333, abs=1e-6)
    assert sc.inercia == pytest.approx(0.00091667, abs=1e-8)
    assert (sc.k_inf, sc.k_sup) == pytest.approx((0.026190, 0.036667), abs=1e-6)
    assert (sc.topo, sc.fundo, sc.topo_cabo, sc.fundo_cabo) == pytest.approx((0.0, -0.2, 0.0, -0.1))
    # retangular: k = h/6
    r = el.secao_retangular(0.2, 2.0)
    assert (r.k_inf, r.k_sup) == pytest.approx((0.2 / 6, 0.2 / 6))


def test_corte_na_largura_da_rpu_soma_as_lajes_atravessadas():
    """RPU em x de 2,00 m centrada em y = 1: o corte pega 1 m da laje de 20 cm e 1 m da de 10 cm rebaixada 5 cm."""
    from types import SimpleNamespace
    pav = SimpleNamespace(lajes=[_laje(0, 0, 8, 1, 0.20), _laje(0, 1, 8, 2, 0.10, rebaixo=0.05)], rtes=[])
    r = _rpu(pontos=[(0.0, 1.0), (8.0, 1.0)], largura=2.0)
    from estructo.lajes import esforcos_rpu as er
    sc = el.secao_no_corte(pav, (3.0, 1.0), (1.0, 0.0), er.regioes_da_rpu(pav, r))
    assert [c for r_ in sorted(sc.retangulos) for c in r_] == pytest.approx([1.0, -0.05, 0.10, 1.0, 0.0, 0.20])


def test_corte_em_nervurada_capa_nos_vazios_e_espessura_toda_nas_nervuras():
    """Nervurada h = 25 cm (capa 5 + fôrma 20), intereixo 61 cm, vazio de 55 cm embaixo e 49 em cima (média 52):
    o corte em y por x = 0,305 atravessa 4 vazios ⇒ 4·0,52 = 2,08 m só de capa e 2,44 − 2,08 = 0,36 m de nervuras
    com a espessura toda; a parte maciça vizinha (y de 2,44 a 3,00, sem vazio) entra inteira."""
    from types import SimpleNamespace

    from estructo.lajes import esforcos_rpu as er
    from estructo.modelo.elementos import FormaNervura, NervuraLaje, VazioLaje
    f = FormaNervura(altura=0.20, intereixo_x=0.61, vazio_inferior_x=0.55, vazio_superior_x=0.49,
                     intereixo_y=0.61, vazio_inferior_y=0.55, vazio_superior_y=0.49)
    nv = NervuraLaje(forma=f, capa=0.05, vazios=[VazioLaje((0.305, 0.305 + 0.61 * j)) for j in range(4)])
    pav = SimpleNamespace(lajes=[_laje(0, 0, 1.22, 3.0, 0.25, nervura=nv)], rtes=[])
    r = _rpu(pontos=[(0.0, 1.5), (1.22, 1.5)], largura=3.0)
    sc = el.secao_no_corte(pav, (0.305, 1.5), (1.0, 0.0), er.regioes_da_rpu(pav, r))
    assert [c for r_ in sorted(sc.retangulos) for c in r_] == pytest.approx([3.0 - 2.08, 0.0, 0.25, 2.08, 0.0, 0.05])


def test_elevacao_com_secao_variavel_ao_longo_da_rpu():
    """RPU de 8 m sobre a laje de 20 cm (x de 0 a 4) e a de 10 cm (x de 4 a 8), topos alinhados: referência no fundo
    da de 20 cm (y = −0,20). Pontas no CG de cada seção: z = 10 cm (CG −0,10) e 15 cm (CG −0,05), e = 0 nas duas.
    Ponto baixo em x = 3 (na de 20 cm): z = 3,5 + 0,785 = 4,285 cm; o Mcab usa o k de cada seção."""
    from types import SimpleNamespace

    from estructo.lajes import esforcos_rpu as er
    pav = SimpleNamespace(lajes=[_laje(0, -1, 4, 1, 0.20), _laje(4, -1, 8, 1, 0.10)], rtes=[])
    r = _rpu(pontos=[(0.0, 0.0), (8.0, 0.0)], largura=2.0)
    s = _estacoes(8.0)
    m = [20.0 * (1 - ((x - 3.0) / 5.0) ** 2) if x >= 3 else 20.0 * (1 - ((x - 3.0) / 3.0) ** 2) for x in s]
    env = er.EnvoltoriaRpu(r.id, 2.0, ["QP1"], list(s), [(x, 0.0) for x in s], [[v * 2.0] for v in m],
                           [[v] for v in m], [[v] for v in m], [(1.0, 0.0)] * len(s))
    ev = el.da_envoltoria(r, pav, env)
    assert ev.referencia == pytest.approx(-0.20)
    assert ev.secao_em(1.0).altura == pytest.approx(0.20) and ev.secao_em(7.0).altura == pytest.approx(0.10)
    assert ev.cabo.z(0) == pytest.approx(10.0) and ev.cabo.z(800) == pytest.approx(15.0)
    assert ev.excentricidade(0.0) == pytest.approx(0.0) and ev.excentricidade(8.0) == pytest.approx(0.0)
    assert [(p.tipo, p.s) for p in ev.pontos] == [("ponta", 0.0), ("baixo", 3.0), ("ponta", 8.0)]
    assert ev.cabo.z(300) == pytest.approx(4.285)
    for x in (2.0, 6.0):
        sc = ev.secao_em(x)
        assert ev.mcab(x)[0] == pytest.approx(ev.p_por_metro * (sc.k_inf - ev.excentricidade(x)))


def test_editar_excentricidade_refaz_o_mcab_na_hora():
    """Biapoiada (h = 20 cm): o ponto baixo em x = 4 m vai a e = −3 cm ⇒ z = 10 − 3 = 7 cm e Mcab,inf =
    P·(0,2/6 + 0,03); e = −50 cm passa do limite e fica em −5,715 cm (cobrimento + bainha)."""
    s, m = _biapoiada(30.0)
    ev = el.elevacao(_rpu(pontos=[(0.0, 0.0), (L, 0.0)]), H, s, m, m)
    i = next(k for k, p in enumerate(ev.cabo.elevacao) if p.x == pytest.approx(400))
    assert ev.definir_excentricidade(i, -0.03) == pytest.approx(-0.03)
    assert ev.cabo.z(400) == pytest.approx(7.0)
    assert ev.mcab(4.0)[0] == pytest.approx(ev.p_por_metro * (0.2 / 6 + 0.03))
    assert ev.definir_excentricidade(i, -0.50) == pytest.approx(-0.05715)


def test_apoios_na_rpu_do_edificio_exemplo():
    """Apoios desenhados na elevação (Rodrigo, 06/12/2026: «desenho do apoio igual na elevação de armadura de vigas,
    com uma linha de interrupção»). Oráculo à mão, pelas plantas das vigas do edifício-exemplo (`tools.exemplo_3d`):
    V4 x ∈ [-0,1; 0,1], V5 x ∈ [4,4; 4,6], V6 x ∈ [9,4; 9,6], V7 x ∈ [13,9; 14,1] na altura y = 2,5; V1 y ∈ [-0,1; 0,1],
    V2 y ∈ [4,9; 5,1], V3 y ∈ [10,4; 10,6] em x = 2. O trecho s é medido a partir do início da RPU."""
    from tools.exemplo_3d import projeto_exemplo
    from estructo.modelo import protensao_lajes as pl
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    # RPU em x, começando em x = -0,5: s = x + 0,5
    r = pl.RegiaoProtensaoUniforme(pontos=[(-0.5, 2.5), (14.5, 2.5)], largura=2.0)
    ap = el.apoios_na_rpu(ed, pav, r)
    assert [a[2] for a in ap] == ["V4", "V5", "V6", "V7"] and {a[3] for a in ap} == {"Viga"}
    assert [v for a in ap for v in a[:2]] == pytest.approx([0.4, 0.6, 4.9, 5.1, 9.9, 10.1, 14.4, 14.6])
    # RPU em y, em x = 2, começando em y = -0,5: s = y + 0,5
    r = pl.RegiaoProtensaoUniforme(pontos=[(2.0, -0.5), (2.0, 11.0)], largura=2.0, direcao="Secundária")
    ap = el.apoios_na_rpu(ed, pav, r)
    assert [a[2] for a in ap] == ["V1", "V2", "V3"]
    assert [v for a in ap for v in a[:2]] == pytest.approx([0.4, 0.6, 5.4, 5.6, 10.9, 11.1])
    # RPU dentro de uma laje só: nenhum apoio
    assert el.apoios_na_rpu(ed, pav, pl.RegiaoProtensaoUniforme(pontos=[(0.5, 2.5), (4.0, 2.5)])) == []


def test_trechos_de_secao_e_propriedades_por_metro():
    """«Dados da seção» (Rodrigo, 06/12/2026). Trechos: a RPU do teste de seção variável tem 20 cm de 0 a 4 m e 10 cm
    de 4 a 8 m. Propriedades por metro, à mão (retângulo b = 100 cm, h = 20 cm): A = 2000 cm²/m, ycg = 10 cm,
    I = 100·20³/12 = 66 666,7 cm⁴/m, Ws = Wi = I/10 = 6 666,7 cm³/m; a RPU de 2 m dá os mesmos valores por metro."""
    from types import SimpleNamespace

    from estructo.lajes import esforcos_rpu as er
    from estructo_ui.janelas.elevacao_rpu import propriedades_por_metro
    pav = SimpleNamespace(lajes=[_laje(0, -1, 4, 1, 0.20), _laje(4, -1, 8, 1, 0.10)], rtes=[])
    r = _rpu(pontos=[(0.0, 0.0), (8.0, 0.0)], largura=2.0)
    s = _estacoes(8.0)
    m = [10.0] * len(s)
    env = er.EnvoltoriaRpu(r.id, 2.0, ["QP1"], list(s), [(x, 0.0) for x in s], [[v * 2.0] for v in m],
                           [[v] for v in m], [[v] for v in m], [(1.0, 0.0)] * len(s))
    ev = el.da_envoltoria(r, pav, env)
    tr = ev.trechos_de_secao()
    assert len(tr) == 2
    assert tr[0][0] == pytest.approx(0.0) and tr[1][1] == pytest.approx(8.0) and tr[0][1] == tr[1][0]
    assert abs(tr[0][1] - 4.0) <= max(b - a for a, b in zip(s, s[1:]))
    assert (tr[0][2].altura, tr[1][2].altura) == pytest.approx((0.20, 0.10))
    v = propriedades_por_metro(tr[0][2], ev.largura)
    assert (v["area"], v["ycg"], v["inercia"], v["ws"], v["wi"], v["h"], v["largura"]) == pytest.approx(
        (2000.0, 10.0, 66666.667, 6666.667, 6666.667, 20.0, 200.0))


def test_tensoes_nas_fibras_pela_resistencia_dos_materiais():
    """Modo Tensões (LP.3b). Biapoiada h = 20 cm, ponto baixo em x = 4 m posto em e = −5 cm. À mão, por metro:
    A = 0,20 m², W = 0,20²/6 = 0,006667 m³; σinf = −P/A + (M + P·e)/W, σsup = −P/A − (M + P·e)/W (tração +).
    Com M = 30 kN·m/m: σinf = −5P + (30 − 0,05P)/0,006667 kPa. Nas pontas (e = 0, M = 0): σ = −P/A nas duas."""
    s, m = _biapoiada(30.0)
    ev = el.elevacao(_rpu(pontos=[(0.0, 0.0), (L, 0.0)]), H, s, m, m)
    i = next(k for k, p in enumerate(ev.cabo.elevacao) if p.x == pytest.approx(400))
    ev.definir_excentricidade(i, -0.05)
    p = ev.p_por_metro
    w = 0.20 ** 2 / 6.0
    sinf = (-p / 0.20 + (30.0 - 0.05 * p) / w) / 1000.0
    ssup = (-p / 0.20 - (30.0 - 0.05 * p) / w) / 1000.0
    assert ev.tensoes(4.0, 30.0) == pytest.approx((ssup, sinf))
    assert ev.tensoes(0.0, 0.0) == pytest.approx((-p / 0.20 / 1000.0, -p / 0.20 / 1000.0))
    assert ev.tensao_media(4.0) == pytest.approx(p / 0.20 / 1000.0)


def test_limites_de_tensao_por_finalidade():
    """D-1154 (hipótese, padrões do TQS): QP tração nula, frequente 1,5·fctk,inf; compressão 0,6·fck. fck = 25:
    fct,m = 0,3·25^(2/3) = 2,565 MPa, fctk,inf = 0,7·2,565 = 1,795 MPa, 1,5·1,795 = 2,693 MPa; 0,6·25 = 15 MPa (o
    «−15,00» do eixo do EAGLPRO). Critérios configuráveis: «fctk,inf» dá 1,795; «Sem verificação», nada."""
    assert el.limites_de_tensao("quase permanente", 25.0) == pytest.approx((15.0, 0.0))
    assert el.limites_de_tensao("frequente", 25.0) == pytest.approx((15.0, 2.6932), abs=1e-3)
    assert el.limites_de_tensao("frequente", 25.0, 0.5, tracao_freq="fctk,inf") == pytest.approx((12.5, 1.7955),
                                                                                             abs=1e-3)
    assert el.limites_de_tensao("quase permanente", 25.0, tracao_qp="Sem verificação") == (None, None)
    assert el.limites_de_tensao("ELU", 25.0) == (None, None)


@pytest.mark.parametrize("rebaixo", [0.0, 0.05])
def test_variacao_de_altura_tensoes_e_mcab_dos_dois_lados(rebaixo):
    """Pedido do Eng. Rodrigo (06/12/2026): conferir os esforços nas variações de altura. RPU de 8 m sobre a laje de
    20 cm (x de 0 a 4, topo y = 0) e a de 10 cm (x de 4 a 8, topo y = −rebaixo). Referência no fundo da de 20 cm
    (y = −0,20). Em cada lado da mudança, à mão, por metro, com a seção do próprio lado:
    - 20 cm: A = 0,20, CG = −0,10, W = 0,2²/6; 10 cm: A = 0,10, CG = −rebaixo − 0,05, W = 0,1²/6;
    - e = z_cabo − CG (o cabo é contínuo, o CG salta): a força P no cabo passa a ter outra excentricidade, e o momento
      isostático da protensão salta P·ΔCG na mudança (o salto do Mcab);
    - σinf = −P/A + (M + P·e)/W, σsup = −P/A − (M + P·e)/W (tração +), com o mesmo M nos dois lados."""
    from types import SimpleNamespace

    from estructo.lajes import esforcos_rpu as er
    pav = SimpleNamespace(lajes=[_laje(0, -1, 4, 1, 0.20), _laje(4, -1, 8, 1, 0.10, rebaixo=rebaixo)], rtes=[])
    r = _rpu(pontos=[(0.0, 0.0), (8.0, 0.0)], largura=2.0)
    s = _estacoes(8.0)
    m = [20.0 * (1 - ((x - 3.0) / 5.0) ** 2) if x >= 3 else 20.0 * (1 - ((x - 3.0) / 3.0) ** 2) for x in s]
    env = er.EnvoltoriaRpu(r.id, 2.0, ["QP1"], list(s), [(x, 0.0) for x in s], [[v * 2.0] for v in m],
                           [[v] for v in m], [[v] for v in m], [(1.0, 0.0)] * len(s))
    ev = el.da_envoltoria(r, pav, env)
    p = ev.p_por_metro
    mx = 15.0
    for x, h, cg in ((3.9, 0.20, -0.10), (4.1, 0.10, -rebaixo - 0.05)):
        a, w = h, h * h / 6.0
        z = ev.cabo.z(x * 100.0) / 100.0 + ev.referencia            # cota do cabo (m)
        e = z - cg
        assert ev.excentricidade(x) == pytest.approx(e)
        sinf = (-p / a + (mx + p * e) / w) / 1000.0
        ssup = (-p / a - (mx + p * e) / w) / 1000.0
        assert ev.tensoes(x, mx) == pytest.approx((ssup, sinf))
        # Mcab da fibra inferior: P·(W/A − e)
        assert ev.mcab(x)[0] == pytest.approx(p * (h / 6.0 - e))
    # o cabo cabe na parte mais fina dos dois lados (cobrimento + bainha)
    for x in (3.9, 4.1):
        lo, hi = el._mais_proxima(ev.estacoes, ev.limites_z, x)
        assert lo - 1e-6 <= ev.cabo.z(x * 100.0) <= hi + 1e-6


def test_variacao_de_altura_sobre_a_viga_toma_a_laje_mais_fina():
    """Laje de 20 cm (x de 0 a 3,9) e de 10 cm (x de 4,1 a 8) com uma viga entre elas (sem laje no corte de 3,9 a
    4,1): no trecho da viga vale a seção da laje mais fina (face crítica da variação de altura), dos dois lados da
    linha do apoio; fora dele, a de cada laje."""
    from types import SimpleNamespace

    from estructo.lajes import esforcos_rpu as er
    pav = SimpleNamespace(lajes=[_laje(0, -1, 3.9, 1, 0.20), _laje(4.1, -1, 8, 1, 0.10)], rtes=[])
    r = _rpu(pontos=[(0.0, 0.0), (8.0, 0.0)], largura=2.0)
    s = _estacoes(8.0)
    m = [10.0] * len(s)
    env = er.EnvoltoriaRpu(r.id, 2.0, ["QP1"], list(s), [(x, 0.0) for x in s], [[v * 2.0] for v in m],
                           [[v] for v in m], [[v] for v in m], [(1.0, 0.0)] * len(s))
    ev = el.da_envoltoria(r, pav, env)
    assert ev.secao_em(3.8).altura == pytest.approx(0.20)
    assert ev.secao_em(4.0).altura == pytest.approx(0.10)
    assert ev.secao_em(4.2).altura == pytest.approx(0.10)


def test_perdas_por_atrito_e_acomodacao_em_cabo_reto():
    """Cabo reto (Σα = 0) de 8 m, ativo à esquerda, k = 0,0035/m, δ = 1 mm, Ep = 210 GPa, 1 cordoalha Ø12,7
    (Ap = 0,99 cm², a do catálogo de cordoalhas do V-PRO, `vpro.CORDOALHAS`). À mão (9.6.3.3.2.2 e 9.6.3.3.2.3):
    P(x) = Pi·e^(−k·x); a área entre P e o espelho até w, 2·Pi·[(1 − e^(−k·w))/k − w·e^(−k·w)], iguala
    δ·Ep·Ap = 0,001·210e6·0,99e-4 = 20,79 kN·m (w por bissecção);
    na ponta, P0 = 2·P(w) − Pi. Alongamento = Pi·(1 − e^(−k·L))/k / (Ep·Ap). Diferidas: a média em t = ∞ é o Pinf."""
    import math as m_

    from estructo.protensao import vpro
    s, mm = _biapoiada(0.0)
    r = _rpu(pontos=[(0.0, 0.0), (L, 0.0)], ancoragem="Ativa à esquerda")
    ev = el.elevacao(r, H, s, mm, mm)
    ev.cabo = vpro.Cabo("RPU 1", elevacao=[vpro.Ponto(0.0, 10.0, 0.0), vpro.Ponto(800.0, 10.0, 0.0)])
    k, eap = 0.0035, 210e6 * 0.99e-4
    pr = el.perdas_da_rpu(ev, r, mu=0.08, k=k, acomodacao_mm=1.0, ep=210_000.0)
    pi, n = ev.p0, ev.n_adotado
    alvo = 0.001 * eap

    def area(w):
        return 2 * pi * ((1 - m_.exp(-k * w)) / k - w * m_.exp(-k * w))
    lo, hi = 0.0, L
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if area(mid) < alvo else (lo, mid)
    w = (lo + hi) / 2
    assert pr.alcances[0] == pytest.approx(w, rel=0.01)
    assert pr.p_atrito[-1] == pytest.approx(n * pi * m_.exp(-k * L))
    assert pr.p_t0[0] == pytest.approx(n * (2 * pi * m_.exp(-k * w) - pi), rel=1e-3)
    assert pr.alongamentos[0] == pytest.approx(pi * (1 - m_.exp(-k * L)) / k / eap * 1000.0, rel=1e-4)
    assert sum(pr.p_inf) / len(pr.p_inf) == pytest.approx(n * ev.pinf)
