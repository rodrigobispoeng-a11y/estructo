"""Item 8.17: deslocamento do topo da cortina em balanço — estimativa como AVISO (D-77, D-99).

Oráculos independentes — contas À MÃO escritas aqui (só aritmética e soluções fechadas deduzidas
no próprio comentário) e uma solução numérica INDEPENDENTE (integração da EDO por tiro, scipy
solve_ivp — outro método, sem usar o módulo) para a mola linear com a profundidade.

CONVENÇÕES (as do item 8.7, `esforcos`): z para baixo a partir do topo do terreno contido; y > 0
para a escavação; p > 0 empurra para a escavação; M(z) = ∫₀ᶻ p·(z − ζ) dζ (> 0 traciona a face do
lado contido) ⇒ EI·y'' = +M, EI·y''' = V, EI·y'''' = p − k·y.
  Conferência do sinal (balanço engastado em z = L, força P no topo z = 0): M = P·z;
  y'(z) = −∫_z^L Pζ/EI dζ < 0, y(0) = ∫₀^L ∫_s^L Pζ/EI dζ ds = P·L³/(3EI) > 0 ✓.

(a) BALANÇO ENGASTADO NO PONTO DE ROTAÇÃO z0 (área-momento, Timoshenko & Gere, *Mechanics of
    Materials*, 2º teorema da área de momentos): tangente horizontal em z0 ⇒
    δ_topo = (1/EI)·∫₀^z0 M(z)·z dz.
  A1. Carga triangular nula no topo e q no engaste (L): p = q·z/L, M = q·z³/(6L);
      δ = (1/EI)·∫₀^L q·z⁴/(6L) dz = q·L⁴/(30·EI) (fórmula clássica do balanço com carga
      triangular máxima no engaste). Números: q = 30 kPa·m, L = 4 m, EI = 50 000 kN·m²:
      δ = 30·256/(30·50 000) = 5,12e-3 m.
  A2. Diagrama de areia com passivo (por metro): γ = 18, Ka = 1/3, Kp = 3 (φ' = 30°, Rankine),
      H = 3 m, q = 0, sem água: p = 6z (z ≤ 3); p = 6z − 54(z − 3) (z > 3).
      M = z³ (z ≤ 3); M = z³ − 9(z − 3)³ (z > 3). Com z0 = 4 m dado:
      ∫₀⁴ z⁴ dz = 4⁵/5 = 204,8; ∫₃⁴ 9(z − 3)³·z dz = 9·∫₀¹ u³(u + 3) du = 9·(1/5 + 3/4) = 8,55;
      ∫ = 196,25 kN·m³ ⇒ δ = 196,25/EI.
  A3. TRECHO (areia do exemplo, JUSTAPOSTA s = 0,60, q = 0 → serviço = projeto, sobreescavação
      desligada, hélice CAA II, C30, segurança Fp = 2). D-99 hip. 2 (revisão): para cada método,
      os equilíbrios de serviço com Fp = 1 E com o Fp de projeto (2,0); adotado o z0 mais fundo /
      maior δ.
      Fp = 1 (p = 6z − 54(z − 3) abaixo de 3 m; M = z³ − 9(z − 3)³):
      - Blum: ΣM(z0) = 0 ⇒ z0³ − 9(z0 − 3)³ = 0 ⇒ z0/(z0 − 3) = 9^(1/3) = 2,080084 ⇒
        z0 = 3·2,080084/1,080084 = 5,777562 m; u = z0 − 3 = 2,777562;
        ∫₀^z0 M·z dz = z0⁵/5 − 9·(u⁵/5 + 3u⁴/4) = 1 268,61 − 680,42 = 588,193 kN·m³/m;
      - completo (Das, transição linear): pé z_p = 6,012607 m conferido por SUBSTITUIÇÃO em
        g = z_p·F − I + 2F²/(3Δ) = 0, com F = ∫₀^zp p = 3z_p² − 27(z_p − 3)² = −136,592;
        I = ∫₀^zp p·z = 2z_p³ − 18(z_p − 3)³ − 81(z_p − 3)² = −792,563;
        Δ = p_inv − p_sup no pé = [54z_p − 6(z_p − 3)] − [6z_p − 54(z_p − 3)] = 48(2z_p − 3) =
        433,210; g = −821,267 + 792,563 + 28,704 ≈ 0 ✓; h = −2F/Δ = 0,630605;
        z_t = z_p − h = 5,382002; z0: 162 − 48z + Δ(z − z_t)/h = 0 ⇒
        z0 = (Δ·z_t/h − 162)/(Δ/h − 48) = 5,532768 m; v = z0 − z_t = 0,150766;
        ∫ = z0⁵/5 − 9[(z0 − 3)⁵/5 + 3(z0 − 3)⁴/4] + Δ/(6h)·(v⁵/5 + z_t·v⁴/4)
          = 1 036,913 − 465,377 + 0,081 = 571,617 kN·m³/m;
      Fp = 2 (passivo /2 dos dois lados: p_sup = 6z − 27(z − 3) = 81 − 21z abaixo de 3 m;
      M = z³ − 4,5(z − 3)³; p_inv = 54z/2 − 6(z − 3) = 21z + 18):
      - Blum: z0³ − 4,5(z0 − 3)³ = 0 ⇒ z0/(z0 − 3) = 4,5^(1/3) = 1,650964 ⇒
        z0 = 3·1,650964/0,650964 = 7,608552 m; u = 4,608552;
        ∫ = z0⁵/5 − 4,5(u⁵/5 + 3u⁴/4) = 5 099,648 − 3 393,374 = 1 706,274 kN·m³/m;
      - completo: z_p = 8,013024 m conferido por substituição: F = 3z_p² − 13,5(z_p − 3)² =
        −146,635; I = 2z_p³ − 9(z_p − 3)³ − 40,5(z_p − 3)² = −1 122,587; Δ = (21z_p + 18) −
        (81 − 21z_p) = 21(2z_p − 3) = 273,547; g = z_p·F − I + 2F²/(3Δ) = −1 174,99 + 1 122,59 +
        52,40 ≈ 0 ✓; h = −2F/Δ = 1,072100; z_t = 6,940924; z0 = (Δ·z_t/h − 81)/(Δ/h − 21) =
        7,217496 m; v = 0,276572;
        ∫ = z0⁵/5 − 4,5[(z0 − 3)⁵/5 + 3(z0 − 3)⁴/4] + Δ/(6h)·(v⁵/5 + z_t·v⁴/4)
          = 3 917,082 − 2 268,731 + 0,446 = 1 648,797 kN·m³/m;
      - por estaca (largura s = 0,60, item 8.6): × 0,60;
      - EI (D-77, D-99 hip. 3, αE = 0,7 — arenito, padrão conservador): fck = mín(30; C30 da
        Tab. 4) = 30; Eci = 0,7·5 600·√30 = 21 470,72 MPa (NBR 6118:2026, 8.2.8); αi = 0,8 +
        0,2·30/80 = 0,875; Ecs = 18 786,88 MPa; Ic = π·0,60⁴/64 = 6,361725e-3 m⁴;
        EI = 0,4·18 786 884·6,361725e-3 = 47 806,80 kN·m²;
      - δ = ∫·0,60/47 806,80: Fp = 1 → Blum 7,3821 mm, completo 7,1741 mm; Fp = 2 → Blum
        21,4146 mm (z0 = 7,6086, o mais fundo), completo 20,6933 mm ⇒ δ(a) = 21,4146 mm (Blum, Fp 2).
      - limite H/200 = 3/200 = 15 mm.

(b) VIGA SOBRE APOIO ELÁSTICO (Winkler) por diferenças finitas.
  B1. Hetényi, *Beams on Elastic Foundation* (1946): viga semi-infinita, k constante (kN/m², por
      metro de viga), força H e momento M0 na ponta livre. Dedução: EI y'''' + k y = 0 ⇒
      y = e^(−βx)(A cos βx + B sin βx), β = (k/4EI)^(1/4); y'' = 2β² e^(−βx)(A sen − B cos)
      ⇒ EI y''(0) = −2β²EI·B = M0; y''' = 2β³ e^(−βx)[(A + B) cos βx + (B − A) sen βx]
      ⇒ EI y'''(0) = 2β³EI(A + B) = H. Logo B = −M0/(2β²EI), A = H/(2β³EI) + M0/(2β²EI) e
      y0 = A = 2Hβ/k + 2M0β²/k (com 4β⁴EI = k).
      Números: EI = 68 295,42, k = 10 000 ⇒ β = (10 000/273 181,69)^(1/4) = 0,437408 m⁻¹ (β² = 0,191326);
      H = 50 kN, M0 = 40 kN·m: y0 = 2·50·0,437408/10 000 + 2·40·0,191326/10 000
      = 4,37408e-3 + 1,53061e-3 = 5,90469e-3 m. L = 25 m (βL ≈ 10,9: "longa").
  B2. Mola k = nh·z (Matlock & Reese, forma adimensional): y = (H·T³/EI)·Ay + (M0·T²/EI)·By,
      T = (EI/nh)^(1/5), Ay e By obtidos AQUI integrando Y'''' + Z·Y = 0 por tiro (4 soluções
      fundamentais com scipy solve_ivp, pé livre Y''(Zmax) = Y'''(Zmax) = 0) — não se usam
      números de memória.
  B3. Carga uniforme p e mola uniforme k na viga inteira, pontas livres: translação pura y = p/k
      (M = 0) — o MDF é exato.
  B4. Molas com patamar (reação limitada), viga quase rígida (EI = 10⁶): L = 4, k = 1 000, p = 10 em toda
      a viga, reação limitada a 4 kPa·m em z ∈ [0; 1] (sem limite abaixo). Rígida: y = a + b·z;
      no trecho [0; 1] plastificado: força 4, momento em z = 0 de 4·0,5 = 2; elástico [1; 4]:
        ΣH: 1 000·(3a + 7,5b) = 40 − 4 = 36;  ΣM(0): 1 000·(7,5a + 21b) = 80 − 2 = 78
        ⇒ a = 0,012 − 2,5b; 7,5(0,012 − 2,5b) + 21b = 0,078 ⇒ 2,25b = −0,012 ⇒
        b = −5,3333e-3, a = 0,0253333 m; conferência: k·y em [0; 1] ≥ 20 > 4 ✓ (plastificado).
"""
import copy

