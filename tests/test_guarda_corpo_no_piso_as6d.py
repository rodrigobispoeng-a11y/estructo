"""AS.6d: o guarda-corpo por cima do piso metálico, pelas bordas livres e pelas aberturas. As contas de referência estão feitas à mão em cada teste.

O mezanino dos testes tem vigas W 200 × 15,0 na direção y, com a face de cima a 3,000 m; a grade tem 30 mm, e nela se pisa a 3,030 m.
"""
from __future__ import annotations

import copy
import math

import numpy as np
import pytest
from shapely.geometry import Polygon, box

from estructo.aco.conjuntos_soldados import sem_contato
from estructo.cargas import guarda_corpos as gcs
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import ERRO, validar
from estructo.modelo import arquivo_provisorio as arq
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from tests.test_macros_metalicas_met20d import _das, _por
from tests.test_piso_metalico_as6 import CANTOS, COTA, PERFIL, _abertura, _janela, _mezanino, _pecas

ABERTURA = _abertura(1.8, 1.1, 2.7, 1.9)
PISA = 3.030
TUBO = 0.0422                                            # do corrimão


def _com_piso(*pontos, contorno=False, **v):
    p, e = _mezanino()
    if contorno:                                         # as duas bordas sem viga ganham uma
        for k, y in enumerate((0.0, 4.0)):
            e.barras_metalicas.append(bm.BarraMetalica(f"BB{k}", inicio=(0.0, y, COTA - 0.10), fim=(6.0, y, COTA - 0.10), perfil=PERFIL, funcao="Barra"))
    return p, e, _por(e, cj.PISO, [*CANTOS, *pontos], **{"requadro": cj.SEMPRE, **v})


def _gc(e, piso, **v):
    return _por(e, cj.GUARDA_CORPO, base=[piso.id], **v)


def _atual(e, c):
    return next(x for x in e.conjuntos_metalicos if x.id == c.id)


def _postes(e, g) -> dict:
    from estructo.modelo.macros_guarda_corpo import e_montante
    return {k: b for k, b in _das(e, g).items() if e_montante(k)}


def _avisos(e, g) -> str:
    return " ".join(cj.gerar(g, e.barras_metalicas, **cj.entorno(e)).avisos)


def _batem(e, g, piso) -> list:
    """As peças do piso em que uma peça do guarda-corpo entra, em planta, onde as alturas se cruzam."""
    chapas, saida = [(x, Polygon([x.ponto(*q)[:2] for q in x.contorno])) for x in _pecas(e, piso).values()], []
    for q in pa.prismas(e, {*g.barras.values(), *g.criadas.values()}):
        (x0, y0, z0), (x1, y1, z1) = q.caixa
        for c, forma in chapas:
            meia = c.espessura / 2000
            if z0 < c.origem[2] + meia - 1e-4 and z1 > c.origem[2] - meia + 1e-4 and forma.intersection(box(x0, y0, x1, y1)).area > 1e-6:
                saida.append((q.id, c.nome))
    return saida


# --- onde ele nasce -------------------------------------------------------------------------------------------------------------------
def test_altura_do_piso_e_pe_na_viga():
    _p, e, c = _com_piso()
    g = _gc(e, c, fixacao=cj.EM_CIMA)
    b = _das(e, g)
    # 1,10 m do piso ao topo do tubo: 3,030 + 1,100 − 0,0211; o montante nasce no eixo da viga, na face de cima dela (3,000), não na grade
    assert {round(x.inicio[2], 4) for k, x in b.items() if k.endswith("CM")} == {round(PISA + 1.10 - TUBO / 2, 4)}
    pe = min(q.caixa[0][2] for q in pa.prismas(e, {x.id for x in _postes(e, g).values()}))
    assert pe == pytest.approx(COTA, abs=1e-3)
    assert {round(x.inicio[0], 3) for x in b.values()} == {0.0, 6.0}
    assert sem_contato(e) == []


def test_borda_sem_viga_avisa_e_nao_cria():
    _p, e, c = _com_piso()
    g = _gc(e, c)
    # as bordas de y = 0 e y = 4 têm 6 m cada e nenhuma viga embaixo
    assert "a borda tem 12,00 m sem viga" in _avisos(e, g)
    assert set(g.base) == {c.id, e.pavimentos[1].vigas[0].id, e.pavimentos[1].vigas[-1].id}


def test_volta_inteira_em_esquadria_e_soldada_nos_quatro_cantos():
    _p, e, c = _com_piso(contorno=True)
    g = _gc(e, c)
    assert _avisos(e, g) == ""
    b = _das(e, g)
    corrimao = [x for k, x in b.items() if k.endswith("CM")]
    # 2 × (6 + 4) = 20 m, sem ponta solta
    assert len(corrimao) == 4 and sum(x.comprimento for x in corrimao) == pytest.approx(20.0)
    cantos = [s for s in e.soldas_metalicas if s.id in g.criadas.values() and s.nome.endswith("SXCM")]
    assert len(cantos) == 4
    assert sem_contato(e) == []


def test_montantes_a_no_maximo_o_pedido_e_nos_dois_lados_do_canto():
    _p, e, c = _com_piso(contorno=True)
    g = _gc(e, c)
    xs = sorted(x.inicio[0] for x in _postes(e, g).values() if abs(x.inicio[1]) < 1e-6)
    ys = sorted(x.inicio[1] for x in _postes(e, g).values() if abs(x.inicio[0]) < 1e-6)
    for lista, L in ((xs, 6.0), (ys, 4.0)):
        # o primeiro a 15 cm do canto ou além da placa que o aço permite; os vãos iguais ou menores que 1,20 m
        assert lista[0] <= 0.25 and L - lista[-1] <= 0.25
        assert max(b - a for a, b in zip(lista, lista[1:])) <= 1.20 + 1e-6


def test_abertura_volta_fechada_no_requadro_com_rodape_do_lado_de_quem_anda():
    _p, e, c = _com_piso(*ABERTURA)
    g = _gc(e, c, onde=cj.SO_ABERTURAS)
    # o requadro tem o eixo a meia mesa (50 mm) da borda: 1,75 a 2,75 e 1,05 a 1,95
    corrimao = [x for k, x in _das(e, g).items() if k.endswith("CM")]
    assert sorted({round(x.inicio[0], 3) for x in corrimao}) == [1.75, 2.75] and sorted({round(x.inicio[1], 3) for x in corrimao}) == [1.05, 1.95]
    assert sum(x.comprimento for x in corrimao) == pytest.approx(2 * (1.00 + 0.90))
    # o rodapé do guarda-corpo substitui o da abertura
    c = _atual(e, c)
    assert not [k for k in c.criadas if k[:2] == "PL" and "R" in k]
    assert len([k for k in g.criadas if "RD" in k]) == 4
    assert sem_contato(e) == [] and _batem(e, g, c) == []


def test_so_bordas_deixa_o_rodape_da_abertura():
    _p, e, c = _com_piso(*ABERTURA)
    _gc(e, c, onde=cj.SO_BORDAS)
    assert [k for k in _atual(e, c).criadas if k[:2] == "PL" and "R" in k]


