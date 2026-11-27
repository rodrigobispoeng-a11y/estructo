"""U.10b2i: lances dos pilares do modelo (retangulares, em L e em U) dimensionados com os `EsforcoPilar` da análise
(`estructo/pilares/dimensionamento.py`).

Oráculos independentes:
- seção: o contorno da L da calculadora, girado do giro do canto, coincide com o contorno do modelo
  (`geometria.solidos.poligono_abas`, outro código) levado ao centroide;
- giro dos esforços à mão: com θ = 90° (c = 0, s = 1), u = y e v = −x: Vx = 10 → (Vu, Vv) = (0, −10); My = 5 →
  (Mu, Mv) = (5, 0); e `para_eixos_da_secao(e, θ).no_nucleo(0) == e.no_nucleo(θ)` (contrato, teste de sinal do U.9a);
- pilar 20 × 50 girado de 90° com My global = M é o pilar 20 × 50 da calculadora com Mx = M (pelo giro acima), com o
  mesmo comprimento e os mesmos esforços: mesmo arranjo e mesma área.
"""
from __future__ import annotations

import math

import pytest

from estructo.modelo import Pavimento
from estructo.modelo import elementos as el
from estructo.pilares import dimensionamento as dm
from estructo.pilares.contrato import EsforcoPilar
from tests.test_portico_espacial import _pilar, _projeto


def _modelo(forma="Retangular", b=0.20, h=0.50, abas=None, canto="Canto 1", angulo=0.0):
    _proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    p = _pilar(ed, "P1", 0.0, 0.0, b, h, fund, fund, forma=forma, canto_abas=canto)
    if abas:
        for lc in p.lances:
            el.definir_abas(p, lc, abas)
    p.angulo = angulo
    return ed, p, ed.pavimentos[1]          # D-590: o lance (0–3 m) fica na planta a que chega, a Cobertura


def _esforcos(pid, planta, n=600.0, mx=0.0, my=0.0, vx=0.0, vy=0.0, comb="C1"):
    return [EsforcoPilar(pid, planta, est, cota, comb, "ELU", "Estructo", N=n, Vx=vx, Vy=vy, Mx=mx, My=my)
            for est, cota in (("base", 0.0), ("topo", 3.0))]


def _normalizar(pts):
    return sorted((round(x, 9) + 0.0, round(y, 9) + 0.0) for x, y in pts)


@pytest.mark.parametrize("canto", ["Canto 1", "Canto 2", "Canto 3", "Canto 4"])
def test_l_do_modelo_e_a_l_da_calculadora_girada(canto):
    from estructo.geometria.solidos import poligono_abas
    from estructo.pilares.secao_avulsa import DadosSecaoAvulsa, contorno_poligonal
    abas = [(0.90, 0.20), (0.60, 0.25)]
    _ed, p, fund = _modelo("Em L", abas=abas, canto=canto)
    forma, b, h, esp_x, esp_y, giro = dm.geometria_do_lance(p, p.lance(fund.id))
    assert forma == "L"
    (cont,), _ = contorno_poligonal(DadosSecaoAvulsa(forma="L", b=b, h=h, esp_x=esp_x, esp_y=esp_y))
    c, s = math.cos(math.radians(giro)), math.sin(math.radians(giro))
    girado = [(c * x - s * y, s * x + c * y) for x, y in cont]
    modelo, _, _ = poligono_abas("Em L", abas, canto)
    area = 0.90 * 0.20 + (0.60 - 0.20) * 0.25
    xc = (0.90 * 0.20 * 0.45 + 0.40 * 0.25 * 0.125) / area           # canto 1, à mão
    yc = (0.90 * 0.20 * 0.10 + 0.40 * 0.25 * 0.40) / area
    xc = 0.90 - xc if canto in ("Canto 2", "Canto 3") else xc        # os outros cantos espelham o canto 1
    yc = 0.60 - yc if canto in ("Canto 3", "Canto 4") else yc
    assert _normalizar(girado) == _normalizar([(x - xc, y - yc) for x, y in modelo])