import numpy as np
import pytest
from scipy.integrate import solve_ivp

from estructo.fundacoes.cortinas.motor import estabilidade as EST
from estructo.fundacoes.cortinas.motor import project as P
from estructo.fundacoes.cortinas.motor.cortina import deslocamento as DS
from estructo.fundacoes.cortinas.motor.cortina import esforcos as ES
from estructo.fundacoes.cortinas.motor.cortina.pressoes import Diagrama

EI_C30_D60 = 68295.42295405798      # EI de referência dos testes puros (αE = 1,0)
EI_PADRAO = 47806.79606784059       # αE = 0,7 (padrão, D-99 hip. 3): 0,7 × 68 295,42


def _ap(v, ref, rel):
    return v == pytest.approx(ref, rel=rel)


# ============================================================================= rigidez
def test_modulo_e_rigidez_nbr6118_caso_a_mao():
    e = DS.modulo_elasticidade(30., alpha_E=1.0)
    assert _ap(e['Eci'], 30672.46, 1e-6) and _ap(e['alpha_i'], .875, 1e-12)
    assert _ap(e['Ecs'], 26838.41, 1e-6)
    assert _ap(DS.inercia_circular(.60), 6.361725e-3, 1e-6)
    assert _ap(DS.rigidez_estaca(.60, 30., EI_fator=.4, alpha_E=1.0)['EI'], EI_C30_D60, 1e-9)
    # padrão αE = 0,7 (arenito): Eci = 0,7·5 600·√30 = 21 470,72; Ecs = 18 786,88; EI = 47 806,80
    e7 = DS.modulo_elasticidade(30.)
    assert e7['alpha_E'] == .7 and _ap(e7['Eci'], 21470.72, 1e-6) and _ap(e7['Ecs'], 18786.88, 1e-6)
    r = DS.rigidez_estaca(.60, 30., EI_fator=.4)
    assert _ap(r['EI'], EI_PADRAO, 1e-9)
    # αi limitado a 1 (fck 90: 0,8 + 0,2·90/80 = 1,025 → 1); fck > 50: 21,5·10³·αE·(fck/10 + 1,25)^(1/3)
    e90 = DS.modulo_elasticidade(90., alpha_E=1.0)
    assert e90['alpha_i'] == 1. and _ap(e90['Eci'], 21500. * (9. + 1.25) ** (1 / 3), 1e-12)
    assert _ap(DS.modulo_elasticidade(30., alpha_E=1.2)['Eci'], 1.2 * 30672.46, 1e-6)
    assert _ap(DS.modulo_elasticidade(90.)['Eci'], .7 * 21500. * 10.25 ** (1 / 3), 1e-12)


