"""Item 8.14: vedação das cortinas ESPACADAS — vão livre por arqueamento (D-69) e parede de concreto
projetado como laje contínua entre estacas (NBR 6118:2026; D-96).

ORÁCULOS À MÃO (só aritmética; fórmulas da NBR 6118:2026 citadas; nenhum número tirado do código)

Hipóteses da D-96: parede rente à face escavada das estacas → no plano médio (a h/2 da face) a
estaca tem a corda t = 2·√(R² − (R − h/2)²) e o vão livre é l0 = s − t; l = l0 + 2·mín(t/2; 0,3h)
(14.7.2.2); |M| = p·l²/8; V = 5·p·l/8; tela única centrada: d = h/2 − Ø/2, c = h/2 − Ø;
σcd = 0,85·fck/1,4 (17.2.2, fck ≤ 40: αc 0,85, λ 0,8, ηc 1); fyd = 500/1,15 = 434,783 MPa;
y = d − √(d² − 2Md/σcd); As = Md/(fyd·(d − y/2)); As,mín = As(Md,mín) com Md,mín = 0,8·W0·fctk,sup
= 0,8·(h²/6)·1,3·fctm e o d REAL (17.3.5.2.1; a Tab. 17.3 supõe d/h = 0,8), piso 0,15 %·h;
VRd1 = τRd·k·(1,2 + 40ρ1)·d, τRd = 0,25·0,7·fctm/1,4, k = 1 (19.4.1).

0) Vão livre de arqueamento (sem parede): ESPACADA D 0,60, s 1,00 → s − D = 0,40 m > 0 (limite
   padrão 0) → Não atende "vedação necessária"; limite 0,50 → Atende. Projeto com s informado 1,20
   em L = 10 m: n_vãos = ⌈10/1,2⌉ = 9 → s real = 10/9 = 1,11111 → s − D = 0,51111 m.

A) Laje (função pura, l0 e t dados): p_d = 30 kPa, l0 = 1,00, t 0,60, h 0,12, Ø8 c/15, C25.
   a = mín(0,30; 0,3·0,12 = 0,036) = 0,036 → l = 1,072 m
   Md = 30·1,072²/8 = 30·1,149184/8 = 4,30944 kN·m/m;  V = 5·30·1,072/8 = 20,100 kN/m
   d = 0,06 − 0,004 = 0,056 m; c = 0,06 − 0,008 = 0,052 m ≥ 30 mm (CAA II) ✓
   σcd = 0,85·25/1,4 = 15,17857 MPa; 2Md/σcd = 8,61888/15 178,57 = 5,67832e-4;
   d² = 3,136e-3 → √(2,568168e-3) = 0,0506771 → y = 0,0053229; x = y/0,8 = 0,0066536; x/d = 0,1188
   As = 4,30944/(434 782,6·(0,056 − 0,0026615)) = 4,30944/(434 782,6·0,0533385) = 1,85826 cm²/m
   fctm = 0,3·25^(2/3) = 2,564964 MPa; Md,mín = 0,8·(0,12²/6)·1,3·2 564,964 = 0,8·0,0024·3 334,453
   = 6,40215 kN·m/m; 2·6,40215/15 178,57 = 8,43573e-4 → √(3,136e-3 − 8,43573e-4) = 0,0478793 →
   y = 0,0081207; As,mín = 6,40215/(434 782,6·0,0519396) = 2,83501 cm²/m (> 0,15 %·12 = 1,80)
   → As,nec = 2,835 cm²/m ≤ Ø8 c/15 = 0,50265/0,15 = 3,3510 ✓
   τRd = 0,25·0,7·2,564964/1,4 = 0,3206205 MPa; ρ1 = 3,3510e-4/0,056 = 0,0059840;
   VRd1 = 320,6205·(1,2 + 0,239359)·0,056 = 25,8433 kN/m ≥ 20,1 ✓
   Fissuração com p_ser = 20 kPa: M_ser = 20·1,149184/8 = 2,87296; αe·As = 15·3,3510e-4 = 5,02655e-3;
   x_II = −5,02655e-3 + √(5,02655e-3² + 2·5,02655e-3·0,056) = 0,0192271 m;
   σs = 2,87296/(3,3510e-4·(0,056 − 0,0064090)) = 172,881 MPa;
   Acri = mín(0,15; 15·0,008) · mín(0,064 + 0,06; 0,12) = 0,12·0,12 = 0,0144 m²; ρr = 3,49066e-3;
   wk1 = 8/(12,5·2,25)·172,881/210 000·3·172,881/2,564964 = 0,04735 mm; wk2 = 0,27887 → wk = 0,0473
   Com p_d = 40: V = 5·40·1,072/8 = 26,80 > 25,84 → cortante Não atende (flexão atende).

B) Espessura insuficiente: p_d = 150, l0 = 1,50, t 0,60, h 0,06, Ø6,3 c/10, C25:
   a = mín(0,30; 0,018) → l = 1,536; Md = 150·1,536²/8 = 44,2368 kN·m/m; d = 0,03 − 0,00315 =
   0,02685; d² − 2Md/σcd = 7,20923e-4 − 5,82877e-3 < 0 → seção insuficiente (Não atende).

C) Trecho do exemplo (ESPACADA D 0,60 s 1,00, H 3, γ 18, φ' 30°, q 10, Rankine; vedação 10 cm,
   Ø6,3 c/15, C30, cota_fim = fundo): Ka = 1/3; p_k(z = 3) = (10 + 18·3)/3 = 21,3333 kPa;
   γf = máx(γ_terra 1,4; γ_q 1,4) = 1,4 → p_d = 29,8667 kPa.
   Geometria: R = 0,30, R − h/2 = 0,25 → t = 2·√(0,09 − 0,0625) = 2·0,165831 = 0,331662 m;
   l0 = 1,00 − 0,331662 = 0,668338 m (s − D seria 0,40); a = mín(0,165831; 0,03) = 0,03 →
   l = 0,728338 m; l² = 0,530476.
   Md = 29,8667·0,530476/8 = 1,98044 kN·m/m; V = 5·29,8667·0,728338/8 = 13,5956 kN/m;
   d = 0,05 − 0,00315 = 0,04685; σcd = 18,21429 MPa; 2Md/σcd = 2,17460e-4;
   √(2,194923e-3 − 2,17460e-4) = 0,0444687 → y = 0,0023813; As = 1,98044/(434 782,6·0,0456594) =
   0,99761 cm²/m.
   Md,mín = 0,8·(0,1²/6)·1,3·2 896,468 = 5,02054; 2·5,02054/18 214,29 = 5,51275e-4;
   √(2,194923e-3 − 5,51275e-4) = 0,0405419 → y = 0,0063081; As,mín = 5,02054/(434 782,6·0,043696)
   = 2,64264 cm²/m > As,ef = 2,0782 (Ø6,3 c/15) → flexão NÃO ATENDE.
   fctm(30) = 2,896468; τRd = 0,3620585 MPa; ρ1 = 2,07816e-4/0,04685 = 0,0044358;
   VRd1 = 362,0585·(1,2 + 0,177431)·0,04685 = 23,3646 kN/m ≥ 13,60 ✓
   ELS (permanente): p_ser = (0,7·10 + 54)/3 = 20,3333 kPa; M_ser = 20,3333·0,530476/8 = 1,34829;
   x_II = 0,0142553 → σs = 1,34829/(2,07816e-4·(0,04685 − 0,0047518)) = 154,113 MPa;
   wk1 = 6,3/(12,5·2,25)·154,113/210 000·3·154,113/2,896468 = 0,02624 mm (wk2 = 0,2067).
   Com Ø8 c/15 (As,ef 3,3510): d = 0,046; As,mín (d/h 0,46): √(2,116e-3 − 5,51275e-4) = 0,0395566 →
   y = 0,0064434 → As,mín = 5,02054/(434 782,6·0,0427783) = 2,69932 cm²/m ≤ 3,3510 ✓;
   As(Md) = 1,01706; VRd1 = 362,0585·(1,2 + 40·0,0072848)·0,046 = 24,8387 → atende; wk = 0,01397 mm.
   Água: γsat 20, NA contido na cota 1,0 (z_w = 2): σ'v(3) = 10 + 36 + 10 = 56 → σa = 18,6667;
   u = 10 → p_k = 28,6667; com NA escavado também na cota 1,0: u_e(3) = 10 → p_k = 18,6667.
   cota_fim = 1,0 (z_fim = 2): p_k = (10 + 36)/3 = 15,3333 kPa e o trecho descoberto de z = 2 a 3
   reprova pelo arqueamento (limite 0).
"""
import pytest

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import vedacao as V


