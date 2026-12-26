"""Item 8.5: ficha da cortina em balanço por BLUM SIMPLIFICADO e regra de adoção (D-65, D-88).

Oráculos independentes — contas À MÃO escritas aqui e calculadas SEM o código do app (só `math` e
scipy.optimize.brentq sobre a equação escrita à mão). Nenhum valor impresso de livro é usado como
`assert` (não conferidos na edição física — D-87 hip. 8). Convenção (D-83, D-86, D-87): z do topo
do terreno contido, para baixo; ficha D medida do fundo de PROJETO (z = H); fundo de cálculo
z_f = H + ΔH; pressão líquida > 0 empurra para a escavação.

MÉTODO (Hachich et al., *Fundações: Teoria e Prática*, 2ª ed., estruturas de contenção, método de
Blum; Padfield & Mair, CIRIA 104, método simplificado; Bowles, *Foundation Analysis and Design*,
5ª ed., cap. 13): abaixo do ponto de rotação z0, as pressões são substituídas por uma contraforça
concentrada C aplicada em z0. Acima de z0, a pressão líquida p(z) = σa + u_c − σp/Fp − u_e.
  ΣM em z0:  ∫₀^z0 p(z)·(z0 − z) dz = 0          → z0
  ΣH:        C = −∫₀^z0 p(z) dz  (> 0)
  ficha:     pé = H + 1,2·(z0 − H);  D = pé − H = 1,2·(z0 − H) (acréscimo de 20 % de Blum medido
             do fundo de PROJETO: o 1,2 também sobre a sobreescavação ΔH — conservador, D-88);
             t0 = z0 − z_f (profundidade de z0 abaixo do fundo de cálculo).
  Contraforça (check próprio, D-88): C disponível = ∫ p_inv de z0 ao pé >= C, com
             p_inv = σp_contido/Fp + u_c − σa_escavado − u_e (D-87).

1) AREIA SECA HOMOGÊNEA, sem q (equação cúbica FECHADA de Blum, dedução):
   σa = Ka·γ·z (0 a z0); σp = (Kp/Fp)·γ·(z − z_f) (z_f a z0); t0 = z0 − z_f.
   ∫₀^z0 Ka·γ·z·(z0 − z) dz = Ka·γ·z0³/6;  ∫_{z_f}^{z0} (Kp/Fp)·γ·(z − z_f)(z0 − z) dz =
   (Kp/Fp)·γ·t0³/6. ΣM = 0 → Ka·(z_f + t0)³ = (Kp/Fp)·t0³ → (z_f + t0)/t0 = r,
   r = (Kp/(Fp·Ka))^(1/3)  →  t0 = z_f/(r − 1).
   C = (Kp/Fp)·γ·t0²/2 − Ka·γ·z0²/2.
   H = 4, γ = 18, φ' = 30° (Ka = 1/3, Kp = 3):
     Fp = 1:   r = 9^(1/3) = 2,080084; t0 = 4/1,080084 = 3,703416; D = 1,2·t0 = 4,444100;
               C = 9·(3·13,715292 − 59,342622/3) = 192,285;
     Fp = 1,5: r = 6^(1/3) = 1,817121; t0 = 4,895238; D = 5,874286;
     Fp = 2:   r = 4,5^(1/3) = 1,650964; t0 = 6,144737; D = 7,373684.
   (sem ΔH, z_f = H: D = 1,2·t0.)
   Sobreescavação ΔH = 0,4 (z_f = 4,4; Fp = 1): t0 = 4,4/1,080084 = 4,073758; z0 = 8,473758;
     D = 1,2·(z0 − 4) = 1,2·4,473758 = 5,368509 (do fundo de PROJETO; pé 9,368509).
   Contrapressão disponível no acréscimo (Fp = 1): p_inv = 3·18·z − (1/3)·18·(z − 4) = 48z + 24;
     z0 = 7,703416, pé = 8,444100 → ∫ = (393,764 + 429,317)/2·0,740683 = 304,821 > C.
   γ sobre a ficha (D-88): D = γ·(pé(Fp = 1) − H) = 1,4·4,444100 = 6,221739;
     com ΔH = 0,4: 1,4·5,368509 = 7,515913.

2) DAS, *Principles of Foundation Engineering*, 7ª ed., Ex. 9.1, REFEITO POR BLUM (dados: L1 = 2,
   L2 = 3, γ = 15,9, γsat = 19,33, γw = 9,81 → γ' = 9,52, φ' = 32°, água dos dois lados no mesmo
   nível → a água se anula). Ka = tg²29° = 0,307259; Kp = tg²61° = 3,254588.
   σ'v(z) = 9,52·z + 6,38·min(z, 2)  (pois 15,9·2 + 9,52·(z − 2) = 9,52z + 6,38·2).
   ΣM(z0), z0 = 5 + t0:
     Ka·[9,52·z0³/6 + 6,38·(2·z0 − 8/3) + 6,38·(z0 − 2)²] − Kp·9,52·t0³/6 = 0
     (∫₀² 6,38·z(z0 − z)dz = 6,38(2z0 − 8/3); ∫₂^z0 12,76(z0 − z)dz = 6,38(z0 − 2)²)
   → cúbica em t0; raiz positiva t0 = 5,007091 → D = 1,2·t0 = 6,008509 m;
   C = Kp·9,52·t0²/2 − Ka·[9,52·z0²/2 + 12,76 + 12,76·(z0 − 2)] = 206,619 kN/m.
   Método completo do mesmo exemplo (quártica refeita à mão no 8.4): D = 5,402679 m.

3) BLUM × COMPLETO (qual maior), ficha sem fator:
   areia seca Fp = 1: Blum 4,444100 > completo 4,016809; Fp = 2: 7,373684 > 6,684032;
   Das 9.1: 6,008509 > 5,402679;
   argila φ' = 0, c' = 40, γ 18, H 3 (caso 4 do 8.4): p = 18z acima do fundo, −26 abaixo;
     ΣM(z0): 81·(t0 + 1) − 26·t0²/2 = 0 → 13t0² − 81t0 − 81 = 0 →
     t0 = (81 + √(81² + 4·13·81))/26 = 7,107426; D Blum = 8,528911 > completo 7,625853;
     C = 26·t0 − 81 = 103,793; p_inv = 134 (constante) → C disponível = 134·0,2·t0 = 190,479.
   Sem o acréscimo (fator 1,0) a ficha de Blum = t0 = 3,703416 < 4,016809 (completo): com o
   fator 1,0 a regra 'maior' adota o COMPLETO (teste da regra nos dois sentidos).

4) FICHA IMPOSTA, Blum, modo Fp (areia seca, z_f = 4): pé imposto → t0 = D/1,2 →
   r = (z_f + t0)/t0 → Fp = Kp/(Ka·r³):
     D = 6,0: t0 = 5, r = 1,8, Fp = 9/5,832 = 1,543210;  D = 5,874286 → Fp = 1,5.
   Modo γ: γ obtido = D imposta / D(Fp = 1) = 6/4,444100 = 1,350105 (< 1,4 → Não atende); pelo
   completo seria 6/4,016809 = 1,493724 (Atende) → 'maior' adota o MENOR FS (Blum), Não atende.
   Modo Fp com D = 6,0: completo dá Fp > 1,5 (D(Fp 1,5) = 5,320930 < 6) → 'maior' adota Blum
   (1,543210).

5) TRECHO do exemplo virado CORTINA (H 3, γ 18, φ' 30°, q 10, seco; padrão ΔH 0,30 → z_f = 3,3;
   Fp 2): Blum com q no ativo (σa = Ka·(q + γz)), sem q no passivo:
     ΣM(z0): Ka·q·z0²/2 + Ka·γ·z0³/6 − (Kp/2)·γ·t0³/6 = 0 → t0 = 5,875828; z0 = 9,175828;
     D = 1,2·(z0 − 3) = 1,2·6,175828 = 7,410994 > completo 6,720213 (8.4) → 'maior' adota Blum;
     comprimento = 3 + D − 0,60 (arrasamento automático, 8.4).
   Ficha imposta 7,0 (Fp exigido 2): z0 − 3 = 7/1,2 = 5,833333 → z0 = 8,833333, t0 = 5,533333;
     Fp = (3·18·t0³/6)/(Ka·10·z0²/2 + Ka·18·z0³/6) = 1,861078 < 2 → Não atende (Blum); completo
     > 2 (D(Fp 2) = 6,720213 < 7) → 'maior': FS = 1,861078.

6) CONTRAFORÇA INSUFICIENTE com o fator 1,2 padrão (caso do revisor), seco, γ = 18, q = 0,
   Fp = 1, H = 4, ΔH = 0: areia φ' = 35° de 0 a 7 m, argila φ' = 0, c' = 25 abaixo (coesão do
   ativo desprezada, D-86; Ka = Kp = 1 na argila).
   Ka = tg²27,5° = 0,270990; Kp = tg²62,5° = 3,690172.
   Na argila (z > 7): p_sup = 1·18z − [1·18(z − 4) + 2·25] = 72 − 50 = +22 (não reverte) → z0
   fica na areia, onde vale a cúbica fechada do caso 1 (z_f = 4):
     r = (Kp/Ka)^(1/3) = 2,387982; t0 = 4/1,387982 = 2,881881; z0 = 6,881881 < 7 (confere);
     D Blum = 1,2·t0 = 3,458257; pé = 7,458257;
     C = 18·(Kp·t0²/2 − Ka·z0²/2) = 160,322 kN/m.
   Contrapressão disponível de z0 ao pé:
     areia (z0 a 7): p_inv = Kp·18z − Ka·18(z − 4) → 457,120 − 14,057 = 443,063 em z0 e 450,329
       em 7 (média · 0,118119 = 52,763) ;  argila (7 ao pé): p_inv = (18z + 50) − 18(z − 4) = 122 constante
       · 0,458257 = 55,907;
     C disponível = 52,763 + 55,907 = 108,670 < 160,322 → "Contraforça de Blum" NÃO ATENDE.
   Método completo (transição linear, D-87) no mesmo perfil, pé zp > 7:
     areia 0–7: F_s = Ka·18·49/2 − Kp·18·9/2 = −179,397;
       I_s = ∫z·p = Ka·18·343/3 − Kp·18·∫₄⁷ z(z − 4)dz = Ka·18·343/3 − 27·Kp·18 = −1235,726;
     F = F_s + 22(zp − 7); I = I_s + 11(zp² − 49); Δ = p_inv(zp) − p_sup(zp) = 122 − 22 = 100;
     g = zp·F − I + 2F²/(3Δ) = 0 → zp = 7,886476 → D completo = 3,886476 (> Blum: 'maior' adota
     o completo e o check da contraforça fica "Não aplicável").
"""
import math

