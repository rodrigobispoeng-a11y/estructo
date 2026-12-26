"""Item 4.6: flexão, cisalhamento, armaduras mínima/máxima/distribuição, fissuração e dente
(murocalc/dimensionamento.py) — NBR 6118:2026.

ORÁCULOS (escritos ANTES do código; nunca ajustados para o código passar)

Livros/notas de aula brasileiros conferidos página a página (PDF baixado do site do autor):

[B-FNS] BASTOS, P. S. S. *Flexão Normal Simples — Vigas*. UNESP Bauru, out./2023 (texto conforme
  a NBR 6118:2026), item 7.3 "Exemplos Numéricos":
  - Ex. 1º, p. 18-20: bw = 20 cm, d = 47 cm, h = 50 cm, C20, CA-50, γc = 1,4, γs = 1,15,
    Md = 14.000 kN·cm → x = 18,1 cm; x/d = 0,39 (domínio 3); As = 8,10 cm²; As,mín = 0,15 %·bw·h
    = 1,50 cm².
  - Ex. 3º, p. 28-29: bw = 22 cm, d = 55 cm, h = 60 cm, C25, CA-50, Md = 21.000 kN·cm →
    x = 16,2 cm; x/d = 0,29; As = 9,95 cm²; As,mín = 0,15 %·22·60 = 1,98 cm².
  - p. 12-13 (Eq. 15-16): y = λx com λ = 0,8 (fck ≤ 50) ou 0,8 − (fck − 50)/400; σcd = 0,85·ηc·fcd
    (Grupo I) ou [1 − (fck − 50)/200]·0,85·ηc·fcd (Grupo II); ηc = 1 (fck ≤ 40) ou (40/fck)^(1/3).
[B-LAJ] BASTOS, P. S. S. *Lajes de Concreto*. UNESP Bauru, out./2023:
  - Tabela 11, p. 33 (= NBR 6118:2026, Tab. 17.3): ρmín (%) = 0,150 (C20 a C30); 0,164 (C35);
    0,179 (C40); 0,194 (C45); 0,208 (C50); 0,211 (C55); 0,219 (C60); 0,226 (C65); 0,233 (C70);
    0,239 (C75); 0,245 (C80); 0,251 (C85); 0,256 (C90).
  - Tabela 10, p. 33 (= Tab. 19.1): armadura secundária de lajes armadas numa direção:
    As/s ≥ 20 % da principal, ≥ 0,9 cm²/m e ρs ≥ 0,5·ρmín.
  - 3.17.7, p. 60-61, laje em balanço L1: C25, d = 10 cm, As = 6,25 cm²/m (Ø8 c/8), k = |1,6 − d|
    = 1,5 (100 % da armadura chega ao apoio), τRd = 0,25·fctd = 0,3206 MPa → VRd1 = 69,73 kN/m;
    γn = 1,35 (laje em balanço de h = 12 cm). Laje L4: d = 6,5 cm, As = 2,22 cm²/m, k = 1,535 →
    VRd1 = 42,86 kN/m.
  - p. 58 (laje L1, estádio II): o texto imprime xII = 2,70 cm para b = 100, d = 10, As = 6,25,
    αe = 8,72, mas a raiz da equação impressa (x² + 1,09x − 10,9 = 0) é 2,80 cm (2,70 deixa
    resíduo −0,67): erro de digitação do texto. NÃO usado como oráculo; ver o cálculo manual abaixo.
[B-VIG] BASTOS, P. S. S. *Vigas de Concreto Armado — Dimensionamento, Flecha e Fissuração*.
  UNESP Bauru, abr./2024:
  - Tabela 7, p. 64 (= Tab. 13.4): CA, ELS-W, combinação frequente: wk ≤ 0,4 mm (CAA I), 0,3 mm
    (CAA II e III), 0,2 mm (CAA IV).
  - p. 65 (17.3.3.2): wk = menor de Ø/(12,5η1)·σs/Es·3σs/fctm e Ø/(12,5η1)·σs/Es·(4/ρr + 45);
    estádio II com αe = 15; Acri limitada a 7,5Ø do eixo da barra.
  - Tabela 8, p. 66 (= Tab. 17.2): σs 160/200/240/280/320/360/400 MPa → Ømáx 32/25/20/16/12,5/
    10/8 mm e smáx 30/25/20/15/10/5/— cm (concreto sem armaduras ativas).
  - 17.1 Exemplo 1, p. 68-70: C40 (fctm = 0,3·40^(2/3) = 3,51 MPa), CA-50 (η1 = 2,25,
    Es = 21.000 kN/cm²), Ø 25 mm, σs = 25,18 kN/cm², ρr = 0,07264 → wk1 (com ρr) = 0,11 mm,
    wk2 (com fctm) = 0,23 mm, wk = 0,11 mm (valores impressos com 2 casas; conferidos à mão:
    0,1067 e 0,2295).

Cálculos manuais (aritmética de calculadora, sem o pacote):

[M-70] Flexão C70 (Grupo II), CA-50, b = 1 m, d = 0,30 m, Md = 500 kN·m/m:
    αc = 0,85·(1 − 20/200) = 0,765; λ = 0,8 − 20/400 = 0,75; ηc = (40/70)^(1/3) = 0,82983;
    σcd = 0,765·0,82983·70/1,4 = 31,741 MPa; y = d − √(d² − 2Md/(σcd·b)) =
    0,30 − √(0,09 − 1000/31741) = 0,30 − 0,241857 = 0,058143 m; x = y/λ = 0,077524 m;
    x/d = 0,2584 (≤ 0,35, 14.6.4.3); As = Md/(fyd·(d − y/2)) = 500/(434.783·0,270929) =
    42,45 cm²/m.
[M-II] Estádio II, seção retangular, armadura simples (dados de [B-LAJ] p. 58):
    b = 100 cm, d = 10 cm, As = 6,25 cm², αe = 8,72: b·x²/2 = αe·As·(d − x) →
    x² + 1,09x − 10,9 = 0 → x = (−1,09 + √44,7881)/2 = 2,8012 cm;
    I_II = b·x³/3 + αe·As·(d − x)² = 732,68 + 2824,34 = 3557,0 cm⁴;
    M = 989 kN·cm → σs = M/(As·(d − x/3)) = 989/(6,25·9,06627) = 17,454 kN/cm² = 174,5 MPa.
[M-T1] T1 do example(): H = 3, h = 0,30, B = 2, a = 0,30, t = 0,20, c_solo = 0,05, C30, CA-50,
    Ø10 c/15 (fuste face terra, base sup./inf.), Ø8 c/20 face livre, distribuição Ø6,3 c/20,
    CAA II. Esforços do 4.5 (oráculo manual em tests/test_esforcos.py):
    γ do empuxo 1,4 (NBR 6118:2026, Tab. 11.1 — decisão do engenheiro em 2026-10-22, D-34):
    fuste ELU M = 1,4·19,683 + 1,4·12,15 = 44,5662 kN·m/m; V = 1,4·21,87 + 1,4·9 = 43,218 kN/m;
    frequente M = 19,683 + 0,7·12,15 = 28,188 kN·m/m; talão ELU M = −46,640; ponta ELU 5,586.
  Fuste (engaste): d = 0,20 − 0,05 − 0,0063 − 0,005 = 0,1387 m; σcd = 0,85·30/1,4 = 18,2143 MPa;
    y = 0,1387 − √(0,019238 − 2·44,5662/18214,3) = 0,1387 − √0,0143441 = 0,1387 − 0,119767 =
    0,018933 m; x/d = 0,018933/(0,8·0,1387) = 0,1706;
    As = 44,5662/(434.783·(0,1387 − 0,0094665)) = 7,932 cm²/m > As,ef = π·1,0²/4/0,15 =
    5,236 cm²/m → NÃO ATENDE. As,mín = 0,15 %·100·20 = 3,0 cm²/m.
  Cortante no engaste: fctd = 0,7·0,3·30^(2/3)/1,4 = 1,4483 MPa; τRd = 0,25·fctd = 0,36206 MPa;
    k = 1,6 − 0,1387 = 1,4613; ρ1 = 5,236/(100·13,87) = 0,003775;
    VRd1 = 362,06·1,4613·(1,2 + 40·0,003775)·0,1387 = 99,14 kN/m ≥ 43,218 → atende.
  Fissuração no engaste (frequente 28,188): αe·As = 15·5,236e-4 = 7,854e-3 m²;
    x = −αeAs + √((αeAs)² + 2·αeAs·d) = 0,039479 m; σs = M/(As·(d − x/3)) = 428,8 MPa;
    fctm = 0,3·30^(2/3) = 2,8965 MPa; Ø/(12,5η1) = 10/28,125 = 0,35556;
    wk2 = 0,35556·(428,83/210.000)·(3·428,83/2,8965) = 0,3225 mm;
    Acri = min(s; 15Ø)·[(h − d) + 7,5Ø] = 0,15·(0,0613 + 0,075) = 0,020445 m²; ρr = 0,785e-4/0,020445
    = 0,003842; wk1 = 0,35556·0,0020420·(4/0,003842 + 45) = 0,7887 mm; wk = 0,3225 > 0,3 mm
    (CAA II) → NÃO ATENDE.
  Talão (M = −46,640, face superior): d = 0,30 − 0,05 − 0,005 − 0,0063 = 0,2387 m;
    y = 0,2387 − √(0,056978 − 93,280/18214,3) = 0,010980 m; As = 46,640/(434.783·0,233210) =
    4,600 cm²/m; As,mín = 0,15 %·100·30 = 4,50 cm²/m; As,nec = 4,600 ≤ 5,236 → atende.
  Ponta (M = 5,586, face inferior): y = 0,2387 − √(0,056978 − 11,172/18214,3) = 0,001288 m;
    As = 5,586/(434.783·0,238056) = 0,540 cm²/m < As,mín = 4,50 →
    As,nec = 4,50 ≤ 5,236 → atende.
  Distribuição Ø6,3 c/20 = π·0,63²/4/0,20 = 1,559 cm²/m. Fuste: máx(0,2·5,236; 0,9;
    0,5·0,0015·100·20 = 1,50) = 1,50 → atende. Base: máx(0,2·5,236; 0,9; 0,5·0,0015·100·30 =
    2,25) = 2,25 → NÃO ATENDE (Tab. 19.1, por face — D-35).
  Face livre (construtiva, D-35): máx(0,9; 0,5·ρmín·b·t = 1,50) = 1,50 ≤ Ø8 c/20 = 2,513 → atende.
[M-DE] Dente do T1 com h_frente = 1,0 m, dente 0,30 × 0,30, solo à frente = aterro (modo σadm):
    Kp = tg²(60°) = 3; pressão no dente de Kp·γ·h_f a Kp·γ·(h_f + h_d):
    Pp = 3·(18·1,0·0,30 + 18·0,30²/2) = 18,63 kN/m; M no engaste (face inferior da base;
    parcela uniforme com braço h_d/2, triangular — crescente com a profundidade — com braço
    2h_d/3) = 3·(5,4·0,15 + 0,81·0,20) = 2,916 kN·m/m. ΣEh do deslizamento prolongado ao fundo
    do dente (H = 3,30 m) = ½·(1/3)·18·3,3² + (1/3)·10·3,3 = 43,67 kN/m > Pp → governa Pp.
    γ = máx(γ empuxo, γq, γ água) = 1,4 (D-34, decisão do engenheiro em 2026-10-22):
    Hd = 1,4·18,63 = 26,082 kN/m; Md = 1,4·2,916 = 4,0824 kN·m/m.
    d = 0,30 − 0,05 − 0,0063 − 0,005 = 0,2387 m (Ø da base inferior, distribuição por fora);
    y = 0,2387 − √(0,056978 − 8,1648/18214,3) = 0,00094082 m;
    As = 4,0824/(434.783·(0,2387 − 0,00047041)) = 0,3941 cm²/m < As,mín = 0,15 %·100·30 = 4,50 →
    As,nec = 4,50 cm²/m; VRd1 = 362,06·(1,6 − 0,2387)·(1,2 + 40·4,5/(100·23,87))·0,2387 =
    150,05 kN/m ≥ 26,082.
"""
import copy
import math