def test_u_do_modelo_e_formas_recusadas():
    ed, p, fund = _modelo("Em U", abas=[(1.0, 0.20), (0.60, 0.15), (0.60, 0.15)])
    assert dm.geometria_do_lance(p, p.lance(fund.id)) == ("U", 1.0, 0.60, 0.15, 0.20, 0.0)
    assert dm.aba_da_direita(p, p.lance(fund.id)) == (0.15, 0.60)
    ed, p, fund = _modelo("Circular", b=0.40, h=0.40)
    assert dm.geometria_do_lance(p, p.lance(fund.id)) == ("circular", 0.40, 0.40, 0.0, 0.0, 0.0)
    p.forma = "Perfil"
    res = dm.dimensionar_pilares(ed, _esforcos(p.id, fund.id))
    assert isinstance(res[(p.id, fund.id)], dm.FormaNaoDimensionada)


def test_giro_dos_esforcos_a_mao():
    e = EsforcoPilar("P1", "L", "base", 0.0, "C1", N=100.0, Vx=10.0, Vy=0.0, Mx=0.0, My=5.0, T=2.0)
    g = dm.para_eixos_da_secao(e, 90.0)
    assert (g.N, g.Vx, g.Vy, g.Mx, g.My, g.T) == pytest.approx((100.0, 0.0, -10.0, 5.0, 0.0, 2.0), abs=1e-12)
    for theta in (0.0, 30.0, 90.0, 217.0):
        f = EsforcoPilar("P1", "L", "base", 0.0, "C1", N=50.0, Mx=3.0, My=-7.0)
        assert dm.para_eixos_da_secao(f, theta).no_nucleo(0.0) == pytest.approx(f.no_nucleo(theta), abs=1e-12)


def test_pilar_girado_e_a_calculadora_com_o_momento_trocado():
    from estructo.pilares.calculadora import DadosPilar, calcular
    ed, p, fund = _modelo(angulo=math.radians(90.0))
    p.cobrimento = 0.03
    res = dm.dimensionar_pilares(ed, _esforcos(p.id, fund.id, n=800.0, my=60.0, vx=20.0))
    r = res[(p.id, fund.id)]
    esperado = calcular(DadosPilar(b=0.20, h=0.50, comprimento=3.0, le_x=3.0, le_y=3.0, fck=30.0, cobrimento=0.03,
                                   estribo_mm=None, n=800.0, mx_topo=60.0, mx_base=60.0, vy=-20.0))
    assert r.escolha.arranjo == esperado.escolha.arranjo
    assert r.escolha.arranjo.area == pytest.approx(esperado.escolha.arranjo.area)
    assert r.cortante_y.vsd == pytest.approx(esperado.cortante_y.vsd)
    assert r.ok == esperado.ok


@pytest.mark.lento
def test_pilar_em_l_do_modelo_com_duas_combinacoes_e_avisos():
    """L canto 3 (giro de 180°) com duas combinações; o resultado sai pela calculadora com os esforços girados, e a
    Central recebe as linhas pelo `avisos_de_pilares` com a chave (pilar, lance)."""
    from estructo.pilares.avisos import avisos_de_pilares
    from estructo.pilares.calculadora import DadosPilar, dimensionar_lance
    from estructo.pilares.calculadora import lance_e_esforcos as secao_da_calculadora
    from estructo.pilares.contrato import LancePilar
    ed, p, fund = _modelo("Em L", abas=[(0.80, 0.20), (0.60, 0.20)], canto="Canto 3")
    p.cobrimento = 0.03
    es = _esforcos(p.id, fund.id, n=900.0, mx=30.0, comb="C1") + _esforcos(p.id, fund.id, n=700.0, my=-25.0, vx=15.0, comb="C2")
    res = dm.dimensionar_pilares(ed, es)
    r = res[(p.id, fund.id)]
    # à mão: 180° troca o sinal de x e de y nas componentes (c = −1, s = 0)
    girados = [EsforcoPilar("P1", fund.id, e.estacao, e.cota, e.combinacao, "ELU", "Estructo", N=e.N, Vx=-e.Vx,
                            Vy=-e.Vy, Mx=-e.Mx, My=-e.My) for e in es]
    d = DadosPilar(b=0.80, h=0.60, forma="L", esp_x=0.20, esp_y=0.20, comprimento=3.0, le_x=3.0, le_y=3.0,
                   fck=30.0, cobrimento=0.03, estribo_mm=None)
    lance = LancePilar(fund.id, 3.0, 0.0, 3.0, 3.0, secao_da_calculadora(d)[0].secao)
    esperado = dimensionar_lance(d, lance, girados)
    assert r.escolha.arranjo == esperado.escolha.arranjo
    assert {v.secao.combinacao for v in r.escolha.resultado.verificadas} == {"C1", "C2"}
    linhas = avisos_de_pilares(None, ed, {**res, (p.id, fund.id + "#2"): ValueError("teste")})
    assert any("P1 (Cobertura #2): lance não dimensionado (teste)" in a.mensagem for a in linhas)   # D-590: a planta do lance


