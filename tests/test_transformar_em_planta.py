"""Revisão de 26/12/2026: mover, copiar, girar e espelhar levam tudo o que o elemento guarda em coordenadas da planta.

Oráculo: a coordenada esperada sai de contas de cabeça. Girar 90° em volta da origem leva (x, y) a (−y, x); espelhar pela
reta x = 0 leva a (−x, y).
"""
import copy
import math

import pytest

from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import protensao_lajes as pl
from estructo.modelo.formas_nervura import FormaNervura
from estructo.modelo.piscinas import Piscina
from tests.test_elementos_fisicos import _modelo, _pav

RETANGULO = [(1.0, 2.0), (3.0, 2.0), (3.0, 5.0), (1.0, 5.0)]
CAPITEL = [(1.0, 2.0), (1.5, 2.0), (1.5, 2.5), (1.0, 2.5)]


def _laje(**campos):
    return el.Laje("L9", contorno=list(RETANGULO), **campos)


def _nervurada():
    n = el.NervuraLaje(forma=FormaNervura(), capa=0.05, angulo=30.0, vazios=[el.VazioLaje((2.0, 3.0), 0.4, 0.0)],
                       capiteis=[list(CAPITEL)], justapostas=[el.VigotasJustapostas((1.0, 3.0), (3.0, 3.0), 2)])
    return _laje(tipo="Nervurada", nervura=n)


def _girar(o):
    cmd._girar_objeto(o, (0.0, 0.0), math.pi / 2)
    return o


def _espelhar(o):
    cmd._espelhar_objeto(o, (0.0, 0.0), (0.0, 1.0))
    return o


def _mover(o):
    cmd._transladar(o, 10.0, 20.0)
    return o


CASOS = [(_mover, lambda x, y: (x + 10.0, y + 20.0)), (_girar, lambda x, y: (-y, x)), (_espelhar, lambda x, y: (-x, y))]


def _perto(pontos, esperados):
    assert [c for p in pontos for c in p] == pytest.approx([c for p in esperados for c in p], abs=1e-9)


@pytest.mark.parametrize("comando,ponto", CASOS)
def test_capitel_e_borda_articulada_da_macica(comando, ponto):
    laje = comando(_laje(capiteis_macica=[list(CAPITEL)], espessura_capitel=0.3, bordas_articuladas=[[(1.0, 2.0), (3.0, 2.0)]],
                         bordas_livres=[[(1.0, 2.0), (3.0, 2.0)]]))
    _perto(laje.capiteis_macica[0], [ponto(*p) for p in CAPITEL])
    _perto(laje.bordas_articuladas[0], [ponto(1.0, 2.0), ponto(3.0, 2.0)])
    _perto(laje.bordas_livres[0], [ponto(1.0, 2.0), ponto(3.0, 2.0)])


@pytest.mark.parametrize("comando,ponto,angulo", [(*c, a) for c, a in zip(CASOS, (30.0, 120.0, 150.0))])
def test_enchimentos_capiteis_e_vigotas_da_nervurada(comando, ponto, angulo):
    """Direção da fôrma a 30° de x: girada de 90° fica a 120°; espelhada em x = 0, (cos 30°, sen 30°) vira
    (−cos 30°, sen 30°), a 150°. A medida do bloco cortado é na fôrma e não muda."""
    n = comando(_nervurada()).nervura
    _perto([n.vazios[0].centro], [ponto(2.0, 3.0)])
    assert (n.vazios[0].medida_x, n.vazios[0].medida_y) == (0.4, 0.0)
    _perto(n.capiteis[0], [ponto(*p) for p in CAPITEL])
    _perto([n.justapostas[0].inicio, n.justapostas[0].fim], [ponto(1.0, 3.0), ponto(3.0, 3.0)])
    assert n.angulo == pytest.approx(angulo)


FAIXAS = [{"chave": "x", "t0": 2.5, "t1": 4.0, "a0": 1.0, "a1": 3.0, "bitola": 8.0, "s": 0.15},
          {"chave": "x0", "t0": 2.0, "t1": 5.0, "a0": 0.5, "a1": 1.75}]


