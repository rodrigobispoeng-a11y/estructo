"""P.12c-escada3: negativo das pontas da escada lisa por cálculo (`aplicacoes.escada_lisa_calculo`, D-891 item 8).

Oráculos [C], cálculo manual passo a passo (método das forças, rotação nula no engaste; NBR 6118:2023 19.3.3.2,
Tabela 19.1, 17.4.2.2-c, 18.3.2.3.1 e 9.4.2.5). Lance padrão: ℓ = 3,00 m em projeção, p = 9,725243 kN/m² (ver
test_calculadora_escada_p12c), h = 12 cm, C30, c = 2,5 cm, ρmín = 0,15 % (Tabela 17.3).

1. Ponta apoiada (borda sem continuidade): Md = 0; As,mín = 0,67·0,15 %·12·100 = 1,206 cm²/m; s ≤ 20 cm;
   ø5: 0,19635/1,206 = 16,28 → ø5 c/16; extensão ≥ 0,15·ℓ da face do apoio (19.3.3.2), com ℓ desenvolvido ao
   longo do lance (hipótese conservadora do D-891 item 8): 1/cos α = √(1 + 0,625²) = 1,179248 →
   0,15·3·1,179248 = 0,530662 m.
2. Pé engastado e topo apoiado (viga engastada-apoiada, carga uniforme): X = p·ℓ²/8 = 10,940898 kN·m/m;
   Md = 1,4·X = 15,317258 (o mesmo Md do positivo biapoiado: As = 4,0909 cm²/m, ø8 c/12, d = 0,091 m);
   RA = 5/8·p·ℓ = 18,234831 → Vd = 25,528763 kN/m (maior que o 20,423010 do biapoiado);
   momento nulo: p·x²/2 − 5pℓ·x/8 + pℓ²/8 = 0 → x = ℓ/4 = 0,75 m;
   ao longo da barra (lance inclinado): 0,75·1,179248 = 0,884436 m; laje sem armadura transversal: aℓ = 1,5·d =
   0,1365 m (19.4.1, último parágrafo, remete a 18.3.2.3.1) e 10φ = 0,08 m além do ponto de tensão nula →
   0,884436 + 0,1365 + 0,08 = 1,100936 m;
   ℓb (9.4.2.4): fctd = 0,7·0,3·30^(2/3)/1,4 = 1,44827; fbd = 2,25·fctd = 3,25861 MPa; ℓb = 8/4·434,78/3,25861
   = 266,85 mm; ℓb,nec = 266,85·4,0909/4,1888 = 260,6 mm < 1,1009 m → extensão 1,100936 m.
   VRd1 do engaste (19.4.1) com o negativo ø8 c/12 = o do positivo (68,82 kN/m, mesmo As e d).
3. Duas pontas engastadas: X = p·ℓ²/12 = 7,293495 kN·m/m em cada ponta; Md = 10,211 kN·m/m;
   momento nulo: x² − ℓ·x + ℓ²/6 = 0 → x = ℓ·(1 − 1/√3)/2 = 0,633975 m; Vd = 1,4·pℓ/2 = 20,423010 kN/m;
   VRd1 = τRd·k·(1,2 + 40ρ1)·d com o As do negativo adotado (a tracionada junto ao engaste, 19.4.1), menor que o
   do positivo.
4. Momentos de engaste de carga uniforme parcial q em [0, a], EI constante (Mohr: ∫M0·m = 0 nas duas pontas):
   biengastada MA = q·a²·(6L² − 8aL + 3a²)/(12L²), MB = q·a³·(4L − 3a)/(12L²) (a = L: qL²/12 nas duas);
   engastada em A e apoiada em B (Cross, transporte ½ de MB): MA = q·a²·(2L − a)²/(8L²); carga em [a, L] com
   b = L − a: MA = q·b²·(2L² − b²)/(8L²).
5. Rigidez variável (lance inclinado: ds = dx/cos α): simétrica, carga uniforme q = 1 em L = 4, peso 2 em [1, 3] e 1
   fora; XA = XB = X e Σ das duas equações dá ∫(M0 − X)·w = 0 → X = ∫M0·w/∫w; ∫M0 = L³/12 = 5,3333,
   ∫₁³ (4x − x²)/2 = 3,6667, ∫w = 6 → X = 9/6 = 1,5 (EI constante daria 16/12 = 1,3333).
"""
import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from estructo.aplicacoes import escada_lisa_calculo as ec

P = 9.725243


@pytest.mark.norma("NBR 6118", "19.3.3.2")
def test_pontas_apoiadas_negativo_de_borda_minimo():
    r = ec.calcular(ec.DadosEscadaLisa())
    for lado in ("pé", "topo"):
        n = r.negativos[lado]
        assert n.vinculo == "apoiado" and n.momento == 0.0 and n.camada.md == 0.0
        assert n.camada.as_min == pytest.approx(0.67 * 1.80)
        assert (n.camada.bitola, n.camada.espacamento) == (5.0, 0.16)
        assert n.extensao == pytest.approx(0.530662, rel=1e-5)
    # o positivo, a cortante e a flecha do biapoiado não mudam
    assert r.md == pytest.approx(15.317258, rel=1e-6) and r.vd == pytest.approx(20.423010, rel=1e-6) and r.ok


