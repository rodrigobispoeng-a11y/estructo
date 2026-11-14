"""Item 4.4a: tombamento e deslizamento (murocalc/estabilidade.py).

ORÁCULOS (escritos ANTES do código; nunca ajustados para o código passar):

[Das1] Das, B. M., *Principles of Foundation Engineering*, 7ª ed. (Cengage, 2011), cap. 8,
       Exemplo 8.1 (muro de flexão, α = 10°; tabela de forças em test_estabilidade_forcas.py):
       ΣV = 470,45 kN/m; ΣMR = 1128,98; Mo = Ph·H'/3 = 379,25 kN·m/m → FS tombamento = 2,98.
       Deslizamento com o solo de fundação γ2 = 19, φ'2 = 20°, c'2 = 40 kPa, D = 1,5 m,
       k1 = k2 = 2/3: Kp = tg²(45° + 10°) = 2,04; Pp = ½·γ2·D²·Kp + 2·c'2·√Kp·D = 215 kN/m;
       resistência ΣV·tg(⅔φ'2) + B·⅔c'2 = 218,2; FS = (218,2 + 215)/158,95 = 2,73.
       Números conferidos na reprodução do exemplo nas notas de A. A. Basma, *Foundation
       Engineering*, cap. 6, Exemplo 2 (https://pdfcoffee.com/4-t-pdf-free.html).
[Das2] Das, mesma ed., Exemplo 8.2 (muro de gravidade, Coulomb), via METU CE366 Recitation 5
       (2012), problema P2, p. 8: ΣV = 399,75; ΣMr = 764,46; Mo = 274,83 → FS tomb. = 2,78;
       deslizamento sem Pp: [399,75·tg(⅔·24°) + ⅔·30·3,5]/126,65 = 1,46.
[M]    METU CE366 Recitation 5 (2012), problema P1, p. 2–4: (FS)ov = 1855,75/832 = 2,23;
       (FS)sliding = 655,5·0,5/272 = 1,20 (tg δ base = 0,5 dado); dente: passivo da areia
       (Kp = 3,25, γ = 20) com tensão vertical a partir do topo da base (1 m de aterro):
       Pp = 65·D + ½·65·D², com FS = 2 no passivo, FS = 1,5 → D = 1,43 m.
       https://users.metu.edu.tr/nejan/366/files/Recitation5_RetainingStructures_Part_A_Spring2012-NEW.pdf
[C]    Cálculo manual passo a passo documentado em cada teste.

Convenções: momentos em torno da aresta externa inferior da ponta (x = 0, y = 0).
"""
import math

import pytest

from estructo.fundacoes.muros.motor import empuxo as E
from estructo.fundacoes.muros.motor import estabilidade as S
from estructo.fundacoes.muros.motor import trecho as P

LIVRO = 0.02
REL = 1e-6
TG20 = math.tan(math.radians(20.))


def _trecho(**mods):
    s = P.new_segment('T1')
    for bloco in ('section', 'soil', 'criteria', 'materials'):
        s[bloco].update(mods.pop(bloco, {}))
    for k, v in mods.pop('drainage', {}).items():
        s['drainage'][k].update(v)
    s.update(mods)
    proj = dict(schema_version=1, format='MuroCalc', name='teste', author='',
                alignment=dict(vertices=[dict(x=0., y=0.), dict(x=10., y=0.)], closed=False),
                segments=[s])
    return P.validate(proj)['segments'][0]


# ----------------------------------------------------------------------------- funções básicas
def test_kp_rankine():
    """[C] Kp = tg²(45° + φ'/2): φ' = 30° → 3 exato; [Das1] φ' = 20° → 2,04."""
    assert S.kp_rankine(30.) == pytest.approx(3., rel=1e-12)
    assert S.kp_rankine(20.) == pytest.approx(2.04, rel=LIVRO)


def test_passivo_das_8_1():
    """[Das1] Pp = 215 kN/m (com coesão)."""
    r = S.empuxo_passivo(19., 20., 1.5, c=40., coesao=True)
    assert r['Pp'] == pytest.approx(215., rel=LIVRO)


def test_passivo_metu_dente():
    """[M] Kp(32°) = 3,25; σv no topo da zona passiva = 1·20 = 20 kPa (q); D = 1,43:
    Pp = 65·1,43 + 32,5·1,43² = 92,95 + 66,46 = 159,41 kN/m."""
    r = S.empuxo_passivo(20., 32., 1.43, q=20.)
    assert r['Kp'] == pytest.approx(3.25, rel=LIVRO)
    assert r['Pp'] == pytest.approx(65 * 1.43 + 32.5 * 1.43 ** 2, rel=LIVRO)
    fs = S.fs_deslizamento(V=655.5, Eh=272., phi=math.degrees(math.atan(.5)), B=5., k1=1.,
                           Pp=r['Pp'] / 2.)
    assert fs['FS'] == pytest.approx(1.5, rel=LIVRO)