def _ap(v, ref, rel=2e-3, abs_=1e-9):
    return abs(v - ref) <= max(rel * abs(ref), abs_)


def _proj(tipo='ESPACADA', ved='nenhuma', s=1.0, lim=None, provisoria=False, gsat=None,
          na_c=None, na_e=None, cota_fim=None, h=0.10, barras=None):
    p = P.example()
    seg = p['segments'][0]
    seg['typology'] = 'CORTINA'
    seg['cortina'].update(tipo=tipo, s=s, provisoria=provisoria, na_contido=na_c,
                          na_escavado=na_e)
    seg['cortina']['vedacao'].update(tipo=ved, cota_fim=cota_fim, espessura=h)
    if barras is not None:
        seg['cortina']['vedacao']['barras'] = barras
    if gsat is not None:
        seg['soil']['gamma_sat'] = gsat
    if lim is not None:
        seg['criteria']['cortina']['vao_livre_sem_vedacao'] = lim
    return P.validate(p)


def _seg(**kw):
    return _proj(**kw)['segments'][0]


def _ck(r, nome):
    return next(c for c in r['checks'] if c['verificacao'] == nome)


# ------------------------------------------------------------------ 0) arqueamento
def test_sem_vedacao_vao_livre_reprova_com_limite_padrao():
    r = V.verificar_vedacao(_seg())
    assert _ap(r['vao_livre'], 0.40)
    ck = _ck(r, V.VERIF_ARQ)
    assert ck['estado'] == EST.NAO_ATENDE and r['estado'] == EST.NAO_ATENDE
    assert 'vedação necessária' in ck['detalhe']
    assert ck['elemento'] == 'vedacao' and 'D-69' in ck['fonte']


