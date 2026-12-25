"""PRE.23: o painel π pré-moldado em concreto armado. O oráculo é a conta à mão de um painel de 2,50 × 0,40 m com capa de 5 cm e vão de
8 m, passo a passo em cada teste, sem usar as funções do programa."""
import math
from dataclasses import replace

import pytest

from estructo.geometria import secao_pi as gp
from estructo.geometria.secao_pi import SecaoPi
from estructo.lajes import painel_pi as pp

SECAO = SecaoPi(largura=2.50, altura=0.40, mesa=0.05, entre=1.25, b_baixo=0.12, b_cima=0.16)
DADOS = pp.DadosPainel(SECAO, comprimento=8.10, vao=8.0, apoio=0.10, capa=0.05, fck=40.0, fck_capa=30.0, fck_saque=20.0,
                       fck_levantamento=28.0, cobrimento=0.02, g=1.5, q=3.0)
# metade do painel: 2,50 × 0,05/2 + 0,14 × 0,35 = 0,1115 m²
PESO, CAPA, RESTO = 25 * 0.1115, 25 * 0.05 * 1.25, 4.5 * 1.25          # kN/m em cada nervura


@pytest.fixture(scope="module")
def armado():
    return pp.dimensionar(DADOS)


# --- seção ------------------------------------------------------------------------------------------
def test_a_secao_sai_do_contorno_e_volta():
    assert gp.ler(SECAO.contorno) == SECAO
    assert SECAO.area == pytest.approx(2 * 0.1115)
    assert SECAO.balanco == pytest.approx((2.5 - 1.25 - 0.16) / 2)
    deslocada = [(x + 3.0, y - 1.0) for x, y in SECAO.contorno]
    assert gp.ler(deslocada) == SECAO


def test_a_misula_e_o_chanfro_nao_engrossam_a_nervura():
    """Mísulas de 3 cm entre a nervura e a mesa e chanfros de 1 cm no pé: a nervura lida segue de 12 a 16 cm."""
    def nervura(e):
        return [(e - 0.11, 0.35), (e - 0.0783, 0.32), (e - 0.0606, 0.01), (e - 0.05, 0.0),
                (e + 0.05, 0.0), (e + 0.0606, 0.01), (e + 0.0783, 0.32), (e + 0.11, 0.35)]
    lida = gp.ler([(0, 0.40), (0, 0.35), *nervura(0.625), *nervura(1.875), (2.5, 0.35), (2.5, 0.40)])
    assert lida.b_baixo == pytest.approx(0.12, abs=1e-3) and lida.b_cima == pytest.approx(0.16, abs=1e-3)
    assert lida.mesa == pytest.approx(0.05) and lida.entre == pytest.approx(1.25)


@pytest.mark.parametrize("contorno", [
    [(0, 0), (1.2, 0), (1.2, 0.2), (0, 0.2)],                                                            # alveolar ou maciça
    [(0, 0.4), (0, 0.35), (0.5, 0.35), (0.5, 0), (0.7, 0), (0.7, 0.35), (1.2, 0.35), (1.2, 0.4)],            # T
    [(0, 0.4), (0, 0.35), (0.3, 0.35), (0.3, 0), (0.4, 0), (0.4, 0.35), (1.6, 0.35), (1.6, 0), (1.8, 0), (1.8, 0.35), (2.1, 0.35),
     (2.1, 0.4)],                                                                                        # nervuras diferentes
])
def test_o_que_nao_e_duplo_t_e_recusado(contorno):
    assert not gp.e_pi(contorno)
    with pytest.raises(gp.SecaoNaoCoberta):
        gp.ler(contorno)


# --- esforços ---------------------------------------------------------------------------------------
def test_diagrama_com_uniforme_e_concentrada():
    """q = 10 kN/m e P = 20 kN a 2 m do apoio, vão 8 m: RA = 40 + 20·6/8 = 55; M(2) = 55·2 − 10·2 = 90; RB = 45."""
    xs, ms, vs = pp.diagrama(10.0, [(2.0, 20.0)], 8.0, 0.05)
    assert vs[0] == pytest.approx(55.0) and vs[-1] == pytest.approx(-45.0)
    em_2 = [(m, v) for x, m, v in zip(xs, ms, vs) if abs(x - 2.05) < 1e-9]
    assert em_2 == [(pytest.approx(90.0), pytest.approx(35.0)), (pytest.approx(90.0), pytest.approx(15.0))]
    assert max(ms) == pytest.approx(45.0 ** 2 / 20.0, rel=2e-3)              # cortante nula a 4,5 m do outro apoio
    assert ms[-1] == pytest.approx(0.0, abs=1e-9)


