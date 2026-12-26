"""P.12b8: pilares em U e em T na calculadora isolada de punção, pelo mesmo motor da punção do modelo (P.6d8, D-493:
`calc.Pilar(secao=..., forma=...)`, polígono circunscrito da NBR 6118:2023, 19.5.2.6, Fig. 19.6).

Oráculos à mão (NBR 6118:2023, 19.5.2.2 e Tabela 19.2), laje h = 18 cm, dx = dy = 15 cm (d = 15), γf = 1, F = 200 kN,
sem momento aplicado:

U 80 × 50 (alma de 20 embaixo, abas de 20): área 1600 + 2·600 = 2800 cm²; yg = (1600·10 + 1200·35)/2800 = 20,714 cm.
- polígono circunscrito = o retângulo 80 × 50 (a boca, 40 cm, é a aresta de reentrância): u(C) = 2·(80 + 50) = 260 cm;
- u(C′) = 260 + 2π·2d = 260 + 60π = 448,496 cm;
- e* = centro do retângulo − CG = 25 − 20,714 = 4,286 cm (D31 do CalcPunc: M − FSd·e*), M* = 200·4,286 = 857,14 kN·cm;
- Wp na direção de e* (C1 = 50, C2 = 80): C1²/2 + C1·C2 + 4·C2·d + 16d² + 2π·d·C1
  = 1250 + 4000 + 4800 + 3600 + 4712,39 = 18 362,39 cm²;
- K (C1/C2 = 0,625, interpolado na Tabela 19.2 entre 0,5 → 0,45 e 1,0 → 0,60) = 0,4875;
- τSd(C′) = F/(u·d) + K·M*/(Wp·d) = 200/(448,496·15) + 0,4875·857,14/(18 362,39·15) kN/cm²
  = 0,029729 + 0,001517 = 0,031246 kN/cm² = 0,31246 MPa.
O mesmo U deitado (boca para +x ou −x, caixa 50 × 80) é a mesma seção girada: u e τSd iguais, Wp e K na direção x.

T 60 × 60 (mesa 60 × 20 em cima, alma 20 × 40 centrada): o polígono circunscrito troca cada reentrância pela diagonal
mesa-alma, √(20² + 40²) = 44,721 cm; u(C) = 20 (pé da alma) + 2·44,721 + 2·20 (lados da mesa) + 60 (topo)
= 209,443 cm; u(C′) = 209,443 + 60π = 397,938 cm.
"""
import math

import pytest

from estructo.puncao import calculadora as cp

YG_U = (1600.0 * 10.0 + 1200.0 * 35.0) / 2800.0
U_C1 = 260.0 + 60.0 * math.pi
T_C = 20.0 + 2.0 * math.hypot(20.0, 40.0) + 2.0 * 20.0 + 60.0


def dados(forma, b, h, lado="N", posicao="interno", **k):
    base = dict(nome="P1", b=b, h=h, forma=forma, lado=lado, posicao=posicao, h_laje=0.18, dx=0.15, dy=0.15,
                fck=30.0, rho_x=0.30, rho_y=0.30, gama_f=1.0, carregamentos=[cp.CarregamentoPuncao("C1", 200.0)])
    return cp.DadosPuncaoIsolada(**(base | k))


def _parcela(r, eixo):
    (parcelas,) = r.c1.verificacoes
    return next(p for p in parcelas if p.eixo == eixo)


def test_oraculo_a_mao():
    assert YG_U == pytest.approx(20.714, abs=1e-3)
    assert U_C1 == pytest.approx(448.496, abs=1e-3)
    wp = 50 ** 2 / 2 + 50 * 80 + 4 * 80 * 15 + 16 * 15 ** 2 + 2 * math.pi * 15 * 50
    assert wp == pytest.approx(18362.39, abs=0.01)
    tau = 200.0 / (U_C1 * 15.0) + 0.4875 * 200.0 * (25.0 - YG_U) / (wp * 15.0)
    assert 10.0 * tau == pytest.approx(0.31246, abs=1e-5)
    assert T_C == pytest.approx(209.443, abs=1e-3)