import pytest
from scipy.optimize import brentq

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR

REL = 1e-4
AREIA = dict(gamma=18., phi=30., c=0., gamma_sat=None)


def _aprox(v, ref, rel=REL, abs_=1e-6):
    return v == pytest.approx(ref, rel=rel, abs=abs_)


def _seca(H=4., delta_H=0., z_max=40.):
    return PR.pressoes(H, [AREIA], delta_H=delta_H, z_max=z_max)


# ----------------------------------------------------------------------------- oráculo fechado
def _blum_areia(zf, Ka, Kp, Fp=1., g=18.):
    r = (Kp / (Fp * Ka)) ** (1 / 3)
    t0 = zf / (r - 1)
    z0 = zf + t0
    C = (Kp / Fp) * g * t0 ** 2 / 2 - Ka * g * z0 ** 2 / 2
    return t0, C


@pytest.mark.parametrize('Fp, t0, D', [(1., 3.703416, 4.444100), (1.5, 4.895238, 5.874286),
                                       (2., 6.144737, 7.373684)])
def test_areia_seca_cubica_fechada(Fp, t0, D):
    to, C = _blum_areia(4., 1 / 3, 3., Fp)
    assert _aprox(to, t0) and _aprox(1.2 * to, D)
    r = FI.ficha_blum(_seca(), seguranca='Fp', Fp=Fp)
    assert r.estado == EST.ATENDE and r.metodo == 'blum'
    e = r.eq
    assert _aprox(e.t0, to) and _aprox(e.z0, 4. + to)
    assert _aprox(r.D_necessaria, 1.2 * to)
    assert _aprox(e.C, C) and _aprox(e.R, C) and _aprox(e.F_acima, -C)
    assert abs(e.residuo_M) < 1e-6
    # ΣH: a pressão de cima até z0 + C = 0; ΣM(z0) = 0 no diagrama
    assert _aprox(e.liquida.resultante() + e.C, 0., abs_=1e-6)
    assert abs(e.liquida.momento(e.z0)) < 1e-5
    assert _aprox(r.D_sem_fator, 4.444100)
    assert _aprox(r.z_pe, 4. + 1.2 * to) and _aprox(r.comprimento, 4. + 1.2 * to)
    assert r.check['verificacao'] == FI.NOME_BLUM and r.check['estado'] == EST.ATENDE
    assert set(r.check) == {'verificacao', 'estado', 'valor', 'limite', 'detalhe', 'fonte'}


