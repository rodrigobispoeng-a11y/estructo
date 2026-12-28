"""AS.2s: a peça que muda muito de comprimento de uma revisão do IFC para a outra continua a mesma, com as cargas e as articulações do usuário. Os arquivos são
sintéticos e o que se espera de cada barra está escrito à mão."""
from __future__ import annotations

import math

import ifc_metalico_sintetico as si
import numpy as np
import pytest
import test_ifc_revisado_as2d as t2d
from test_barras_do_ifc_as2i import L40, U150, Y, _cantoneira, _ler, _peca, _pilares, _resolver, _u
from test_ifc_advance_as2e import _Advance, _gravar
from test_ifc_pecas_soldadas_as2m import _soldar
from test_ifc_revisado_ponta_as2q import _executar

from estructo.aplicacoes import revisar_ifc as ri
from estructo.bim import leitura_aco_ifc as la
from estructo.modelo import cargas_3d as c3
from estructo.modelo import comandos as cm

FORA, COMECO, DIVIDIU, SAEM = "além do fim novo", "pelo começo", "dividiu", "saem do edifício"


def _arquivo(*barras, y=0.0, z=3000.0, pilares=(0.0, 4000.0, 6000.0)):
    """Os pilares e um U 150 de `p` a `q` (mm, em x) para cada barra."""
    a = _Advance()
    _pilares(a, *((x, w) for x in pilares for w in (0.0, 4000.0)))
    for p, q in barras:
        _peca(a, U150, _u(), (p, y, z), (q, y, z), Y)
    return a


def _dono(b, onde=(1.0,)):
    b.cargas_3d = [c3.CargaNaBarra(c3.CONCENTRADA, 10.0, inicio=x, natureza="Variável") for x in onde]
    b.articulada_inicio = True
    return b


def _revisar(e, tmp_path, a, onde=None):
    r = ri.revisar(e, la.ler_sem_marcas(_gravar(a, tmp_path, "r1.ifc")), onde or ri.Encaixe(1.0))
    return r, _executar(e, r.diferenca())


def _avisos(r) -> set[str]:
    return {t for t in (FORA, COMECO, DIVIDIU, SAEM) if any(t in x for x in r.avisos)}


@pytest.mark.parametrize("de, para, avisos", [
    ((110, 5890), (110, 3890), set()), ((110, 5890), (110, 2000), set()), ((110, 2000), (110, 5890), set()), ((110, 1500), (110, 5890), set()),
    ((110, 5890), (2110, 5890), {COMECO}), ((2110, 5890), (110, 5890), {COMECO}), ((110, 5890), (110, 900), {FORA}), ((110, 7400), (4110, 5890), {COMECO})])
def test_a_barra_continua_com_as_cargas(tmp_path, de, para, avisos):
    e, _a = _ler(_arquivo(de), tmp_path)
    b, = e.barras_metalicas
    _dono(b)
    r, e = _revisar(e, tmp_path, _arquivo(para))
    nova, = e.barras_metalicas
    assert (nova.id, nova.nome, nova.articulada_inicio, nova.articulada_fim) == (b.id, b.nome, True, False) and [c.inicio for c in nova.cargas_3d] == [1.0]
    x = [nova.inicio[0], nova.fim[0]]
    assert all(min(abs(v - q) for q in (p / 1000, 0.0, 4.0, 6.0)) < 0.003 and abs(v - p / 1000) < 0.12 for v, p in zip(x, para)) and _avisos(r) == avisos
    r, _e = _revisar(e, tmp_path, _arquivo(para))
    assert not r.refazem and not _avisos(r)


