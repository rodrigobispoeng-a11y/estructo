"""Item 8.4: ficha da cortina em balanço pelo método completo (murocalc/cortina/ficha.py).

Oráculos independentes — contas À MÃO / fórmulas fechadas do livro, escritas no próprio teste e
calculadas aqui SEM o código do app (só `math`, a raiz de polinômio e scipy.optimize no caso do
degrau). Convenção (D-83, D-86, D-87): z do topo do terreno contido, para baixo; ficha D medida do
fundo de PROJETO (z = H); pressão líquida > 0 empurra para a escavação.

EQUAÇÃO DE 4º GRAU (Das, *Principles of Foundation Engineering*, 7ª ed., cap. 9, "Cantilever sheet
piling penetrating sandy soil", eqs. do método completo, Ex. 9.1), solo arenoso, níveis d'água
iguais dos dois lados (ou seco):
  σ'2 = Ka·σ'v(fundo) (ativo no fundo); k = γ'(Kp − Ka) (γ' = peso abaixo do fundo);
  L3 = σ'2/k (ponto E de pressão líquida nula abaixo do fundo);
  P = área do diagrama líquido acima de E; z̄ = braço de P acima de E;
  σ'5 = Kp·σ'v,contido(E) − Ka·γ'·L3 (pressão invertida em E: passivo do lado contido − ativo do
        lado escavado; = (γL1 + γ'L2)Kp + γ'L3(Kp − Ka) no livro);
  A1 = σ'5/k; A2 = 8P/k; A3 = 6P(2z̄k + σ'5)/k²; A4 = P(6z̄σ'5 + 4P)/k²;
  L4⁴ + A1·L4³ − A2·L4² − A3·L4 − A4 = 0; D teórica = L3 + L4.
  Transição linear de altura z' acima do pé: z' = (σ'6·L4 − 2P)/(σ'6 + σ'7), σ'6 = k·L4,
  σ'7 = σ'5 + k·L4.
  Com Fp (D-66): Kp → Kp/Fp nos dois passivos (escavado e contido; D-87). Sobrecarga q: entra no
  ativo, não no passivo do lado contido (ação variável favorável, NBR 8681; D-87).

1) Das, 7ª ed., Ex. 9.1 (L1 = 2 m, L2 = 3 m, γ = 15,9, γsat = 19,33, φ' = 32°, γw = 9,81 →
   γ' = 9,52; areia em toda a altura; água dos dois lados no mesmo nível, como o livro):
   Ka = tg²29° = 0,307259; Kp = tg²61° = 3,254588; σ'1 = 9,770821; σ'2 = 18,546125;
   k = 9,52·2,947330 = 28,058579; L3 = 0,660979; P = 58,375537; z̄ = 2,230259;
   σ'5 = 60,36·3,254588 + 9,52·0,660979·2,947330 = 196,447 + 18,546 = 214,993073;
   A1 = 7,662294; A2 = 16,643904; A3 = 151,328169; A4 = 230,633169 → L4 = 4,741700;
   D teórica = 5,402679 m. Valores impressos no livro (Ex. 9.1, 7ª ed.): L3 ≈ 0,66 m,
   L4 ≈ 4,8 m, D teórica ≈ 5,46 m, D real = 1,3·5,46 ≈ 7,1 m (o livro arredonda Ka/Kp a 3
   casas e resolve L4 por tentativas; diferença ≈ 1 % < 2 %). Os valores impressos estão
   transcritos de memória da 7ª ed. — conferir na edição física (D-87).

2) Areia seca homogênea, sem sobrecarga (2º caso analítico, equação fechada; no lugar de um
   exemplo de Bowles cap. 13, cujos dados não estão no repositório — D-87):
   H = 4, γ 18, φ' 30° (Ka = 1/3, Kp = 3), Fp = 1:
   σ'2 = 24; k = 18·(3 − 1/3) = 48; L3 = 0,5; P = ½·24·4 + ½·24·0,5 = 48 + 6 = 54;
   momento em E: 48·(0,5 + 4/3) + 6·(2·0,5/3) = 88 + 2 = 90 → z̄ = 90/54 = 1,666667;
   σ'5 = 3·18·4,5 − (1/3)·18·0,5 = 243 − 3 = 240;
   A1 = 5; A2 = 9; A3 = 6·54·(160 + 240)/2304 = 56,25; A4 = 54·(2400 + 216)/2304 = 61,3125;
   L4⁴ + 5L4³ − 9L4² − 56,25L4 − 61,3125 = 0 → L4 = 3,516809 (L4 = 3,5: −4,0; 3,55: +8,1);
   D = 4,016809 m.
   Fp = 1,5 (Kp/Fp = 2): k = 30; L3 = 0,8; P = 57,6; z̄ = 107,52/57,6 = 1,866667;
   σ'5 = 2·18·4,8 − 6·0,8 = 168; A = (5,6; 15,36; 107,52; 135,168) → L4 = 4,520930;
   D = 5,320930 m.
   Fp = 2 (Kp/Fp = 1,5): k = 21; L3 = 1,142857; P = 61,714286; z̄ = 2,095238; σ'5 = 132 →
   L4 = 5,541175; D = 6,684032 m.
   Sobreescavação ΔH = 0,4 (fundo de cálculo 4,4; Fp = 1): σ'2 = 26,4; L3 = 0,55; P = 65,34;
   z̄ = 1,833333; σ'5 = 264 → L4 = 3,868490 → pé a 4,4 + 0,55 + 3,868490 = 8,818490 →
   D (do fundo de projeto) = 4,818490 m.

3) Inversão em DEGRAU (rotação rígida, CIRIA 104), caso 2 com Fp = 1; y medido de E (z = 4,5),
   pressão de cima −48y até y0 e invertida 240 + 48y de y0 ao pé (y = D4):
   ΣH: 54 − 24y0² + 240(D4 − y0) + 24(D4² − y0²) = 0;
   ΣM(pé): 54(D4 + 1,666667) − 24y0²(D4 − 2y0/3) + 120(D4 − y0)² + 48[D4(D4 − y0)²/2
           − (D4 − y0)³/3] = 0
   → y0 = 3,011023, D4 = 3,425720 → z0 = 7,511023, pé 7,925720, D = 3,925720 m (< 4,016809
   da transição linear: a linear de Das é a mais longa, conservadora — padrão).

4) ARGILA c'–φ' drenada com φ' = 0 (Ka = Kp = 1; aceito pelo cálculo, D-87), c' = 40, γ = 18,
   seca, H = 3, q = 0, Fp = 1; coesão desprezada no ATIVO (padrão D-86; dos dois lados):
   acima do fundo σa = 18z → P1 = ½·54·3 = 81, braço 1 m acima do fundo;
   abaixo: p_sup = 18z − [18(z − 3) + 2·40] = 54 − 80 = −26 (constante);
   invertida: p_inv = [18z + 80] − 18(z − 3) = 134; Δ = 134 + 26 = 160 (coincide numericamente com 4c'; o modelo difere do de Das para argila — D-87 hip. 3).
   ΣH e ΣM (D = ficha): F = 81 − 26D; M = 81(D + 1) − 13D²; h = −2F/Δ;
   M + 2F²/(3Δ) = 0 → −13D² + 81D + 81 + (6561 − 4212D + 676D²)/240 = 0
   → −10,183333D² + 63,45D + 108,3375 = 0 → D = 7,625853 m (h = 1,466 m < D).
   Com c' = 20: abaixo do fundo p_sup = 54 − 40 = +14 > 0 sempre → nunca reverte (ficha
   "infinita") → Não atende, sem exceção. Com c' = 40 e Fp = 2: p_sup = 18z − 9(z − 3) − 40
   cresce com z → também sem solução (Fp divide o c' do passivo, D-86).

5) Ficha IMPOSTA → FS obtido: caso 2 com D imposta = 5,320930 (= D com Fp = 1,5) → Fp obtido
   1,5 (Não atende se o exigido é 2,0; atende se 1,5). Modo γ: D imposta 6,0 → γ obtido =
   6/4,016809 = 1,493724 ≥ 1,4 → Atende; D imposta 5,0 → 1,244770 < 1,4 → Não atende.
"""
import math

