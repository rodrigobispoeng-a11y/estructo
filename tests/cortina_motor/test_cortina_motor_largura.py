"""Item 8.6: larguras de cálculo por tipo aplicadas à ficha e às resultantes (por estaca armada).

Oráculos independentes — contas À MÃO escritas aqui e calculadas SEM o código do app (só `math`,
numpy.roots sobre a quártica e scipy.optimize.brentq sobre a cúbica escritas à mão). Nenhum valor
impresso de livro é usado. Convenção (D-83, D-86, D-87): z do topo do terreno contido, para baixo;
ficha D do fundo de PROJETO (z = H); fundo de cálculo z_f = H + ΔH; pressão > 0 empurra para a
escavação.

FONTES DAS LARGURAS: ESPECIFICACAO (Cálculo, item 2); D-68 (ESPACADA: ativo na largura s em toda a
altura, passivo na largura D, sem ganho 3D); D-70 (SECANTE: 2·s por secundária, primárias fora);
JUSTAPOSTA: s; Bowles, *Foundation Analysis and Design*, 5ª ed., cap. 13 (estacas espaçadas:
ativo sobre o espaçamento, passivo sobre a largura da estaca); D-89 (papel de cada pressão, água
líquida na largura desfavorável, largura favorável <= desfavorável — revisão do 8.6).

PRESSÃO LÍQUIDA POR ESTACA ARMADA (kN por metro de profundidade):
  p_sup = b_a·σa + b_wc·u_c − b_p·σp/Fp − b_we·u_e          (acima do ponto de rotação)
  p_inv = b_p·σp_contido/Fp + b_wc·u_c − b_a·σa_escavado − b_we·u_e   (abaixo)
  ESPACADA: b_a = b_wc = b_we = s (água como diferença líquida u_c − u_e na largura s), b_p =
  min(D, s) (D-68, D-89); JUSTAPOSTA: todas = s; SECANTE: todas 2·s.

DEDUÇÃO 1 — LARGURAS IGUAIS (JUSTAPOSTA, SECANTE): p_estaca(z) = b·p_metro(z) em toda a estaca →
  ΣH = b·ΣH_metro e ΣM = b·ΣM_metro; as raízes (z0, pé) são as mesmas → FICHA IDÊNTICA à por metro;
  as resultantes (R, C) por estaca = b × as por metro; por metro de novo = ÷ espaçamento entre
  armadas (JUSTAPOSTA s = b; SECANTE 2·s = b) → iguais às por metro. Vale para o completo (linear e
  degrau), Blum, γ da ficha e ficha imposta (o FS obtido é a raiz em Fp de um equilíbrio × b).

DEDUÇÃO 2 — ESPACADA EM AREIA SECA (sem água; com NA igual dos dois lados a água líquida é zero): p_sup = s·Ka·σ'v,c − D·(Kp/Fp)·σ'v,e
  = s·[Ka·σ'v,c − (Kp·D/s)/Fp·σ'v,e];  p_inv = D·(Kp/Fp)·σ'v,c − s·Ka·σ'v,e
  = s·[(Kp·D/s)/Fp·σ'v,c − Ka·σ'v,e]  → o problema por estaca é o problema POR METRO com
  Kp_ef = Kp·D/s nos dois passivos, multiplicado por s. Ficha = a do método por metro com Kp_ef;
  resultantes por estaca = s × as por metro com Kp_ef.

CASO A — H = 4, γ = 18, φ' = 30° (Ka = 1/3, Kp = 3), sem q, seco, sem ΔH; ESPACADA D = 0,60,
  s = 1,50 → Kp_ef = 3·0,6/1,5 = 1,2.
  A.1 Método completo, quártica de Das (cap. 9) com Kp_ef (Fp = 1):
    σ'2 = Ka·18·4 = 24; k = 18·(1,2 − 1/3) = 15,6; L3 = 24/15,6 = 1,538462;
    P = ½·24·4 + ½·24·1,538462 = 48 + 18,461538 = 66,461538;
    momento em E: 48·(1,538462 + 4/3) + 18,461538·(2·1,538462/3) = 137,846154 + 18,934911
      = 156,781065 → z̄ = 2,358974;
    σ'5 = Kp_ef·18·(4 + L3) − Ka·18·L3 = 1,2·18·5,538462 − 6·1,538462 = 119,630769 − 9,230769
      = 110,4;
    A1 = σ'5/k = 7,076923; A2 = 8P/k = 34,082840; A3 = 6P(2z̄k + σ'5)/k² = 301,502048;
    A4 = P(6z̄σ'5 + 4P)/k² = 499,343861;
    L4⁴ + A1·L4³ − A2·L4² − A3·L4 − A4 = 0 → L4 = 6,631346; D = L3 + L4 = 8,169807 m
    (por metro corrido, Kp = 3: D = 4,016809 m — a ficha da ESPACADA cresce 103 %).
    Fp = 2 (Kp_ef/Fp = 0,6): k = 4,8; L3 = 5,0; P = 108; z̄ = 4,666667; σ'5 = 67,2;
    A = (14; 180; 3150; 10845) → L4 = 15,049691; D = 20,049691 m (por metro: 6,684032).
  A.2 Blum (cúbica fechada, D-88): r = (Kp_ef/(Fp·Ka))^(1/3); t0 = z_f/(r − 1); D = 1,2·t0;
    C_metro = (Kp_ef/Fp)·γ·t0²/2 − Ka·γ·z0²/2;  C_estaca = s·C_metro.
    Fp = 1: r = 3,6^(1/3) = 1,532619; t0 = 4/0,532619 = 7,510061; D = 9,012073 m;
      C_metro = 211,686434 → C_estaca = 1,5·211,686434 = 317,529651 kN/estaca (por metro:
      ÷ s = 211,686434 kN/m).
    Fp = 2: r = 1,8^(1/3) = 1,216440; t0 = 18,480838; D = 22,177006 m.
  A.3 Pressões por estaca, à mão, z = 6 m (2 m abaixo do fundo):
    p_sup = 1,5·(1/3)·18·6 − 0,6·3·18·2 = 54 − 64,8 = −10,8 kN/m;
    p_inv = 0,6·3·18·6 − 1,5·(1/3)·18·2 = 194,4 − 18 = 176,4 kN/m.
  A.4 Com água (NA a 2 m dos DOIS lados, γsat = 20, γw = 10 → γ' = 10), z = 6 (refeito na
    revisão do 8.6: água como diferença líquida na largura s — D-89 hip. 2):
    σ'v,c = 18·2 + 10·4 = 76; σ'v,e = 10·2 = 20; u_c = u_e = 10·4 = 40 → água líquida 1,5·(40 − 40) = 0;
    p_sup = 1,5·Ka·76 − 0,6·Kp·20 + 0 = 1,5·76/3 − 0,6·60 = 38 − 36 = 2 kN/m;
    p_inv = 0,6·Kp·76 − 1,5·Ka·20 + 0 = 0,6·228 − 1,5·20/3 = 136,8 − 10 = 126,8 kN/m.
    NA desigual (contido a 2 m, escavado a 5 m), z = 6: u_c = 40, u_e = 10 → água líquida
    1,5·30 = 45 kN/m; σ'v,e = 18·1 + 10·1 = 28 → p_sup = 38 − 0,6·3·28 + 45 = 38 − 50,4 + 45 = 32,6.
  A.5 s REAL < D (revisão do 8.6; D-89 hip. 7): ESPACADA D 0,60 com s 0,50 (trecho de L 1,0 com
    s informado 0,80 → 2 vãos de 0,50): b_p = min(0,60; 0,50) = 0,50 = b_a → larguras iguais →
    ficha = a por metro (sem o limite seria Kp_ef = 3·0,6/0,5 = 3,6 > Kp, contra a segurança);
    trecho do exemplo (Fp 2, q 10, ΔH 0,3): completo 6,720213; Blum 7,410994 (C = 0,5·C_metro).

CASO B — JUSTAPOSTA D = 0,60, s = 0,60 (b = 0,6) e SECANTE D = 0,60, s = 0,45 (b = 2·s = 0,9;
  e = 0,15 > 0; 2s = 0,9 >= D): ficha = a por metro (A: completo 4,016809, Fp 1; Blum 4,444100,
  C_metro = 192,285 → C_estaca = 0,6·192,285 = 115,371 (JUST.) e 0,9·192,285 = 173,0565 (SEC.);
  por metro de novo = 192,285).

CASO C — TRECHO DO EXEMPLO virado CORTINA (ESPACADA padrão: D 0,60, s 1,00; H 3, γ 18, φ' 30°,
  q 10, seco; ΔH 0,30 → z_f = 3,3; Fp 2): Kp_ef/Fp = 3·0,6/1,0/2 = 0,9.
  Completo (quártica de Das com q no ativo e sem q no passivo do lado contido — D-87):
    σ'2 = (10 + 18·3,3)/3 = 23,133333; k = 18·(0,9 − 1/3) = 10,2; L3 = 2,267974;
    P = 10/3·3,3 + ½·(23,133333 − 3,333333)·3,3 + ½·23,133333·L3 = 11 + 32,67 + 26,232898
      = 69,902898; z̄ = 2,758013; σ'5 = 0,9·18·(3,3 + L3) − 6·L3 = 90,197124 − 13,607843 =
      76,593333 (com S0 = γ·z_f, sem q) → L4 = 8,390988; D = 0,3 + 2,267974 + 8,390988 = 10,958962 m.
  Blum: Ka·q·z0²/2 + Ka·γ·z0³/6 − 0,9·γ·t0³/6 = 0 (z0 = 3,3 + t0) → t0 = 9,767408;
    D = 1,2·(0,3 + t0) = 12,080890 m > completo → 'maior' adota Blum;
    C_metro(Kp_ef) = 0,9·18·t0²/2 − Ka·(10·z0 + 18·z0²/2) = 216,928850 → C_estaca = 1,0·C.
  O comprimento = 3 + D − 0,60 (arrasamento automático). Trecho com L = 10 m: s real = 10/10
  = 1,00 (= informado) → `ficha_projeto` dá o mesmo.
"""
import math

