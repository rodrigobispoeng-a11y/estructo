"""Item 8.7: esforços M(z), V(z) na estaca da cortina em balanço; Mmáx, Vmáx; Mk/Vk pela D-67 e
valores de cálculo com γf (D-90).

Oráculos independentes — contas À MÃO escritas aqui (só `math`); nenhum valor impresso de livro é
usado (os de Das, 7ª ed., Ex. 9.1, foram transcritos de memória — D-87 hip. 8 — e não entram).
Convenções (D-83, D-86, D-87): z do topo do terreno contido, para baixo; p > 0 empurra para a
escavação; V(z) = ∫₀ᶻ p; M(z) = ∫₀ᶻ p·(z − ζ) dζ (> 0 traciona a face do lado contido).

FONTE DA FÓRMULA FECHADA (Das, B. M., *Principles of Foundation Engineering*, 7ª ed., cap. 9,
"Cantilever sheet piling penetrating sandy soil", momento máximo): o cortante é nulo a z' abaixo do
ponto de pressão nula E (a = σ'2/(γ'(Kp − Ka)) abaixo do fundo), com
    P = ½·z'²·(Kp − Ka)·γ'   →   z' = √(2P/((Kp − Ka)·γ')),
    Mmáx = P·(z̄ + z') − [½·γ'·z'²·(Kp − Ka)]·(z'/3),
P = resultante da pressão líquida acima de E e z̄ = braço de P acima de E. (Fórmula deduzida de
novo abaixo — é só o equilíbrio do trecho de 0 ao ponto de cortante nulo.)

CASO A — areia seca homogênea, por metro: H = 5, γ = 18, φ' = 30° (Ka = 1/3, Kp = 3), sem q, sem
  ΔH, sem água.
  A.1 Fp = 1 (passivo pleno): σ'2 = Ka·γ·H = 30 kPa; a = 30/(18·(3 − 1/3)) = 30/48 = 0,625 m;
    P = ½·30·5 + ½·30·0,625 = 75 + 9,375 = 84,375 kN/m;
    E a 5,625 m; braços acima de E: triângulo 0–5 (centróide 10/3) → 5,625 − 3,333333 = 2,291667;
    triângulo 5–5,625 (centróide 5 + 0,625/3) → 0,416667; z̄ = (75·2,291667 + 9,375·0,416667)/
    84,375 = 175,78125/84,375 = 2,083333 m;
    z' = √(2·84,375/48) = √3,515625 = 1,875 m → z(Mmáx) = 5,625 + 1,875 = 7,5 m;
    Mmáx = 84,375·(2,083333 + 1,875) − ½·48·1,875²·(1,875/3) = 333,984375 − 52,734375
         = 281,25 kN·m/m.
    Conferência por outra via: acima do ponto de cortante nulo p = Ka·γ·z − Kp·γ·(z − H) (z > H);
    V = γ[Ka·z² − Kp·(z − H)²]/2 = 0 → z·(√Kp − √Ka) = √Kp·H → z = 1,732051·5/1,154701 = 7,5;
    M = γ[Ka·z³ − Kp·(z − H)³]/6 = 3·(421,875/3 − 3·15,625) = 3·(140,625 − 46,875) = 281,25. ✓
    Cortante máximo ACIMA do Mmáx = V no ponto de pressão nula E = P = 84,375 kN/m.
  A.2 Fp = 2 (Kp/Fp = 1,5; D-67 caso (a)): a = 30/(18·(1,5 − 1/3)) = 30/21 = 1,428571;
    P = ½·30·6,428571 = 96,428571; z̄ = (75·(6,428571 − 10/3) + 21,428571·(1,428571·2/3))/96,428571
    = (232,142857 + 20,408163)/96,428571 = 2,619048; z' = √(2·96,428571/21) = 3,030458;
    Mmáx = 96,428571·(2,619048 + 3,030458) − ½·21·3,030458²·3,030458/3 = 544,773 − 97,407
         = 447,366 kN·m/m em z = 6,428571 + 3,030458 = 9,459029 m.
    D-67: Mk = max(447,366 (Fp = 2); 281,25 (Fp = 1, ficha adotada)) = 447,366 — governa o
    passivo reduzido.
  A.3 Blum com Fp = 1 (D-88): ΣM(z0) = γ[Ka·z0³ − Kp·(z0 − H)³]/6 = 0 → (z0 − H)/z0 = (Ka/Kp)^(1/3)
    = (1/9)^(1/3) = 0,480750 → z0 = 5/0,519250 = 9,629270 m;
    C = −V(z0⁻) = −γ[Ka·z0² − Kp·(z0 − H)²]/2 = −9·(30,907580 − 64,290609) = 300,445 kN/m;
    acima de z0 a pressão é a mesma de A.1 → Mmáx = 281,25 em 7,5 (7,5 < z0); V salta de −C a 0
    em z0; abaixo, V = M = 0; Vk = C = 300,445 kN/m (abaixo do Mmáx), 84,375 acima.

CASO B — ESPACADA por estaca (D-68, D-89): mesmo solo, D = 0,60, s = 1,50 → ativo na largura s,
  passivo em D: p_estaca = s·[Ka·γ·z − (Kp·D/s)·γ·(z − H)] → problema por metro com Kp_ef =
  3·0,6/1,5 = 1,2, vezes s (dedução 2 de test_cortina_largura.py).
  Fp = 1: a = 30/(18·(1,2 − 1/3)) = 1,923077; P = ½·30·6,923077 = 103,846154; z̄ = (75·(6,923077 −
  3,333333) + 28,846154·1,282051)/103,846154 = 2,948718; z' = √(2·103,846154/15,6) = 3,648782;
  z(Mmáx) = 10,571859; Mmáx_metro-equiv = 103,846154·(2,948718 + 3,648782) − ½·15,6·3,648782²·
  3,648782/3 = 685,125 − 126,304 = 558,821 → por estaca = 1,5·558,821 = 838,231 kN·m/estaca;
  por metro de cortina = ÷ s = 558,821 kN·m/m.

CASO C — trecho do exemplo virado CORTINA (JUSTAPOSTA D 0,60, s 0,60; H 3, γ 18, φ' 30°, q 10,
  seco; ΔH 0,30 → z_f = 3,3; Fp 2): acima do cortante nulo, por metro,
  p = (10 + 18z)/3 − (3/2)·18·(z − 3,3);
  V = 10z/3 + 3z² − 13,5·(z − 3,3)² = 0 → 10,5z² − 92,433333z + 147,015 = 0;
  Δ = 92,433333² − 4·10,5·147,015 = 8543,920 − 6174,630 = 2369,291 → z = (92,433333 + 48,675362)/21
  = 6,719462 m (a outra raiz, 2,08, fica acima do fundo e não é troca de sinal);
  M = 5z²/3 + z³ − 4,5·(z − 3,3)³ = 75,253 + 303,388 − 179,920 = 198,721 kN·m/m;
  por estaca (b = 0,6): 119,233 kN·m/estaca. γf = max(γ do empuxo 1,4; γq 1,4 (q > 0)) = 1,4 →
  Md = 1,4·119,233 = 166,926 kN·m/estaca.
"""
import math