def test_esforcos_da_analise_entram_pela_chave_do_lance():
    """Pórtico de um pilar 20 × 50 (peso próprio × 1,4): os `EsforcoPilar` do `esforcos_de_pilares` têm o lance como a
    planta do lance do modelo e saem dimensionados (N = 1,4·25·0,10·3,0 = 10,5 kN na base: armadura mínima)."""
    from estructo.analitico import cargas, portico
    from estructo.analitico import combinacoes as cbn
    from estructo.analitico.solver import snapshot as ss
    from estructo.pilares.calculadora import ResultadoPilar
    proj, ed2 = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund = ed2.pavimentos[0]
    p = _pilar(ed2, "P1", 0.0, 0.0, 0.20, 0.50, fund, fund)
    fund = ed2.pavimentos[1]                # D-590: o lance fica na planta a que chega (Cobertura)
    snap = cargas.carregar_portico(proj, ed2, portico.gerar(proj, ed2))
    rs = {"PP": ss.resolver_snapshot(snap, "PP")}
    es = cbn.esforcos_de_pilares(snap, rs, [cbn.CombinacaoAnalise("ELU1", "ELU", (("PP", 1.4),))])
    assert {(e.pilar, e.lance) for e in es} == {(p.id, fund.id)}
    base = next(e for e in es if e.estacao == "base")
    assert base.N == pytest.approx(1.4 * 25.0 * 0.10 * 3.0, rel=1e-6)
    r = dm.dimensionar_pilares(ed2, es)[(p.id, fund.id)]
    assert isinstance(r, ResultadoPilar) and r.ok


def test_ocorrencia_do_tipo_com_excecao_usa_a_secao_dela():
    """Pavimento tipo com 2 repetições e o lance de cima do pilar (6–9 m) com 40 × 80 (exceção). À mão, peso próprio
    × 1,4 na base de cada lance (só o próprio lance e os de cima): 6–9 m = 1,4·25·0,32·3 = 33,6 kN; esse lance sai
    dimensionado com a seção 40 × 80 (menor dimensão 0,40 m, Ac = 0,32 m²) e o de 3–6 m com 20 × 50. D-590: os lances
    ficam na ocorrência a que chegam (3–6 m no Tipo#2, 6–9 m na Cobertura)."""
    from estructo.analitico import cargas, portico
    from estructo.analitico import combinacoes as cbn
    from estructo.analitico.solver import snapshot as ss
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Tipo", 3.0, 3.0, "Tipo"),
                         Pavimento("Cobertura", 9.0, 3.0, "Cobertura")])
    ed.pavimentos[1].repeticoes = 2
    fund, tipo, cob = ed.pavimentos
    p = _pilar(ed, "P1", 0.0, 0.0, 0.20, 0.50, fund, tipo)
    # D-590: cada lance fica na ocorrência a que chega: 0–3 m no Tipo#1, 3–6 m no Tipo#2 e 6–9 m na Cobertura
    p.excecoes = {f"{cob.id}#1": {"b": 0.40, "h": 0.80}}
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    rs = {"PP": ss.resolver_snapshot(snap, "PP")}
    es = cbn.esforcos_de_pilares(snap, rs, [cbn.CombinacaoAnalise("ELU1", "ELU", (("PP", 1.4),))])
    base2 = next(e for e in es if e.lance == cob.id and e.estacao == "base")
    assert base2.N == pytest.approx(1.4 * 25.0 * 0.32 * 3.0, rel=1e-6)
    res = dm.dimensionar_pilares(ed, es)
    r1, r2 = res[(p.id, f"{tipo.id}#2")], res[(p.id, cob.id)]
    assert r2.dimensoes.b_min == pytest.approx(0.40)
    assert r2.taxa == pytest.approx(r2.escolha.arranjo.area / 0.32)
    assert r1.dimensoes.b_min == pytest.approx(0.20) and r1.taxa == pytest.approx(r1.escolha.arranjo.area / 0.10)