import pytest

from estructo.fundacoes.muros.motor import dimensionamento as D
from estructo.fundacoes.muros.motor import esforcos as E
from estructo.fundacoes.muros.motor import trecho as P

# item 8.61: os oráculos à mão deste arquivo usam os padrões de trecho anteriores (cobrimento de 50 mm, sem solo à frente)
pytestmark = pytest.mark.usefixtures('padroes_antes_861')


TOL = 0.02


def _t1():
    return P.validate(P.example())['segments'][0]


def _trecho(**mods):
    s = P.new_segment('T1')
    for bloco in ('section', 'soil', 'criteria', 'materials', 'foundation', 'reinforcement'):
        s[bloco].update(mods.pop(bloco, {}))
    s.update(mods)
    proj = dict(schema_version=1, format='MuroCalc', name='teste', author='',
                alignment=dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False),
                segments=[s])
    return P.validate(proj)['segments'][0]


def _check(res, elemento, verificacao):
    for c in res['checks']:
        if c['elemento'] == elemento and c['verificacao'] == verificacao:
            return c
    raise AssertionError(f'check {elemento}/{verificacao} ausente: '
                         f"{[(c['elemento'], c['verificacao']) for c in res['checks']]}")


# ============================================================ flexão simples (livro)
def test_flexao_bastos_ex1_c20():
    """[B-FNS] Ex. 1º, p. 18-20."""
    r = D.flexao_simples(140., 0.20, 0.47, 20., 500., 1.4, 1.15)
    assert r['x'] == pytest.approx(0.181, rel=TOL)
    assert r['x_d'] == pytest.approx(0.39, rel=TOL)
    assert r['As'] * 1e4 == pytest.approx(8.10, rel=TOL)
    assert r['dominio'] == 3 and r['ok']
    assert D.rho_min(20., 500., 1.4, 1.15) * 0.20 * 0.50 * 1e4 == pytest.approx(1.50, rel=TOL)


