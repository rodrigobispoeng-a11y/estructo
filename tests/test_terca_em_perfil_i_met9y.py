"""MET.9y: a terça de perfil I apoiada na viga pela mesa de baixo (D-4073).

Oráculos: contas à mão nas docstrings, com as medidas do catálogo (W 150 × 13,0: 148 × 100 × 4,3 × 4,9, raio 10; W 200 × 26,6: 207 × 133 × 5,8 × 8,4), a espessura
da 6.3.5.4 da NBR 8800, que é a conta ao contrário, e o colapso da ligação inteira com a casca elastoplástica da calculadora (MET.14k), com 5 % de deformação."""
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import ligacao_mef as mef
from estructo.aco import ligacao_tipos as lt
from estructo.aco import suporte_terca as st
from estructo.aco import suportes_do_edificio as sd
from estructo.aco import terca_sobre_viga as tv
from estructo.aco import tercas_sobre_vigas as sv
from estructo.aco.barras import NaoPrevisto
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from estructo.aplicacoes import importar_suportes as sp
from estructo.aplicacoes import ligar_pecas as lp
from estructo.criterios.catalogo.metalicas import ENRIJECER_SEMPRE, SEM_ENRIJECEDOR
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from tests.test_suporte_da_terca_met9m import _de, _eixo, _tercas, _viga
from tests.test_suporte_no_edificio_met9l import RAMPA, VAO, _nas_vigas, _verificador
from tests.test_terca_continua_edificio_met9g import _criterio

GR50, W15, W20, W26, W31 = aco("ASTM A572 Gr. 50"), "W 150 × 13,0", "W 200 × 15,0", "W 200 × 26,6", "W 310 × 38,7"
ALTURA = np.array([-math.sin(RAMPA), 0.0, math.cos(RAMPA)])
L = pytest.mark.lento


def _ligacao(terca=W15, viga=W26, duas=False, segue=True, enrijecida=tv.SEM, classe="ASTM A325", chapa=None, furo=14.0):
    return tv.montar(lt.Barra("Viga", secao(terca), GR50), lt.Barra("Pilar", secao(viga), GR50), 12.7, classe, duas, segue, enrijecida, chapa, furo)


def _conta(s, p=0.0, t=0.0, a=0.0, no=None):
    n = 2 if s.duas else 1
    return tv.verificar(s, *([[x / n] * n] for x in (p, t, a)), ["C1"], no or tv.NoApoio((None,) * n))


def _passos(q):
    return {x.simbolo: x.valor for x in q.passos}


def _pior(r):
    return max(q.aproveitamento for q in r.values())


# --- a conta ----------------------------------------------------------------------------------------------------------------
def test_tombamento_na_alma_a_mao():
    """p = 6 e t = 2 kN. M = 2·148 = 296 kN·mm. A alma trabalha em 133 + 2·148 = 429 mm: Mrd = 429·4,3²/4·345/1,1 = 621,98 kN·mm. A rigidez da alma em balanço,
    3EI/h³ = 0,52608 kN/mm, dá a carga crítica de 0,85·0,52608·148 = 66,18 kN e B2 = 1/(1 − 6/66,18) = 1,0997. A alma apertada em 133 mm: 1,10·(5·14,894 + 133)·345·4,3/1,1
    = 307,8 kN. Total: 6/307,8 + 1,0997·296/621,98 = 0,5429."""
    q = _conta(_ligacao(), p=6.0, t=2.0)[tv.TOMBA]
    v = _passos(q)
    assert v["Largura da alma que trabalha"] == pytest.approx(429.0) and v["Mrd da alma"] == pytest.approx(0.62198, rel=1e-4)
    assert v["B2"] == pytest.approx(1.0997, rel=1e-4) and v["Frd da alma apertada"] == pytest.approx(307.8, rel=1e-3)
    assert q.aproveitamento == pytest.approx(0.5429, rel=1e-3)


def test_parafusos_a_mao():
    """Os mesmos 296 kN·mm, com o braço da coluna puxada até a alma, 30 mm, em dois parafusos: 4,933 kN. A força de 1 kN ao longo da terça chega a 74 mm da mesa: 74/70/2 = 0,529 kN em cada um da
    outra fila. O arrancamento de 8 kN põe mais 2 kN em cada um dos quatro.
    Corte: √(2² + 1²)/4 = 0,559 kN. Ft,rd = 0,75·126,68·825/1,35/1000 = 58,06 kN; Fv,rd = 0,4·126,68·825/1,35/1000 = 30,97 kN."""
    v = _passos(_conta(_ligacao(), t=2.0, a=1.0)[tv.PARAFUSOS])
    assert v["Tração em cada parafuso"] == pytest.approx(5.4619, rel=1e-4) and v["Corte em cada parafuso"] == pytest.approx(0.5590, rel=1e-3)
    assert v["Ft,rd"] == pytest.approx(58.06, rel=1e-3) and v["Fv,rd"] == pytest.approx(30.97, rel=1e-3)
    q = _conta(_ligacao(), p=-8.0, t=2.0, a=1.0)[tv.PARAFUSOS]
    assert q.aproveitamento == pytest.approx(math.hypot(7.4619 / 58.06, 0.5590 / 30.97), rel=1e-3)


