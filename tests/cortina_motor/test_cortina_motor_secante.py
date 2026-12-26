"""Item 8.15: secantes — sobreposição remanescente no pé com a tolerância de verticalidade (D-70, D-97).

ORÁCULOS À MÃO (só geometria analítica e aritmética; nenhum número tirado do código)

Modelo (D-70; D-97): duas estacas vizinhas desviam, no pior caso, i·z cada uma em sentidos opostos,
com z medido da PLATAFORMA de perfuração (topo do terreno contido — onde a perfuração começa e o
desvio passa a acumular) → a distância entre eixos à profundidade z é s + 2·i·z. Logo
    e(z)   = e − 2·i·z,             e = (D + Dp)/2 − s,
    e_pe   = e − 2·i·(z_cab + L)    (z_cab = profundidade da cabeça/arrasamento; L = cabeça → pé),
    z*     = e/(2·i)                (da plataforma), e_fundo = e − 2·i·H,
    t_pe   = corda comum de círculos r1 = D/2, r2 = Dp/2 com centros a s + 2·i·(z_cab + L)
           = 2·√(r1² − a1²), a1 = (d² + r1² − r2²)/(2d)   (0 se d ≥ r1 + r2).
Nas funções puras (casos A e B) "L" é já o comprimento de desvio, da plataforma ao pé.
Critério (D-97): e_pe > 0 → Atende; e_pe ≤ 0 → Não atende (conservador; a D-70 só pedia aviso).

A) D = Dp = 0,60, s = 0,45, L = 10 m, i = 1 %:
   e = 0,60 − 0,45 = 0,15 m; 2·i·L = 2·0,01·10 = 0,20 m → e_pe = 0,15 − 0,20 = −0,05 m → NÃO ATENDE
   z* = 0,15/(2·0,01) = 7,5 m
   junta na cabeça: d = 0,45, r = 0,30 → a1 = d/2 = 0,225; t = 2·√(0,09 − 0,050625) = 2·√0,039375
   = 2·0,198431 = 0,396863 m
   junta no pé: d = 0,45 + 0,20 = 0,65 ≥ 0,60 → sem contato → t_pe = 0
   com i = 0,5 %: 2iL = 0,10 → e_pe = 0,05 → Atende; z* = 0,15/0,01 = 15 m; d_pe = 0,55;
   t_pe = 2·√(0,09 − 0,275²) = 2·√(0,09 − 0,075625) = 2·√0,014375 = 2·0,119896 = 0,239792 m

B) D = 0,80 (secundária), Dp = 0,60 (primária), s = 0,50, L = 8 m, i = 1 %:
   e = (0,80 + 0,60)/2 − 0,50 = 0,70 − 0,50 = 0,20 m; 2iL = 0,16 → e_pe = 0,04 m → ATENDE
   z* = 0,20/0,02 = 10 m
   cabeça: d = 0,50, r1 = 0,40, r2 = 0,30: a1 = (0,25 + 0,16 − 0,09)/1,00 = 0,32;
   t = 2·√(0,16 − 0,1024) = 2·√0,0576 = 2·0,24 = 0,48 m
   pé: d = 0,50 + 0,16 = 0,66: a1 = (0,4356 + 0,16 − 0,09)/1,32 = 0,5056/1,32 = 0,383030;
   r1² − a1² = 0,16 − 0,146712 = 0,013288 → h = 0,115274 → t_pe = 0,230548 m
   com L = 10 m: 2iL = 0,20 = e → e_pe = 0 → NÃO ATENDE (critério estrito, D-97).

C) Trecho do exemplo como SECANTE (D 0,60, Dp = D, s 0,45 informado; H 3,00; base_level 0 → topo
   na cota 3,00; viga h 0,60 com arrasamento automático → cabeça a z_cab = 0,60 m; ficha IMPOSTA 7,60):
   L (cabeça → pé) = H + ficha − z_cab = 3,00 + 7,60 − 0,60 = 10,00 m; z_pé = 0,60 + 10,00 = 10,60 m
   2·i·z_pé = 2·0,01·10,60 = 0,212 → e_pe = 0,15 − 0,212 = −0,062 m → NÃO ATENDE
   d_pe = 0,45 + 0,212 = 0,662 ≥ 0,60 → t_pe = 0
   z* = 0,15/0,02 = 7,5 m da plataforma → cota 3,00 − 7,50 = −4,50
   e_fundo = 0,15 − 2·0,01·3,00 = 0,15 − 0,06 = 0,090 m
   alternativa (desvio só da cabeça): 0,15 − 2·0,01·10 = −0,05 (informativo)
   i = 0,5 %: e_pe = 0,15 − 0,01·10,60 = 0,15 − 0,106 = 0,044 → Atende.
   Projeto (s REAL): trecho T1 de 10 m, n_vãos = 2·⌈10/(2·0,45)⌉ = 2·⌈11,11⌉ = 24 → s = 10/24 =
   0,416667 m; e = 0,60 − 0,416667 = 0,183333; e_pe = 0,183333 − 0,212 = −0,028667 → Não atende;
   z* = 0,183333/0,02 = 9,16667 m → cota 3,00 − 9,16667 = −6,16667.

C2) Arrasamento informado baixo: cota 1,00 → z_cab = 3,00 − 1,00 = 2,00 m; ficha imposta 7,60:
   L = 3,00 + 7,60 − 2,00 = 8,60 m; z_pé = 2,00 + 8,60 = 10,60 m (mesmo pé) → e_pe = −0,062 m;
   desvio só da cabeça daria 0,15 − 0,02·8,60 = 0,15 − 0,172 = −0,022 m: diferença 2·i·z_cab =
   2·0,01·2,00 = 0,04 m.

D) JUSTAPOSTA D 0,60, s 0,60, mesma estaca (z_pé = 10,60 m), i 1 %: folga na plataforma s − D = 0;
   no pé 0 + 0,212 = 0,212 m (informativo, Não aplicável). ESPACADA → Não aplicável.
"""
import types