import numpy as np
import pytest
from scipy.optimize import fsolve

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR

REL = 1e-4


def _aprox(v, ref, rel=REL, abs_=1e-6):
    return v == pytest.approx(ref, rel=rel, abs=abs_)


AREIA = dict(gamma=18., phi=30., c=0., gamma_sat=None)


# ----------------------------------------------------------------------------- oráculo (livro)
def _das_quartica(Ka, Kp, g, gp, gb, L1, L2, q=0., Fp=1.):
    """Método completo de Das (cap. 9) em solo arenoso homogêneo: L1 acima do NA (γ), L2 abaixo
    (γ'), γb abaixo do fundo; q no ativo. Conta fechada do livro, independente do app."""
    Kp = Kp / Fp
    s0, s1, s2 = Ka * q, Ka * (q + g * L1), Ka * (q + g * L1 + gp * L2)
    S0 = g * L1 + gp * L2                       # σ'v contido no fundo SEM q (D-87)
    k = gb * (Kp - Ka)
    L3 = s2 / k
    zE = L1 + L2 + L3
    partes = [(s0 * L1, L1 / 2), ((s1 - s0) * L1 / 2, 2 * L1 / 3), (s1 * L2, L1 + L2 / 2),
              ((s2 - s1) * L2 / 2, L1 + 2 * L2 / 3), (s2 * L3 / 2, L1 + L2 + L3 / 3)]
    Pt = sum(f for f, _ in partes)
    zb = sum(f * (zE - z) for f, z in partes) / Pt
    s5 = Kp * (S0 + gb * L3) - Ka * gb * L3
    A1, A2 = s5 / k, 8 * Pt / k
    A3 = 6 * Pt * (2 * zb * k + s5) / k ** 2
    A4 = Pt * (6 * zb * s5 + 4 * Pt) / k ** 2
    raizes = np.roots([1., A1, -A2, -A3, -A4])
    L4 = max(r.real for r in raizes if abs(r.imag) < 1e-9 and r.real > 0)
    s6, s7 = k * L4, s5 + k * L4
    zl = (s6 * L4 - 2 * Pt) / (s6 + s7)
    return dict(L3=L3, P=Pt, zb=zb, s5=s5, A=(A1, A2, A3, A4), L4=L4, D=L3 + L4, zl=zl)