import numpy as np
import pytest
from scipy.optimize import brentq

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import geometria as G
from estructo.fundacoes.cortinas.motor.cortina import largura as LG
from estructo.fundacoes.cortinas.motor.cortina import pressoes as PR

REL = 1e-4
AREIA = dict(gamma=18., phi=30., c=0., gamma_sat=None)
Ka, Kp = 1 / 3, 3.


def _aprox(v, ref, rel=REL, abs_=1e-6):
    return v == pytest.approx(ref, rel=rel, abs=abs_)


# ----------------------------------------------------------------------------- oráculos à mão
def _quartica(Ka_, Kp_, g, zf, q=0.):
    """Quártica de Das (cap. 9), areia seca homogênea, q no ativo e fora do passivo do lado
    contido (D-87). Escrita à mão; independente do app."""
    s0, s2 = Ka_ * q, Ka_ * (q + g * zf)
    k = g * (Kp_ - Ka_)
    L3 = s2 / k
    zE = zf + L3
    partes = [(s0 * zf, zf / 2), ((s2 - s0) * zf / 2, 2 * zf / 3), (s2 * L3 / 2, zf + L3 / 3)]
    Pt = sum(f for f, _ in partes)
    zb = sum(f * (zE - z) for f, z in partes) / Pt
    s5 = Kp_ * (g * zf + g * L3) - Ka_ * g * L3
    A1, A2 = s5 / k, 8 * Pt / k
    A3 = 6 * Pt * (2 * zb * k + s5) / k ** 2
    A4 = Pt * (6 * zb * s5 + 4 * Pt) / k ** 2
    L4 = max(r.real for r in np.roots([1., A1, -A2, -A3, -A4]) if abs(r.imag) < 1e-9 and r.real > 0)
    return dict(k=k, L3=L3, P=Pt, zb=zb, s5=s5, A=(A1, A2, A3, A4), L4=L4, D=L3 + L4)