def test_mesa_da_terca_com_a_alavanca_a_mao():
    """b = 30 e b' = 23,65 mm; a = 20 e a' = 26,35; p = 1,75·30 + 35 = 87,5; δ = 1 − 14/87,5 = 0,84. Uma charneira: 87,5·345·4,9²/(4·23,65·1,1) = 6,965 kN; as duas,
    vezes 1,84: 12,82 kN, com o parafuso folgado."""
    q = _conta(_ligacao(), p=-8.0)[tv.MESA_DA_TERCA]
    assert q.solicitante == pytest.approx(2.0) and q.resistente == pytest.approx(12.816, rel=1e-3)


@pytest.mark.parametrize("resistente", [3.0, 9.0, 14.0, 25.0, 80.0])
def test_a_forca_e_a_espessura_da_norma_ao_contrario(resistente):
    """A espessura que a 6.3.5.4 pede para a força devolvida é a da mesa, salvo quando o parafuso rompe antes sem alavanca."""
    t, fy, b, a, p, d, furo = 6.0, 345.0, 32.0, 25.0, 80.0, 12.7, 14.0
    f = float(tv.tracao_na_mesa(t, fy, b, a, p, d, furo, resistente))
    b1, a1, delta = b - d / 2, a + d / 2, 1 - furo / p
    beta = a1 / b1 * (resistente / f - 1)
    alfa = 1.0 if beta >= 1 else min(1.0, beta / (1 - beta) / delta)
    pede = math.sqrt(4 * b1 * f * 1e3 * 1.1 / (p * fy * (1 + delta * alfa)))
    assert f == pytest.approx(resistente) and pede <= t if f > resistente - 1e-9 else pede == pytest.approx(t, rel=1e-6)


def test_contato_na_mesa_da_viga():
    """A terça que passa: q uniforme em c de cada lado da alma da viga, com q·c²/2 = m. m = 160 kN·mm, 100 kN e alma de 5,8: 100·c² = 2·160·(2c + 5,8) dá
    c = 3,2 + √(3,2² + 18,56) = 8,567. A que acaba no apoio: c = 2·160/100 = 3,2."""
    c = float(tv.contato(160.0, 100.0, 5.8, 60.0))
    assert 100.0 / (2 * c + 5.8) * c * c / 2 == pytest.approx(160.0) and c == pytest.approx(8.567, rel=1e-3)
    assert float(tv.contato(160.0, 100.0, 5.8, 60.0, um_lado=True)) == pytest.approx(3.2)
    assert float(tv.contato(160.0, 1.0, 5.8, 60.0)) == 60.0


def test_enrijecedor_a_mao():
    """Duas chapas de 47,85 × 6,3 mm: W = 6,3·100³/12/50 = 10.500 mm³ e Mrd = 10.500·250/1,1 = 2,386 kN·m. Com t = 4 kN, 0,592/2,386. Na compressão, duas chapas e
    25 almas: 602,9 + 462,3 = 1.065,2 mm²; esbelteza desprezível: perto de 1.065,2·250/1,1 = 242,1 kN."""
    s = _ligacao(enrijecida=tv.NA_DE_CIMA, chapa=aco("ASTM A36"))
    assert s.parametros.assento.enrijecedor == 6.3 and s.parametros.enrijecedores == 0.0
    assert _conta(s, t=4.0)[tv.ENRIJECEDOR].aproveitamento == pytest.approx(0.592 / 2.386, rel=1e-3)
    r = _conta(s, p=50.0, t=4.0)
    assert r[tv.ENRIJECEDOR].aproveitamento == pytest.approx(50.0 / 242.1 + 0.592 / 2.386, rel=5e-3)
    assert tv.TOMBA not in r and tv.ALMA_DA_TERCA not in r