def test_abertura_sem_viga_em_parte_da_borda_nao_ganha_montante_solto():
    """Abertura de 1,00 a 3,20: as vigas de x = 1,50 e 3,00 passam por ela, e nas bordas longas não há aço de 1,50 a 3,00."""
    _p, e, c = _com_piso(*_abertura(1.0, 1.1, 3.2, 1.9))
    g = _gc(e, c, onde=cj.SO_ABERTURAS)
    assert "a abertura 1 tem 3,50 m sem viga" in _avisos(e, g)            # 2 × (1,50 + 0,25), do fim do aço ao canto em 3,25
    assert not [x for x in _postes(e, g).values() if 1.5 < x.inicio[0] < 3.0]


def _repetidos(e) -> list:
    """Pares de tubos deitados de guarda-corpo que correm um em cima do outro."""
    from shapely.geometry import LineString
    q = [b for b in e.barras_metalicas if b.funcao == bm.GUARDA_CORPO and abs(b.inicio[2] - b.fim[2]) < 1e-6]
    return [(a.nome, b.nome) for k, a in enumerate(q) for b in q[k + 1:] if abs(a.inicio[2] - b.inicio[2]) < 0.02
            and LineString([a.inicio[:2], a.fim[:2]]).buffer(0.02).intersection(LineString([b.inicio[:2], b.fim[:2]])).length > 0.10]


@pytest.mark.parametrize("abertura", [
    [(1.8, 0.0, 2.7, 0.9)], [(1.8, 0.04, 2.7, 0.9)], [(0.0, 1.1, 0.9, 1.9)], [(0.0, 0.0, 1.0, 0.9)], [(1.55, 0.0, 2.95, 4.0)],
    [(0.6, 1.1, 1.45, 1.9), (1.55, 1.1, 2.4, 1.9)],
])
def test_a_viga_que_serve_a_dois_contornos_leva_um_guarda_corpo_so(abertura):
    _p, e, c = _com_piso(*(p for a in abertura for p in _abertura(*a)), contorno=True)
    g = _gc(e, c)
    assert _repetidos(e) == [] and _batem(e, g, _atual(e, c)) == [] and sem_contato(e) == []
    ps_ = [(round(x.inicio[0], 2), round(x.inicio[1], 2)) for x in _postes(e, g).values()]
    assert len(set(ps_)) == len(ps_)


def test_trecho_partido_sem_lugar_para_montante_avisa_em_vez_de_recusar():
    _p, e, c = _com_piso(*_abertura(0.9, 1.66, 2.95, 3.0), contorno=True, requadro=cj.AUTOMATICO, piso=cj.DE_XADREZ)
    _gc(e, c, onde=cj.SO_BORDAS, ponta=0.4)
    g = _gc(e, _atual(e, c), onde=cj.SO_ABERTURAS, ponta=0.4)
    assert "a abertura 1 tem" in _avisos(e, g)


def test_abertura_na_borda_cerca_os_outros_tres_lados():
    _p, e, c = _com_piso(*_abertura(1.8, 0.0, 2.7, 0.9), contorno=True)
    g = _gc(e, c)
    corrimao = [x for k, x in _das(e, g).items() if k.endswith("CM")]
    # a volta de 20 m inteira e o U: o fundo de 1,00 m, em y = 0,95, e dois lados que vão até 3,5 cm do eixo do corrimão da borda
    assert sum(x.comprimento for x in corrimao if round(x.inicio[1], 3) != 0.95 and round(x.fim[1], 3) != 0.95) == pytest.approx(20.0)
    assert [x.comprimento for x in corrimao if x.inicio[1] == x.fim[1] and round(x.inicio[1], 3) == 0.95] == [pytest.approx(1.0)]
    assert len([x for x in corrimao if x.inicio[0] == x.fim[0] and round(max(x.inicio[1], x.fim[1]), 3) == 0.95]) == 2
    assert {round(min(x.inicio[1], x.fim[1]), 3) for x in corrimao if x.inicio[0] == x.fim[0] and 1.0 < x.inicio[0] < 3.0} == {0.035}


@pytest.mark.parametrize("abertura", [(x0, y0, x1, y1) for y0, y1 in ((0.0, 0.25), (0.0, 0.4), (0.0, 0.5), (3.5, 4.0), (0.04, 0.5)) for x0, x1 in ((1.8, 2.7), (3.0, 6.0), (0.0, 2.95))])
@pytest.mark.parametrize("contorno", [True, False])
def test_lado_curto_nao_trava_nem_deixa_montante_solto(abertura, contorno):
    _p, e, c = _com_piso(*_abertura(*abertura), contorno=contorno)
    g = _gc(e, c)
    corrimao = [x for k, x in _das(e, g).items() if k.endswith("CM")]
    assert min(x.comprimento for x in corrimao) > 0.20
    assert _repetidos(e) == [] and _batem(e, g, _atual(e, c)) == [] and sem_contato(e) == []
    # nenhuma ponta de corrimão a mais de 5 cm e a menos de 40 cm de outro corrimão, a não ser que a macro avise
    from shapely.geometry import LineString, Point
    linhas = [LineString([x.inicio[:2], x.fim[:2]]) for x in corrimao]
    soltas = [p for k, x in enumerate(linhas) for p in (x.coords[0], x.coords[-1])
              if 0.05 < min((q.distance(Point(p)) for j, q in enumerate(linhas) if j != k), default=9.0) < 0.40]
    assert not soltas or "ali o guarda-corpo não foi criado" in _avisos(e, g)


@pytest.mark.parametrize("primeiro", ["viga", cj.SO_BORDAS, cj.SO_ABERTURAS])
def test_outro_guarda_corpo_no_mesmo_lugar_nao_se_repete_e_devolve_o_lugar(primeiro):
    _p, e, c = _com_piso(*_abertura(0.0, 1.1, 0.9, 1.9))
    a = _por(e, cj.GUARDA_CORPO, base=[e.pavimentos[1].vigas[0].id]) if primeiro == "viga" else _gc(e, c, onde=primeiro)
    b = _gc(e, _atual(e, c), onde=cj.SO_ABERTURAS if primeiro == cj.SO_BORDAS else cj.SO_BORDAS)
    assert _repetidos(e) == []

    def corrido() -> float:
        return sum(x.comprimento for k, x in _das(e, _atual(e, b)).items() if k.endswith("CM"))
    antes = corrido()
    cm.aplicar(e, cm.apagar(e, [*_atual(e, a).barras.values(), a.id], propagar=True))
    assert corrido() > antes + 0.5


def test_o_da_viga_lancado_depois_toma_o_lugar():
    _p, e, c = _com_piso(contorno=True)
    g = _gc(e, c)
    v = _por(e, cj.GUARDA_CORPO, base=[e.pavimentos[1].vigas[0].id])
    assert _repetidos(e) == [] and not [x for x in _postes(e, _atual(e, g)).values() if abs(x.inicio[0]) < 1e-6]
    # o montante que caía no mesmo ponto do outro fica: os mesmos de quando não há guarda-corpo no piso, e refazer não muda nada
    _p, so, c = _com_piso(contorno=True)
    sozinho = _por(so, cj.GUARDA_CORPO, base=[so.pavimentos[1].vigas[0].id])

    def ys(e, x):
        return sorted(round(b.inicio[1], 4) for b in _postes(e, _atual(e, x)).values())
    antes = ys(e, v)
    assert antes == ys(so, sozinho)
    cm.aplicar(e, cj.lancar(e, copy.deepcopy(_atual(e, v))))
    assert ys(e, v) == antes and _repetidos(e) == []


