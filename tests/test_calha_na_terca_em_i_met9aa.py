"""MET.9aa: o momento da calha do beiral no apoio da terça de perfil I, pela mesa de baixo (D-4075). Oráculos: contas à mão nas docstrings, com as medidas do catálogo
(W 150 × 13,0: 148 × 100 × 4,3 × 4,9; W 200 × 26,6), e o colapso da ligação inteira com a casca elastoplástica da calculadora, com 5 % de deformação."""
import math
from dataclasses import dataclass, replace

import numpy as np
import pytest

from estructo.aco import calha_no_suporte as cns
from estructo.aco import ligacao_mef as mef
from estructo.aco import ligacao_tipos as lt
from estructo.aco import suportes_do_edificio as sd
from estructo.aco import terca_sobre_viga as tv
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from estructo.modelo import cargas_da_calha as cc
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_carga_da_calha_as9p import _galpao, _verificador
from tests.test_terca_em_perfil_i_met9y import GR50, W15, W20, W26, W31, _ligacao, _passos, _pior

L = pytest.mark.lento


def _conta(s, p=0.0, t=0.0, m=0.0):
    """`m`: kN·m da calha em cada terça."""
    n = 2 if s.duas else 1
    return tv.verificar(s, [[p / n] * n], [[t / n] * n], [[0.0] * n], ["C1"], tv.NoApoio((None,) * n), da_calha=[[m / n] * n])


W25, W310, X = "W 250 × 17,9", "W 310 × 21,0", "W 310 × 97,0"


# --- a conta ----------------------------------------------------------------------------------------------------------------
def test_o_momento_da_calha_dobra_a_alma_a_mao():
    """0,2 kN·m sem outra força: a alma, com 429 mm de largura, aguenta 0,62198 kN·m: 0,3216. Com t = 1 kN na mesa de cima, a 148 mm, somam-se: 0,348/0,62198 = 0,5595.
    O sinal não alivia. Com 6 kN para baixo, B2 = 1,0997 vale para a soma: 6/307,8 + 1,0997·(0,2 + 0,002664)/0,62198 = 0,3778, com a nocional de 0,3 %."""
    s = _ligacao()
    assert _conta(s, m=0.2)[tv.TOMBA].aproveitamento == pytest.approx(0.2 / 0.62198, rel=1e-3)
    for sinal in (1, -1):
        q = _conta(s, t=1.0, m=sinal * 0.2)[tv.TOMBA]
        assert q.aproveitamento == pytest.approx(0.348 / 0.62198, rel=1e-3) and _passos(q)["M da calha"] == pytest.approx(0.2)
    assert _conta(s, p=6.0, m=0.2)[tv.TOMBA].aproveitamento == pytest.approx(0.3778, rel=1e-3)


def test_nos_parafusos_e_na_viga_a_mao():
    """0,2 kN·m com 30 mm da coluna puxada à alma, em dois parafusos: 0,2/0,03/2 = 3,333 kN em cada um, sem corte. A viga recebe os 6,667 kN do outro lado; o eixo do momento
    atravessa a viga, e a alma dela não se dobra."""
    r = _conta(_ligacao(), m=0.2)
    v = _passos(r[tv.PARAFUSOS])
    assert v["Tração em cada parafuso"] == pytest.approx(10 / 3) and v["Corte em cada parafuso"] == pytest.approx(0.0)
    assert r[tv.MESA_DA_TERCA].solicitante == pytest.approx(10 / 3) and r[tv.ALMA_DA_VIGA].solicitante == pytest.approx(20 / 3)
    assert tv.TOMBA_A_VIGA not in r and tv.FURO_NA_TERCA not in r


def test_no_enrijecedor_a_mao():
    """Duas chapas de 6,3 em 100 mm: Mrd = 2,386 kN·m."""
    assert _conta(_ligacao(enrijecida=tv.NA_DE_CIMA, chapa=aco("ASTM A36")), m=0.592)[tv.ENRIJECEDOR].aproveitamento == pytest.approx(0.592 / 2.386, rel=1e-3)