def test_u_do_modelo_e_a_u_da_calculadora():
    from estructo.geometria.solidos import poligono_abas
    from estructo.pilares.secao_avulsa import DadosSecaoAvulsa, contorno_poligonal
    abas = [(1.0, 0.20), (0.60, 0.15), (0.60, 0.15)]
    _ed, p, fund = _modelo("Em U", abas=abas)
    forma, b, h, esp_x, esp_y, giro = dm.geometria_do_lance(p, p.lance(fund.id))
    (cont,), _ = contorno_poligonal(DadosSecaoAvulsa(forma=forma, b=b, h=h, esp_x=esp_x, esp_y=esp_y))
    modelo, _, _ = poligono_abas("Em U", abas)
    a_alma, a_aba = 1.0 * 0.20, 0.15 * 0.40                         # à mão: alma inteira e abas acima dela
    yc = (a_alma * 0.10 + 2 * a_aba * 0.40) / (a_alma + 2 * a_aba)
    assert giro == 0.0
    assert _normalizar(cont) == _normalizar([(x - 0.5, y - yc) for x, y in modelo])


def test_processar_pilares_leva_os_resultados_a_central():
    """U.10b2j: pórtico de dois pilares (peso próprio × 1,4): P1 20 × 50 dimensionado (sem linha na Central) e P2
    12 × 30, abaixo do mínimo da 13.2.3 (menor dimensão 12 < 14 cm): PIL-01 na Central, pela `montar_central`."""
    from estructo import avisos as av
    from estructo.analitico import cargas, portico
    from estructo.analitico import combinacoes as cbn
    from estructo.analitico.solver import snapshot as ss
    from estructo.pilares.calculadora import ResultadoPilar
    from estructo.pilares.dimensoes import DimensaoInsuficiente
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    p1 = _pilar(ed, "P1", 0.0, 0.0, 0.20, 0.50, fund, fund)
    p2 = _pilar(ed, "P2", 5.0, 0.0, 0.12, 0.30, fund, fund)
    fund = ed.pavimentos[1]                 # D-590: o lance fica na planta a que chega (Cobertura)
    snap = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    rs = {"PP": ss.resolver_snapshot(snap, "PP")}
    combs = [cbn.CombinacaoAnalise("ELU1", "ELU", (("PP", 1.4),)),
             cbn.CombinacaoAnalise("CQP", "quase permanente", (("PP", 1.0),))]
    res = dm.processar_pilares(proj, ed, snap, rs, combs)
    assert set(res) == {(p1.id, fund.id), (p2.id, fund.id)}
    assert isinstance(res[(p1.id, fund.id)], ResultadoPilar) and res[(p1.id, fund.id)].ok
    assert isinstance(res[(p2.id, fund.id)], DimensaoInsuficiente)
    central = av.montar_central(proj, ed, {av.PILARES: res})
    linhas = central.por_origem[av.PILARES]
    assert [(a.codigo, a.elemento_id) for a in linhas] == [("PIL-01", p2.id)]