@pytest.mark.parametrize("ordem", [(cj.SO_BORDAS, cj.SO_ABERTURAS), (cj.SO_ABERTURAS, cj.SO_BORDAS)])
def test_refazer_um_nao_muda_o_outro(ordem):
    _p, e, c = _com_piso(*_abertura(1.8, 0.0, 2.7, 0.9), *_abertura(4.7, 1.1, 5.95, 1.9), contorno=True)
    ids = [_gc(e, _atual(e, c), onde=o).id for o in ordem]

    def tudo():
        return sorted((b.inicio, b.fim, b.id) for b in e.barras_metalicas)
    antes = tudo()
    assert _repetidos(e) == []
    for i in (*ids, *ids, c.id):
        cm.aplicar(e, cj.lancar(e, copy.deepcopy(next(x for x in e.conjuntos_metalicos if x.id == i))))
        assert tudo() == antes


# --- a conta do piso com os recortes -----------------------------------------------------------------------------------------------------
def test_a_faixa_da_borda_deitada_na_viga_nao_pesa_na_vizinha():
    """À mão. Os recortes ao longo de x ficam na mesa da viga da borda: nada se pendura ali. Nas pontas, em x = 0 e 6, o de 8 cm tira a faixa do apoio e
    ela passa a reação da ponta, q·w·L/2, às vizinhas em a = 4 cm, na largura B: com k = w/B·a/L, o momento cresce de 2k + 2k² e a flecha, de 2,4k
    (momento M0 = q·w·L·a/2 na ponta: M0·L²/16EI contra 5q·B·L⁴/384EI)."""
    from estructo.modelo import macros_piso as mp
    p, e, c = _com_piso(contorno=True)
    _gc(e, c, fixacao=cj.EM_CIMA, ponta=0.15)
    s = mp.resolver(_atual(e, c), cj.conferir(cj.PISO, c.parametros), e)
    fatores = {q.chave: mp.fator_do_recorte(q.faixas)[0] for q in s.pecas}
    # montante em y = 0,15, de 0,11 a 0,19: ajudam os 11 cm até a borda e 30 cm do outro lado; em y = 1,075, de 1,035 a 1,115, os 3,4 cm até a
    # borda da peça, em 1,001, saem com o recorte, e só os 30 cm do outro lado ajudam
    assert fatores["PL1.1"] == pytest.approx(1 + 2.4 * 0.08 / (0.11 + 0.30) * 0.04 / 1.5, abs=1e-6)
    assert fatores["PL2.1"] == pytest.approx(1 + 2.4 * (1.115 - 1.001) / 0.30 * 0.04 / 1.5, abs=2e-4)


@pytest.mark.parametrize("r", [0.05, 0.27, 1.0, 2.0])
@pytest.mark.parametrize("x", [0.0, 0.027, 0.10, 0.30, 0.45])
def test_o_vao_que_recebe_a_reacao_da_faixa_cortada_pela_estatica(r, x):
    """Oráculo: a viga biapoiada de vão 1 com q = 1 e a força P = r·q·L/2 em x, com M e a flecha somados ponto a ponto, contra q·L²/8 e 5qL⁴/384."""
    from estructo.modelo.macros_piso import _pela_ponta
    P, pontos = r / 2, [k / 4000 for k in range(4001)]
    momento = max(s * (1 - s) / 2 + P * (s * (1 - x) if s <= x else x * (1 - s)) for s in pontos) / (1 / 8)
    def desce(s):                                              # a flecha da força em x no ponto s, vezes EI
        a, z = (x, 1 - s) if s >= x else (1 - x, s)
        return P * a * z * (1 - a * a - z * z) / 6
    flecha = max(s * (1 - 2 * s * s + s ** 3) / 24 + desce(s) for s in pontos) / (5 / 384)
    calculado = 1 + _pela_ponta(r, x)
    assert calculado >= max(momento, flecha) - 0.02 * r
    assert calculado <= 1 + r + 1e-9


def _xadrez_com_placas(xs, pilar=None, perfil="W 200 × 46,1", abertura=(), **v):
    """(piso, critérios, [(chave, forma, faixas, nervuras, casos)], q de cálculo): sem viga nas bordas ao longo do vão, para o equilíbrio ser só das vigas."""
    from estructo.aco import pisos
    from estructo.aco.escadas import CRITERIOS
    from estructo.cargas import pisos_metalicos as pc
    from estructo.modelo import macros_piso as mp
    _p, e = _mezanino(xs)
    for x in e.pavimentos[1].vigas:
        x.perfil = perfil
        if pilar is not None:                                # um que para no piso, em cima de cada viga
            pavs = e.pavimentos
            e.pilares.append(el.Pilar(nome=f"P{len(e.pilares) + 1}", x=x.pontos[0][0], y=pilar, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[1].id,
                                      lances=[el.LancePilar(pavs[1].id, perfil="HP 250 × 62,0")]))
    c = _por(e, cj.PISO, [(x, y, COTA) for x, y in ((xs[0], 0.0), (xs[-1], 0.0), (xs[-1], 4.0), (xs[0], 4.0))] + (_abertura(*abertura) if abertura else []), **{"piso": cj.DE_XADREZ, **v})
    _por(e, cj.GUARDA_CORPO, base=[c.id], fixacao=cj.COM_PLACA)
    c = _atual(e, c)
    v = cj.conferir(cj.PISO, c.parametros)
    chapas, barras = {q.id: q for q in e.chapas_metalicas}, {b.id: b for b in e.barras_metalicas}
    fixa, _q = pc.por_area(c, chapas, barras)
    saida = []
    for chave, chapa, forma, fs in pc.pecas(c, chapas, mp.vigas(e), e):
        nervuras = pisos.nervuras_de(c, chave, chapa, chapas, barras, pisos.aco_de_partida)
        casos = pisos.da_peca(fs, v, v["permanente"], fixa - v["permanente"], CRITERIOS, nervuras)[1]
        saida.append((chave, forma, fs, nervuras, casos))
    return saida, CRITERIOS["gama_peso_proprio"] * fixa + CRITERIOS["gama_variavel"] * v["variavel"]


_VAOS_COM_PLACA = [((0.0, 3.0, 6.0), 0.40, 3.0), ((0.0, 3.0, 6.0), 0.50, 5.0), ((0.0, 2.5, 5.0), 0.50, 5.0), ((0.0, 2.5, 5.0), 0.70, 7.5),
                   ((0.0, 1.8, 3.9, 5.7), 0.50, 7.0), ((0.0, 2.0, 4.4, 6.4), 0.40, 3.0)]


@pytest.mark.parametrize("xs, largura, variavel", _VAOS_COM_PLACA)
def test_a_chapa_xadrez_junto_da_viga_pela_secao_que_sobra(xs, largura, variavel):
    """Oráculo: o equilíbrio da peça inteira cortada na ponta da nervura, em que só há chapa. O momento q·B·r·(L − r)/2 cabe na largura que o recorte da
    placa deixou, qualquer que seja a distribuição: é o mínimo que a verificação pode dar."""
    pecas, q = _xadrez_com_placas(xs, largura=largura, variavel=variavel)
    rd, conferidas = 0.0063 ** 2 / 6 * 250e3 / 1.1, 0
    for chave, forma, fs, nervuras, casos in pecas:
        da_conta = max(x.aproveitamento for x in casos if x.nome == "Flexão da chapa junto da viga" and x.combinacao == "Distribuída")
        t0, t1 = forma.bounds[1], forma.bounds[3]
        for a, b in {v for f in fs for v in f.vaos}:
            for s, r in ((s, min(s - a, b - s)) for s in (min(n.s0 for n in nervuras if a < n.s0 < b) - 1e-4, max(n.s1 for n in nervuras if a < n.s1 < b) + 1e-4)):
                liquida = forma.intersection(box(s - 1e-6, t0, s + 1e-6, t1)).area / 2e-6
                if t1 - t0 - liquida < 0.30:                   # além de 30 cm de cada lado a vizinha não ajuda: a conta pede mais que o equilíbrio
                    assert da_conta >= 0.99 * q * r * (b - a - r) / 2 * (t1 - t0) / liquida / rd, (chave, a)
                    conferidas += liquida < t1 - t0 - 0.01
    assert conferidas