def test_cada_uma_das_duas_tercas_com_o_seu():
    """Só a segunda tem calha: 0,1/0,03 = 3,333 kN no parafuso puxado, o único desse lado na fila dela; a primeira não recebe nada."""
    s = _ligacao(viga=W31, duas=True)
    zero, no = [[0.0, 0.0]], tv.NoApoio((None, None))
    uma = tv.verificar(s, zero, zero, zero, ["C1"], no, da_calha=[[0.0, 0.1]])
    outra = tv.verificar(s, zero, zero, zero, ["C1"], no, da_calha=[[0.1, 0.1]])
    braco = s.y / 1e3
    assert _passos(uma[tv.PARAFUSOS])["Tração em cada parafuso"] == pytest.approx(0.1 / braco) == _passos(outra[tv.PARAFUSOS])["Tração em cada parafuso"]
    assert outra[tv.ALMA_DA_VIGA].solicitante == pytest.approx(2 * uma[tv.ALMA_DA_VIGA].solicitante)


def _colapso(s, p, m, t=0.0, de_um_lado=False):
    """O fator de (p, m, t) em que a casca elastoplástica chega a 5 % de deformação, com `m` como torção nas pontas da terça, ou numa só, e `t` na mesa de cima."""
    s.parametros.casos = {"A": (0.0,) * 9}
    g = lt.montar(s.parametros)
    g.flambagem = 0
    livres = [x for x in g.extremos if not x.preso]
    for x in livres:
        R, n = np.asarray(x.eixos, float), len(livres)
        torque = m * (x is livres[0]) if de_um_lado else m / n
        if not s.duas:
            x.aplicacao = np.zeros(3)
        x.esforcos = {"A": (*(R @ np.array([0.0, t, -p]) / n), *(R @ np.array([-torque - s.parametros.viga.secao.h / 2 * t / n, 0.0, 0.0])))}
    return mef.calcular(g, rigidez=False).casos[0].fator


@pytest.mark.parametrize(("terca", "viga", "duas", "segue", "enrijecida", "p", "m"), [
    (W15, W26, False, True, tv.SEM, 0.0, 4.0),
    pytest.param(W15, W26, False, True, tv.SEM, 40.0, 4.0, marks=L), pytest.param(W15, W26, False, False, tv.SEM, 0.0, 3.0, marks=L),
    pytest.param(W15, W31, True, True, tv.SEM, 40.0, 5.0, marks=L), pytest.param(W20, W31, False, True, tv.SEM, 0.0, 5.0, marks=L),
    pytest.param(W15, W26, False, True, tv.NA_DE_CIMA, 0.0, 6.0, marks=L), pytest.param(W15, W31, True, True, tv.NA_DE_CIMA, 0.0, 8.0, marks=L),
    pytest.param(W15, W26, False, True, tv.NAS_DUAS, 0.0, 6.0, marks=L)])
def test_a_conta_fica_abaixo_do_colapso(terca, viga, duas, segue, enrijecida, p, m):
    s = _ligacao(terca, viga, duas, segue, enrijecida, chapa=GR50)
    f = _colapso(s, p, m)
    conta = _pior(_conta(s, p=f * p, m=f * m))
    assert f < 1.0 and conta > 1.0


@pytest.mark.parametrize(("terca", "viga", "duas", "segue", "de_um_lado", "m", "t"), [
    (W310, W31, False, False, False, 4.0, 0.0), pytest.param(W25, W31, False, False, False, 4.0, 0.0, marks=L), pytest.param(W25, W26, False, False, False, 4.0, 0.0, marks=L),
    pytest.param(W20, W31, False, False, False, 4.0, 0.0, marks=L), pytest.param(W25, W31, True, True, False, 5.0, 0.0, marks=L),
    pytest.param(W25, W31, False, True, True, 5.0, 0.0, marks=L), pytest.param(W310, W31, False, True, True, 6.0, 0.0, marks=L),
    pytest.param(W310, W31, True, True, False, 6.0, 0.0, marks=L),
    pytest.param(W15, W31, False, False, False, 5.0, 0.0, marks=L), pytest.param(W15, X, False, True, True, 6.0, 0.0, marks=L), pytest.param(W25, X, False, True, True, 6.0, 0.0, marks=L),
    pytest.param(W15, X, True, True, False, 6.0, 0.0, marks=L), pytest.param("W 310 × 28,3", W26, False, True, True, 6.0, 0.0, marks=L), pytest.param(W15, W26, False, True, True, 6.0, 0.0, marks=L),
    pytest.param(W25, W31, False, False, False, 0.0, 15.0, marks=L), pytest.param(W310, W31, False, False, False, 0.0, 15.0, marks=L)])