def test_flexao_bastos_ex3_c25():
    """[B-FNS] Ex. 3º, p. 28-29."""
    r = D.flexao_simples(210., 0.22, 0.55, 25., 500., 1.4, 1.15)
    assert r['x'] == pytest.approx(0.162, rel=TOL)
    assert r['As'] * 1e4 == pytest.approx(9.95, rel=TOL)
    assert r['ok']
    assert D.rho_min(25., 500., 1.4, 1.15) * 0.22 * 0.60 * 1e4 == pytest.approx(1.98, rel=TOL)


def test_flexao_grupo_ii_c70_manual():
    """[M-70]: λ, αc, ηc (17.2.2) e x/d ≤ 0,35 (14.6.4.3)."""
    ac, lam, eta = D.bloco_retangular(70.)
    assert (ac, lam) == pytest.approx((0.765, 0.75))
    assert eta == pytest.approx((40 / 70) ** (1 / 3))
    r = D.flexao_simples(500., 1.0, 0.30, 70., 500., 1.4, 1.15)
    assert r['y'] == pytest.approx(0.058143, rel=1e-3)
    assert r['x_d'] == pytest.approx(0.2584, rel=1e-3)
    assert r['x_d_lim'] == pytest.approx(0.35)
    assert r['As'] * 1e4 == pytest.approx(42.45, rel=1e-3)
    assert r['ok']