import pytest

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import largura as LG
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR
from estructo.fundacoes.cortinas.motor.cortina.pressoes import Diagrama

REL = 2e-4
AREIA = dict(gamma=18., phi=30., c=0., gamma_sat=None)
Ka, Kp, G, H = 1 / 3, 3., 18., 5.


def _aprox(v, ref, rel=REL, abs_=1e-6):
    return v == pytest.approx(ref, rel=rel, abs=abs_)


# ----------------------------------------------------------------------------- oráculos à mão
def _das_mmax(Kp_, Ka_=Ka, g=G, H_=H):
    """Fórmula fechada de Das (cap. 9) para areia seca homogênea, sem q (ver cabeçalho)."""
    s2 = Ka_ * g * H_
    a = s2 / (g * (Kp_ - Ka_))
    P_ = s2 * H_ / 2 + s2 * a / 2
    E = H_ + a
    zb = (s2 * H_ / 2 * (E - 2 * H_ / 3) + s2 * a / 2 * (2 * a / 3)) / P_
    zl = math.sqrt(2 * P_ / (g * (Kp_ - Ka_)))
    M = P_ * (zb + zl) - 0.5 * g * zl ** 2 * (Kp_ - Ka_) * zl / 3
    return dict(a=a, P=P_, zb=zb, zl=zl, z=E + zl, M=M)


