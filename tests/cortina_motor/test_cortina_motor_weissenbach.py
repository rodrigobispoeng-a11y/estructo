"""Item 8.10a: largura efetiva do passivo das ESPACADAS por Weißenbach (EAB R 14), limitada a s.

DECISÃO DO ENGENHEIRO (Eng. Rodrigo, 2026-10-27; D-68, D-89): aceitar o ganho tridimensional do
passivo pela largura efetiva de Weißenbach, como dada na EAB, limitada ao espaçamento s.

FÓRMULA PUBLICADA (transcrita; fonte em `largura.FONTE_WEISSENBACH` — "a conferir" no original):
  Weißenbach, "Der Erdwiderstand vor schmalen Druckflächen", Die Bautechnik 1961/62; Weißenbach &
  Hettler, *Baugruben — Berechnungsverfahren*, 2ª ed. (2011), seç. 2.6 (Gl. 2.6-1, 2.6-8) e
  Tab. 13.4; EAB 5ª ed. (= *Recommendations on Excavations*, 3ª ed., 2014), R 14 §1 (remete a
  Weißenbach; vale o MENOR entre o passivo das estacas isoladas e o da parede contínua);
  manual Frilo DC-Baugrube (2024), "Nachweis für schmale Druckflächen":
    resistência de atrito de UMA estaca de largura b até a profundidade t abaixo do fundo:
      E_R(t) = ½·γ·K_R·t²·(b + b_sR),  b_sR = 0,6·tan φ'·t          (b >= b_kr = 0,3·t)
      E_R(t) = E_kr·√(b/b_kr), E_kr = a mesma com b_kr no lugar de b  (b <  b_kr)
    largura efetiva <= espaçamento a (= s);
  Weißenbach & Hettler, Gl. 2.6-1: a pressão por estaca é e*(z) = dE_R/dz → largura de pressão
  b_e(t) = (dE_R/dt)/(γ·K·t):  larga b + 0,9·tan φ'·t;  estreita 1,25·(0,30 + 0,60·tan φ')·√(b·t/0,3).

ORÁCULOS À MÃO (só `math` e, para as fichas, scipy.optimize.brentq/integrate.quad sobre funções
escritas AQUI — nada do app):

CASO W1 — areia seca γ = 18, φ' = 30° (tan = 0,577350; Ka = 1/3; Kp = 3), H = 4, sem q, sem ΔH;
  ESPACADA D = 0,60, s = 1,50 (o caso A do 8.6).
  Largura de pressão a t = 1,0 m (b = 0,60 >= 0,3·1,0 = 0,30, ramo largo):
    b_e = 0,60 + 0,9·0,577350·1,0 = 1,119615 m;
  largura da resultante a t = 1,0: b_R = 0,60 + 0,6·0,577350·1,0 = 0,946410 m;
  resistência de uma estaca até t = 1,0 (Fp = 1):
    E_R = ½·18·3·1,0²·0,946410 = 27·0,946410 = 25,553074 kN
    (= ∫₀¹ 54·t·(0,60 + 0,519615·t) dt = 54·(0,30 + 0,173205) = 25,553074 ✓);
  corte em s: 0,60 + 0,519615·t = 1,50 → t_s = 0,90/0,519615 = 1,732051 m (< D/0,3 = 2,0: o ramo
    estreito não chega a valer); abaixo, b_e = s = 1,50 (passivo = o da parede contínua, Kp pleno);
    a t = 3,0: b_e = 1,50.
  Pressões por estaca a z = 5 m (t = 1): p_sup = 1,5·(1/3)·18·5 − 1,119615·3·18·1 = 45 − 60,459 =
    −15,459227 kN/m; passivo do lado CONTIDO sem ganho: p_inv = 0,6·3·18·5 − 1,5·(1/3)·18·1 =
    162 − 9 = 153 kN/m.
  Blum (ΣM(z0) = 0, z0 = 4 + t0, K = Kp·γ/Fp, c = 0,519615, T = 1,732051):
    1,5·(1/3)·18·z0³/6 − K·[0,6·(t0·T²/2 − T³/3) + c·(t0·T³/3 − T⁴/4)]
      − K·1,5·[t0·(t0² − T²)/2 − (t0³ − T³)/3] = 0
    Fp = 1: t0 = 3,939522 → D = 1,2·t0 = 4,727426 m (contra 9,012073 sem ganho, caso A do 8.6;
      e 4,444100 por metro corrido com Kp pleno); C = ∫ b_e·K·t dt − 1,5·Ka·γ·z0²/2 = 320,5911 kN;
    Fp = 2: t0 = 6,354289 → D = 7,625147 m (contra 22,177006 sem ganho).
    Contraforça (D-88) com o passivo do lado CONTIDO em D, SEM ganho (hipótese conservadora do
    8.10a): C_disp = ∫ de z0 ao pé [0,6·Kp/Fp·γ·z − 1,5·Ka·γ·(z − 4)] dz; Fp = 1, z0 = 7,939522,
    pé = 8,727426: 32,4·(76,167965 − 63,036010)/2 − 4,5·(22,348557 − 15,519834) = 212,738 −
    30,729 = 182,009 kN < C = 320,591 → a contraforça REPROVA (os 20 % de Blum não bastam com a
    largura assimétrica; o método completo atende) — consequência registrada na D-89.
  Método completo (transição linear de Das, cap. 9: g(z_pé) = M + 2F²/(3Δ) = 0, com F = ∫p_sup,
    M = ∫p_sup·(z_pé − z), Δ = p_inv(z_pé) − p_sup(z_pé); integrais por quad nas funções à mão):
    Fp = 1: D = 4,820926 m (contra 8,169807 sem ganho; 4,016809 por metro);
    Fp = 2: D = 8,101673 m (contra 20,049691 sem ganho; 6,684032 por metro).

CASO W2 — ramo ESTREITO: D = 0,30, s = 3,00, φ' = 30°, t = 2,0 (b = 0,30 < 0,3·2 = 0,60):
  b_R = (0,60 + 0,6·0,577350·2)·√(0,30/0,60) = 1,292820·0,707107 = 0,914162 m;
  E_R = ½·18·3·4·0,914162 = 98,729498 kN (= ∫ da pressão: E_R(t) é contínua em t = 1,0, onde os
  dois ramos coincidem: b_R(1) = 0,30 + 0,346410 = 0,646410 = (0,30 + 0,346410)·√1);
  b_e(2) = 1,25·(0,30 + 0,346410)·√(0,30·2/0,30) = 1,25·0,646410·1,414214 = 1,1427025 m
  (< ramo largo 0,30 + 0,519615·2 = 1,339230 → o min adotado é o estreito; D-89 hip. 8h).

CASO W4 — φ' baixo (revisão do 8.10a; D-89 hip. 8h: no ramo estreito b_e = min(largo; estreito)):
  φ' = 0, D = 0,60, s = 3,00: largo b_e = 0,60 + 0 = 0,60 em todo t; estreito em t = 3 (0,60 <
    0,3·3 = 0,90): 1,25·0,30·√(0,60·3/0,30) = 0,375·2,449490 = 0,918559 → adotado min = 0,60 (sem
    ganho); antes da troca (t = 1,9) e depois (t = 2,1): 0,60 — sem o salto 0,60 → 0,75 em t = 2.
  φ' = 20° (tan = 0,363970), D = 0,60, s = 3,00, troca em t = 2,0:
    t = 2⁻ (largo): 0,60 + 0,9·0,363970·2 = 1,255146; t = 2⁺: estreito 1,25·(0,30 + 0,218382)·√4 =
    1,295955 > largo 1,255146 → adotado 1,255146 (contínuo, sem salto para cima);
    t = 4: largo 0,60 + 1,310293 = 1,910293; estreito 1,25·0,518382·√8 = 1,832758 → 1,832758.

CASO W3 — trecho do exemplo (ESPACADA D 0,60, s 1,00, Fp 2, q 10, ΔH 0,3): com 'nenhum' os
  oráculos do 8.6 (Blum 12,080890; completo 10,958962) continuam; com 'weissenbach' (padrão) a
  ficha DIMINUI; JUSTAPOSTA e SECANTE não mudam (o critério não se aplica).
"""
import math