def test_a_reacao_da_barra_encurtada_leva_a_carga(tmp_path):
    """10 kN a 1 m do começo: com o vão de 6 m, 10 × 5/6 = 8,33 kN no pilar de x = 0; encurtada para 4 m, 10 × 3/4 = 7,50 kN."""
    e, _a = _ler(_arquivo((110, 5890), pilares=(0.0, 6000.0)), tmp_path)
    b = e.barras_metalicas[0]
    b.cargas_3d = [c3.CargaNaBarra(c3.CONCENTRADA, 10.0, inicio=1.0, natureza="Variável")]
    b.articulada_inicio = b.articulada_fim = True

    def no_primeiro(e) -> float:
        return max(q[2] for q in _resolver(e, "Variável")[1].reacoes.values())
    assert no_primeiro(e) == pytest.approx(50 / 6, abs=0.01)
    _r, e = _revisar(e, tmp_path, _arquivo((110, 3890), pilares=(0.0, 4000.0)))
    assert no_primeiro(e) == pytest.approx(7.5, abs=0.01)


@pytest.mark.parametrize("trechos, fica", [(((110, 2990), (3010, 5890)), 0.0), (((110, 3990), (4010, 5890)), 0.0), (((110, 1990), (2010, 5890)), 6.0)])
def test_a_barra_dividida_no_arquivo_avisa(tmp_path, trechos, fica):
    e, _a = _ler(_arquivo((110, 5890)), tmp_path)
    b = _dono(e.barras_metalicas[0])
    b.cargas_3d = [c3.CargaNaBarra(c3.UNIFORME, 2.0, natureza="Variável")]
    r, e = _revisar(e, tmp_path, _arquivo(*trechos))
    assert len(e.barras_metalicas) == 2 and _avisos(r) == {DIVIDIU} and r.mudancas
    era, = (x for x in e.barras_metalicas if x.id == b.id)
    assert fica in (era.inicio[0], era.fim[0]) and len(era.cargas_3d) == 1 and not next(x for x in e.barras_metalicas if x.id != b.id).cargas_3d


@pytest.mark.parametrize("folga", [0, 1, 10, 60])
@pytest.mark.parametrize("de, para, lugar", [
    (((110, 5890),), ((110, 4400), (4420, 5890)), {0: 0}), (((110, 5890),), ((110, 1500), (1520, 5890)), {0: 1}),
    (((110, 3990),), ((110, 2990), (3010, 3990)), {0: 0}), (((110, 4700), (4710, 5890)), ((110, 5890),), {0: 0})])
def test_a_ponta_que_anda_um_pouco_nao_troca_o_trecho(tmp_path, folga, de, para, lugar):
    """Continua o trecho mais comprido, mesmo que o arquivo tenha andado `folga` mm com a primeira ponta. `lugar`: {barra de antes: trecho de agora}."""
    def em_ordem(e):
        return [b.id for b in sorted(e.barras_metalicas, key=lambda b: b.inicio[0] + b.fim[0])]
    e, _a = _ler(_arquivo(*de), tmp_path)
    eram = em_ordem(e)
    for b in e.barras_metalicas:
        _dono(b)
    _r, e = _revisar(e, tmp_path, _arquivo((para[0][0] + folga, para[0][1]), *para[1:]))
    sao = em_ordem(e)
    assert {k: sao.index(i) for k, i in enumerate(eram) if i in sao} == lugar


@pytest.mark.parametrize("corte", [3000, 4500])
def test_a_vizinha_que_toma_o_trecho_avisa(tmp_path, corte):
    e, _a = _ler(_arquivo((110, 5890), (5910, 7900)), tmp_path)
    for b in e.barras_metalicas:
        b.cargas_3d = [c3.CargaNaBarra(c3.UNIFORME, 2.0, natureza="Variável")]
    a, = (b for b in e.barras_metalicas if min(b.inicio[0], b.fim[0]) < 1)
    r, _e = _revisar(e, tmp_path, _arquivo((110, corte - 10), (corte + 10, 7900)))
    assert any(DIVIDIU in x and a.nome in x for x in r.avisos)


def test_a_dupla_que_encurta_uma_so_nao_e_divisao(tmp_path):
    def arquivo(fim):
        a = _arquivo((110, 5890))
        _peca(a, U150, _u(), (110.0, 40.0, 3000.0), (fim, 40.0, 3000.0), Y)
        return a
    e, _a = _ler(arquivo(5890.0), tmp_path)
    for b in e.barras_metalicas:
        _dono(b)
    r, e = _revisar(e, tmp_path, arquivo(3890.0))
    assert not _avisos(r) and all(b.cargas_3d for b in e.barras_metalicas)


