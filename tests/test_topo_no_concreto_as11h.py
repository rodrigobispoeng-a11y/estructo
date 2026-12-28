"""AS.11h: o topo da escada de longarina central na viga de concreto, com a torção do corrimão (D-4447).

Oráculo: a conta à mão da borda do concreto está no teste, pela EN 1992-4:2018, 7.2.2.5 e 6.2.2.2."""
import math

import numpy as np
import pytest

from estructo.aco import ancoragem as anc
from estructo.modelo import conjuntos_metalicos as cj
from tests import test_escada_central_as11d as as11d
from tests.test_guarda_corpo_na_central_as11f import _com_guarda, _feito
from tests.test_macros_metalicas_met20d import _por

CATALOGO = anc.PARABOLTS[20.0]
PARABOLT = anc.Ancoragem(anc.PARABOLT, 20.0, anc.ACOS[anc.PARABOLT][0], CATALOGO.hef, nrk_p=CATALOGO.nrk_p[1], fendilhamento=False)
LONGE = 1200.0                           # mm: 60 × 20, maior que 10 × 100 (EN 1992-4, 6.2.2.2)
QUATRO = np.array([(i * 100.0, j * 240.0) for i in (-1, 1) for j in (-1, 1)])                 # a 200 mm do alto e do fundo de uma viga de 60 cm


def _na_viga(b=0.2, h=0.6, **v):
    """A escada da AS.11d numa viga de concreto de b × h."""
    p, e, _c = as11d._central(concreto=True)
    for lista in (e.conjuntos_metalicos, e.barras_metalicas, e.chapas_metalicas, e.parafusos_metalicos, e.soldas_metalicas):
        lista.clear()
    for x in e.pavimentos[-1].vigas:
        x.b, x.h = b, h
    return p, e, _por(e, cj.ESCADA_CENTRAL, [(4.5, -4.6, 0.0), (4.5, 0.0, 3.06)], **v)


def _do_topo(e, c) -> tuple:
    """A chapa e as alturas dos chumbadores, em m, do alto da viga para baixo."""
    chapa = next(x for x in e.chapas_metalicas if x.id == c.criadas["CT"])
    grupo = next(x for x in e.parafusos_metalicos if x.id == c.criadas["CC"])
    return chapa, grupo, sorted({round(3.06 - float(x[2]), 4) for x in grupo.lugares})


def test_a_ponta_da_viga_longe_nao_entra_na_borda():
    """Viga de 20 × 60 com 9 m: as pontas ficam a 4,26 m, mais que 60 × 20 = 1200 e que 10 × 100 = 1000 mm. Sobram o alto e o fundo, a c1 = 200.
    lf = 100; α = 0,1·√(100/200) = 0,0707; β = 0,1·(20/200)^0,2 = 0,0631. A ruptura vai 300 mm para fora de cada chumbador, com 480 entre eles, e na largura toda da viga, 200 < 300."""
    v0 = 1.7 * 20 ** 0.070711 * 100 ** 0.063096 * math.sqrt(30) * 200 ** 1.5 / 1000                # 43,5 kN
    assert v0 == pytest.approx(43.5, abs=0.2)
    rd = v0 * (480 + 600) * 200 / (4.5 * 200 ** 2) * math.sqrt(300 / 200) / 1.5
    x = anc.borda(PARABOLT, anc.Grupo(QUATRO, 600.0, 9000.0), 30.0, 200.0, 30.0, None, longe=LONGE)
    assert x.rd == pytest.approx(rd, rel=1e-3) and {p.simbolo: p.valor for p in x.passos}["c1"] == pytest.approx(200)


def test_a_ponta_da_viga_perto_continua_na_conta():
    """Com a ponta a 1,00 − 0,24 = 0,76 m, menos que 1200 mm, a peça é estreita e fina para ela: c1 cai para 200/1,5 = 133 mm (7.2.2.5), e a ponta é que manda."""
    perto = anc.borda(PARABOLT, anc.Grupo(QUATRO, 600.0, 2000.0), 30.0, 200.0, 30.0, None, longe=LONGE)
    assert {p.simbolo: p.valor for p in perto.passos}["c1"] == pytest.approx(200 / 1.5)
    assert perto.rd < anc.borda(PARABOLT, anc.Grupo(QUATRO, 600.0, 9000.0), 30.0, 200.0, 30.0, None, longe=LONGE).rd


