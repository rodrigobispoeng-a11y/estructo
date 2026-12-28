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


def _com_vizinha():
    """Um P7 a 1,00 m do P2, para −Y, na mesma sapata, que é descentrada; o P1 na sapata dele. A alma dos pilares está em X."""
    from estructo.modelo import elementos as el
    from tests.test_base_na_fundacao_met20k import _sapata
    p, e = galpao()
    por = {q.nome: q for q in e.pilares}
    p7 = copy.deepcopy(por["P3"])
    p7.id, p7.nome, p7.x, p7.y = el.Pilar(nome="x").id, "P7", 6.0, -1.0
    e.pilares.append(p7)
    ret = lambda x: [(x, -1.5), (1.0, -1.5), (1.0, 1.2), (x, 1.2)]  # noqa: E731
    _sapata(e, por["P2"].id, p7.id, origem=(6.0, -0.5), contorno=ret(-1.2), h=0.8)
    _sapata(e, por["P1"].id, origem=(0.0, 0.0), contorno=ret(-1.0), h=0.8)
    return p, e


def _vizinhas(x) -> list:
    return [(v["nome"], v["x"], v["y"], v["giro"]) for no in x.entrada.get("vizinhas", []) for v in no]


def test_a_base_vizinha_e_as_margens_giram_com_o_pe():
    """No P2 como está, a vizinha fica 1,00 m para um lado; girado, fica 1,00 m para o outro, com meia-volta entre os eixos, e as margens do concreto trocam de lado. Os
    grupos sugeridos, a ligação criada e a relida dizem o mesmo, e nada sai como desatualizado."""
    p, e = _com_vizinha()
    lida = _leitura(p, e)
    p2, = _bases(lida, "P2")
    sozinha, juntas = _vizinhas(lj.nova(lida, [p2])), lj.nova(lida, _bases(lida, "P1", "P2"))
    [(nome, x, y, giro)], [virada] = sozinha, _vizinhas(juntas)
    assert nome == "P7" and math.hypot(x, y) == pytest.approx(1000.0) and giro == 0.0
    assert virada == ("P7", pytest.approx(-x), pytest.approx(-y), 180.0)
    a, b, c, d = p2.concreto.margens
    assert lp.girado(p2).concreto.margens == (b, a, d, c) and (a != b or c != d)
    sugeridas = [q for q in lj.sugerir_grupos(lida)[0] if q.no == lgp.BASE]
    com_p2 = next(q for q in sugeridas if "P2" in _nomes(e, q))
    assert _nomes(e, com_p2)["P2"] and _vizinhas(com_p2) == [virada]
    e.ligacoes_projeto[:] = sugeridas
    lida = _leitura(p, e)
    for q in sugeridas:
        q.origem, q.resultado = lgp.DIGITADOS, {"ok": True, "aproveitamento": 0.5, "assinatura": lgp.assinatura(q.entrada)}
        assert il.situacao(e, q, projeto=p).nome == il.PRONTA and _vizinhas(lj.reler(lida, q)) == _vizinhas(q)


def test_a_vizinha_girada_de_outra_ligacao():
    """O P2 girado, em ligação própria, com os furos 40 mm fora do centro: o P7 os vê onde os veria com a mesma peça escrita sem giro."""
    p, e = _com_vizinha()
    lida = _leitura(p, e)
    p2, = _bases(lida, "P2")
    fica, do_p2 = lj.separar(lida, lj.nova(lida, _bases(lida, "P1", "P2")), [p2.pecas])
    do_p7 = lj.nova(lida, _bases(lida, "P7"))
    furos = [(x + 40.0, y) for x, y in do_p2.entrada["furos"]["posicoes"]]
    do_p2.entrada["furos"]["posicoes"] = [list(q) for q in furos]
    sem_giro = copy.deepcopy(do_p2)
    nb.girar(sem_giro.entrada)
    sem_giro.lugares[0].girada, sem_giro.entrada["furos"]["posicoes"] = False, [[-x, -y] for x, y in furos]
    vistas = []
    for q in (do_p2, sem_giro):
        e.ligacoes_projeto[:] = [fica, q, do_p7]
        r = gd.ler(lj.reler(_leitura(p, e), do_p7).entrada)
        vistas.append(sorted(map(tuple, np.round(r.vizinhas[0][0].no_lugar(r).chumbadores, 3).tolist())))
    assert do_p2.lugares[0].girada and vistas[0] == vistas[1]


def test_o_pilar_que_nao_gira_nao_atrapalha_os_outros():
    """Com o P2 em U, que vem antes, o P5 continua a entrar girado com o P1 e o P4."""
    p, e = galpao()
    for lc in next(q for q in e.pilares if q.nome == "P2").lances:
        lc.perfil = "U 200 × 50 × 3,00"
    nomes = {q.id: q.nome for q in e.pilares}
    grupos = lp.agrupar(e, p, _bases(_leitura(p, e), "P2", "P1", "P4", "P5"), None)
    assert sorted([(nomes[y.pecas[0]], y.girada) for y in g.lugares] for g in grupos) == [[("P1", False), ("P4", False), ("P5", True)], [("P2", False)]]


def test_duas_barras_no_pe_e_o_arredondamento():
    """A ordem das barras na arrumação muda com 0,01 numa direção; as duas continuam parecidas. Outra direção ou outro perfil, não."""
    a = (("T", 0.0, -0.01, 0.8, 0.6), ("T", 0.0, 0.0, -0.8, 0.6))
    b = (("T", 0.0, 0.0, -0.8, 0.6), ("T", 0.0, 0.0, 0.8, 0.6))
    assert nb.parecidas(a, b) and nb.parecidas(b, a)
    assert not nb.parecidas(a, b[:1]) and not nb.parecidas(a, (b[0], b[0])) and not nb.parecidas(a, (b[0], ("L", *b[1][1:])))


def test_a_vizinha_que_passa_a_girada_com_a_mesma_furacao_nao_desatualiza():
    """O P7 calculado com o P2 ao lado: juntar o P2 ao P1, com a mesma placa e os mesmos furos, só inverte a ordem dos chumbadores dele. Mudar um furo, sim."""
    p, e = _com_vizinha()
    lida = _leitura(p, e)
    do_p1, do_p2, do_p7 = (lj.nova(lida, _bases(lida, n)) for n in ("P1", "P2", "P7"))
    do_p2.entrada.update({k: copy.deepcopy(do_p1.entrada[k]) for k in ("placa_x", "placa_y", "furos")})
    e.ligacoes_projeto[:] = [do_p1, do_p2, do_p7]
    do_p7 = lj.reler(lida, do_p7)
    do_p7.origem, do_p7.resultado = lgp.DIGITADOS, {"ok": True, "aproveitamento": 0.5, "assinatura": lgp.assinatura(do_p7.entrada)}
    juntas = lj.juntar(lida, [do_p1, do_p2])
    e.ligacoes_projeto[:] = [juntas, do_p7]
    assert _nomes(e, juntas)["P2"] and il.situacao(e, do_p7, projeto=p).nome == il.PRONTA
    assert lj.reler(lida, do_p7).entrada == do_p7.entrada
    juntas.entrada["furos"]["posicoes"][0][0] += 10.0
    assert il.situacao(e, do_p7, projeto=p).nome != il.PRONTA