def _blum(Ka_, Kpf, g, zf, q=0.):
    """Cúbica de Blum (ΣM em z0 = 0), areia seca: t0 e C por metro (D-88)."""
    t0 = brentq(lambda t: Ka_ * q * (zf + t) ** 2 / 2 + Ka_ * g * (zf + t) ** 3 / 6
                - Kpf * g * t ** 3 / 6, 1e-6, 500., xtol=1e-13)
    z0 = zf + t0
    return t0, Kpf * g * t0 ** 2 / 2 - Ka_ * (q * z0 + g * z0 ** 2 / 2)


def _cort(tipo, D=0.60, s=1.50, Dp=None):
    return dict(tipo=tipo, D=D, s=s, D_primaria=Dp)


def _pc(tipo='ESPACADA', D=0.60, s=1.50, H=4., z_max=60., **kw):
    pc = PR.pressoes(H, [AREIA], z_max=z_max, **kw)
    return LG.por_estaca(pc, LG.larguras(_cort(tipo, D, s), s, 'nenhum'))


# ----------------------------------------------------------------------------- larguras
def test_larguras_por_tipo():
    e = LG.larguras(_cort('ESPACADA'), 1.5, 'nenhum')
    assert (e['ativo'], e['passivo'], e['agua_contido'], e['agua_escavado'],
            e['espacamento_armadas']) == (1.5, 0.6, 1.5, 1.5, 1.5)
    assert not e['passivo_limitado']
    j = LG.larguras(_cort('JUSTAPOSTA', s=0.6), 0.6, 'nenhum')
    assert (j['ativo'], j['passivo'], j['agua_contido'], j['agua_escavado'],
            j['espacamento_armadas']) == (0.6, 0.6, 0.6, 0.6, 0.6)
    sc = LG.larguras(_cort('SECANTE', s=0.45), 0.45, 'nenhum')
    assert (sc['ativo'], sc['passivo'], sc['agua_contido'], sc['agua_escavado']) == (0.9,) * 4
    assert sc['espacamento_armadas'] == 0.9
    with pytest.raises(ValueError):
        LG.larguras(_cort('ESPACADA'), 0., 'nenhum')
    assert LG.por_metro(None, e) is None and LG.por_metro(5., None) == 5.
    assert _aprox(LG.por_metro(3., e), 2.)


