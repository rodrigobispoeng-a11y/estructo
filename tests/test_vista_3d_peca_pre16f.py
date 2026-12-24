"""PRE.16f (24/12/2026, D-2824): vista 3D na fôrma da peça pré-moldada, centro de gravidade e estribos um a um na elevação.

Oráculos à mão: as arestas que se veem de uma caixa (9 das 12) e de um cilindro, e os centros de gravidade por partes.
"""
import math

import pytest

from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.aplicacoes import viga_pre_moldada_armadura as va
from estructo.aplicacoes import viga_pre_moldada_desenho as vd
from estructo.geometria import vista_3d_peca as v3
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.vigas import peca_unica as pv
from tests.test_forma_consolo_pre16d import CIMA, DIREITA, MISULA, RETO, edificio, peca_de
from tests.test_peca_pre_moldada_pre4 import portico
from tests.test_viga_peca_unica_pre16c import _dados


def _viga(inicio=False, fim=False, pontos=((0.0, 0.0), (5.99, 0.0))):
    _p, e = portico(pontos=pontos, xs=(0.0, 5.99), b=0.20, h=0.70)
    v = e.pavimentos[1].vigas[0]
    if inicio:
        v.dente_inicio_c, v.dente_inicio_h = 0.25, 0.35
    if fim:
        v.dente_fim_c, v.dente_fim_h = 0.25, 0.35
    return e, next(p for p in pc.pecas(e) if p.elemento == pc.VIGA)


def _comprimento(linhas):
    return sum(math.dist(a, b) for a, b in linhas)


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def _sem(chave, monkeypatch):
    original = pc._criterio
    monkeypatch.setattr(pc, "_criterio", lambda c, *a: 0.0 if c == chave else original(c, *a))


def test_caixa_mostra_nove_arestas():
    """Azimute 30° e elevação 25°: as três arestas do canto de trás e de baixo ficam encobertas."""
    _e, peca = _viga()
    linhas = v3.linhas(peca)
    assert len(linhas) == 9
    s, u, v = ((math.cos(math.radians(30)), math.sin(math.radians(30)) * math.sin(math.radians(25))),
               (-math.sin(math.radians(30)), math.cos(math.radians(30)) * math.sin(math.radians(25))),
               (0.0, math.cos(math.radians(25))))
    esperado = 3 * (5.55 * math.hypot(*s) + 0.20 * math.hypot(*u) + 0.70 * math.hypot(*v))
    assert _comprimento(linhas) == pytest.approx(esperado, abs=1e-6)


def test_dente_mostra_o_degrau():
    """Dente nas duas pontas: a face de baixo do inicial aparece pela aresta da frente; nenhuma linha some da frente."""
    _e, peca = _viga(True, True)
    proj = v3.projecao(peca)
    frente = [(0.0, 0.35), (0.25, 0.35), (0.25, 0.0), (5.30, 0.0), (5.30, 0.35), (5.55, 0.35), (5.55, 0.70),
              (5.30, 0.70), (0.25, 0.70), (0.0, 0.70)]
    linhas = {frozenset((tuple(round(x, 5) for x in a), tuple(round(x, 5) for x in b))) for a, b in v3.linhas(peca)}
    for a, b in zip(frente, [*frente[1:], frente[0]]):
        lado = frozenset(tuple(round(x, 5) for x in proj(v3.ponto(peca, s, 0.0, v))) for s, v in (a, b))
        assert lado in linhas


def test_consolo_na_frente_encobre_e_o_de_tras_some():
    sem = v3.linhas(peca_de(edificio()))
    assert len(sem) == 9
    atras = v3.linhas(peca_de(edificio((RETO, CIMA, 0.0, 0.61))))
    frente = v3.linhas(peca_de(edificio((RETO, -CIMA, 0.0, 0.61))))
    assert _comprimento(sem) < _comprimento(atras) < _comprimento(frente)


