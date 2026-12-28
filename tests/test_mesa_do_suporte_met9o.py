"""MET.9o: a mesa ou a parede de quem recebe a chapa do suporte da terça (D-3328). Oráculos: contas à mão nas docstrings e, contra a segurança, o colapso
da mesma peça com a casca elastoplástica do `mef` (MET.11), que tem os oráculos dela."""
import math

import pytest

from estructo.aco import mesa_do_suporte as ms
from estructo.aco import suporte_terca as st
from estructo.aco import suportes_do_edificio as sd
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from estructo.mef import modelo as mo
from estructo.mef import nao_linear as nl
from estructo.mef import plasticidade as pl
from estructo.modelo import barras_metalicas as bm
from tests.test_nos_e_barras_met20g import _b, _vazio
from tests.test_suporte_no_edificio_met9l import _nos
from tests.test_terca_continua_edificio_met9g import UE

U75 = ms.Apoio(0.075, 0.003, 0.003, (-0.036,), 250.0)
W15 = ms.Apoio(0.100, 0.0052, 0.0043, (0.0,), 345.0)
TUBO = ms.Apoio(0.100, 0.003, 0.003, (-0.0485, 0.0485), 250.0)


def test_chapa_sozinha_no_banzo_em_u():
    """U 200 × 75 × 3,00 e chapa de 75 com 6,3 + 2·5 = 16,3 mm no sentido da viga. mp = 250·3²/4 = 562,5 N; faixa 2·562,5·(75 − 15) = 67.500 N·mm;
    alma 3·250·(16,3 + 15)²/4 = 183.692; Mrd = 251.192/1,1 = 0,22836 kN·m. Nrd = 750·31,3/1,1 = 21,34 kN. Na ponta da viga, metade."""
    m, n = ms.resistencias(U75, 0.075, 0.0163)
    assert (m, n) == pytest.approx((0.22836, 21.341), rel=1e-4)
    assert ms.resistencias(U75, 0.075, 0.0163, na_ponta=True) == pytest.approx((m / 2, n / 2))


def test_duas_nervuras_no_banzo_em_u():
    """Nervuras de 60 a ±24,35: até a alma, 11,65 e 60,35 mm. 562,5·(1800/11,65 + 60 + 1800/60,35 + 60) = 171.189 N·mm a mais: 0,15563 kN·m."""
    com, sem = (ms.resistencias(U75, 0.075, 0.0163, *v)[0] for v in (((-0.02435, 0.02435), 0.060), ()))
    assert com - sem == pytest.approx(0.15563, rel=1e-4)


def test_nervura_no_plano_da_alma():
    """W 200 × 15,0: a alma recebe 16,3 + 26 + 60 = 102,3 mm: 4,3·345·102,3²/4 = 3.881.339 N·mm, mais 2·2332,2·(100 − 26) = 345.166: 3,8423 kN·m."""
    assert ms.resistencias(W15, 0.100, 0.0163, (0.0,), 0.060)[0] == pytest.approx(3.8423, rel=1e-3)


def test_chapa_que_nao_chega_as_paredes():
    """Tubo de 150 × 3,00 e chapa de 100: até o eixo de cada parede, 23,5 mm. Nrd = 2·2·562,5·(16,3 + 47)/23,5/1,1 = 5,510 kN; M só da faixa, 0,10227."""
    a = ms.Apoio(0.150, 0.003, 0.003, (-0.0735, 0.0735), 250.0)
    assert ms.resistencias(a, 0.100, 0.0163) == pytest.approx((0.10227, 5.510), rel=1e-3)


def test_a_face_de_cada_perfil():
    u = ms.do_perfil("U 200 × 75 × 3,00", 0.0, 250.0)
    assert (u.largura, u.espessura, u.alma) == (0.075, 0.003, 0.003)
    assert u.almas == pytest.approx((-0.036,))
    deitado = ms.do_perfil("U 200 × 75 × 3,00", -math.pi / 2, 250.0)
    assert ms.do_perfil("U 200 × 75 × 3,00", math.pi / 2, 250.0) is None                 # a alma fica embaixo
    assert deitado.largura == 0.2 and deitado.almas == pytest.approx((-0.0985, 0.0985))
    assert ms.do_perfil("W 200 × 15,0", 0.0, 345.0).almas == (0.0,)
    assert ms.do_perfil("W 200 × 15,0", 0.5, 345.0) is None


