"""Item 8.36 — P6 da especificação `docs/MELHORIAS_CORTINAS.md`: fissuração com σs > fyk e momento
de serviço com passivo pleno (D-152; revê a D-94 hip. 1 e a nota de ELS da D-146).

Regras (NBR 6118:2026, 17.3.3.2 — a fórmula do wk supõe a armadura elástica):
  σs > fyk            → "Não atende — seção plastificada em serviço (σs = X MPa > fyk)", SEM wk;
  0,8·fyk < σs ≤ fyk  → wk calculado + aviso de tensão de serviço elevada (EN 1992-1-1, 7.2(5));
  σs ≤ 0,8·fyk        → só o wk.
M de serviço = equilíbrio-limite com passivo pleno (Fp = 1) na combinação frequente (ψ1·q), desde o 8.40b2
(D-160); o pé fixo no pé ADOTADO só informa. Nunca o equilíbrio com o passivo reduzido /Fp.

ORÁCULOS INDEPENDENTES

(1) T1 da especificação (aceitação do P6), com as hipóteses atuais fixadas como no 8.31
    (`z_fenda_max` 'ate_zc', `origem_Mk_Vk` 'A'): "mensagem de seção plastificada, sem valor de wk,
    e M_ser ≈ 469 kN·m (q pleno; ligeiramente menor com ψ1·q)"; "σs = 941 MPa > fyk" (P6,
    Problema — calculado pela especificação com o M de serviço ANTIGO, o do equilíbrio com Fp = 1,5:
    Mk = 532 kN·m da tabela T1-A). Estádio II linear: σs ∝ M (x e I_II não dependem de M), então com
    o M de serviço novo a σs esperada é 941·469/532 = 829,6 MPa > 500 → plastificada.
    Tolerância da especificação: ±2 %.

(2) Seção pequena à mão (a do `test_cortina_fissuracao`: D 0,60, c 0,075, espiral Ø6,3, 8 Ø16,
    CA-50; x = 0,152737 m, I_II = 1,373150e-3 m⁴, σs = 234,619 MPa com M = 60 kN·m, ρr = 0,0062612):
    σs = 234,619·M/60 MPa.
    (a) σs < 0,8·fyk = 400: M = 60 → σs = 234,62 MPa, wk = 0,1544 mm (C30, CAA II) — só o wk;
    (b) 400 < σs ≤ 500: M = 107,4 → σs = 234,619·107,4/60 = 419,968 MPa; C45: fctm = 0,3·45^(2/3)
        = 0,3·12,65148 = 3,795445 MPa; Ø/(12,5η1)·σs/Es = 16/28,125·419,968/210 000 = 0,568889·
        1,999848e-3 = 1,137691e-3; wk_fct = 1,137691e-3·3·419,968/3,795445 = 1,137691e-3·331,951 =
        0,377658 mm; wk_rho = 1,137691e-3·(4/0,0062612 + 45) = 1,137691e-3·683,856 = 0,778016 mm;
        wk = 0,3777 ≤ 0,4 (CAA I) → Atende com aviso;
    (c) σs > 500: M = 135 → σs = 234,619·135/60 = 527,893 MPa > fyk → plastificada, sem wk.

(3) Sugestão de As para wk ≤ wk,lim — mesma seção (D 0,60, c 0,075, espiral Ø6,3, C30, CA-50,
    CAA II, limite 0,3 mm), M = 100 kN·m, só Ø16 (n cresce):
    r_s = 0,2107; A_barra = 2,010619e-4; com n barras igualmente espaçadas Σcos θ = 0 e
    Σcos² θ = n/2, logo a LN sai de A_seg(x)·(x − y_seg) + 15·A_barra·n·(x − R) = 0 e
    I_II = I_seg,LN + 15·A_barra·(n·(R − x)² + n·r_s²/2); σs na barra do eixo, y = R + r_s = 0,5107;
    Acri = w·(0,30² − 0,0907²)/(2·0,2107), w = mín(0,24; 2π·0,2107/n).
      n = 9:  x = 0,157949, I_II = 1,503172e-3 → σs = 15·100·(0,5107 − 0,157949)/1,503172e-3
              = 352,007 MPa; w = 0,147096 → Acri = 0,0285443, ρr = 0,0070438;
              wk_fct = 16/28,125·352,007/210 000·3·352,007/2,896468 = 0,347672 mm > 0,3 → NÃO;
      n = 10: x = 0,162664, I_II = 1,628945e-3 → σs = 15·100·0,348036/1,628945e-3 = 320,486 MPa;
              w = 0,132386 → Acri = 0,0256899, ρr = 0,0078265;
              wk_fct = 0,568889·320,486/210 000·3·320,486/2,896468 = 0,288188 mm ≤ 0,3 → atende
              (wk_rho = 0,482786 > wk_fct).
    Espaçamento livre de 10 Ø16: 2·0,2107·sen 18° − 0,016 = 0,114220 m ≥ 0,100 (D-140);
    ρ = 10·0,016²/0,60² = 0,711 % ≤ 2 % (D-139); Ø16 ≤ 20 (D-141) → sugestão 10 Ø16, As = 20,11 cm².
    Sem solução: D 0,40, M = 300 kN·m — com ρ ≤ 2 % (As ≤ 25,1 cm²) e livre ≥ 100 mm não há n × Ø
    (o próprio 6 Ø20 dá σs > fyk) → None com motivo.

(4) M de serviço com Fp = 1 num perfil simples (Das, cap. 9 — cortina em balanço em areia; o mesmo
    perfil do `test_cortina_predim`): areia γ = 18, φ' = 30°, c' = 0, Rankine Ka = 1/3, Kp = 3,
    H = 3 m, q = 0, sem água e sem sobreescavação. Pressão líquida com passivo PLENO, por metro:
    p(z) = 6z (z ≤ 3);  p(z) = 6z − 54(z − 3) (z > 3).
    Pé fixo em L (D-90, D-146): F = ∫₀ᴸ p = 3L² − 27a², M_pé = ∫₀ᴸ p·(L − z) = L³ − 9a³ (a = L − 3);
    h = 3·M_pé/F, Δ' = −2F/h, z_t = L − h; V(z) = 3z² − 27(z − 3)² + Δ'(z − z_t)²/(2h) [z > z_t];
    M(z) = z³ − 9(z − 3)³ + Δ'(z − z_t)³/(6h) [z > z_t].
    (4a) ficha imposta 4,0 m → L = 7,0: a = 4, F = 147 − 432 = −285, M_pé = 343 − 576 = −233,
         h = 2,452632, z_t = 4,547368; V = 0 acima de z_t: 3z² = 27(z − 3)² → z = 4,5 (< z_t),
         M = 91,125 − 9·3,375 = 60,75 kN·m/m (= o equilíbrio-limite com Fp = 1).
    (4b) ficha calculada (Blum, Fp = 2, regra 'maior' dos critérios anteriores) L = 8,530262:
         a = 5,530262, F = 3·72,76537 − 27·30,58380 = −607,4664, M_pé = 620,7100 − 9·169,1369 =
         −901,5201, h = 4,452197, Δ' = 272,8839, z_t = 4,078065 (ACIMA do z = 4,5 do limite: o pé
         fixo muda o momento); V(z) = 0 em z = 4,70369 → M = 104,0703 − 9·4,93830 + 272,8839·
         0,625626³/(6·4,452197) = 62,0636 kN·m/m (> 60,75 do limite; < 96,63 do equilíbrio com
         Fp = 2, a regra antiga — D-94).
    Por estaca: × s = 0,60 (JUSTAPOSTA; largura por estaca = s, como no `test_cortina_predim`).
    (4c) q = 10 kPa, ψ1 = 0,7 (q_f = 7): o pé é o ADOTADO do projeto (o L da ficha com q = 10 — lido
         do app) e as pressões as da frequente: p(z) = 7/3 + 6z (z ≤ 3), 7/3 + 6z − 54(z − 3) (z > 3);
         F = 7L/3 + 3L² − 27a², M_pé = 7L²/6 + L³ − 9a³; mesmo h, Δ', z_t; V e M com os termos de
         q_f/3 = 7/3 (V += 7z/3, M += 7z²/6). Conta à mão em `_pe_fixo_mao` (polinômios fechados,
         sem o módulo).
"""
import copy
import json
import math
from pathlib import Path

