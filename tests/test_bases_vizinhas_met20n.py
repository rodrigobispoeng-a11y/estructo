"""MET.20n: bases de pilar metálico vizinhas na mesma fundação (D-3554).

Oráculos: áreas projetadas contadas em retângulos e o grupo inteiro da EN 1992-4 (7.2.1.4) repartido entre as duas bases; contorno homotético da EN 1992-1-1 (6.7)
parado no meio do vão entre as placas.
"""
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import ancoragem as anc
from estructo.aco import base_pilar as bp
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_projeto as lgp
from tests.test_base_na_fundacao_met20k import _bases, _leitura, _sapata
from tests.test_joelho_e_cumeeira_as4h import COLUNA, portico
from tests.test_ligacoes_do_projeto_met29 import galpao

QUATRO = [(i * 150.0, j * 150.0) for i in (-1, 1) for j in (-1, 1)]


def _p(*vizinhas, tipo=anc.GANCHO, hef=200.0, **k):
    a = tipo and anc.Ancoragem(tipo, 19.05, anc.ACOS[tipo][0], hef)
    p = lt.Parametros(tipo=lt.BASE, casos={"": (0.0,) * 6}, pilar=gd.barra("Pilar", "HP 250 × 62,0", "ASTM A572 Gr. 50"), placa_x=400, placa_y=400, embutimento=hef,
                      ancoragem=a, cortante=bp.ARRUELAS, furos=lt.Furacao(19.05, "ASTM A36", posicoes=QUATRO), bloco_x=4000.0, bloco_y=2000.0, bloco_h=600.0,
                      vizinhas=(vizinhas,) if vizinhas else ())
    return replace(p, **k)


def _conferencias(p, tracoes=(10.0,) * 4, cortes=(5.0, 0.0)):
    b = lt.montar(p).base
    e = bp.EsforcoBase(0.0, (0.0, 0.0), 0.0, 0.0, np.zeros(1), {c.nome: (t, 5.0) for c, t in zip(b.chumbadores, tracoes)}, 20.0, {c.nome: cortes for c in b.chumbadores})
    return {c.titulo: c for _g, _e, c in anc.verificar(b, e)}


def _passos(c):
    return {x.simbolo: x.valor for x in c.passos}


def _ao_lado(x=700.0, y=0.0, **k):
    return lt.Vizinha("P2", x, y, **k)


# --- o cone -------------------------------------------------------------------------------------------------------------
def test_cada_base_fica_com_a_metade_do_cone_do_grupo_inteiro():
    """hef 200, ccr 300. Só uma base: (300 + 300 + 300)² = 810.000 mm². Com outra igual a 700 mm, os chumbadores de dentro ficam a 400 mm e o cone para no
    meio, a 200 mm: (300 + 300 + 200) × 900. As duas juntas dão (700 + 300 + 600) × 900, o dobro disso: a do grupo de oito chumbadores."""
    so, com = (_passos(_conferencias(p)["Cone de concreto"]) for p in (_p(), _p(_ao_lado())))
    assert (so["Ac"], com["Ac"]) == pytest.approx((810_000.0, 720_000.0))
    oito = anc.Grupo(np.array([(x + dx, y) for x, y in QUATRO for dx in (0.0, 700.0)]), 4000.0, 2000.0)
    assert oito.area(300.0) == pytest.approx(2 * com["Ac"])
    assert com.pop("Ac sem a base vizinha") == pytest.approx(810_000.0)                 # na memória, a área antes de repartir
    assert {k: v for k, v in so.items() if k != "Ac"} == {k: v for k, v in com.items() if k != "Ac"}


@pytest.mark.parametrize("n_b", [0.0, 0.3, 0.7, 1.0])
def test_a_reparticao_fica_a_favor_da_seguranca_com_forcas_diferentes(n_b):
    """Dois chumbadores isolados a s = 400 < scr = 600, com 1 e `n_b` da força que a repartição deixa passar. No grupo dos dois, com a excentricidade da
    7.2.1.4 (6), a soma não passa da resistência."""
    a, s, scr = anc.Ancoragem(anc.GANCHO, 19.05, anc.A36, 200.0), 400.0, 600.0
    pts = np.array([(0.0, 0.0), (s, 0.0)])
    um = anc.cone(a, anc.Grupo(pts[:1], 9000.0, 9000.0, (pts[1:],)), 25.0).rd
    e = s / 2 - n_b * s / (1 + n_b)
    dois = anc.cone(a, anc.Grupo(pts, 9000.0, 9000.0), 25.0, (e, 0.0)).rd
    assert um * (1 + n_b) <= dois * (1 + 1e-9)
    assert um == pytest.approx(anc.cone(a, anc.Grupo(pts[:1], 9000.0, 9000.0), 25.0).rd * (s / 2 + scr / 2) / scr)


