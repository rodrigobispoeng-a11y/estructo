"""Item 8.16: viga de coroamento da cortina em balanço — verificações construtivas (D-78, D-84, D-98).

ORÁCULOS À MÃO (só aritmética; fórmulas da NBR 6118:2026 citadas; nenhum número tirado do código)

Viga padrão (D-78) — padrão de fábrica ATÉ o item 8.20a, fixado explicitamente em `_proj` (o padrão
novo, h 0,65 com 3 ramos e pele 3 Ø12,5, é o caso 12 e tests/test_cortina_padroes.py; D-111):
b = D + 0,20 = 0,80 m, h = 0,60 m; 4 Ø16 em cima e 4 Ø16 embaixo; estribo Ø8 c/10
com 2 ramos; C30, CA-50, γc 1,4, γs 1,15, CAA II; cobrimento da viga = `cover_soil` dos materiais =
0,05 m (face em contato com o solo — D-98); estaca D 0,60 com 8 Ø16, espiral Ø6,3, c 0,075.
Em balanço sem tirantes a viga não tem carga calculada (D-78): VSd = 0, MSd = 0.

1) Largura (D-84): b = 0,80 ≥ max(D, Dp) = 0,60 ✓ (b < D + 0,20 só gera aviso — padrão prático).

2) Ancoragem reta das barras da estaca na viga (9.3.1, 9.3.2.1, 9.4.2.4, 9.4.2.5):
   barra vertical → boa aderência (9.3.1 a, inclinação > 45°): η1 = 2,25 (CA-50), η2 = 1, η3 = 1
   fctm = 0,3·30^(2/3) = 0,3·9,654894 = 2,896468 MPa (8.2.5)
   fctd = 0,7·2,896468/1,4 = 1,448234 MPa;  fbd = 2,25·1,448234 = 3,258527 MPa
   fyd = 500/1,15 = 434,7826 MPa
   ℓb(Ø16) = (16/4)·434,7826/3,258527 = 4·133,4292 = 533,72 mm ≥ 25Ø = 400 → ℓb = 0,53372 m
   ℓb,mín = máx(0,3·0,53372 = 0,16012; 10Ø = 0,16; 0,10) = 0,16012 m
   As,calc/As,ef = 1 (conservador, D-98; no arrasamento da cortina em balanço M = 0)
   ℓb,nec = 1·0,53372 = 0,53372 m ≥ ℓb,mín
   ℓ_disp PADRÃO (conservador, D-98: a barra para sob a camada superior — estribo Ø8 e longitudinal
   superior Ø16): ℓ_disp = h − c − Øt − Ø_sup = 0,60 − 0,05 − 0,008 − 0,016 = 0,526 m < 0,53372 ✗
   → a viga padrão NÃO ATENDE a ancoragem; h mínimo = 0,53372 + 0,05 + 0,008 + 0,016 = 0,60772 m.
   Opção ℓ_disp = h − c (barra entre estribos e longitudinais): 0,60 − 0,05 = 0,55 ≥ 0,53372 ✓;
   h mínimo = 0,53372 + 0,05 = 0,58372 m.
   h = 0,55 (modo padrão) → ℓ_disp = 0,55 − 0,074 = 0,476 < 0,53372 ✗ (h insuficiente).
   h = 0,65 (modo padrão) → ℓ_disp = 0,65 − 0,074 = 0,576 ≥ 0,53372 ✓.
   Ø20 na estaca, h 0,60: ℓb = 5·434,7826/3,258527 = 667,15 mm → 0,66715 > 0,526 ✗.
   Razão 0,5 (opcional): ℓb,nec = máx(0,5·0,53372 = 0,26686; 0,16012) = 0,26686 m.
   Gancho opcional (9.4.2.5: α = 0,7 com cobrimento normal ao plano do gancho ≥ 3Ø): cobrimento
   lateral da barra = b/2 − (r_s + Ø/2); r_s = 0,30 − 0,075 − 0,0063 − 0,008 = 0,2107 m →
   0,40 − 0,2187 = 0,1813 ≥ 3·0,016 = 0,048 → α = 0,7; ℓb,nec = 0,7·0,53372 = 0,37360 m; altura do
   gancho a 90° (Tab. 9.1, CA-50 Ø < 20: pino 5Ø = 0,08 m) = D/2 + Ø = 0,04 + 0,016 = 0,056 m;
   ocupa 0,37360 + 0,056 = 0,42960 m ≤ 0,476 (h 0,55, ℓ_disp padrão) ✓ — mas com AVISO: a NBR
   6118:2026, 9.4.2.1, não admite gancho em barra que tende a ser comprimida (a barra da estaca alterna
   tração e compressão; D-98).

3) Longitudinal mínima por face (17.3.5.2.1, Tab. 17.3: C30, CA-50 → ρmín = 0,150 %):
   As,mín = 0,0015·0,80·0,60 = 7,20 cm² por face; 4 Ø16 = 4·2,010619 = 8,0425 cm² ✓
   3 Ø16 = 6,0319 cm² < 7,20 ✗.  Máxima (17.3.5.2.4): 4 %·0,48 = 192 cm² ✓.

4) Pele (17.3.5.2.3): h = 0,60 ≤ 0,60 → dispensada (Não aplicável).
   Teto da 17.3.5.2.3 ("não sendo necessária uma armadura superior a 5 cm²/m por face"), com a
   altura h da face (D-98): As,pele = mín(0,10 %·b·h; 5 cm²/m·h).
   h = 0,70, b 0,80 sem pele: 0,001·0,80·0,70 = 5,60 cm²; teto 5·0,70 = 3,50 cm² → 3,50 cm² ✗.
   b 0,40, h 0,70 (função pura, D 0,30): 0,001·0,40·0,70 = 2,80 < 3,50 → 2,80 cm² (teto não governa).
   3 Ø12,5 por face = 3·1,227185 = 3,6816 ≥ 3,50 ✓; espaçamento entre os eixos das longitudinais
   (0,05 + 0,008 + 0,008 = 0,066 de cada face): (0,70 − 2·0,066)/(3 + 1) = 0,568/4 = 0,142 ≤ 0,20 ✓.
   2 Ø12,5 = 2,4544 < 3,50 ✗.  1 Ø16 por face (2,0106): 0,568/2 = 0,284 > 0,20 ✗ (e área ✗).
   1 Ø32 = 8,0425 ≥ 3,50 (área ✓), espaçamento 0,284 ✗.
   h = 0,65, b 0,80: mín(5,20; 3,25) = 3,25 cm²; 3 Ø12,5 ✓, (0,65 − 0,132)/4 = 0,1295 ≤ 0,20 ✓.

5) Estribos mínimos (17.4.1.1.1): ρsw,mín = 0,2·fctm/fywk = 0,2·2,896468/500 = 0,00115859;
   (Asw/s)mín = ρsw·bw = 0,00115859·0,80 = 9,2687e-4 m²/m = 9,2687 cm²/m;
   Ø8 c/10, 2 ramos: 2·0,502655/0,10 = 10,0531 cm²/m ✓;  Ø8 c/12: 8,3776 cm²/m ✗.

6) Ø do estribo (18.3.3.2): 5 mm ≤ 8 mm ≤ b/10 = 80 mm ✓.

7) Espaçamento longitudinal dos estribos (18.3.3.2, VSd = 0 ≤ 0,67·VRd2):
   d = h − c − Øt − Ø/2 = 0,60 − 0,05 − 0,008 − 0,008 = 0,534 m; smáx = mín(0,6·0,534 = 0,3204;
   0,30) = 0,30 m; s = 0,10 ✓.

8) Espaçamento transversal entre ramos (18.3.3.2, VSd = 0 ≤ 0,20·VRd2): st,máx = mín(d; 0,80) =
   0,534 m; ramos extremos a b − 2c − Øt = 0,80 − 0,10 − 0,008 = 0,692 m; 2 ramos → st = 0,692 >
   0,534 ✗ (a viga padrão também NÃO ATENDE por isso); 3 ramos → 0,692/2 = 0,346 ✓.

12) Viga que atende tudo: h 0,65, estribo Ø8 c/10 com 3 ramos, pele 3 Ø12,5 por face:
    ancoragem 0,53372 ≤ 0,576 ✓; d = 0,65 − 0,066 = 0,584; smáx = mín(0,3504; 0,30) = 0,30 ✓;
    st,máx = 0,584 ≥ 0,346 ✓; pele 3,6816 ≥ 3,25 ✓ e 0,1295 ≤ 0,20 ✓; As,mín = 0,0015·0,80·0,65 =
    7,80 cm² ≤ 8,0425 ✓; Asw/s,mín 9,2687 ≤ 3·0,502655/0,10 = 15,0796 ✓.

9) Espaçamento livre horizontal das longitudinais (18.3.2.2; sem dmáx no modelo):
   (0,80 − 2·0,05 − 2·0,008 − 4·0,016)/3 = 0,62/3 = 0,20667 ≥ máx(20 mm; Ø 16 mm) ✓.

10) Cobrimento (Tab. 7.2, CAA II, em contato com o solo): 0,05 ≥ 0,03 ✓.

11) Cabeça da estaca dentro dos estribos da viga: face interna dos estribos a b/2 − c − Øt = 0,40 −
    0,05 − 0,008 = 0,342 m do eixo ≥ r_s + Ø/2 = 0,2187 ✓;  b 0,40 (< D, função pura): 0,20 − 0,058
    = 0,142 < 0,2187 ✗ e largura ✗.
"""
import copy