@pytest.mark.parametrize("comando,esperadas", [
    (_mover, [("x", 22.5, 24.0, 11.0, 13.0), ("x0", 22.0, 25.0, 10.5, 11.75)]),
    # girada: barras ao longo de x (x de 1 a 3, y de 2,5 a 4) passam a correr em y (y de 1 a 3, x de −4 a −2,5); o lado x0 vai para y0
    (_girar, [("y", -4.0, -2.5, 1.0, 3.0), ("y0", -5.0, -2.0, 0.5, 1.75)]),
    (_espelhar, [("x", 2.5, 4.0, -3.0, -1.0), ("x1", 2.0, 5.0, -1.75, -0.5)])])
def test_faixas_editadas_andam_com_a_laje(comando, esperadas):
    laje = comando(_laje(faixas_editadas=copy.deepcopy(FAIXAS)))
    assert [e["chave"] for e in laje.faixas_editadas] == [q[0] for q in esperadas]
    for e, q in zip(laje.faixas_editadas, esperadas):
        assert (e["t0"], e["t1"], e["a0"], e["a1"]) == pytest.approx(q[1:])
    assert laje.faixas_editadas[0]["bitola"] == 8.0 and laje.faixas_editadas[0]["s"] == 0.15


def test_faixas_editadas_saem_no_giro_obliquo():
    """A faixa é paralela aos eixos da planta: fora de 90° em 90°, a laje volta às faixas automáticas."""
    laje = _laje(faixas_editadas=copy.deepcopy(FAIXAS))
    cmd._girar_objeto(laje, (0.0, 0.0), math.radians(30))
    assert laje.faixas_editadas == []


def test_molas_horizontais_do_radier_trocam_de_eixo():
    assert _girar(_laje(base_elastica_horizontal=[100.0, 300.0])).base_elastica_horizontal == [300.0, 100.0]
    assert _espelhar(_laje(base_elastica_horizontal=[100.0, 300.0])).base_elastica_horizontal == [100.0, 300.0]


@pytest.mark.parametrize("comando,ponto", CASOS)
def test_protensao_da_laje(comando, ponto):
    linha = [(1.0, 2.0), (3.0, 2.0)]
    rpu = comando(pl.RegiaoProtensaoUniforme(pontos=list(linha), hiperestatico_calculado=True))
    _perto(rpu.pontos, [ponto(*p) for p in linha])
    assert not rpu.hiperestatico_calculado
    rte = comando(pl.RegiaoTransferenciaEsforcos(contorno=list(RETANGULO), angulo_projecao=15.0))
    _perto(rte.contorno, [ponto(*p) for p in RETANGULO])
    assert rte.angulo_projecao == (-15.0 if comando is _espelhar else 15.0)      # o giro medido da perpendicular à RPU
    for classe in (pl.CaboLaje, pl.LinhaCotagemCabos):
        _perto(comando(classe(pontos=list(linha))).pontos, [ponto(*p) for p in linha])


@pytest.mark.parametrize("comando,ponto", CASOS)
def test_inspecao_e_cortes_do_reservatorio(comando, ponto):
    pis = comando(Piscina(aberturas=[{"x": 2.0, "y": 3.0, "lx": 0.6, "ly": 0.8}], cortes=[{"nome": "A", "p0": [1.0, 3.0], "p1": [3.0, 3.0]}]))
    a = pis.aberturas[0]
    _perto([(a["x"], a["y"])], [ponto(2.0, 3.0)])
    assert (a["lx"], a["ly"]) == ((0.8, 0.6) if comando is _girar else (0.6, 0.8))
    _perto([pis.cortes[0]["p0"], pis.cortes[0]["p1"]], [ponto(1.0, 3.0), ponto(3.0, 3.0)])


def test_direcao_do_trafego_no_impacto():
    assert _girar(el.ImpactoPilar("p", angulo=30.0)).angulo == pytest.approx(120.0)
    assert _espelhar(el.ImpactoPilar("p", angulo=30.0)).angulo == pytest.approx(150.0)
    assert _mover(el.ImpactoPilar("p", angulo=30.0)).angulo == 30.0