def test_flexao_x_d_acima_do_limite_e_secao_insuficiente():
    # mesma seção do [M-70] com Md maior: x/d > 0,35 → não atende (sem armadura dupla em muros)
    # (Md máx. do bloco = σcd·d²/2 = 31741·0,09/2 = 1428 kN·m/m; 1200 → x/d = 0,80)
    r = D.flexao_simples(1200., 1.0, 0.30, 70., 500., 1.4, 1.15)
    assert r['x_d'] > 0.35 and not r['ok']
    # momento acima do máximo do bloco retangular: sem solução
    r = D.flexao_simples(5000., 1.0, 0.30, 30., 500., 1.4, 1.15)
    assert r['As'] is None and not r['ok']


def test_eta_c_e_eps_cu():
    assert D.bloco_retangular(40.)[2] == 1.0
    assert D.bloco_retangular(50.) == pytest.approx((0.85, 0.8, (40 / 50) ** (1 / 3)))
    # 8.2.10.1: εcu = 3,5 ‰ (fck ≤ 50); 2,6 ‰ + 35 ‰·[(90 − fck)/100]^4
    assert D.eps_cu(30.) == pytest.approx(3.5e-3)
    assert D.eps_cu(90.) == pytest.approx(2.6e-3)
    assert D.eps_cu(70.) == pytest.approx(2.6e-3 + 35e-3 * 0.2 ** 4)


@pytest.mark.parametrize('fck, rho', [(20, .150), (25, .150), (30, .150), (35, .164),
                                      (40, .179), (45, .194), (50, .208), (55, .211),
                                      (60, .219), (65, .226), (70, .233), (75, .239),
                                      (80, .245), (85, .251), (90, .256)])
def test_rho_min_tabela_17_3(fck, rho):
    """[B-LAJ] Tabela 11, p. 33 (= NBR 6118:2026, Tab. 17.3)."""
    assert D.rho_min(fck, 500., 1.4, 1.15) == pytest.approx(rho / 100)