import pytest

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import viga_coroamento as VG


def _ap(v, ref, rel=2e-3, abs_=1e-9):
    return abs(v - ref) <= max(rel * abs(ref), abs_)


# viga D-78 e espiral Ø6,3 c/15 da estaca: padrões ANTERIORES ao item 8.20a (D-111), entradas dos
# oráculos deste arquivo — fixados aqui para os oráculos não dependerem do padrão de fábrica
# (8.25a, D-129: as longitudinais 4 Ø16 da D-78 também ficam fixadas — o padrão passou a 5 Ø16)
VIGA_D78 = dict(h=0.60, long_sup=dict(n=4, diameter=16.), long_inf=dict(n=4, diameter=16.),
                estribo=dict(diameter=8., spacing=0.10, ramos=2), pele=dict(n=0, diameter=10.))
ESPIRAL_ANTIGA = dict(diameter=6.3, passo=0.15)


def _proj(**viga):
    p = P.example()
    seg = p['segments'][0]
    seg['typology'] = 'CORTINA'
    seg['cortina']['viga'].update(copy.deepcopy(VIGA_D78))
    seg['cortina']['armadura']['espiral'] = dict(ESPIRAL_ANTIGA)
    seg['cortina']['viga'].update(viga)
    return P.validate(p)


def _seg(**viga):
    return _proj(**viga)['segments'][0]