def test_pressoes_por_estaca_a_mao():
    pc = _pc()
    assert pc.largura['tipo'] == 'ESPACADA' and pc.unidade_forca == 'kN/estaca'
    sup, inv = FI._diagramas(pc, 1.)
    assert _aprox(sup.valor(6.), -10.8)
    assert _aprox(inv.valor(6.), 176.4)
    assert _aprox(sup.valor(2.), 1.5 * 18 * 2 / 3)          # só ativo acima do fundo: s·Ka·γ·z
    assert PR.pressoes(4., [AREIA], z_max=20.).unidade_forca == 'kN/m'
    with pytest.raises(ValueError):
        LG.por_estaca(pc, pc.largura)                        # não converte duas vezes
    assert any('D-89' in h for h in pc.hipoteses)


def test_pressoes_por_estaca_com_agua_a_mao():
    pc = PR.pressoes(4., [dict(gamma=18., gamma_sat=20., phi=30., c=0.)], z_w_contido=2.,
                     z_w_escavado=2., gamma_w=10., z_max=60.)
    pe = LG.por_estaca(pc, LG.larguras(_cort('ESPACADA'), 1.5, 'nenhum'))
    sup, inv = FI._diagramas(pe, 1.)
    assert _aprox(sup.valor(6.), 2.)
    assert _aprox(inv.valor(6.), 126.8)