# ============================================================================= (a) balanço
def _curvas(pontos):
    return ES.curvas(Diagrama.de_pontos(pontos))


def test_balanco_carga_triangular_qL4_30EI():
    c = _curvas([(0., 0.), (4., 30.)])
    assert _ap(DS.deslocamento_balanco(c, 4., 50000.), 5.12e-3, 1e-10)


def test_balanco_diagrama_de_areia_com_passivo_z0_dado():
    c = _curvas([(0., 0.), (3., 18.), (6., 18. - 48. * 3.)])
    assert _ap(DS.deslocamento_balanco(c, 4., 1.), 196.25, 1e-10)
    # z0 no meio de um trecho e força concentrada (Blum) não mudam a integração exata
    cb = ES.curvas(Diagrama.de_pontos([(0., 0.), (3., 18.), (6., 18. - 48. * 3.)]),
                   forcas=((5., 7.),))
    assert _ap(DS.deslocamento_balanco(cb, 4., 1.), 196.25, 1e-10)


def _trecho(tipo='JUSTAPOSTA', s=.60, q=0., sobre=False, metodo=None, **cc):
    p = P.example()
    seg = p['segments'][0]
    seg['typology'] = 'CORTINA'
    seg['criteria']['cortina'] = P.new_criteria_cortina_anterior()  # 8.29 (D-138): critérios anteriores fixados; oráculo intacto
    seg['cortina'].update(tipo=tipo, s=s)
    seg['soil']['q'] = q
    seg['criteria']['cortina']['sobreescavacao'] = sobre
    if metodo:
        seg['criteria']['cortina']['metodo_ficha'] = metodo
    seg['criteria']['cortina'].update(cc)
    return P.validate(p)