def test_longe_ou_so_em_outro_no_nao_muda():
    longe = _conferencias(_p(_ao_lado(901.0)))["Cone de concreto"]                      # 601 mm entre os chumbadores de dentro > 2·ccr
    assert _passos(longe) == _passos(_conferencias(_p())["Cone de concreto"])
    # dois nós com o mesmo detalhe: vale o pior, e não a soma das vizinhas
    dois = replace(_p(), vizinhas=((_ao_lado(),), (_ao_lado(-800.0),)))
    assert _passos(_conferencias(dois)["Cone de concreto"])["Ac"] == pytest.approx(720_000.0)


def test_girada_e_com_detalhe_proprio():
    """A vizinha girada de 90°, com dois chumbadores em x = ±250 dela, fica com eles em y = ±250: a 700 mm, a 550 dos de dentro, o corte é no meio."""
    v = _ao_lado(giro=90.0, placa=(700.0, 300.0), chumbadores=((-250.0, 0.0), (250.0, 0.0)))
    q = v.no_lugar(_p())
    assert sorted(map(tuple, np.round(q.chumbadores, 6))) == [(700.0, -250.0), (700.0, 250.0)]
    assert (*q.placa.min(axis=0), *q.placa.max(axis=0)) == pytest.approx((550.0, -350.0, 850.0, 350.0))


def test_o_quimico_e_a_alavanca_tambem_repartem():
    so, com = (_conferencias(p) for p in (_p(tipo=anc.QUIMICO), _p(_ao_lado(500.0), tipo=anc.QUIMICO)))
    for t in ("Aderência da resina com o cone", "Cone de concreto", "Ruptura do concreto por alavanca"):
        assert com[t].rd < so[t].rd


def test_h_ef_reduzido_conta_o_espaco_ate_a_vizinha():
    """7.2.1.4 (8), faixa estreita com três bordas perto: c1,max / ccr = 200/300, e s até a vizinha, 500/600, manda."""
    g = anc.Grupo(np.array([(-1800.0, 0.0)]), 4000.0, 400.0)
    assert g.reduzir(200.0, 300.0) == pytest.approx(200 * 200 / 300)
    assert replace(g, vizinhos=(np.array([(-1300.0, 0.0)]),)).reduzir(200.0, 300.0) == pytest.approx(200 * 500 / 600)


# --- a borda ------------------------------------------------------------------------------------------------------------
def _borda(vizinhos, c1=200.0, h=90000.0, trans=60000.0):
    """Uma base de um chumbador a c1 da borda e as outras, cada uma com um. Com 90 m de altura a borda lateral, de cortante paralelo, não manda; na da
    frente a altura não entra a partir de 1,5·c1."""
    a, L = anc.Ancoragem(anc.GANCHO, 19.05, anc.A36, 200.0), 20000.0
    p = np.array([(L / 2 - c1, 0.0)])
    return anc.borda(a, anc.Grupo(p, L, trans, tuple(p + v for v in vizinhos)), 25.0, h, 10.0, (1.0, 0.0))


def test_a_borda_reparte_a_largura():
    """c1 200: a ruptura vai 1,5·c1 = 300 para cada lado. Vizinho a 400 mm ao longo da borda disputa 200 mm: 400 + 200/2. Entre dois, a ±400: 200 + 2 · 100."""
    assert _passos(_borda([]))["Ac"] == pytest.approx(600.0 * 300.0)
    assert _passos(_borda([(0.0, 400.0)]))["Ac"] == pytest.approx(500.0 * 300.0)
    assert _passos(_borda([(0.0, 400.0), (0.0, -400.0)]))["Ac"] == pytest.approx(400.0 * 300.0)


