"""Q.5h6: montagem dos ensaios de blocos no CSFM (`csfm_ensaios`).

Oráculos (cálculo à mão, sem o código):
- materiais médios: γc = γs = αcc = 1 → fcd = ηfc·fc; com fc = 25 MPa, ηfc = (30/25)^(1/3) > 1 → 1 (eq. 3.1 do
  CSFM), fcd = 25 MPa; fct = 0,3·25^(2/3) = 2,5649 MPa (NBR 6118:2023, 8.2.5); fyd = fy = 500 MPa.
- estaca quadrada de 20 cm: D = 2·0,20/√π = 0,22568 m (círculo de mesma área, D-251).
- Blévot (só o tirante): 2 estacas, e = 1,20 m, pilar 30 × 30, d = 0,80 − 0,0625 = 0,7375 m, As = 4 cm², fy = 500:
  Rs = 4·50 = 200 kN; N = Rs·8·d/(2e − ap) = 200·8·0,7375/(2,40 − 0,30) = 1 180/2,10 = 561,90 kN.
  4 estacas, mesmo e, pilar e d, As = 4 cm² na direção (2 cm² em cada lado): Rs = 100 kN por lado,
  N = Rs·16·d/(2e − ap) = 100·16·0,7375/2,10 = 561,90 kN.
- faixa da análise limite (Nielsen e Hoang, *Limit Analysis and Concrete Plasticity*, 3ª ed., 2011, cap. 1 e 5) com os
  valores médios, o mesmo bloco do test_blocos_csfm_bloco (2,00 × 0,70 × 0,80 m, Ø40 a ±0,60 m):
  estimativa inferior (treliça de Blévot, banzo em fc = 25 MPa): T = 200 kN; x = 200/(0,70·25 000) = 0,011429 m;
  z = 0,7375 − 0,005714 = 0,731786 m; a = 0,60 − 0,30/4 = 0,525 m; P = 2·200·0,731786/0,525 = 557,55 kN;
  superior (tirante em fu = 540 MPa, braço d, biela até a borda interna da estaca, a ≥ 0,25 m):
  T = 4·54 = 216 kN; P = 2·216·0,7375/0,25 = 1 274,4 kN.
"""
from __future__ import annotations

import math
from pathlib import Path

import pytest

from estructo.fundacoes.blocos import csfm_bloco as cb
from estructo.fundacoes.blocos import csfm_ensaios as ce


def _ensaio(**kw):
    base = dict(id="T1", fonte="sintético", n_estacas=2, L=2.0, B=0.7, H=0.8, e=1.2, D=0.4, ax=0.3, ay=0.3,
                As=4e-4, d_linha=0.0625, fc=25.0, fy=500.0, Pu=900.0, fu=540.0, cobrimento=0.05)
    base.update(kw)
    return ce.Ensaio(**base)


def test_materiais_medios_sem_coeficientes():
    c, a = ce.concreto_medio(_ensaio()), ce.aco_medio(_ensaio())
    assert c.fcd == pytest.approx(25.0)
    assert c.fct == pytest.approx(2.5649, abs=1e-4)
    assert a.fyd == pytest.approx(500.0) and a.ftd == pytest.approx(540.0)
    c2 = ce.concreto_medio(_ensaio(fct=3.1, Ec=28000.0))
    assert c2.fct == 3.1 and c2.E == 28000.0
    assert ce.aco_medio(_ensaio(fu=None)).ftd == pytest.approx(540.0)


def test_estaca_quadrada_pelo_circulo_de_mesma_area():
    assert ce.diametro(_ensaio(D=0.20, estaca_quadrada=True)) == pytest.approx(0.22568, abs=1e-5)
    b = ce.bloco(_ensaio(n_estacas=4, L=2.0, B=2.0))
    assert sorted((e.x, e.y) for e in b.estacas) == [(-0.6, -0.6), (-0.6, 0.6), (0.6, -0.6), (0.6, 0.6)]


def test_blevot_so_tirante():
    assert ce.pu_blevot_tirante(_ensaio()) == pytest.approx(561.90, abs=0.01)
    assert ce.pu_blevot_tirante(_ensaio(n_estacas=4, B=2.0)) == pytest.approx(561.90, abs=0.01)


def test_fora_do_dominio():
    with pytest.raises(cb.ForaDoDominioCSFM):
        ce.bloco(_ensaio(n_estacas=5))
    with pytest.raises(cb.ForaDoDominioCSFM):
        ce.pu_blevot_tirante(_ensaio(n_estacas=5))