def test_trecho_areia_metodo_a_a_mao():
    s = _trecho()['segments'][0]
    r = DS.deslocamento_trecho(s)
    a = r['metodo_a']
    assert _ap(r['EI'], EI_PADRAO, 1e-9)
    por = {(m['metodo'], m['Fp']): m for m in a['casos']}
    assert set(por) == {('blum', 1.), ('blum', 2.), ('completo', 1.), ('completo', 2.)}
    assert _ap(por['blum', 1.]['z0'], 5.777562, 1e-6) and _ap(por['completo', 1.]['z0'], 5.532768, 1e-6)
    assert _ap(por['blum', 2.]['z0'], 7.608552, 1e-6) and _ap(por['completo', 2.]['z0'], 7.217496, 1e-6)
    assert _ap(por['blum', 1.]['delta'], 7.3821e-3, 2e-4)
    assert _ap(por['completo', 1.]['delta'], 7.1741e-3, 2e-4)
    assert _ap(por['blum', 2.]['delta'], 21.4146e-3, 2e-4)
    assert _ap(por['completo', 2.]['delta'], 20.6933e-3, 2e-4)
    # adotado o z0 mais fundo (Blum, Fp = 2), que é também o maior δ
    assert _ap(a['delta'], 21.4146e-3, 2e-4) and a['metodo'] == 'blum' and a['Fp'] == 2.
    assert a['z0'] == max(m['z0'] for m in a['casos'])
    assert _ap(r['limite'], .015, 1e-12)
    assert any('mais fundo' in l for l in r['checks'][0]['memoria'])
    # só o método completo (Critérios): só ele entra
    rc = DS.deslocamento_trecho(_trecho(metodo='completo')['segments'][0])
    assert {m['metodo'] for m in rc['metodo_a']['casos']} == {'completo'}
    assert _ap(rc['metodo_a']['delta'], 20.6933e-3, 2e-4)
    # γ da ficha: projeto = Fp 1 (um só equilíbrio por método)
    rg = DS.deslocamento_trecho(_trecho(seguranca='gamma_ficha')['segments'][0])
    assert {m['Fp'] for m in rg['metodo_a']['casos']} == {1.}
    assert _ap(rg['metodo_a']['delta'], 7.3821e-3, 2e-4)


def test_trecho_memoria_marca_hipoteses_e_a_conferir():
    r = DS.deslocamento_trecho(_trecho()['segments'][0])
    mem = ' '.join(r['checks'][0]['memoria'])
    for txt in ('a conferir', 'Terzaghi', 'HK Code', 'Meyerhof', 'Davisson', 'αE = 0,7',
                'arenito', 'FREQUENTE', 'rara', 'pressões iniciais dos dois lados'):
        assert txt in mem, txt
    assert not r['molas_coesivas'] and DS.AVISO_COESIVO not in r['avisos']