def _ck(r, nome):
    return next(c for c in r['checks'] if c['verificacao'] == nome)


def _pura(**kw):
    """Viga padrão pela função pura (permite dados que a validação de entrada recusa)."""
    arg = dict(b=0.80, h=0.60, D=0.60, long_sup=dict(n=4, diameter=16.),
               long_inf=dict(n=4, diameter=16.), estribo=dict(diameter=8., spacing=0.10, ramos=2),
               pele=dict(n=0, diameter=10.),
               estaca=dict(n=8, diameter=16., espiral=dict(diameter=6.3), cobrimento=0.075),
               fck=30., fyk=500., gamma_c=1.4, gamma_s=1.15, cobrimento=0.05, caa='II')
    arg.update(kw)
    return VG.verificar_viga(**arg)


# ------------------------------------------------------------------ viga padrão
def test_viga_padrao_valores():
    r = VG.verificar_viga_trecho(_seg())
    assert _ap(r['cobrimento'], 0.05)
    assert _ap(r['d'], 0.534)
    an = r['ancoragem']
    assert an['boa_aderencia'] is True
    assert _ap(an['fbd'], 3.258527)
    assert _ap(an['lb'], 0.53372)
    assert _ap(an['lb_min'], 0.16012)
    assert _ap(an['lb_nec'], 0.53372)
    assert an['razao'] == 1. and an['alfa'] == 1.
    assert _ap(an['l_disp'], 0.526)                                      # h − c − Øt − Ø_sup
    assert _ap(an['h_min'], 0.60772)
    assert _ap(r['As_min'] * 1e4, 7.20)
    assert _ap(r['As_sup'] * 1e4, 8.0425) and _ap(r['As_inf'] * 1e4, 8.0425)
    assert _ap(r['As_max'] * 1e4, 192.)
    assert _ap(r['rho_sw_min'], 0.00115859)
    assert _ap(r['Asw_s_min'] * 1e4, 9.2687)
    assert _ap(r['Asw_s'] * 1e4, 10.0531)
    assert _ap(r['s_max'], 0.30)
    assert _ap(r['st_max'], 0.534)
    assert _ap(r['st'], 0.692)
    assert _ap(r['s_livre'], 0.20667)
    assert _ap(r['As_pele_min'], 0.)