def test_na_igual_dos_dois_lados_agua_nao_gera_empuxo_liquido():
    pc = PR.pressoes(4., [dict(gamma=18., gamma_sat=20., phi=30., c=0.)], z_w_contido=2.,
                     z_w_escavado=2., gamma_w=10., z_max=60.)
    pe = LG.por_estaca(pc, LG.larguras(_cort('ESPACADA'), 1.5, 'nenhum'))
    agua = pe.u_contido - pe.u_escavado
    assert all(abs(v) < 1e-12 for _, v in agua.pontos())
    seco = PR.pressoes(4., [dict(gamma=18., gamma_sat=20., phi=30., c=0.)], z_max=60.)
    # a ficha com NA igual tem de ser viável (em areia submersa o esquema antigo u_c·s − u_e·D a
    # tornava inviável) e só a mudança de σ'v (γ' abaixo do NA) a diferencia do caso seco
    for Fp in (1., 2.):
        e = FI.ficha_completa(pe, Fp=Fp)
        assert e.estado == EST.ATENDE and abs(e.eq.residuo_H) < 1e-5
    # areia TODA submersa (NA no topo dos dois lados, γ' = 10): água líquida nula e, sem q, a
    # quártica de Das não depende de γ (todas as pressões ∝ γ) → a ficha é a do caso A seco com
    # Kp_ef = 1,2: 8,169807 m (Fp 1) e 20,049691 m (Fp 2)
    o = _quartica(Ka, 1.2, 10., 4.)
    assert _aprox(o['D'], 8.169807)
    ps = PR.pressoes(4., [dict(gamma=18., gamma_sat=20., phi=30., c=0.)], z_w_contido=0.,
                     z_w_escavado=0., gamma_w=10., z_max=80.)
    ps = LG.por_estaca(ps, LG.larguras(_cort('ESPACADA'), 1.5, 'nenhum'))
    assert _aprox(FI.ficha_completa(ps, Fp=1.).D_necessaria, 8.169807)
    assert _aprox(FI.ficha_completa(ps, Fp=2.).D_necessaria, 20.049691)
    # NA desigual: desnível inteiro na largura s
    pd = PR.pressoes(4., [dict(gamma=18., gamma_sat=20., phi=30., c=0.)], z_w_contido=2.,
                     z_w_escavado=5., gamma_w=10., z_max=60.)
    pd = LG.por_estaca(pd, LG.larguras(_cort('ESPACADA'), 1.5, 'nenhum'))
    assert _aprox((pd.u_contido - pd.u_escavado).valor(6.), 45.)
    assert _aprox(FI._diagramas(pd, 1.)[0].valor(6.), 32.6)
    assert seco.largura is None


# ----------------------------------------------------------------------------- ESPACADA, caso A
def test_espacada_equivale_a_kp_efetivo():
    Kpe = Kp * 0.6 / 1.5
    assert _aprox(Kpe, 1.2)
    o = _quartica(Ka, Kpe, 18., 4.)
    assert _aprox(o['k'], 15.6) and _aprox(o['L3'], 1.538462) and _aprox(o['P'], 66.461538)
    assert _aprox(o['zb'], 2.358974) and _aprox(o['s5'], 110.4)
    assert all(_aprox(a, b) for a, b in zip(o['A'], (7.076923, 34.082840, 301.502048, 499.343861)))
    assert _aprox(o['L4'], 6.631346) and _aprox(o['D'], 8.169807)
    o2 = _quartica(Ka, Kpe / 2, 18., 4.)
    assert _aprox(o2['L3'], 5.) and _aprox(o2['P'], 108.) and _aprox(o2['s5'], 67.2)
    assert _aprox(o2['D'], 20.049691)


@pytest.mark.parametrize('Fp, D', [(1., 8.169807), (2., 20.049691)])
def test_espacada_metodo_completo(Fp, D):
    pc = _pc()
    r = FI.ficha_completa(pc, seguranca='Fp', Fp=Fp)
    assert r.estado == EST.ATENDE and r.por_estaca
    assert _aprox(r.D_necessaria, D)
    assert abs(r.eq.residuo_H) < 1e-5 and abs(r.eq.residuo_M) < 1e-4
    # cresce em relação ao por metro corrido (Kp pleno): 4,016809 / 6,684032
    ref = {1.: 4.016809, 2.: 6.684032}[Fp]
    assert _aprox(_quartica(Ka, Kp / Fp, 18., 4.)['D'], ref)
    assert r.D_necessaria > ref
    assert 'kN/estaca' in r.mensagem