@pytest.mark.parametrize("xs, largura, variavel", _VAOS_COM_PLACA)
def test_a_reacao_do_vao_cabe_nas_nervuras_que_chegam_a_viga(xs, largura, variavel):
    """Oráculo: o equilíbrio do vão. A reação q·B·L/2 desce só pelas nervuras cuja ponta tem chapa até a mesa: a mais carregada leva ao menos a média."""
    pecas, q = _xadrez_com_placas(xs, largura=largura, variavel=variavel)
    cortadas = 0
    for chave, forma, fs, nervuras, casos in pecas:
        da_conta = max(p.valor for x in casos if x.nome == "Solda da nervura" for p in x.passos if p.simbolo == "V")
        B = forma.bounds[3] - forma.bounds[1]
        for a, b in {v for f in fs for v in f.vaos}:
            no_vao = [n for n in nervuras if a < n.s0 < b]
            for s, fora in ((lambda n: n.s0, -0.005), (lambda n: n.s1, 0.005)):
                chegam = [n for n in no_vao if forma.buffer(1e-6).contains(box(min(s(n), s(n) + fora), n.t - 0.001, max(s(n), s(n) + fora), n.t + 0.001))]
                assert chegam, (chave, a)
                assert da_conta >= 0.999 * q * B * (b - a) / 2 / len(chegam), (chave, a)
                cortadas += len(no_vao) - len(chegam)
    assert cortadas or largura > 0.4


@pytest.mark.parametrize("xs, meia, v", [
    ((0.0, 2.5, 5.0), 0.1015, dict(largura=0.70, variavel=7.5)), ((0.0, 1.0, 2.0, 3.0), 0.05, dict(largura=1.0, variavel=15.0, perfil="W 200 × 15,0")),
    ((0.0, 1.5, 3.0, 4.5, 6.0), 0.05, dict(largura=1.0, variavel=10.0, nervura="Cantoneira", chapa="8 mm", perfil="W 200 × 15,0", pilar=3.54))])
def test_a_vizinha_da_nervura_cortada_leva_a_parte_dela(xs, meia, v):
    """Oráculo: a viga biapoiada, ponto a ponto. Cada nervura leva a faixa até o meio da distância às vizinhas; a que não tem chapa até a mesa passa a reação
    dessa ponta às duas mais próximas que têm, pela regra da alavanca, ou à única. V e M da mais carregada não passam dos da conta."""
    pecas, q = _xadrez_com_placas(xs, concentrada=0.0, **v)
    cortadas = 0
    for chave, forma, fs, nervuras, casos in pecas:
        V = max(p.valor for x in casos if x.nome == "Solda da nervura" for p in x.passos if p.simbolo == "V")
        M = max(x.solicitante for x in casos if x.nome == "Flexão da nervura" and x.combinacao == "Distribuída") / 100
        for a, b in {v for f in fs for v in f.vaos}:
            ns, L = sorted((n for n in nervuras if a < n.s0 < b), key=lambda n: n.t), b - a
            cortes = [forma.bounds[1], *((m.t + n.t) / 2 for m, n in zip(ns, ns[1:])), forma.bounds[3]]
            faixa = [y - x for x, y in zip(cortes, cortes[1:])]
            forcas = {k: [] for k in range(len(ns))}
            for lado in (0, 1):
                recuo = [n.s0 - a if lado == 0 else b - n.s1 for n in ns]
                junto = (a + meia, a + meia + 0.009) if lado == 0 else (b - meia - 0.009, b - meia)
                tem = [r > meia + 0.03 or forma.buffer(1e-6).contains(box(junto[0], n.t - 1e-4, junto[1], n.t + 1e-4)) for r, n in zip(recuo, ns)]    # ou desvia do pilar
                soma = [q * w * L / 2 if ok else 0.0 for w, ok in zip(faixa, tem)]
                for k, n in enumerate(ns):
                    if tem[k]:
                        continue
                    antes, depois = [j for j in range(k) if tem[j]][-1:], [j for j in range(k + 1, len(ns)) if tem[j]][:1]
                    d = [abs(ns[j].t - n.t) for j in (*antes, *depois)]
                    partes = [1.0] if len(d) == 1 else [d[1] / sum(d), d[0] / sum(d)]
                    for j, parte in zip((*antes, *depois), partes):
                        soma[j] += parte * q * faixa[k] * L / 2
                        forcas[j].append((recuo[k] if lado == 0 else L - recuo[k], parte * q * faixa[k] * L / 2))
                assert max(soma) <= 1.001 * V, (chave, a, lado)
                cortadas += len(ns) - sum(tem)
            for k, w in enumerate(faixa):
                m = max(q * w * s * (L - s) / 2 + sum(P * (s * (L - x) if s <= x else x * (L - s)) / L for x, P in forcas[k]) for s in (L * i / 200 for i in range(201)))
                assert m <= 1.001 * M, (chave, a, k)
    assert cortadas


@pytest.mark.parametrize("piso", [cj.DE_XADREZ, cj.DE_GRADE])
@pytest.mark.parametrize("requadro", [cj.AUTOMATICO, cj.SEM_REQUADRO])
def test_a_borda_da_abertura_alem_do_eixo_da_viga_nao_tira_o_recorte_da_conta(piso, requadro):
    """A chapa que falta em cima da viga é a mesma com a borda no eixo, 5 mm ou 5 cm depois dele, ainda na mesa: o recorte tem de estar nas faixas que corta,
    e o aproveitamento quase não muda, porque o vão só muda desses milímetros."""
    piores = []
    for d in (0.0, 0.005, 0.03, 0.05):
        pecas, _q = _xadrez_com_placas((0.0, 2.0, 4.0), abertura=(1.1 + d, 1.0, 2.0 + d, 1.9), largura=1.0, variavel=5.0, concentrada=0.0, piso=piso, requadro=requadro)
        for chave, forma, fs, _nervuras, _casos in pecas:
            for f in fs if requadro == cj.SEM_REQUADRO else ():       # onde falta chapa em cima da viga, há um recorte; com requadro ela pode ficar deitada nele
                falta = box(f.a, f.t0, f.b, f.t1).difference(forma.buffer(1e-6))
                for g in getattr(falta, "geoms", [falta]):
                    if g.area > 1e-5 and any(g.bounds[0] - 0.05 < x.s < g.bounds[2] + 0.05 for x in f.apoios):
                        assert any(min(r[1], g.bounds[2]) > max(r[0], g.bounds[0]) and min(r[3], g.bounds[3]) > max(r[2], g.bounds[1]) for r in f.recortes), (d, chave, g.bounds)
        piores.append(max(x.aproveitamento for *_p, casos in pecas for x in casos))
    assert max(piores) <= 1.05 * min(piores), piores