def test_u_de_abas_diferentes_contorno_e_cortante_a_mao():
    """U.10b2k: U com alma 1,00 × 0,20, aba da esquerda 0,60 × 0,15 e da direita 0,50 × 0,25 (comprimentos com a alma).
    À mão (retângulos, Steiner): alma A1 = 0,20 em (0,50; 0,10); aba esquerda acima da alma 0,15 × 0,40, A2 = 0,06 em
    (0,075; 0,40); direita 0,25 × 0,30, A3 = 0,075 em (0,875; 0,35); A = 0,335; xc = 0,170125/0,335 = 0,507836;
    yc = 0,07025/0,335 = 0,209701. Ix e Iy pelo centroide com bh³/12 + A·d²; W/Ac em y = Ix/(ymáx·A), ymáx =
    0,60 − yc; em x = Iy/(xmáx·A), xmáx = máx(xc; 1 − xc). Cortante Vy pelas duas abas: bw = 0,15 + 0,25 = 0,40, altura
    da aba menor 0,50 (D-303, item 9); retângulos da torção (1,0; 0,2), (0,15; 0,40), (0,25; 0,30)."""
    from estructo.geometria.solidos import poligono_abas
    from estructo.pilares.secao_avulsa import DadosSecaoAvulsa, contorno_poligonal
    from estructo.pilares.transversal_poligonal import geometria_transversal
    abas = [(1.0, 0.20), (0.60, 0.15), (0.50, 0.25)]
    _ed, p, fund = _modelo("Em U", abas=abas)
    forma, b, h, esp_x, esp_y, giro = dm.geometria_do_lance(p, p.lance(fund.id))
    esp_x2, h2 = dm.aba_da_direita(p, p.lance(fund.id))
    assert (forma, b, h, esp_x, esp_y, esp_x2, h2, giro) == ("U", 1.0, 0.60, 0.15, 0.20, 0.25, 0.50, 0.0)
    (cont,), _ = contorno_poligonal(DadosSecaoAvulsa(forma="U", b=b, h=h, esp_x=esp_x, esp_y=esp_y, esp_x2=esp_x2,
                                                     h2=h2))
    xc, yc = 0.170125 / 0.335, 0.07025 / 0.335
    assert (xc, yc) == pytest.approx((0.507836, 0.209701), abs=1e-6)
    modelo, _, _ = poligono_abas("Em U", abas)
    assert _normalizar(cont) == _normalizar([(x - xc, y - yc) for x, y in modelo])
    partes = [(1.0, 0.20, 0.50, 0.10), (0.15, 0.40, 0.075, 0.40), (0.25, 0.30, 0.875, 0.35)]
    ix = sum(bb * hh ** 3 / 12 + bb * hh * (cy - yc) ** 2 for bb, hh, _cx, cy in partes)
    iy = sum(hh * bb ** 3 / 12 + bb * hh * (cx - xc) ** 2 for bb, hh, cx, _cy in partes)
    geo = geometria_transversal("U", b, h, esp_x, esp_y, esp_x2, h2)
    assert geo.bw_y == pytest.approx(0.40) and geo.altura_y == pytest.approx(0.50) and geo.bw_x == pytest.approx(0.20)
    assert [v for r in geo.retangulos for v in r] == pytest.approx([1.0, 0.20, 0.15, 0.40, 0.25, 0.30])
    assert geo.w_ac_y == pytest.approx(ix / ((0.60 - yc) * 0.335), rel=1e-9)
    assert geo.w_ac_x == pytest.approx(iy / (max(xc, 1.0 - xc) * 0.335), rel=1e-9)
    assert geo.caixas[2] == pytest.approx((0.75 - xc, -yc, 1.0 - xc, 0.50 - yc))
    assert geo.menor == pytest.approx(0.15)