def test_entra_na_verificacao_do_suporte():
    """t = 0,5 kN a 210 mm da solda e p = 0: 0,105 kN·m contra 0,22836. Com p = 2 kN no meio da mesa, a 36 mm da alma do U, e a terça sem poder segurar a
    chapa, mais 0,072 kN·m no plano dela, contra 0,106824 (D-3777)."""
    ponta = st.Ponta((secao("Ue 200 × 75 × 25 × 2,65"),), 0.0127, "ASTM A307", 2, 0.08)
    s = st.Suporte(aco("ASTM A36"), 0.0063, 0.075, 0.18)
    v = st.verificar(s, (ponta,), [[0.0]], [[0.5]], [[0.0]], ["C1"], mesa=0.075, faces=(U75,))
    assert v[st.FACE].aproveitamento == pytest.approx(0.105 / 0.22836, rel=1e-3)
    com_p = st.verificar(s, (ponta,), [[2.0]], [[0.5]], [[0.0]], ["C1"], mesa=0.075, faces=(U75,))[st.FACE]
    assert com_p.aproveitamento == pytest.approx((0.105 + 2.0 * 0.004475) / 0.22836 + 2.0 / 21.341 + 0.072 / 0.106824, rel=1e-3)
    assert st.FACE not in st.verificar(s, (ponta,), [[0.0]], [[0.5]], [[0.0]], ["C1"], mesa=0.075)


def _colapso(a: ms.Apoio, h: float, larg: float, nervuras, comp: float, m_kNm: float, p_kN: float, malha: float = 0.0125,
             ponta: float | None = None, no_plano: float = 0.0, outra: float | None = None, passo: float = 0.0) -> float:
    """O fator de (M, P) e do momento `no_plano` da chapa (kN·m) no colapso, com 5 % de deformação plástica: 50 cm de perfil presos nas pontas, a chapa e as nervuras rígidas, e o alto da
    chapa sem andar de lado nem girar no plano dela, como na terça; com `no_plano`, solto. `ponta`: da chapa à ponta livre do perfil, para o lado da nervura;
    `outra`: da chapa a uma segunda, igual e com os mesmos esforços (MET.9x); `passo`: a chapa se repete a cada tantos metros, com os mesmos esforços, e o perfil
    vai de um meio do vão ao outro. Ali o momento `no_plano` sai pelo pé da alma ou, no tubo, pelo fluxo de cisalhamento da torção (MET.9z)."""
    trecho, alto, et = passo or 0.5, 0.10, 200.0
    na_ponta = (False, True, False, True, False, True) if passo else mo.ENGASTE           # no meio do vão, só o que a simetria pede
    duro = mo.aco()
    duro.nome = "Rígido"
    m = mo.Modelo(tipo=mo.ESPACIAL, materiais=[mo.aco(), duro], secoes=[], casos=[mo.Caso("Q")], malha=mo.Malha(malha),
                  espessuras=[mo.Espessura("mesa", "Aço", a.espessura), mo.Espessura("alma", "Aço", a.alma), mo.Espessura("chapa", "Rígido", 0.012)])
    bordas = (a.almas[0], -a.almas[0]) if a.almas[0] else (-a.largura / 2, a.largura / 2)
    larg = min(larg, bordas[1] - bordas[0])
    xs = sorted({round(x, 5) for x in (*bordas, -larg / 2, larg / 2, *nervuras, *a.almas)})
    fim = trecho / 2 if ponta is None else ponta
    ys = sorted({-trecho / 2, 0.0, comp, fim, *([outra] if outra else [])})
    chapas = [0.0, *([outra] if outra else [])]
    for y0, y1 in zip(ys, ys[1:]):
        for x0, x1 in zip(xs, xs[1:]):
            for z in (0.0, -h):
                m.nova_area([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], "mesa")
        for x in a.almas:
            m.nova_area([(x, y0, -h), (x, y1, -h), (x, y1, 0), (x, y0, 0)], "alma")
    na_chapa = [x for x in xs if abs(x) <= larg / 2 + 1e-6]
    for x0, x1 in zip(na_chapa, na_chapa[1:]):
        for y in chapas:
            m.nova_area([(x0, y, 0), (x1, y, 0), (x1, y, alto), (x0, y, alto)], "chapa")
    for x in nervuras:
        m.nova_area([(x, 0, 0), (x, comp, 0), (x, comp, alto), (x, 0, alto)], "chapa")

    def presa(p, q, gl):
        m.vinculos_linha.append(mo.VinculoLinha(m.ponto_em(p), m.ponto_em(q), gl))
    for y in (-trecho / 2, *([fim] if ponta is None else [])):
        for x0, x1 in zip(xs, xs[1:]):
            for z in (0.0, -h):
                presa((x0, y, z), (x1, y, z), na_ponta)
        for x in a.almas:
            presa((x, y, -h), (x, y, 0), na_ponta)
    if passo and len(a.almas) == 1:
        for y0, y1 in zip(ys, ys[1:]):
            presa((a.almas[0], y0, -h), (a.almas[0], y1, -h), mo.ENGASTE)
    elif passo:
        largo = a.almas[1] - a.almas[0]
        fluxo = no_plano / (2 * largo * h) / passo                                       # Bredt, por metro de tubo
        for x, z in ((x, z) for x in a.almas for z in (0.0, -h)):
            forca = (math.copysign(fluxo * largo / 2, -z - h / 2), 0.0, math.copysign(fluxo * h / 2, x))
            for y0, y1 in zip(ys, ys[1:]):
                m.cargas_linha.append(mo.CargaLinha("Q", m.ponto_em((x, y0, z)), m.ponto_em((x, y1, z)), forca, forca))
        for x, gl in zip(a.almas, ((True, False, True, False, False, False), (False, False, True, False, False, False))):
            next(q for q in m.pontos if q.id == m.ponto_em((x, ys[0], -h))).vinculo = gl      # as forças já se equilibram
    def q(x):
        return 0.0, m_kNm / alto / larg, -p_kN / larg - 12 * no_plano / larg ** 3 * x
    for x0, x1 in zip(na_chapa, na_chapa[1:]):
        for y in chapas:
            p0, p1 = (x0, y, alto), (x1, y, alto)
            if not no_plano:
                presa(p0, p1, (True, False, False, False, True, True))
            m.cargas_linha.append(mo.CargaLinha("Q", m.ponto_em(p0), m.ponto_em(p1), q(x0), q(x1)))
    return nl.calcular(m, "Q", {"Aço": pl.AcoPlastico(a.fy, et)}, ate=4.0, limite=0.05, precisao=0.005).fator


