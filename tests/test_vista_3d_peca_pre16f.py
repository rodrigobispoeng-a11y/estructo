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
    x1 = pd.caixa(viga)[2]
    _sem("pre_moldados_vista_3d", monkeypatch)
    sem = pd.documentos(e)[-1]
    assert "VISTA 3D" not in _textos(sem)
    assert sum(o.nivel == pd.N_ALCA for o in viga.objetos) - sum(o.nivel == pd.N_ALCA for o in sem.objetos) >= 2 * 8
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
    """Dez estribos em 1 m: a meio passo das pontas do trecho."""
    xs = vd._ao_longo(1.0, 2.0, 10)
    assert (xs[0], xs[-1]) == pytest.approx((1.05, 1.95)) and xs[1] - xs[0] == pytest.approx(0.10)


@pytest.mark.parametrize("dentes", ((True, True), (True, False), (False, False)))
def test_estribos_e_lacos_respeitam_o_cobrimento(dentes, monkeypatch):
    """Cada traço a pelo menos 2,5 cm de todas as faces, também na face em pé do dente."""
    from shapely.geometry import LineString, Polygon
    e, peca = _viga(*dentes)
    a = pv.armar(_dados(dentes=tuple((0.25, 0.35) if x else None for x in dentes)))
    tracos = []
    original = vd._Prancha._estribos_na_elevacao

    def espiar(self):
        antes = len(self.d.objetos)
        original(self)
        tracos.extend([(x / self.d.m, y / self.d.m) for x, y in o.primitiva.pontos] for o in self.d.objetos[antes:])
        baixo, cima = self._contorno()
        tracos.append((Polygon(baixo + cima[::-1]), self.k))
    monkeypatch.setattr(vd._Prancha, "_estribos_na_elevacao", espiar)
    vd.documento(e, [va.PecaArmada(peca, a)])
    concreto, k = tracos.pop()
    assert len(tracos) > 40
    dentro = concreto.buffer(-0.025 * k + 1e-6, join_style="mitre")
    assert all(dentro.buffer(1e-6).covers(LineString(t)) for t in tracos)


def test_consolo_na_lateral_da_viga_entra_no_centro_de_gravidade():
    """Retangular 30 × 60 × 7,56: 1,3608 em (3,78; 0,15; 0,30); consolo à esquerda, no topo, com o eixo a 1,50: 0,032 em (0,50; 0,50)
    e a mísula, 0,016 em (0,4333; 0,3333)."""
    from dataclasses import replace
    _e, peca = _viga()
    trecho = replace(peca.trechos[0], s1=7.56, u1=0.30, v1=0.60, area=0.18, contorno=())
    com = replace(peca, trechos=(trecho,), consolos=((1.5, 1.0, 0.0, 0.40, 0.40, 0.20, 0.20),))
    assert com.volume == pytest.approx(1.4088)
    esperado = [(1.3608 * a + 0.032 * b + 0.016 * c) / 1.4088 for a, b, c in
                ((3.78, 1.5, 1.5), (0.15, 0.50, 0.30 + 0.40 / 3), (0.30, 0.50, 0.40 - 0.20 / 3))]
    assert v3.centro_de_gravidade(com) == pytest.approx(esperado, abs=1e-6)
    assert len(v3.linhas(com)) > len(v3.linhas(replace(com, consolos=())))


def test_consolo_da_largura_do_pilar_nao_risca_a_quina():
    """A face da frente do pilar continua na do consolo: a quina da direita para no topo e no fundo dele."""
    peca = peca_de(edificio((MISULA, DIREITA, 0.0, 0.61)))
    x = v3.projecao(peca)(v3.ponto(peca, 0.0, 0.40, 0.0))[0]
    em_pe = [p for p in v3.linhas(peca) if abs(p[0][0] - x) < 1e-6 and abs(p[1][0] - x) < 1e-6]
    esperado = (4.60 - 0.40) * math.cos(v3.ELEVACAO)
    assert _comprimento(em_pe) == pytest.approx(esperado, abs=1e-3)


