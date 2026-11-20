"""U.10b2d — seções do lance com a 2ª ordem pelo método geral (qualquer seção) e busca do arranjo na L.

Oráculos:
- barra biapoiada elástica com momentos iguais nos extremos (Timoshenko e Gere, Theory of Elastic Stability, 2ª ed.,
  1961, §1.11, eq. 1-62): M,máx = M0·sec(u), u = (π/2)·√(N/Ncr), Ncr = π²·EI/ℓ²;
- M1d,mín = Nd·(0,015 + 0,03·h) (11.3.3.4.3);
- busca na L governada pelo As,mín (17.3.5.3.1) e pelo catálogo, contados à mão.
"""
import math

import pytest

from estructo.concreto.secao import Concreto, SecaoConcreto
from estructo.pilares.contrato import EsforcoPilar, LancePilar
from estructo.pilares.lance_metodo_geral import (
    analisar_lance_metodo_geral,
    esbeltez_minima,
)
from estructo.pilares.metodo_geral_obliquo import LeiElastica2D
from estructo.pilares.pilar_padrao import ForaDoDominio
from estructo.pilares.secoes_lance import ENVOLTORIA_MINIMA, INTERMEDIARIA, TOPO


def esf(comb, n, mx_t, my_t, mx_b, my_b, cota_topo=4.0):
    # rotação 0: Mx do núcleo = −Mx global
    return [EsforcoPilar("P1", "L1", "topo", cota_topo, comb, N=n, Mx=-mx_t, My=my_t),
            EsforcoPilar("P1", "L1", "base", 0.0, comb, N=n, Mx=-mx_b, My=my_b)]


def test_barra_elastica_com_momentos_iguais_e_minimo():
    """Retângulo 20 × 50 (h = 0,50 em y, 0,20 em x), ℓe = 4 m, N = 500 kN, EIx = 20 000 e EIy = 8 000 kN·m².
    Mx = 40 kN·m nos dois extremos: Ncr,x = π²·20 000/16 = 12 337 kN, u = (π/2)·√(500/12 337) = 0,3162,
    sec u = 1,0522 → Mx,máx = 42,09 kN·m. My = 0 < M1d,mín,y = 500·(0,015 + 0,03·0,20) = 10,5 kN·m → extremos a
    10,5: Ncr,y = π²·8 000/16 = 4 934,8 kN, u = 0,5000, sec u = 1,1395 → My,máx = 11,96 kN·m (mesmo nó, no meio).
    Envoltória mínima: M1d,mín,x = 500·(0,015 + 0,03·0,50) = 15 → 15·1,0522 = 15,78; Md,mín,yy = 11,96."""
    la = LancePilar("L1", 4.0, 0.0, 4.0, 4.0, SecaoConcreto.retangular(Concreto(30), 0.20, 0.50))
    ss, _ = analisar_lance_metodo_geral(la, esf("C1", 500.0, 40.0, 0.0, 40.0, 0.0), 0.0, verificar=False,
                                        n_elementos=32, lei=lambda n: LeiElastica2D(20_000.0, 8_000.0))
    topo = next(s for s in ss if s.estacao == TOPO)
    assert (topo.n, topo.mx, topo.my) == (500.0, 40.0, 0.0)              # 1ª ordem real no extremo
    meio = max((s for s in ss if s.estacao == INTERMEDIARIA), key=lambda s: math.hypot(s.mx, s.my))
    sec_ux = 1.0 / math.cos(math.pi / 2 * math.sqrt(500.0 / (math.pi ** 2 * 20_000.0 / 16.0)))
    sec_uy = 1.0 / math.cos(math.pi / 2 * math.sqrt(500.0 / (math.pi ** 2 * 8_000.0 / 16.0)))
    assert (sec_ux, sec_uy) == pytest.approx((1.0522, 1.1395), abs=1e-4)
    assert meio.mx == pytest.approx(40.0 * sec_ux, rel=2e-3) and meio.my == pytest.approx(10.5 * sec_uy, rel=2e-3)
    env = [s for s in ss if s.estacao == ENVOLTORIA_MINIMA]
    assert max(s.mx for s in env) == pytest.approx(15.0 * sec_ux, rel=2e-3)
    assert max(s.my for s in env) == pytest.approx(10.5 * sec_uy, rel=2e-3)
    # estados isolados completos (±), sem componente cruzada na lei desacoplada
    assert any(s.mx == pytest.approx(-15.0 * sec_ux, rel=2e-3) and s.my == 0.0 for s in env)