def test_areia_seca_c_numerico_a_mao():
    t0, C = _blum_areia(4., 1 / 3, 3.)
    assert _aprox(C, 9 * (3 * 13.715292 - 59.342622 / 3), rel=1e-5)
    assert _aprox(C, 192.285, rel=1e-5)


def test_areia_seca_sobreescavacao():
    t0, _ = _blum_areia(4.4, 1 / 3, 3.)
    assert _aprox(t0, 4.073758)
    assert _aprox(1.2 * (4.4 + t0 - 4.), 5.368509)
    r = FI.ficha_blum(_seca(delta_H=0.4), seguranca='Fp', Fp=1.)
    assert _aprox(r.D_necessaria, 5.368509)          # 1,2·(z0 − H), do fundo de PROJETO
    assert _aprox(r.z_pe, 9.368509) and _aprox(r.eq.t0, t0) and _aprox(r.eq.z0, 4.4 + t0)


def test_contrapressao_disponivel_no_acrescimo():
    t0, C = _blum_areia(4., 1 / 3, 3.)
    z0, zp = 4. + t0, 4. + 1.2 * t0
    Cd = (48 * z0 + 24 + 48 * zp + 24) / 2 * (zp - z0)
    assert _aprox(Cd, 304.821, rel=1e-5) and Cd > C
    r = FI.ficha_blum(_seca(), seguranca='Fp', Fp=1.)
    assert _aprox(r.eq.C_disponivel, Cd)
    ck = r.check_contraforca
    assert ck['verificacao'] == FI.NOME_CONTRAFORCA and ck['estado'] == EST.ATENDE
    assert _aprox(ck['valor'], Cd) and _aprox(ck['limite'], C)
    assert r.checks == [r.check, ck] and r.estado == EST.ATENDE
    # sem o acréscimo (fator 1,0) não sobra contrapressão: contraforça Não atende
    r1 = FI.ficha_blum(_seca(), seguranca='Fp', Fp=1., fator=1.)
    assert r1.eq.C_disponivel == 0. and _aprox(r1.D_necessaria, t0)
    assert r1.check_contraforca['estado'] == EST.NAO_ATENDE
    assert r1.check['estado'] == EST.ATENDE and r1.estado == EST.NAO_ATENDE