def test_a_concentrada_vai_as_nervuras_pela_alavanca():
    """Eixos a 0,625 e 1,875 m. No meio, metade a cada; a 0,9375 m, 3/4 e 1/4; na borda, 1,5 e a que alivia fica de fora."""
    def partes(y):
        d = replace(DADOS, forcas=(pp.Forca(4.0, y, 10.0, 0.0),))
        return [sum(f for _s, f in pp.na_nervura(d, k, 1.0, 1.0)) for k in (0, 1)]
    assert partes(1.25) == pytest.approx([5.0, 5.0])
    assert partes(0.9375) == pytest.approx([7.5, 2.5])
    assert partes(0.0) == pytest.approx([15.0, 0.0])
    assert partes(2.5) == pytest.approx([0.0, 15.0])


# --- painel de 8 m ----------------------------------------------------------------------------------
def test_flexao_no_uso_final(armado):
    """Md = 1,4·(2,7875 + 1,5625 + 5,625)·8²/8 = 111,7 kN·m por nervura. Com 2 ø20 em baixo (d = 45 − 2 − 0,5 − 1 = 41,5 cm) e 2 ø6,3 em
    cima (7,815 cm), aço limitado a 10 ‰ no de baixo, e a capa C30 mandando no concreto."""
    assert armado.msd == pytest.approx(1.4 * (PESO + CAPA + RESTO) * 8.0, rel=1e-6) == pytest.approx(111.72, abs=0.01)
    assert (armado.baixo.n, armado.baixo.phi, armado.cima.n, armado.cima.phi) == (2, 20.0, 2, 6.3)
    a1, a2, d1, d2 = 2 * math.pi * 1.0 ** 2, 2 * math.pi * 0.315 ** 2, 41.5, 5.0 + 2.0 + 0.5 + 0.315
    fcd, fyd, bf = 0.85 * 3.0 / 1.4, 50 / 1.15, 125.0                          # kN/cm²; mesa colaborante = a largura toda
    x = 2.0
    for _ in range(60):                                                       # ponto fixo na linha neutra
        s2 = min(fyd, 21000 * 0.010 * (d2 - x) / (d1 - x))
        x = (a1 * fyd + a2 * s2) / (0.8 * bf * fcd)
    mrd = a1 * fyd * (d1 - 0.4 * x) + a2 * s2 * (d2 - 0.4 * x)
    assert armado.mrd == pytest.approx(mrd / 100, rel=1e-3)


def test_nem_uma_bitola_menor_bastaria():
    """2 ø16 (4,02 cm²) dão no máximo 4,02·43,48·0,415 = 72,5 kN·m; 4 ø12,5 (4,91 cm²), 88,6 kN·m: menos que 111,7."""
    assert 4 * math.pi * 0.625 ** 2 * 43.48 * 0.415 < 111.7


def test_saque_pelas_quatro_alcas(armado):
    """Alças a 0,2·8,10 = 1,62 m: em cima, 1,5·1,3·2,7875·1,62²/2; no meio, 1,5·1,3·2,7875·(8,1²/8 − 8,1·1,62/2)."""
    q = 1.5 * 1.3 * PESO
    saque = armado.etapas[0]
    assert saque.msd == pytest.approx((q * 1.62 ** 2 / 2, q * (8.1 ** 2 / 8 - 8.1 * 1.62 / 2)), rel=1e-6)
    assert saque.mrd[0] >= saque.msd[0] and saque.mrd[1] >= saque.msd[1]
    # o painel todo pesa 45,2 kN; em quatro alças, só duas contam, com o coeficiente 1,5
    assert armado.alca_kn == pytest.approx(1.5 * 2 * PESO * 8.1 / 2)


def test_montagem_sem_escora(armado):
    """1,2·(2,7875 + 1,5625 + 2,0·1,25)·8²/8 = 65,8 kN·m, na peça sozinha."""
    montagem = armado.etapas[-1]
    assert montagem.msd[1] == pytest.approx(1.2 * (PESO + CAPA + 2.5) * 8.0, rel=1e-6)
    assert montagem.vsd == pytest.approx(1.2 * (PESO + CAPA + 2.5) * 4.0, rel=1e-6)
    # 2 ø20 na peça de 40 cm (d = 36,5): perto de 6,283·43,48·(36,5 − 0,6) = 98 kN·m
    assert montagem.mrd[1] == pytest.approx(98.0, rel=0.02)