def test_a_viga_da_borda_que_para_no_meio_do_piso_nao_segura_o_vao_seguinte():
    """A barra da borda vai de 0 a 3 m: no montante em cima da viga de x = 3 o vão de 0 a 3 fica deitado nela, e o de 3 a 4,5 perde a chapa em cima da viga."""
    from estructo.modelo import macros_piso as mp
    _p, e = _mezanino()
    e.barras_metalicas.append(bm.BarraMetalica("BB", inicio=(0.0, 0.0, COTA - 0.10), fim=(3.0, 0.0, COTA - 0.10), perfil=PERFIL, funcao="Barra"))
    os_apoios = mp.apoios(mp.vigas(e), *map(np.array, ((0.0, 0.0, COTA), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))), COTA)
    deitam = mp.ao_longo(mp.vigas(e), *map(np.array, ((0.0, 0.0, COTA), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))), COTA)
    no_meio, no_fim = (1.42, 1.58, -0.06, 0.06), (2.92, 3.08, -0.06, 0.06)
    fs = mp.faixas(box(0.0, 0.0, 6.0, 1.0), os_apoios, deitam, [no_meio, no_fim])
    assert {r[:2] for f in fs for r in f.recortes} == {no_fim[:2]}


@pytest.mark.parametrize("cantoneira", ['L 2" × 1/8"', 'L 3" × 1/4"'])
@pytest.mark.parametrize("largura", [0.40, 0.50, 0.70, 1.00])
def test_as_nervuras_de_cantoneira_nao_entram_uma_na_outra(cantoneira, largura):
    pecas, _q = _xadrez_com_placas((0.0, 2.5, 5.0), largura=largura, nervura="Cantoneira", cantoneira=cantoneira)
    for chave, _forma, _fs, nervuras, _casos in pecas:
        for n in nervuras:
            for m in nervuras:
                if n is not m and n.t <= m.t and min(n.s1, m.s1) > max(n.s0, m.s0):
                    assert m.t - n.t - n.secao.largura >= 0.02, (chave, n.t, m.t)


def test_a_nervura_que_acaba_no_recorte_do_montante_tem_outra_ao_lado_que_chega():
    """O recorte da placa passa da mesa: a que acaba nele passa a carga da ponta pela chapa à do lado, que tem chapa até a viga."""
    from shapely.geometry import LineString
    from estructo.modelo import macros_piso as mp
    no_recorte = 0
    for largura in (0.40, 0.50, 1.00):
        _p, e, c = _com_piso(piso=cj.DE_XADREZ, contorno=True, largura=largura, variavel=5.0)
        _gc(e, c, fixacao=cj.COM_PLACA)
        c = _atual(e, c)
        s = mp.resolver(c, cj.conferir(cj.PISO, c.parametros), e)
        for q in s.pecas:
            chegam, nao = {}, []
            for x in [x for k, i in c.criadas.items() if k.startswith(f"{q.chave}N") for x in e.chapas_metalicas if x.id == i]:
                xs = [k[0] for k in x.contorno]
                (s0, t), (s1, _t) = s.local(x.ponto(min(xs), 0.0)), s.local(x.ponto(max(xs), 0.0))
                for eixo, a, b in ((1.5 * round(s0 / 1.5), s0 - 0.01, s0), (1.5 * round(s1 / 1.5), s1, s1 + 0.01)):
                    lado = (eixo, a >= eixo)
                    if LineString([(a, t), (b, t)]).difference(q.forma.buffer(1e-6)).length < 1e-4:
                        chegam.setdefault(lado, []).append(t)
                    else:
                        nao.append((lado, t))
            for lado, t in nao:
                assert min(abs(t - x) for x in chegam[lado]) <= 0.25, (largura, q.chave, lado, t)
            no_recorte += len(nao)
    assert no_recorte


def _aproveitamentos(e) -> list:
    from estructo.aco import pisos
    from estructo.aco.escadas import CRITERIOS
    return [(x.aproveitamento, x.motivo) for x in pisos.verificar(e, CRITERIOS)]


@pytest.mark.parametrize("fixacao", [cj.EM_CIMA, cj.COM_PLACA])
@pytest.mark.parametrize("piso", [dict(piso=cj.DE_GRADE, requadro=cj.SEMPRE), dict(piso=cj.DE_GRADE), dict(piso=cj.DE_XADREZ), dict(piso=cj.DE_XADREZ, largura=0.8)])
@pytest.mark.parametrize("abertura", [None, (1.8, 1.1, 2.7, 1.9), (1.8, 3.0, 2.7, 4.0), (3.2, 0.5, 4.2, 2.5)])
def test_peca_boa_continua_boa_com_o_guarda_corpo(abertura, piso, fixacao):
    """Os casos da 3ª revisão: a tira entre o montante e a borda sem nervura, o retalho do canto entre duas placas e a peça que fica em cima do requadro."""
    _p, e, c = _com_piso(*(_abertura(*abertura) if abertura else ()), contorno=True, **piso)
    ((antes, motivo),) = _aproveitamentos(e)
    assert motivo == ""
    _gc(e, c, fixacao=fixacao)
    depois = _aproveitamentos(e)
    assert [m for _x, m in depois] == [""]
    # o recorte da placa tira 18 cm do apoio; quem já passava continua passando
    assert depois[0][0] <= max(1.0, 1.5 * antes)
    assert "sem dois apoios" not in _avisos(e, _atual(e, c))


@pytest.mark.parametrize("fixacao", [cj.EM_CIMA, cj.COM_PLACA])
def test_a_viga_da_borda_nao_perde_a_carga_por_causa_dos_recortes(fixacao):
    """À mão: a viga em x = 0 leva meio vão de 0,75 m nos 3,985 m de piso (4 m menos três juntas de 5 mm); a em x = 1,5, o dobro. Os recortes não mudam isso:
    a faixa cortada se pendura nas vizinhas, que assentam na mesma viga. A carga por m² leva o peso da macro inteira, e a área é a que ficou."""
    from estructo.cargas import pisos_metalicos as pc
    _p, e, c = _com_piso(contorno=True)
    _gc(e, c, fixacao=fixacao)
    area = sum(Polygon(x.contorno).area for x in _pecas(e, _atual(e, c)).values())
    por_x = {}
    for x in pc.cargas(e):
        if abs(x.a[0] - x.b[0]) < 1e-6:
            por_x[round(x.a[0], 2)] = por_x.get(round(x.a[0], 2), 0.0) + x.variavel * math.dist(x.a, x.b)
    q = _atual(e, c).parametros.get("variavel", cj.conferir(cj.PISO, {})["variavel"])
    for x, largura in ((0.0, 0.75), (1.5, 1.5), (3.0, 1.5), (4.5, 1.5), (6.0, 0.75)):
        assert por_x[x] == pytest.approx(q * largura * 3.985 * area / (6 * 3.985), rel=0.006)


def test_a_peca_que_fica_em_cima_do_requadro_pesa_nele():
    from estructo.cargas import pisos_metalicos as pc
    _p, e, c = _com_piso(*_abertura(1.8, 1.1, 2.7, 1.9), contorno=True, piso=cj.DE_XADREZ)
    _gc(e, c, fixacao=cj.COM_PLACA)
    c = _atual(e, c)
    chapas = {x.id: x for x in e.chapas_metalicas}
    g, _q = pc.por_area(c, chapas, {b.id: b for b in e.barras_metalicas})
    area = sum(Polygon(x.contorno).area for x in _pecas(e, c).values())
    total = sum(x.permanente * math.dist(x.a, x.b) for x in pc.cargas(e))
    assert pc.sem_apoio(e) == [] and total == pytest.approx(g * area, rel=1e-6)