def _seca(H=4., q=0., delta_H=0., z_max=None, **kw):
    return PR.pressoes(H, [AREIA], q=q, delta_H=delta_H, z_max=z_max, **kw)


# ----------------------------------------------------------------------------- inversão em pressoes
def test_pressoes_inversao_passivo_contido_e_ativo_escavado():
    """Areia seca φ' 30°, γ 18, H 4, q 10: abaixo do fundo, passivo do lado contido SEM q
    σp_c = 3·18z (z = 6: 324) e ativo do lado escavado σa_e = 18(z − 4)/3 (z = 6: 12);
    acima do fundo, nulos. p_inv(6) = 324 − 12 = 312; com Fp = 2: 162 − 12 = 150."""
    r = _seca(q=10.)
    assert _aprox(r.passivo_contido.valor(6.), 324.)
    assert _aprox(r.ativo_escavado.valor(6.), 12.)
    assert _aprox(r.passivo_contido.valor(3.), 0.) and _aprox(r.ativo_escavado.valor(3.), 0.)
    assert _aprox(r.liquida_inversa().valor(6.), 312.)
    assert _aprox(r.liquida_inversa(2.).valor(6.), 150.)
    with pytest.raises(ValueError):
        r.liquida_inversa(0.5)


def test_pressoes_inversao_agua_e_coesao_mefp():
    """Argila φ' 20°, c' 10, γ 18, H 4, seca, coesão do ativo ligada, MEFP 5:
    σa_e = 0,490291·18·x − 14,004150 (x = z − 4) zerado até x = 1,586828; MEFP 5x acima disso:
    x = 1 → max(0, 5) = 5; x = 4 → 35,300952 − 14,004150 = 21,296802 (> 20).
    σp_c(z = 5) = 2,039607·90 + 28,562960 = 212,127590.
    Com NA nos dois lados a z = 1 (γsat 20): u_c − u_e = 0 abaixo do fundo; σ'v,c(5) = 18 + 40
    = 58 → σp_c = 2,039607·58 + 28,562960 = 146,860166."""
    arg = dict(gamma=18., phi=20., c=10., gamma_sat=20.)
    r = PR.pressoes(4., [arg], coesao_ativo=True)
    assert _aprox(r.ativo_escavado.valor(5.), 5.)
    assert _aprox(r.ativo_escavado.valor(8.), 21.296802)
    assert _aprox(r.passivo_contido.valor(5.), 212.127590)
    r = PR.pressoes(4., [arg], z_w_contido=1., z_w_escavado=1.)
    assert _aprox(r.passivo_contido.valor(5.), 146.860166)
    assert _aprox((r.u_contido - r.u_escavado).valor(6.), 0.)