import pytest
from scipy.integrate import quad
from scipy.optimize import brentq

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import largura as LG
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR

REL = 1e-4
G_, KA, KP, H = 18., 1 / 3, 3., 4.
TG = math.tan(math.radians(30.))
AREIA = dict(gamma=G_, phi=30., c=0., gamma_sat=None)


def _aprox(v, ref, rel=REL, abs_=1e-6):
    return v == pytest.approx(ref, rel=rel, abs=abs_)


def _cort(tipo='ESPACADA', D=0.60, s=1.50):
    return dict(tipo=tipo, D=D, s=s, D_primaria=None)


def _pe(D=0.60, s=1.50, modo='weissenbach', z_max=60., **kw):
    pc = PR.pressoes(H, [AREIA], z_max=z_max, **kw)
    return LG.por_estaca(pc, LG.larguras(_cort('ESPACADA', D, s), s, modo))


# ----------------------------------------------------------------------------- oráculos à mão
T_S = 0.90 / (0.9 * TG)                       # 1,732051


def _be(t, D=0.60, s=1.50):
    """b_e(t) escrita à mão (ramo largo; no caso W1 o estreito não chega a valer)."""
    return D if t <= 0 else min(D + 0.9 * TG * t, s)


def _blum_mao(Fp):
    K, c, T = KP * G_ / Fp, 0.9 * TG, T_S

    def M(t0):
        z0 = H + t0
        ativo = 1.5 * KA * G_ * z0 ** 3 / 6
        p1 = K * (0.6 * (t0 * T ** 2 / 2 - T ** 3 / 3) + c * (t0 * T ** 3 / 3 - T ** 4 / 4))
        p2 = K * 1.5 * (t0 * (t0 ** 2 - T ** 2) / 2 - (t0 ** 3 - T ** 3) / 3)
        return ativo - p1 - p2

    t0 = brentq(M, 2., 40., xtol=1e-13)
    z0 = H + t0
    C = (K * (0.6 * T ** 2 / 2 + c * T ** 3 / 3) + K * 1.5 * (t0 ** 2 - T ** 2) / 2
         - 1.5 * KA * G_ * z0 ** 2 / 2)
    return t0, C