def test_sem_vedacao_vao_livre_atende_com_limite_informado():
    r = V.verificar_vedacao(_seg(lim=0.50))
    assert _ck(r, V.VERIF_ARQ)['estado'] == EST.ATENDE
    assert V.verificar_vedacao(_seg(lim=0.40))['estado'] == EST.ATENDE     # igual ao limite


@pytest.mark.parametrize('tipo,s', [('JUSTAPOSTA', 0.60), ('SECANTE', 0.50)])
def test_justaposta_e_secante_nao_aplicavel(tipo, s):
    r = V.verificar_vedacao(_seg(tipo=tipo, s=s))
    assert r['estado'] == EST.NAO_APLICAVEL
    assert r['checks'][0]['estado'] == EST.NAO_APLICAVEL


def test_projeto_usa_s_real_da_geometria():
    p = _proj(s=1.20)
    r = V.vedacao_projeto(p, 0)
    assert _ap(r['vao_livre'], 10 / 9 - 0.60, 1e-9)            # 0,51111
    assert _ap(V.verificar_vedacao(p['segments'][0])['vao_livre'], 0.60)   # s informado


def test_trecho_nao_cortina_erro():
    p = P.validate(P.example())
    with pytest.raises(ValueError):
        V.verificar_vedacao(p['segments'][0])


