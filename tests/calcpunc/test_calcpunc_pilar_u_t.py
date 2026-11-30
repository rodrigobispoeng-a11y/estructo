"""Pilares em U e em T (Estructo P.6d8, D-493): C′ e C″ pelo polígono circunscrito (NBR 6118:2023, 19.5.2.6,
Fig. 19.6), como o L do CalcPunc (D29 a D37), com uma aresta por reentrância.

Oráculos à mão: o polígono circunscrito é digitado aqui, com as coordenadas calculadas no comentário (CG da seção
pela soma das áreas das partes), e o contorno C′ é montado neste arquivo como a soma de Minkowski do polígono com o
círculo de raio 2d (lados transladados de r pela normal e arcos de raio r nos vértices), independente de
`geometria.contorno_poligonal`. u, centroide e Wp = ∫|e| dℓ (19.5.2.2) são integrados aqui, com passo fino.
"""

import math

import pytest

from estructo.puncao.calcpunc import calculo as calc
from estructo.puncao.calcpunc import geometria as geo
from estructo.puncao.calcpunc import parametros as pm

NBR = pm.CRITERIOS_NBR.com(alternar_sinais=False)

# U 80 × 50: alma embaixo (80 × 20), abas de 20 subindo nas pontas até 50. Áreas: alma 1600 (CG y = 10), abas
# 2 × 600 (y = 35): yg = (16 000 + 42 000)/2800 = 20,714 cm; xg = 40.
U_ENTRADA = ((0, 0), (80, 0), (80, 50), (60, 50), (60, 20), (20, 20), (20, 50), (0, 50))
YG_U = 58000.0 / 2800.0
# polígono circunscrito no CG: o retângulo 80 × 50, com a boca do U (40 cm) como aresta de reentrância
CASCO_U = [(-40.0, -YG_U), (40.0, -YG_U), (40.0, 50.0 - YG_U), (-40.0, 50.0 - YG_U)]

# T 60 × 60: mesa 60 × 20 em cima, alma 20 × 40 centrada. Áreas: alma 800 (y = 20), mesa 1200 (y = 50):
# yg = (16 000 + 60 000)/2000 = 38 cm; xg = 30.
T_ENTRADA = ((20, 0), (40, 0), (40, 40), (60, 40), (60, 60), (0, 60), (0, 40), (20, 40))
CASCO_T = [(-10.0, -38.0), (10.0, -38.0), (30.0, 2.0), (30.0, 22.0), (-30.0, 22.0), (-30.0, 2.0)]


def pilar(forma, posicao="interno"):
    ent, (b, h) = (U_ENTRADA, (80.0, 50.0)) if forma == "U" else (T_ENTRADA, (60.0, 60.0))
    return calc.Pilar("P1", b, h, None, posicao, secao=ent, forma=forma)


def entrada(forma, posicao="interno", crit=NBR, fk=20.0, mxk=7.0, myk=5.0):
    """Laje do exemplo E1 do L (h = 18, d = 15, fck = 30, ρ = 0,3 %)."""
    laje = calc.Laje(h=18.0, dx=15.0, fck=30.0, rho_x=0.3, rho_y=0.3,
                     pos_x=calc.Barras(10.0, 18.0), pos_y=calc.Barras(10.0, 18.0))
    return calc.Entrada(pilar(forma, posicao), laje, [calc.Carregamento("C1", fk, mxk, myk)],
                        calc.ArmaduraPuncao(pm.ESTRIBO, 8.0), [], crit)


def minkowski(casco, r, passo=0.005):
    """(comprimento, x, y) dos trechos do contorno a r do polígono convexo anti-horário: cada lado transladado de r pela
    normal externa e, em cada vértice, o arco de raio r entre as normais dos dois lados."""
    n = len(casco)
    normais = []
    for i in range(n):
        (x0, y0), (x1, y1) = casco[i], casco[(i + 1) % n]
        c = math.hypot(x1 - x0, y1 - y0)
        normais.append(((y1 - y0) / c, -(x1 - x0) / c))
    pts = []
    for i in range(n):
        (x0, y0), (x1, y1) = casco[i], casco[(i + 1) % n]
        nx, ny = normais[i]
        c = math.hypot(x1 - x0, y1 - y0)
        k = max(1, math.ceil(c / passo))
        pts += [(c / k, x0 + (x1 - x0) * (j + 0.5) / k + r * nx, y0 + (y1 - y0) * (j + 0.5) / k + r * ny)
                for j in range(k)]
        mx, my = normais[(i + 1) % n]
        a0 = math.atan2(ny, nx)
        da = math.atan2(nx * my - ny * mx, nx * mx + ny * my)
        k = max(1, math.ceil(r * da / passo))
        pts += [(r * da / k, x1 + r * math.cos(a0 + da * (j + 0.5) / k), y1 + r * math.sin(a0 + da * (j + 0.5) / k))
                for j in range(k)]
    return pts