def test_rho_min_fora_da_tabela_pelo_md_min():
    """Fora do domínio da Tab. 17.3 (CA-60): Md,mín = 0,8·W0·fctk,sup (17.3.5.2.1), d = 0,8h,
    mínimo absoluto 0,15 %. C30/CA-60: fctk,sup = 1,3·2,8965 = 3,7655 MPa;
    Md,mín/(b·h²) = 0,8/6·3765,4 = 502,05 kPa; com d = 0,8: y = 0,8 − √(0,64 − 2·502,05/18214,3)
    = 0,035230; ρ = 502,05/(521.739·(0,8 − 0,017615)) = 0,1230 % → 0,15 % (mínimo absoluto).
    C90/CA-60: fctm = 2,12·ln(1 + 0,1·98) = 5,0446 (8.2.5); fctk,sup = 6,5580;
    m = 0,8/6·6558,0 = 874,40 kPa; σcd = 0,85·(1 − 40/200)·(40/90)^(1/3)·90/1,4 = 33,360 MPa;
    y = 0,8 − √(0,64 − 2·874,40/33360) = 0,033464; ρ = 874,40/(521.739·0,783268) = 0,2140 %."""
    assert D.rho_min(30., 600., 1.4, 1.15) == pytest.approx(0.0015)
    assert D.rho_min(90., 600., 1.4, 1.15) == pytest.approx(0.002140, rel=1e-3)


# ============================================================ cortante (livro)
def test_vrd1_bastos_laje_l1_balanco():
    """[B-LAJ] 3.17.7, p. 60-61, laje L1 (balanço, C25, d = 10 cm, Ø8 c/8 = 6,25 cm²/m)."""
    r = D.vrd1_laje(0.10, 6.25e-4, 25., 1.4)
    assert r['tau_rd'] == pytest.approx(320.6, rel=1e-3)        # kPa (0,3206 MPa)
    assert r['k'] == pytest.approx(1.5)
    assert r['rho1'] == pytest.approx(0.00625)
    assert r['VRd1'] == pytest.approx(69.73, rel=TOL)
    assert D.gamma_n_balanco(0.12) == pytest.approx(1.35)      # [B-LAJ] p. 60


def test_vrd1_bastos_laje_l4():
    r = D.vrd1_laje(0.065, 2.22e-4, 25., 1.4)
    assert r['k'] == pytest.approx(1.535)
    assert r['VRd1'] == pytest.approx(42.86, rel=TOL)


def test_vrd1_limites():
    # ρ1 ≤ 0,02; τRd limitado ao de fck = 60 MPa; k ≥ 1; k = 1 sem armadura até o apoio
    a = D.vrd1_laje(0.20, 100e-4, 30., 1.4)
    assert a['rho1'] == pytest.approx(0.02)
    assert D.vrd1_laje(0.20, 5e-4, 80., 1.4)['tau_rd'] == pytest.approx(
        D.vrd1_laje(0.20, 5e-4, 60., 1.4)['tau_rd'])
    assert D.vrd1_laje(0.70, 5e-4, 30., 1.4)['k'] == pytest.approx(1.0)
    assert D.vrd1_laje(0.20, 5e-4, 30., 1.4, armadura_no_apoio=False)['k'] == pytest.approx(1.0)


def test_gamma_n_balanco():
    # NBR 6118:2026, Tab. 13.2: γn = 1,95 − 0,05h (h em cm) para h < 19 cm; 1 para h ≥ 19 cm
    assert D.gamma_n_balanco(0.19) == pytest.approx(1.0)
    assert D.gamma_n_balanco(0.25) == pytest.approx(1.0)
    assert D.gamma_n_balanco(0.10) == pytest.approx(1.45)
    assert D.gamma_n_balanco(0.15) == pytest.approx(1.20)


# ============================================================ fissuração
def test_wk_bastos_vigas_exemplo1():
    """[B-VIG] 17.1 Ex. 1, p. 70 (valores impressos com 2 casas: tolerância de 0,005 mm)."""
    assert D.fctm(40.) == pytest.approx(3.51, abs=0.005)
    r = D.abertura_fissuras(25., 251.8, 0.07264, 2.25, D.fctm(40.))
    assert r['wk_rho'] == pytest.approx(0.11, abs=0.005)
    assert r['wk_fct'] == pytest.approx(0.23, abs=0.005)
    assert r['wk'] == pytest.approx(0.11, abs=0.005)
    # conferência à mão com mais casas: 0,1067 e 0,2295 mm
    assert r['wk_rho'] == pytest.approx(0.1067, rel=TOL)
    assert r['wk_fct'] == pytest.approx(0.2295, rel=TOL)


def test_estadio_ii_manual():
    """[M-II]."""
    r = D.estadio_ii(9.89, 1.0, 0.10, 6.25e-4, alpha_e=8.72)
    assert r['x'] == pytest.approx(0.028012, rel=1e-3)
    assert r['I'] * 1e8 == pytest.approx(3557.0, rel=1e-3)
    assert r['sigma_s'] / 1000 == pytest.approx(174.5, rel=1e-3)     # MPa