def test_consolo_em_pilar_redondo_fecha_no_cilindro():
    """Consolo de 20 na frente do cilindro de 50: o topo dele encontra o pilar num arco de corda 20 cm."""
    e = edificio((RETO, -CIMA, 0.0, 0.61))
    for lance in e.pilares[0].lances:
        lance.poligono = [(0.25 * math.cos(k * math.pi / 32), 0.25 * math.sin(k * math.pi / 32)) for k in range(64)]
    c, = v3._consolos(peca_de(e))
    no_topo = [x for x in v3._encontro_com_o_pilar(c, 4.60) if x[0][2] == x[1][2] == c.topo]
    assert _comprimento(no_topo) == pytest.approx(0.5 * math.asin(0.10 / 0.25), abs=1e-3)


def test_consolos_em_faces_vizinhas_mantem_o_canto():
    """Os dois no mesmo nível: o canto entre eles é reentrante e tem linha; a quina do pilar segue inteira."""
    peca = peca_de(edificio((MISULA, DIREITA, 0.0, 0.61), (MISULA, -CIMA, 0.0, 0.61)))
    x = v3.projecao(peca)(v3.ponto(peca, 0.0, 0.40, 0.0))[0]
    assert any(abs(a[0] - x) < 1e-6 and abs(b[0] - x) < 1e-6
               and min(a[1], b[1]) < v3.projecao(peca)(v3.ponto(peca, 3.90, 0.40, 0.0))[1] < max(a[1], b[1])
               for a, b in v3.linhas(peca))


def test_consolo_mais_largo_no_topo_fica_fechado():
    """Consolo de 60 no topo do pilar de 40: a aresta de trás aparece 10 cm de cada lado do pilar."""
    e = edificio((MISULA, DIREITA, 0.0, 0.0))
    MISULA_LARGA = type(MISULA)("CS9", b=0.60, comprimento=0.35, h_ponta=0.2, h_misula=0.15)
    e.familias_consolo.append(MISULA_LARGA)
    e.pavimentos[1].consolos[0].familia_id = MISULA_LARGA.id
    peca = peca_de(e)
    a, b = (v3.projecao(peca)(v3.ponto(peca, 4.60, 0.40, v)) for v in (0.0, 0.40))
    fora = [v3.projecao(peca)(v3.ponto(peca, 4.60, 0.40, v)) for v in (-0.10, 0.50)]
    linhas = v3.linhas(peca)

    def tem(p, q):
        return any({tuple(round(x, 3) for x in y) for y in linha} == {tuple(round(x, 3) for x in y) for y in (p, q)}
                   for linha in linhas)
    assert tem(fora[0], a) and tem(b, fora[1]) and not tem(a, b)


@pytest.mark.parametrize("graus", (-40.0, -60.0))
def test_consolo_obliquo_fecha_dos_dois_lados(graus):
    """As duas laterais entram na face do pilar com uma linha em pé cada."""
    c, = v3._consolos(peca_de(edificio((RETO, math.radians(graus), 0.0, 0.61))))
    em_pe = [x for x in v3._encontro_com_o_pilar(c, 4.60) if math.dist(x[0][:2], x[1][:2]) < 1e-6]
    assert len(em_pe) == 2


def test_topo_do_consolo_continua_o_da_viga():
    """Consolo de 40 no topo da lateral: a aresta do topo da viga para nele."""
    from dataclasses import replace
    _e, peca = _viga()
    com = replace(peca, consolos=((1.5, -1.0, 0.0, 0.40, 0.40, 0.20, 0.20),))
    p = v3.projecao(com)(v3.ponto(com, 1.5, 0.0, 0.70))

    def passa(q):
        return any(math.isclose(math.dist(a, p) + math.dist(p, b), math.dist(a, b), abs_tol=1e-6) for a, b in v3.linhas(q))
    assert passa(peca) and not passa(com)


def test_consolo_embaixo_da_mesa_mantem_a_aresta():
    """T de 40 × 60 com a mesa de 10: o consolo que começa no fundo da mesa não continua face nenhuma."""
    from types import SimpleNamespace
    t = SimpleNamespace(poligono=((0.14, 0.0), (0.26, 0.0), (0.26, 0.5), (0.40, 0.5), (0.40, 0.6), (0.0, 0.6), (0.0, 0.5), (0.14, 0.5)))
    assert v3._topo_continua(t, 0.0, -1.0, 0.60) and v3._topo_continua(t, 0.40, 1.0, 0.60)
    assert not v3._topo_continua(t, 0.0, -1.0, 0.50) and not v3._topo_continua(t, 0.40, 1.0, 0.45)