def test_secao_dos_furos_a_mao():
    """5.4.2.6 na mesa de baixo da W 150 × 13,0: Afg = 490 mm²; Afn = 490 − 2·(14 + 2)·4,9 = 333,2; 450·333,2 < 345·490: Mrd = 450·0,68·W/1,1. À tração, a ruptura:
    (A − 156,8)·450/1,35."""
    s = secao(W15)
    uso, mrd, nrd = tv.secao_furada(s, GR50, 1, 14.0, np.array([10.0, -10.0]), np.array([5.0, -5.0]))
    assert mrd == pytest.approx(450 * 0.68 * 1000 * s.wx / 1.1, rel=1e-6)
    assert nrd == pytest.approx(min(1e6 * s.area * 345 / 1.1, (1e6 * s.area - 156.8) * 450 / 1.35) / 1e3, rel=1e-6)
    assert uso[0] == pytest.approx(10 / nrd + 5 / mrd) and uso[1] == 0.0


def test_o_momento_em_torno_da_viga_fica_na_terca_que_passa():
    """a = 3 kN a (148 + 207)/2 = 177,5 mm: 0,5325 kN·m, sobre Mrd de 20: 0,4 + 0,0266; e 0,5325/0,070/2 = 3,804 kN em cada parafuso. Sem a terça, é o que torce a viga."""
    s = _ligacao()
    r = _conta(s, a=3.0, no=tv.NoApoio(((0.4, 20.0, 6.0),)))
    assert r[st.NA_TERCA].aproveitamento == pytest.approx(0.4 + 0.5325 / 20)
    assert _passos(r[tv.PARAFUSOS])["Tração em cada parafuso"] == pytest.approx(3.8036, rel=1e-3)
    assert st.NA_TERCA not in _conta(s, a=3.0, no=tv.NoApoio(((0.4, 20.0, 6.0),), na_terca=False))
    assert tv.torque(s, [[0.0]], [[3.0]]) == pytest.approx([0.5325])


def test_duas_tercas_so_torcem_a_viga_pela_diferenca():
    s = _ligacao(viga=W31, duas=True)
    assert tv.torque(s, [[8.0, 8.0]], [[0.0, 0.0]]) == pytest.approx([0.0])
    assert abs(tv.torque(s, [[-8.0, -4.0]], [[0.0, 0.0]])[0]) == pytest.approx(4.0 * 0.045)            # puxadas, cada uma na fila dela


def test_o_que_a_conta_recusa():
    with pytest.raises(NaoPrevisto, match="viga em perfil I"):
        _ligacao(viga="TQ 100 × 3,00")
    with pytest.raises(NaoPrevisto, match="estreita para o parafuso"):
        tv.montar(lt.Barra("Viga", secao(W15), GR50), lt.Barra("Pilar", secao(W26), GR50), 15.9, "ASTM A325", False, True)


def _colapso(s, p, t, a=0.0):
    """O fator de (p, t, a) em que a casca elastoplástica chega a 5 % de deformação. `t` entra na mesa de cima da terça e `a`, no meio da altura."""
    s.parametros.casos = {"A": (0.0,) * 9}
    g = lt.montar(s.parametros)
    g.flambagem = 0
    livres = [x for x in g.extremos if not x.preso]
    for x in livres:
        R, n = np.asarray(x.eixos, float), len(livres)
        m = np.cross([0.0, 0.0, s.parametros.viga.secao.h / 2], [0.0, t / n, 0.0])
        if not s.duas:
            x.aplicacao = np.zeros(3)
        x.esforcos = {"A": (*(R @ np.array([a, t, -p]) / n), *(R @ m))}
    return mef.calcular(g, rigidez=False).casos[0].fator


@pytest.mark.parametrize(("terca", "viga", "duas", "segue", "enrijecida", "p", "t"), [
    (W15, W26, False, True, tv.SEM, 0.0, 20.0), (W15, W31, True, True, tv.SEM, -80.0, 0.0),
    pytest.param(W15, W26, False, True, tv.SEM, -100.0, 0.0, marks=L), pytest.param(W15, W26, False, True, tv.SEM, 250.0, 0.0, marks=L),
    pytest.param(W15, W26, False, True, tv.SEM, 40.0, 20.0, marks=L), pytest.param(W15, W26, False, False, tv.SEM, 0.0, 10.0, marks=L),
    pytest.param(W15, W31, True, True, tv.SEM, 40.0, 30.0, marks=L), pytest.param(W15, W31, True, True, tv.SEM, 250.0, 0.0, marks=L),
    pytest.param(W20, W31, False, True, tv.SEM, 0.0, 20.0, marks=L), pytest.param("W 250 × 17,9", W31, False, True, tv.SEM, 0.0, 20.0, marks=L),
    pytest.param("W 310 × 21,0", W31, False, True, tv.SEM, -100.0, 0.0, marks=L), pytest.param(W15, W26, False, True, tv.NA_DE_CIMA, 0.0, 30.0, marks=L),
    pytest.param(W20, W31, False, True, tv.NA_DE_CIMA, 0.0, 30.0, marks=L), pytest.param(W15, W31, True, True, tv.NA_DE_CIMA, 0.0, 40.0, marks=L),
    pytest.param(W15, W26, False, True, tv.NAS_DUAS, 0.0, 30.0, marks=L)])