def test_a_ruptura_de_tras_leva_a_da_frente():
    """V0 = 1,7·d^α·lf^β·√fck·c1^1,5, com α = 0,1·√(lf/c1) e β = 0,1·(d/c1)^0,2. d 19,05, lf 200, fck 25:
    c1 200: α 0,1, β 0,06248: 1,3428·1,3924·8,5·2828,4 = 44,95 kN;
    c1 330: α 0,07785, β 0,05652: 1,2580·1,3491·8,5·5994,7 = 86,48 kN; metade, 43,24, menos que a ruptura da própria: manda a de trás;
    c1 350: α 0,07559, β 0,05586: 1,2496·1,3444·8,5·6547,9 = 93,50 kN; metade, 46,75: manda a da própria."""
    v0 = lambda c1: _passos(_borda([], c1))["V0Rk,c"]  # noqa: E731
    assert (v0(200.0), v0(330.0), v0(350.0)) == pytest.approx((44.95, 86.48, 93.50), rel=1e-3)
    assert _borda([(-130.0, 0.0)]).rd == pytest.approx(43.24 / 1.5, rel=1e-3)
    assert _borda([(-150.0, 0.0)]).rd == pytest.approx(44.95 / 1.5, rel=1e-3)
    assert _borda([(150.0, 0.0)], 350.0).rd == pytest.approx(46.75 / 1.5, rel=1e-3)
    assert _passos(_borda([(-130.0, 0.0)]))["Bases na mesma ruptura"] == 2


@pytest.mark.parametrize("h, trans", [(90000.0, 60000.0), (600.0, 60000.0), (600.0, 1000.0), (250.0, 1600.0)])
@pytest.mark.parametrize("passo", [20.0, 118.0, 200.0, 900.0])
@pytest.mark.parametrize("bases", [2, 3, 4])
def test_as_da_fila_juntas_nao_passam_da_ruptura_de_tras(bases, passo, h, trans):
    """A ruptura que sai da última leva todas: a soma do que se libera não passa do que ela resiste sozinha."""
    c = [200.0 + passo * i for i in range(bases)]
    soma = sum(_borda([(ci - cj, 0.0) for cj in c if cj != ci], ci, h, trans).rd for ci in c)
    assert soma <= _borda([], c[-1], h, trans).rd * (1 + 1e-9)


def test_filas_quase_alinhadas_dividem_por_igual():
    """Chumbadores da vizinha 10 mm ao lado dos meus disputam a mesma largura: perto da metade, e não uma fatia de 10 mm."""
    a, L = anc.Ancoragem(anc.GANCHO, 19.05, anc.A36, 200.0), 20000.0
    minha, dela = (np.array([(L / 2 - 800.0 - x, y), (L / 2 - 800.0 - x, -y)]) for x, y in ((0.0, 100.0), (600.0, 110.0)))
    so, com = (anc.borda(a, anc.Grupo(minha, L, 60000.0, v), 25.0, 90000.0, 10.0, (1.0, 0.0)).rd for v in ((), (dela,)))
    assert 0.5 * so <= com <= so


# --- a pressão e as disposições -----------------------------------------------------------------------------------------
def test_o_contorno_da_pressao_para_no_meio_das_placas():
    """Placas de 400 a 700 mm: 300 mm de vão, 150 para cada uma. k = (200 + 150)/200; na diagonal, manda a direção do vão mais curto."""
    assert lt.montar(_p()).base.razao_areas == pytest.approx(min(4000 / 400, 2000 / 400, 1 + 4 * 600 / 400) ** 2)
    assert lt.montar(_p(_ao_lado())).base.razao_areas == pytest.approx(1.75 ** 2)
    # a 45°, os cantos a 300·√2 mm um do outro: meio vão 150·√2, e o canto da placa a 200·√2
    assert lt.montar(_p(_ao_lado(700.0, 700.0))).base.razao_areas == pytest.approx(1.75 ** 2)


def test_na_tabela_18_o_plano_do_meio_vale_como_a_face():
    """a3 do 3/4\" é 120 mm: 240 entre os chumbadores das duas bases."""
    def distancia(x):
        b = lt.montar(_p(_ao_lado(x), tipo=None, embutimento=450.0, bloco_h=2000.0)).base
        return [c for _n, c in bp.disposicoes(b) if c.titulo == "Distância ao chumbador da base vizinha"]
    assert min(c.sd for c in distancia(530.0)) == pytest.approx(230.0) and {c.rd for c in distancia(530.0)} == {240.0}
    assert not all(c.ok for c in distancia(530.0)) and all(c.ok for c in distancia(545.0))
    assert "Distância ao chumbador da base vizinha" not in {c.titulo for _n, c in bp.disposicoes(lt.montar(_p()).base)}