@pytest.mark.parametrize('Fp, t0', [(1., 7.510061), (2., 18.480838)])
def test_espacada_blum(Fp, t0):
    Kpe = Kp * 0.6 / 1.5
    r_ = (Kpe / (Fp * Ka)) ** (1 / 3)
    assert _aprox(4. / (r_ - 1), t0)
    to, Cm = _blum(Ka, Kpe / Fp, 18., 4.)
    assert _aprox(to, t0)
    r = FI.ficha_blum(_pc(), seguranca='Fp', Fp=Fp)
    assert _aprox(r.D_necessaria, 1.2 * t0)
    assert _aprox(r.eq.C, 1.5 * Cm)                     # kN por estaca
    assert _aprox(r.R_por_metro, Cm)                    # ÷ s
    if Fp == 1.:
        assert _aprox(r.D_necessaria, 9.012073) and _aprox(Cm, 211.686434)
        assert _aprox(r.eq.C, 317.529651)
    assert 'kN/estaca' in r.mensagem


def test_espacada_ficha_cresce_com_s_e_diminui_com_D():
    D1 = FI.ficha_completa(_pc(s=1.2), Fp=1.).D_necessaria
    D2 = FI.ficha_completa(_pc(s=1.5), Fp=1.).D_necessaria
    D3 = FI.ficha_completa(_pc(s=1.5, D=0.8), Fp=1.).D_necessaria
    assert D1 < D2 and D3 < D2


# ----------------------------------------------------------------------------- larguras iguais
CASOS_IGUAIS = [('JUSTAPOSTA', 0.60, 0.60, 0.6), ('SECANTE', 0.60, 0.45, 0.9)]


@pytest.mark.parametrize('tipo, D, s, b', CASOS_IGUAIS)
def test_larguras_iguais_ficha_identica_ao_por_metro(tipo, D, s, b):
    pm = PR.pressoes(4., [AREIA], z_max=60.)
    pe = _pc(tipo, D, s)
    for Fp in (1., 1.5, 2.):
        for inv in FI.INVERSOES:
            m = FI.ficha_completa(pm, Fp=Fp, inversao=inv)
            e = FI.ficha_completa(pe, Fp=Fp, inversao=inv)
            assert _aprox(e.D_necessaria, m.D_necessaria)
            assert _aprox(e.eq.z0, m.eq.z0) and _aprox(e.R, b * m.R)
            assert _aprox(e.R_por_metro, m.R)
        bm, be = FI.ficha_blum(pm, Fp=Fp), FI.ficha_blum(pe, Fp=Fp)
        assert _aprox(be.D_necessaria, bm.D_necessaria) and _aprox(be.eq.C, b * bm.eq.C)
        assert _aprox(be.eq.C_disponivel, b * bm.eq.C_disponivel)
        assert _aprox(be.R_por_metro, bm.eq.C)
    # oráculo por metro (caso A, Kp pleno): completo 4,016809; Blum 4,444100, C = 192,285
    assert _aprox(FI.ficha_completa(pe, Fp=1.).D_necessaria, 4.016809)
    rb = FI.ficha_blum(pe, Fp=1.)
    assert _aprox(rb.D_necessaria, 4.444100)
    assert _aprox(rb.eq.C, b * 192.285, rel=1e-5) and _aprox(rb.R_por_metro, 192.285, rel=1e-5)
    # γ da ficha e ficha imposta: mesmo resultado
    assert _aprox(FI.ficha_completa(pe, seguranca='gamma_ficha').D_necessaria,
                  FI.ficha_completa(pm, seguranca='gamma_ficha').D_necessaria)
    fe = FI.ficha_completa(pe, Fp=2., ficha_imposta=5.320930)
    fm = FI.ficha_completa(pm, Fp=2., ficha_imposta=5.320930)
    assert _aprox(fe.FS_obtido, fm.FS_obtido, rel=1e-5) and _aprox(fe.FS_obtido, 1.5, rel=1e-4)
    ge = FI.ficha_blum(pe, Fp=2., ficha_imposta=6.)
    gm = FI.ficha_blum(pm, Fp=2., ficha_imposta=6.)
    assert _aprox(ge.FS_obtido, gm.FS_obtido, rel=1e-5)