def test_gamma_ficha_blum():
    r = FI.ficha_blum(_seca(), seguranca='gamma_ficha', gamma_ficha=1.4)
    assert _aprox(r.D_necessaria, 6.221739) and r.eq.Fp == 1. and r.gamma_ficha == 1.4
    r = FI.ficha_blum(_seca(delta_H=0.4), seguranca='gamma_ficha', gamma_ficha=1.4)
    assert _aprox(r.D_necessaria, 7.515913)


# ----------------------------------------------------------------------------- Das Ex. 9.1
def _das_ex91():
    return PR.pressoes(5., [dict(gamma=15.9, gamma_sat=19.33, phi=32., c=0.)],
                       z_w_contido=2., z_w_escavado=2., gamma_w=9.81, z_max=30.)


def test_das_exemplo_9_1_por_blum():
    Ka = math.tan(math.radians(29)) ** 2
    Kp = math.tan(math.radians(61)) ** 2
    assert _aprox(Ka, 0.307259) and _aprox(Kp, 3.254588)

    def M(t):
        z0 = 5 + t
        return (Ka * (9.52 * z0 ** 3 / 6 + 6.38 * (2 * z0 - 8 / 3) + 6.38 * (z0 - 2) ** 2)
                - Kp * 9.52 * t ** 3 / 6)
    t0 = brentq(M, 0.1, 20., xtol=1e-12)
    z0 = 5 + t0
    C = Kp * 9.52 * t0 ** 2 / 2 - Ka * (9.52 * z0 ** 2 / 2 + 12.76 + 12.76 * (z0 - 2))
    assert _aprox(t0, 5.007091) and _aprox(1.2 * t0, 6.008509) and _aprox(C, 206.619, rel=1e-5)
    r = FI.ficha_blum(_das_ex91(), seguranca='Fp', Fp=1.)
    assert r.estado == EST.ATENDE
    assert _aprox(r.eq.t0, t0) and _aprox(r.D_necessaria, 1.2 * t0) and _aprox(r.eq.C, C)
    # comparação com o método completo (quártica de Das refeita à mão no 8.4: 5,402679)
    c = FI.ficha_completa(_das_ex91(), seguranca='Fp', Fp=1.)
    assert _aprox(c.D_necessaria, 5.402679)
    assert r.D_necessaria > c.D_necessaria


# ----------------------------------------------------------------------------- Blum × completo
@pytest.mark.parametrize('Fp, D_blum, D_comp', [(1., 4.444100, 4.016809),
                                                (2., 7.373684, 6.684032)])
def test_blum_maior_que_completo_em_areia(Fp, D_blum, D_comp):
    b = FI.ficha_blum(_seca(), seguranca='Fp', Fp=Fp)
    c = FI.ficha_completa(_seca(), seguranca='Fp', Fp=Fp)
    assert _aprox(b.D_necessaria, D_blum) and _aprox(c.D_necessaria, D_comp)
    a = FI.adotar_ficha(c, b, 'maior')
    assert a.metodo_adotado == 'blum' and _aprox(a.D_necessaria, D_blum)
    assert a.completo is c and a.blum is b
    assert a.check['verificacao'] == FI.NOME_ADOTADA and a.estado == EST.ATENDE
    assert set(a.check) == {'verificacao', 'estado', 'valor', 'limite', 'detalhe', 'fonte'}
    assert 'Completo: D = ' in a.mensagem and 'Blum: D = ' in a.mensagem