# ------------------------------------------------------------------ funções puras
def test_vao_calculo_e_esforcos():
    assert _ap(V.vao_calculo(1.0, 0.12, 0.60), 1.072, 1e-12)
    assert _ap(V.vao_calculo(0.40, 1.50, 0.60), 1.00, 1e-12)       # a = t/2 → l = l0 + t
    assert _ap(V.corda_plano_medio(0.60, 0.10), 0.331662, 1e-5)
    assert _ap(V.vao_livre_plano_medio(1.0, 0.60, 0.10), 0.668338, 1e-5)
    assert _ap(V.corda_plano_medio(0.60, 0.60), 0.60, 1e-12)       # plano médio no eixo: t = D
    e = V.esforcos_laje(30., 1.072)
    assert _ap(e['M'], 4.30944, 1e-9) and _ap(e['V'], 20.1, 1e-9)
    t = V.posicao_tela(0.12, 8.)
    assert _ap(t['d'], 0.056, 1e-9) and _ap(t['c'], 0.052, 1e-9)


def test_laje_caso_A_flexao_cortante_fissuracao():
    r = V.dimensionar_laje(30., 1.0, 0.60, 0.12, dict(diameter=8., spacing=0.15), 25., 500., 1.4,
                           1.15, 'II', p_ser=20.)
    assert _ap(r['l'], 1.072) and _ap(r['M_d'], 4.30944) and _ap(r['V_d'], 20.100)
    assert _ap(r['flexao']['x_d'], 0.1188)
    assert _ap(r['As_calc'] * 1e4, 1.85826)
    assert _ap(r['Md_min'], 6.40215)
    assert _ap(r['As_min'] * 1e4, 2.83501)
    assert _ap(r['As_nec'] * 1e4, 2.83501)
    assert _ap(r['As_ef'] * 1e4, 3.3510)
    assert _ap(r['VRd1'], 25.8433)
    assert _ap(r['wk'], 0.04735)
    assert r['estado'] == EST.ATENDE
    assert _ck(r, V.VERIF_COB)['estado'] == EST.ATENDE
    assert _ap(_ck(r, V.VERIF_FISS)['sigma_s'] / 1000, 172.881)


def test_laje_caso_A_cortante_reprova_com_p_40():
    r = V.dimensionar_laje(40., 1.0, 0.60, 0.12, dict(diameter=8., spacing=0.15), 25., 500., 1.4,
                           1.15, 'II')
    assert _ap(r['V_d'], 26.80)
    assert _ck(r, V.VERIF_CORT)['estado'] == EST.NAO_ATENDE
    assert _ck(r, V.VERIF_FLEX)['estado'] == EST.ATENDE
    assert _ck(r, V.VERIF_FISS)['estado'] == EST.NAO_APLICAVEL       # p_ser None (provisória)


def test_laje_espessura_insuficiente():
    r = V.dimensionar_laje(150., 1.5, 0.60, 0.06, dict(diameter=6.3, spacing=0.10), 25., 500.,
                           1.4, 1.15, 'II')
    assert _ap(r['M_d'], 44.2368)
    ck = _ck(r, V.VERIF_FLEX)
    assert r['As_calc'] is None and ck['estado'] == EST.NAO_ATENDE
    assert 'insuficiente' in ck['detalhe'].lower()
    assert r['estado'] == EST.NAO_ATENDE


def test_detalhamento_e_cobrimento_reprovam():
    # Ø12,5 em h = 0,08: Ø > h/8 = 10 mm; c = 0,04 − 0,0125 = 27,5 mm < 30 mm (CAA II)
    r = V.dimensionar_laje(10., 0.5, 0.60, 0.08, dict(diameter=12.5, spacing=0.20), 25., 500.,
                           1.4, 1.15, 'II')
    assert _ck(r, V.VERIF_DET)['estado'] == EST.NAO_ATENDE
    assert _ck(r, V.VERIF_COB)['estado'] == EST.NAO_ATENDE
    assert _ap(r['c'], 0.0275)