def test_larguras_iguais_com_agua_e_camadas():
    """Propriedade também em perfil estratificado com água dos dois lados e c' (larguras iguais se
    cancelam em qualquer diagrama)."""
    camadas = [dict(thickness=3., gamma=17., gamma_sat=19., phi=28., c=0.),
               dict(thickness=None, gamma=18., gamma_sat=20., phi=32., c=5.)]
    pm = PR.pressoes(4., camadas, q=10., delta_H=0.4, z_w_contido=2., z_w_escavado=4.5, z_max=50.)
    for tipo, D, s, b in CASOS_IGUAIS:
        pe = LG.por_estaca(pm, LG.larguras(_cort(tipo, D, s), s, 'nenhum'))
        m, e = FI.ficha_completa(pm, Fp=1.5), FI.ficha_completa(pe, Fp=1.5)
        assert _aprox(e.D_necessaria, m.D_necessaria) and _aprox(e.R, b * m.R)
        bm, be = FI.ficha_blum(pm, Fp=1.5), FI.ficha_blum(pe, Fp=1.5)
        assert _aprox(be.D_necessaria, bm.D_necessaria)
        assert _aprox(e.por_metro(e.eq.liquida).resultante(), m.eq.liquida.resultante(), abs_=1e-5)


# ----------------------------------------------------------------------------- trecho (caso C)
def _projeto(**kw):
    p = P.example()
    s = p['segments'][0]
    s['typology'] = 'CORTINA'
    s['criteria']['cortina'] = P.new_criteria_cortina_anterior()  # 8.29 (D-138): critérios anteriores fixados; oráculo intacto
    # entrada fixada no 8.25a (D-129): viga do 8.20a, h 0,65 — os oráculos deste arquivo usam z_cabeça 0,65
    s['cortina']['viga'] = P.new_cortina_820a()['viga']
    s['cortina'].update(kw)
    # oráculos do 8.6 = passivo da ESPACADA em D, sem ganho 3D (item 8.10a: escolha explícita)
    s['criteria']['cortina']['passivo_3d'] = 'nenhum'
    return P.validate(p)


def test_trecho_espacada_padrao_por_estaca():
    o = _quartica(Ka, 0.9, 18., 3.3, q=10.)
    assert _aprox(o['L3'], 2.267974) and _aprox(o['P'], 69.902898) and _aprox(o['zb'], 2.758013)
    assert _aprox(o['s5'], 76.593333) and _aprox(o['L4'], 8.390988)
    Dc = 0.3 + o['D']
    assert _aprox(Dc, 10.958962)
    t0, Cm = _blum(Ka, 0.9, 18., 3.3, q=10.)
    assert _aprox(t0, 9.767408) and _aprox(Cm, 216.928850)
    Db = 1.2 * (0.3 + t0)
    assert _aprox(Db, 12.080890)
    p = _projeto()
    seg = p['segments'][0]
    assert seg['cortina']['tipo'] == 'ESPACADA'
    r = FI.ficha_trecho(seg)
    assert r.por_estaca and r.largura['ativo'] == 1.0 and r.largura['passivo'] == 0.6
    assert r.metodo_adotado == 'blum' and r.estado == EST.ATENDE
    assert _aprox(r.D_necessaria, Db) and _aprox(r.completo.D_necessaria, Dc)
    assert _aprox(r.eq.C, 1.0 * Cm) and _aprox(r.R_por_metro, Cm)
    assert _aprox(r.comprimento, 3. + Db - 0.65)          # h da viga padrão 0,65 (8.20a; era 0,60)
    assert any('item 8.6' in h for h in r.hipoteses) and any('D-89' in h for h in r.hipoteses)
    # espaçamento real do trecho (L = 10 m, s 1,00 → 10 vãos): igual ao informado
    assert _aprox(G.geometria_trecho(p, 0)['s'], 1.0)
    rp = FI.ficha_projeto(p, 0)
    assert _aprox(rp.D_necessaria, Db) and _aprox(rp.completo.D_necessaria, Dc)