import pytest

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
from estructo.fundacoes.cortinas.motor.cortina import ficha as FI
from estructo.fundacoes.cortinas.motor.cortina import fissuracao_circular as F
from estructo.fundacoes.cortinas.motor.cortina import verificacao as V

ESPEC = .02
ARQ = Path(__file__).parent / 'dados' / 't1_melhorias_cortina.json'
BASE = dict(D=.60, phi=16., cobrimento=.075, phi_espiral=6.3, fyk=500.)


# ============================================================================= (1) T1
def _t1(psi1=None):
    raw = json.loads(ARQ.read_text(encoding='utf-8'))
    # hipóteses atuais da especificação fixadas como no 8.31 (D-144, D-146, D-151)
    raw['segments'][0]['criteria']['cortina'].update(z_fenda_max='ate_zc', origem_Mk_Vk='A')
    if psi1 is not None:
        raw['segments'][0]['criteria']['psi1'] = psi1
    return P.validate(raw)


@pytest.fixture(scope='module')
def t1():
    out = {}
    for nome, psi1 in (('pleno', 1.0), ('freq', None)):
        p = _t1(psi1)
        out[nome] = dict(p=p, sv=F.momento_servico_projeto(p, 0), r=F.fissuracao_projeto(p, 0))
    p = out['freq']['p']
    out['analise'] = V.analisar_cortina(p, 0)
    return out