def integrais(pts):
    u = sum(l for l, _, _ in pts)
    cx = sum(l * x for l, x, _ in pts) / u
    cy = sum(l * y for l, _, y in pts) / u
    return u, cx, cy, sum(l * abs(x - cx) for l, x, _ in pts), sum(l * abs(y - cy) for l, _, y in pts)


# ---------------------------------------------------------------- seção


def test_secao_u_cg_casco_e_reentrancia():
    s = pilar("U").secao_l
    assert s.area == pytest.approx(2800.0)
    assert s.cg_entrada == pytest.approx((40.0, YG_U))
    # o retângulo, com as pontas internas das abas sobre a aresta de cima: a boca do U é a aresta de reentrância
    casco = s.poligono
    assert len(casco) == 6 and set(map(lambda q: (round(q[0], 6), round(q[1], 6)), casco)) >= {
        (round(x, 6), round(y, 6)) for x, y in CASCO_U}
    (i,) = s.arestas_reentrancia
    a, b = casco[i], casco[(i + 1) % 6]
    assert sorted([a[0], b[0]]) == pytest.approx([-20.0, 20.0]) and a[1] == pytest.approx(50.0 - YG_U)
    assert s.profundidade_reentrancia == pytest.approx(30.0)          # 50 − 20: fundo da boca à aresta
    assert sum(abs(geo._area_assinada(t)) for t in s.pecas_reentrancia) == pytest.approx(40.0 * 30.0)
    assert s.faces_externas == {pm.ESQUERDA, pm.DIREITA, pm.INFERIOR}
    assert sum(w * h for _, _, w, h in s.retangulos) == pytest.approx(2800.0)
    nomes = [f[0] for f in s.faces()]
    assert len(set(nomes)) == 8                                          # as pontas das abas com nomes distintos


def test_secao_t_cg_casco_e_reentrancias():
    s = pilar("T").secao_l
    assert s.cg_entrada == pytest.approx((30.0, 38.0))
    assert [c for q in s.poligono for c in q] == pytest.approx([c for q in CASCO_T for c in q])
    assert len(s.arestas_reentrancia) == 2                               # as duas diagonais mesa-alma
    # quina reentrante (±10; 2) à diagonal (10; −38)–(30; 2): |20·(2+38) − 40·(10−10)|/√(20² + 40²) = 800/44,72
    assert s.profundidade_reentrancia == pytest.approx(800.0 / math.hypot(20.0, 40.0))
    assert sum(abs(geo._area_assinada(t)) for t in s.pecas_reentrancia) == pytest.approx(2 * 0.5 * 20.0 * 40.0)
    assert s.faces_externas == {pm.SUPERIOR}
    assert sum(w * h for _, _, w, h in s.retangulos) == pytest.approx(2000.0)


# ---------------------------------------------------------------- contornos à mão


@pytest.mark.parametrize("forma, casco", [("U", CASCO_U), ("T", CASCO_T)])
def test_c_linha_interno_igual_a_soma_de_minkowski(forma, casco):
    e = entrada(forma)
    d = e.laje.d
    g = calc.montar_contorno(e, "C'", 2.0 * d, d)
    u, cx, cy, wx, wy = integrais(minkowski(casco, 2.0 * d))
    perimetro = sum(math.dist(casco[i], casco[(i + 1) % len(casco)]) for i in range(len(casco)))
    assert u == pytest.approx(perimetro + 2.0 * math.pi * 2.0 * d, rel=1e-9)
    assert g.completo.comprimento == pytest.approx(u, rel=1e-9)
    assert g.completo.centroide == pytest.approx((cx, cy), abs=1e-4)
    assert g.completo.wp("x", cx) == pytest.approx(wx, rel=1e-5)
    assert g.completo.wp("y", cy) == pytest.approx(wy, rel=1e-5)