def test_argila_blum_e_contrapressao():
    t0 = (81 + math.sqrt(81 ** 2 + 4 * 13 * 81)) / 26
    assert _aprox(t0, 7.107426) and _aprox(81 * (t0 + 1) - 13 * t0 ** 2, 0., abs_=1e-9)
    pc = PR.pressoes(3., [dict(gamma=18., phi=0., c=40., gamma_sat=None)], z_max=40.)
    b = FI.ficha_blum(pc, seguranca='Fp', Fp=1.)
    assert _aprox(b.D_necessaria, 1.2 * t0) and _aprox(b.eq.C, 26 * t0 - 81)
    assert _aprox(b.eq.C_disponivel, 134 * 0.2 * t0)
    c = FI.ficha_completa(pc, seguranca='Fp', Fp=1.)
    assert _aprox(c.D_necessaria, 7.625853)
    assert FI.adotar_ficha(c, b).metodo_adotado == 'blum'


def test_regra_maior_adota_o_completo_quando_ele_e_maior():
    b = FI.ficha_blum(_seca(), seguranca='Fp', Fp=1., fator=1.)
    c = FI.ficha_completa(_seca(), seguranca='Fp', Fp=1.)
    assert _aprox(b.D_necessaria, 3.703416) and _aprox(c.D_necessaria, 4.016809)
    a = FI.adotar_ficha(c, b, 'maior')
    assert a.metodo_adotado == 'completo' and _aprox(a.D_necessaria, 4.016809)
    assert a.check['verificacao'] == FI.NOME_ADOTADA
    # a contraforça de Blum (Não atende com fator 1,0) não reprova: Blum não é o adotado
    assert b.estado == EST.NAO_ATENDE
    assert a.estado == EST.ATENDE and a.check_contraforca['estado'] == EST.NAO_APLICAVEL
    # métodos isolados
    a = FI.adotar_ficha(c, b, 'blum')
    assert a.metodo_adotado == 'blum' and a.completo is None and a.blum is b
    assert a.estado == EST.NAO_ATENDE and a.check_contraforca['estado'] == EST.NAO_ATENDE
    a = FI.adotar_ficha(c, None, 'completo')
    assert a.metodo_adotado == 'completo' and a.blum is None
    with pytest.raises(ValueError):
        FI.adotar_ficha(c, b, 'outro')
    with pytest.raises(ValueError):
        FI.adotar_ficha(c, None, 'maior')


# ----------------------------------------------------------------------------- ficha imposta
def test_ficha_imposta_blum_modo_fp():
    t0 = 6. / 1.2
    r_ = (4. + t0) / t0
    Fp = 3. / ((1 / 3) * r_ ** 3)
    assert _aprox(Fp, 1.543210)
    pc = _seca()
    r = FI.ficha_blum(pc, seguranca='Fp', Fp=2., ficha_imposta=6.)
    assert _aprox(r.FS_obtido, Fp) and r.estado == EST.NAO_ATENDE
    assert r.check['valor'] == r.FS_obtido and r.check['limite'] == 2.
    assert _aprox(r.D_adotada, 6.) and _aprox(r.D_necessaria, 7.373684)
    assert r.eq_imposta is not None and _aprox(r.eq_imposta.z_pe, 10., rel=1e-5)
    r = FI.ficha_blum(pc, seguranca='Fp', Fp=1.5, ficha_imposta=5.874286)
    assert r.FS_obtido == pytest.approx(1.5, rel=1e-4)
    # imposta dentro da sobreescavação: FS nulo
    r = FI.ficha_blum(_seca(delta_H=0.4), seguranca='Fp', Fp=2., ficha_imposta=0.3)
    assert r.FS_obtido == 0. and r.estado == EST.NAO_ATENDE