def test_a_conta_fica_abaixo_do_colapso(terca, viga, duas, segue, enrijecida, p, t):
    """Na carga do colapso, a conta tem de dizer que não passa."""
    s = _ligacao(terca, viga, duas, segue, enrijecida, chapa=GR50)
    f = _colapso(s, p, t)
    assert f < 1.0
    assert _pior(_conta(s, p=f * p, t=f * t)) > 1.0


@pytest.mark.parametrize(("terca", "viga", "duas", "enrijecida", "p", "a"), [
    (W15, W26, False, tv.SEM, 0.0, 60.0), (W15, "W 200 × 15,0", False, tv.SEM, 0.0, 20.0), pytest.param(W15, W26, False, tv.SEM, 40.0, 60.0, marks=L),
    pytest.param(W15, "W 310 × 97,0", True, tv.SEM, 250.0, 0.0, marks=L), pytest.param(W15, "W 310 × 97,0", True, tv.SEM, 0.0, 80.0, marks=L),
    pytest.param(W15, "W 250 × 73,0", True, tv.SEM, 0.0, 80.0, marks=L), pytest.param(W26, "W 310 × 21,0", False, tv.SEM, 0.0, 20.0, marks=L),
    pytest.param(W26, W31, False, tv.SEM, 0.0, 60.0, marks=L), pytest.param(W26, W31, False, tv.NAS_DUAS, 0.0, 120.0, marks=L)])
def test_forca_ao_longo_da_terca_e_viga_larga_abaixo_do_colapso(terca, viga, duas, enrijecida, p, a):
    """A força `a` chega no meio da altura da terça e tem de passar pelos parafusos com o momento dela; na viga larga a ponta da terça continua sendo ponta."""
    s = _ligacao(terca, viga, duas, enrijecida=enrijecida, chapa=GR50)
    f = _colapso(s, p, 0.0, a)
    assert f < 1.0
    assert _pior(_conta(s, p=f * p, a=f * a)) > 1.0


def test_momento_da_forca_ao_longo_da_terca():
    """a = 3 kN a 74 mm da mesa de baixo: 0,222 kN·m. Na terça, 0,4 + 0,222/20. Pelos parafusos, 0,222/0,070/2 = 1,586 kN em cada um. Nas duas terças da
    W 310 × 38,7, com a fila a 45 mm: até a borda da mesa, 37,5 mm, menos 4,9 + 10: 1,5·0,074/0,0226/2 = 2,455 kN."""
    s, da_terca = _ligacao(), ((0.4, 20.0, 6.0),)
    r = _conta(s, a=3.0, no=tv.NoApoio(da_terca, na_terca=False))
    assert r[tv.FORCA_NA_TERCA].aproveitamento == pytest.approx(0.4111) and _passos(r[tv.PARAFUSOS])["Tração em cada parafuso"] == 0.0
    r = _conta(s, a=3.0, no=tv.NoApoio(da_terca, na_terca=False, a_forca_fica=False))
    assert tv.FORCA_NA_TERCA not in r and _passos(r[tv.PARAFUSOS])["Tração em cada parafuso"] == pytest.approx(1.5857, rel=1e-3)
    r = _conta(_ligacao(viga=W31, duas=True), a=3.0)
    assert _passos(r[tv.PARAFUSOS])["Tração em cada parafuso"] == pytest.approx(2.455, rel=1e-3)