def _completo_mao(Fp):
    psup = lambda z: 1.5 * KA * G_ * z - (_be(z - H) * KP / Fp * G_ * (z - H) if z > H else 0.)
    pinv = lambda z: 0.6 * KP / Fp * G_ * z - 1.5 * KA * G_ * (z - H)

    def g(zp):
        pts = [p for p in (H, H + T_S) if p < zp]
        F = quad(psup, 0, zp, points=pts, epsabs=1e-11, limit=200)[0]
        M = quad(lambda z: psup(z) * (zp - z), 0, zp, points=pts, epsabs=1e-11, limit=200)[0]
        if F >= 0:
            return 1.
        return M + 2 * F * F / (3 * (pinv(zp) - psup(zp)))

    return brentq(g, H + 3., H + 30., xtol=1e-12) - H


# ----------------------------------------------------------------------------- larguras
def test_largura_weissenbach_a_mao():
    assert _aprox(LG.largura_pressao_weissenbach(0.6, 1.0, 30.), 1.119615)
    assert _aprox(LG.largura_resultante_weissenbach(0.6, 1.0, 30.), 0.946410)
    assert _aprox(T_S, 1.732051)
    # ramo estreito (W2)
    assert _aprox(LG.largura_resultante_weissenbach(0.3, 2.0, 30.), 0.914162)
    assert _aprox(LG.largura_pressao_weissenbach(0.3, 2.0, 30.), 1.1427025)
    # os dois ramos da RESULTANTE coincidem em b = 0,3·t
    assert _aprox(LG.largura_resultante_weissenbach(0.3, 1.0, 30.), 0.646410)
    assert _aprox(LG.largura_resultante_weissenbach(0.3, 1.0 + 1e-9, 30.), 0.646410)
    assert LG.largura_pressao_weissenbach(0.6, 0., 30.) == 0.6
    with pytest.raises(ValueError):
        LG.largura_pressao_weissenbach(0., 1., 30.)