def test_ficha_imposta_maior_adota_o_menor_fs():
    pc = _seca()
    # modo γ: Blum 6/4,444100 = 1,350105; completo 6/4,016809 = 1,493724
    b = FI.ficha_blum(pc, seguranca='gamma_ficha', gamma_ficha=1.4, ficha_imposta=6.)
    c = FI.ficha_completa(pc, seguranca='gamma_ficha', gamma_ficha=1.4, ficha_imposta=6.)
    assert _aprox(b.FS_obtido, 6 / 4.444100) and b.estado == EST.NAO_ATENDE
    assert _aprox(c.FS_obtido, 1.493724) and c.estado == EST.ATENDE
    a = FI.adotar_ficha(c, b)
    assert a.metodo_adotado == 'blum' and _aprox(a.FS_obtido, 6 / 4.444100)
    assert a.estado == EST.NAO_ATENDE and a.check['estado'] == EST.NAO_ATENDE
    assert 'menor FS' in a.mensagem
    # modo Fp, exigido 1,5: Blum 1,543210 (atende), completo > 1,5
    b = FI.ficha_blum(pc, seguranca='Fp', Fp=1.5, ficha_imposta=6.)
    c = FI.ficha_completa(pc, seguranca='Fp', Fp=1.5, ficha_imposta=6.)
    assert c.FS_obtido > b.FS_obtido
    a = FI.adotar_ficha(c, b)
    assert a.metodo_adotado == 'blum' and _aprox(a.FS_obtido, 1.543210)
    assert a.estado == EST.ATENDE


# ----------------------------------------------------------------------------- sem solução
def test_sem_solucao_e_sem_empuxo_sem_excecao():
    """Argila c' = 20 (p = +14 abaixo do fundo: ΣM nunca zera) → Não atende, 'infinita';
    escavação inundada (água 10z > ativo 6z) → Não verificado (caso do 8.4)."""
    pc = PR.pressoes(3., [dict(gamma=18., phi=0., c=20., gamma_sat=None)], z_max=40.)
    b = FI.ficha_blum(pc, seguranca='Fp', Fp=1.)
    assert b.estado == EST.NAO_ATENDE and b.eq is None and 'infinita' in b.mensagem
    c = FI.ficha_completa(pc, seguranca='Fp', Fp=1.)
    a = FI.adotar_ficha(c, b)
    assert a.estado == EST.NAO_ATENDE and a.check['estado'] == EST.NAO_ATENDE
    pc = PR.pressoes(4., [dict(AREIA, gamma_sat=20.)], z_w_escavado=0., z_max=16.)
    b = FI.ficha_blum(pc, seguranca='Fp', Fp=2.)
    assert b.estado == EST.NAO_VERIFICADO and b.check['estado'] == EST.NAO_VERIFICADO
    a = FI.adotar_ficha(FI.ficha_completa(pc, seguranca='Fp', Fp=2.), b)
    assert a.estado == EST.NAO_VERIFICADO


def test_entradas_invalidas():
    pc = _seca()
    with pytest.raises(ValueError):
        FI.ficha_blum(pc, fator=0.9)
    with pytest.raises(ValueError):
        FI.ficha_blum(pc, Fp=0.8)
    with pytest.raises(ValueError):
        FI.ficha_blum(pc, seguranca='outra')


# ----------------------------------------------------------------------------- trecho
def _trecho(metodo=None, **kw):
    p = P.example()
    s = p['segments'][0]
    s['typology'] = 'CORTINA'
    s['criteria']['cortina'] = P.new_criteria_cortina_anterior()  # 8.29 (D-138): critérios anteriores fixados; oráculo intacto
    if metodo is not None:
        s['criteria']['cortina']['metodo_ficha'] = metodo
    # item 8.6: ficha_trecho trabalha por estaca armada com as larguras do tipo; os oráculos POR
    # METRO deste arquivo valem para JUSTAPOSTA (larguras iguais nos dois lados se cancelam —
    # propriedade provada em test_cortina_largura.py); a ESPACADA do exemplo está lá (caso C)
    # entrada fixada no 8.25a (D-129): viga do 8.20a, h 0,65 — os oráculos deste arquivo usam z_cabeça 0,65
    s['cortina']['viga'] = P.new_cortina_820a()['viga']
    s['cortina'].update(tipo='JUSTAPOSTA', s=0.60)
    s['cortina'].update(kw)
    return P.validate(p)['segments'][0]


def _t0_trecho():
    Ka, g, q, zf = 1 / 3, 18., 10., 3.3
    return brentq(lambda t: Ka * q * (zf + t) ** 2 / 2 + Ka * g * (zf + t) ** 3 / 6
                  - 1.5 * g * t ** 3 / 6, 0.01, 50., xtol=1e-12)