import pytest

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import secante as SE


def _ap(v, ref, rel=2e-3, abs_=1e-6):
    return v == pytest.approx(ref, rel=rel, abs=abs_)


# ------------------------------------------------------------------ funções puras
def test_caso_A_sobreposicao_negativa_no_pe():
    r = SE.sobreposicao_pe(0.60, 0.60, 0.45, 0.01, 10.)
    assert _ap(r['e'], 0.15)
    assert _ap(r['desvio_relativo'], 0.20)
    assert _ap(r['e_pe'], -0.05)
    assert _ap(r['z_anula'], 7.5)
    assert _ap(r['t_topo'], 0.396863)
    assert r['t_pe'] == 0.
    assert _ap(r['d_pe'], 0.65)


def test_caso_A_com_meia_tolerancia_atende():
    r = SE.sobreposicao_pe(0.60, 0.60, 0.45, 0.005, 10.)
    assert _ap(r['e_pe'], 0.05)
    assert _ap(r['z_anula'], 15.)
    assert _ap(r['t_pe'], 0.239792)


def test_caso_B_diametros_diferentes():
    r = SE.sobreposicao_pe(0.80, 0.60, 0.50, 0.01, 8.)
    assert _ap(r['e'], 0.20)
    assert _ap(r['e_pe'], 0.04)
    assert _ap(r['z_anula'], 10.)
    assert _ap(r['t_topo'], 0.48)
    assert _ap(r['t_pe'], 0.230548)


def test_check_estado_estrito():
    assert SE.check_sobreposicao_pe(SE.sobreposicao_pe(0.80, 0.60, 0.50, 0.01, 8.))['estado'] \
        == EST.ATENDE
    ck = SE.check_sobreposicao_pe(SE.sobreposicao_pe(0.60, 0.60, 0.45, 0.01, 10.))
    assert ck['estado'] == EST.NAO_ATENDE
    assert ck['verificacao'] == SE.VERIF and 'D-70' in ck['fonte']
    assert _ap(ck['valor'], -0.05) and ck['limite'] == 0.
    # e_pe = 0 exatamente → Não atende (D-97)
    ck0 = SE.check_sobreposicao_pe(SE.sobreposicao_pe(0.80, 0.60, 0.50, 0.01, 10.))
    assert ck0['estado'] == EST.NAO_ATENDE


def test_tolerancia_nula():
    r = SE.sobreposicao_pe(0.60, 0.60, 0.45, 0., 10.)
    assert _ap(r['e_pe'], 0.15) and r['z_anula'] is None
    assert _ap(r['t_pe'], 0.396863)


def test_entradas_invalidas():
    with pytest.raises(ValueError):
        SE.sobreposicao_pe(0.60, 0.60, 0.45, -0.01, 10.)
    with pytest.raises(ValueError):
        SE.sobreposicao_pe(0.60, 0.60, 0.45, 0.01, 0.)


def test_folga_justaposta_pe():
    assert _ap(SE.folga_pe(0.60, 0.60, 0.01, 10.), 0.20)
    assert _ap(SE.folga_pe(0.60, 0.70, 0.01, 5.), 0.20)        # 0,10 + 0,10


# ------------------------------------------------------------------ trecho
def _proj(tipo='SECANTE', s=0.45, D=0.60, Dp=None, ficha=7.60, i=None, arrasamento=None):
    p = P.example()
    seg = p['segments'][0]
    seg['typology'] = 'CORTINA'
    # entrada fixada no 8.25a (D-129): viga do 8.20a, h 0,65 — os oráculos deste arquivo usam z_cabeça 0,65
    seg['cortina']['viga'] = P.new_cortina_820a()['viga']
    seg['cortina'].update(tipo=tipo, s=s, D=D, D_primaria=Dp, arrasamento=arrasamento)
    if ficha is not None:
        seg['cortina'].update(ficha_modo='imposta', ficha=ficha)
    if i is not None:
        seg['criteria']['cortina']['tolerancia_verticalidade'] = i
    return P.validate(p)