def test_fs_das_8_2_gravidade():
    """[Das2] FS tombamento 2,78; deslizamento sem passivo 1,46."""
    assert S.fs_tombamento(764.46, 274.83)['FS'] == pytest.approx(2.78, rel=LIVRO)
    r = S.fs_deslizamento(V=399.75, Eh=126.65, phi=24., B=3.5, c=30.)
    assert r['FS'] == pytest.approx(1.46, rel=LIVRO)


def test_fs_metu_p1():
    """[M] (FS)ov = 2,23; (FS)sliding = 1,20 (tg δ = 0,5 → k1 = 1, φ = atan 0,5)."""
    assert S.fs_tombamento(1855.75, 832.)['FS'] == pytest.approx(2.23, rel=LIVRO)
    r = S.fs_deslizamento(V=655.5, Eh=272., phi=math.degrees(math.atan(.5)), B=5., k1=1.)
    assert r['FS'] == pytest.approx(1.20, rel=LIVRO)


def test_fs_tombamento_subpressao_forma_conservadora():
    """[C] M_estab = 200, M_tomb = 100, M_sub = 20: somada ao tombador 200/120 = 1,6667;
    subtraída do estabilizante 180/100 = 1,8 → vale a menor, 1,6667 (D-31)."""
    r = S.fs_tombamento(200., 100., 20.)
    assert r['FS'] == pytest.approx(200 / 120, rel=1e-12)
    assert r['FS_somado'] == pytest.approx(200 / 120) and r['FS_subtraido'] == pytest.approx(1.8)


def test_fs_deslizamento_subpressao_e_v_negativo():
    """[C] (V − U)·tg φ: (100 − 30)·tg 30° / 10 = 4,0415; V − U < 0 → atrito 0."""
    r = S.fs_deslizamento(V=100., Eh=10., phi=30., B=2., k1=1., U=30.)
    assert r['FS'] == pytest.approx(70 * math.tan(math.radians(30)) / 10, rel=1e-12)
    assert S.fs_deslizamento(V=10., Eh=10., phi=30., B=2., U=30.)['R_atrito'] == 0.


# ----------------------------------------------------------------------------- trecho: Das 8.1
def test_das_8_1_trecho_completo():
    """[Das1] trecho com o fuste do livro (face livre inclinada, ver test_estabilidade_forcas):
    FS tombamento 2,98; deslizamento 2,73 com solo de fundação φ'2 = 20°, c'2 = 40 (coesão
    ligada), γ = 19, D = h_frente = 1,5 m, passivo integral (fs_passivo = 1, como no livro)."""
    seg = _trecho(section=dict(wall_height=6.7, t_top=.7, t_base=.7, tapered=False,
                               base_height=.7, B=4., a=.7),
                  soil=dict(h_soil=6.7, gamma=18., phi=30., c=0., delta=20., beta=10., q=0.,
                            h_front=1.5, passive=True),
                  materials=dict(concrete_weight=23.58))
    f = [x for x in S.forcas_verticais(seg) if x['grupo'] != 'concreto_fuste']
    for nome, pts in (('livro 1', [(.9, .7), (1.4, .7), (1.4, 6.7), (.9, 6.7)]),
                      ('livro 2', [(.7, .7), (.9, .7), (.9, 6.7)])):
        p = S.peso_poligono(pts, 23.58)
        f.append(dict(nome=nome, grupo='concreto_fuste', V=p['V'], x=p['x'], y=p['y'],
                      M=p['V'] * p['x'], uso=S.USO_SEMPRE, estabilizante=True, origem='Das 8.1'))
    r = S.verificar_tombamento_deslizamento(seg, forcas=f, phi_base=20., c_base=40.,
                                            gamma_passivo=19., phi_passivo=20., coesao_base=True,
                                            fs_passivo=1., passivo_dente="das")
    assert r['tombamento']['M_estab'] == pytest.approx(1128.98, rel=LIVRO)
    assert r['tombamento']['M_tomb'] == pytest.approx(379.25, rel=LIVRO)
    assert r['tombamento']['FS'] == pytest.approx(2.98, rel=LIVRO)
    d = r['deslizamento']
    assert d['V'] == pytest.approx(470.45, rel=LIVRO)
    assert d['Pp'] == pytest.approx(215., rel=LIVRO)
    assert d['R_atrito'] + d['R_coesao'] == pytest.approx(218.2, rel=LIVRO)
    assert d['Eh'] == pytest.approx(158.95, rel=LIVRO)
    assert d['FS'] == pytest.approx(2.73, rel=LIVRO)
    assert r['tombamento']['estado'] == S.ATENDE and d['estado'] == S.ATENDE