def test_larguras_modo_e_corte_em_s():
    lg = LG.larguras(_cort(), 1.5)                          # padrão = weissenbach (decisão)
    assert lg['passivo_3d'] == 'weissenbach' and lg['passivo'] == 0.6
    assert LG.larguras(_cort(), 1.5, 'nenhum')['passivo_3d'] == 'nenhum'
    assert _aprox(LG.largura_passivo(lg, 1.0, 30.), 1.119615)
    assert _aprox(LG.largura_passivo(lg, 1.732051, 30.), 1.5)
    assert LG.largura_passivo(lg, 3.0, 30.) == 1.5           # corte em s
    assert LG.largura_passivo(lg, 0., 30.) == 0.6
    # JUSTAPOSTA / SECANTE e ESPACADA com s <= D: o critério não se aplica
    assert LG.larguras(_cort('JUSTAPOSTA', s=0.6), 0.6)['passivo_3d'] == 'nenhum'
    assert LG.larguras(_cort('SECANTE', s=0.45), 0.45)['passivo_3d'] == 'nenhum'
    assert LG.larguras(_cort(s=0.5), 0.5)['passivo_3d'] == 'nenhum'
    with pytest.raises(ValueError):
        LG.larguras(_cort(), 1.5, 'broms')
    assert 'Weißenbach' in LG.FONTE_WEISSENBACH and 'EAB' in LG.FONTE_WEISSENBACH
    assert 'A CONFERIR' in LG.FONTE_WEISSENBACH


def test_resultante_do_passivo_reproduz_weissenbach():
    """∫ σp·b_e dt (discretizado) = E_R fechado de Weißenbach (erro < 1e-4)."""
    pe = _pe()
    assert _aprox(pe.passivo.resultante(4., 5.), 25.553074)
    # abaixo do corte: largura s (pressão = 1,5·Kp·γ·t)
    assert _aprox(pe.passivo.valor(7.), 1.5 * 54 * 3.)
    assert _aprox(pe.passivo.valor(5.), 1.119615 * 54.)
    w2 = _pe(D=0.30, s=3.0)
    assert _aprox(w2.passivo.resultante(4., 6.), 98.729498)
    assert any('WEISSENBACH' in h and 'A CONFERIR' in h for h in pe.hipoteses)


def test_pressoes_por_estaca_a_mao():
    sup, inv = FI._diagramas(_pe(), 1.)
    assert _aprox(sup.valor(5.), -15.459227)
    assert _aprox(inv.valor(5.), 153.)                      # passivo do lado contido sem ganho
    assert _aprox(sup.valor(2.), 1.5 * 18 * 2 / 3)          # acima do fundo: só o ativo em s


def test_coesao_fica_sem_ganho():
    """Parcela 2c'√Kp em D (sem ganho; conservador): σp = Kp·σ'v + 2c'√Kp, c' = 5."""
    pc = PR.pressoes(H, [dict(gamma=18., phi=30., c=5., gamma_sat=None)], z_max=40.)
    pe = LG.por_estaca(pc, LG.larguras(_cort(), 1.5))
    cterm = 2 * 5 * math.sqrt(3.)
    assert _aprox(pe.passivo.valor(5.), 1.119615 * 54. + 0.6 * cterm)
    assert _aprox(pe.passivo.valor(7.), 1.5 * 54 * 3. + 0.6 * cterm)


# ----------------------------------------------------------------------------- fichas (W1)
@pytest.mark.parametrize('Fp, t0_ref, D_ref, D_sem', [(1., 3.939522, 4.727426, 9.012073),
                                                       (2., 6.354289, 7.625147, 22.177006)])