def test_recusas_carga_no_lance_e_fluencia():
    """λ = ℓe/i,mín: 20 × 50 com ℓe = 6 m → i = 0,20/√12 = 0,0577 m, λ = 103,9 > 90 sem fluência: recusa (15.8.4).
    Momento no vão fora da reta dos extremos (carga no lance): fora do método geral do lance, recusa."""
    s = SecaoConcreto.retangular(Concreto(30), 0.20, 0.50)
    assert esbeltez_minima(s, 6.0) == pytest.approx(6.0 * math.sqrt(12) / 0.20)
    with pytest.raises(ForaDoDominio, match="15.8.4"):
        analisar_lance_metodo_geral(LancePilar("L1", 6.0, 0.0, 6.0, 6.0, s), esf("C1", 500.0, 0, 0, 0, 0, 6.0), 0.0)
    e = esf("C1", 500.0, 10.0, 0.0, 10.0, 0.0) + [EsforcoPilar("P1", "L1", "intermediaria", 2.0, "C1", N=500.0,
                                                               Mx=-30.0)]
    with pytest.raises(ForaDoDominio, match="carga no lance"):
        analisar_lance_metodo_geral(LancePilar("L1", 4.0, 0.0, 3.0, 3.0, s), e, 0.0)
    # revisão: balanço (ℓe = 2ℓ) recusado; com fluência, λ > 140 recusado e λ > 200 com Nd ≥ 0,10·fcd·Ac excessiva
    # (20 × 50, ℓe = 9 m: λ = 155,9; ℓe = 12 m: λ = 207,8; 0,10·fcd·Ac = 0,10·21 429·0,10 = 214 kN < 500)
    from estructo.pilares.secoes_lance import EsbeltezExcessiva
    with pytest.raises(ForaDoDominio, match="balanço"):
        analisar_lance_metodo_geral(LancePilar("L1", 3.0, 0.0, 6.0, 6.0, s), esf("C1", 500.0, 0, 50, 0, 0, 3.0), 0.0)
    with pytest.raises(ForaDoDominio, match="140"):
        analisar_lance_metodo_geral(LancePilar("L1", 9.0, 0.0, 9.0, 9.0, s), esf("C1", 500.0, 0, 0, 0, 0, 9.0), 0.0,
                                    fluencia_ef=1.0)
    with pytest.raises(EsbeltezExcessiva, match="200"):
        analisar_lance_metodo_geral(LancePilar("L1", 12.0, 0.0, 12.0, 12.0, s), esf("C1", 500.0, 0, 0, 0, 0, 12.0),
                                    0.0, fluencia_ef=1.0)


def test_busca_na_l_pelo_as_minimo_a_mao():
    """L 60 × 60 com pernas de 20 (Ac = 0,20 m²), ℓe = 3 m, N = 1500 kN e momentos pequenos, φ 10 e 12,5.
    As,mín = máx(0,15·1500/434,78 = 5,18 cm²; 0,4 %·2000 = 8,00 cm²) = 8,00 cm² (17.3.5.3.1).
    Com φ 10 (d = 0,04 m) as arestas deslocadas medem 0,52; 0,12; 0,40; 0,40; 0,12; 0,52 m. Desde 20/11/2026 (Eng.
    Rodrigo) há barra também nos 2 encontros dos estribos, que partem as arestas de 0,52 em 0,12 + 0,40; os nós são
    6 vértices + 2 encontros = 8 barras e as intermediárias vão nos trechos de 0,40 (as quatro faces das pernas).
    O catálogo desce de s = 400 mm (2·bmín = 400) em passos de 25 mm:
    - s = 400: 8 φ 10 = 6,28 cm² < 8 (As,mín);
    - s = 375 a 225: uma no meio de cada trecho de 0,40 → 12 φ 10 = 9,42 cm², mais leve que 8 φ 12,5 = 9,82 cm².
    Logo 12 φ 10, se passar no ELU com a 2ª ordem (N = 1500 kN é ~40 % do Nmáx ≈ 3 700 kN). (Antes dos encontros
    havia ainda o 10 φ 10 = 7,85 cm², recusado pelo As,mín; o resultado é o mesmo.)"""
    from estructo.pilares.arranjo_poligonal import menor_arranjo_poligonal
    from estructo.pilares.secao_avulsa import DadosSecaoAvulsa, contorno_poligonal
    cont, furos = contorno_poligonal(DadosSecaoAvulsa(forma="L", b=0.60, h=0.60, esp_x=0.20, esp_y=0.20))
    la = LancePilar("L1", 3.0, 0.0, 3.0, 3.0, SecaoConcreto(Concreto(30), cont, furos))
    r = menor_arranjo_poligonal(la, esf("C1", 1500.0, 10.0, 5.0, -10.0, 5.0, 3.0), 0.0, bitolas=(10.0, 12.5),
                                n_elementos=8, n_pontos_envoltoria=8)
    assert (r.arranjo.bitola_mm, r.arranjo.n_barras) == (10.0, 12)
    assert r.secao.area_aco == pytest.approx(12 * math.pi * 0.01 ** 2 / 4)
    assert len(r.recusados) >= 1 and all(razao.startswith("17.3.5.3.1") for _, razao in r.recusados)
    assert {a.n_barras for a, _ in r.recusados} == {8}
    assert r.arranjo.encontros == 2 and r.arranjo.intermediarias == ((1, 0, 1, 1, 0, 1),)
    assert r.resultado.ok