@pytest.mark.parametrize(("apoio", "h", "larg", "nervuras", "comp"), [
    pytest.param(U75, 0.197, 0.075, (), 0.0, marks=pytest.mark.lento),
    (U75, 0.197, 0.075, (-0.0235, 0.0235), 0.120),
    (W15, 0.195, 0.100, (), 0.0),
    pytest.param(W15, 0.195, 0.100, (-0.036, 0.036), 0.120, marks=pytest.mark.lento),
    pytest.param(TUBO, 0.097, 0.100, (0.0,), 0.150, marks=pytest.mark.lento),
    (ms.Apoio(0.150, 0.003, 0.003, (-0.0735, 0.0735), 250.0), 0.147, 0.100, (-0.036, 0.036), 0.060)],
    ids=["U", "U com duas", "I", "I com duas", "tubo com uma", "tubo largo com duas"])
def test_a_conta_fica_abaixo_do_colapso(apoio, h, larg, nervuras, comp):
    """Só momento, e momento com a terça puxando, na linha média das chapas (frente zero) e sem o γa1."""
    mrd, nrd = (1.1 * v for v in ms.resistencias(apoio, larg, 0.0, nervuras, comp))
    for m, p in ((mrd, 0.0), (0.5 * mrd, -0.5 * nrd)):
        fator = _colapso(apoio, h, larg, nervuras, comp, m, p)
        assert 1.0 < fator < 3.5


W26 = ms.Apoio(0.133, 0.0084, 0.0058, (0.0,), 345.0)


@pytest.mark.parametrize(("apoio", "h", "nervuras", "comp"), [
    (U75, 0.197, (-0.0235, 0.0235), 0.120), pytest.param(U75, 0.197, (), 0.0, marks=pytest.mark.lento), (W26, 0.199, (0.0,), 0.150)],
    ids=["U com duas", "U", "I com uma"])