def test_trecho_espacado_s_real_menor_que_informado():
    """s informado 1,20 em L = 10 m → 9 vãos, s real = 10/9 = 1,111111 < 1,20: com o real a ficha
    é menor (ESPACADA); o informado (padrão de ficha_trecho) é conservador (D-89)."""
    p = _projeto(s=1.2)
    assert _aprox(G.geometria_trecho(p, 0)['s'], 10 / 9)
    seg = p['segments'][0]
    ri = FI.ficha_trecho(seg, metodo='completo')
    rr = FI.ficha_projeto(p, 0, metodo='completo')
    assert _aprox(rr.largura['s'], 10 / 9) and _aprox(ri.largura['s'], 1.2)
    o = _quartica(Ka, 3 * 0.6 / (10 / 9) / 2, 18., 3.3, q=10.)
    assert _aprox(rr.D_necessaria, 0.3 + o['D'])
    assert rr.D_necessaria < ri.D_necessaria


def test_espacada_s_menor_que_D_limita_o_passivo():
    lg = LG.larguras(_cort('ESPACADA', D=0.6, s=0.5), 0.5, 'nenhum')
    assert lg['passivo'] == 0.5 and lg['ativo'] == 0.5 and lg['passivo_limitado']
    pm = PR.pressoes(4., [AREIA], z_max=60.)
    pe = LG.por_estaca(pm, lg)
    assert any('limitado a s' in h for h in pe.hipoteses)
    r = FI.ficha_completa(pe, Fp=1.)
    assert _aprox(r.D_necessaria, 4.016809)          # = por metro (Kp pleno), não Kp_ef = 3,6


def test_trecho_espacado_s_real_menor_que_D():
    p = P.example()
    p['alignment']['vertices'][1]['x'] = 1.0          # trecho 1 com L = 1,0 m
    s = p['segments'][0]
    s['typology'] = 'CORTINA'
    s['criteria']['cortina'] = P.new_criteria_cortina_anterior()  # 8.29 (D-138): critérios anteriores fixados; oráculo intacto
    s['cortina'].update(s=0.80)
    p = P.validate(p)
    g = G.geometria_trecho(p, 0)
    assert _aprox(g['L'], 1.0) and g['n_vaos'] == 2 and _aprox(g['s'], 0.5) and g['avisos']
    t0, Cm = _blum(Ka, 1.5, 18., 3.3, q=10.)
    r = FI.ficha_projeto(p, 0)
    assert r.largura['passivo'] == pytest.approx(0.5) and r.largura['ativo'] == pytest.approx(0.5)
    assert _aprox(r.completo.D_necessaria, 6.720213)
    assert _aprox(r.D_necessaria, 1.2 * (0.3 + t0)) and _aprox(r.D_necessaria, 7.410994)
    assert _aprox(r.eq.C, 0.5 * Cm) and _aprox(r.R_por_metro, Cm)


@pytest.mark.parametrize('tipo, s', [('JUSTAPOSTA', 0.60), ('SECANTE', 0.45)])
def test_trecho_larguras_iguais_reproduz_por_metro(tipo, s):
    """Trecho JUSTAPOSTA/SECANTE: ficha = a por metro (oráculos do 8.4/8.5: completo 6,720213 e
    Blum 1,2·(0,3 + 5,875828) = 7,410994 com Kp pleno)."""
    t0, Cm = _blum(Ka, 1.5, 18., 3.3, q=10.)
    assert _aprox(t0, 5.875828)
    o = _quartica(Ka, 1.5, 18., 3.3, q=10.)
    assert _aprox(0.3 + o['D'], 6.720213)
    p = _projeto(tipo=tipo, s=s)
    r = FI.ficha_trecho(p['segments'][0])
    b = s if tipo == 'JUSTAPOSTA' else 2 * s
    assert _aprox(r.D_necessaria, 1.2 * (0.3 + t0)) and _aprox(r.completo.D_necessaria, 6.720213)
    assert _aprox(r.eq.C, b * Cm) and _aprox(r.R_por_metro, Cm)
    assert r.largura['espacamento_armadas'] == pytest.approx(b)