@pytest.mark.lento
def test_u_de_abas_diferentes_dimensionada_no_modelo():
    """A U de abas diferentes sai dimensionada (antes recusada). Menor espessura 15 cm < 19 cm: γn = 1,95 − 0,05·15 =
    1,20 (13.2.3, Tabela 13.1), então VSd = 1,20·30 = 36 kN."""
    from estructo.pilares.calculadora import ResultadoPilar
    _ed, p, fund = _modelo("Em U", abas=[(1.0, 0.20), (0.60, 0.15), (0.50, 0.25)])
    p.cobrimento = 0.03
    r = dm.dimensionar_pilares(_ed, _esforcos(p.id, fund.id, n=1500.0, mx=40.0, vy=30.0))[(p.id, fund.id)]
    assert isinstance(r, ResultadoPilar)
    assert r.dimensoes.gama_n == pytest.approx(1.20)
    assert r.cortante_y.vsd == pytest.approx(1.20 * 30.0) and r.transversal.combinacoes[0].cortante_y.vrd2 > 0.0


def test_catalogo_circular_a_mao():
    """U.10b2l: D = 40 cm, c = 3 cm, φt = 5 mm, φ = 10 mm: raio das barras r = 0,20 − 0,03 − 0,005 − 0,005 = 0,16 m.
    18.4.2.2: n ≥ 6; corda 2r·sen(π/n) ≤ mín(2·D; 400 mm) (com n = 6 já é 160 mm); livre = corda − φ ≥ máx(20; 10;
    1,2·19 = 22,8) mm → sen(π/n) ≥ 32,8/320 → n ≤ 30. Então φ 10 vai de 6 a 30 barras."""
    from estructo.pilares.arranjo_poligonal import catalogo_circular
    cat = catalogo_circular(0.40, bitolas=(10.0,), cobrimento=0.03, estribo_mm=5.0)
    assert [a.n for a in cat] == list(range(6, 31))
    b = cat[0].barras(None, cobrimento=0.03, estribo_mm=5.0)
    assert [round(math.hypot(x.x, x.y), 12) for x in b] == [0.16] * 6 and (b[0].x, b[0].y) == pytest.approx((0.16, 0.0))


def test_pilar_circular_do_modelo_a_mao():
    """U.10b2l: pilar circular D = 40 cm do modelo, N = 1500 kN e M = 40 kN·m nos extremos, Vx = 20 kN.
    - D ≥ 19 cm: γn = 1 (13.2.3). Ac do polígono inscrito de 48 lados = 24·0,2²·sen(7,5°) = 0,125305 m².
    - As,mín (17.3.5.3.1) = máx(0,15·1500/434,78; 0,004·0,125305) = máx(5,175; 5,012) cm² = 5,175 cm²; φ ≥ 10 mm
      (18.4.2.1): 6 φ 10 = 4,71 cm² não passa e 7 φ 10 = 5,50 cm² é o arranjo mais leve que passa (o mais leve
      com φ 12,5 é 6 φ 12,5 = 7,36 cm²).
    - Cortante no quadrado inscrito (D-305): a = 0,40/√2 = 0,28284 m; d = a − (0,03 + 0,005 + 0,005) = 0,24284 m;
      VRd2 = 0,27·(1 − 30/250)·(30 000/1,4)·a·d = 349,71 kN (17.4.2.2)."""
    from estructo.pilares.calculadora import ResultadoPilar
    _ed, p, fund = _modelo("Circular", b=0.40, h=0.40)
    p.cobrimento = 0.03
    es = _esforcos(p.id, fund.id, n=1500.0, mx=40.0, vx=20.0)
    r = dm.dimensionar_pilares(_ed, es)[(p.id, fund.id)]
    assert isinstance(r, ResultadoPilar) and r.ok
    assert r.dimensoes.gama_n == 1.0
    assert (r.escolha.arranjo.n, r.escolha.arranjo.bitola_mm) == (7, 10.0)
    assert r.escolha.secao.area == pytest.approx(24 * 0.04 * math.sin(math.radians(7.5)), rel=1e-12)
    assert any(arr.n == 6 and arr.bitola_mm == 10.0 and "17.3.5.3.1" in motivo for arr, motivo in r.escolha.recusados)
    assert r.cortante_x.vrd2 == pytest.approx(349.71, abs=0.01) and r.cortante_x.vsd == pytest.approx(20.0)