def _pc(H_=H, z_max=60.):
    return PR.pressoes(H_, [AREIA], z_max=z_max)


def test_oraculos_a_mao_conferem():
    o1, o2, ob = _das_mmax(3.), _das_mmax(1.5), _das_mmax(1.2)
    assert _aprox(o1['P'], 84.375) and _aprox(o1['zb'], 2.083333) and _aprox(o1['zl'], 1.875)
    assert _aprox(o1['z'], 7.5) and _aprox(o1['M'], 281.25)
    # outra via: V = 0 → z = √Kp·H/(√Kp − √Ka)
    z = math.sqrt(3) * 5 / (math.sqrt(3) - math.sqrt(1 / 3))
    assert _aprox(z, 7.5) and _aprox(G * (Ka * z ** 3 - 3 * (z - 5) ** 3) / 6, 281.25)
    assert _aprox(o2['z'], 9.459029) and _aprox(o2['M'], 447.366)
    assert _aprox(ob['z'], 10.571859) and _aprox(ob['M'], 558.821)


# ----------------------------------------------------------------------------- integração exata
def test_curvas_balanco_triangular_e_forca():
    """Balanço livre no topo com p = 6·z (kN/m²) de 0 a 4: V(4) = 6·16/2 = 48; M(4) = 6·64/6 = 64;
    com força concentrada −48 em z = 4 (reação), V(4⁺) = 0. Força de 10 em z = 1 sobre p nulo de
    0 a 3: V = 10 abaixo de 1; M(3) = 10·2 = 20."""
    c = ES.curvas(Diagrama.de_pontos([(0., 0.), (4., 24.)]), forcas=((4., -48.),))
    assert _aprox(c.V(4., 'acima'), 48.) and _aprox(c.V(4., 'abaixo'), 0.)
    assert _aprox(c.M(4.), 64.) and _aprox(c.M(2.), 6 * 8 / 6)
    c2 = ES.curvas(Diagrama.nulo(0., 3.), forcas=((1., 10.),))
    assert _aprox(c2.V(1., 'acima'), 0.) and _aprox(c2.V(1., 'abaixo'), 10.)
    assert _aprox(c2.M(3.), 20.) and _aprox(c2.M(0.5), 0.)
    # prolongamento com pressão nula
    c3 = ES.curvas(Diagrama.de_pontos([(0., 0.), (4., 24.)]), z_fim=6.)
    assert _aprox(c3.V(6.), 48.) and _aprox(c3.M(6.), 64. + 48. * 2)


# ----------------------------------------------------------------------------- caso A
def test_das_areia_seca_fp1_mmax():
    """A.1: γ da ficha = 1,0 (Fp = 1, pé adotado = pé de equilíbrio) → Mk = 281,25 em z = 7,5;
    Vk acima do Mmáx = P = 84,375; equilíbrio: V(pé) = M(pé) = 0."""
    o = _das_mmax(3.)
    f = FI.ficha_completa(_pc(), seguranca='gamma_ficha', gamma_ficha=1.0)
    e = ES.esforcos(f, gamma_f=1.4, pc=_pc())
    assert e.estado == EST.ATENDE and e.unidade == 'metro' and e.estaca is None
    assert _aprox(e.Mk, o['M']) and _aprox(e.z_Mmax, o['z'], abs_=1e-4)
    assert _aprox(e.metro['Vk_acima'], o['P'])
    pr = e.caso('projeto')
    assert pr.Mmax > 0                                    # traciona o lado contido
    assert abs(pr.V_pe) < 1e-6 and abs(pr.M_pe) < 1e-5
    # Vk = R do equilíbrio (no ponto de rotação, abaixo do Mmáx; V(z0) = −R)
    assert _aprox(e.Vk, f.eq.R) and _aprox(pr.z_Vmax, f.eq.z0, abs_=1e-6)
    assert _aprox(e.metro['Vk_abaixo'], f.eq.R)
    assert _aprox(e.Md, 1.4 * o['M']) and _aprox(e.Vd, 1.4 * f.eq.R)
    # listas: z crescente, M(Mmáx) presente, V e M nulos no topo
    assert e.metro['z'][0] == 0. and e.metro['M'][0] == 0. and e.metro['V'][0] == 0.
    assert all(b >= a for a, b in zip(e.metro['z'], e.metro['z'][1:]))
    assert max(abs(m) for m in e.metro['M']) == pytest.approx(o['M'], rel=REL)
    # cortante nulo no ponto do Mmáx
    assert abs(pr.curvas.V(pr.z_Mmax)) < 1e-6