def test_alma_da_viga_dobrada_pela_terca():
    """a = 3 kN: 0,222 kN·m na mesa da W 200 × 15,0 (200 × 100 × 4,3 × 5,2). Os 100 mm de alma embaixo da terça dão 100·4,3²/4·345/1,1 = 145,0 kN·mm e a mesa torcida,
    345/√3·100·5,2²/2/1,1 = 244,8 para cada lado: 634,6, menos que os 724,9 dos 500 mm a 45°. Na W 310 × 38,7 manda a largura a 45°: 100 + 620 = 720 mm,
    1.899 kN·mm. Perto da ponta, a mesa só leva para um lado. As duas terças iguais não dobram a alma; 8 kN só numa, puxada, sim: 8·0,045."""
    no = tv.NoApoio((None,))
    q = _conta(_ligacao(viga="W 200 × 15,0"), a=3.0, no=no)[tv.TOMBA_A_VIGA]
    x = _passos(q)
    assert x["M que a terça põe na mesa da viga"] == pytest.approx(0.222) and x["Mrd da alma com a torção da mesa"] == pytest.approx(0.6346, rel=2e-3)
    assert q.aproveitamento == pytest.approx(0.222 / 0.6346 + x["Força na alma"] / x["Frd da alma apertada"], rel=2e-3)
    assert tv.alma_da_viga_ao_dobrar(secao(W31), GR50, 100.0, math.inf) == pytest.approx(1899.0, rel=2e-3)
    assert tv.alma_da_viga_ao_dobrar(secao("W 200 × 15,0"), GR50, 100.0, 50.0) == pytest.approx(389.8, rel=2e-3)
    s, dois = _ligacao(viga=W31, duas=True), tv.NoApoio((None, None))
    assert tv.TOMBA_A_VIGA not in _conta(s, p=-16.0)
    q = tv.verificar(s, [[-8.0, 0.0]], [[0.0, 0.0]], [[0.0, 0.0]], ["C1"], dois)[tv.TOMBA_A_VIGA]
    assert _passos(q)["M que a terça põe na mesa da viga"] == pytest.approx(0.36)


def test_alma_na_ponta_em_viga_larga():
    """Duas W 150 × 13,0 sobre a W 310 × 97,0: 5.7.4 com 0,33, e não 0,66, seja qual for a largura da mesa."""
    s = secao(W15)
    q = _conta(_ligacao(viga="W 310 × 97,0", duas=True), p=200.0)[tv.ALMA_DA_TERCA]
    x = _passos(q)["Largura do contato"] / 148
    forma = 1 + (4 * x - 0.2 if x > 0.2 else 3 * x) * (4.3 / 4.9) ** 1.5
    assert q.resistente == pytest.approx(min(0.33 * 4.3 ** 2 * forma * math.sqrt(2e5 * 345 * 4.9 / 4.3) / 1.1e3,
                                             1.1 * (2.5 * (4.9 + 1000 * s.raio) + 148 * x) * 345 * 4.3 / 1.1e3), rel=1e-3)


def test_terca_perto_da_ponta_da_viga():
    """A 50 mm da ponta, com a coluna a 30: a mesa da viga trabalha 20 mm para esse lado, e não 1,75·35 = 61,3; do outro, 30."""
    s = _ligacao()
    longe, perto = (_conta(s, p=-20.0, no=tv.NoApoio((None,), ate_a_ponta=q))[tv.MESA_DA_VIGA] for q in (math.inf, 50.0))
    assert _passos(longe)["Largura tributária"] == pytest.approx(91.25) and _passos(perto)["Largura tributária"] == pytest.approx(50.0)
    assert perto.resistente < longe.resistente


def test_a_alma_esbelta_pede_enrijecedor_mesmo_sem_forca_atravessada():
    """A força nocional de 0,3 % (4.10.7.1.1): a conta não salta quando a força ao longo da viga vai a zero."""
    s = _ligacao("W 310 × 21,0", W31)
    zero, quase = (_conta(s, p=20.0, t=t)[tv.TOMBA].aproveitamento for t in (0.0, 0.01))
    assert zero == pytest.approx(quase) and 0.0 < zero < 1.0
    assert _conta(s, p=60.0)[tv.TOMBA].aproveitamento == math.inf


# --- no edifício --------------------------------------------------------------------------------------------------------------
def _modelo(vaos=2, viga=W26, perfil=W15, carga=1.0, corrida=False):
    p, e = _nas_vigas(vaos, viga=viga)
    ts = _tercas(e)
    if corrida:
        ts[0].fim = (3.0, VAO * vaos, 4.6)
        for b in ts[1:]:
            e.barras_metalicas.remove(b)
    for b in _tercas(e):
        b.perfil, b.carga_variavel = perfil, carga
    return p, e


def _suportes(p, e):
    return _verificador(p, e).resultado().suportes


def test_forca_da_agua_tomba_a_terca():
    """A biapoiada entrega metade da carga dela; o que desce a água, R·sen, entra pela telha a 148 mm da viga."""
    p, e = _modelo(1)
    v = _verificador(p, e)
    s, = v.resultado().suportes
    assert s.ok and s.quantos == 2 and s.perfil == '4 parafusos 1/2"' and s.aco == "—" and s.detalhe.enrijecida == tv.SEM
    f = max((dict(c.parcelas) for c in v.ultimas), key=lambda c: c.get("Variável", 0.0) + c.get("Permanente", 0.0))
    r = VAO / 2 * (f["PP"] * 13.0 * 9.80665e-3 + f["Permanente"] * 0.40 + f["Variável"] * 1.0)
    x = _passos(next(q for q in s.verificacoes if q.nome == tv.TOMBA))
    assert x["Força ao longo da viga"] == pytest.approx(r * math.sin(RAMPA), rel=0.02)
    assert x["M no pé da alma"] == pytest.approx(r * math.sin(RAMPA) * 0.148, rel=0.02)