@pytest.mark.parametrize("piso", [cj.DE_GRADE, cj.DE_XADREZ])
@pytest.mark.parametrize("onde", [cj.SO_BORDAS, cj.SO_ABERTURAS, cj.BORDAS_E_ABERTURAS])
def test_o_recorte_do_montante_nao_vira_balanco(onde, piso):
    """O aproveitamento da peça só pode subir pela carga a mais do recorte: a carga em 1,27 no máximo, e a força concentrada em menos largura."""
    from estructo.aco import pisos
    _p, e, c = _com_piso(*ABERTURA, contorno=True, piso=piso)

    def pior() -> float:
        from estructo.aco.escadas import CRITERIOS
        (x,) = pisos.verificar(e, CRITERIOS)
        assert x.aproveitamento is not None, x.motivo
        return x.aproveitamento
    antes = pior()
    _gc(e, c, onde=onde)
    assert pior() <= 1.35 * antes


@pytest.mark.parametrize("piso", [cj.DE_GRADE, cj.DE_XADREZ])
@pytest.mark.parametrize("abertura", [(1.8, 1.1, 2.7, 1.9), (3.2, 0.5, 4.2, 2.5), (0.3, 2.2, 1.2, 3.4), (4.7, 1.0, 5.8, 1.6)])
def test_com_o_requadro_automatico_a_primeira_vez_ja_e_a_ultima(abertura, piso):
    _p, e, c = _com_piso(*_abertura(*abertura), contorno=True, requadro=cj.AUTOMATICO, piso=piso)
    barras, previsto = set(c.barras), cj.gerar(cj.ConjuntoMetalico("GX", cj.GUARDA_CORPO, [], (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), [c.id], {}), e.barras_metalicas, **cj.entorno(e))
    g = _gc(e, c)
    assert set(_atual(e, c).barras) == barras                 # o recorte dos montantes não põe nem tira requadro
    assert len(g.barras) == len(previsto)                     # e sai o que a prévia mostrou
    antes = sorted((b.inicio, b.fim) for b in _das(e, g).values())
    cm.aplicar(e, cj.lancar(e, copy.deepcopy(_atual(e, g))))
    assert sorted((b.inicio, b.fim) for b in _das(e, _atual(e, g)).values()) == antes


@pytest.mark.parametrize("aberturas, piso", [
    (((3.2, 1.2, 4.1, 1.7), (0.35, 0.6, 0.85, 1.4)), dict(piso=cj.DE_GRADE, largura=1.2)),
    (((0.35, 0.6, 0.85, 1.4), (3.2, 0.3, 3.7, 0.8)), dict(piso=cj.DE_XADREZ)),
    (((0.35, 0.6, 0.85, 1.4), (3.2, 0.3, 3.7, 0.8)), dict(piso=cj.DE_GRADE)),
    (((3.2, 1.2, 4.1, 1.7), (1.8, 0.6, 2.7, 1.4)), dict(piso=cj.DE_XADREZ, largura=1.2))])
def test_o_guarda_corpo_nao_tira_barra_do_requadro_automatico(aberturas, piso):
    _p, e, c = _com_piso(*(p for a in aberturas for p in _abertura(*a)), contorno=True, requadro=cj.AUTOMATICO, **piso)

    def requadro():
        return sorted((b.inicio, b.fim) for b in _das(e, _atual(e, c)).values() if b.funcao == bm.REQUADRO)
    antes = requadro()
    _gc(e, c)
    assert len(antes) > 3 and requadro() == antes
    # nem sobra uma lingueta estreita em balanço ao lado do montante: a chapa que passava continua passando
    if piso["piso"] == cj.DE_XADREZ:
        assert _aproveitamentos(e)[0][0] <= 1.0


def test_nenhum_montante_fora_do_aco():
    _p, e, c = _com_piso(*ABERTURA, contorno=True)
    g = _gc(e, c)
    mesas = [q for q in pa.prismas(e, {x for x in g.base if x != c.id and any(b.id == x for b in e.barras_metalicas)})]
    faixas = [box(*q.caixa[0][:2], *q.caixa[1][:2]) for q in mesas] + [box(x - 0.05, -0.5, x + 0.05, 4.5) for x in (0.0, 6.0)]
    for x in _postes(e, g).values():
        a, b = x.inicio[:2]
        assert any(f.buffer(1e-4).contains(box(a - 0.025, b - 0.025, a + 0.025, b + 0.025)) for f in faixas), x.nome


# --- o piso em volta dele ---------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("piso", [cj.DE_GRADE, cj.DE_XADREZ])
@pytest.mark.parametrize("fixacao", [cj.EM_CIMA, cj.COM_PLACA])
def test_o_piso_se_recorta_em_volta_e_nada_se_cruza(piso, fixacao):
    p, e, c = _com_piso(*ABERTURA, contorno=True, piso=piso)
    antes = [x.mensagem for x in validar(p) if x.severidade == ERRO]
    g = _gc(e, c, fixacao=fixacao)
    c = _atual(e, c)
    assert _batem(e, g, c) == []
    assert [x.mensagem for x in validar(p) if x.severidade == ERRO] == antes
    assert sem_contato(e) == []


def test_o_rodape_nao_toma_mais_a_borda_do_piso():
    """Era o defeito: com o guarda-corpo nas vigas, o rodapé atravessava a espessura do piso e a borda inteira recuava."""
    _p, e, c = _com_piso()
    _por(e, cj.GUARDA_CORPO, base=[e.pavimentos[1].vigas[0].id], fixacao=cj.EM_CIMA)
    area = sum(Polygon(x.contorno).area for x in _pecas(e, _atual(e, c)).values())
    # 6 × 4 menos três juntas de 5 mm; na viga cabem cinco montantes (0,15 a 4,85 a cada 1,175; no piso, os de 1,325, 2,50 e 3,675 − 0,50, e os das
    # pontas), e cada recorte tira até a meia largura de 25 mm mais 15 de folga, por 80
    cheia = 6 * (4 - 0.015)
    assert cheia - 6 * 0.040 * 0.080 - 1e-6 <= area < cheia


def test_pelas_vigas_sobe_ao_piso():
    _p, e, c = _com_piso()
    g = _por(e, cj.GUARDA_CORPO, base=[e.pavimentos[1].vigas[0].id])
    assert {round(x.inicio[2], 4) for k, x in _das(e, g).items() if k.endswith("CM")} == {round(PISA + 1.10 - TUBO / 2, 4)}
    # e sem piso fica como era: da face da viga
    _p, e = _mezanino()
    g = _por(e, cj.GUARDA_CORPO, base=[e.pavimentos[1].vigas[0].id])
    assert {round(x.inicio[2], 4) for k, x in _das(e, g).items() if k.endswith("CM")} == {round(COTA + 1.10 - TUBO / 2, 4)}


