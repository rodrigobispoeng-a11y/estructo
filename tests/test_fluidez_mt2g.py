"""MT.2g: laje alveolar, chapas da fabricação e «Peças e conjuntos» sem contas repetidas. Oráculo: a mesma conta feita do zero ou à mão."""
from __future__ import annotations

import copy
import itertools

import numpy as np
import pytest
from test_alveolar_fluidez_mt2 import obra  # noqa: F401  (fixture)

from estructo import planta as pl
from estructo.aco import nos_tipicos as nt
from estructo.modelo import alveolares as al
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import pecas_alveolares as pp
from estructo.modelo import pecas_soldadas as ps


# --- planta -------------------------------------------------------------------------------------------------------------
def _obstaculos(figuras) -> list:
    return [(f.tipo, f.elemento_id, f.contornos) for f in figuras if f.camada == "ativo" and f.tipo in ("Muro", "Viga", "Pilar")]


def test_obstaculos_sao_os_da_planta_inteira(obra):  # noqa: F811
    e, pav, h = obra
    pl._VIGAS_GUARDADAS.clear()
    for dif in (None, lambda: al.alterar(e, [x.id for x in pav.lajes], capa=0.08), lambda: cm.mover(e, [pav.vigas[1].id], 0.2, 0.0),
                lambda: cm.apagar(e, [pav.vigas[3].id])):
        if dif:
            h.executar(dif())
        aqui = _obstaculos(pl.figuras_dos_obstaculos(e, pav))
        pl._VIGAS_GUARDADAS.clear()
        assert aqui == _obstaculos(pl.figuras_da_planta(e, pav.id, "Nenhum")) != []


def test_a_capa_nova_nao_refaz_as_vigas(obra, monkeypatch):  # noqa: F811
    e, pav, h = obra
    pl.figuras_da_planta(e, pav.id, "Nenhum")
    feitas, original = [], pl._vigas_da_planta
    monkeypatch.delenv("ESTRUCTO_CONFERIR_PLANTA", raising=False)
    monkeypatch.setattr(pl, "_vigas_da_planta", lambda *a, **k: feitas.append(1) or original(*a, **k))
    h.executar(al.alterar(e, [x.id for x in pav.lajes], capa=0.08))
    assert not feitas
    assert {x.nervura.capa for x in pav.lajes} == {0.08}


def test_planta_dos_paineis_le_o_pavimento_uma_vez(obra, monkeypatch):  # noqa: F811
    e, pav, _h = obra
    lidas, original = [], al.PlantaLida.__init__
    monkeypatch.setattr(al.PlantaLida, "__init__", lambda self, *a: lidas.append(1) or original(self, *a))
    linhas = pl.paineis_do_pavimento(e, pav.id)
    assert len(lidas) == 1 and [x[0] for x in linhas] == [x.id for x in pav.lajes]
    for laje, (_i, _linhas, rotulos) in zip(pav.lajes, linhas):
        for q, (_nome, ponto, _giro) in zip(laje.nervura.paineis, rotulos, strict=True):
            a, b = al.medidas(q, laje.nervura.angulo).eixo
            assert ponto == (a[0] + (b[0] - a[0]) / 4, a[1] + (b[1] - a[1]) / 4)


# --- modelo -------------------------------------------------------------------------------------------------------------
def test_capa_nova_fica_com_os_ajustes_e_nao_toca_na_laje_de_antes(obra):  # noqa: F811
    e, pav, h = obra
    antes = copy.deepcopy(pav.lajes)
    dif = al.alterar(e, [x.id for x in pav.lajes], capa=0.08)
    assert pav.lajes == antes
    assert [x.antes for x in dif.alterados] == antes
    h.executar(dif)
    assert [x.nervura.paineis for x in pav.lajes] == [x.nervura.paineis for x in antes]
    h.desfazer()
    assert pav.lajes == antes


def test_copia_da_laje_nao_divide_nada_com_a_original(obra):  # noqa: F811
    _e, pav, _h = obra
    laje = pav.lajes[0]
    nova = copy.deepcopy(laje)
    assert nova == laje and type(nova) is el.Laje
    a, b = laje.nervura, nova.nervura
    assert a.forma is not b.forma and a.painel.contorno is not b.painel.contorno and a.paineis[0].contorno is not b.paineis[0].contorno
    nova.contorno.append((0.0, 0.0))
    b.paineis[0].contorno.pop()
    assert nova != laje and len(laje.contorno) == 4


@pytest.mark.parametrize(("contorno", "vale"), [
    ([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0)], True),
    ([(0, 0), (1, 0), (1, 1)], True),
    ([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0]], True),
    ([(0.0, 0.0), (1.0, 0.0)], False),
    ([(0.0, 0.0), (1.0, float("nan")), (1.0, 1.0)], False),
    ([(0.0, 0.0), (1.0, 0.0, 2.0), (1.0, 1.0)], False),
    ([(0.0, 0.0), (1.0, 1.0), (1.0, 0.0), (0.0, 1.0)], False),                   # os lados se cruzam
    (((0.0, 0.0), (1.0, 0.0), (1.0, 1.0)), False),                               # o modelo guarda lista
    (None, False)])
def test_contorno_do_painel(contorno, vale):
    assert el._contorno_valido(contorno) is vale
    assert el._contorno_valido(contorno) is vale                                 # e outra vez, já guardado