def test_duas_no_apoio_do_meio_e_uma_nos_das_pontas():
    p, e = _modelo(viga=W31)
    uma, duas = sorted(_suportes(p, e), key=lambda s: -s.quantos)
    assert (uma.quantos, duas.quantos) == (2, 1) and duas.detalhe.montada.duas and not uma.detalhe.montada.duas
    assert "dois em cada terça" in duas.avisos[0] and duas.detalhe.lugares == ((_viga(e, 2).id, tuple(b.id for b in _tercas(e))),)


def test_o_enrijecedor_entra_quando_a_alma_nao_passa():
    p, e = _modelo(1, carga=4.0)
    s, = _suportes(p, e)
    assert s.ok and s.detalhe.enrijecida == tv.NA_DE_CIMA and "enrijecedor na terça de 6,3 mm" in s.perfil and s.aco == "ASTM A36"
    _criterio(p, "metalicas_terca_i_enrijecedor", SEM_ENRIJECEDOR)
    s, = _suportes(p, e)
    assert not s.ok and s.verificacoes[0].nome == tv.TOMBA
    p, e = _modelo(1)
    _criterio(p, "metalicas_terca_i_enrijecedor", ENRIJECER_SEMPRE)
    assert _suportes(p, e)[0].detalhe.enrijecida == tv.NA_DE_CIMA


def test_a_terca_corrida_e_furada_na_mesa_de_baixo():
    """Sobre o apoio do meio a gravidade puxa a mesa de cima, sem furos: só entraria a sucção. Virado o sinal da carga, a mesa furada é a puxada, com w·L²/8."""
    p, e = _modelo(viga=W31, corrida=True)
    assert not any(q.nome == tv.TERCA_FURADA for s in _suportes(p, e) for q in s.verificacoes)
    b, = _tercas(e)
    b.carga_permanente = b.carga_variavel = -1.0
    v = _verificador(p, e)
    q = max((q for s in v.resultado().suportes for q in s.verificacoes if q.nome == tv.TERCA_FURADA), key=lambda q: q.aproveitamento)
    f = min((dict(c.parcelas) for c in v.ultimas), key=lambda c: c["PP"] * 0.1275 - c.get("Permanente", 0) - c.get("Variável", 0))
    w = f["PP"] * 13.0 * 9.80665e-3 - f["Permanente"] - f["Variável"]
    assert _passos(q)["M que puxa a mesa furada"] == pytest.approx(-w * math.cos(RAMPA) * VAO ** 2 / 8, rel=0.03)


@pytest.mark.parametrize(("muda", "motivo"), [
    (lambda e: [setattr(b, "perfil", "TQ 120 × 6,30") for b in e.barras_metalicas if b.nome.startswith("VC")], sv.SO_EM_I),
    (lambda e: [setattr(b, "angulo", 0.0) for b in _tercas(e)], sv.NAO_ASSENTA)])
def test_o_apoio_que_a_mesa_nao_alcanca_diz_por_que(muda, motivo):
    p, e = _modelo(1)
    muda(e)
    assert {s.motivo for s in _suportes(p, e)} == {motivo}


def test_na_ponta_da_viga_e_com_perfis_diferentes_a_conta_recusa():
    p, e = _modelo(1)
    for b in _tercas(e):
        b.inicio, b.fim = ((6.0, q[1], 5.2) for q in (b.inicio, b.fim))
    assert {s.motivo for s in _suportes(p, e)} == {sv.ALEM_DA_PONTA}
    p, e = _modelo(viga=W31, perfil="W 200 × 15,0")
    _tercas(e)[1].perfil = "CVS 200 × 38"
    assert any("perfis diferentes" in s.motivo for s in _suportes(p, e))


def test_na_cumeeira_a_mesa_nao_assenta():
    from tests.test_suporte_da_terca_met9m import _cumeeira
    p, e = _cumeeira(0.2)
    for b in _tercas(e):
        b.perfil = W15
    assert {s.motivo for s in _suportes(p, e)} == {sv.NA_CUMEEIRA}


# --- 3D ---------------------------------------------------------------------------------------------------------------------
def _lancar(p, e, *pecas, **valores):
    novas = lp.candidatas(e, lgm.SOBRE, [b.id for b in (pecas or _tercas(e))], {**lgm.padroes(lgm.SOBRE), **valores})
    h = cm.Historico(p)
    h.executar(lgm.lancar(e, novas))
    return h, list(e.ligacoes_metalicas)