def test_a_largura_da_alma_fica_abaixo_do_colapso(terca, viga, duas, segue, de_um_lado, m, t):
    """Terça alta, que acaba no apoio, com o momento de um lado só ou em viga de mesa larga: as situações em que a largura inteira do apoio, mais 45° para cada lado, passava do colapso."""
    s = _ligacao(terca, viga, duas, segue)
    f = _colapso(s, 0.0, m, t, de_um_lado)
    conta = _pior(_conta(s, t=f * t, m=f * m))
    assert f < 1.0 and conta > 1.0


def test_a_mesa_de_baixo_limita_a_alma_a_mao():
    """W 310 × 21,0 (303 × 101 × 5,1 × 5,7) que acaba na borda da W 310 × 38,7 (mesa de 165): 165·5,1²/4·345/1,1 = 336,5 kN·mm em cima do apoio; para o lado do vão, a 45°
    seriam 303 mm e 617,9, mas a mesa torcida leva 345/√3·101·5,7²/2/1,1 = 297,1. Total 633,6. Na W 150 × 13,0 quem manda são os 45°, como antes. Na mesa de 305 mm
    da W 310 × 97,0 o momento só entra 148 mm: 3·148 = 444."""
    mrd, largura = tv.alma_da_terca_ao_tombar(secao(W310), GR50, 165.0, (0.0, 303.0))
    assert mrd == pytest.approx(633.6, rel=2e-3) and largura == pytest.approx(165 + 303 * 297.1 / 617.9, rel=2e-3)
    assert tv.alma_da_terca_ao_tombar(secao(W15), GR50, 133.0, (148.0, 148.0)) == pytest.approx(tv.alma_ao_tombar(secao(W15), GR50, 133.0, (148.0, 148.0)))
    assert tv.alma_da_terca_ao_tombar(secao(W15), GR50, 305.0, (148.0, 148.0))[1] == pytest.approx(444.0)


def test_a_calha_escorada_na_parede_no_i():
    """Peso × (braço + empuxo × altura), tudo até o eixo da terça."""
    @dataclass(frozen=True)
    class Escorada(cc.CargaDaCalha):
        empuxo: float = 0.8
        altura: float = 0.05
    c = cc.do_edificio(_beiral()[1])[0][0]
    outra = Escorada(c.macro, c.barra, c.ponto, c.permanente, c.variavel, c.fora)
    assert cns.momento(outra, secao(W15))[1] == pytest.approx(c.variavel * (c.braco + 0.8 * 0.05))


# --- no edifício --------------------------------------------------------------------------------------------------------------
def _beiral(calha=cj.RETANGULAR, perfil=W15, alem=0.15):
    """O galpão da AS.9p com a terça em I e a viga `alem` m além do eixo da terça do beiral, para a mesa dela ter onde se apoiar."""
    p, e, _t = _galpao(calha, perfil=perfil)
    for b in e.barras_metalicas:
        if b.funcao == "Viga de cobertura":
            for ponta, outra in (("inicio", b.fim), ("fim", b.inicio)):
                q = np.array(getattr(b, ponta))
                if min(q[0], 12 - q[0]) < 0.01:
                    setattr(b, ponta, tuple(float(v) for v in q + alem * (q - outra) / np.linalg.norm(q - outra)))
    return p, e


def test_o_braco_vai_ao_eixo_da_terca():
    """No I a alma e o centro de torção estão no eixo: nada a somar ao braço da calha, para qualquer lado que o perfil esteja virado."""
    _p, e = _beiral()
    for c in cc.do_edificio(e)[0]:
        for b in (c.barra, replace(c.barra, angulo=c.barra.angulo + math.pi)):
            assert cns.momento(replace(c, barra=b), secao(W15)) == pytest.approx((c.permanente * c.braco, c.variavel * c.braco))