def test_blum_weissenbach(Fp, t0_ref, D_ref, D_sem):
    t0, C = _blum_mao(Fp)
    assert _aprox(t0, t0_ref) and _aprox(1.2 * t0, D_ref)
    r = FI.ficha_blum(_pe(), Fp=Fp)
    assert r.check['estado'] == EST.ATENDE
    assert _aprox(r.D_necessaria, D_ref) and _aprox(r.eq.C, C)
    # contraforça (D-88): contrapressão de z0 ao pé com o passivo do lado CONTIDO em D, SEM ganho
    # (hipótese conservadora do 8.10a): ∫ [0,6·Kp/Fp·γ·z − 1,5·Ka·γ·(z − 4)] dz de z0 ao pé
    z0, pe = H + t0, H + 1.2 * t0
    Cd = (0.6 * KP / Fp * G_ * (pe ** 2 - z0 ** 2) / 2
          - 1.5 * KA * G_ * ((pe - H) ** 2 - (z0 - H) ** 2) / 2)
    assert _aprox(r.eq.C_disponivel, Cd)
    # Cd < C: o acréscimo de 20 % de Blum não mobiliza C com a largura assimétrica → o check da
    # contraforça reprova (consequência registrada na D-89; o método completo atende)
    assert Cd < C and r.check_contraforca['estado'] == EST.NAO_ATENDE
    if Fp == 1.:
        assert _aprox(C, 320.5911, rel=1e-5) and _aprox(Cd, 182.008, rel=1e-5)
    rn = FI.ficha_blum(_pe(modo='nenhum'), Fp=Fp)
    assert _aprox(rn.D_necessaria, D_sem)                   # caso A do 8.6, inalterado
    assert r.D_necessaria < rn.D_necessaria


@pytest.mark.parametrize('Fp, D_ref, D_sem, D_metro', [(1., 4.820926, 8.169807, 4.016809),
                                                        (2., 8.101673, 20.049691, 6.684032)])
def test_completo_weissenbach(Fp, D_ref, D_sem, D_metro):
    assert _aprox(_completo_mao(Fp), D_ref)
    r = FI.ficha_completa(_pe(), Fp=Fp)
    assert r.estado == EST.ATENDE and r.por_estaca
    assert _aprox(r.D_necessaria, D_ref)
    assert abs(r.eq.residuo_H) < 1e-4 and abs(r.eq.residuo_M) < 1e-3
    rn = FI.ficha_completa(_pe(modo='nenhum'), Fp=Fp)
    assert _aprox(rn.D_necessaria, D_sem)
    # entre o por metro com Kp pleno e o da ESPACADA sem ganho
    assert D_metro < r.D_necessaria < rn.D_necessaria


# ----------------------------------------------------------------------------- trecho (W3)
def _projeto(passivo_3d=None, **kw):
    p = P.example()
    s = p['segments'][0]
    s['typology'] = 'CORTINA'
    s['criteria']['cortina'] = P.new_criteria_cortina_anterior()  # 8.29 (D-138): critérios anteriores fixados; oráculo intacto
    s['cortina'].update(kw)
    if passivo_3d is not None:
        s['criteria']['cortina']['passivo_3d'] = passivo_3d
    return P.validate(p)


def test_criterio_padrao_validado_e_migrado():
    assert P.new_criteria_cortina()['passivo_3d'] == 'weissenbach'
    p = P.example()
    del p['segments'][0]['criteria']['cortina']['passivo_3d']   # arquivo antigo
    p = P.validate(p)
    assert p['segments'][0]['criteria']['cortina']['passivo_3d'] == 'weissenbach'
    with pytest.raises(ValueError, match='Weißenbach'):
        _projeto('broms')