def _no_eixo(e, k):
    """O ponto da linha das terças na viga k."""
    return np.array([3.0, VAO * (k - 1), 4.6])


def test_a_terca_sobe_ate_encostar_na_viga():
    """207/2 + 148/2 = 177,5 mm da linha da viga, perpendicular à água; no apoio das pontas ela passa 105 mm do eixo da viga e no do meio as duas ficam a 10 mm."""
    p, e = _modelo()
    h, macros = _lancar(p, e)
    assert [(x.nome, len(x.pecas), x.problema) for x in macros] == [("SB1", 2, ""), ("SB2", 3, ""), ("SB3", 2, "")]
    (a, b), = _eixo(e, _tercas(e)[0])
    assert a == pytest.approx(_no_eixo(e, 1) + 0.1775 * ALTURA - [0, 0.105, 0], abs=1e-4)
    assert b == pytest.approx(_no_eixo(e, 2) + 0.1775 * ALTURA - [0, 0.005, 0], abs=1e-4)
    # os furos: 35 mm para cada lado da viga e 30 da alma da terça, na face de cima da viga
    x = macros[0]
    pontos = _de(e, x, "PF").lugares
    ao_longo = np.array([math.cos(RAMPA), 0.0, math.sin(RAMPA)])
    locais = sorted((round(1000 * float(q[1])), round(1000 * float((np.array(q) - _no_eixo(e, 1)) @ ao_longo))) for q in pontos)
    assert locais == [(-35, -30), (-35, 30), (35, -30), (35, 30)]
    assert not gl.candidatas(e, lgm.SOBRE, [t.id for t in _tercas(e)])                   # quem já tem não ganha outra
    h.desfazer()
    (a, _b), = _eixo(e, _tercas(e)[0])
    assert a == pytest.approx(_no_eixo(e, 1), abs=1e-6)


def test_na_viga_mais_baixa_entra_calco():
    """A do meio com 148 mm de altura, 29,5 mm mais baixa: as terças não descem, e o vão é o calço."""
    p, e = _modelo(corrida=True)
    _viga(e, 2).perfil = W15
    _h, macros = _lancar(p, e)
    x = next(x for x in macros if x.pecas[1] == _viga(e, 2).id)
    assert not x.problema and _de(e, x, "CH").espessura == pytest.approx(29.5, abs=0.02)
    assert all("CH" not in y.criadas for y in macros if y is not x)


def test_o_calco_pedido_levanta_a_terca_em_todos_os_apoios():
    p, e = _modelo(1)
    h, macros = _lancar(p, e)
    x = macros[0]
    h.executar(lgm.ajustar_ligacoes(e, lgm.lancar(e, replace(x, parametros={**x.parametros, "espessura": 8.0}))))
    assert [_de(e, y, "CH").espessura for y in e.ligacoes_metalicas] == pytest.approx([8.0, 8.0], abs=0.02)
    (a, _b), = _eixo(e, _tercas(e)[0])
    assert float((a - _no_eixo(e, 1)) @ ALTURA) == pytest.approx(0.1855, abs=1e-4)
    h.executar(lgm.ajustar_ligacoes(e, cm.apagar(e, [x.id])))                        # sem o calço, ela volta a encostar
    (a, _b), = _eixo(e, _tercas(e)[0])
    assert float((a - _no_eixo(e, 1)) @ ALTURA) == pytest.approx(0.1775, abs=1e-4)


def test_o_que_a_macro_recusa():
    p, e = _modelo(1)
    assert "mesa de baixo" in lp.porque_nao(e, lgm.SUPORTE, [_tercas(e)[0].id]) and not gl.candidatas(e, lgm.SUPORTE, [_tercas(e)[0].id])
    _tercas(e)[0].angulo = 0.0
    x = lgm.LigacaoMetalica("SB1", lgm.SOBRE, [_tercas(e)[0].id, _viga(e, 1).id], lgm.padroes(lgm.SOBRE))
    with pytest.raises(lgm.LigacaoInvalida, match="não assenta"):
        gl.gerar(e, x)