@pytest.mark.parametrize("invertida", [False, True])
@pytest.mark.parametrize("lado", [30.0, 40.0])
@pytest.mark.parametrize("fins", [(3000.0, 3000.0), (3000.0, 3010.0), (3000.0, 4000.0), (4000.0, 3000.0), (None, 3000.0), (3000.0, None)])
def test_as_duas_da_dupla_encurtam_cada_uma_na_linha_dela(tmp_path, fins, lado, invertida):
    def arquivo(fins, ordem=1):
        a = _arquivo()
        for y, fim in [*zip((0.0, lado), fins)][::ordem]:
            if fim:
                _peca(a, U150, _u(), (110.0, y, 3000.0), (fim, y, 3000.0), Y)
        return a

    def das_linhas(e, d):
        return {i: round(x.origem[1]) for p in d.pecas for x in p.lugares for i in x.elementos if i in {b.id for b in e.barras_metalicas}}
    e, _a = _ler(arquivo((5890.0, 5890.0)), tmp_path)
    eram = das_linhas(e, e.detalhamentos_metalicos[0])
    assert sorted(eram.values()) == [0, lado]
    _r, e = _revisar(e, tmp_path, arquivo(fins, -1 if invertida else 1))
    sao = das_linhas(e, e.detalhamentos_metalicos[0])
    assert len(sao) == sum(f is not None for f in fins) and all(eram[i] == y for i, y in sao.items())


@pytest.mark.parametrize("andou", [60.0, 100.0])
def test_a_que_andou_de_lado_nao_perde_para_a_curta_no_lugar_dela(tmp_path, andou):
    e, _a = _ler(_arquivo((110, 5890)), tmp_path)
    b = _dono(e.barras_metalicas[0])
    a = _arquivo((110, 1500))
    _peca(a, U150, _u(), (110.0, andou, 3000.0), (5890.0, andou, 3000.0), Y)
    _r, e = _revisar(e, tmp_path, a)
    assert max(e.barras_metalicas, key=lambda x: x.comprimento).id == b.id


def test_sem_carga_a_divisao_nao_avisa(tmp_path):
    e, _a = _ler(_arquivo((110, 5890)), tmp_path)
    r, _e = _revisar(e, tmp_path, _arquivo((110, 2990), (3010, 5890)))
    assert not _avisos(r)


def test_duas_barras_que_viram_uma(tmp_path):
    e, _a = _ler(_arquivo((110, 1990), (2010, 5890)), tmp_path)
    curta, longa = sorted(e.barras_metalicas, key=lambda b: b.comprimento)
    _dono(curta), _dono(longa)
    r, e = _revisar(e, tmp_path, _arquivo((110, 5890)))
    b, = e.barras_metalicas
    assert b.id == longa.id and any(SAEM in x and curta.nome in x for x in r.avisos)


def test_a_vizinha_e_a_paralela_nao_se_confundem(tmp_path):
    """A barra que sai não vira a do vão seguinte, que só encosta nela, nem a da outra fila ou da outra altura."""
    for k, (para, onde) in enumerate([((4010, 5890), {}), ((110, 3000), {"y": 200.0}), ((110, 1500), {"z": 3300.0})]):
        (tmp_path / str(k)).mkdir()
        e, _a = _ler(_arquivo((110, 3990)), tmp_path / str(k))
        b = _dono(e.barras_metalicas[0])
        r, e = _revisar(e, tmp_path / str(k), _arquivo(para, **onde))
        assert b.id not in {x.id for x in e.barras_metalicas} and SAEM in _avisos(r)


def _por_lugar(e) -> list[str]:
    """Os ids: a do segundo vão, a longa da fila vizinha e a do primeiro vão, a mais curta das que começam no pilar."""
    return [b.id for b in sorted(e.barras_metalicas, key=lambda b: (-min(b.inicio[0], b.fim[0]), -b.comprimento))]