def test_na_ponta_livre_metade_da_resistencia(apoio, h, nervuras, comp):
    """A viga acaba junto do fim da nervura ou a 12,5 mm da chapa sozinha."""
    larg = min(apoio.largura, 0.100)
    m = 1.1 * ms.resistencias(apoio, larg, 0.0, nervuras, comp, na_ponta=True)[0]
    assert 1.4 < _colapso(apoio, h, larg, nervuras, comp, m, 0.0, ponta=comp or 0.0125) < 4.0


def test_so_conta_a_nervura_que_tem_viga_embaixo():
    """Viga que acaba 20 mm atrás da chapa: das nervuras de 60 contam 20 e, com a ponta junto, metade. Com 60 + 75 de viga, inteira."""
    ponta = st.Ponta((secao("Ue 200 × 75 × 25 × 2,65"),), 0.0127, "ASTM A307", 2, 0.08)
    s = st.Suporte(aco("ASTM A36"), 0.0063, 0.075, 0.18, nervura=st.Nervura(0.0063, 0.060, 0.18, x=0.02435))

    def face(**k):
        return st.verificar(s, (ponta,), [[0.0]], [[0.5]], [[0.0]], ["C1"], mesa=0.075, faces=(U75,), **k)[st.FACE].aproveitamento
    lados = (-0.02435, 0.02435)
    assert face(atras=0.020) == pytest.approx(0.105 / ms.resistencias(U75, 0.075, 0.0163, lados, 0.020, na_ponta=True)[0], rel=1e-6)
    inteira = 0.105 / ms.resistencias(U75, 0.075, 0.0163, lados, 0.060)[0]
    assert face(atras=0.136) == face() == pytest.approx(inteira, rel=1e-6)
    assert face(atras=0.134) == face(adiante=0.074) == pytest.approx(2 * inteira, rel=1e-6)


# --- no edifício ------------------------------------------------------------------------------------------------------
def _banzos(perfis, y=6.0, x=3.0, fim=6.0):
    """Banzos em U deitados no plano, a 4 m, e uma terça em x; com dois perfis, a emenda é em x."""
    p, e = _vazio()
    for k in (0.0, y):
        for px in (0.0, fim):
            _b(e, (px, k, 0.0), (px, k, 4.0), perfil="HP 250 × 62,0", funcao=bm.PILAR)
        trechos = [(0.0, fim)] if len(perfis) == 1 else [(0.0, x), (x, fim)]
        for perfil, (a, b) in zip(perfis, trechos, strict=True):
            _b(e, (a, k, 4.0), (b, k, 4.0), perfil=perfil, funcao="Banzo")
    _b(e, (x, 0.0, 4.0), (x, y, 4.0), perfil=UE, funcao="Terça", articulada_inicio=True, articulada_fim=True, carga_permanente=0.4)
    return _nos(p, e)[1]


def test_da_terca_a_ponta_livre_da_viga():
    """Na ponta livre a 0,20 m do nó, também no meio da barra; do outro lado a viga segue por mais de um metro."""
    p, e = _vazio()
    for k in (0.0, 6.0):
        for px in (0.0, 5.0):
            _b(e, (px, k, 0.0), (px, k, 4.0), perfil="HP 250 × 62,0", funcao=bm.PILAR)
        _b(e, (0.0, k, 4.0), (6.0, k, 4.0), perfil="U 200 × 75 × 3,00", funcao="Banzo")
    _b(e, (5.8, 0.0, 4.0), (5.8, 6.0, 4.0), perfil=UE, funcao="Terça", articulada_inicio=True, articulada_fim=True, carga_permanente=0.4)
    for n in _nos(p, e)[1]:
        assert sorted(n.ate_a_ponta) == [pytest.approx(0.2), math.inf]


def test_na_emenda_a_mesa_mais_fina_nas_duas_ordens():
    usos = []
    for perfis in (("U 200 × 75 × 4,75", "U 200 × 75 × 3,00"), ("U 200 × 75 × 3,00", "U 200 × 75 × 4,75")):
        n = _banzos(perfis)[0]
        assert {f.espessura for f in n.faces} == {0.003, 0.00475} and n.ate_a_ponta == pytest.approx((3.0, 3.0))
        usos.append(sd._verificar(n, 0.0063, 0.010)[st.FACE].aproveitamento)
    assert usos[0] == pytest.approx(usos[1], rel=0.02)