# ------------------------------------------------------------------ C) trecho
def test_trecho_concreto_projetado_exemplo():
    # tela Ø6,3 c/15 (padrão anterior ao item 8.20a, D-111) fixada: entrada dos oráculos abaixo; a
    # tela padrão nova (Ø8 c/15) atende o As,mín — tests/test_cortina_padroes.py
    r = V.verificar_vedacao(_seg(ved='concreto_projetado', barras=dict(diameter=6.3, spacing=0.15)))
    assert _ap(r['p_k'], 21.3333) and _ap(r['z_p'], 3.0)
    assert _ap(r['gamma_f'], 1.4) and _ap(r['p_d'], 29.8667)
    assert _ap(r['vao_livre'], 0.40)                                # arqueamento: s − D
    assert _ap(r['t_apoio'], 0.331662) and _ap(r['l0_plano_medio'], 0.668338)
    L = r['laje']
    assert _ap(L['l'], 0.728338) and _ap(L['M_d'], 1.98044) and _ap(L['V_d'], 13.5956)
    assert _ap(L['As_calc'] * 1e4, 0.99761)
    assert _ap(L['Md_min'], 5.02054) and _ap(L['As_min'] * 1e4, 2.64264)
    assert _ap(L['As_nec'] * 1e4, 2.64264)
    assert _ap(L['VRd1'], 23.3646)
    assert _ap(r['p_ser'], 20.3333) and _ap(L['wk'], 0.02624)
    assert _ck(r, V.VERIF_FLEX)['estado'] == EST.NAO_ATENDE         # As,mín 2,64 > 2,08
    assert _ck(r, V.VERIF_CORT)['estado'] == EST.ATENDE
    assert r['estado'] == EST.NAO_ATENDE
    assert all(c['verificacao'] != V.VERIF_ARQ for c in r['checks'])
    assert 'D-69' in _ck(r, V.VERIF_FLEX)['memoria'][0]


def test_trecho_exemplo_com_phi8_atende():
    r = V.verificar_vedacao(_seg(ved='concreto_projetado', barras=dict(diameter=8., spacing=0.15)))
    L = r['laje']
    assert _ap(L['d'], 0.046) and _ap(L['As_min'] * 1e4, 2.69932)
    assert _ap(L['As_calc'] * 1e4, 1.01706) and _ap(L['VRd1'], 24.8387)
    assert _ap(L['wk'], 0.01397)
    assert r['estado'] == EST.ATENDE


def test_trecho_provisoria_sem_els():
    r = V.verificar_vedacao(_seg(ved='concreto_projetado', provisoria=True))
    assert r['p_ser'] is None
    assert _ck(r, V.VERIF_FISS)['estado'] == EST.NAO_APLICAVEL


def test_trecho_agua_contida_e_diferenca_liquida():
    r = V.verificar_vedacao(_seg(ved='concreto_projetado', gsat=20., na_c=1.0))
    assert _ap(r['p_k'], 28.6667)
    r2 = V.verificar_vedacao(_seg(ved='concreto_projetado', gsat=20., na_c=1.0, na_e=1.0))
    assert _ap(r2['p_k'], 18.6667)


def test_trecho_vedacao_acima_do_fundo():
    r = V.verificar_vedacao(_seg(ved='concreto_projetado', cota_fim=1.0))
    assert _ap(r['z_fim'], 2.0) and _ap(r['p_k'], 15.3333)
    ck = _ck(r, V.VERIF_ARQ)
    assert ck['estado'] == EST.NAO_ATENDE and 'vedação necessária' in ck['detalhe']
    assert r['estado'] == EST.NAO_ATENDE
    # com limite que admite o vão, o trecho descoberto passa (a laje Ø6,3 reprova pelo As,mín)
    r2 = V.verificar_vedacao(_seg(ved='concreto_projetado', cota_fim=1.0, lim=0.5))
    assert _ck(r2, V.VERIF_ARQ)['estado'] == EST.ATENDE


def test_trecho_espessura_insuficiente():
    # h = 0,05 com Ø6,3: a tela centrada não tem cobrimento: c = 0,025 − 0,0063 = 18,7 mm < 30 mm
    r = V.verificar_vedacao(_seg(ved='concreto_projetado', h=0.05))
    assert _ck(r, V.VERIF_COB)['estado'] == EST.NAO_ATENDE
    assert r['estado'] == EST.NAO_ATENDE