# --- do cálculo ao 3D ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("carga", [1.0, 2.5])
def test_importar_poe_no_3d_o_que_se_calculou(carga):
    p, e = _modelo(viga=W31, carga=carga)
    assert sp.tem_o_que_verificar(e)
    r = _verificador(p, e).resultado()
    assert all(s.ok for s in r.suportes)
    enrijecida = r.suportes[0].detalhe.enrijecida
    assert enrijecida == (tv.SEM if carga == 1.0 else tv.NA_DE_CIMA)
    i = sp.importar(e, r)
    assert i.lugares == 3 and not i.fora and i.de_que == " de terça"
    cm.Historico(p).executar(i.diferenca)
    for x in e.ligacoes_metalicas:
        montada = next(s.detalhe.montada for s in r.suportes if any(a == x.pecas[1] for a, _t in s.detalhe.lugares))
        feito = gl.gerar(e, x)
        assert not x.problema and feito.auto["gabarito"] == pytest.approx(2 * montada.y) and feito.auto["passos"] == f"{2 * montada.x:g}"
        assert sum(k.startswith("EV") for k in x.criadas) == (0 if enrijecida == tv.SEM else 4 if montada.duas else 2)
        assert all(_de(e, x, k).espessura == montada.parametros.assento.enrijecedor for k in x.criadas if k.startswith("EV"))
    de_novo = sp.importar(e, _verificador(p, e).resultado())
    assert de_novo.diferenca is None and de_novo.em_dia


def test_calco_alto_nao_se_importa():
    """O calço de 29,5 mm levanta a terça 20 % da altura dela, e o tombamento foi calculado sem ele."""
    p, e = _modelo(corrida=True)
    _viga(e, 2).perfil = W15
    i = sp.importar(e, _verificador(p, e).resultado())
    assert i.lugares == 2 and any("calço de 30 mm" in motivo or "calço de 29 mm" in motivo for _n, motivo in i.fora)


def test_as_pecas_saem_na_fabricacao():
    p, e = _modelo(viga=W31, carga=2.5)
    cm.Historico(p).executar(sp.importar(e, _verificador(p, e).resultado()).diferenca)
    f = fb.fabricacao(e)
    texto = " ".join(str(vars(m)) for m in f.marcas)
    assert W15 in texto and sum(len(x.lugares) for x in e.parafusos_metalicos) == 12
    assert len(pa.prismas(e, {b.id for b in _tercas(e)})) == 2


def test_a_terca_de_tubo_tem_reserva_de_momento():
    """A conta do momento resistente tratava todo perfil como dobrado, e a de tubo ficava sem reserva. TQ 100 × 3,00: Mrd até Z·fy/1,1."""
    p, e = _modelo(1, perfil="TQ 100 × 3,00")
    leitor = sd._Leitor(_verificador(p, e))
    n = next(iter(leitor.nos()))
    usado, mrd, _vao = n.pontas[0].reserva
    z = 100 ** 3 / 4 - 94 ** 3 / 4
    assert 0 < usado and 0.7 * z * 345e-6 / 1.1 < mrd <= 1.02 * z * 345e-6 / 1.1


def test_o_sentido_em_que_a_terca_foi_desenhada_nao_muda_a_torcao():
    """Um vão carregado e o outro quase não: a diferença entre as duas terças dobra a alma e torce a viga do mesmo jeito com a primeira desenhada ao contrário."""
    achados = []
    for contrario in (False, True):
        p, e = _modelo(viga=W31)
        a, b = _tercas(e)
        a.carga_variavel, b.carga_variavel = 0.2, 3.0
        if contrario:
            a.inicio, a.fim, a.angulo = a.fim, a.inicio, -a.angulo
        leitor = sd._Leitor(_verificador(p, e))
        n = next(n for n in leitor.nos() if len(n.pontas) == 2)
        n.forcas = n.forcas.copy()
        n.forcas[..., 2] += 2.5 * (-1.0 if contrario else 1.0)                       # a mesma força no edifício: `x` segue a primeira terça
        torque = n.trecho.sentido * sd._torque(n, tv.SEM, leitor, 1.0)
        torque = torque * math.copysign(1.0, torque[0])                               # a ponta de que o trecho conta depende dos ids
        achados.append((torque, sv.verificar(n, tv.SEM, leitor)[tv.TOMBA_A_VIGA].aproveitamento))
    assert np.abs(achados[0][0]).max() > 0.5 and achados[0][0] == pytest.approx(achados[1][0], abs=1e-6)
    assert achados[0][1] == pytest.approx(achados[1][1], rel=1e-6)


def test_a_viga_estreita_nao_apaga_a_conta():
    """Sem braço para os parafusos levarem o momento da força ao longo da terça, valem as outras contas, e o relatório mostra o que não passa."""
    p, e = _modelo(viga="W 310 × 21,0", perfil="W 250 × 38,5", carga=20.0)
    ss = _suportes(p, e)
    assert sum(s.quantos for s in ss) == 3 and all(s.verificado and not s.ok and s.verificacoes for s in ss)