@pytest.mark.norma("NBR 6118", "18.3.2.3.1")
def test_pe_engastado_contra_calculo_manual():
    r = ec.calcular(ec.DadosEscadaLisa(vinculo_pe="engastado"))
    n = r.negativos["pé"]
    assert n.momento == pytest.approx(P * 9 / 8, rel=1e-6)
    assert n.camada.md == pytest.approx(15.317258, rel=1e-6)
    assert n.camada.d == pytest.approx(0.091) and n.camada.as_calc == pytest.approx(4.0909, rel=1e-4)
    assert (n.camada.bitola, n.camada.espacamento) == (8.0, 0.12) and n.camada.as_min == pytest.approx(1.80)
    assert n.momento_nulo == pytest.approx(0.75, rel=1e-5)
    fbd = 2.25 * 0.7 * 0.3 * 30 ** (2 / 3) / 1.4
    lb_nec = 8 / 4 * (500 / 1.15) / fbd * 4.0909 / (0.50265 / 0.12) / 1000
    assert n.ancoragem == pytest.approx(lb_nec, rel=1e-3) and lb_nec == pytest.approx(0.2606, rel=1e-3)
    assert n.extensao == pytest.approx(1.100936, rel=1e-5)
    assert r.vrd1 == pytest.approx(68.82, rel=1e-3)
    assert r.negativos["topo"].vinculo == "apoiado" and r.negativos["topo"].camada.md == 0.0
    assert r.vd == pytest.approx(1.4 * 5 / 8 * P * 3, rel=1e-6)
    assert r.md == pytest.approx(15.317258, rel=1e-6)      # positivo do biapoiado mantido (CONSERVADOR)


def test_duas_pontas_engastadas_contra_calculo_manual():
    r = ec.calcular(ec.DadosEscadaLisa(vinculo_pe="engastado", vinculo_topo="engastado"))
    for lado in ("pé", "topo"):
        n = r.negativos[lado]
        assert n.momento == pytest.approx(P * 9 / 12, rel=1e-6)
        assert n.camada.md == pytest.approx(1.4 * P * 9 / 12, rel=1e-6)
        assert n.momento_nulo == pytest.approx(3 * (1 - 1 / math.sqrt(3)) / 2, rel=1e-5)
    assert r.vd == pytest.approx(20.423010, rel=1e-6)
    neg = r.negativos["pé"].camada
    assert neg.as_efetiva < r.principal.as_efetiva
    fctd = 0.7 * 0.3 * 30 ** (2 / 3) / 1.4
    k = max(1.6 - neg.d, 1.0)
    rho1 = min(neg.as_efetiva / (100 * neg.d * 100), 0.02)
    assert r.vrd1 == pytest.approx(0.25 * fctd * 1000 * k * (1.2 + 40 * rho1) * neg.d, rel=1e-6)


def test_patamar_no_pe_espelha_o_patamar_no_topo():
    a = ec.calcular(ec.DadosEscadaLisa(patamar=1.2, vinculo_pe="engastado", vinculo_topo="engastado"))
    b = ec.calcular(ec.DadosEscadaLisa(patamar=1.2, lado_patamar="pé", vinculo_pe="engastado",
                                       vinculo_topo="engastado"))
    assert b.negativos["pé"].momento == pytest.approx(a.negativos["topo"].momento, rel=1e-9)
    assert b.negativos["topo"].momento == pytest.approx(a.negativos["pé"].momento, rel=1e-9)
    assert b.negativos["topo"].momento_nulo == pytest.approx(a.negativos["pé"].momento_nulo, rel=1e-6)


@pytest.mark.parametrize("a", [0.0, 1.0, 2.5, 4.0])
def test_engaste_de_carga_parcial_ei_constante(a):
    L, q1, q2 = 4.0, 3.0, 5.0
    tr = [(0.0, a, q1), (a, L, q2)] if 0 < a < L else [(0.0, L, q1 if a else q2)]
    b = L - a

    def ff(q, c):        # carga em [0, c]: (MA, MB)
        return q * c ** 2 * (6 * L ** 2 - 8 * c * L + 3 * c ** 2) / (12 * L ** 2), q * c ** 3 * (4 * L - 3 * c) / (12 * L ** 2)
    ma1, mb1 = ff(q1, a)
    mb2, ma2 = ff(q2, b)          # carga em [a, L] = espelho da carga em [0, b]
    xa, xb = ec.momentos_de_engaste(tr, L, True, True)
    assert xa == pytest.approx(ma1 + ma2, rel=1e-9, abs=1e-12) and xb == pytest.approx(mb1 + mb2, rel=1e-9, abs=1e-12)
    xa, xb = ec.momentos_de_engaste(tr, L, True, False)
    oraculo = q1 * a ** 2 * (2 * L - a) ** 2 / (8 * L ** 2) + q2 * b ** 2 * (2 * L ** 2 - b ** 2) / (8 * L ** 2)
    assert xa == pytest.approx(oraculo, rel=1e-9, abs=1e-12) and xb == 0.0
    xa, xb = ec.momentos_de_engaste(tr, L, False, False)
    assert (xa, xb) == (0.0, 0.0)