def test_trecho_padrao_maior_adota_blum_e_guarda_os_dois():
    t0 = _t0_trecho()
    assert _aprox(t0, 5.875828)
    D = 1.2 * (3.3 + t0 - 3.)
    assert _aprox(D, 7.410994)
    s = _trecho()                                    # padrão 'maior'
    assert s['criteria']['cortina']['metodo_ficha'] == 'maior'
    r = FI.ficha_trecho(s)
    assert isinstance(r, FI.FichaAdotada) and r.metodo == 'maior'
    assert r.metodo_adotado == 'blum' and r.estado == EST.ATENDE
    assert _aprox(r.D_necessaria, D) and _aprox(r.blum.D_necessaria, D)
    assert _aprox(r.completo.D_necessaria, 6.720213)
    # arrasamento automático = topo − h da viga padrão (0,65 desde o item 8.20a, D-111; era 0,60)
    assert _aprox(r.comprimento, 3. + D - 0.65) and _aprox(r.z_cabeca, 0.65)
    assert r.check['verificacao'] == FI.NOME_ADOTADA
    assert r.check_contraforca['estado'] == EST.ATENDE and len(r.checks) == 2


def test_trecho_metodo_escolhido():
    t0 = _t0_trecho()
    r = FI.ficha_trecho(_trecho('completo'))
    assert r.metodo_adotado == 'completo' and r.blum is None
    assert _aprox(r.D_necessaria, 6.720213)
    r = FI.ficha_trecho(_trecho('blum'))
    assert r.metodo_adotado == 'blum' and r.completo is None
    assert _aprox(r.D_necessaria, 1.2 * (0.3 + t0))


def test_trecho_ficha_imposta_maior():
    z0 = 3. + 7. / 1.2
    t0 = z0 - 3.3
    Fp = (3 * 18 * t0 ** 3 / 6) / ((1 / 3) * 10 * z0 ** 2 / 2 + (1 / 3) * 18 * z0 ** 3 / 6)
    assert _aprox(z0, 8.833333) and _aprox(Fp, 1.861078)
    r = FI.ficha_trecho(_trecho(ficha_modo='imposta', ficha=7.))
    assert r.metodo_adotado == 'blum' and _aprox(r.FS_obtido, Fp)
    assert r.completo.FS_obtido > 2. and r.completo.estado == EST.ATENDE
    assert r.estado == EST.NAO_ATENDE and _aprox(r.D_adotada, 7.)
    assert _aprox(r.comprimento, 3. + 7. - 0.65)          # h da viga padrão 0,65 (8.20a; era 0,60)


# ----------------------------------------------------------------------------- contraforça (revisor)
AREIA35 = dict(thickness=7., gamma=18., phi=35., c=0., gamma_sat=None)
ARGILA25 = dict(thickness=None, gamma=18., phi=0., c=25., gamma_sat=None)


def _oraculo_revisor():
    Ka = math.tan(math.radians(27.5)) ** 2
    Kp = math.tan(math.radians(62.5)) ** 2
    t0 = 4. / ((Kp / Ka) ** (1 / 3) - 1)
    z0, pe = 4. + t0, 4. + 1.2 * t0
    C = 18. * (Kp * t0 ** 2 / 2 - Ka * z0 ** 2 / 2)
    p_areia = lambda z: Kp * 18. * z - Ka * 18. * (z - 4.)
    Cd = (p_areia(z0) + p_areia(7.)) / 2 * (7. - z0) + 122. * (pe - 7.)
    Fs = Ka * 18. * 49 / 2 - Kp * 18. * 9 / 2
    Is = Ka * 18. * 343 / 3 - 27 * Kp * 18.

    def g(zp):
        F = Fs + 22. * (zp - 7.)
        return zp * F - (Is + 11. * (zp ** 2 - 49.)) + 2 * F ** 2 / 300.
    zp = brentq(g, 7.0001, 12., xtol=1e-12)
    return dict(Ka=Ka, Kp=Kp, t0=t0, z0=z0, D=1.2 * t0, C=C, Cd=Cd, Fs=Fs, Is=Is,
                D_comp=zp - 4.)