def test_metu_p1_trecho_tombamento():
    """[M] trecho completo (face do aterro inclinada como no app): FS ov = 2,23."""
    seg = _trecho(section=dict(wall_height=8., t_top=.5, t_base=1., tapered=True,
                               base_height=1., B=5., a=1.),
                  soil=dict(h_soil=8., gamma=18., phi=30., c=0., delta=20., beta=0., q=30.,
                            h_front=2.),
                  materials=dict(concrete_weight=24.))
    r = S.verificar_tombamento_deslizamento(seg, phi_base=math.degrees(math.atan(.5)), k1=1.)
    assert r['tombamento']['FS'] == pytest.approx(2.23, rel=LIVRO)
    assert r['deslizamento']['FS'] == pytest.approx(1.20, rel=LIVRO)
    assert r['deslizamento']['estado'] == S.NAO_ATENDE


# ----------------------------------------------------------------------------- trecho: manual
def test_t1_example_manual():
    """[C] T1: FS_tomb = 111,525/42 = 2,655357; FS_desl = 101,4·tg(⅔·30°)/37 = 0,997475."""
    seg = P.validate(P.example())['segments'][0]
    r = S.verificar_tombamento_deslizamento(seg)
    assert r['tombamento']['FS'] == pytest.approx(2.655357, rel=REL)
    assert r['deslizamento']['FS'] == pytest.approx(0.997475, rel=REL)
    assert r['tombamento']['estado'] == S.ATENDE
    assert r['deslizamento']['estado'] == S.NAO_ATENDE
    assert r['estado'] == S.NAO_ATENDE
    # as mesmas frações do oráculo [C], escritas à mão (antes comparadas com o módulo provisório)
    assert r['tombamento']['FS'] == pytest.approx(111.525 / 42., rel=1e-12)
    assert r['deslizamento']['FS'] == pytest.approx(101.4 * math.tan(math.radians(20.)) / 37., rel=1e-12)
    assert r['tombamento']['limite'] == 2.0 and r['deslizamento']['limite'] == 1.5
    assert r['subpressao']['U'] == 0. and r['deslizamento']['Pp'] == 0.
    assert any('2,66' in linha for linha in r['tombamento']['memoria'])
    assert [c['verificacao'] for c in r['checks']] == ['FS tombamento', 'FS deslizamento']


def test_na_no_topo_com_subpressao():
    """[C] T1 sem dreno (NA = h_solo = 3, D-13), γsat = 20, γw = 10:
    V = 15 + 13,5 + 1,5·2,7·20 = 109,5; M_estab = 15 + 5,4 + 81·1,25 = 121,65.
    Empuxo: γ' = 10, Ka = 1/3: solo (1/3)(10·3 + ½·10·9) = 25 (10 a 1,5 m + 15 a 1,0 m →
    M = 30); água ½·10·9 = 45 a 1,0 m (M = 45) → ΣEh = 70, M_tomb = 75.
    Subpressão linear de u_B = 10·3 = 30 (x = 2) a 0 (x = 0): U = 30 em x = 4/3 → M_U = 40.
    FS_tomb = min(121,65/(75 + 40), (121,65 − 40)/75) = min(1,057826; 1,088667) = 1,057826.
    FS_desl = (109,5 − 30)·tg 20°/70 = 0,413366."""
    seg = _trecho(soil=dict(gamma_sat=20.), drainage=dict(back_drain=dict(enabled=False)))
    r = S.verificar_tombamento_deslizamento(seg)
    sp = r['subpressao']
    assert (sp['U'], sp['x_ap']) == pytest.approx((30., 4 / 3), rel=REL)
    t = r['tombamento']
    assert (t['M_estab'], t['M_tomb'], t['M_sub']) == pytest.approx((121.65, 75., 40.), rel=REL)
    assert t['FS'] == pytest.approx(1.057826, rel=REL)
    d = r['deslizamento']
    assert (d['V'], d['U'], d['Eh']) == pytest.approx((109.5, 30., 70.), rel=REL)
    assert d['FS'] == pytest.approx(0.413366, rel=REL)