# --- um segue o outro -------------------------------------------------------------------------------------------------------------------
def test_o_guarda_corpo_segue_o_piso_que_muda_e_desfaz():
    _p, e, c = _com_piso(*ABERTURA)
    g = _gc(e, c)
    antes = copy.deepcopy(e)
    novo = copy.deepcopy(_atual(e, c))
    novo.pontos[4:] = _abertura(1.8, 1.1, 2.6, 1.9)                                 # 10 cm mais estreita
    novo.parametros["piso"] = cj.DE_XADREZ
    dif = cj.lancar(e, novo)
    cm.aplicar(e, dif)
    xs = {round(x.inicio[0], 3) for k, x in _das(e, _atual(e, g)).items() if k.startswith("C") and k.endswith("CM")}
    assert xs == {1.75, 2.65}
    t = next(iter(_pecas(e, _atual(e, c)).values())).espessura / 1000
    assert _das(e, _atual(e, g))["ACM"].inicio[2] == pytest.approx(COTA + t + 1.10 - TUBO / 2)
    assert _batem(e, _atual(e, g), _atual(e, c)) == []
    cm.reverter(e, dif)
    for campo in ("conjuntos_metalicos", "barras_metalicas", "chapas_metalicas", "soldas_metalicas"):
        assert sorted(getattr(e, campo), key=lambda x: x.id) == sorted(getattr(antes, campo), key=lambda x: x.id)


def test_apagar_o_guarda_corpo_fecha_o_piso_e_devolve_o_rodape():
    _p, e, c = _com_piso(*ABERTURA)
    antes = {k: x.contorno for k, x in _pecas(e, c).items()}
    r = {k for k in c.criadas if k[:2] == "PL" and "R" in k}
    g = _gc(e, c)
    assert {k: x.contorno for k, x in _pecas(e, _atual(e, c)).items()} != antes
    cm.aplicar(e, cm.apagar(e, [*g.barras.values(), g.id], propagar=True))
    c = _atual(e, c)
    assert {k: x.contorno for k, x in _pecas(e, c).items()} == antes and r <= set(c.criadas)
    assert not [b for b in e.barras_metalicas if b.funcao == bm.GUARDA_CORPO]


def test_apagar_o_piso_leva_o_guarda_corpo_dele():
    _p, e, c = _com_piso(*ABERTURA)
    _gc(e, c)
    pecas = [x.id for x in _pecas(e, _atual(e, c)).values()]
    todas = [i for i in _atual(e, c).criadas.values() if any(i == q.id for q in e.chapas_metalicas)]
    cm.aplicar(e, cm.apagar(e, [*todas, *_atual(e, c).barras.values(), c.id], propagar=True))
    assert pecas and not (e.conjuntos_metalicos or e.barras_metalicas or e.chapas_metalicas or e.parafusos_metalicos or e.soldas_metalicas)


def test_copiar_leva_os_dois_ligados():
    _p, e, c = _com_piso(*ABERTURA)
    g = _gc(e, c)
    ids = [*(v.id for v in e.pavimentos[1].vigas), *(p.id for p in e.pilares), *(x.id for x in e.chapas_metalicas), *(b.id for b in e.barras_metalicas)]
    cm.aplicar(e, cm.copiar(e, [*ids, *cj.inteiros(e, ids)], 0.0, 10.0))
    piso = next(x for x in e.conjuntos_metalicos if x.tipo == cj.PISO and x.id != c.id)
    gc = next(x for x in e.conjuntos_metalicos if x.tipo == cj.GUARDA_CORPO and x.id != g.id)
    assert piso.id in gc.base and c.id not in gc.base
    assert len(gc.barras) == len(g.barras)


def test_vai_e_volta_do_arquivo(tmp_path):
    p, e, c = _com_piso(*ABERTURA)
    _gc(e, c)
    arq.salvar(p, tmp_path / "x.json")
    lido = arq.abrir(tmp_path / "x.json").edificios[0]
    assert lido.conjuntos_metalicos == e.conjuntos_metalicos and lido.barras_metalicas == e.barras_metalicas


def test_refazer_sem_mudar_nada_nao_troca_ids():
    _p, e, c = _com_piso(*ABERTURA)
    g = _gc(e, c)
    b, q = dict(g.barras), dict(_atual(e, c).criadas)
    cm.aplicar(e, cj.lancar(e, copy.deepcopy(_atual(e, g))))
    cm.aplicar(e, cj.lancar(e, copy.deepcopy(_atual(e, c))))
    assert _atual(e, g).barras == b and _atual(e, c).criadas == q


# --- onde ele se interrompe -------------------------------------------------------------------------------------------------------------
def test_piso_vizinho_no_mesmo_nivel_nao_ganha_guarda_corpo_na_divisa():
    _p, e = _mezanino()
    a = _por(e, cj.PISO, [(0.0, 0.0, COTA), (3.0, 0.0, COTA), (3.0, 4.0, COTA), (0.0, 4.0, COTA)])
    _por(e, cj.PISO, [(3.0, 0.0, COTA), (6.0, 0.0, COTA), (6.0, 4.0, COTA), (3.0, 4.0, COTA)])
    g = _gc(e, a)
    assert {round(x.inicio[0], 3) for x in _postes(e, g).values()} == {0.0}


def test_o_piso_vizinho_que_sai_ou_recua_fecha_a_divisa():
    def piso(a, b):
        return [(a, 0.0, COTA), (b, 0.0, COTA), (b, 4.0, COTA), (a, 4.0, COTA)]

    def xs():
        return {round(x.inicio[0], 3) for x in _postes(e, _atual(e, g)).values()}
    _p, e = _mezanino()
    a, b = _por(e, cj.PISO, piso(0.0, 3.0)), _por(e, cj.PISO, piso(3.0, 6.0))
    g = _gc(e, a)
    assert xs() == {0.0}
    recuado = copy.deepcopy(_atual(e, b))
    recuado.pontos = piso(4.5, 6.0)
    cm.aplicar(e, cj.lancar(e, recuado))
    assert xs() == {0.0, 3.0}
    recuado = copy.deepcopy(_atual(e, b))
    recuado.pontos = piso(3.0, 6.0)
    cm.aplicar(e, cj.lancar(e, recuado))
    assert xs() == {0.0}
    b = _atual(e, b)
    cm.aplicar(e, cm.apagar(e, [i for i in b.criadas.values() if any(i == q.id for q in e.chapas_metalicas)], propagar=True))
    assert b.id not in {x.id for x in e.conjuntos_metalicos} and xs() == {0.0, 3.0}


def test_apagar_o_piso_desce_o_guarda_corpo_das_vigas():
    _p, e, c = _com_piso()
    g = _por(e, cj.GUARDA_CORPO, base=[e.pavimentos[1].vigas[0].id])
    c = _atual(e, c)
    cm.aplicar(e, cm.apagar(e, [i for i in c.criadas.values() if any(i == q.id for q in e.chapas_metalicas)], propagar=True))
    assert {round(x.inicio[2], 4) for k, x in _das(e, _atual(e, g)).items() if k.endswith("CM")} == {round(COTA + 1.10 - TUBO / 2, 4)}


def test_a_chegada_da_escada_fica_aberta():
    _p, e, c = _com_piso(contorno=True)
    _por(e, cj.ESCADA, [(3.0, -4.0, 0.0), (3.0, 0.0, COTA)])
    g = _gc(e, c)
    # a escada de 1,00 m chega em x = 3,00: nada entre as longarinas, de 2,50 a 3,50
    for k, x in _das(e, g).items():
        if abs(x.inicio[1]) < 1e-6 and abs(x.fim[1]) < 1e-6:
            assert max(x.inicio[0], x.fim[0]) <= 2.50 + 1e-6 or min(x.inicio[0], x.fim[0]) >= 3.50 - 1e-6, k
    assert [x for x in _postes(e, g).values() if abs(x.inicio[1]) < 1e-6]