def test_contraforca_insuficiente_com_fator_padrao():
    o = _oraculo_revisor()
    assert _aprox(o['Ka'], 0.270990) and _aprox(o['Kp'], 3.690172)
    assert _aprox(o['t0'], 2.881881) and o['z0'] < 7.
    assert _aprox(o['D'], 3.458257) and _aprox(o['C'], 160.322, rel=1e-5)
    assert _aprox(o['Cd'], 108.670, rel=1e-5) and o['Cd'] < o['C']
    assert _aprox(o['Fs'], -179.397, rel=1e-5) and _aprox(o['Is'], -1235.726, rel=1e-5)
    assert _aprox(o['D_comp'], 3.886476)
    pc = PR.pressoes(4., [AREIA35, ARGILA25], z_max=30.)
    b = FI.ficha_blum(pc, seguranca='Fp', Fp=1.)
    assert _aprox(b.D_necessaria, o['D']) and _aprox(b.eq.C, o['C'])
    assert _aprox(b.eq.C_disponivel, o['Cd'])
    ck = b.check_contraforca
    assert ck['estado'] == EST.NAO_ATENDE and ck['verificacao'] == 'Contraforça de Blum'
    assert _aprox(ck['valor'], o['Cd']) and _aprox(ck['limite'], o['C'])
    assert set(ck) == {'verificacao', 'estado', 'valor', 'limite', 'detalhe', 'fonte'}
    assert b.check['estado'] == EST.ATENDE and b.estado == EST.NAO_ATENDE
    c = FI.ficha_completa(pc, seguranca='Fp', Fp=1.)
    assert _aprox(c.D_necessaria, o['D_comp'])
    # 'maior': adota o completo (maior ficha) e a contraforça não reprova
    a = FI.adotar_ficha(c, b, 'maior')
    assert a.metodo_adotado == 'completo' and a.estado == EST.ATENDE
    assert a.check_contraforca['estado'] == EST.NAO_APLICAVEL
    assert EST.pior_estado(ck_['estado'] for ck_ in a.checks) == EST.ATENDE
    # 'blum': reprova pela contraforça
    a = FI.adotar_ficha(None, b, 'blum')
    assert a.estado == EST.NAO_ATENDE
    assert EST.pior_estado(ck_['estado'] for ck_ in a.checks) == EST.NAO_ATENDE


def test_contraforca_com_ficha_imposta():
    """Regra (D-88): a contraforça é verificada no equilíbrio de Blum de PROJETO (Fp exigido; no
    modo γ, Fp = 1) com o pé desse equilíbrio, limitado ao pé imposto se este for menor; o
    comprimento imposto excedente não é creditado (conservador).
    a) Perfil do revisor, modo Fp (exigido 1,0), imposta 3,458258 ≈ D de Blum: Fp obtido ≈ 1,
       ficha atende, contraforça 108,670 < 160,322 → Não atende. Modo γ (γ = 1,0), imposta 3,9:
       γ obtido 1,128 atende, contraforça idem (pé limitado ao de Blum) → Não atende.
    b) Areia seca φ' 30°, modo Fp exigido 1,5, imposta 6,0 (Fp obtido 1,543210 >= 1,5):
       equilíbrio de projeto Fp = 1,5 (caso 1): t0 = 4,895238, z0 = 8,895238, pé = 4 + 1,2·t0 =
       9,874286 (< 10, o imposto); C = (3/1,5)·18·t0²/2 − (1/3)·18·z0²/2 = 431,340 − 237,376 =
       193,965; p_inv = 54z/1,5 − 18(z − 4)/3 = 30z + 24 (o ativo do lado escavado não é dividido
       por Fp) → ∫ de z0 ao pé = (30·(z0 + pé)/2 + 24)·(pé − z0) = 305,543·0,979048
       = 299,141 >= C: Atende."""
    o = _oraculo_revisor()
    pc = PR.pressoes(4., [AREIA35, ARGILA25], z_max=30.)
    b = FI.ficha_blum(pc, seguranca='Fp', Fp=1., ficha_imposta=o['D'] + 1e-6)
    assert b.FS_obtido == pytest.approx(1., rel=1e-4) and b.check['estado'] == EST.ATENDE
    assert b.check_contraforca['estado'] == EST.NAO_ATENDE
    assert _aprox(b.check_contraforca['valor'], o['Cd'], rel=1e-5)
    assert b.estado == EST.NAO_ATENDE
    g = FI.ficha_blum(pc, seguranca='gamma_ficha', gamma_ficha=1., ficha_imposta=3.9)
    assert g.check['estado'] == EST.ATENDE and g.check_contraforca['estado'] == EST.NAO_ATENDE
    assert _aprox(g.check_contraforca['valor'], o['Cd'], rel=1e-5)
    t0 = 4. / (6 ** (1 / 3) - 1)
    z0, pe = 4. + t0, 4. + 1.2 * t0
    C = 2 * 18 * t0 ** 2 / 2 - 18 * z0 ** 2 / 6
    Cd = (30 * (z0 + pe) / 2 + 24) * (pe - z0)
    assert _aprox(C, 193.965, rel=1e-5) and _aprox(Cd, 299.141, rel=1e-5)
    s_ = FI.ficha_blum(_seca(), seguranca='Fp', Fp=1.5, ficha_imposta=6.)
    assert _aprox(s_.FS_obtido, 1.543210)
    ck = s_.check_contraforca
    assert ck['estado'] == EST.ATENDE and s_.estado == EST.ATENDE
    assert _aprox(ck['valor'], Cd) and _aprox(ck['limite'], C)