# ----------------------------------------------------------------------------- Das Ex. 9.1
def _das_ex91(z_max=25.):
    return PR.pressoes(5., [dict(gamma=15.9, gamma_sat=19.33, phi=32., c=0.)],
                       z_w_contido=2., z_w_escavado=2., gamma_w=9.81, z_max=z_max)


def test_das_exemplo_9_1_quartica():
    o = _das_quartica(math.tan(math.radians(29)) ** 2, math.tan(math.radians(61)) ** 2,
                      15.9, 19.33 - 9.81, 19.33 - 9.81, 2., 3.)
    # conta à mão do cabeçalho
    assert _aprox(o['L3'], 0.660979) and _aprox(o['P'], 58.375537)
    assert _aprox(o['zb'], 2.230259) and _aprox(o['s5'], 214.993073)
    assert _aprox(o['L4'], 4.741700) and _aprox(o['D'], 5.402679)
    r = FI.ficha_completa(_das_ex91(), seguranca='Fp', Fp=1.)
    assert r.estado == EST.ATENDE
    assert _aprox(r.D_necessaria, o['D'])
    assert _aprox(r.eq.z_pe - 5. - o['L3'], o['L4'])
    assert _aprox(r.eq.h, o['zl'])
    # equilíbrio: ΣH = 0 e ΣM(pé) = 0 no diagrama final
    assert abs(r.eq.residuo_H) < 1e-6 and abs(r.eq.residuo_M) < 1e-5
    # Valores impressos no livro (L4 ≈ 4,8; D ≈ 5,46; D real ≈ 7,1): NÃO CONFERIDOS no livro
    # (transcritos de memória — D-87 hip. 8); por isso não são oráculo, só comentário.
    # γ sobre a ficha (D-66): D = 1,3·D teórica
    r13 = FI.ficha_completa(_das_ex91(), seguranca='gamma_ficha', gamma_ficha=1.3)
    assert _aprox(r13.D_necessaria, 1.3 * o['D'])


# ----------------------------------------------------------------------------- areia seca
@pytest.mark.parametrize('Fp, D, L4', [(1., 4.016809, 3.516809), (1.5, 5.320930, 4.520930),
                                       (2., 6.684032, 5.541175)])
def test_areia_seca_quartica_com_fp(Fp, D, L4):
    o = _das_quartica(1 / 3, 3., 18., 18., 18., 4., 0., Fp=Fp)
    assert _aprox(o['D'], D) and _aprox(o['L4'], L4)
    r = FI.ficha_completa(_seca(z_max=30.), seguranca='Fp', Fp=Fp)
    assert r.estado == EST.ATENDE
    assert _aprox(r.D_necessaria, D)
    assert _aprox(r.eq.Fp, Fp)
    assert _aprox(r.D_sem_fator, 4.016809)
    # pé = fundo + D; comprimento da cabeça (z = 0) ao pé
    assert _aprox(r.z_pe, 4. + D) and _aprox(r.comprimento, 4. + D)


def test_areia_seca_a_quartica_de_das_tem_os_coeficientes_a_mao():
    o = _das_quartica(1 / 3, 3., 18., 18., 18., 4., 0.)
    assert all(_aprox(a, b) for a, b in zip(o['A'], (5., 9., 56.25, 61.3125)))
    assert _aprox(o['P'], 54.) and _aprox(o['zb'], 1.666667) and _aprox(o['s5'], 240.)
    L4 = o['L4']
    assert abs(L4 ** 4 + 5 * L4 ** 3 - 9 * L4 ** 2 - 56.25 * L4 - 61.3125) < 1e-6