def test_u_interno_valores_fechados():
    """Casco = retângulo 80 × 50: u1 = 2(80 + 50) + 2π·30 = 448,50 cm; u0 = 260 cm; centroide no meio do retângulo,
    4,286 cm acima do CG; Wp pelas fórmulas do retângulo (19.5.2.2): C1²/2 + C1C2 + 4C2d + 16d² + 2πdC1."""
    e = entrada("U")
    r = calc.calcular(e)
    assert r.c1.u == pytest.approx(260.0 + 60.0 * math.pi)
    assert r.c.u == pytest.approx(260.0)
    esf = calc.esforcos_de_calculo(e)[0]
    d, f = 15.0, esf.f
    ey = 25.0 - YG_U
    wp = {"x": 80.0 ** 2 / 2 + 80 * 50 + 4 * 50 * d + 16 * d * d + 2 * math.pi * d * 80,
          "y": 50.0 ** 2 / 2 + 50 * 80 + 4 * 80 * d + 16 * d * d + 2 * math.pi * d * 50}
    k = {"x": 0.60 + 0.6 * 0.10, "y": 0.45 + 0.25 * 0.15}            # Tabela 19.2: C1/C2 = 1,6 e 0,625
    m = {"x": abs(esf.m["x"]), "y": abs(esf.m["y"] - f * ey)}           # D31: M − FSd·e*
    tau = 10.0 * f / (r.c1.u * d) + sum(10.0 * k[a] * m[a] / (wp[a] * d) for a in "xy")
    (parcelas,) = r.c1.verificacoes
    por = {p.eixo: p for p in parcelas}
    for a in "xy":
        assert por[a].k == pytest.approx(k[a])
        assert por[a].wp == pytest.approx(wp[a], rel=1e-9)
        assert por[a].m_calc == pytest.approx(m[a], rel=1e-9)
    assert r.c1.tau_sd == pytest.approx(tau, rel=1e-9)
    assert any("em U" in n for n in r.notas)


def test_u_desprezar_reentrancia_tira_a_boca():
    """D35 no U: sai de C′ o trecho em frente à boca, de 40 cm (u1 = 448,50 − 40)."""
    r = calc.calcular(entrada("U", crit=NBR.com(desprezar_reentrancia=True)))
    assert r.c1.u == pytest.approx(260.0 + 60.0 * math.pi - 40.0)


def test_u_borda_na_alma_igual_ao_retangulo():
    """Alma na borda livre: u* = 2a + C2 + π·2d, a = mín(1,5d; 0,5·50) = 22,5 (Fig. 19.3), como o retângulo 80 × 50."""
    r = calc.calcular(entrada("U", "borda_inferior"))
    assert r.c1.u == pytest.approx(2 * 22.5 + 80.0 + 30.0 * math.pi)


def test_t_borda_no_topo_da_mesa():
    """Mesa na borda livre (superior): ficam o lado de baixo da alma (20), as duas diagonais (2·√(20² + 40²)), os
    arcos de baixo (ângulos externos 63,43° e 26,57° de cada lado: π no total, π·30) e, nos lados da mesa (20 cm),
    a = mín(1,5d; 0,5·20) = 10 cm (D34)."""
    r = calc.calcular(entrada("T", "borda_superior"))
    assert r.c1.u == pytest.approx(20.0 + 2 * math.hypot(20.0, 40.0) + 30.0 * math.pi + 2 * 10.0)


def test_t_borda_na_ponta_da_alma_e_recusada():
    with pytest.raises(ValueError, match="face externa inteira"):
        calc.calcular(entrada("T", "borda_inferior"))


def test_u_borda_na_boca_e_recusada():
    with pytest.raises(ValueError, match="face externa inteira"):
        calc.calcular(entrada("U", "borda_superior"))


@pytest.mark.parametrize("forma", ["U", "T"])
def test_colapso_pelas_oito_faces(forma):
    """19.5.4: as 8 faces reais, no mínimo 2 barras por face (20.3.1)."""
    r = calc.calcular(entrada(forma))
    assert len(r.colapso.barras) == 8
    assert all(n >= 2 for _, n, _ in r.colapso.barras)