def test_trecho_adota_o_maior_e_aviso_nao_reprova():
    s = _trecho(desloc_limite=1 / 50)['segments'][0]
    r = DS.deslocamento_trecho(s)
    assert r['delta'] == max(r['metodo_a']['delta'], r['metodo_b']['delta'])
    assert _ap(r['limite'], .06, 1e-12)
    assert r['estado'] == EST.ATENDE and not r['aviso'] and r['avisos'] == []
    ck = r['checks'][0]
    assert ck['verificacao'] == DS.VERIFICACAO and ck['elemento'] == 'estaca'
    assert ck['estado'] == EST.ATENDE and ck['valor'] == r['delta'] and ck['limite'] == r['limite']
    assert ck['aviso'] is False
    # limite apertado: excede → AVISO, nunca "Não atende" (D-77). Item 8.35 (D-147): δ > 3·limite
    # passou a "Não atende (ELS)"; a entrada antiga é fixada pela chave "não governa" (o aviso de
    # antes) e o padrão novo é conferido logo abaixo; oráculo intacto
    s2 = _trecho(desloc_limite=1 / 5000, deslocamento_nao_governa=True)['segments'][0]
    r2 = DS.deslocamento_trecho(s2)
    assert r2['delta'] > r2['limite'] and r2['aviso'] and r2['avisos']
    assert r2['estado'] == EST.ATENDE and r2['checks'][0]['estado'] != EST.NAO_ATENDE
    assert r2['checks'][0]['aviso'] is True and 'aviso' in r2['checks'][0]['detalhe'].lower()
    assert EST.pior_estado([c['estado'] for c in r2['checks']]) == EST.ATENDE
    r3 = DS.deslocamento_trecho(_trecho(desloc_limite=1 / 5000)['segments'][0])
    assert r3['delta'] == pytest.approx(r2['delta'], rel=1e-12) and r3['delta'] > 3 * r3['limite']
    assert r3['estado'] == EST.NAO_ATENDE and not r3['aviso']


def test_trecho_EI_fator_e_servico_com_psi1():
    s = _trecho()['segments'][0]
    r = DS.deslocamento_trecho(s)
    s5 = _trecho(EI_fator=.8)['segments'][0]
    r5 = DS.deslocamento_trecho(s5)
    # linear em 1/EI (mesmas cargas; molas sem patamar atingido)
    assert _ap(r5['metodo_a']['delta'], r['metodo_a']['delta'] / 2, 1e-9)
    # q → ψ1·q no serviço: com q > 0 o deslocamento fica entre q = 0 e q pleno
    sq = _trecho(q=10.)['segments'][0]
    rq = DS.deslocamento_trecho(sq)
    assert rq['servico']['q_freq'] == pytest.approx(sq['criteria']['psi1'] * 10.)
    s_cheio = copy.deepcopy(sq)
    s_cheio['criteria']['psi1'] = 1.
    rc = DS.deslocamento_trecho(s_cheio)
    assert r['delta'] < rq['delta'] < rc['delta']


def test_trecho_secante_usa_so_a_secundaria_e_espacada():
    s = _trecho(tipo='SECANTE', s=.45)['segments'][0]
    r = DS.deslocamento_trecho(s)
    assert _ap(r['EI'], EI_PADRAO, 1e-9) and r['delta'] > 0       # Ic só da secundária D (D-70)
    re_ = DS.deslocamento_trecho(_trecho(tipo='ESPACADA', s=1.0)['segments'][0])
    # item 8.37b rev. 1 (D-153): o método (b) com as pressões iniciais abaixo do fundo dá δ 46,0 mm
    # (antes 36,9 mm, Atende) > 3·15 mm → "Não atende (ELS)" pela regra da D-147 (regressão do app)
    assert re_['delta'] == pytest.approx(0.046010, rel=2e-3)
    assert re_['estado'] == DS.status_deslocamento(re_['delta'], re_['limite'])['estado'] == EST.NAO_ATENDE
    rp = DS.deslocamento_projeto(_trecho(tipo='ESPACADA', s=1.0), 0)
    assert rp['delta'] == pytest.approx(re_['delta'], rel=1e-9) and rp['estado'] == re_['estado']