def test_ponto_de_rotacao_e_forca_no_pe():
    """Areia seca, Fp = 1 (caso 2): transição z' = (σ'6·L4 − 2P)/(σ'6 + σ'7) com σ'6 = 48·L4,
    σ'7 = 240 + 48·L4; diagrama final no pé = σ'7; z0 onde a reta da transição cruza zero:
    p(z) = −48(z − 4,5) + Δ(z − z_t)/z' = 0; R = ∫ de z0 ao pé > 0; e R = −∫ de 0 a z0 (ΣH)."""
    L4 = 3.516809
    s6, s7 = 48 * L4, 240 + 48 * L4
    zl = (s6 * L4 - 2 * 54) / (s6 + s7)
    zp, zt = 4.5 + L4, 4.5 + L4 - zl
    D = s6 + s7
    z0 = (D * zt / zl - 48 * 4.5) / (D / zl - 48)          # −48z + 216 + Δ(z − zt)/z' = 0
    # R à mão: p é linear de z0 (0) ao pé (σ'7) → R = σ'7·(zp − z0)/2
    R = s7 * (zp - z0) / 2
    r = FI.ficha_completa(_seca(z_max=30.), seguranca='Fp', Fp=1.)
    e = r.eq
    assert _aprox(e.z_t, zt) and _aprox(e.z0, z0) and _aprox(e.R, R)
    assert _aprox(e.liquida.valor(e.z_pe, 'acima'), s7)
    assert _aprox(e.F_acima, -R)
    assert _aprox(r.z0, z0) and _aprox(r.R, R)


def test_sobreescavacao_entra_na_ficha_de_projeto():
    o = _das_quartica(1 / 3, 3., 18., 18., 18., 4.4, 0.)
    assert _aprox(o['L4'], 3.868490)
    r = FI.ficha_completa(_seca(delta_H=0.4, z_max=30.), seguranca='Fp', Fp=1.)
    assert _aprox(r.D_necessaria, 4.818490)     # do fundo de PROJETO (H = 4)
    assert _aprox(r.z_pe, 8.818490)


def test_gamma_ficha():
    """Modo γ (D-66, D-87): D = γ·(pé com Fp = 1 − H). Sem ΔH: 1,4·4,016809 = 5,623533;
    com ΔH 0,4: 1,4·4,818490 = 6,745886 (γ sobre a ficha do fundo de projeto, conservador)."""
    r = FI.ficha_completa(_seca(z_max=30.), seguranca='gamma_ficha', gamma_ficha=1.4)
    assert _aprox(r.D_necessaria, 5.623533) and _aprox(r.D_sem_fator, 4.016809)
    assert _aprox(r.eq.Fp, 1.) and r.Fp == 1. and r.gamma_ficha == 1.4
    r = FI.ficha_completa(_seca(delta_H=0.4, z_max=30.), seguranca='gamma_ficha', gamma_ficha=1.4)
    assert _aprox(r.D_necessaria, 6.745886)


# ----------------------------------------------------------------------------- degrau
def test_inversao_em_degrau_rotacao_rigida():
    k, Pt, zb, s5 = 48., 54., 90 / 54, 240.

    def eqs(v):
        y0, D4 = v
        T = D4 - y0
        return [Pt - k * y0 ** 2 / 2 + s5 * T + k * (D4 ** 2 - y0 ** 2) / 2,
                Pt * (D4 + zb) - k * y0 ** 2 / 2 * (D4 - 2 * y0 / 3) + s5 * T ** 2 / 2
                + k * (D4 * T ** 2 / 2 - T ** 3 / 3)]
    y0, D4 = fsolve(eqs, [3., 4.], xtol=1e-12)
    assert _aprox(y0, 3.011023) and _aprox(D4, 3.425720)
    r = FI.ficha_completa(_seca(z_max=30.), seguranca='Fp', Fp=1., inversao='degrau')
    assert _aprox(r.eq.z0, 4.5 + y0) and _aprox(r.D_necessaria, 0.5 + D4)
    assert abs(r.eq.residuo_H) < 1e-5 and abs(r.eq.residuo_M) < 1e-4
    lin = FI.ficha_completa(_seca(z_max=30.), seguranca='Fp', Fp=1.)
    assert r.D_necessaria < lin.D_necessaria        # a linear (padrão) é a mais longa
    with pytest.raises(ValueError):
        FI.ficha_completa(_seca(), inversao='outra')