def test_calculadora_de_pilar_em_l():
    """U.10b2e: a calculadora de pilar com a L 60 × 60 (pernas de 20), N = 1500 kN e momentos pequenos chega ao mesmo
    12 φ 10 contado à mão acima (estribo de 5 mm: d = 0,04 m). Estribos da 18.4.3 com bmín = 0,20 m (D-301):
    φt ≥ máx(5; 10/4) = 5 mm; s ≤ mín(200; 200; 12·10) = 120 mm. γn = 1 (bmín ≥ 19 cm). Na U com abas de 15 cm,
    γn = 1,95 − 0,05·15 = 1,20 (13.2.3, Tabela 13.1). U.10b2f: com Vy = 200 kN a cortante sai da perna vertical com
    a mesma VRd2 à mão de `test_pilar_transversal_poligonal` (bw = 0,20, d = 0,56: VRd2 = 570,24 kN, que não depende
    de N); a torção está no teste seguinte (U.10b2g)."""
    from estructo.pilares.calculadora import DadosPilar, calcular
    from estructo.pilares.dimensoes import verificar_dimensoes
    d = DadosPilar(forma="L", b=0.60, h=0.60, esp_x=0.20, esp_y=0.20, comprimento=3.0, le_x=3.0, le_y=3.0,
                   n=1500.0, mx_topo=10.0, my_topo=5.0, mx_base=-10.0, my_base=5.0)
    r = calcular(d)
    assert (r.escolha.arranjo.bitola_mm, r.escolha.arranjo.n_barras) == (10.0, 12)
    assert r.estribo.s_max == pytest.approx(120.0) and r.estribo.phi_t_min == pytest.approx(5.0)
    assert r.dimensoes.gama_n == 1.0 and r.taxa == pytest.approx(12 * math.pi * 0.01 ** 2 / 4 / 0.20)
    assert r.ok
    assert verificar_dimensoes(0.15, 0.25).gama_n == pytest.approx(1.20)
    from dataclasses import replace
    rv = calcular(replace(d, vy=200.0))
    assert rv.transversal is not None and rv.transversal.ok and rv.ok
    assert rv.cortante_y.vrd2 == pytest.approx(570.24, rel=1e-3) and rv.cortante_y.vsd == pytest.approx(200.0)


@pytest.mark.lento
def test_calculadora_de_pilar_em_l_com_torcao_desconta_a_asl():
    """U.10b2g (17.7.1.2): a L do teste anterior com Vy = 200 kN e TSd = 10 kN·m. A Asl de cada perna (a do estribo
    final, com a mínima da 17.5.1.2) sai das barras da perna na verificação do arranjo; o arranjo fica mais pesado que
    o 12 φ 10 sem torção, sem pendência, e a Asl descontada cobre a exigida em cada perna."""
    from estructo.pilares.calculadora import DadosPilar, calcular
    d = DadosPilar(forma="L", b=0.60, h=0.60, esp_x=0.20, esp_y=0.20, comprimento=3.0, le_x=3.0, le_y=3.0,
                   n=1500.0, mx_topo=10.0, my_topo=5.0, mx_base=-10.0, my_base=5.0, vy=200.0, t=10.0)
    r = calcular(d)
    tor = r.transversal.combinacoes[0].torcoes
    assert len(tor) == 2
    usada = r.torcao_no_arranjo["C1"][1]
    assert all(u >= t.asl_total - 1e-12 for u, t in zip(usada, tor))
    assert r.escolha.arranjo.area > 12 * math.pi * 0.01 ** 2 / 4
    assert r.ok and not r.pendencias