def test_viga_padrao_checks():
    r = VG.verificar_viga_trecho(_seg())
    atende = (VG.VERIF_LARGURA, VG.VERIF_AS_MIN_SUP, VG.VERIF_AS_MIN_INF,
              VG.VERIF_AS_MAX, VG.VERIF_ESTRIBO_MIN, VG.VERIF_ESTRIBO_PHI, VG.VERIF_ESTRIBO_S,
              VG.VERIF_LONG_S, VG.VERIF_COBRIMENTO, VG.VERIF_CABECA)
    for nome in atende:
        assert _ck(r, nome)['estado'] == EST.ATENDE, nome
    assert _ck(r, VG.VERIF_PELE)['estado'] == EST.NAO_APLICAVEL          # h = 0,60: dispensada
    # 2 ramos em b 0,80: ramos a 0,692 > st,máx 0,534 (18.3.3.2) → a viga padrão não atende
    assert _ck(r, VG.VERIF_RAMOS)['estado'] == EST.NAO_ATENDE
    # ℓ_disp padrão 0,526 < ℓb,nec 0,53372 → ancoragem não atende (h mínimo 0,608)
    ck = _ck(r, VG.VERIF_ANCORAGEM)
    assert ck['estado'] == EST.NAO_ATENDE and '0,608' in ck['detalhe']
    assert r['estado'] == EST.NAO_ATENDE
    for ck in r['checks']:
        assert ck['elemento'] == 'viga_coroamento'
        assert ck['fonte']
    assert 'D-78' in ' '.join(r['avisos'])                              # sem carga calculada


def test_h65_quatro_ramos_e_pele_atende_tudo():
    r = VG.verificar_viga_trecho(_seg(h=0.65, estribo=dict(diameter=8., spacing=0.10, ramos=4),
                                      long_sup=dict(n=5, diameter=16.), long_inf=dict(n=5, diameter=16.),
                                      pele=dict(n=3, diameter=12.5)))
    assert _ap(r['st'], 0.692 / 3) and _ap(r['st_max'], 0.584) and _ap(r['d'], 0.584)
    assert _ap(r['ancoragem']['l_disp'], 0.576)
    assert _ap(r['As_pele_min'] * 1e4, 3.25) and _ap(r['s_pele'], 0.1295)
    assert _ap(r['As_min'] * 1e4, 7.80)
    assert _ap(r['Asw_s'] * 1e4, 20.1062)
    assert r['estado'] == EST.ATENDE


def test_tres_ramos_em_h60_ainda_reprova_na_ancoragem():
    r = VG.verificar_viga_trecho(_seg(estribo=dict(diameter=8., spacing=0.10, ramos=3)))
    assert _ck(r, VG.VERIF_RAMOS)['estado'] == EST.ATENDE
    assert _ck(r, VG.VERIF_ANCORAGEM)['estado'] == EST.NAO_ATENDE


def test_ancoragem_opcao_h_menos_c():
    r = VG.verificar_viga_trecho(_seg(), ldisp_modo='cobrimento')
    an = r['ancoragem']
    assert _ap(an['l_disp'], 0.55) and _ap(an['h_min'], 0.58372)
    assert _ck(r, VG.VERIF_ANCORAGEM)['estado'] == EST.ATENDE
    with pytest.raises(ValueError):
        _pura(ldisp_modo='outro')


# ------------------------------------------------------------------ reprovações
def test_largura_menor_que_D_reprova():
    r = _pura(b=0.40)
    assert _ck(r, VG.VERIF_LARGURA)['estado'] == EST.NAO_ATENDE
    assert _ck(r, VG.VERIF_CABECA)['estado'] == EST.NAO_ATENDE
    assert r['estado'] == EST.NAO_ATENDE


def test_largura_abaixo_do_padrao_so_avisa():
    r = _pura(b=0.65)
    assert _ck(r, VG.VERIF_LARGURA)['estado'] == EST.ATENDE
    assert any('D + 0,10' in a for a in r['avisos'])          # 0,65 < 0,60 + 0,10 (aviso desde 13/11/2026 só abaixo de D + 0,10)
    assert not any('D + 0,10' in a for a in _pura(b=0.70)['avisos'])   # 0,70 = D + 0,10: sem aviso
    assert not any('D + 0,10' in a for a in _pura()['avisos'])