def test_trecho_sem_ficha_nao_verificado():
    import types
    s = _trecho()['segments'][0]
    f = types.SimpleNamespace(eq=None, estado=EST.NAO_ATENDE, mensagem='sem equilíbrio.', z_pe=None)
    r = DS.deslocamento_trecho(s, ficha=f)
    assert r['estado'] == EST.NAO_VERIFICADO and r['checks'][0]['estado'] == EST.NAO_VERIFICADO


# ============================================================================= (b) Winkler
def _hetenyi(H, M0, k, EI):
    b = (k / (4 * EI)) ** .25
    return 2 * H * b / k + 2 * M0 * b * b / k


def test_hetenyi_numeros_do_oraculo():
    assert _ap(_hetenyi(50., 40., 1e4, EI_C30_D60), 5.90469e-3, 1e-5)


@pytest.mark.parametrize('H, M0', [(50., 0.), (0., 40.), (50., 40.)])
def test_winkler_k_constante_converge_para_hetenyi(H, M0):
    L, k, EI = 25., 1e4, EI_C30_D60
    kd = Diagrama.de_pontos([(0., k), (L, k)])
    pd = Diagrama.nulo(0., L)
    ref = _hetenyi(H, M0, k, EI)
    erros = []
    for n in (250, 500, 1000, 2000):
        r = DS.viga_winkler(L, EI, pd, kd, P_topo=H, M_topo=M0, n=n)
        erros.append(abs(r['y_topo'] - ref) / abs(ref))
    assert erros[-1] < 2e-3                      # ≤ 2 % exigido; aqui < 0,2 %
    assert erros[-1] < erros[0]                  # converge com a malha
    # ordem ~2 (h → h/2 divide o erro por ~4) enquanto o erro de truncamento domina
    assert erros[0] / erros[1] > 3.


def _matlock_reese(Zmax):
    """Ay, By por tiro (independente do módulo): Y'''' = −Z·Y, Y''(0), Y'''(0) dados,
    Y''(Zmax) = Y'''(Zmax) = 0; incógnitas Y(0), Y'(0)."""
    def f(Z, u):
        return [u[1], u[2], u[3], -Z * u[0]]

    fund = []
    for i in range(4):
        u0 = [0.] * 4
        u0[i] = 1.
        sol = solve_ivp(f, (0., Zmax), u0, rtol=1e-12, atol=1e-14, method='DOP853')
        fund.append(sol.y[:, -1])
    fund = np.array(fund).T              # coluna i = solução i no pé

    def resolve(Ypp0, Yppp0):
        # u(Zmax) = c0·f0 + c1·f1 + Ypp0·f2 + Yppp0·f3, impõe u2 = u3 = 0
        A = fund[2:4, 0:2]
        b = -(Ypp0 * fund[2:4, 2] + Yppp0 * fund[2:4, 3])
        return np.linalg.solve(A, b)[0]

    return resolve(0., 1.), resolve(1., 0.)


def test_winkler_nh_linear_converge_para_matlock_reese_por_tiro():
    EI, nh, L = EI_C30_D60, 6600., 16.
    T = (EI / nh) ** .2
    Ay, By = _matlock_reese(L / T)
    assert Ay > 0 and By > 0
    H, M0 = 50., 40.
    ref = Ay * H * T ** 3 / EI + By * M0 * T ** 2 / EI
    kd = Diagrama.de_pontos([(0., 0.), (L, nh * L)])
    r = DS.viga_winkler(L, EI, Diagrama.nulo(0., L), kd, P_topo=H, M_topo=M0, n=2000)
    assert _ap(r['y_topo'], ref, 2e-3)


def test_winkler_translacao_pura_exata():
    L, k, p = 6., 2000., 12.
    r = DS.viga_winkler(L, 1e4, Diagrama.de_pontos([(0., p), (L, p)]),
                        Diagrama.de_pontos([(0., k), (L, k)]), n=120)
    assert np.allclose(r['y'], p / k, rtol=1e-8) and max(abs(m) for m in r['M']) < 1e-6