def test_placas_que_se_tocam_nao_montam():
    with pytest.raises(lm.LigacaoInvalida, match="bate na de P2"):
        lt.montar(_p(_ao_lado(390.0)))


# --- no projeto ---------------------------------------------------------------------------------------------------------
def _dois(giro=False, juntos=0.9):
    """Dois pilares do galpão a `juntos` m, na mesma sapata de 3,00 × 1,60."""
    g = galpao(giro)
    a, b = g.e.pilares[:2]
    b.x, b.y = a.x + juntos, a.y
    s = _sapata(g.e, a.id, b.id, origem=(a.x + juntos / 2, a.y), h=0.8)
    return g, s


def test_as_vizinhas_vem_da_mesma_fundacao():
    """Com as mesas em X, a vizinha está em ±Y da calculadora, a 900 mm; o nó da esquerda a vê de um lado, e o da direita, do outro."""
    g, _s = _dois()
    lida, dos = _bases(g, 2)
    x = lj.nova(lida, dos)
    p = gd.ler(x.entrada)
    assert sorted((v.x, v.y, v.placa) for no in p.vizinhas for v in no) == [(0.0, -900.0, None), (0.0, 900.0, None)] and len(p.vizinhas) == 2
    assert gd.guardar(p)["vizinhas"] == x.entrada["vizinhas"]
    # só a primeira na ligação: a outra entra com as medidas usuais do perfil dela
    so = gd.ler(lj.nova(lida, dos[:1]).entrada)
    assert [(v.placa, v.chumbadores) for v in so.vizinhas[0]] == [((so.placa_x, so.placa_y), tuple(so.furos.posicoes))]


@pytest.mark.parametrize("coluna", ["W 310 × 52,0", COLUNA])
def test_ao_lado_do_pilar_de_altura_variavel(coluna):
    """O IV 300/800 tem 300 mm no pé: a placa de partida dele sai dessa altura, e não dos 800 do topo."""
    g = portico(coluna)
    y = g.C1.inicio[1]
    outro = bm.BarraMetalica("C3", inicio=(-1.2, y, 0.0), fim=(-1.2, y, g.C1.fim[2]), perfil=COLUNA, funcao=bm.PILAR, angulo=g.C1.angulo)
    g.e.barras_metalicas.append(outro)
    _sapata(g.e, g.C1.id, outro.id, origem=(-0.6, y), h=1.0)
    lida = lj.Leitura(g.projeto, g.e, lp.lugares(g.e))
    um, dele = (next(q for q in lida.lugares if q.no == lgp.BASE and q.pecas == (b.id,)) for b in (g.C1, outro))
    sozinha = gd.ler(lj.nova(lida, [dele]).entrada)
    vizinha, = gd.ler(lj.nova(lida, [um]).entrada).vizinhas[0]
    assert vizinha.placa == (sozinha.placa_x, sozinha.placa_y) and 300.0 < vizinha.placa[0] < 800.0
    assert lj.sugerir_grupos(lida)[0]


def test_a_vizinha_longe_entra_enquanto_a_ruptura_da_borda_a_alcanca():
    """Altura 0,60 m e 2,00 m até a borda: a ruptura abre 1,5 · 2,00 = 3,00 m para cada lado, e duas bases a 3,50 m ainda disputam 2,50 m."""
    g = galpao()
    a, b = g.e.pilares[:2]
    b.x, b.y = a.x + 3.5, a.y
    _sapata(g.e, a.id, b.id, origem=(a.x + 1.75, a.y), h=0.6, contorno=[(-3.75, -2.0), (3.75, -2.0), (3.75, 2.0), (-3.75, 2.0)])
    lida, dos = _bases(g, 2)
    assert [len(no) for no in gd.ler(lj.nova(lida, dos).entrada).vizinhas] == [1, 1]