def test_a_escada_lancada_depois_abre_e_apagada_fecha():
    _p, e, c = _com_piso(contorno=True)
    g = _gc(e, c)
    fechado = sorted((b.inicio, b.fim) for b in _das(e, g).values())

    def corrimao() -> float:
        return sum(x.comprimento for k, x in _das(e, _atual(e, g)).items() if k.endswith("CM"))
    s = _por(e, cj.ESCADA, [(3.0, -4.0, 0.0), (3.0, 0.0, COTA)])
    assert corrimao() < 20.0 - 1.0 + 1e-6
    ids = [*s.barras.values(), *(i for i in s.criadas.values() if any(i == q.id for q in e.chapas_metalicas))]
    cm.aplicar(e, cm.apagar(e, [*ids, *cj.inteiros(e, ids)], propagar=True))
    assert s.id not in {x.id for x in e.conjuntos_metalicos}
    assert sorted((b.inicio, b.fim) for b in _das(e, _atual(e, g)).values()) == fechado


def test_braco_do_montante_conta_da_viga():
    """1,10 m do piso, menos meio corrimão, mais os 30 mm da grade: 1,109 m, com 1,00 kN/m e os montantes do meio a 1,175 m ou menos."""
    from estructo.aco import verificacao_edificio as ve
    from estructo.aplicacoes import pilares_do_modelo as pdm
    p, e, c = _com_piso()
    g = _gc(e, c, fixacao=cj.EM_CIMA)
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    linha = next(x for x in r.perfis if x.tipo == bm.GUARDA_CORPO and x.elemento_id in {b.id for b in _postes(e, g).values()})
    assert linha.comprimento == pytest.approx(1.109, abs=1e-3)


def test_o_pilar_que_segue_para_cima_interrompe():
    _p, e, c = _com_piso(contorno=True)
    e.barras_metalicas.append(bm.BarraMetalica("PX", inicio=(0.0, 2.0, 0.0), fim=(0.0, 2.0, 6.0), perfil="HP 250 × 62,0", funcao="Barra"))
    cm.aplicar(e, cj.lancar(e, copy.deepcopy(c)))
    g = _gc(e, _atual(e, c))
    for k, x in _das(e, g).items():
        if abs(x.inicio[0]) < 1e-6 and abs(x.fim[0]) < 1e-6:
            assert not min(x.inicio[1], x.fim[1]) < 2.0 < max(x.inicio[1], x.fim[1]), k


def test_dois_no_mesmo_lugar_recusa_e_um_para_cada_coisa_passa():
    _p, e, c = _com_piso(*ABERTURA)
    _gc(e, c, onde=cj.SO_BORDAS)
    with pytest.raises(cm.ComandoRecusado, match="já guarda este piso"):
        _gc(e, _atual(e, c))
    _gc(e, _atual(e, c), onde=cj.SO_ABERTURAS, altura=1.30)
    assert len([x for x in e.conjuntos_metalicos if x.tipo == cj.GUARDA_CORPO]) == 2
    with pytest.raises(cm.ComandoRecusado, match="não tem borda livre nem abertura"):
        _p, e, c = _com_piso()
        _gc(e, c, onde=cj.SO_ABERTURAS)


# --- cargas -----------------------------------------------------------------------------------------------------------------------------
def test_o_peso_vai_pelos_montantes_e_a_soma_e_a_das_pecas():
    from estructo.aco.materiais import PESO_ESPECIFICO
    from estructo.aco.secoes import secao
    _p, e, c = _com_piso(*ABERTURA)
    g = _gc(e, c)
    pesos = gcs.pesos(e)
    chapas = {x.id: x for x in e.chapas_metalicas}
    total = sum(secao(b.perfil).area * b.comprimento for b in _das(e, g).values()) * PESO_ESPECIFICO
    total += sum(chapas[i].area * chapas[i].espessura / 1000 for i in g.criadas.values() if i in chapas) * PESO_ESPECIFICO
    assert sum(pesos.values()) == pytest.approx(total, rel=0.01)
    # cinco montantes em cada viga da borda e dois em cada uma das quatro barras do requadro: 18
    v = e.pavimentos[1].vigas
    assert len(_postes(e, g)) == 18
    assert pesos[v[0].id] == pytest.approx(sum(pesos.values()) * 5 / 18) and pesos[v[-1].id] == pytest.approx(pesos[v[0].id])
    assert all(pesos[i] == pytest.approx(sum(pesos.values()) * 2 / 18) for i in c.barras.values() if i in pesos) and len(pesos) == 6


# --- a abertura encostada na divisa ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("y", [1.55, 1.70, 1.80])
@pytest.mark.parametrize("requadro", [cj.SEMPRE, cj.SEM_REQUADRO])
def test_abertura_encostada_na_borda_do_piso(y, requadro):
    """O arredondamento deixava um fio de largura zero entre a abertura e a borda, e o contorno da peça se cruzava."""
    _p, e = _mezanino()
    c = _por(e, cj.PISO, [(0.0, 0.0, COTA), (6.0, 0.0, COTA), (6.0, y, COTA), (0.0, y, COTA), *_abertura(1.8, y - 0.4, 2.7, y)], requadro=requadro)
    formas = [Polygon([x.ponto(*q)[:2] for q in x.contorno]) for x in _pecas(e, c).values()]
    assert all(f.is_valid for f in formas)
    # y × 6 menos a abertura de 0,90 × 0,40 e as juntas de 5 mm, que juntas não passam de 40 cm²·m
    assert 0.0 <= 6 * y - 0.9 * 0.4 - sum(f.area for f in formas) <= 0.005 * (6 + 2 * y) + 1e-6


# --- na tela --------------------------------------------------------------------------------------------------------------------------
def test_na_janela_um_clique_no_piso(qtbot):
    p, e, c = _com_piso(*ABERTURA)
    w = _janela(qtbot, p, e)
    w.usar(cj.GUARDA_CORPO)
    assert "piso metálico" in w.rotulo_instrucao.text()
    pecas = {x.id for x in _pecas(e, c).values()}
    viga = e.pavimentos[1].vigas[0].id
    w._peca_clicada(viga, False)
    assert set(w.selecao) == {viga}
    w._peca_clicada(next(iter(pecas)), False)                            # o piso toma o lugar da viga
    assert pecas <= set(w.selecao) and viga not in w.selecao
    assert "18 montantes" in w.painel.resumo.text() and w.quadro.previa
    w._peca_clicada(viga, False)                                         # e a viga, o do piso
    assert set(w.selecao) == {viga}
    w._peca_clicada(next(iter(pecas)), False)
    assert w.aplicar_macro()
    g = next(x for x in e.conjuntos_metalicos if x.tipo == cj.GUARDA_CORPO)
    assert g.base[0] == c.id and w.macro is g and len(_postes(e, g)) == 18
    w.apagar_macro()
    assert [x.tipo for x in e.conjuntos_metalicos] == [cj.PISO]


def test_laje_vizinha_no_mesmo_nivel_interrompe():
    _p, e, c = _com_piso()
    e.pavimentos[1].lajes.append(el.Laje(nome="L1", contorno=[(6.0, -0.5), (9.0, -0.5), (9.0, 4.5), (6.0, 4.5)], espessura=0.12))
    g = _gc(e, c)
    assert {round(x.inicio[0], 3) for x in _postes(e, g).values()} == {0.0}