def test_passivo_ligado():
    """[C] T1 com passivo, h_frente = 1,0 m, γ = 18, φ' = 30° (aterro, até o 4.4c): Kp = 3;
    Pp = ½·18·1,0²·3 = 27 kN/m; reduzido por fs_passivo = 2 (padrão, D-31): 13,5.
    FS_desl = (101,4·tg 20° + 13,5)/37 = 1,362340. O passivo não entra no tombamento."""
    r = S.verificar_tombamento_deslizamento(_trecho(soil=dict(passive=True, h_front=1.)))
    d = r['deslizamento']
    assert d['Pp_total'] == pytest.approx(27., rel=REL)
    assert d['Pp'] == pytest.approx(13.5, rel=REL)
    assert d['D_passivo'] == pytest.approx(1.0, rel=REL)
    assert d['FS'] == pytest.approx(1.362340, rel=REL)
    assert r['tombamento']['FS'] == pytest.approx(2.655357, rel=REL)


def test_passivo_desligado_ignora_h_frente():
    r = S.verificar_tombamento_deslizamento(_trecho(soil=dict(passive=False, h_front=1.)))
    assert r['deslizamento']['Pp'] == 0.
    assert r['deslizamento']['FS'] == pytest.approx(0.997475, rel=REL)


DENTE = dict(key=dict(enabled=True, width=.3, height=.3, position=.3))


def test_empuxo_prolongado_ate_o_fundo_do_dente():
    """[C] T1 (Rankine, β = 0, Ka = 1/3, γ = 18, q = 10) com o plano x = B prolongado 0,30 m
    abaixo da face inferior da base: H = 3,30, pé em y = −0,30.
    E_q = (1/3)·10·3,3 = 11,0 no meio do plano, y = 3,0 − 1,65 = 1,35;
    E_γ = (1/3)·½·18·3,3² = 32,67 a H/3 do pé, y = −0,30 + 1,10 = 0,80;
    E = 43,67 kN/m; M_tomb = 11·1,35 + 32,67·0,80 = 40,986 kN·m/m (< 42 do plano até y = 0:
    o trecho abaixo da aresta da ponta alivia o momento — por isso o tombamento não o usa)."""
    seg = _trecho(section=DENTE)
    r = E.empuxo_trecho(seg, prolongamento=.3)
    assert r['H'] == pytest.approx(3.3, rel=REL) and r['plano']['y_pe'] == pytest.approx(-.3)
    assert r['E'] == pytest.approx(43.67, rel=REL)
    assert r['M_tomb'] == pytest.approx(40.986, rel=REL)
    # sem prolongamento: o 4.1 não muda (37 kN/m, M = 42)
    r0 = E.empuxo_trecho(seg)
    assert (r0['E'], r0['M_tomb']) == pytest.approx((37., 42.), rel=REL)


def test_empuxo_prolongado_com_na():
    """[C] sem dreno (NA = h_solo → plano todo saturado, H = 3,3), γsat = 20, γ' = 10:
    solo (1/3)·(10·3,3 + ½·10·3,3²) = (33 + 54,45)/3 = 29,15; água ½·10·3,3² = 54,45.
    Com dreno e NA = 1,0 m (acima da face inferior da base) → 1,3 m acima do pé do plano;
    z_w = 2,0: σ'v = 10 → 46 (z = 2) → 59 (z = 3,3); E = (1/3)·[(10 + 46)/2·2 +
    (46 + 59)/2·1,3] = 41,416667; água ½·10·1,3² = 8,45."""
    r = E.empuxo_trecho(_trecho(section=DENTE, soil=dict(gamma_sat=20.),
                                drainage=dict(back_drain=dict(enabled=False))), prolongamento=.3)
    assert (r['E'], r['agua']['U']) == pytest.approx((29.15, 54.45), rel=REL)
    r = E.empuxo_trecho(_trecho(section=DENTE, soil=dict(gamma_sat=20., water_level=1.)),
                        prolongamento=.3)
    assert (r['E'], r['agua']['U']) == pytest.approx((41.416667, 8.45), rel=REL)


def test_empuxo_prolongado_camadas_ultima_camada_desce():
    """[C] camadas 1,0 (γ 16, φ 30°) sobre 2,0 (γ 19, φ 30°), q = 10, prolongamento 0,3: a 2ª
    camada vai até o pé (z = 3,3). σ'v: 10 → 26 (z = 1) → 26 + 19·2,3 = 69,7 (z = 3,3);
    E = (1/3)·[(10 + 26)/2·1 + (26 + 69,7)/2·2,3] = (18 + 110,055)/3 = 42,685."""
    cam = [dict(thickness=1., gamma=16., phi=30.), dict(thickness=2., gamma=19., phi=30.)]
    r = E.empuxo_trecho(_trecho(section=DENTE, soil=dict(layers=cam)), prolongamento=.3)
    assert r['E'] == pytest.approx(42.685, rel=REL)