def test_largura_secante_usa_maior_diametro():
    r = _pura(b=0.65, D_max=0.70)
    assert _ck(r, VG.VERIF_LARGURA)['estado'] == EST.NAO_ATENDE


def test_altura_insuficiente_para_ancoragem():
    r = VG.verificar_viga_trecho(_seg(h=0.55))
    an = r['ancoragem']
    assert _ap(an['l_disp'], 0.476)
    ck = _ck(r, VG.VERIF_ANCORAGEM)
    assert ck['estado'] == EST.NAO_ATENDE
    assert _ap(ck['valor'], 0.476) and _ap(ck['limite'], 0.53372)
    assert '0,608' in ck['detalhe']                                      # h mínimo 0,60772 m


def test_ancoragem_phi20_reprova_em_h60():
    r = _pura(estaca=dict(n=8, diameter=20., espiral=dict(diameter=6.3), cobrimento=0.075))
    assert _ap(r['ancoragem']['lb'], 0.66715)
    assert _ck(r, VG.VERIF_ANCORAGEM)['estado'] == EST.NAO_ATENDE


def test_ancoragem_razao_informada():
    r = _pura(razao=0.5)
    assert _ap(r['ancoragem']['lb_nec'], 0.26686)
    r = _pura(razao=0.1)                                                 # ℓb,mín governa
    assert _ap(r['ancoragem']['lb_nec'], 0.16012)


def test_ancoragem_com_gancho_opcional():
    r = _pura(h=0.55, gancho=True)
    an = r['ancoragem']
    assert an['alfa'] == pytest.approx(0.7)
    assert _ap(an['cob_lateral'], 0.1813)
    assert _ap(an['lb_nec'], 0.37360)
    assert _ap(an['altura_gancho'], 0.056)
    assert _ap(an['l_ocupado'], 0.42960) and _ap(an['l_disp'], 0.476)
    assert _ck(r, VG.VERIF_ANCORAGEM)['estado'] == EST.ATENDE
    # 9.4.2.1: gancho não admitido em barra que tende a ser comprimida → aviso e memória
    assert any('9.4.2.1' in a and 'comprimid' in a for a in r['avisos'])
    assert any('9.4.2.1' in m for m in _ck(r, VG.VERIF_ANCORAGEM)['memoria'])
    assert not any('9.4.2.1' in a for a in _pura(h=0.55)['avisos'])


def test_longitudinal_minima_reprova_com_3_barras():
    r = VG.verificar_viga_trecho(_seg(long_inf=dict(n=3, diameter=16.)))
    assert _ap(r['As_inf'] * 1e4, 6.0319)
    assert _ck(r, VG.VERIF_AS_MIN_INF)['estado'] == EST.NAO_ATENDE
    assert _ck(r, VG.VERIF_AS_MIN_SUP)['estado'] == EST.ATENDE


def test_pele_exigida_acima_de_60cm_com_teto():
    r = VG.verificar_viga_trecho(_seg(h=0.70))
    assert _ap(r['As_pele_min'] * 1e4, 3.50)                            # teto 5 cm²/m·0,70 m
    ck = _ck(r, VG.VERIF_PELE)
    assert ck['estado'] == EST.NAO_ATENDE and 'pele' in ck['detalhe']


def test_pele_sem_teto_em_viga_estreita():
    r = _pura(b=0.40, h=0.70, D=0.30)
    assert _ap(r['As_pele_min'] * 1e4, 2.80)
    assert VG.armadura_pele_minima(0.80, 0.60) == 0.


def test_pele_atende_com_3_phi_12_5():
    r = VG.verificar_viga_trecho(_seg(h=0.70, pele=dict(n=3, diameter=12.5)))
    assert _ap(r['As_pele'] * 1e4, 3.6816)
    assert _ap(r['s_pele'], 0.142)
    assert _ck(r, VG.VERIF_PELE)['estado'] == EST.ATENDE


@pytest.mark.parametrize('pele', [dict(n=2, diameter=12.5), dict(n=1, diameter=16.)])
def test_pele_insuficiente(pele):
    r = VG.verificar_viga_trecho(_seg(h=0.70, pele=pele))
    assert _ck(r, VG.VERIF_PELE)['estado'] == EST.NAO_ATENDE