def test_t1_psi1_do_arquivo():
    assert _t1()['segments'][0]['criteria']['psi1'] == pytest.approx(.7)


def test_t1_momento_de_servico_q_pleno_e_frequente(t1):
    sp, sf = t1['pleno']['sv'], t1['freq']['sv']
    assert sp['M_ser'] == pytest.approx(469., rel=ESPEC)              # "M_ser ≈ 469 (q pleno)"
    assert sp['origem'] == F.ORIGEM_LIMITE and sf['origem'] == F.ORIGEM_LIMITE
    # "ligeiramente menor com ψ1·q": no T1-A o ativo é nulo até z_c = 9,53 m (toda a carga é a água da
    # fenda) e o Mmáx (z = 7,91) fica acima de z_c — q só desloca z_c (9,53 → 9,60 m), abaixo do Mmáx:
    # M_ser com ψ1·q = M_ser com q pleno (não maior). Registrado na D-152.
    assert sf['M_ser'] <= sp['M_ser'] * (1 + 1e-9)
    assert sf['M_ser'] == pytest.approx(469., rel=ESPEC)
    assert sf['z'] == pytest.approx(7.91, abs=.01)
    # informativo: o equilíbrio com Fp (regra antiga, D-94) daria o Mk 532 do T1-A
    assert sf['M_fp'] == pytest.approx(532., rel=ESPEC)


def test_t1_sigma_s_da_especificacao_com_o_M_antigo():
    """σs = 941 MPa da especificação (com o M de serviço antigo, Mk 532 do equilíbrio com Fp = 1,5)."""
    p = _t1()
    s = p['segments'][0]
    a = s['cortina']['armadura']
    r = F.verificar_fissuracao(532., s['cortina']['D'], a['n'], a['diameter'], a['cobrimento'],
                               a['espiral']['diameter'], 30., 500., 'II')
    assert r['sigma_s'] / 1000 == pytest.approx(941., rel=ESPEC)
    assert r['regra'] == F.REGRA_PLASTIFICADA and r['wk'] is None