def test_pilar_redondo_so_tem_o_contorno():
    """Dois riscos em pé, no contorno aparente, no lugar de um por lado do polígono."""
    _p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0))
    for lance in e.pilares[0].lances:
        lance.poligono = [(0.25 * math.cos(k * math.pi / 32), 0.25 * math.sin(k * math.pi / 32)) for k in range(64)]
    em_pe = [x for x in v3.linhas(peca_de(e)) if abs(x[0][0] - x[1][0]) < 1e-6 and math.dist(*x) > 1.0]
    assert len(em_pe) == 2
    assert abs(em_pe[0][0][0] - em_pe[1][0][0]) == pytest.approx(0.50, abs=0.01)


def test_centro_de_gravidade_da_viga_com_um_dente():
    """0,777 m³ em (2,775; 0,35) menos o recorte de 0,0175 em (0,125; 0,175)."""
    _e, peca = _viga(True)
    assert v3.centro_de_gravidade(peca) == pytest.approx((2.83606, 0.10, 0.35403), abs=1e-4)


def test_centro_de_gravidade_do_pilar_com_consolo():
    """Pilar 0,736 em (2,30; 0,20); consolo à direita: 0,032 em (3,89; 0,60) e a mísula, 0,016 em (3,7233; 0,5333)."""
    s, u, v = v3.centro_de_gravidade(peca_de(edificio((MISULA, DIREITA, 0.0, 0.61))))
    assert (s, u, v) == pytest.approx((2.39394, 0.22313, 0.20), abs=1e-4)


def test_vista_na_forma_da_viga_e_do_pilar(monkeypatch):
    e, _peca = _viga(True)
    docs = pd.documentos(e)
    viga, pilar = docs[-1], docs[0]
    assert {"VISTA 3D", "283,6 cm da ponta esquerda", "35,4 cm do fundo"} <= set(_textos(viga))
    assert {"Vista 3D", "230 cm da base"} <= set(_textos(pilar))
    alcas = sum(o.nivel == pd.N_ALCA for o in viga.objetos)
    x1 = pd.caixa(viga)[2]
    _sem("pre_moldados_vista_3d", monkeypatch)
    sem = pd.documentos(e)[-1]
    assert "VISTA 3D" not in _textos(sem) and alcas - sum(o.nivel == pd.N_ALCA for o in sem.objetos) == 2
    assert x1 == pytest.approx(pd.caixa(sem)[2])             # a vista cabe embaixo da peça


def test_viga_com_dobra_fica_sem_a_vista():
    """A peça dobrada sai desenvolvida nas outras vistas; a 3D reta enganaria."""
    e, peca = _viga(pontos=((0.0, 0.0), (3.0, 1.0), (5.99, 0.0)))
    assert peca.dobras and "VISTA 3D" not in _textos(pd.documentos(e)[-1])


@pytest.mark.parametrize("com_dente", (True, False))
def test_cada_estribo_e_cada_laco_na_elevacao(com_dente, monkeypatch):
    e, peca = _viga(com_dente, com_dente)
    a = pv.armar(_dados() if com_dente else _dados(dentes=(None, None)))
    com = vd.documento(e, [va.PecaArmada(peca, a)])
    _sem("pre_moldados_estribos_na_elevacao", monkeypatch)
    sem = vd.documento(e, [va.PecaArmada(peca, a)])
    estribos = sum(f.quantidade for f in a.faixas) + sum(v.quantidade for p in a.pontas for v in (p.estribos, p.suspensao) if v)
    lacos = sum(x.camadas for p in a.pontas for x in (p.costura, p.tirante, p.adicionais) if x)
    assert len(com.objetos) - len(sem.objetos) == estribos + lacos


def test_posicoes_dos_estribos():
    """Dez estribos em 1 m: a meio passo das pontas; na suspensão, um em cada ponta do trecho."""
    xs = vd._ao_longo(1.0, 2.0, 10)
    assert (xs[0], xs[-1]) == pytest.approx((1.05, 1.95)) and xs[1] - xs[0] == pytest.approx(0.10)
    assert vd._ao_longo(0.0, 0.16, 5, True) == pytest.approx([0.0, 0.04, 0.08, 0.12, 0.16])