def test_pele_espacamento_maior_que_20cm():
    # 1 Ø32 por face = 8,0425 cm² ≥ 5,60 (área ✓), mas espaçamento 0,568/(1 + 1) = 0,284 > 0,20 ✗
    r = VG.verificar_viga_trecho(_seg(h=0.70, pele=dict(n=1, diameter=32.)))
    assert _ap(r['s_pele'], 0.284)
    assert _ck(r, VG.VERIF_PELE)['estado'] == EST.NAO_ATENDE


def test_estribo_minimo_reprova_c12():
    r = VG.verificar_viga_trecho(_seg(estribo=dict(diameter=8., spacing=0.12, ramos=4)))
    assert _ap(r['Asw_s'] * 1e4, 4 * 0.502655 / 0.12)                   # 16,755 ✓ com 4 ramos
    r = _pura(estribo=dict(diameter=8., spacing=0.12, ramos=2))
    assert _ap(r['Asw_s'] * 1e4, 8.3776)
    assert _ck(r, VG.VERIF_ESTRIBO_MIN)['estado'] == EST.NAO_ATENDE


def test_espacamento_estribos_maior_que_smax():
    r = _pura(estribo=dict(diameter=10., spacing=0.35, ramos=3))
    assert _ck(r, VG.VERIF_ESTRIBO_S)['estado'] == EST.NAO_ATENDE


def test_diametro_do_estribo():
    assert _ck(_pura(estribo=dict(diameter=5., spacing=0.05, ramos=4)),
               VG.VERIF_ESTRIBO_PHI)['estado'] == EST.ATENDE
    # Ø ≥ 5 mm (18.3.3.2): Ø 4,2 (função pura; a entrada só aceita bitolas comerciais) reprova
    assert _ck(_pura(estribo=dict(diameter=4.2, spacing=0.05, ramos=4)),
               VG.VERIF_ESTRIBO_PHI)['estado'] == EST.NAO_ATENDE


def test_cobrimento_abaixo_da_tab_7_2():
    assert _ck(_pura(cobrimento=0.025), VG.VERIF_COBRIMENTO)['estado'] == EST.NAO_ATENDE


def test_concreto_da_viga_e_o_dos_materiais_nao_da_tab4():
    # hélice CAA II: Tab. 4 da NBR 6122 daria γc 2,7 (estaca); a viga usa γc 1,4 dos materiais
    seg = _seg()
    assert seg['cortina']['processo'] == 'helice_continua'
    r = VG.verificar_viga_trecho(seg)
    assert _ap(r['ancoragem']['fbd'], 3.258527)
    seg2 = copy.deepcopy(seg)
    seg2['materials']['fck'] = 40.
    r2 = VG.verificar_viga_trecho(seg2)
    # fctm(40) = 0,3·40^(2/3) = 0,3·11,696071 = 3,508821; fbd = 2,25·0,7·3,508821/1,4 = 3,947424 MPa
    assert _ap(r2['ancoragem']['fbd'], 3.947424)


def test_trecho_nao_cortina_recusa():
    p = P.example()
    with pytest.raises(ValueError):
        VG.verificar_viga_trecho(p['segments'][0])


def test_modelo_pele_padrao_e_validacao():
    # padrão de fábrica do item 8.20a (D-111): h 0,65 > 0,60 → pele 3 Ø12,5 por face (caso 12 do
    # cabeçalho: 3,6816 ≥ 3,25 cm²); antes do 8.20a era n = 0 (h 0,60, dispensada). Desde o 8.25a
    # (D-129) o bloco do 8.20a é `new_cortina_820a` (entrada fixada; o h 0,75 está em
    # tests/test_cortina_viga_075.py)
    c = P.new_cortina_820a()
    assert c['viga']['h'] == pytest.approx(0.65) and c['viga']['pele'] == dict(n=3, diameter=12.5)
    p = P.example()
    p['segments'][0]['typology'] = 'CORTINA'
    del p['segments'][0]['cortina']['viga']['pele']                      # arquivo antigo
    assert P.validate(p)['segments'][0]['cortina']['viga']['pele']['n'] == 0
    p['segments'][0]['cortina']['viga']['pele'] = dict(n=-1, diameter=10.)
    with pytest.raises(ValueError, match='pele'):
        P.validate(p)
    p['segments'][0]['cortina']['viga']['pele'] = dict(n=2, diameter=11.)
    with pytest.raises(ValueError, match='pele'):
        P.validate(p)