def test_das_areia_seca_fp2_governa_passivo_reduzido():
    """A.2 e D-67: Fp = 2 → Mk = 447,366 em 9,459 (projeto); caso pleno = 281,25."""
    o2, o1 = _das_mmax(1.5), _das_mmax(3.)
    pc = _pc()
    f = FI.ficha_completa(pc, seguranca='Fp', Fp=2.)
    e = ES.esforcos(f, gamma_f=1.4, pc=pc)
    assert e.caso_M == 'projeto'
    assert _aprox(e.Mk, o2['M']) and _aprox(e.z_Mmax, o2['z'], abs_=1e-4)
    assert _aprox(e.caso('pleno').Mk, o1['M']) and _aprox(e.caso('pleno').z_Mmax, 7.5, abs_=1e-4)
    # (b2) pé fixo no adotado: equilibrado e admissível; Mk >= o de equilíbrio-limite (b1)
    b2 = e.caso('pleno_pe_fixo')
    assert b2 is not None and abs(b2.V_pe) < 1e-6 and abs(b2.M_pe) < 1e-5
    assert b2.Mk >= o1['M'] * (1 - 1e-6) and b2.Mk < o2['M']
    assert _aprox(e.Md, 1.4 * o2['M'])
    for c in e.casos:
        assert abs(c.V_pe) < 1e-6 and abs(c.M_pe) < 1e-5


def test_blum_mmax_acima_de_z0_e_contraforca():
    """A.3: Blum Fp = 1 → Mmáx 281,25 em 7,5 (acima de z0 = 9,629270); V salta de −C a 0 em z0;
    Vk = C = 300,445 abaixo do Mmáx; abaixo de z0, V = M = 0 até o pé."""
    r = (1 / 9) ** (1 / 3)
    z0 = 5 / (1 - r)
    C = -G * (Ka * z0 ** 2 - 3 * (z0 - 5) ** 2) / 2
    assert _aprox(z0, 9.629270) and _aprox(C, 300.445)
    pc = _pc()
    f = FI.ficha_blum(pc, seguranca='gamma_ficha', gamma_ficha=1.0)
    e = ES.esforcos(f, gamma_f=1.4)
    pr = e.caso('projeto')
    assert _aprox(pr.Mk, 281.25) and _aprox(pr.z_Mmax, 7.5, abs_=1e-4) and pr.z_Mmax < z0
    assert _aprox(e.Vk, C) and _aprox(e.z_Vmax, z0, abs_=1e-6)
    assert _aprox(pr.curvas.V(z0, 'acima'), -C) and abs(pr.curvas.V(z0, 'abaixo')) < 1e-6
    assert _aprox(pr.Vmax_acima, 84.375) and _aprox(pr.Vmax_abaixo, C)
    assert abs(pr.curvas.M(z0)) < 1e-5
    zpe = 5 + 1.2 * (z0 - 5)
    assert _aprox(pr.z_pe, zpe)
    zm = (z0 + zpe) / 2
    assert abs(pr.curvas.V(zm)) < 1e-9 and abs(pr.curvas.M(zm)) < 1e-5
    # z0 aparece duas vezes nas listas (V antes e depois do salto)
    i = [k for k, z in enumerate(pr.z) if abs(z - z0) < 1e-9]
    assert len(i) == 2 and _aprox(pr.V[i[0]], -C) and abs(pr.V[i[1]]) < 1e-6


def test_blum_fp2_mmax_igual_ao_completo():
    """Mmáx fica acima da inversão nos dois métodos → mesmo Mmáx (A.2) com Fp = 2."""
    pc = _pc()
    eb = ES.esforcos(FI.ficha_blum(pc, Fp=2.), pc=pc)
    assert _aprox(eb.Mk, _das_mmax(1.5)['M']) and eb.caso_M == 'projeto'