def test_t1_secao_plastificada_sem_wk(t1):
    r = t1['freq']['r']
    assert r['estado'] == EST.NAO_ATENDE
    assert r['regra'] == F.REGRA_PLASTIFICADA
    assert r['wk'] is None and r['wk_fct'] is None and r['wk_rho'] is None
    sig = r['sigma_s'] / 1000
    assert sig == pytest.approx(941. * 469. / 532., rel=ESPEC) and sig > 500.
    ck = r['checks'][0]
    assert ck['estado'] == EST.NAO_ATENDE and not ck.get('aviso')
    assert 'seção plastificada em serviço' in ck['detalhe']
    assert 'Não atende — seção plastificada em serviço (σs = ' in r['mensagem']
    assert '> fyk = 500 MPa)' in r['mensagem']
    mem = ' | '.join(ck['memoria'])
    assert 'wk não calculado' in mem and 'wk = mín' not in mem
    assert 'Regra pela σs (D-152): σs > fyk' in mem
    assert 'pé adotado fixo' in mem and 'nunca o equilíbrio com o passivo reduzido' in mem
    assert 'regra anterior, D-94' in mem


def test_t1_sugestao_sem_solucao_nos_limites(t1):
    """T1: com ρ ≤ 2 %, Ø ≤ 20 e livre ≥ 100 mm não há armadura com σs ≤ fyk e wk ≤ 0,3 em D 0,60."""
    sug = t1['freq']['r']['sugestao']
    assert sug is not None and sug['armadura'] is None
    assert 'sem armadura que atenda ao ELS-W' in sug['texto']
    assert sug['texto'] in t1['freq']['r']['checks'][0]['memoria']


def test_t1_verificacao_completa_mesmo_resultado(t1):
    """O caminho da tela (verificacao.analisar_cortina) dá o mesmo M de serviço e a mesma regra."""
    ck = next(c for c in t1['analise']['estrutura']['checks'] if c['verificacao'] == F.VERIFICACAO)
    assert ck['estado'] == EST.NAO_ATENDE and ck['regra'] == F.REGRA_PLASTIFICADA
    assert ck['M_ser'] == pytest.approx(t1['freq']['sv']['M_ser'], rel=1e-9)
    assert ck['valor'] == pytest.approx(t1['freq']['r']['sigma_s'] / 1000, rel=1e-9)
    assert ck['limite'] == pytest.approx(500.)


# ============================================================================= (2) regras à mão
def _ver(M, fck=30., caa='II', n=8, **kw):
    b = dict(BASE, **kw)
    return F.verificar_fissuracao(M, b['D'], n, b['phi'], b['cobrimento'], b['phi_espiral'], fck,
                                  b['fyk'], caa)


def test_regra_so_wk_abaixo_de_0_8_fyk():
    r = _ver(60.)
    assert r['sigma_s'] / 1000 == pytest.approx(234.619, rel=2e-5)
    assert r['regra'] == F.REGRA_WK and r['aviso'] is None
    assert r['wk'] == pytest.approx(.154450, rel=2e-4) and r['estado'] == EST.ATENDE
    assert not r['checks'][0].get('aviso')


def test_regra_aviso_entre_0_8_fyk_e_fyk():
    r = _ver(107.4, fck=45., caa='I')
    assert r['sigma_s'] / 1000 == pytest.approx(419.968, rel=2e-5)
    assert r['regra'] == F.REGRA_AVISO
    assert r['fctm'] == pytest.approx(3.795445, rel=1e-6)
    assert r['wk_fct'] == pytest.approx(.377658, rel=2e-4)
    assert r['wk_rho'] == pytest.approx(.778016, rel=2e-4)
    assert r['wk'] == pytest.approx(.377658, rel=2e-4) and r['estado'] == EST.ATENDE
    ck = r['checks'][0]
    assert ck['aviso'] and '0,8·fyk = 400 MPa' in ck['aviso'] and ck['valor'] == pytest.approx(r['wk'])
    assert 'AVISO: σs > 0,8·fyk' in ck['detalhe']
    # mesma σs com CAA II (0,3): wk não atende, aviso fica no resultado mas não no check
    r2 = _ver(107.4, fck=45., caa='II')
    assert r2['estado'] == EST.NAO_ATENDE and r2['aviso'] and not r2['checks'][0].get('aviso')