# ----------------------------------------------------------------------------- argila
def _argila(c, z_max=40.):
    return PR.pressoes(3., [dict(gamma=18., phi=0., c=c, gamma_sat=None)], z_max=z_max)


def test_argila_phi_zero_c_drenado():
    a, b, cc = -13 + 676 / 240, 81 - 4212 / 240, 81 + 6561 / 240
    assert _aprox(a, -10.183333) and _aprox(b, 63.45) and _aprox(cc, 108.3375)
    D = (-b - math.sqrt(b * b - 4 * a * cc)) / (2 * a)
    assert _aprox(D, 7.625853)
    r = FI.ficha_completa(_argila(40.), seguranca='Fp', Fp=1.)
    assert r.estado == EST.ATENDE
    assert _aprox(r.D_necessaria, D)
    F = 81 - 26 * D
    assert _aprox(r.eq.h, -2 * F / 160)


@pytest.mark.parametrize('c, Fp', [(20., 1.), (40., 2.)])
def test_sem_solucao_nao_atende_sem_excecao(c, Fp):
    r = FI.ficha_completa(_argila(c), seguranca='Fp', Fp=Fp)
    assert r.estado == EST.NAO_ATENDE
    assert r.eq is None and r.D_necessaria is None
    assert 'infinita' in r.mensagem
    ck = r.check
    assert ck['estado'] == EST.NAO_ATENDE and ck['verificacao'] == FI.NOME
    assert set(ck) == {'verificacao', 'estado', 'valor', 'limite', 'detalhe', 'fonte'}


def test_sem_empuxo_liquido_nao_verificado():
    """Escavação inundada acima do topo do contido (NA escavado a z = 0, NA contido no pé):
    a água do lado escavado (10z) passa o ativo seco (6z) → não há empurrão: Não verificado."""
    r = PR.pressoes(4., [dict(AREIA, gamma_sat=20.)], z_w_escavado=0., z_max=16.)
    f = FI.ficha_completa(r, seguranca='Fp', Fp=2.)
    assert f.estado == EST.NAO_VERIFICADO and f.check['estado'] == EST.NAO_VERIFICADO


# ----------------------------------------------------------------------------- ficha imposta
def test_ficha_imposta_modo_fp():
    pc = _seca(z_max=30.)
    r = FI.ficha_completa(pc, seguranca='Fp', Fp=2., ficha_imposta=5.320930)
    assert r.FS_obtido == pytest.approx(1.5, rel=1e-4)
    assert r.estado == EST.NAO_ATENDE and r.check['estado'] == EST.NAO_ATENDE
    assert r.check['valor'] == r.FS_obtido and r.check['limite'] == 2.
    assert _aprox(r.D_necessaria, 6.684032) and _aprox(r.D_adotada, 5.320930)
    assert _aprox(r.comprimento, 4. + 5.320930)
    assert r.eq_imposta is not None and _aprox(r.eq_imposta.z_pe, 9.320930, rel=1e-4)
    r = FI.ficha_completa(pc, seguranca='Fp', Fp=1.5, ficha_imposta=5.320930 + 1e-4)
    assert r.estado == EST.ATENDE
    # ficha imposta curta demais: FS < 1
    r = FI.ficha_completa(pc, seguranca='Fp', Fp=2., ficha_imposta=3.)
    assert r.FS_obtido < 1 and r.estado == EST.NAO_ATENDE


def test_ficha_imposta_modo_gamma():
    pc = _seca(z_max=30.)
    r = FI.ficha_completa(pc, seguranca='gamma_ficha', gamma_ficha=1.4, ficha_imposta=6.)
    assert _aprox(r.FS_obtido, 1.493724) and r.estado == EST.ATENDE
    r = FI.ficha_completa(pc, seguranca='gamma_ficha', gamma_ficha=1.4, ficha_imposta=5.)
    assert _aprox(r.FS_obtido, 1.244770) and r.estado == EST.NAO_ATENDE