def test_a_secao_simetrica_junta_o_painel_girado():
    s = al.secao_por_medidas("T", 1.20, 0.20, 6, 0.15, 0.14)
    _nome, _fab, contorno, alveolos = pp._da_secao(s)
    assert pp._simetrica(contorno, alveolos)
    assert not pp._simetrica(contorno, alveolos[:-1])


# --- chapas -------------------------------------------------------------------------------------------------------------
def _chapa(origem, u, v, lado=0.2, espessura=20.0):
    q = lado / 2
    return ps.ChapaMetalica(contorno=[(-q, -q), (q, -q), (q, q), (-q, q)], origem=tuple(origem), u=tuple(u), v=tuple(v), espessura=espessura)


def _separadas(a, b) -> bool:
    """O teorema do eixo separador na forma mais longa: todas as faces e arestas dos dois, uma a uma."""
    corpos = []
    for c in (a, b):
        m = len(c.contorno)
        p = [np.array(c.ponto(x, y, z)) for z in c.faixa for x, y in c.contorno]
        corpos.append((p, [np.array(c.normal), *(p[(k + 1) % m] - p[k] for k in range(m))]))
    eixos = [np.cross(q[0], x) for _p, q in corpos for x in q[1:]] + [q[0] for _p, q in corpos]
    eixos += [np.cross(x, y) for x, y in itertools.product(corpos[0][1], corpos[1][1])]
    for n in eixos:
        t = float(np.linalg.norm(n))
        if t <= 1e-6:
            continue
        pa, pb = ([float(x @ n) / t for x in p] for p, _q in corpos)
        if min(max(pa), max(pb)) - max(min(pa), min(pb)) <= nt.ENCOSTA:
            return True
    return False


def test_chapas_que_se_atravessam():
    """Cruzadas no meio, afastadas, encostadas de face e 300 posições ao acaso contra a conta longa."""
    x, y, z = np.eye(3)
    a = _chapa((0, 0, 0), x, y)
    bate = lambda c: nt._convexos_se_atravessam(nt._da_chapa(a), nt._da_chapa(c))  # noqa: E731
    assert bate(_chapa((0, 0, 0), x, z)) and bate(_chapa((0.05, 0, 0), y, z))
    assert not bate(_chapa((0.5, 0, 0), x, z)) and not bate(_chapa((0, 0, 0.02), x, y))
    r, vistos = np.random.default_rng(7), set()
    for _k in range(300):
        m, _t = np.linalg.qr(r.normal(size=(3, 3)))
        c = _chapa(r.uniform(-0.15, 0.15, 3), m[:, 0], m[:, 1])
        assert bate(c) is not _separadas(a, c)
        vistos.add(bate(c))
    assert vistos == {True, False}


def test_chapa_mudada_no_lugar_e_lida_de_novo():
    x, y, _z = np.eye(3)
    m = object.__new__(nt._Montagem)
    m._postas = {}
    c = _chapa((0, 0, 0), x, y)
    assert m._posta(c) is m._posta(c)
    c.contorno[0] = (-0.5, -0.1)
    assert m._posta(c).menor[0] == pytest.approx(-0.5)


# --- telas --------------------------------------------------------------------------------------------------------------
def test_pecas_e_conjuntos_aparece_antes_da_lista(qtbot):
    from test_pecas_soldadas_met25 import _galpao

    from estructo_ui.janelas.pecas_soldadas import JanelaPecasEConjuntos
    projeto, e = _galpao()
    pronta = JanelaPecasEConjuntos(projeto, e, lambda d: True)
    j = JanelaPecasEConjuntos(projeto, e, lambda d: True, depois_do_quadro=True)
    sem_tela = JanelaPecasEConjuntos(projeto, e, lambda d: True, depois_do_quadro=True)
    for w in (pronta, j, sem_tela):
        qtbot.addWidget(w)
    assert j._falta_ler and not pronta._falta_ler
    sem_tela.verificar()                                                  # pedida antes do primeiro quadro: lê a lista na hora
    assert not sem_tela._falta_ler and repr(sem_tela.quadro) == repr(pronta.quadro)
    quadros, pintar = [], j.paintEvent
    j.paintEvent = lambda ev: (quadros.append(j._falta_ler), pintar(ev))
    j.show()
    qtbot.waitUntil(lambda: not j._falta_ler, timeout=5000)
    assert quadros[0]                                                     # o primeiro quadro saiu antes da lista
    assert repr(j.quadro) == repr(pronta.quadro)


def test_capa_nova_em_duas_etapas_da_a_planta_inteira(qtbot, obra, monkeypatch):  # noqa: F811
    from test_duas_etapas_iu_f105 import _igual_a_inteira

    from estructo_ui.planta import VistaPlanta
    monkeypatch.setattr(VistaPlanta, "redesenho_em_duas_etapas", True)
    e, pav, h = obra
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(900, 600)
    vista.show()
    qtbot.waitExposed(vista)
    vista.carregar(e, pav.id)
    vista.enquadrar()
    laje = pav.lajes[1]
    dif = al.alterar(e, [laje.id], capa=0.08)
    h.executar(dif)
    vista.aplicar(dif)
    assert vista._etapa2_pendente and vista._cores_fixas is None
    assert [i for i in vista.cena.items() if i.isVisible() and hasattr(i, "text") and "h=20+8" in i.text()]          # o título novo já no 1º quadro
    qtbot.waitUntil(lambda: not vista._etapa2_pendente, timeout=3000)
    _igual_a_inteira(vista)