def test_regra_plastificada_acima_de_fyk():
    r = _ver(135.)
    assert r['sigma_s'] / 1000 == pytest.approx(527.893, rel=2e-5)
    assert r['regra'] == F.REGRA_PLASTIFICADA and r['wk'] is None
    assert r['estado'] == EST.NAO_ATENDE
    ck = r['checks'][0]
    assert ck['valor'] == pytest.approx(527.893, rel=2e-5) and ck['limite'] == 500.


def test_fronteiras_exatas_da_regra():
    assert F.regra_sigma(400., 500.) == F.REGRA_WK
    assert F.regra_sigma(400.01, 500.) == F.REGRA_AVISO
    assert F.regra_sigma(500., 500.) == F.REGRA_AVISO
    assert F.regra_sigma(500.01, 500.) == F.REGRA_PLASTIFICADA


def test_fase_de_construcao_so_aviso():
    """P6.4: ponto de extensão do item 8.37 — fora da fase final o ELS-W só avisa."""
    assert F.els_w_obrigatorio(None) and F.els_w_obrigatorio('final')
    assert not F.els_w_obrigatorio('balanço')
    r = F.verificar_fissuracao(135., .60, 8, 16., .075, 6.3, 30., 500., 'II', fase='balanço')
    assert r['estado'] == EST.ATENDE and r['regra'] == F.REGRA_PLASTIFICADA
    assert r['checks'][0]['aviso'] and 'só como aviso' in r['checks'][0]['aviso']


# ============================================================================= (3) sugestão de As
def test_sugestao_as_um_diametro_a_mao():
    for n, wk, ok in ((9, .347672, False), (10, .288188, True)):
        r = _ver(100., n=n)
        assert r['wk'] == pytest.approx(wk, rel=2e-4) and (r['estado'] == EST.ATENDE) == ok
    sug, mot = F.sugerir_as_fissuracao(100., .60, .075, 6.3, 30., 500., 'II', bitolas=(16.,),
                                       rho_max=.02, phi_max=20., s_execucao=.10)
    assert (sug['n'], sug['diameter']) == (10, 16.)
    assert sug['As'] == pytest.approx(10 * math.pi * .016 ** 2 / 4, rel=1e-12)
    assert sug['wk'] == pytest.approx(.288188, rel=2e-4) and sug['wk'] <= .3
    assert 2 * .2107 * math.sin(math.pi / 10) - .016 == pytest.approx(.114220, abs=1e-6)


def test_sugestao_as_menor_area_entre_bitolas_enumeracao():
    """Enumeração independente (n 6–40, Ø ≤ 20, ρ ≤ 2 %, livre ≥ 100 mm) com o verificar_fissuracao
    (oráculos próprios acima): a sugestão é a de menor As."""
    sug, _ = F.sugerir_as_fissuracao(100., .60, .075, 6.3, 30., 500., 'II', rho_max=.02,
                                     phi_max=20., s_execucao=.10)
    menor = None
    for phi in (10., 12.5, 16., 20.):
        rs = .30 - .075 - .0063 - phi / 2000
        for n in range(6, 41):
            if n * (phi / 1000) ** 2 / .36 > .02 + 1e-12:
                continue
            if 2 * rs * math.sin(math.pi / n) - phi / 1000 < .10 - 1e-9:
                continue
            r = _ver(100., n=n, phi=phi)
            if r['estado'] == EST.ATENDE:
                As = n * math.pi * (phi / 1000) ** 2 / 4
                if menor is None or As < menor[0] - 1e-12:
                    menor = (As, n, phi)
                break
    assert menor is not None
    assert (sug['n'], sug['diameter']) == (menor[1], menor[2])
    assert sug['As'] <= 10 * math.pi * .016 ** 2 / 4 + 1e-12          # ≤ a solução só com Ø16


def test_sugestao_sem_solucao_nos_limites():
    sug, mot = F.sugerir_as_fissuracao(300., .40, .075, 6.3, 30., 500., 'II', rho_max=.02,
                                       phi_max=20., s_execucao=.10)
    assert sug is None and mot