def test_trecho_caso_C_ficha_imposta():
    seg = _proj()['segments'][0]
    r = SE.verificar_secante(seg)
    # viga padrão h 0,65 (item 8.20a, D-111; era 0,60): z_cabeça = 0,65; L = H + ficha − z_cabeça =
    # 3 + 7,60 − 0,65 = 9,95 m; desvio da plataforma L_desvio = 0,65 + 9,95 = 10,60 (não muda);
    # e_pe da cabeça = 0,15 − 2·0,01·9,95 = −0,049 (era −0,05)
    assert _ap(r['L'], 9.95) and _ap(r['z_cabeca'], 0.65) and _ap(r['L_desvio'], 10.60)
    assert _ap(r['e_pe'], -0.062) and _ap(r['z_anula'], 7.5)
    assert _ap(r['e_fundo'], 0.090)
    assert _ap(r['cota_anula'], -4.50)
    assert _ap(r['e_pe_cabeca'], -0.049)
    assert _ap(r['d_pe'], 0.662) and r['t_pe'] == 0.
    assert r['estado'] == EST.NAO_ATENDE
    ck = r['checks'][0]
    assert ck['estado'] == EST.NAO_ATENDE and ck['elemento'] == 'estaca'
    assert r['avisos']


def test_trecho_arrasamento_baixo_desvio_da_plataforma():
    r = SE.verificar_secante(_proj(arrasamento=1.0)['segments'][0])
    assert _ap(r['z_cabeca'], 2.0) and _ap(r['L'], 8.60) and _ap(r['L_desvio'], 10.60)
    assert _ap(r['e_pe'], -0.062)
    assert _ap(r['e_pe_cabeca'], -0.022)
    assert _ap(r['e_pe_cabeca'] - r['e_pe'], 0.04)
    assert _ap(r['cota_anula'], -4.50) and _ap(r['e_fundo'], 0.090)
    assert r['estado'] == EST.NAO_ATENDE


def test_trecho_tolerancia_menor_atende():
    seg = _proj(i=0.005)['segments'][0]
    r = SE.verificar_secante(seg)
    assert _ap(r['e_pe'], 0.044) and r['estado'] == EST.ATENDE


def test_projeto_usa_s_real():
    r = SE.secante_projeto(_proj(), 0)
    assert _ap(r['s'], 0.416667)
    assert _ap(r['e'], 0.183333)
    assert _ap(r['e_pe'], -0.028667)
    assert _ap(r['z_anula'], 9.16667)
    assert _ap(r['cota_anula'], -6.16667)
    assert r['estado'] == EST.NAO_ATENDE


def test_ficha_sem_solucao_nao_verificado():
    seg = _proj()['segments'][0]
    falsa = types.SimpleNamespace(D_adotada=None, comprimento=None, z_cabeca=0.6,
                                  mensagem='Sem equilíbrio em balanço.')
    r = SE.verificar_secante(seg, ficha=falsa)
    assert r['estado'] == EST.NAO_VERIFICADO
    assert r['checks'][0]['estado'] == EST.NAO_VERIFICADO and r['e_pe'] is None
    assert _ap(r['e'], 0.15) and _ap(r['z_anula'], 7.5)     # z* não depende de L


def test_ficha_calculada_usa_comprimento_da_ficha():
    from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
    seg = _proj(ficha=None)['segments'][0]
    f = FI.ficha_trecho(seg)
    r = SE.verificar_secante(seg, ficha=f)
    assert f.comprimento is not None
    assert _ap(r['L'], f.comprimento)
    assert _ap(r['e_pe'], 0.15 - 2 * 0.01 * (0.65 + f.comprimento))   # z_cabeça = h viga 0,65 (8.20a)


def test_justaposta_folga_informativa():
    seg = _proj(tipo='JUSTAPOSTA', s=0.60)['segments'][0]
    r = SE.verificar_secante(seg)
    assert r['estado'] == EST.NAO_APLICAVEL
    assert _ap(r['folga'], 0.) and _ap(r['folga_pe'], 0.212)
    assert r['checks'][0]['estado'] == EST.NAO_APLICAVEL
    assert '0,212' in r['checks'][0]['detalhe']


def test_espacada_nao_aplicavel():
    seg = _proj(tipo='ESPACADA', s=1.0)['segments'][0]
    r = SE.verificar_secante(seg)
    assert r['estado'] == EST.NAO_APLICAVEL and r['checks'][0]['estado'] == EST.NAO_APLICAVEL


def test_trecho_nao_cortina_erro():
    p = P.validate(P.example())
    with pytest.raises(ValueError):
        SE.verificar_secante(p['segments'][0])