def test_winkler_molas_com_patamar_viga_rigida_a_mao():
    L = 4.
    kd = Diagrama.de_pontos([(0., 1000.), (L, 1000.)])
    pd = Diagrama.de_pontos([(0., 10.), (L, 10.)])
    lim = Diagrama.de_pontos([(0., 4.), (1., 4.), (1., 1e9), (L, 1e9)])
    # βL = (1 000/4·10⁶)^(1/4)·4 = 0,5: viga praticamente rígida; o patamar é nodal (erro O(h)
    # no degrau do limite em z = 1) → malha fina
    r = DS.viga_winkler(L, 1e6, pd, kd, n=800, r_lim_pos=lim)
    assert r['convergiu'] and r['plastificados'] > 0
    assert _ap(r['y_topo'], .0253333, 1e-2)
    assert _ap(r['y'][-1], .0253333 - 4 * 5.33333e-3, 2e-2)
    # sem patamar: translação pura p/k
    r0 = DS.viga_winkler(L, 1e6, pd, kd, n=100)
    assert _ap(r0['y_topo'], .01, 1e-6)


def test_winkler_mecanismo_sem_reacao_suficiente():
    L = 4.
    kd = Diagrama.de_pontos([(0., 1000.), (L, 1000.)])
    pd = Diagrama.de_pontos([(0., 10.), (L, 10.)])
    lim = Diagrama.de_pontos([(0., 2.), (L, 2.)])
    r = DS.viga_winkler(L, 1e5, pd, kd, n=200, r_lim_pos=lim)
    assert not r['convergiu'] and r['mecanismo']


def test_trecho_winkler_converge_com_a_malha():
    s = _trecho()['segments'][0]
    r1 = DS.deslocamento_trecho(s, n=500)
    r2 = DS.deslocamento_trecho(s, n=2000)
    b1, b2 = r1['metodo_b']['delta'], r2['metodo_b']['delta']
    assert b2 > 0 and abs(b1 - b2) / b2 < 5e-3
    assert r2['metodo_b']['analise']['convergiu'] and r2['metodo_b']['analise']['n'] == 2000


# ============================================================================= nh, kh
def test_nh_terzaghi_por_phi_e_davisson():
    assert DS.nh_solo(30., c=0., submerso=False)['nh'] == 2200.
    assert DS.nh_solo(34.9, c=0., submerso=True)['nh'] == 1300.
    assert DS.nh_solo(35., c=0., submerso=False)['nh'] == 6600.
    assert DS.nh_solo(39., c=0., submerso=True)['nh'] == 4400.
    # coesivo drenado (c' > 0): nh de argila mole (Davisson & Prakash), não o de areia — regra até o
    # 8.34, fixada como `regra='argila_mole'` (item 8.35, D-147: o padrão novo é o nh por φ'; a
    # classe passou a se chamar 'argila_mole'); oráculo intacto
    dc = DS.nh_solo(25., c=5., submerso=False, regra='argila_mole')
    assert dc['nh'] == 271. and dc['coesivo'] and dc['classe'] == 'argila_mole'
    assert DS.nh_solo(39., c=5., submerso=True, regra='argila_mole')['nh'] == 271.
    assert DS.nh_solo(40., c=0., submerso=False)['nh'] == 17600.
    assert DS.nh_solo(42., c=0., submerso=True)['nh'] == 10700.
    d = DS.nh_solo(0., c=40., submerso=False)
    assert d['nh'] is None and d['k'] == 67. * 40. and d['coesivo']
    assert not DS.nh_solo(30., c=0.)['coesivo']


def _trecho_camadas(camadas, na_contido=None, na_escavado=None, **cc):
    p = P.example()
    seg = p['segments'][0]
    seg['typology'] = 'CORTINA'
    seg['criteria']['cortina'] = P.new_criteria_cortina_anterior()  # 8.29 (D-138): critérios anteriores fixados; oráculo intacto
    seg['cortina'].update(tipo='JUSTAPOSTA', s=.60)
    seg['soil'].update(q=0., gamma_sat=20., delta=0.)
    seg['soil']['layers'] = camadas
    seg['criteria']['cortina']['sobreescavacao'] = False
    seg['criteria']['cortina'].update(cc)
    topo = seg['base_level'] + seg['cortina']['H']
    if na_contido is not None:
        seg['cortina']['na_contido'] = topo - na_contido
    if na_escavado is not None:
        seg['cortina']['na_escavado'] = topo - na_escavado
    return P.validate(p)['segments'][0]