def test_sugestao_entra_na_memoria_do_trecho_quando_nao_atende():
    p = _t1()
    s = copy.deepcopy(p['segments'][0])
    s['cortina']['D'] = 1.00                   # seção maior: a sugestão tem solução dentro dos limites
    s['cortina']['armadura'].update(n=8, diameter=16.)
    r = F.fissuracao_trecho(s)
    assert r['estado'] == EST.NAO_ATENDE
    sug = r['sugestao']['armadura']
    assert sug is not None
    ok = F.verificar_fissuracao(r['M_ser'], 1.00, sug['n'], sug['diameter'],
                                s['cortina']['armadura']['cobrimento'],
                                s['cortina']['armadura']['espiral']['diameter'],
                                r['parametros']['fck_fissuracao'], 500., 'II')
    assert ok['estado'] == EST.ATENDE and ok['regra'] != F.REGRA_PLASTIFICADA
    assert sug['diameter'] <= 20. and sug['n'] * (sug['diameter'] / 1000) ** 2 / 1.00 <= .02 + 1e-12
    assert any(t.startswith('Sugestão (P6.5; D-152): As para wk') for t in r['checks'][0]['memoria'])


# ============================================================================= (4) M de serviço Fp = 1
def _areia(q=0., **c):
    p = P.example()
    seg = p['segments'][0]
    seg['typology'] = 'CORTINA'
    seg['criteria']['cortina'] = P.new_criteria_cortina_anterior()   # Fp = 2, regra 'maior' (Blum)
    seg['cortina'].update(tipo='JUSTAPOSTA', s=.60, H=3.)
    seg['cortina'].update(c)
    seg['soil']['q'] = q
    seg['criteria']['cortina']['sobreescavacao'] = False
    return P.validate(p)['segments'][0]


def _pe_fixo_mao(L, qf=0.):
    """Pé fixo em L com passivo pleno, por metro (polinômios fechados do cabeçalho, (4))."""
    a = L - 3.
    k = qf / 3.                                            # Ka·q_f
    F_ = k * L + 3 * L * L - 27 * a * a
    Mp = k * L * L / 2 + L ** 3 - 9 * a ** 3
    h = 3 * Mp / F_
    d = -2 * F_ / h
    zt = L - h

    def Vz(z):
        return k * z + 3 * z * z - 27 * max(z - 3, 0.) ** 2 + (d * (z - zt) ** 2 / (2 * h) if z > zt else 0.)

    def Mz(z):
        return (k * z * z / 2 + z ** 3 - 9 * max(z - 3, 0.) ** 3
                + (d * (z - zt) ** 3 / (6 * h) if z > zt else 0.))
    lo, hi = 3., L
    for _ in range(200):                                  # V > 0 em 3, V < 0 antes do pé
        m = (lo + hi) / 2
        if Vz(m) > 0:
            lo = m
        else:
            hi = m
    z0 = (lo + hi) / 2
    return dict(F=F_, Mp=Mp, h=h, d=d, zt=zt, z0=z0, M=Mz(z0))


def test_mao_polinomios_do_cabecalho():
    a = _pe_fixo_mao(7.)
    assert a['F'] == pytest.approx(-285.) and a['Mp'] == pytest.approx(-233.)
    assert a['zt'] == pytest.approx(4.547368, abs=1e-6) and a['M'] == pytest.approx(60.75, rel=1e-6)
    b = _pe_fixo_mao(8.530262)
    assert b['zt'] == pytest.approx(4.078065, abs=1e-5) and b['M'] == pytest.approx(62.0636, rel=1e-5)


def _limite_mao(qf=0.):
    """Equilíbrio-limite com passivo pleno, cortante nulo: k·z + 3·z² = 27·(z − 3)², k = q_f/3 (cabeçalho, (4))."""
    k = qf / 3.
    a, b, c = -24., 162. + k, -243.
    z = (-b - math.sqrt(b * b - 4 * a * c)) / (2 * a)
    return dict(z=z, M=k * z * z / 2 + z ** 3 - 9 * (z - 3) ** 3)