def test_previsao_2d_na_faixa_da_analise_limite():
    T = 4.0 * 50.0
    x = T / (0.70 * 25000.0)
    inferior = 2 * T * (0.7375 - x / 2) / 0.525
    superior = 2 * (4.0 * 54.0) * 0.7375 / 0.25
    assert inferior == pytest.approx(557.55, abs=0.01)
    assert superior == pytest.approx(1274.4, abs=0.1)
    p = ce.prever(_ensaio(), 0.08, "2D")
    assert inferior < p.Pu_csfm < superior
    assert p.passou_do_pico                                             # colapso, não fim de convergência
    assert max(p.resultado.sigma_barras) >= 500.0 * 0.99                # o tirante escoa (fy medido)
    assert p.razao_csfm == pytest.approx(900.0 / p.Pu_csfm)
    # com os coeficientes de projeto a carga é menor (a mesma malha)
    assert cb.carga_ultima(cb.secao(ce.bloco(_ensaio()), 0.0625), 4e-4, 25.0, 500.0, 0.08).Pu < p.Pu_csfm


def test_ler_tabela(tmp_path):
    f = tmp_path / "ensaios.csv"
    f.write_text(
        "# comentário\n"
        "id;fonte;n_estacas;L_cm;B_cm;H_cm;e_cm;D_cm;ax_cm;ay_cm;As_cm2;d_linha_cm;phi_mm;fc_MPa;fy_MPa;fu_MPa;"
        "fct_MPa;Ec_GPa;Pu_kN;estaca_quadrada;ruptura\n"
        "B1;Autor 2000, tab. 1;2;200;70;80;120;20;30;30;4,0;6,25;12,5;25,0;500;;;28;900;1;biela\n",
        encoding="utf-8")
    (en,) = ce.ler_tabela(f)
    assert (en.L, en.B, en.H, en.e) == pytest.approx((2.0, 0.7, 0.8, 1.2))
    assert en.As == pytest.approx(4e-4) and en.d_linha == pytest.approx(0.0625) and en.phi == pytest.approx(0.0125)
    assert en.fu is None and en.fct is None and en.Ec == pytest.approx(28000.0)
    assert en.estaca_quadrada and en.ruptura == "biela" and math.isclose(ce.diametro(en), 0.22568, abs_tol=1e-5)


@pytest.mark.lento
def test_queda_da_fissuracao_nao_e_o_pico():
    """≈ 35 s. Bloco de 4 estacas com pouca armadura (2 cm² por fila): o primeiro passo elástico dá uma reação que a fissuração
    derruba para menos de 85 % por vários passos, e depois a carga volta a subir até o tirante escoar. A carga última é a
    do colapso pelo tirante, não a do primeiro passo. Faixa (valores médios, mesmo raciocínio do
    test_blocos_csfm_3d.test_bloco_de_4_estacas_na_faixa_da_analise_limite): T = 2·50 = 100 kN por fila,
    x = 2·100/(0,40·25 000) = 0,02 m, z = 0,7375 − 0,01 = 0,7275 m, estimativa inferior P = 4·100·0,7275/0,5 = 582,0 kN;
    superior P/2·0,22275 ≤ 2·(2·54)·0,7375 → P ≤ 1 430,3 kN."""
    T = 2 * 50.0
    x = 2 * T / (0.40 * 25000.0)
    inferior = 4 * T * (0.7375 - x / 2) / 0.5
    superior = 2 * 2 * (2 * 54.0) * 0.7375 / (0.6 - 0.4 * math.sqrt(math.pi) / 4 - 0.2)
    assert inferior == pytest.approx(582.0, abs=0.05)
    assert superior == pytest.approx(1430.3, abs=0.1)
    p = ce.prever(_ensaio(n_estacas=4, B=2.0, ax=0.4, ay=0.4), 0.2, "3D")
    assert p.resultado.curva[1][1] < 0.85 * p.resultado.curva[0][1]     # a queda da fissuração existe neste caso
    assert max(p.resultado.sigma_barras) >= 500.0 * 0.99                # no pico o tirante escoa
    assert inferior < p.Pu_csfm < superior


TABELA_DELALIBERA = Path(__file__).resolve().parents[1] / "docs" / "blocos" / "ensaios" / "delalibera-2006.csv"


def test_tabela_delalibera_confere_com_a_tese():
    """Dados de ensaio (oráculo independente: Delalibera 2006, tese EESC-USP, tab. 4.1, 4.3, 5.1, 5.16 a 5.28, 5.40, 5.42 e 5.44).
    Conferência à mão de uma linha: B35P25E25e0, 5 Ø20 com Ø efetivo 20,88 mm → 5·π·2,088²/4 = 17,12 cm²;
    fct = 0,9·3,2 = 2,88 MPa; Ec = (0,8 + 0,2·40,6/80)·30 203 = 0,9015·30 203 = 27 228 MPa; d' = 35 − 25 = 10 cm."""
    ens = {e.id: e for e in ce.ler_tabela(TABELA_DELALIBERA)}
    assert len(ens) == 10
    e = ens["B35P25E25e0"]
    assert e.As == pytest.approx(17.12e-4, abs=0.01e-4)
    assert e.fct == pytest.approx(2.88) and e.Ec == pytest.approx(27230.0, abs=10.0)
    assert (e.L, e.B, e.H, e.e, e.D, e.d_linha) == pytest.approx((1.175, 0.25, 0.35, 0.625, 0.25, 0.10))
    assert e.Pu == pytest.approx(1820.84) and e.estaca_quadrada
    assert ens["B45P50E25e0"].ax == pytest.approx(0.50) and ens["B45P50E25e0"].Pu == pytest.approx(4174.94)