def test_l_pela_secao_poligonal_igual_a_secao_l():
    """A SecaoPoligonal com os vértices do L dá o mesmo cálculo da SecaoL (E1 do CalcPunc)."""
    l = calc.Pilar("PL", 60.0, 60.0, None, "interno", 20.0, 20.0, "NE")
    e = entrada("U")
    e.pilar = l
    ref = calc.calcular(e)
    e2 = entrada("U")
    e2.pilar = calc.Pilar("PL", 60.0, 60.0, None, "interno", secao=tuple(l.secao_l.vertices), forma="L")
    r = calc.calcular(e2)
    assert r.c1.u == pytest.approx(ref.c1.u, rel=1e-12)
    assert r.c1.tau_sd == pytest.approx(ref.c1.tau_sd, rel=1e-12)
    assert r.c.tau_sd == pytest.approx(ref.c.tau_sd, rel=1e-12)


# ---------------------------------------------------------------- detalhamento (D-493)

from estructo.puncao.calcpunc import detalhamento as dt  # noqa: E402


def _detalhe(forma, estilo):
    e = entrada(forma, fk=60.0, mxk=0.0, myk=0.0,
                crit=NBR.com(detalhe_estribo=estilo, armadura_obrigatoria=False))
    e.laje.cobrimento = 2.5
    r = calc.calcular(e)
    det = dt.detalhar(r)
    assert det is not None
    return r, det


def _zona(fc):
    """Os quatro cantos da região da faixa (porta-estribos e estribos), no sistema global."""
    s0, s1 = fc.trecho
    m = fc.largura / 2.0
    vx, vy = -fc.uy, fc.ux
    return [(fc.x + s * fc.ux + k * m * vx, fc.y + s * fc.uy + k * m * vy) for s, k in ((s0, -1), (s1, -1), (s1, 1),
                                                                                           (s0, 1))]


def test_u_fechado_faixa_no_meio_da_boca_e_faixas_sem_cruzar():
    """Boca do U (40 cm entre as abas, fundo a 30 cm da aresta do polígono circunscrito): uma faixa no eixo da boca,
    normal (0; 1), a partir do fundo; nenhuma faixa de quina cruza outra (as diagonais das pontas internas das abas se
    cruzariam 20 cm acima da boca e saem)."""
    r, det = _detalhe("U", pm.FECHADO)
    yf = 20.0 - YG_U                                  # fundo da boca no sistema do CG
    boca = [fc for fc in det.faixas_canto if fc.eixos and fc.reentrante]
    assert len(boca) == 1
    assert (boca[0].x, boca[0].y, boca[0].ux, boca[0].uy) == pytest.approx((0.0, yf, 0.0, 1.0))
    faixas = [fc for fc in det.faixas_canto if fc.eixos]
    for i, a in enumerate(faixas):
        for b in faixas[i + 1:]:
            assert not geo._sobrepoem(_zona(a), _zona(b))
    # as pernas da linha k na boca ficam a sk da seção (sobre a linha)
    for al in boca[0].eixos:
        for p in al.pernas:
            assert dt._dist_l(p.x, p.y, r.entrada.pilar.secao_l.vertices) == pytest.approx(
                det.distancias[p.linha - 1], abs=1e-6)


@pytest.mark.parametrize("forma", ["U", "T"])
def test_pente_pernas_de_alinhamentos_que_se_cruzam_respeitam_a_folga(forma):
    """D21: entre pernas de alinhamentos de origens diferentes, ao menos Ø + 2 cm (os leques da boca do U param antes
    de cruzar o alinhamento do meio)."""
    r, det = _detalhe(forma, pm.PENTE)
    folga = det.phi / 10.0 + 2.0
    v = r.entrada.pilar.secao_l.vertices
    for al in det.alinhamentos:
        for p in al.pernas:
            assert dt._dist_l(p.x, p.y, v) >= det.distancias[p.linha - 1] - 1e-6
    if forma == "U":
        meio = [al for al in det.alinhamentos if abs(al.x0) < 1e-9 and al.ux == 0.0]
        assert len(meio) == 1
        for al in det.alinhamentos:
            if al is meio[0] or al.origem != dt.CANTO:
                continue
            for p in al.pernas:
                assert min(math.dist((p.x, p.y), (q.x, q.y)) for q in meio[0].pernas) >= folga - 1e-9