def test_mao_limite():
    assert _limite_mao() == dict(z=pytest.approx(4.5), M=pytest.approx(60.75))


def test_m_servico_ficha_imposta_igual_ao_limite():
    s = _areia(ficha_modo='imposta', ficha=4.)
    sv = F.momento_servico_trecho(s)
    assert sv['origem'] == F.ORIGEM_LIMITE
    assert sv['M_ser'] == pytest.approx(60.75 * .60, rel=ESPEC)
    assert sv['z'] == pytest.approx(4.5, abs=.01)


def test_m_servico_ficha_calculada_limite_a_mao():
    s = _areia()
    sv = F.momento_servico_trecho(s)
    assert FI.ficha_trecho(s).z_pe == pytest.approx(8.530262, abs=1e-4)
    assert sv['origem'] == F.ORIGEM_LIMITE
    assert sv['M_ser'] == pytest.approx(60.75 * .60, rel=ESPEC)
    # o pé fixo à mão (62,06·s) só informa; nunca o equilíbrio com Fp = 2 (96,63·s, a regra antiga)
    assert sv['M_pe_fixo'] == pytest.approx(62.0636 * .60, rel=ESPEC)
    assert sv['M_fp'] == pytest.approx(96.6311 * .60, rel=ESPEC)
    assert sv['M_ser'] < sv['M_fp']


def test_m_servico_com_q_informa_o_pe_adotado_do_projeto():
    s = _areia(q=10.)
    psi1 = s['criteria']['psi1']
    assert psi1 == pytest.approx(.7)
    f = FI.ficha_trecho(s)
    s_f = copy.deepcopy(s)
    s_f['soil']['q'] = 7.
    assert abs(FI.ficha_trecho(s_f).z_pe - f.z_pe) > 1e-3     # a ficha de serviço é outra
    sv = F.momento_servico_trecho(s)
    assert sv['origem'] == F.ORIGEM_LIMITE
    mao = _limite_mao(qf=7.)
    assert sv['M_ser'] == pytest.approx(mao['M'] * .60, rel=ESPEC)
    assert sv['z'] == pytest.approx(mao['z'], abs=.01)
    # o informativo de pé fixo usa o pé adotado do projeto (conta à mão), não o da ficha de serviço
    assert sv['M_pe_fixo'] == pytest.approx(_pe_fixo_mao(f.z_pe, qf=7.)['M'] * .60, rel=ESPEC)
    # o mesmo pelo caminho da tela (verificacao) — também com o pé do projeto
    p = P.example()
    p['segments'][0] = s
    ck = next(c for c in V.analisar_cortina(P.validate(p), 0)['estrutura']['checks']
              if c['verificacao'] == F.VERIFICACAO)
    sp = F.momento_servico_projeto(P.validate(p), 0)
    assert ck['M_ser'] == pytest.approx(sp['M_ser'], rel=1e-9)


def test_m_servico_sem_pe_fixo_tambem_e_o_limite_fp1():
    """Sem distribuição admissível de pé fixo: o mesmo equilíbrio-limite com Fp = 1, nunca o de projeto com Fp."""
    s = _areia(ficha_modo='imposta', ficha=2.5)        # L = 5,5 < 5,777 (Blum com Fp = 1): curto
    esf = ES.esforcos_trecho(s)
    sv = F._servico(esf, .7, 0., casos_pe=[])
    assert sv['origem'] == F.ORIGEM_LIMITE
    lim = [c for c in esf.casos if c.nome not in ES.INFORMATIVOS and abs(c.Fp - 1.) < 1e-12]
    assert lim and sv['M_ser'] == pytest.approx(max(c.Mk for c in lim), rel=1e-12)
    assert all(abs(c.Fp - 1.) < 1e-12 for c in esf.casos if c.nome == sv['caso'])


# item 8.37e (D-155): oráculos com os padrões anteriores (Rankine, sobreescavação, 75 mm, permanente,
# retangular com 0,9, N = 0, δ = máx(a; b), δ na busca) — `conftest.padroes_antes_837e`
pytestmark = pytest.mark.usefixtures("padroes_antes_837e")
