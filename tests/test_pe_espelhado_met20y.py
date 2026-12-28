"""MET.20y: o pé espelhado divide o detalhe, girado 180° em volta do pilar, e os pés com vãos um pouco diferentes só se juntam com a mesma chapa de nó (D-3759).

Oráculos: a simetria do pilar I e da placa centrada (a base girada, com os esforços girados, é a mesma peça e dá o mesmo resultado), e a projeção da força da barra.
Galpão da MET.21b: a diagonal sai para +X no P1 e no P4 e para −X no P2 e no P5.
"""
import copy
import dataclasses
import math

import numpy as np
import pytest

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes import nos_na_base as nb
from estructo.modelo import ligacoes_projeto as lgp
from tests.test_no_na_base_met20r import _abaixar, _bases, _leitura, galpao

GIRADOS = np.array([1, -1, -1, 1, -1, -1])


@pytest.fixture(scope="module")
def com_portico():
    from estructo.execucao_global import portico_para_consulta
    p, e = galpao()
    return p, e, _leitura(p, e, lp.Esforcos(p, e, portico_para_consulta(p, e, "teste")), "m")


def _nomes(e, x) -> dict[str, bool]:
    """nome do pilar → se o detalhe entra girado nele."""
    nomes = {q.id: q.nome for q in e.pilares}
    return {nomes.get(q.pecas[0], ""): q.girada for q in x.lugares}


def test_os_grupos_sugeridos(com_portico):
    """P1, P2, P4 e P5 com a mesma chapa: o P2 e o P5 só entram girados. Todos têm a chapa de nó na conta."""
    _p, e, lida = com_portico
    bases = [x for x in lj.sugerir_grupos(lida, 1.0)[0] if x.no == lgp.BASE]
    com_no = [_nomes(e, x) for x in bases if "nos" in x.entrada]
    assert com_no == [{"P1": False, "P2": True, "P4": False, "P5": True}]


def test_os_esforcos_do_pe_girado(com_portico):
    """Nos eixos girados, N e o momento de torção ficam, e os cortantes e os momentos de flexão trocam de sinal. A diagonal passa a apontar como a do P1."""
    p, e, lida = com_portico
    (p1,), (p2,) = _bases(lida, "P1"), _bases(lida, "P2")
    g = lp.girado(p2)
    assert lp.no_mesmo_giro(e, p1, [p2]) == [g] and lp.girado(g) == p2
    assert lida.demanda(g).valores == pytest.approx(lida.demanda(p2).valores * GIRADOS)
    assert lida.esforcos.no_lugar(g).valores == pytest.approx(lida.demanda(g).valores)             # lidos direto nos eixos girados
    q = gd.ler(lj.nova(lida, [p1]).entrada)
    (de_um,), _i = nb.do_lugar(p, e, p1, q)
    (do_outro,), ids = nb.do_lugar(p, e, g, q)
    assert do_outro.barras[0].direcao == pytest.approx(de_um.barras[0].direcao, abs=1e-6)
    n = lida.nas_barras(g, ids)
    so_pilar = lida.esforcos._na_ponta(g.pontas[0])[1]
    barra = next(b for b in e.barras_metalicas if b.id == ids[0])
    pe, alto = sorted((barra.inicio, barra.fim), key=lambda v: v[2])
    d = (np.array(alto) - pe) / math.dist(pe, alto)
    eixos = np.array([g.pontas[0].X, g.pontas[0].Y, g.pontas[0].Z])
    assert so_pilar[:, :3] + n * (eixos @ d) == pytest.approx(lida.demanda(g).valores[:, :3], abs=0.5)          # falta o peso da diagonal, 41 kg


def test_a_base_girada_da_o_mesmo_resultado(com_portico):
    """A ligação só do P2, calculada como está e com o detalhe e os esforços girados: a mesma peça, o mesmo aproveitamento e o mesmo chumbador mais puxado."""
    _p, _e, lida = com_portico
    x = lj.nova(lida, _bases(lida, "P2"))
    pior = max(x.entrada["casos"], key=lambda k: x.entrada["casos"][k][0])                          # a de maior arrancamento
    forca = nb.forcas(gd.ler(x.entrada).nos)[pior]
    x.entrada["casos"] = {pior: x.entrada["casos"][pior]}
    nb.guardar(x.entrada, nb.com_forcas(gd.ler(x.entrada).nos, {pior: forca}))
    g = copy.deepcopy(x.entrada)
    nb.girar(g)
    assert g != x.entrada and nb.forcas(gd.ler(g).nos) == {pior: forca}
    a, b = (lm.calcular(gd.montar(q), rigidez=False) for q in (x.entrada, g))
    usos = [{k: v.conferencia.aproveitamento for k, v in r.maximos().items()} for r in (a, b)]
    assert usos[0].keys() == usos[1].keys() and all(usos[1][k] == pytest.approx(v, rel=0.02, abs=0.002) for k, v in usos[0].items())
    puxados = [sorted(q[0] for q in r.casos[0].base.chumbadores.values()) for r in (a, b)]
    assert puxados[0] == pytest.approx(puxados[1], rel=0.02, abs=0.1)
    volta = copy.deepcopy(g)
    nb.girar(volta)
    assert volta == x.entrada