def test_junta_com_a_capa(armado):
    """A compressão da capa equilibra MSd: x sai de 0,8·x·1,25·fc·(0,415 − 0,4·x) = 111,72; τ = Fmd/(4,05·1,25), bem menor que
    0,3·fctd = 0,3·0,7·0,3·30^(2/3)/1,4: a junta rugosa dispensa armadura."""
    fc = 0.85 * 30000 / 1.4
    k = 111.72 / (1.25 * fc)
    y = 0.415 - math.sqrt(0.415 ** 2 - 2 * k)
    tau = 1.25 * y * fc / (4.0 * 1.25) / 1000
    assert armado.ligacao.tau_sd == pytest.approx(tau, rel=0.02)              # 4,05 m se o momento nulo contasse a ponta da peça
    assert tau < 0.3 * 0.7 * 0.3 * 30 ** (2 / 3) / 1.4 and armado.ligacao.taxa == 0.0 and not armado.estribo_na_capa


def test_estribos_minimos(armado):
    """VSd = 1,4·9,975·4 = 55,9 kN < Vc na alma de 12 cm com o concreto da capa: 0,6·1,448·0,12·0,415·10³ = 43,3: pede 9 kN de
    estribo, abaixo do mínimo 0,2·fctm(40)/500·12 cm = 1,68 cm²/m."""
    fctm = 0.3 * 40 ** (2 / 3)
    minimo = 0.2 * fctm / 500 * 12 * 100
    fctd = 0.7 * 0.3 * 30 ** (2 / 3) / 1.4
    pede = (55.86 - 0.6 * fctd * 0.12 * 0.415 * 1e3) / (0.9 * 41.5 * 43.48) * 100
    assert pede < minimo
    for f in armado.faixas:
        assert f.asw == pytest.approx(minimo, rel=1e-3)
        assert 2 * math.pi * 0.25 ** 2 * 100 / f.espacamento_cm >= minimo and f.espacamento_cm <= 0.6 * 36.5


def test_flecha_da_peca_sozinha(armado):
    """5·q·L⁴/(384·EI), com o EI de Branson (NBR 6118, 17.3.2.1.1): M = 22,3 kN·m passa pouco do momento de fissuração, 17,3 kN·m. O Ic é
    o do T de 1,25 × 0,05 sobre a alma de 0,12 a 0,16; o I2, o da linha neutra dentro da mesa, só com as barras de baixo e de cima."""
    partes = [(1.25 * 0.05, 0.375, 1.25 * 0.05 ** 3 / 12)]
    n = 2000
    for i in range(n):                                                        # a nervura em fatias
        dy = 0.35 / n
        y = (i + 0.5) * dy
        partes.append(((0.12 + 0.04 * y / 0.35) * dy, y, 0.0))
    area = sum(a for a, _y, _i in partes)
    yc = sum(a * y for a, y, _i in partes) / area
    ic = sum(i + a * (y - yc) ** 2 for a, y, i in partes)
    ecs = min(0.8 + 0.2 * 28 / 80, 1.0) * 5600 * math.sqrt(28) * 1000          # kN/m², granito, fck de 28 MPa
    m, mr = PESO * 8 ** 2 / 8, 1.2 * 0.3 * 28 ** (2 / 3) * 1000 * ic / yc
    ae, barras = 210e6 / ecs, [(0.365, 6.2832e-4), (0.02815, 0.6234e-4)]
    # 1,25·x²/2 = αe·Σ As·(d − x)
    b, c = 2 * ae * sum(a for _d, a in barras) / 1.25, 2 * ae * sum(a * d for d, a in barras) / 1.25
    x = (-b + math.sqrt(b * b + 4 * c)) / 2
    assert x < 0.051                                                          # meio milímetro dentro da nervura, sem efeito
    i2 = 1.25 * x ** 3 / 3 + ae * sum(a * (d - x) ** 2 for d, a in barras)
    ie = (mr / m) ** 3 * ic + (1 - (mr / m) ** 3) * i2
    assert armado.flecha.fases[0].flecha == pytest.approx(5 * PESO * 8 ** 4 / 384 / (ecs * ie), rel=5e-3)