def test_ficha_imposta_dentro_da_sobreescavacao():
    r = FI.ficha_completa(_seca(delta_H=0.4, z_max=30.), seguranca='Fp', Fp=2.,
                          ficha_imposta=0.3)
    assert r.FS_obtido == 0. and r.estado == EST.NAO_ATENDE


def test_entradas_invalidas():
    pc = _seca()
    with pytest.raises(ValueError):
        FI.ficha_completa(pc, seguranca='outra')
    with pytest.raises(ValueError):
        FI.ficha_completa(pc, Fp=0.8)
    with pytest.raises(ValueError):
        FI.ficha_completa(pc, seguranca='gamma_ficha', gamma_ficha=0.9)
    with pytest.raises(ValueError):
        FI.ficha_completa(pc, ficha_imposta=-1.)


# ----------------------------------------------------------------------------- caso geral
def test_caso_estratificado_com_agua_e_coesao_fecha_o_equilibrio():
    """Propriedade (não oráculo numérico): 3 camadas, NA dos dois lados em cotas diferentes,
    c' com coesão do ativo e MEFP, sobrecarga, sobreescavação: o diagrama final fecha ΣH = 0 e
    ΣM(pé) = 0; a ficha cresce com Fp; a ficha imposta = a de Fp 1,7 devolve FS 1,7."""
    cam = [dict(thickness=2., gamma=17., gamma_sat=19., phi=28., c=0.),
           dict(thickness=3., gamma=18., gamma_sat=20., phi=24., c=8.),
           dict(thickness=None, gamma=19., gamma_sat=21., phi=33., c=2.)]
    pc = PR.pressoes(5., cam, q=15., delta_H=0.5, z_w_contido=2.5, z_w_escavado=6.,
                     coesao_ativo=True, z_max=40.)
    Ds = []
    for Fp in (1., 1.3, 1.7, 2.):
        r = FI.ficha_completa(pc, seguranca='Fp', Fp=Fp)
        assert r.estado == EST.ATENDE
        assert abs(r.eq.residuo_H) < 1e-5 and abs(r.eq.residuo_M) < 1e-4
        assert r.eq.z0 > pc.z_fundo and r.eq.R > 0
        Ds.append(r.D_necessaria)
    assert Ds == sorted(Ds)
    D17 = Ds[2]
    r = FI.ficha_completa(pc, seguranca='Fp', Fp=2., ficha_imposta=D17)
    assert r.FS_obtido == pytest.approx(1.7, rel=1e-4)
    d = FI.ficha_completa(pc, seguranca='Fp', Fp=1.5, inversao='degrau')
    assert abs(d.eq.residuo_H) < 1e-5 and abs(d.eq.residuo_M) < 1e-4


# ----------------------------------------------------------------------------- trecho
def _trecho_cortina(**kw):
    # oráculos deste arquivo = método COMPLETO: escolhido em Critérios (o padrão 'maior' do 8.5,
    # D-65, adota a maior entre completo e Blum — testado em test_cortina_blum.py)
    p = P.example()
    s = p['segments'][0]
    s['typology'] = 'CORTINA'
    s['criteria']['cortina'] = P.new_criteria_cortina_anterior()  # 8.29 (D-138): critérios anteriores fixados; oráculo intacto
    s['criteria']['cortina']['metodo_ficha'] = 'completo'
    # item 8.6: ficha_trecho trabalha por estaca armada com as larguras do tipo; os oráculos POR
    # METRO deste arquivo valem para JUSTAPOSTA (larguras iguais nos dois lados se cancelam —
    # propriedade provada em test_cortina_largura.py); a ESPACADA do exemplo está lá (caso C)
    # entrada fixada no 8.25a (D-129): viga do 8.20a, h 0,65 — os oráculos deste arquivo usam z_cabeça 0,65
    s['cortina']['viga'] = P.new_cortina_820a()['viga']
    s['cortina'].update(tipo='JUSTAPOSTA', s=0.60)
    s['cortina'].update(kw)
    p = P.validate(p)
    return p['segments'][0]