def test_cada_barra_da_fila_encurta_no_lugar_dela(tmp_path):
    """Terças em linha, uma encostada na outra, e a da fila vizinha a 80 mm."""
    def arquivo(corta):
        a = _arquivo((110, 2990 - corta), (3010, 5890 - corta))
        _peca(a, U150, _u(), (110.0, 80.0, 3000.0), (5890.0 - 2 * corta, 80.0, 3000.0), Y)
        return a
    e, _a = _ler(arquivo(0), tmp_path)
    eram = _por_lugar(e)
    _r, e = _revisar(e, tmp_path, arquivo(1700))
    assert _por_lugar(e) == eram and len(set(eram)) == 3


@pytest.mark.parametrize("giro", [0.0, 0.4, math.pi])
def test_a_trelica_soldada_encurtada_num_edificio_girado(tmp_path, giro):
    def arquivo(fim, ds):
        a = _Advance()
        _pilares(a, (0.0, 0.0), (6000.0, 0.0))
        ps = [_peca(a, U150, _u(), (110.0, 0.0, z), (fim, 0.0, z), Y, nome) for z, nome in ((2500.0, "Truss_FW_Lower"), (3500.0, "Truss_FW_Upper"))]
        d = np.array([1.0, 0.0, 1.0]) / math.sqrt(2)
        ps += [_peca(a, L40, _cantoneira(), np.array([x, 45.0, 2500.0]) + 80 * d, np.array([x + 1000, 45.0, 3500.0]) - 80 * d, Y, "Truss_DiagonalElement#1") for x in ds]
        _soldar(a, "TR1", ps)
        return a
    e, _a = _ler(arquivo(5890.0, (1000.0, 4000.0)), tmp_path)
    for b in e.barras_metalicas:
        _dono(b, (0.5,))
    ficam = {b.id for b in e.barras_metalicas if min(b.inicio[0], b.fim[0]) < 3.0}
    if giro:
        e = _executar(e, cm.transformar_edificio(e, 0.0, 0.0, giro))
    _r, e = _revisar(e, tmp_path, arquivo(2890.0, (1000.0,)), ri.Encaixe(1.0, giro))
    assert {b.id for b in e.barras_metalicas} == ficam and len(ficam) == 3 and all(b.cargas_3d for b in e.barras_metalicas)


def _viga(vao):
    def monta(a):
        for x in {0.0, 4000.0 if vao < si.VAO else 0.0, float(si.VAO)}:
            t2d._pilar(a, x, 0.0)
        t2d._viga(a, 0.0, 0.0, "OB-VG1", vao=vao)
    return monta


def test_a_viga_do_pavimento_encurtada(tmp_path):
    e, _h = t2d._primeira(tmp_path, _viga(si.VAO))
    v, = (v for p in e.pavimentos for v in p.vigas)
    v.cargas_3d = [c3.CargaNaBarra(c3.CONCENTRADA, 10.0, inicio=x) for x in (1.0, 5.0)]
    r = ri.revisar(e, t2d._crua(tmp_path, _viga(4000.0)), ri.Encaixe(1.0))
    e = _executar(e, r.diferenca())
    nova, = (v for p in e.pavimentos for v in p.vigas)
    assert nova.id == v.id and nova.pontos[-1][0] == pytest.approx(4.0, abs=0.01) and [c.inicio for c in nova.cargas_3d] == [1.0, 5.0] and _avisos(r) == {FORA}


def test_o_pilar_que_dobra_de_altura(tmp_path):
    def monta(altura):
        return lambda a: [t2d._pilar(a, x, 0.0, altura=altura) for x in (0.0, float(si.VAO))]
    e, _h = t2d._primeira(tmp_path, monta(si.ALTURA))
    ids = {p.id for p in e.pilares}
    r = ri.revisar(e, t2d._crua(tmp_path, monta(2.6 * si.ALTURA)), ri.Encaixe(1.0))
    e = _executar(e, r.diferenca())
    assert {p.id for p in e.pilares} == ids and SAEM not in _avisos(r)