@pytest.mark.parametrize('sigma, phi, s', [(150., 32., .30), (160., 32., .30), (161., 25., .25),
                                           (240., 20., .20), (300., 12.5, .10),
                                           (360., 10., .05), (390., 8., None)])
def test_tabela_17_2(sigma, phi, s):
    """[B-VIG] Tabela 8, p. 66 (= Tab. 17.2), sem interpolação: linha da tensão imediatamente
    superior (a favor da segurança — D-35)."""
    t = D.tabela_17_2(sigma)
    assert t['phi_max'] == pytest.approx(phi)
    assert t['s_max'] == (None if s is None else pytest.approx(s))


def test_tabela_17_2_acima_de_400():
    assert D.tabela_17_2(450.)['phi_max'] is None


def test_wk_limite_por_caa():
    """[B-VIG] Tabela 7, p. 64 (= Tab. 13.4)."""
    assert [D.WK_LIMITE[c] for c in ('I', 'II', 'III', 'IV')] == [0.4, 0.3, 0.3, 0.2]


# ============================================================ T1 do example() completo
def test_t1_fuste_flexao_no_engaste(arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    res = D.dimensionar_trecho(_t1())
    fu = res['elementos']['fuste']
    a0 = fu['amostras'][0]
    assert a0['y'] == pytest.approx(0.30)
    assert a0['Md'] == pytest.approx(44.5662, rel=1e-6)
    assert a0['d'] == pytest.approx(0.1387)
    assert a0['x_d'] == pytest.approx(0.1706, rel=1e-3)
    assert a0['As_calc'] * 1e4 == pytest.approx(7.932, rel=1e-3)
    assert a0['As_min'] * 1e4 == pytest.approx(3.0, rel=1e-6)
    assert fu['As_fornecida'] * 1e4 == pytest.approx(5.236, rel=1e-3)
    c = _check(res, 'fuste', 'Flexão — face do aterro')
    assert c['estado'] == D.NAO_ATENDE
    assert c['As_nec'] * 1e4 == pytest.approx(7.932, rel=1e-3)
    assert c['y'] == pytest.approx(0.30)
    assert res['estado'] == D.NAO_ATENDE


def test_t1_fuste_cortante_e_fissuracao(arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    res = D.dimensionar_trecho(_t1())
    a0 = res['elementos']['fuste']['amostras'][0]
    assert a0['Vd'] == pytest.approx(43.218, rel=1e-6)
    assert a0['VRd1'] == pytest.approx(99.14, rel=1e-3)
    assert _check(res, 'fuste', 'Cortante sem armadura transversal')['estado'] == D.ATENDE
    assert a0['M_freq'] == pytest.approx(28.188, rel=1e-6)
    assert a0['sigma_s'] / 1000 == pytest.approx(428.8, rel=1e-3)
    assert a0['wk_fct'] == pytest.approx(0.3225, rel=1e-3)
    assert a0['wk_rho'] == pytest.approx(0.7887, rel=1e-3)
    assert a0['wk'] == pytest.approx(0.3225, rel=1e-3)
    c = _check(res, 'fuste', 'Fissuração (ELS-W)')
    assert c['estado'] == D.NAO_ATENDE and c['limite'] == pytest.approx(0.3)


def test_t1_base_talao_ponta(arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    res = D.dimensionar_trecho(_t1())
    ta = _check(res, 'talão', 'Flexão — face superior')
    assert ta['Md'] == pytest.approx(46.640, rel=1e-4)
    assert ta['As_calc'] * 1e4 == pytest.approx(4.600, rel=1e-3)
    assert ta['As_nec'] * 1e4 == pytest.approx(4.600, rel=1e-3)
    assert ta['estado'] == D.ATENDE
    po = _check(res, 'ponta', 'Flexão — face inferior')
    assert po['Md'] == pytest.approx(5.586, rel=1e-3)
    assert po['As_calc'] * 1e4 == pytest.approx(0.540, rel=2e-3)
    assert po['As_nec'] * 1e4 == pytest.approx(4.50, rel=1e-6)
    assert po['estado'] == D.ATENDE
    # sem tração na face superior da ponta nem na inferior do talão (M de um só sinal)
    with pytest.raises(AssertionError):
        _check(res, 'ponta', 'Flexão — face superior')
    for el in ('ponta', 'talão'):
        assert _check(res, el, 'Cortante sem armadura transversal')['estado'] == D.ATENDE


def test_t1_distribuicao_e_face_livre():
    res = D.dimensionar_trecho(_t1())
    cf = _check(res, 'fuste', 'Armadura de distribuição')
    assert cf['As_nec'] * 1e4 == pytest.approx(1.50, rel=1e-6)
    assert cf['As_fornecida'] * 1e4 == pytest.approx(1.559, rel=1e-3)
    assert cf['estado'] == D.ATENDE
    cb = _check(res, 'base', 'Armadura de distribuição')
    assert cb['As_nec'] * 1e4 == pytest.approx(2.25, rel=1e-6)
    assert cb['estado'] == D.NAO_ATENDE
    fl = _check(res, 'fuste', 'Face livre (armadura construtiva)')
    assert fl['As_nec'] * 1e4 == pytest.approx(1.50, rel=1e-6)
    assert fl['estado'] == D.ATENDE


def test_t1_detalhamento_espacamento_diametro_maximo():
    res = D.dimensionar_trecho(_t1())
    c = _check(res, 'fuste', 'Detalhamento (Ø, espaçamento, As máx.)')
    assert c['estado'] == D.ATENDE
    # Ø25 num fuste de 20 cm: Ø > h/8 = 25 mm? 25 = 25 → atende; Ø 32 não
    s = _t1()
    s['reinforcement']['stem_soil'] = dict(diameter=32., spacing=0.15)
    c = _check(D.dimensionar_trecho(s), 'fuste', 'Detalhamento (Ø, espaçamento, As máx.)')
    assert c['estado'] == D.NAO_ATENDE and 'h/8' in c['detalhe']
    s = _t1()
    s['reinforcement']['stem_soil'] = dict(diameter=10., spacing=0.25)
    c = _check(D.dimensionar_trecho(s), 'fuste', 'Detalhamento (Ø, espaçamento, As máx.)')
    assert c['estado'] == D.NAO_ATENDE and '20 cm' in c['detalhe']


def test_t1_com_armadura_maior_atende_flexao_e_reduz_wk(arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    s = _t1()
    s['reinforcement']['stem_soil'] = dict(diameter=12.5, spacing=0.10)
    res = D.dimensionar_trecho(s)
    a0 = res['elementos']['fuste']['amostras'][0]
    # d = 0,20 − 0,05 − 0,0063 − 0,00625 = 0,13745 m
    assert a0['d'] == pytest.approx(0.13745)
    assert _check(res, 'fuste', 'Flexão — face do aterro')['estado'] == D.ATENDE
    assert a0['wk'] < 0.3


def test_sugestao_atende():
    res = D.dimensionar_trecho(_t1())
    c = _check(res, 'fuste', 'Flexão — face do aterro')
    sug = c['sugestao']
    assert sug is not None
    from estructo.fundacoes.muros.motor.armadura import area_por_metro
    assert area_por_metro(sug['diameter'], sug['spacing']) / 1e4 >= c['As_nec'] - 1e-12
    assert sug['spacing'] <= 0.20 + 1e-12 and sug['diameter'] <= 200. / 8 + 1e-9


# ============================================================ fuste: todas as amostras
def test_fuste_verifica_todas_as_amostras_e_acha_a_critica_fora_do_engaste(arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    """D-34 item 10: a seção crítica pode não ser o engaste. Esforços injetados com um momento
    maior a meia altura: a verificação deve achá-lo (não só o engaste)."""
    s = _trecho(section=dict(tapered=True, t_top=0.20, t_base=0.40))
    es = E.esforcos_trecho(s)
    es = copy.deepcopy(es)
    am = es['fuste']['combinacoes']['ELU']['amostras']
    i = len(am) // 2
    am[i]['M'] = 200.
    res = D.dimensionar_trecho(s, esforcos=es)
    fu = res['elementos']['fuste']
    assert len(fu['amostras']) == len(am)
    c = _check(res, 'fuste', 'Flexão — face do aterro')
    assert c['y'] == pytest.approx(am[i]['y'])
    # d(y) variável no trapezoidal
    ds = [a['d'] for a in fu['amostras']]
    assert ds[0] > ds[-1]
    assert ds[0] == pytest.approx(0.40 - 0.05 - 0.0063 - 0.005)


def test_fuste_trapezoidal_amostras_coerentes_com_funcoes_puras():
    s = _trecho(section=dict(tapered=True, t_top=0.20, t_base=0.40))
    res = D.dimensionar_trecho(s)
    m = s['materials']
    for a in res['elementos']['fuste']['amostras']:
        r = D.flexao_simples(a['Md'], 1., a['d'], m['fck'], m['fyk'], m['gamma_c'], m['gamma_s'])
        assert a['As_calc'] == pytest.approx(r['As'] if r['As'] else 0., abs=1e-12)
        assert a['As_min'] == pytest.approx(D.rho_min(m['fck'], m['fyk'], m['gamma_c'],
                                                      m['gamma_s']) * a['t'])


def test_gamma_n_aplicado_no_fuste_fino():
    # fuste trapezoidal com topo de 15 cm: nas amostras com t < 19 cm, Md = γn·M
    s = _trecho(section=dict(tapered=True, t_top=0.15, t_base=0.30))
    es = E.esforcos_trecho(s)
    res = D.dimensionar_trecho(s, esforcos=es)
    am = es['fuste']['combinacoes']['ELU']['amostras']
    for a, b in zip(res['elementos']['fuste']['amostras'], am):
        g = D.gamma_n_balanco(a['t'])
        assert a['gamma_n'] == pytest.approx(g)
        assert a['Md'] == pytest.approx(g * b['M'])
    assert res['elementos']['fuste']['amostras'][-1]['gamma_n'] == pytest.approx(1.20)


# ============================================================ tipologias e fundação
def test_l_ext_sem_talao():
    s = _trecho(typology='L-EXT', section=dict(a=1.80))
    res = D.dimensionar_trecho(s)
    assert res['elementos']['talão'] is None
    assert res['elementos']['ponta'] is not None
    assert not any(c['elemento'] == 'talão' for c in res['checks'])


def test_dente_manual(arranjo_antes_877):
    # item 8.77: oráculo do arranjo anterior (distribuição por fora, base em barras retas) — fixture, oráculo intacto
    """[M-DE]."""
    s = _trecho(section=dict(key=dict(enabled=True, width=0.30, height=0.30, position=0.80)),
                soil=dict(h_front=1.0))
    res = D.dimensionar_trecho(s)
    de = res['elementos']['dente']
    assert de['Pp_max'] == pytest.approx(18.63, rel=1e-6)
    assert de['Eh_deslizamento'] == pytest.approx(43.67, rel=1e-3)
    assert de['Hk'] == pytest.approx(18.63, rel=1e-6)
    assert de['Mk'] == pytest.approx(2.916, rel=1e-6)
    assert de['Hd'] == pytest.approx(26.082, rel=1e-6)
    assert de['Md'] == pytest.approx(4.0824, rel=1e-6)
    assert de['d'] == pytest.approx(0.2387)
    assert de['As_calc'] * 1e4 == pytest.approx(0.3941, rel=1e-3)
    assert de['As_nec'] * 1e4 == pytest.approx(4.50, rel=1e-6)
    assert de['VRd1'] == pytest.approx(150.05, rel=1e-3)
    c = _check(res, 'dente', 'Flexão do dente')
    # o modelo não tem armadura do dente: As necessária informada, pendência do detalhamento
    assert c['estado'] == D.NAO_VERIFICADO
    assert c['As_nec'] * 1e4 == pytest.approx(4.50, rel=1e-6)
    assert _check(res, 'dente', 'Cortante sem armadura transversal')['estado'] == D.ATENDE
    assert any('dente' in p.lower() for p in res['pendencias'])


def test_dente_limitado_pelo_empuxo_do_deslizamento():
    # dente muito alto: Pp > ΣEh → a força no dente é ΣEh (equilíbrio, atrito >= 0)
    s = _trecho(section=dict(key=dict(enabled=True, width=0.30, height=1.20, position=0.80)),
                soil=dict(h_front=1.0))
    de = D.dimensionar_trecho(s)['elementos']['dente']
    assert de['Pp_max'] > de['Eh_deslizamento']
    assert de['Hk'] == pytest.approx(de['Eh_deslizamento'])
    assert de['Mk'] == pytest.approx(de['Mk_passivo'] * de['Eh_deslizamento'] / de['Pp_max'])


def test_sem_dente():
    res = D.dimensionar_trecho(_t1())
    assert res['elementos']['dente'] is None


def test_checks_tem_campos_e_memoria():
    res = D.dimensionar_trecho(_t1())
    for c in res['checks']:
        for k in ('elemento', 'verificacao', 'estado', 'valor', 'limite', 'detalhe', 'fonte',
                  'memoria'):
            assert k in c
        assert c['estado'] in (D.ATENDE, D.NAO_ATENDE, D.NAO_VERIFICADO)
        assert 'NBR' in c['fonte'] or 'D-3' in c['fonte']
    assert res['hipoteses']


def test_nao_importa_streamlit():
    import estructo.fundacoes.muros.motor.dimensionamento as mod
    src = open(mod.__file__, encoding='utf-8').read()
    assert 'streamlit' not in src