def test_u_interno_pela_calculadora():
    pp = cp.calcular(dados("U", 0.80, 0.50))
    r = pp.resultado
    assert r.entrada.pilar.em_poligono and r.entrada.pilar.forma == "U"
    assert r.c.u == pytest.approx(260.0, abs=1e-6)
    assert r.c1.u == pytest.approx(U_C1, abs=1e-6)
    py = _parcela(r, "y")
    assert py.e_estrela == pytest.approx(25.0 - YG_U, abs=1e-9)
    assert py.k == pytest.approx(0.4875) and py.wp == pytest.approx(18362.39, abs=0.01)
    assert r.c1.tau_sd == pytest.approx(0.31246, abs=1e-5)


@pytest.mark.parametrize("lado, sinal", [("L", 1.0), ("O", -1.0)])
def test_u_deitado_e_a_mesma_secao_girada(lado, sinal):
    """Boca para +x (L): a alma fica à esquerda, o CG puxa para ela e o centro do retângulo fica 4,286 cm à direita
    (e* > 0 em x); boca para −x (O): o espelho (e* < 0). u, Wp, K e τSd iguais aos do U em pé, agora na direção x."""
    r = cp.calcular(dados("U", 0.50, 0.80, lado)).resultado
    assert r.c.u == pytest.approx(260.0, abs=1e-6) and r.c1.u == pytest.approx(U_C1, abs=1e-6)
    px = _parcela(r, "x")
    assert abs(px.e_estrela) == pytest.approx(25.0 - YG_U, abs=1e-9)
    assert math.copysign(1.0, px.e_estrela) == sinal
    assert px.k == pytest.approx(0.4875) and px.wp == pytest.approx(18362.39, abs=0.01)
    assert r.c1.tau_sd == pytest.approx(0.31246, abs=1e-5)


@pytest.mark.parametrize("lado", cp.LADOS)
def test_t_em_qualquer_lado(lado):
    b, h = (0.60, 0.60)
    r = cp.calcular(dados("T", b, h, lado)).resultado
    assert r.entrada.pilar.forma == "T"
    assert r.c.u == pytest.approx(T_C, abs=1e-6)
    assert r.c1.u == pytest.approx(T_C + 60.0 * math.pi, abs=1e-6)


def test_secao_do_modelador():
    """Os vértices são os do lançamento (`solidos.poligono_abas`), girados para o lado pedido."""
    u = cp.secao_u_t("U", 0.80, 0.50, 0.20, 0.20, "N")
    assert sorted(u) == sorted([(0, 0), (0.8, 0), (0.8, 0.5), (0.6, 0.5), (0.6, 0.2), (0.2, 0.2), (0.2, 0.5), (0, 0.5)])
    t = cp.secao_u_t("T", 0.60, 0.60, 0.20, 0.20, "S")             # mesa embaixo
    assert sorted((round(x, 9), round(y, 9)) for x, y in t) == sorted(
        [(0.4, 0.6), (0.2, 0.6), (0.2, 0.2), (0.0, 0.2), (0.0, 0.0), (0.6, 0.0), (0.6, 0.2), (0.4, 0.2)])
    deitado = cp.secao_u_t("U", 0.50, 0.80, 0.20, 0.20, "L")       # boca para +x: alma à esquerda
    xs, ys = [q[0] for q in deitado], [q[1] for q in deitado]
    assert (max(xs) - min(xs), max(ys) - min(ys)) == pytest.approx((0.50, 0.80))
    assert sum(1 for x, _ in deitado if abs(x) < 1e-9) == 2         # a face da alma, inteira, em x = 0


def test_borda_livre_na_alma_do_u():
    """Alma na borda (boca para cima, borda embaixo): u* = 2a + C2 + π·2d, a = mín(1,5d; C1/2) = mín(22,5; 25)
    = 22,5 cm (Fig. 19.3), como o retângulo 80 × 50: 45 + 80 + 30π."""
    r = cp.calcular(dados("U", 0.80, 0.50, "N", "borda_inferior")).resultado
    assert r.c1.u == pytest.approx(45.0 + 80.0 + 30.0 * math.pi, abs=1e-6)


@pytest.mark.parametrize("forma, b, h, lado, posicao", [("U", 0.80, 0.50, "N", "borda_superior"),
                                                        ("T", 0.60, 0.60, "N", "borda_inferior"),
                                                        ("U", 0.50, 0.80, "L", "borda_direita")])
def test_borda_na_boca_ou_na_ponta_e_recusada(forma, b, h, lado, posicao):
    """D-493 item 2: borda livre só numa face externa inteira; na boca do U ou no pé do T o motor recusa."""
    with pytest.raises(ValueError, match="face externa inteira"):
        cp.calcular(dados(forma, b, h, lado, posicao))