def test_trecho_espacada_weissenbach_diminui_a_ficha():
    rn = FI.ficha_trecho(_projeto('nenhum')['segments'][0])
    assert _aprox(rn.D_necessaria, 12.080890) and _aprox(rn.completo.D_necessaria, 10.958962)
    seg = _projeto()['segments'][0]
    rw = FI.ficha_trecho(seg)
    assert rw.largura['passivo_3d'] == 'weissenbach'
    assert rw.blum.D_necessaria < rn.blum.D_necessaria
    assert rw.completo.D_necessaria < rn.completo.D_necessaria
    assert rw.completo.estado == EST.ATENDE
    # regra 'maior' (D-65): Blum (ficha maior) é o adotado e a sua contraforça reprova com o passivo
    # do lado contido sem ganho (D-88, D-89) — o resultado aponta "usar o método completo"
    assert rw.metodo_adotado == 'blum' and rw.check_contraforca['estado'] == EST.NAO_ATENDE
    rc = FI.ficha_trecho(seg, metodo='completo')
    assert rc.estado == EST.ATENDE and rc.D_necessaria < rn.completo.D_necessaria
    assert any('WEISSENBACH' in h for h in rw.hipoteses)
    # esforços: as pressões do caso (b2) refeitas com a MESMA largura (Weißenbach) — equilíbrio fecha
    es = ES.esforcos_trecho(seg, ficha=rc)
    assert es.estado == EST.ATENDE and es.estaca['Mk'] > 0
    pc = ES._pressoes_para(seg, rc)
    assert pc.largura['passivo_3d'] == 'weissenbach'
    for c in es.casos:
        if c.nome not in ES.INFORMATIVOS:
            assert abs(c.V[-1]) < 1e-2 and abs(c.M[-1]) < 1e-2


@pytest.mark.parametrize('tipo, s', [('JUSTAPOSTA', 0.60), ('SECANTE', 0.45)])
def test_justaposta_e_secante_inalteradas(tipo, s):
    rw = FI.ficha_trecho(_projeto('weissenbach', tipo=tipo, s=s)['segments'][0])
    rn = FI.ficha_trecho(_projeto('nenhum', tipo=tipo, s=s)['segments'][0])
    assert rw.D_necessaria == rn.D_necessaria and _aprox(rw.D_necessaria, 7.410994)
    assert rw.largura['passivo_3d'] == 'nenhum'


def test_phi_baixo_sem_ganho_espurio_nem_salto():
    """W4 (revisão do 8.10a; D-89 hip. 8h)."""
    f = LG.largura_pressao_weissenbach
    for tt in (1.9, 2.0, 2.1, 3.0, 10.):
        assert f(0.6, tt, 0.) == pytest.approx(0.6)          # φ' = 0: sem ganho
    assert 1.25 * 0.3 * math.sqrt(0.6 * 3 / 0.3) == pytest.approx(0.918559, rel=1e-6)
    assert _aprox(f(0.6, 2.0, 20.), 1.255146)
    assert _aprox(f(0.6, 2.0 + 1e-9, 20.), 1.255146)          # sem salto para cima na troca
    assert _aprox(f(0.6, 4.0, 20.), 1.832758)
    lg = LG.larguras(_cort(D=0.6, s=3.0), 3.0)
    assert LG.largura_passivo(lg, 3.0, 0.) == pytest.approx(0.6)
    # no diagrama: φ' = 0 (c' = 10) → passivo = o de largura D; φ' = 20° → largura 1,255146 em t = 2
    pc0 = PR.pressoes(H, [dict(gamma=18., phi=0., c=10., gamma_sat=None)], z_max=40.)
    p0 = LG.por_estaca(pc0, lg)
    for z in (5., 6., 6.1, 7., 9.):
        assert _aprox(p0.passivo.valor(z), 0.6 * pc0.passivo.valor(z))
    pc20 = PR.pressoes(H, [dict(gamma=18., phi=20., c=0., gamma_sat=None)], z_max=40.)
    p20 = LG.por_estaca(pc20, lg)
    kp20 = (1 + math.sin(math.radians(20))) / (1 - math.sin(math.radians(20)))
    assert _aprox(p20.passivo.valor(6.), 1.255146 * kp20 * 18 * 2)
    assert _aprox(p20.passivo.valor(8.), 1.832758 * kp20 * 18 * 4)
    vals = [p20.passivo.valor(z) / (kp20 * 18 * (z - H)) for z in (5.9, 5.99, 6.01, 6.1)]
    assert all(b >= a - 1e-9 for a, b in zip(vals, vals[1:]))   # largura não decresce: sem salto