def test_trecho_padrao():
    """Trecho do exemplo virado CORTINA: H 3, γ 18, φ' 30°, q 10, seco; Critérios padrão:
    ΔH 0,30 (fundo de cálculo 3,3), Fp 2,0. Quártica de Das com q no ativo e sem q no passivo do
    lado contido: L3 = 23,133333/21 = 1,101587; D = 3,3 + L3 + L4 − 3 = 0,3 + 6,420213
    = 6,720213 m. Arrasamento automático: topo − h da viga (0,65 desde o item 8.20a, D-111; era
    0,60) → comprimento = pé − 0,65."""
    o = _das_quartica(1 / 3, 3., 18., 18., 18., 3.3, 0., q=10., Fp=2.)
    assert _aprox(o['L3'], 1.101587) and _aprox(o['D'], 6.420213)
    s = _trecho_cortina()
    r = FI.ficha_trecho(s)
    assert r.estado == EST.ATENDE
    assert _aprox(r.D_necessaria, 0.3 + o['D'])
    assert _aprox(r.z_cabeca, 0.65)
    assert _aprox(r.comprimento, 3. + 0.3 + o['D'] - 0.65)


def test_trecho_ficha_imposta_e_gamma():
    s = _trecho_cortina(ficha_modo='imposta', ficha=8.)
    r = FI.ficha_trecho(s)
    assert r.FS_obtido > 2. and r.estado == EST.ATENDE and _aprox(r.D_adotada, 8.)
    p = P.example()
    p['segments'][0]['typology'] = 'CORTINA'
    p['segments'][0]['cortina'].update(tipo='JUSTAPOSTA', s=0.60)     # item 8.6 (ver _trecho_cortina)
    p['segments'][0]['criteria']['cortina'].update(seguranca='gamma_ficha', sobreescavacao=False,
                                                    metodo_ficha='completo')
    s = P.validate(p)['segments'][0]
    o = _das_quartica(1 / 3, 3., 18., 18., 18., 3., 0., q=10.)
    r = FI.ficha_trecho(s)
    assert _aprox(r.D_necessaria, 1.4 * o['D'])


def test_trecho_amplia_a_busca_ate_achar_o_pe():
    """φ' 22° (Ka = tg²34° = 0,454963; Kp/2 = tg²56°/2 = 1,099081, pouco acima de Ka): com Fp 2 o
    pé fica abaixo de 4·z_f = 13,2 m; o trecho amplia z_max (8·z_f) e acha o pé da quártica de
    Das (q no ativo, sem q no passivo do lado contido; ΔH 0,30)."""
    Ka, Kp = math.tan(math.radians(34)) ** 2, math.tan(math.radians(56)) ** 2
    assert _aprox(Ka, 0.454963) and _aprox(Kp / 2, 1.099081)
    o = _das_quartica(Ka, Kp, 18., 18., 18., 3.3, 0., q=10., Fp=2.)
    assert 3.3 + o['D'] > 4 * 3.3
    p = P.example()
    s = p['segments'][0]
    s['typology'] = 'CORTINA'
    s['criteria']['cortina'] = P.new_criteria_cortina_anterior()  # 8.29 (D-138): critérios anteriores fixados; oráculo intacto
    s['soil']['phi'] = 22.
    s['soil']['delta'] = 0.
    s['criteria']['cortina']['metodo_ficha'] = 'completo'
    s['cortina'].update(tipo='JUSTAPOSTA', s=0.60)                   # item 8.6 (ver _trecho_cortina)
    s = P.validate(p)['segments'][0]
    assert FI.equilibrio(PR.pressoes_trecho(s, z_max=4 * 3.3), 2.) is None
    r = FI.ficha_trecho(s)
    assert r.estado == EST.ATENDE
    assert _aprox(r.D_necessaria, 0.3 + o['D'])


# item 8.37e (D-155): oráculos com os padrões anteriores (Rankine, sobreescavação, 75 mm, permanente,
# retangular com 0,9, N = 0, δ = máx(a; b), δ na busca) — `conftest.padroes_antes_837e`
pytestmark = pytest.mark.usefixtures("padroes_antes_837e")