# ----------------------------------------------------------------------------- caso B
def test_espacada_por_estaca_igual_kp_efetivo_vezes_s():
    """B: ESPACADA D 0,60, s 1,50 → Mk por estaca = 1,5·558,821 = 838,231; por metro 558,821."""
    o = _das_mmax(1.2)
    # passivo em D, sem ganho 3D (escolha explícita — item 8.10a; oráculo inalterado)
    lg = LG.larguras(dict(tipo='ESPACADA', D=0.6, s=1.5, D_primaria=None), 1.5, 'nenhum')
    pe = LG.por_estaca(_pc(), lg)
    f = FI.ficha_completa(pe, seguranca='gamma_ficha', gamma_ficha=1.0)
    e = ES.esforcos(f, gamma_f=1.4, pc=pe)
    assert e.unidade == 'estaca' and _aprox(e.espacamento_armadas, 1.5)
    assert _aprox(e.estaca['Mk'], 1.5 * o['M']) and _aprox(e.estaca['Mk'], 838.231)
    assert _aprox(e.metro['Mk'], o['M']) and _aprox(e.z_Mmax, o['z'], abs_=1e-4)
    assert _aprox(e.estaca['Vk_acima'], 1.5 * o['P'])
    assert _aprox(e.estaca['Md'], 1.4 * 1.5 * o['M']) and _aprox(e.metro['Md'], 1.4 * o['M'])
    assert _aprox(e.Mk, e.estaca['Mk'])
    assert _aprox(e.metro['M'][-1] * 1.5, e.estaca['M'][-1], abs_=1e-6)
    with pytest.raises(ValueError):
        ES.esforcos(f, pc=_pc())                 # pressões por metro com ficha por estaca


def test_secante_por_metro_divide_por_2s():
    """SECANTE (D-70): larguras 2·s iguais → por estaca = 2s × por metro; por metro de novo = o
    por metro (A.1)."""
    lg = LG.larguras(dict(tipo='SECANTE', D=0.6, s=0.45, D_primaria=0.6), 0.45)
    pe = LG.por_estaca(_pc(), lg)
    e = ES.esforcos(FI.ficha_completa(pe, seguranca='gamma_ficha', gamma_ficha=1.0), pc=pe)
    assert _aprox(e.estaca['Mk'], 0.9 * 281.25) and _aprox(e.metro['Mk'], 281.25)


# ----------------------------------------------------------------------------- D-67 (b2)
def test_pe_fixo_no_pe_de_equilibrio_reproduz_o_equilibrio():
    """Com o pé fixo no pé do equilíbrio-limite Fp = 1 a mobilização é plena (Δ' = Δ) e o
    diagrama é o do método completo; pé mais longo → Δ' < Δ, ΣH = ΣM = 0."""
    pc = _pc()
    eq = FI.equilibrio(pc, 1.)
    pf = ES.equilibrio_pe_fixo(pc, eq.z_pe)
    assert _aprox(pf.delta, pf.delta_max) and _aprox(pf.h, eq.h) and _aprox(pf.z_t, eq.z_t)
    pf2 = ES.equilibrio_pe_fixo(pc, eq.z_pe + 2.)
    assert pf2.delta < pf2.delta_max
    assert abs(pf2.residuo_H) < 1e-6 and abs(pf2.residuo_M) < 1e-5
    assert ES.equilibrio_pe_fixo(pc, eq.z_pe - 0.5) is None     # pé curto: inadmissível


def test_gamma_da_ficha_casos_coincidem_e_b2_so_informa():
    """Modo γ (1,4): (a) = (b1) (Fp = 1) → Mk = 281,25 em 7,5 (A.1). O caso (b2), pé fixo 1,4×
    mais longo, sai na lista de casos mas NÃO governa (D-90 hip. 5, revisão do 8.7)."""
    pc = _pc()
    f = FI.ficha_completa(pc, seguranca='gamma_ficha', gamma_ficha=1.4)
    e = ES.esforcos(f, pc=pc)
    assert e.caso('pleno') is None and e.caso('pleno_pe_fixo') is not None
    assert _aprox(e.Mk, 281.25) and e.caso_M == 'projeto' and _aprox(e.z_Mmax, 7.5, abs_=1e-4)
    assert e.caso('projeto').z_pe == pytest.approx(f.z_pe)       # vai até o pé adotado