@pytest.fixture
def edificio_com_furo():
    e = _modelo()
    pav = _pav(e, "Tipo")
    viga = pav.vigas[0]
    furo = el.FuroViga("F1", viga_id=viga.id, posicao=1.0)
    pav.furos_viga.append(furo)
    return e, viga, furo


def _no_eixo(viga, s):
    (x0, y0), (x1, y1) = viga.pontos[0], viga.pontos[-1]
    c = math.dist((x0, y0), (x1, y1))
    return x0 + (x1 - x0) * s / c, y0 + (y1 - y0) * s / c


@pytest.mark.parametrize("escolhe_o_furo", [False, True])
def test_furo_fica_no_lugar_da_viga_espelhada(edificio_com_furo, escolhe_o_furo):
    """A viga espelhada guarda os pontos na ordem inversa: o furo a 1 m da ponta esquerda fica a 1 m da ponta espelhada dela."""
    e, viga, furo = edificio_com_furo
    x, y = _no_eixo(viga, 1.0)
    ids = [viga.id, *([furo.id] if escolhe_o_furo else [])]
    cmd.aplicar(e, cmd.espelhar(e, ids, (0.0, 0.0), (0.0, 1.0), apagar_originais=True))
    assert _no_eixo(viga, furo.posicao) == pytest.approx((-x, y))


def test_furo_copiado_com_a_viga_vai_para_a_copia(edificio_com_furo):
    e, viga, furo = edificio_com_furo
    x, y = _no_eixo(viga, 1.0)
    for dif, esperado in ((cmd.copiar(e, [viga.id, furo.id], 0.0, 30.0), (x, y + 30.0)),
                          (cmd.espelhar(e, [viga.id, furo.id], (0.0, 0.0), (0.0, 1.0)), (-x, y))):
        nova = next(q.objeto for q in dif.criados if q.tipo == "Viga")
        novo = next(q.objeto for q in dif.criados if q.tipo == "FuroViga")
        assert novo.viga_id == nova.id
        assert _no_eixo(nova, novo.posicao) == pytest.approx(esperado)


def test_copia_liga_o_que_foi_copiado_junto():
    e = _modelo()
    pav = _pav(e, "Tipo")
    pilar = e.pilares[0]
    impacto, laje = el.ImpactoPilar(pilar.id), pav.lajes[0]
    piscina = Piscina(lajes=[laje.id])
    rpu = pl.RegiaoProtensaoUniforme(pontos=[(0.0, 0.0), (1.0, 0.0)])
    cabo = pl.CaboLaje(rpu_id=rpu.id, pontos=[(0.0, 0.0), (1.0, 0.0)])
    pav.impactos_pilar.append(impacto)
    pav.piscinas.append(piscina)
    pav.rpus.append(rpu)
    pav.cabos_laje.append(cabo)
    novos = {q.tipo: q.objeto for q in cmd.copiar(e, [pilar.id, impacto.id, laje.id, piscina.id, rpu.id, cabo.id], 30.0, 0.0).criados}
    assert novos["ImpactoPilar"].pilar_id == novos["Pilar"].id
    assert novos["Piscina"].lajes == [novos["Laje"].id]
    assert novos["CaboLaje"].rpu_id == novos["RegiaoProtensaoUniforme"].id


def test_excecao_da_repeticao_tambem_anda():
    """Na 2ª repetição a laje tem outras faixas: elas andam junto."""
    laje = _laje(excecoes={"p:2": {"faixas_editadas": copy.deepcopy(FAIXAS), "capiteis_macica": [list(CAPITEL)]}})
    cmd._excecoes_junto(laje, lambda o: cmd._transladar(o, 10.0, 20.0))
    assert laje.excecoes["p:2"]["faixas_editadas"][0]["t0"] == pytest.approx(22.5)
    _perto(laje.excecoes["p:2"]["capiteis_macica"][0], [(x + 10.0, y + 20.0) for x, y in CAPITEL])


def test_transformacao_global_leva_as_faixas():
    e = _modelo()
    laje = _pav(e, "Tipo").lajes[0]
    laje.faixas_editadas = copy.deepcopy(FAIXAS)
    cmd.aplicar(e, cmd.transformar_edificio(e, 10.0, 20.0))
    assert laje.faixas_editadas[0]["t0"] == pytest.approx(22.5)