def test_mesa_sozinha_e_com_a_capa(armado):
    """Balanço e meio vão de 0,545 m; vão livre de 1,09 m. Capa fresca: 1,2·(25·0,10 + 2,0) = 5,4 kN/m²: balanço 5,4·0,545²/2 = 0,802;
    vão 5,4·1,09²/8 = 0,802. Final: 1,4·(2,5 + 4,5) = 9,8 kN/m² → 1,455 kN·m/m."""
    por_nome = {c.nome: c for c in armado.mesa.conferencias}
    assert por_nome["Mesa sozinha, com a capa fresca"].solicitante == pytest.approx(5.4 * 0.545 ** 2 / 2)
    assert por_nome["Mesa, uso final, em cima"].solicitante == pytest.approx(9.8 * 0.545 ** 2 / 2)
    assert por_nome["Mesa, uso final, embaixo"].solicitante == pytest.approx(9.8 * 1.09 ** 2 / 8)
    # tela no meio dos 5 cm: As ≈ 0,802/(0,95·0,025·52,17) = 0,65 → mínimo 0,15 % = 0,75 cm²/m → Q75
    assert armado.mesa.as_mesa == pytest.approx(0.75) and armado.mesa.tela == "Q75"
    # a costura mínima de 1,5 cm²/m cabe nas duas telas: 2·0,756
    assert armado.mesa.tela_capa == "Q75" and armado.mesa.costura == pytest.approx(1.5)


def test_almofada(armado):
    """9,975·8/2 = 39,9 kN em 7 × 10 cm = 5,7 MPa, até 7."""
    c = next(c for c in armado.conferencias if c.nome == "Almofada de apoio")
    assert c.solicitante == pytest.approx(39.9 / 0.07 / 0.10 / 1000, rel=1e-6) and c.resistente == 7.0


def test_a_parede_na_borda_pesa_na_mesa_e_na_nervura():
    """Parede de 3 kN/m ao longo da borda, em pedaços de 5 cm: no balanço, 1,4·3·0,545 = 2,289 kN·m/m a mais; na nervura de fora,
    1,5·3 kN/m a mais."""
    forcas = tuple(pp.Forca(0.025 + 0.05 * k, 0.0, 0.15) for k in range(160))
    com = pp.dimensionar(replace(DADOS, forcas=forcas, apoio=0.13))
    em_cima = next(c for c in com.mesa.conferencias if c.nome == "Mesa, uso final, em cima")
    assert em_cima.solicitante == pytest.approx(9.8 * 0.545 ** 2 / 2 + 1.4 * 3 * 0.545, rel=0.05)
    assert em_cima.solicitante >= 9.8 * 0.545 ** 2 / 2 + 1.4 * 3 * 0.545 * 0.999
    assert com.msd == pytest.approx(1.4 * (PESO + CAPA + RESTO + 4.5) * 8.0, rel=1e-3)
    assert com.baixo.area > 6.29 and com.ok
    # com o apoio de 10 cm, a almofada de 7 × 10 cm não leva os 57,9 kN
    ruins = [c.nome for c in pp.dimensionar(replace(DADOS, forcas=forcas)).conferencias if not c.ok]
    assert ruins == ["Almofada de apoio"]


def test_a_carga_no_vao_entre_nervuras_da_o_momento_da_faixa():
    """10 kN no meio do vão livre de 1,09 m, com a laje de 10 cm: faixa de 1,09 + 0,10 = 1,19 m; 1,4·10·1,09/4/1,19 = 3,206 kN·m/m."""
    com = pp._mesa(replace(DADOS, forcas=(pp.Forca(4.0, 1.25, 10.0),)), 56.0, 0.415, 1.25)
    embaixo = next(c for c in com.conferencias if c.nome == "Mesa, uso final, embaixo")
    assert embaixo.solicitante == pytest.approx(9.8 * 1.09 ** 2 / 8 + 1.4 * 10 * 1.09 / 4 / 1.19)


def test_sem_capa_a_mesa_resiste_sozinha():
    r = pp.dimensionar(replace(DADOS, capa=0.0, vao=5.0, comprimento=5.1, g=0.5, q=1.0))
    assert r.ligacao is None and r.mesa.tela_capa == "" and r.ok
    assert r.msd == pytest.approx(1.4 * (PESO + 1.5 * 1.25) * 25 / 8)


def test_vao_grande_diz_o_que_falta():
    with pytest.raises(pp.PainelNaoAtende, match="aumente a altura"):
        pp.dimensionar(replace(DADOS, vao=20.0, comprimento=20.1))
    r = pp.dimensionar(replace(DADOS, vao=12.0, comprimento=12.1))
    assert not r.ok and r.pior.nome.startswith("Flecha")