def test_com_o_cortante_inclinado_a_ponta_longe_tambem_sai():
    """Quase todo ao longo da viga, com 30 % para baixo. Sem `longe`, a ponta a 4,26 m é que mandaria, com c1 = 133 mm; com ele, o fundo, a 200."""
    grupo, direcao = anc.Grupo(QUATRO, 600.0, 9000.0), (-0.3, 0.954)
    com, sem = (anc.borda(PARABOLT, grupo, 30.0, 200.0, 30.0, direcao, longe=x) for x in (LONGE, math.inf))
    c1 = [{p.simbolo: p.valor for p in x.passos}["c1"] for x in (com, sem)]
    assert c1 == [pytest.approx(200.0), pytest.approx(200 / 1.5)] and com.rd > sem.rd


def test_todas_as_bordas_longe_continuam_na_conta():
    assert anc.borda(PARABOLT, anc.Grupo(QUATRO, 9000.0, 9000.0), 30.0, 200.0, 30.0, None, longe=LONGE).rd > 0.0


@pytest.mark.parametrize("h, filas", ((0.5, [0.18, 0.32]), (0.6, [0.19, 0.39]), (0.8, [0.19, 0.39])), ids=("50 cm", "60 cm", "80 cm"))
def test_os_chumbadores_longe_das_bordas_da_viga(h, filas):
    """Em 50 cm, o mínimo de 14 cm entre as filas, no meio da altura; daí em diante, a 19 cm do alto e com até 20 cm entre elas."""
    _p, e, c = _na_viga(h=h)
    chapa, grupo, alturas = _do_topo(e, c)
    assert alturas == pytest.approx(filas)
    larg = 1000 * (chapa.contorno[1][0] - chapa.contorno[0][0]) if abs(chapa.contorno[1][0]) < 5 else chapa.contorno[1][0] - chapa.contorno[0][0]
    fora = {round(1000 * abs(float(x[0]) - 4.5), 1) for x in grupo.lugares}
    assert len(fora) == 1 and larg / 2 - fora.pop() >= 35.0 - 1e-6 and larg <= 1000.0
    assert not as11d._choques(e)


def test_a_chapa_nao_passa_da_escada_estreita():
    _p, e, c = _na_viga(largura=0.5)
    _chapa, grupo, _alturas = _do_topo(e, c)
    assert max(abs(float(x[0]) - 4.5) for x in grupo.lugares) <= 0.25 - 0.035 + 1e-9


def test_o_ultimo_degrau_abaixo_do_piso_nao_atrapalha_a_chave():
    _p, e, _c = _na_viga(ultimo=False)
    assert not as11d._choques(e)


@pytest.mark.parametrize("lados", (cj.DOIS_LADOS, cj.NA_ESQUERDA), ids=("dos dois lados", "de um lado"))
@pytest.mark.parametrize("h, dela", ((0.5, {}), (0.5, {"degrau": cj.DE_MADEIRA}), (0.8, {"degrau": cj.DE_GRADE}), (0.6, {"largura": 1.2})), ids=("50 cm", "50 cm, madeira", "80 cm, grade", "1,20 m"))
def test_o_topo_atende_com_o_corrimao(h, dela, lados):
    p, e, c = _na_viga(h=h, **dela)
    _por(e, cj.GUARDA_CORPO, base=[c.barras["LC1"]], na_central=lados)
    topo = next(x for x in _feito(p, e).perfis if x.nome == "EV1-topo")
    assert topo.aproveitamento < 1.0 and any("corrimão" in x.combinacao for x in topo.verificacoes)


def test_a_viga_baixa_continua_sem_atender():
    """Na viga de 20 × 40 o alto e o fundo ficam perto demais, e a verificação tem de mostrar."""
    p, e, c = _na_viga(h=0.4)
    _por(e, cj.GUARDA_CORPO, base=[c.barras["LC1"]])
    assert next(x for x in _feito(p, e).perfis if x.nome == "EV1-topo").aproveitamento > 1.0


def test_a_borda_conta_do_meio_dos_chumbadores():
    """Os chumbadores não ficam no meio da chapa: a 190 mm do alto e a 210 do fundo da viga de 60, a conta leva o lado mais curto."""
    p, e, _c, _g = _com_guarda({"concreto": True})
    topo = next(x for x in _feito(p, e).perfis if x.nome == "EV1-topo")
    x = next(x for x in topo.verificacoes if x.nome.endswith("ruptura da borda do concreto"))
    assert {q.simbolo: q.valor for q in x.passos}["c1"] == pytest.approx(190.0, abs=0.5)