def test_em_fundacoes_separadas_nao_ha_vizinha():
    g = galpao()
    a, b = g.e.pilares[:2]
    b.x, b.y = a.x + 0.9, a.y
    for q in (a, b):
        _sapata(g.e, q.id, origem=(q.x, q.y), contorno=[(-0.44, -0.8), (0.44, -0.8), (0.44, 0.8), (-0.44, 0.8)])
    lida, dos = _bases(g, 2)
    assert "vizinhas" not in lj.nova(lida, dos).entrada


def _guardada(g, x):
    x.origem, x.resultado = lgp.DIGITADOS, {"ok": True, "aproveitamento": 0.5, "governa": "Pressão no concreto", "caso": "ELU 1", "assinatura": lgp.assinatura(x.entrada)}
    g.e.ligacoes_projeto = [q for q in g.e.ligacoes_projeto if q.id != x.id] + [x]
    return x


def _situacao(g, x):
    return il.situacao(g.e, x)


def test_mudar_uma_desatualiza_a_outra_e_reler_acerta():
    g, _s = _dois()
    lida, dos = _bases(g, 2)
    a, b = (_guardada(g, lj.nova(lida, [q])) for q in dos)
    assert _situacao(g, a).nome == _situacao(g, b).nome == il.PRONTA
    b.entrada["placa_x"] += 50
    b.entrada["placa_y"] += 50
    s = _situacao(g, a)
    assert s.nome == il.DESATUALIZADA and "na mesma fundação" in s.motivo
    y = lj.reler(_leitura(g), a)
    assert y.entrada["vizinhas"][0][0]["placa"] == [b.entrada["placa_x"], b.entrada["placa_y"]] and lj.reler(_leitura(g), y).entrada == y.entrada
    assert _situacao(g, _guardada(g, y)).nome == il.PRONTA


def test_a_guardada_antes_com_vizinha_fica_desatualizada_e_sem_ela_continua_valendo():
    g, s = _dois()
    lida, dos = _bases(g, 2)
    x = lj.nova(lida, dos)
    x.entrada.pop("vizinhas")
    assert _situacao(g, _guardada(g, x)).nome == il.DESATUALIZADA
    # a vizinha que saiu da fundação só alivia: o resultado serve
    y = lj.nova(lida, dos[:1])
    _guardada(g, y)
    s.pilares = s.pilares[:1]
    assert _situacao(g, y).nome == il.PRONTA


def test_sugerir_grupos_usa_o_detalhe_de_partida_de_todas():
    g, _s = _dois()
    novas, _ = lj.sugerir_grupos(_leitura(g))
    g.e.ligacoes_projeto = novas
    com = [_guardada(g, x) for x in novas if x.no == lgp.BASE and "vizinhas" in x.entrada]
    assert com and all(_situacao(g, x).nome != il.DESATUALIZADA for x in com)


def test_no_ajuste_a_vizinha_do_mesmo_detalhe_cresce_junto():
    """Placas a 700 mm uma da outra: com o mesmo detalhe, 400 + 350 mm não passam; com o da vizinha preso em 400, a desta chega a 990."""
    a = aj._Ajustador(_p(_ao_lado()))
    a.p.placa_x = 750.0
    with pytest.raises(lm.LigacaoInvalida, match="bate na de P2"):
        a._montar()
    b = aj._Ajustador(_p(_ao_lado(placa=(400.0, 400.0), chumbadores=tuple(QUATRO))))
    b.p.placa_x = 750.0
    assert b._montar().base.vizinhas[0][0].placa[:, 0].min() == pytest.approx(500.0)
    assert math.isclose(b._montar().base.razao_areas, max(1.0, (375 + 62.5) / 375) ** 2)


# --- a tela -------------------------------------------------------------------------------------------------------------
def test_na_calculadora_a_vizinha_vem_junto(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    g, _s = _dois()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(g.projeto)
    x = lj.nova(*_bases(g, 2))
    assert j.ligacoes.guardar(x)
    try:
        v = j.ligacoes.abrir(x.id)
        assert "ao lado da base de P1, P2" in v.calc.faixa.texto.text().replace("P2, P1", "P1, P2") and v.entrada()["vizinhas"] == x.entrada["vizinhas"]
        assert not v.mudada
        from estructo_ui.janelas import vista_ligacao as vl
        assert any("ao lado" in c.nome for c in vl._corpos_da_base(v.calc.ligacao().base))
    finally:
        j.ligacoes.fechar()