@pytest.mark.parametrize("campo, msg", [(dict(forma="X"), "forma"), (dict(lado="NE"), "lado"),
                                        (dict(esp_alma=0.50), "pilar em U"), (dict(esp_abas=0.40), "pilar em U"),
                                        (dict(tx=0.2, ty=0.2), "circular ou em L"),
                                        (dict(esp_alma=0.0), "espessuras")])
def test_recusas(campo, msg):
    with pytest.raises(ValueError, match=msg):
        cp.entrada(dados(**({"forma": "U", "b": 0.80, "h": 0.50} | campo)))


@pytest.mark.parametrize("forma, b, h", [("U", 0.80, 0.50), ("T", 0.60, 0.60)])
@pytest.mark.parametrize("lado", cp.LADOS)
def test_detalhe_sem_colisoes_nas_quatro_orientacoes(forma, b, h, lado):
    """O detalhe é o desenho da punção do modelo; regra do Eng. Rodrigo (22/11): nenhum texto, chamada ou cota sobre
    armadura, também com a boca do U ou a mesa do T virada para qualquer lado."""
    from estructo.aplicacoes import puncao_desenho as pd
    bb, hh = (h, b) if lado in ("L", "O") else (b, h)
    for arm in cp.ARMADURAS:
        pp = cp.calcular(cp.DadosPuncaoIsolada(b=bb, h=hh, forma=forma, lado=lado, armadura=arm,
                                               carregamentos=[cp.CarregamentoPuncao("C1", 900.0, 20.0, 10.0)]))
        assert pp.resultado.precisa_armadura and pp.detalhamento is not None
        assert pd.colisoes(pp) == []


def test_contorno_da_secao_no_cg():
    pts = cp.contorno_da_secao(dados("U", 0.80, 0.50))
    area = 0.5 * sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    assert area == pytest.approx(0.28)
    assert min(y for _, y in pts) == pytest.approx(-YG_U / 100.0)
    assert len(cp.contorno_da_secao(cp.DadosPuncaoIsolada())) == 4
    assert len(cp.contorno_da_secao(cp.DadosPuncaoIsolada(diametro=0.40))) == 48


# ------------------------------------------------------------------------------------------------- tela


def test_tela_u_e_t(qtbot):
    from PySide6.QtWidgets import QFormLayout
    from estructo_ui.janelas.calculadora_puncao import CalculadoraPuncao
    c = CalculadoraPuncao()
    qtbot.addWidget(c)
    form = c.secoes["Pilar"].findChild(QFormLayout)
    assert not form.isRowVisible(c.esp_alma) and not form.isRowVisible(c.diametro)
    c.forma.setCurrentText("Em U")
    assert form.isRowVisible(c.esp_alma) and form.isRowVisible(c.lado) and not form.isRowVisible(c.tx)
    c.b.setValue(0.80)
    c.h.setValue(0.50)
    d = c.dados()
    assert (d.forma, d.lado, d.tx, d.diametro) == ("U", "N", None, None)
    assert c.calcular() and c.resultado.entrada.pilar.forma == "U" and c.documento is not None
    assert len(c.croqui.pontos) == 8
    c.forma.setCurrentText("Em T")
    assert form.labelForField(c.esp_abas).text() == "Espessura da mesa"
    c.b.setValue(0.60)
    c.h.setValue(0.60)
    c.lado.setCurrentIndex(c.lado.findData("S"))
    assert c.calcular() and c.resultado.entrada.pilar.forma == "T"
    c.posicao.setCurrentIndex(c.posicao.findData("borda_superior"))
    assert c.croqui.livres == {"superior"}
    assert not c.calcular() and "face externa inteira" in c.erro.text()
    # o resultado anterior não fica na tela como se fosse destes dados
    assert c.resultado is None and c.documento is None and c.tabela.rowCount() == 0


def test_tela_croqui_mostra_o_erro_da_secao(qtbot):
    from estructo_ui.janelas.calculadora_puncao import CalculadoraPuncao
    c = CalculadoraPuncao()
    qtbot.addWidget(c)
    c.forma.setCurrentText("Em U")
    c.esp_alma.setValue(0.45)                                 # alma mais grossa que a altura do U (0,40)
    assert c.croqui.pontos == [] and "pilar em U" in c.croqui.aviso