def test_engaste_com_rigidez_variavel_simetrica():
    xa, xb = ec.momentos_de_engaste([(0.0, 4.0, 1.0)], 4.0, True, True, pesos=[(0.0, 1.0, 1.0), (1.0, 3.0, 2.0),
                                                                                (3.0, 4.0, 1.0)])
    assert xa == pytest.approx(1.5, rel=1e-9) and xb == pytest.approx(1.5, rel=1e-9)


def test_patamar_usa_peso_do_lance_inclinado():
    """Com patamar, o lance pesa 1/cos α na rotação e o patamar 1: o engaste muda em relação a EI constante."""
    d = ec.DadosEscadaLisa(patamar=1.2, vinculo_pe="engastado", vinculo_topo="engastado")
    r = ec.calcular(d)
    tr = ec.trechos(d, r.carga, r.carga_patamar)
    uniforme = ec.momentos_de_engaste(tr, 4.2, True, True)
    um_cos = math.sqrt(1 + 0.625 ** 2)
    pesado = ec.momentos_de_engaste(tr, 4.2, True, True, pesos=[(0.0, 3.0, um_cos), (3.0, 4.2, 1.0)])
    assert r.negativos["pé"].momento == pytest.approx(pesado[0], rel=1e-9)
    assert r.negativos["topo"].momento == pytest.approx(pesado[1], rel=1e-9)
    assert pesado != pytest.approx(uniforme, rel=1e-4)
    # compatibilidade: rotação nula nas duas pontas com os pesos
    m = lambda x: ec.momento(tr, 4.2, x) - pesado[0] * (1 - x / 4.2) - pesado[1] * x / 4.2
    w = lambda x: um_cos if x < 3.0 else 1.0
    n = 42000
    h = 4.2 / n
    for unit in (lambda x: 1 - x / 4.2, lambda x: x / 4.2):
        s = sum(m((i + 0.5) * h) * unit((i + 0.5) * h) * w((i + 0.5) * h) for i in range(n)) * h
        assert abs(s) < 1e-6


def test_vinculo_invalido():
    with pytest.raises(ValueError, match="vínculo"):
        ec.calcular(ec.DadosEscadaLisa(vinculo_pe="livre"))


def test_engaste_no_topo_com_o_pe_mais_flexivel_passa_de_ql2_8():
    """D-2751, contraexemplo da rodada longa: L = 1, q = 1, só o topo engastado, peso 1,5 em [0; 0,5] e 1 em [0,5; 1].
    À mão, M0·m = (x² − x³)/2: em [0; 0,5], (1/24 − 1/64)/2 = 5/384; no vão, 1/24 = 16/384; em [0,5; 1], 11/384.
    ∫m² = 1/24 e 7/24. X = (1,5·5 + 11)/384 ÷ (1,5 + 7)/24 = 18,5/136 = 37/272 = 0,13603, maior que q·L²/8 = 0,125."""
    xa, xb = ec.momentos_de_engaste([(0.0, 1.0, 1.0)], 1.0, False, True, pesos=[(0.0, 0.5, 1.5), (0.5, 1.0, 1.0)])
    assert xa == 0.0 and xb == pytest.approx(37 / 272, rel=1e-12)


@pytest.mark.propriedade
@given(L=st.floats(1.0, 8.0), frac=st.floats(0.05, 0.95), q1=st.floats(0.5, 20.0), q2=st.floats(0.5, 20.0),
       w=st.floats(1.0, 1.6), pe=st.booleans(), topo=st.booleans())
def test_propriedade_engaste_reduz_o_positivo_e_nao_inverte_sinal(L, frac, q1, q2, w, pe, topo):
    """Teorema do modelo (carga para baixo, viga com rigidez positiva): os momentos de engaste são de tração em cima
    (≥ 0) e não passam de w·qmáx·L²/8, com w a maior flexibilidade relativa (a menor é 1).
    À mão (D-2751): com m = x/L, X ≤ ∫w·M0·m/∫w·m² (com as duas pontas engastadas o outro momento só reduz, porque é ≥ 0);
    M0 cresce com a carga, logo M0 ≤ qmáx·x·(L − x)/2, ∫M0·m ≤ qmáx·L³/24 e ∫m² = L/3; com 1 ≤ peso ≤ w,
    X ≤ w·(qmáx·L³/24)/(L/3) = w·qmáx·L²/8. Com w = 1 é o qmáx·L²/8 do engaste perfeito de EI constante."""
    a = frac * L
    tr = [(0.0, a, q1), (a, L, q2)]
    xa, xb = ec.momentos_de_engaste(tr, L, pe, topo, pesos=[(0.0, a, w), (a, L, 1.0)])
    assert xa >= -1e-9 and xb >= -1e-9
    assert max(xa, xb) <= w * max(q1, q2) * L ** 2 / 8 * (1 + 1e-9)
    assert (xa == 0.0) == (not pe) and (xb == 0.0) == (not topo)