def test_o_beiral_em_i_tem_conta_com_a_calha():
    p, e = _beiral()
    v = _verificador(p, e)
    da_calha = [n for n in sd._Leitor(v).nos() if isinstance(n, sd._NoDeApoio) and n.em_i and n.da_calha.any()]
    assert len(da_calha) == 8
    com = [s for s in sd.suportes(v) if "terças com calha" in s.nome]           # os de uma terça e os de duas
    assert sum(s.quantos for s in com) == 8 and all(s.verificacoes and not s.motivo for s in com)
    # o pior apoio de cada conta leva o momento dele, e o aviso diz o maior
    maior = max(float(n.da_calha.max()) for n in da_calha)
    m = [_passos(q).get("M da calha", 0.0) for s in com for q in s.verificacoes]
    assert 0.0 < max(m) <= maior + 1e-9 and all(any("calha" in a and "kN·m" in a for a in s.avisos) for s in com)


def test_mesa_mais_grossa_resolve_o_beiral():
    """A mesa de 4,9 mm da W 150 × 13,0 não passa nos apoios de duas terças, com dois parafusos em cada uma, e o aviso diz o que fazer; a de 7,1 mm da W 150 × 18,0 passa."""
    fina, grossa = ([s for s in sd.suportes(_verificador(*_beiral(perfil=x))) if "terças com calha" in s.nome] for x in (W15, "W 150 × 18,0"))
    assert {q.nome for s in fina for q in s.verificacoes if not q.ok} == {tv.MESA_DA_TERCA} and any("mesa mais grossa" in a for s in fina for a in s.avisos)
    assert grossa and all(s.ok for s in grossa) and not any("mesa mais grossa" in a for s in grossa for a in s.avisos)


def test_as_outras_tercas_em_i_nao_mudam():
    """Os apoios com calha formam o grupo deles; os outros saem como sem calha."""
    def outros(calha):
        return {s.nome: (s.perfil, s.quantos, {q.nome: round(q.aproveitamento, 6) for q in s.verificacoes}) for s in sd.suportes(_verificador(*_beiral(calha)))
                if "terças com calha" not in s.nome and s.verificacoes}
    com, sem = outros(cj.RETANGULAR), outros(cj.SEM_CALHA)
    assert com and set(com) == set(sem)
    assert not any("calha" in a for s in sd.suportes(_verificador(*_beiral(cj.SEM_CALHA))) for a in s.avisos)


def test_a_calha_segue_a_terca_dela_quando_as_pontas_trocam():
    """Com duas terças no apoio, a conta as ordena pelo sentido da terça: o momento da calha troca junto com as forças."""
    p, e = _beiral()
    def lidas():
        leitor = sd._Leitor(_verificador(p, e))
        return {tuple(np.round(leitor.j.xyz[no], 3)): n for no, n in _com_o_no(leitor) if isinstance(n, sd._NoDeApoio) and n.em_i and len(n.pontas) == 2 and n.da_calha.any()}
    antes = lidas()
    for n in antes.values():
        assert n.pontas[0].x < n.pontas[1].x
    assert antes and any(abs(n.da_calha[0, 0] - n.da_calha[0, 1]) > 1e-3 for n in antes.values())
    for b in e.barras_metalicas:
        if b.funcao == "Terça":
            b.inicio, b.fim, b.angulo = b.fim, b.inicio, -b.angulo
    depois = lidas()
    assert set(depois) == set(antes)
    for onde, n in antes.items():
        assert sorted(np.round(n.da_calha[0], 6)) == pytest.approx(sorted(np.round(depois[onde].da_calha[0], 6)), rel=1e-3)
        # a que tem mais força para baixo tem mais calha, nos dois sentidos do desenho
        for q in (n, depois[onde]):
            assert np.argmax(q.da_calha[0]) == np.argmax(q.forcas[0, :, 0])


def _com_o_no(leitor):
    pares, ler = [], leitor._ler
    leitor._ler = lambda no, *r: pares.append((no, ler(no, *r))) or pares[-1][1]
    leitor.nos()
    return pares