def test_b2_nao_governa_ficha_longa_imposta():
    """Ficha imposta longa (25 m, modo γ): o (b2) cresce com o pé (artefato da distribuição
    admissível mínima — não é limite superior) e passa de 281,25, mas Mk continua o de A.1
    (281,25, Das com Kp pleno), pois só (a) e (b1) governam (D-90 hip. 5)."""
    pc = _pc()
    f = FI.ficha_completa(pc, seguranca='gamma_ficha', gamma_ficha=1.4, ficha_imposta=25.)
    e = ES.esforcos(f, pc=pc)
    b2 = e.caso('pleno_pe_fixo')
    assert b2 is not None and b2.Mk > 1.1 * 281.25
    assert _aprox(e.Mk, 281.25) and e.caso_M != 'pleno_pe_fixo' and e.caso_V != 'pleno_pe_fixo'


# ----------------------------------------------------------------------------- regra 'maior'
def test_maior_envoltoria_dos_dois_metodos_com_completo_adotado():
    """D-90 hip. 8 (revisão do 8.7): com a regra 'maior' Vk é a envoltória dos dois métodos
    calculados. Areia A (Fp = 1, γ 1,0): completo e Blum calculados; força-se o completo como o
    adotado (o 1,2 de Blum faz Blum governar a ficha em areia) → Vk = C de Blum = 300,445 (A.3,
    à mão), não o cortante do completo; Mk = 281,25 (A.1; mesmo p_sup nos dois)."""
    from dataclasses import replace
    pc = _pc()
    c = FI.ficha_completa(pc, seguranca='gamma_ficha', gamma_ficha=1.0)
    b = FI.ficha_blum(pc, seguranca='gamma_ficha', gamma_ficha=1.0)
    a = FI.adotar_ficha(c, b, 'maior')
    assert a.metodo_adotado == 'blum'
    ac = replace(a, metodo_adotado='completo', adotada=c)
    e = ES.esforcos(ac)
    assert e.caso('projeto_blum') is not None
    assert _aprox(e.Vk, 300.445) and e.caso_V == 'projeto_blum'
    assert _aprox(e.Mk, 281.25)
    assert e.caso('projeto').Vk < 300.445 * 0.9          # o completo sozinho daria menos
    # sem a regra 'maior' (só o completo) não há envoltória
    e1 = ES.esforcos(FI.adotar_ficha(c, None, 'completo'))
    assert e1.caso('projeto_blum') is None and e1.Vk < 300.445 * 0.9
    # Blum adotado naturalmente: Vk = C também
    assert _aprox(ES.esforcos(a).Vk, 300.445)


AREIA35 = dict(thickness=7., gamma=18., phi=35., c=0., gamma_sat=None)
ARGILA25 = dict(thickness=None, gamma=18., phi=0., c=25., gamma_sat=None)


def test_maior_completo_adotado_de_fato_inclui_C_de_blum():
    """Perfil areia φ' 35° até 7 m sobre argila φ' = 0, c' 25, H 4, Fp 1 (test_cortina_blum.py,
    D-88 hip. 7): o completo é adotado (ficha 3,886 > 3,458). C de Blum à mão:
    Ka = tg²27,5° = 0,270990, Kp = tg²62,5° = 3,690172; t0 = 4/((Kp/Ka)^(1/3) − 1) = 2,881881;
    z0 = 6,881881; C = 18·(Kp·t0²/2 − Ka·z0²/2) = 160,322 kN/m. Vk >= C e o caso de Blum está
    na envoltória."""
    Ka_ = math.tan(math.radians(27.5)) ** 2
    Kp_ = math.tan(math.radians(62.5)) ** 2
    t0 = 4. / ((Kp_ / Ka_) ** (1 / 3) - 1)
    z0 = 4. + t0
    C = 18. * (Kp_ * t0 ** 2 / 2 - Ka_ * z0 ** 2 / 2)
    assert _aprox(t0, 2.881881) and _aprox(C, 160.322, rel=1e-5)
    pc = PR.pressoes(4., [AREIA35, ARGILA25], z_max=30.)
    a = FI.adotar_ficha(FI.ficha_completa(pc, Fp=1.), FI.ficha_blum(pc, Fp=1.), 'maior')
    assert a.metodo_adotado == 'completo'
    e = ES.esforcos(a, pc=pc)
    assert _aprox(e.caso('projeto_blum').Vk, C, rel=1e-5)
    assert e.Vk >= C * (1 - 1e-9) and e.Vk >= e.caso('projeto').Vk
    assert e.Mk >= e.caso('projeto_blum').Mk