@pytest.mark.lento
def test_csfm_2d_contra_os_ensaios_de_delalibera():
    """≈ 20 s. Os 10 blocos de 2 estacas sem excentricidade de Delalibera (2006), todos rompidos pela biela: o CSFM 2D
    (malha H/10, materiais medidos) tem de ficar do lado da segurança em cada um, Pu,ensaio/Pu,CSFM ≥ 0,95 (critério
    desta conferência, D-712). Medido em 30/11/2026: razões de 1,00 a 1,82, média 1,35, CV 0,19."""
    razoes = []
    for en in ce.ler_tabela(TABELA_DELALIBERA):
        p = ce.prever(en, min(max(en.H / 10, 0.04), 0.10), "2D")
        assert max(p.resultado.sigma_barras) < en.fy                       # o tirante não escoa (tese, cap. 5)
        razoes.append(p.razao_csfm)
    assert min(razoes) >= 0.95


@pytest.mark.lento
def test_bloco_plano_de_delalibera_igual_no_2d_e_no_3d():
    """≈ 2 min. O B35P25E25e0 é plano (largura do bloco = estaca = pilar = 25 cm): sem Poisson, o 3D tem de dar a carga
    do 2D (mesma malha de 0,05 m) a 5 %. Com o tirante numa linha só no eixo da fila o 3D dava 1 042 kN contra 1 579 do
    2D (D-711); com o tirante espalhado na largura da estaca, 1 585 kN."""
    en = next(e for e in ce.ler_tabela(TABELA_DELALIBERA) if e.id == "B35P25E25e0")
    p2, p3 = ce.prever(en, 0.05, "2D"), ce.prever(en, 0.05, "3D")
    assert p3.Pu_csfm == pytest.approx(p2.Pu_csfm, rel=0.05)


TABELA_MIGUEL = Path(__file__).resolve().parents[1] / "docs" / "blocos" / "ensaios" / "miguel-2000.csv"


def test_tabela_miguel_confere_com_a_tese():
    """Dados de ensaio (Miguel 2000, tese EESC-USP: tab. 4.3, 4.5 e 5.1, item 4.2.1, fig. 4.1 e 4.2). Conferência à
    mão: B30A1, 3 Ø12,5 por lado com As,ef 1,2608 cm² por barra → 3,7824 cm²; fct = 0,9·2,7 = 2,43 MPa;
    Ec = (0,8 + 0,2·31,0/80)·34 921 = 0,8775·34 921 = 30 643 MPa; d' = 60 − 50 = 10 cm. Blévot só pelo tirante
    (IBRACON v. 2, 14.4.4): N = 3·√3·Rs·d/(e·√3/3 − 0,3·ap), Rs = 3,7824·59,1 = 223,54 kN, e·√3/3 = 0,55426 m,
    0,3·ap = 0,105 m → N = 5,19615·223,54·0,50/0,44926 = 1 292,7 kN."""
    ens = {e.id: e for e in ce.ler_tabela(TABELA_MIGUEL)}
    assert len(ens) == 9
    e = ens["B30A1"]
    assert e.n_estacas == 3 and e.As == pytest.approx(3.7824e-4) and e.d_linha == pytest.approx(0.10)
    assert e.fct == pytest.approx(2.43) and e.Ec == pytest.approx(30640.0, abs=10.0)
    assert (e.e, e.D, e.H, e.borda, e.Pu) == pytest.approx((0.96, 0.30, 0.60, 0.30, 1909.0))
    assert ens["B20A1/1"].borda == pytest.approx(0.31) and ens["B30A2"].Pu == pytest.approx(2674.0)
    assert ce.pu_blevot_tirante(e) == pytest.approx(1292.7, abs=0.1)


def test_contorno_de_3_estacas_de_cantos_cortados():
    """Hexágono de Miguel (2000, fig. 4.1): lados a c dos centros das estacas e cantos cortados normais à direção do
    centro, também a c. Com e = 0,96 m e c = 0,30 m: lados a e/(2√3) + c = 0,27713 + 0,30 = 0,57713 m do centro e cortes
    a e/√3 + c = 0,55426 + 0,30 = 0,85426 m (o canto de cima fica em y = 0,85426)."""
    cont = ce.contorno_3_estacas(0.96, 0.30)
    assert len(cont) == 6
    assert max(p[1] for p in cont) == pytest.approx(0.85426, abs=1e-5)
    assert min(p[1] for p in cont) == pytest.approx(-0.57713, abs=1e-5)