def test_dente_com_passivo_padrao_metu():
    """[C] dente 0,30 × 0,30 em x = 0,30 (peso 2,25 kN/m em x = 0,45), passivo ligado,
    h_frente = 1,0, γ = 18, φ' = 30° (Kp = 3). Padrão 'abaixo_da_base' (METU CE366 P1:
    tensão vertical "a partir do topo da base" — mudança de HIPÓTESE do 4.9, D-38; antes a
    sobrecarga era γ·h_frente = 18 e Pp = 18,63): sobrecarga = solo acima do topo da base,
    h_s = máx(h_frente − h, 0) = 1,0 − 0,3 = 0,7 → q = 18·0,7 = 12,6 kPa;
    Pp = Kp·(q·h_d + ½·γ·h_d²) = 3·(12,6·0,3 + ½·18·0,09) = 3·(3,78 + 0,81) = 13,77
    → ÷ 2 = 6,885. Ativo prolongado: ΣEh = 43,67 (teste acima). V = 101,4 + 2,25 = 103,65.
    FS_desl = (103,65·tg 20° + 6,885)/43,67 = (37,725515 + 6,885)/43,67 = 1,021537.
    FS_tomb = (111,525 + 2,25·0,45)/42 = 2,679464 (plano até y = 0)."""
    r = S.verificar_tombamento_deslizamento(_trecho(section=DENTE,
                                                    soil=dict(passive=True, h_front=1.)))
    d = r['deslizamento']
    assert d['D_passivo'] == pytest.approx(.3, rel=REL)
    assert d['Pp_total'] == pytest.approx(13.77, rel=REL)
    assert d['Eh'] == pytest.approx(43.67, rel=REL)
    assert d['FS'] == pytest.approx(1.021537, rel=REL)
    assert r['tombamento']['M_tomb'] == pytest.approx(42., rel=REL)
    assert r['tombamento']['FS'] == pytest.approx(2.679464, rel=REL)
    assert any('fundo do dente' in m for m in d['memoria'])


def test_dente_passivo_sem_sobrecarga():
    """[C] opção 'abaixo_da_base_sem_sobrecarga': Pp = 3·½·18·0,09 = 2,43 → 1,215;
    FS_desl = (103,65·tg 20° + 1,215)/43,67 = 0,891699."""
    r = S.verificar_tombamento_deslizamento(
        _trecho(section=DENTE, soil=dict(passive=True, h_front=1.)),
        passivo_dente='abaixo_da_base_sem_sobrecarga')
    assert r['deslizamento']['Pp_total'] == pytest.approx(2.43, rel=REL)
    assert r['deslizamento']['FS'] == pytest.approx(0.891699, rel=REL)


def test_dente_passivo_forma_de_das():
    """[C] opção 'das' (Das, cap. 8, "base shear key"): D1 = h_frente + h_d = 1,3 m;
    Pp = ½·18·1,3²·3 = 45,63 → 22,815; FS_desl = (103,65·tg 20° + 22,815)/43,67 = 1,386318."""
    r = S.verificar_tombamento_deslizamento(
        _trecho(section=DENTE, soil=dict(passive=True, h_front=1.)), passivo_dente='das')
    d = r['deslizamento']
    assert d['D_passivo'] == pytest.approx(1.3, rel=REL)
    assert d['Pp_total'] == pytest.approx(45.63, rel=REL)
    assert d['FS'] == pytest.approx(1.386318, rel=REL)


def test_dente_sem_passivo_so_peso():
    """[C] passivo desligado: o dente não acrescenta resistência (D-31), só o peso; o ativo é
    prolongado: FS_desl = 103,65·tg 20°/43,67 = 0,863877."""
    r = S.verificar_tombamento_deslizamento(_trecho(section=DENTE))
    assert r['deslizamento']['Pp'] == 0.
    assert r['deslizamento']['FS'] == pytest.approx(0.863877, rel=REL)


def test_passivo_dente_invalido():
    with pytest.raises(ValueError):
        S.verificar_tombamento_deslizamento(_trecho(), passivo_dente='outro')


def test_forcas_desfavoraveis_nao_entram():
    """[C] sobrecarga (USO_DESFAVORAVEL) fora de ΣV e de M_estab: q = 0 ou 10 dá o mesmo ΣV."""
    r = S.verificar_tombamento_deslizamento(_trecho())
    assert r['deslizamento']['V'] == pytest.approx(101.4, rel=REL)