def test_trecho_com_na_usa_molas_submersas_abaixo_do_na_mais_raso():
    """NA do lado contido acima do fundo → água líquida na carga e molas submersas abaixo do NA
    mais raso (z = 2,0 m < fundo 3,0 m: todas submersas); φ' = 36° → compacidade média
    (Meyerhof) → nh submerso 4 400 kN/m³ (Terzaghi)."""
    s = _trecho_camadas([dict(thickness=3.0, gamma=18., gamma_sat=20., phi=36., c=0.)],
                        na_contido=2.0, na_escavado=3.5)
    r = DS.deslocamento_trecho(s)
    assert r['estado'] == EST.ATENDE and r['metodo_b']['delta'] is not None
    assert r['metodo_b']['z_w'] == pytest.approx(2.0)
    molas = r['metodo_b']['molas']
    assert molas and all(m['submerso'] and m['nh'] == 4400. for m in molas)
    # sem NA: seca, nh 6 600; a água líquida aumenta o deslocamento
    s0 = _trecho_camadas([dict(thickness=3.0, gamma=18., gamma_sat=20., phi=36., c=0.)])
    r0 = DS.deslocamento_trecho(s0)
    assert all(not m['submerso'] and m['nh'] == 6600. for m in r0['metodo_b']['molas'])
    assert r0['metodo_b']['delta'] < r['metodo_b']['delta']


@pytest.mark.usefixtures('k0_antes_875')     # item 8.75 (D-207): oráculo com o K0 de Jaky
def test_trecho_camada_nao_drenada_mola_constante_davisson():
    """Última camada (prolongada até o pé, D-86) com φ' = 0 e su = 80 kPa → k = 67·80 = 5 360
    kN/m² constante abaixo do fundo (Davisson, 1970); segurança pelo γ da ficha (Fp = 1 no
    equilíbrio: com Fp = 2 a ficha não drenada sai "infinita" neste perfil)."""
    s = _trecho_camadas([dict(thickness=2.0, gamma=18., gamma_sat=20., phi=30., c=0.),
                         dict(thickness=1.0, gamma=18., gamma_sat=19., phi=0., c=80.)],
                        seguranca='gamma_ficha')        # com Fp = 2 o passivo não drenado não fecha
    r = DS.deslocamento_trecho(s)
    # item 8.37b rev. 1 (D-153): δ 48,3 mm (antes 42,2 mm, Atende) > 3·15 mm → Não atende (regressão)
    assert r['delta'] == pytest.approx(0.048300, rel=2e-3) and r['estado'] == EST.NAO_ATENDE
    molas = r['metodo_b']['molas']
    assert molas and all(m['nh'] is None and m['k'] == pytest.approx(5360.) for m in molas)
    assert r['molas_coesivas'] and DS.AVISO_COESIVO in r['avisos']
    assert 'molas de solo coesivo estimadas' in ' '.join(r['avisos']).lower()
    assert r['checks'][0]['molas_coesivas'] and r['checks'][0]['estado'] == r['estado']


def test_trecho_argila_drenada_c_positivo_usa_nh_de_argila_mole_com_aviso():
    """Última camada com c' = 10 kPa e φ' = 26° → nh = 271 kN/m³ (não o de areia fofa, 2 200) e
    aviso "molas de solo coesivo estimadas" (D-99 hip. 4)."""
    # item 8.35 (D-147): a regra até o 8.34 é fixada pelo critério `mola_coesivo` 'argila_mole' (o
    # padrão novo dá o nh de areia fofa, 2 200, conferido no fim); oráculo intacto
    s = _trecho_camadas([dict(thickness=2.0, gamma=18., gamma_sat=20., phi=30., c=0.),
                         dict(thickness=1.0, gamma=18., gamma_sat=19., phi=26., c=10.)],
                        mola_coesivo='argila_mole', deslocamento_nao_governa=True)
    r = DS.deslocamento_trecho(s)
    assert r['estado'] == EST.ATENDE
    molas = r['metodo_b']['molas']
    assert molas and all(m['nh'] == 271. and m['coesivo'] for m in molas)
    assert DS.AVISO_COESIVO in r['avisos']
    s2 = _trecho_camadas([dict(thickness=2.0, gamma=18., gamma_sat=20., phi=30., c=0.),
                          dict(thickness=1.0, gamma=18., gamma_sat=19., phi=26., c=10.)],
                         mola_coesivo='phi')
    m2 = DS.deslocamento_trecho(s2)['metodo_b']['molas']
    assert m2 and all(m['nh'] == 2200. and not m['coesivo'] for m in m2)