# ----------------------------------------------------------------------------- trecho e γf
def _trecho(**crit):
    p = P.example()
    s = p['segments'][0]
    s['typology'] = 'CORTINA'
    s['criteria']['cortina'] = P.new_criteria_cortina_anterior()  # 8.29 (D-138): critérios anteriores fixados; oráculo intacto
    s['criteria']['cortina']['origem_Mk_Vk'] = 'A'   # 8.34 (D-146): Mk pela D-67 (opção A); oráculo intacto
    s['cortina'].update(tipo='JUSTAPOSTA', s=0.60)
    s['criteria'].update(crit)
    return P.validate(p)['segments'][0]


def test_trecho_exemplo_mmax_e_gamma_f():
    """C: Mk por estaca = 0,6·198,721 = 119,233; Md = 1,4·Mk (γ do empuxo e γq = 1,4)."""
    z = (92.433333 + math.sqrt(92.433333 ** 2 - 4 * 10.5 * 147.015)) / 21
    Mm = 5 * z * z / 3 + z ** 3 - 4.5 * (z - 3.3) ** 3
    assert _aprox(z, 6.719462) and _aprox(Mm, 198.721, rel=1e-5)
    s = _trecho()
    e = ES.esforcos_trecho(s)
    assert e.unidade == 'estaca' and e.caso_M == 'projeto'
    assert _aprox(e.estaca['Mk'], 0.6 * Mm) and _aprox(e.metro['Mk'], Mm)
    assert _aprox(e.z_Mmax, z, abs_=1e-4)
    assert e.gamma_f == 1.4 and _aprox(e.estaca['Md'], 1.4 * 0.6 * Mm)
    assert _aprox(e.estaca['Md'], 166.926, rel=1e-4)
    for c in e.casos:
        assert abs(c.V_pe) < 1e-6 and abs(c.M_pe) < 1e-5
    # γ do empuxo 1,5 (NBR 8681, empuxo separado) → γf = 1,5
    e15 = ES.esforcos_trecho(_trecho(gamma_earth=1.5))
    assert e15.gamma_f == 1.5 and _aprox(e15.estaca['Md'], 1.5 * e15.estaca['Mk'])
    assert _aprox(e15.estaca['Vd'], 1.5 * e15.estaca['Vk'])


def test_gamma_f_trecho_acoes_presentes():
    s = _trecho(gamma_q=1.6, gamma_water=1.7)
    assert ES.gamma_f_trecho(s) == 1.6                         # q = 10 > 0; sem NA
    s['soil']['q'] = 0.
    assert ES.gamma_f_trecho(s) == 1.4
    s['cortina']['na_contido'] = 0.
    assert ES.gamma_f_trecho(s) == 1.7


def test_esforcos_projeto_espacamento_real():
    p = P.example()
    p['segments'][0]['typology'] = 'CORTINA'
    p = P.validate(p)
    e = ES.esforcos_projeto(p, 0)
    f = FI.ficha_projeto(p, 0)
    assert e.estado == EST.ATENDE and _aprox(e.espacamento_armadas, f.largura['espacamento_armadas'])
    assert _aprox(e.metro['Mk'] * e.espacamento_armadas, e.estaca['Mk'])


def test_sem_equilibrio_nao_verificado():
    pc = PR.pressoes(5., [dict(gamma=18., phi=30., c=0.)], z_max=6.)
    f = FI.ficha_completa(pc, Fp=2.)
    assert f.eq is None
    e = ES.esforcos(f)
    assert e.estado == EST.NAO_VERIFICADO and e.Mk is None and e.casos == ()


def test_gamma_f_invalido():
    with pytest.raises(ValueError):
        ES.esforcos(FI.ficha_completa(_pc()), gamma_f=0.9)