def test_juntar_o_pe_espelhado_com_esforcos_digitados(com_portico):
    """120 kN na diagonal do P2, com os cortantes nos eixos dele: no detalhe do P1 eles entram com o sinal trocado, com a mesma força na barra. Separado, o P2 fica girado e
    continua valendo."""
    p, e, lida = com_portico
    e = copy.deepcopy(e)
    lida = _leitura(p, e, lida.esforcos, "m")
    duas = []
    for nome, vy, f in (("P1", -96.0, 120.0), ("P2", 70.0, 90.0)):
        y = lj.nova(lida, _bases(lida, nome))
        y.origem, y.nome, y.entrada["casos"] = lgp.DIGITADOS, f"LG{nome}", {nome: [50.0, vy, 8.0, 1.0, 2.0, vy / 20]}
        nb.guardar(y.entrada, nb.com_forcas(gd.ler(y.entrada).nos, {nome: (f,)}))
        duas.append(y)
        e.ligacoes_projeto.append(y)
    z = lj.juntar(lida, duas)
    assert _nomes(e, z) == {"P1": False, "P2": True}
    casos, forcas = z.entrada["casos"], nb.forcas(gd.ler(z.entrada).nos)                           # com os do pórtico do pé que entrou
    assert {k: casos[k] for k in ("P1", "P2")} == {"P1": [50.0, -96.0, 8.0, 1.0, 2.0, -4.8], "P2": [50.0, -70.0, -8.0, 1.0, -2.0, -3.5]}
    assert (forcas["P1"], forcas["P2"]) == ((120.0,), (90.0,)) and set(forcas) == set(casos)
    z.resultado = {"ok": True, "aproveitamento": 0.5, "assinatura": lgp.assinatura(z.entrada)}
    e.ligacoes_projeto[:] = [z]
    assert il.situacao(e, z, projeto=p).nome == il.PRONTA and lj.reler(lida, z).entrada == z.entrada
    fica, saiu = lj.separar(lida, z, [duas[1].lugares[0].pecas])
    assert _nomes(e, saiu) == {"P2": True} and lgp.assinatura(saiu.entrada) == lgp.assinatura(fica.entrada) == lgp.assinatura(z.entrada)
    assert il.situacao(e, saiu, projeto=p).nome == il.PRONTA


def test_a_ligacao_de_antes_nao_gira():
    """O P2 sozinho, salvo antes: abre nos eixos dele, com os mesmos esforços."""
    p, e = galpao()
    lida = _leitura(p, e)
    x = lj.nova(lida, _bases(lida, "P2"))
    x.origem = lgp.DIGITADOS
    dados = dataclasses.asdict(x)
    for q in dados["lugares"]:
        del q["girada"]
    velha = lgp.construir_ligacao_de_projeto(dados, lambda tipo, d, _n: tipo(**d))
    assert _nomes(e, velha) == {"P2": False} and lj.reler(lida, velha).entrada == x.entrada


def test_o_pilar_que_nao_e_o_mesmo_ao_girar():
    """O U não tem simetria de meia-volta: os pés dele continuam em detalhes separados."""
    p, e = galpao()
    for q in e.pilares:
        for lc in q.lances:
            lc.perfil = "U 200 × 50 × 3,00"
    lida = _leitura(p, e)
    bases = _bases(lida, "P1", "P2")
    assert not any(lp._gira(x) for x in bases) and lp.no_mesmo_giro(e, bases[0], bases[1:]) == bases[1:]


@pytest.mark.parametrize("dx, ligacoes", [(0.0, 1), (0.02, 1), (0.035, 2)])
def test_vaos_um_pouco_diferentes(dx, ligacoes):
    """A diagonal sobe a 5,50 m, e o vão do P4 cresce `dx`. Com 35 mm a chapa de nó, medida de 5 em 5 mm, já sai diferente: antes o P1 e o P4 ficavam juntos e sem ela
    na conta."""
    p, e = galpao()
    lida = _leitura(p, e)
    p1, p4 = _bases(lida, "P1", "P4")
    for x in (p1, p4):
        _abaixar(e, x, 5.5)
    b = next(b for b in e.barras_metalicas if b.funcao == "Contraventamento" and math.dist(b.inicio, p4.ponto) < 0.1)
    b.fim = (b.fim[0] + dx, *b.fim[1:])
    lida = _leitura(p, e)
    deles = [x for x in lj.sugerir_grupos(lida)[0] if {"P1", "P4"} & set(_nomes(e, x))]
    assert len(deles) == ligacoes and all("nos" in x.entrada for x in deles)


def test_o_arredondamento_nao_separa():
    """5 mm a menos no vão do P4: a direção cai do outro lado do arredondamento, mas a chapa é a mesma."""
    p, e = galpao()
    lida = _leitura(p, e)
    p1, p4 = _bases(lida, "P1", "P4")
    b = next(b for b in e.barras_metalicas if b.funcao == "Contraventamento" and math.dist(b.inicio, p4.ponto) < 0.1)
    b.fim = (b.fim[0] - 0.005, *b.fim[1:])
    assert nb.arrumacao(e, p1) != nb.arrumacao(e, p4)
    assert len(lp.agrupar(e, p, [p1, p4], None)) == 1
