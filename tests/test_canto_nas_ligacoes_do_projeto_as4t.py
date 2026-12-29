"""AS.4t: o canto da treliça de banzo curvo em perfil I nas «Ligações do projeto» e no 3D (D-4064 a D-4066).

A tesoura é a da AS.4o: 12 m de vão, 1,50 m de flecha e R = 12,75 m, com W 150 × 22,5 no banzo e no montante do apoio (h = b = 152, tf = 6,6 mm). O arco passa pela face
do montante, x = 0,076 m, com a tangente a asen((6 − 0,076)/12,75) = 27,69°. As contas são feitas aqui; o 3D se compara com a geometria da análise, que é outro código."""
from __future__ import annotations

import copy
import json
import math
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from shapely.geometry import Polygon
from test_chapa_de_no_no_banzo_curvo_as4q import PERFIL_I, contorno3d
from test_ligacoes_do_projeto_met29 import importar, leitura
from test_macros_de_ligacao_met28 import chapa, fazer, galpao
from test_no_de_trelica_no_3d_met29h import aprovada, trocar
from test_no_do_apoio_do_banzo_curvo_as4r import NO_PILAR, tesoura

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes import metalica_desenho as md
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_iguais as lgi
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import nos_metalicos as nm

ANGULO, H, TUBO = 27.69, 152.0, "TC 60,30 × 3,00"


def girada(girar=("M1", "M9"), **valores):
    """A tesoura com o banzo superior em W 150 × 22,5 e os apoios de mesa para ele."""
    g = tesoura(superior_curvo=PERFIL_I, **valores)
    for m in girar:
        g.b[m].angulo = math.pi / 2
    return g


def cantos(g):
    return [x for x in lp.lugares(g.e) if x.no == lgp.CANTO]


def nomes(g, x):
    por_id = {b.id: k for k, b in g.b.items()} | {g.pilar.id: "P1"}
    return [por_id.get(i, "P2") for i in x.pecas]


def do_canto(g, **mudar):
    """A ligação dos cantos da tesoura, com os esforços do pórtico e dada como calculada."""
    x = lj.nova(leitura(g), cantos(g))
    return aprovada(g, trocar(x, **mudar) if mudar else x)


@pytest.fixture(scope="module")
def modelo():
    return girada()


@pytest.fixture
def g(modelo):
    return copy.deepcopy(modelo)


# --- o lugar ------------------------------------------------------------------------------------------------------------
def test_os_dois_cantos_da_tesoura(g):
    a, b = cantos(g)
    assert nomes(g, a) == ["M1", "BS1", "D1"] and nomes(g, b) == ["M9", "BS1", "D8"]
    assert math.degrees(math.asin((6 - 0.076) / 12.75)) == pytest.approx(ANGULO, abs=0.005)
    assert [x.angulo for x in (a, b)] == pytest.approx([ANGULO] * 2, abs=0.01) and a.iguais == b.iguais
    # nenhum outro lugar repete as peças do canto dois a dois
    do_nó = {frozenset(x.pecas) for x in lp.lugares(g.e) if g.b["M1"].id in x.pecas and g.b["BS1"].id in x.pecas}
    assert do_nó == {frozenset(a.pecas)}


def test_o_banzo_no_pilar():
    """HP 250 × 62,0, d = 246 mm: a face fica a 123 mm do eixo quando a mesa é que recebe o banzo."""
    g = girada((), **NO_PILAR)
    for p in g.e.pilares:
        p.angulo = math.pi / 2
    xs = cantos(g)
    assert [nomes(g, x)[1:] for x in xs] == [["BS1", "D1"], ["BS1", "D8"]] and xs[0].pecas[0] == g.pilar.id
    assert [x.angulo for x in xs] == pytest.approx([math.degrees(math.asin((6 - 0.123) / 12.75))] * 2, abs=0.01)
    do_canto(g)
    r = importar(g)
    assert not r.fora and r.lugares == 2
    for k in (0, 1):
        conferir(g, g.e.ligacoes_projeto[0], k)


@pytest.mark.parametrize("perfil", ("TC 114,30 × 6,00", "W 150 × 22,5"))
def test_outra_trelica_do_outro_lado_do_apoio_fica_com_o_motivo(g, perfil):
    """O painel da alma do montante leva a força dos dois lados, e a conta só tem um."""
    z = g.b["BS1"].inicio[2]
    g.e.barras_metalicas += [bm.BarraMetalica("X1", inicio=(0.0, 0.0, z), fim=(-3.0, 0.0, z), perfil=perfil, funcao="Barra"),
                             bm.BarraMetalica("X2", inicio=(0.0, 0.0, z), fim=(-3.0, 0.0, z - 1.5), perfil=TUBO, funcao="Barra")]
    assert [nomes(g, x)[0] for x in cantos(g)] == ["M9"]
    x = next(x for x in lp.lugares(g.e) if x.pecas[:2] == (g.b["M1"].id, g.b["BS1"].id))
    assert "do outro lado do apoio" in x.motivo


def test_apoio_virado_para_a_alma_fica_com_o_motivo():
    g = girada(())
    xs = [x for x in lp.lugares(g.e) if x.pecas[1:2] == (g.b["BS1"].id,)]
    assert [nomes(g, x) for x in xs] == [["M1", "BS1", "D1"], ["M9", "BS1", "D8"]] and not cantos(g)
    assert not any(x.calculavel for x in xs) and all("gire o apoio" in x.motivo for x in xs)


def test_o_que_a_macro_nao_aceita_se_diz_antes(g):
    """Com sobra de 30 mm em cima, a linha de furos de cima fica na borda da chapa: a importação dizia que entrou e não punha nada."""
    s = il.situacao(g.e, do_canto(g, sobra_sup=30.0))
    assert s.nome == il.PRONTA and "Da borda de cima ao furo" in s.motivo and importar(g).lugares == 0


# --- os esforços --------------------------------------------------------------------------------------------------------
def test_os_esforcos_fecham_o_no(g):
    """40 kN no meio do primeiro painel do banzo, para o cortante contar. As forças do banzo, da diagonal (a atan(0,5/1,5) = 18,43° para baixo) e do montante somam zero
    no nó. O montante não leva momento a ele, então o do banzo na face é o do cortante com o braço de 76/cos 27,69° = 85,8 mm."""
    x = 0.75
    g.e.nos_metalicos.append(nm.NoMetalico(ponto=(x, 0.0, g.z + 1.5 - 12.75 + math.sqrt(12.75**2 - (x - 6) ** 2)), cargas=[nm.CargaNoNo(fz=40.0)]))
    l, c = leitura(g), cantos(g)[0]
    para_baixo = lp.Ponta(c.pecas[0], c.ponto, (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0))
    montante = l.demanda(replace(c, no=lgp.MESA, pecas=(c.pecas[0],) * 2, pontas=(para_baixo,), barras=())).valores
    a, b = math.radians(ANGULO), math.atan2(0.5, 1.5)
    assert np.abs(montante[:, 4]).max() < 0.01
    for (n, _vy, v, _mx, m, _mz, d), (nm_, _y, vm, *_r) in zip(l.demanda(c).valores, montante):
        assert abs(v) > 10 and n < -30
        assert n * math.cos(a) - v * math.sin(a) + d * math.cos(b) + vm == pytest.approx(0.0, abs=0.15)
        assert n * math.sin(a) + v * math.cos(a) - d * math.sin(b) - nm_ == pytest.approx(0.0, abs=0.15)
        assert m == pytest.approx(v * 0.0858, abs=0.06)


def test_o_caso_que_traciona_a_linha_de_parafusos_nao_se_perde():
    """Banzo com N e M, diagonal com D: na linha de cima, metade da horizontal e M/z. Só o D a traciona, com 28,5 + 13,8 = 42 kN, e ele não é o maior em N, em M nem na força da diagonal."""
    rd = lp.resistencias("W 150 × 22,5", 345.0)
    v = np.zeros((6, 7))
    v[:, 0], v[:, 4], v[:, 6] = [-100.0, -100.0, -60.0, 0.0, -10.0, -80.0], [6.0, -4.0, 6.0, 2.0, -10.0, -4.0], [-60.0, 60.0, -70.0, 60.0, 80.0, 40.0]
    casos = lp.casos_do_canto({"a": lp.Demanda(list("ABCDEF"), v)}, np.append(rd, 200.0), ANGULO, [-18.43])
    linha = v[:, 0] * math.cos(math.radians(ANGULO)) / 2 + v[:, 6] * math.cos(math.radians(18.43)) / 2 + v[:, 4] / 0.145
    assert linha.argmax() == 3 and "D" in casos


def test_a_ligacao_nasce_com_os_esforcos_do_portico(g):
    x = lj.nova(leitura(g), cantos(g))
    p = gd.ler(x.entrada)
    assert (x.no, x.origem, p.tipo, len(x.lugares)) == (lgp.CANTO, lgp.DO_PORTICO, lt.CANTO, 2)
    assert p.portico.angulo == pytest.approx(ANGULO, abs=0.01) and [len(v) for v in p.casos.values()] == [7] * len(p.casos)
    assert [(q.barra.nome, q.angulo) for q in p.diagonais] == [("D1", pytest.approx(-18.43, abs=0.01))]
    lt.montar(p)                                             # a calculadora aceita


# --- o 3D contra a conta ------------------------------------------------------------------------------------------------
def conferir(g, x, k: int):
    """As duas chapas, os furos, os enrijecedores e as soldas do lugar `k`, em mm nos eixos do nó: X do apoio para fora, Z para cima, zero no nó do 3D."""
    p = gd.ler(x.entrada)
    analise = lt.montar(p)
    q = x.lugares[k]
    lugar = next(y for y in lp.lugares(g.e) if y.pecas == tuple(q.pecas))
    no, s = np.array(lugar.ponto), 1.0 if lugar.ponto[0] < 6 else -1.0
    por_id = {m.id: m for m in g.e.ligacoes_metalicas}
    topo, chapa_de_no = por_id[q.macro], por_id[q.macro_no]
    assert (topo.tipo, chapa_de_no.tipo, topo.problema, chapa_de_no.problema) == (lgm.TOPO, lgm.NO, "", "")
    meia = p.pilar.secao.h * 500
    sobe = meia * math.tan(math.radians(p.portico.angulo))   # a conta zera no eixo do banzo na face; o nó fica no eixo do apoio

    def do_3d(v):
        v = (np.asarray(v, float).reshape(-1, 3) - no) * 1000
        return np.column_stack([s * v[:, 0], s * v[:, 1], v[:, 2]])

    def da_conta(v):
        return np.asarray(v, float).reshape(-1, 3) * 1000 + [0.0, 0.0, sobe]
    # o eixo do banzo é curvo: na face, está a sobe − e do nó, e é nessa altura que a macro põe a chapa
    # a corda do nó à face sobe com a inclinação média das duas pontas
    media = math.radians((p.portico.angulo + 28.07) / 2) if meia < 80 else math.radians(p.portico.angulo)
    acerto = meia * math.tan(media) - sobe
    ch = do_3d(contorno3d(chapa(g, topo, "CH")))
    minha = da_conta(analise.peca(po.CHAPA_DE_TOPO).poligonos[0])
    assert (np.ptp(ch[:, 1]), np.ptp(ch[:, 2])) == pytest.approx((np.ptp(minha[:, 1]), np.ptp(minha[:, 2])), abs=0.5)
    assert (ch[:, 2].min(), ch[:, 2].max()) == pytest.approx((minha[:, 2].min() + acerto, minha[:, 2].max() + acerto), abs=1.0)
    assert chapa(g, topo, "CH").espessura == p.t_chapa
    # os furos da mesa e os da barra
    def furos(m):
        return np.array(sorted(do_3d([v for f in g.e.parafusos_metalicos if f.id in m.criadas.values() for v in f.lugares]).round(1).tolist()))
    na_mesa = [b for b in analise.parafusos if abs(b.centro[1]) > 0.01]
    da_barra = [b for b in analise.parafusos if abs(b.centro[1]) <= 0.01]
    yz = lambda v: np.array(sorted(np.round(np.asarray(v)[:, 1:], 1).tolist()))  # noqa: E731
    assert yz(furos(topo)) == pytest.approx(yz(da_conta([b.centro for b in na_mesa]) + [0, 0, acerto]), abs=1.0)
    if da_barra:
        assert furos(chapa_de_no)[:, [0, 2]] == pytest.approx(np.array(sorted(da_conta([b.centro for b in da_barra]).round(1).tolist()))[:, [0, 2]], abs=1.5)
    # a chapa de nó da conta não passa da do 3D, que acompanha o arco
    dela = Polygon(do_3d(contorno3d(chapa(g, chapa_de_no, "CH")))[:, [0, 2]])
    a_minha = Polygon(da_conta(analise.peca(lt.CHAPA_DE_NO).poligonos[0])[:, [0, 2]])
    assert a_minha.difference(dela.buffer(5.0)).area < 1.0 and 0.90 < a_minha.area / dela.area < 1.01
    assert chapa(g, chapa_de_no, "CH").espessura == p.t_tala
    # os enrijecedores na altura das mesas do banzo, onde a conta os tem
    dos = sorted({round(float(do_3d(c.origem)[0, 2]), 1) for c in g.e.chapas_metalicas if c.id in {i for n, i in topo.criadas.items() if n.startswith("EN")}})
    contas = sorted(float(da_conta(q.poligonos[0])[:, 2].mean()) for q in analise.pecas if q.nome.startswith("Enrijecedor") and q.nome.endswith("+"))
    assert len(dos) == (2 if p.enrijecedores else 0)
    if contas:
        assert dos == pytest.approx([c + acerto for c in contas], abs=1.5)
    solda = next(w for w in g.e.soldas_metalicas if w.id == chapa_de_no.criadas["S"])
    assert solda.perna == pytest.approx(p.solda_alma * math.sqrt(2), abs=0.06)
    return p


@pytest.mark.parametrize("mudar", ({}, {"t_chapa": 19.0, "t_tala": 12.5, "sobra_sup": 75.0, "sobra_inf": 80.0}, {"enrijecedores": 0.0}, {"enrijecedores": 9.5}, {"altura_chapa": 320.0}))
def test_o_3d_e_o_detalhe_calculado(g, mudar):
    x = do_canto(g, **mudar)
    assert il.situacao(g.e, x).nome == il.PRONTA and not il.situacao(g.e, x).motivo
    r = importar(g)
    assert not r.fora and r.lugares == 2
    x, = g.e.ligacoes_projeto
    assert il.situacao(g.e, x) == il.Situacao(il.NO_3D, no_3d=2)
    for k in (0, 1):
        p = conferir(g, x, k)
        assert all(getattr(p, campo) == v for campo, v in mudar.items())


def test_com_a_diagonal_em_tubo():
    g = girada(diagonal=TUBO)
    do_canto(g)
    r = importar(g)
    assert not r.fora and r.lugares == 2
    for k in (0, 1):
        conferir(g, g.e.ligacoes_projeto[0], k)


# --- importar de novo, desfazer e o que não cabe -------------------------------------------------------------------------
def test_reimportar_refaz_as_duas_e_desfaz_de_uma_vez(g):
    x = do_canto(g)
    n = len(g.e.chapas_metalicas)
    importar(g)
    antes = [(q.macro, q.macro_no) for q in g.e.ligacoes_projeto[0].lugares]
    assert len({i for q in antes for i in q}) == 4 and il.importar(g.e).em_dia == [x.nome]
    y = aprovada(g, trocar(g.e.ligacoes_projeto[0], t_tala=12.5))      # só a chapa de nó muda
    assert il.situacao(g.e, y) == il.Situacao(il.PRONTA, diferentes=2)
    importar(g)
    y, = g.e.ligacoes_projeto
    assert [(q.macro, q.macro_no) for q in y.lugares] == antes and len(g.e.ligacoes_metalicas) == 4
    assert chapa(g, next(m for m in g.e.ligacoes_metalicas if m.id == antes[0][1]), "CH").espessura == 12.5
    g.h.desfazer()
    g.h.desfazer()
    g.h.desfazer()
    assert not g.e.ligacoes_metalicas and len(g.e.chapas_metalicas) == n


def test_as_macros_lancadas_a_mao_sao_as_que_a_importacao_refaz(g):
    t, = fazer(g, lgm.TOPO, g.b["BS1"], g.b["M1"])
    n, = fazer(g, lgm.NO, g.b["M1"], g.b["BS1"], g.b["D1"])
    do_canto(g)
    importar(g)
    q = next(q for q in g.e.ligacoes_projeto[0].lugares if q.pecas[0] == g.b["M1"].id)
    assert (q.macro, q.macro_no) == (t.id, n.id) and len(g.e.ligacoes_metalicas) == 4


@pytest.mark.parametrize("cai", (lgm.TOPO, lgm.NO))
def test_se_uma_nao_cabe_a_outra_nao_entra(g, monkeypatch, cai):
    from estructo.geometria import ligacoes_metalicas as gl
    gerar = gl.gerar

    def recusa(e, m, *a, **k):
        if m.tipo == cai and g.b["M1"].id in m.pecas:
            raise gl.LigacaoInvalida("não coube")
        return gerar(e, m, *a, **k)
    do_canto(g)
    monkeypatch.setattr(gl, "gerar", recusa)
    r = importar(g)
    assert r.lugares == 1 and len(r.fora) == 1 and "não coube" in r.fora[0][1]
    assert len(g.e.ligacoes_metalicas) == 2 and all(g.b["M9"].id in m.pecas for m in g.e.ligacoes_metalicas)


@pytest.mark.parametrize("cai", (lgm.TOPO, lgm.NO))
@pytest.mark.parametrize("onde", ("M1", "M9"))
def test_na_reimportacao_o_canto_que_nao_cabe_fica_com_o_detalhe_que_tinha(g, monkeypatch, cai, onde):
    from estructo.geometria import ligacoes_metalicas as gl
    gerar = gl.gerar
    do_canto(g)
    importar(g)
    aprovada(g, trocar(g.e.ligacoes_projeto[0], t_chapa=19.0, t_tala=12.5))
    monkeypatch.setattr(gl, "gerar", lambda e, m, *a, **k: _recusa() if m.tipo == cai and g.b[onde].id in m.pecas else gerar(e, m, *a, **k))
    r = importar(g)
    assert r.lugares == 1 and len(r.fora) == 1 and "não coube" in r.fora[0][1]
    for m in g.e.ligacoes_metalicas:
        velha = g.b[onde].id in m.pecas
        assert not m.problema and (chapa(g, m, "CH").espessura in (19.0, 12.5)) is not velha
    aceitas = il.cantos_aceitos(g.projeto, g.e, "")
    assert [c.apoio for c in lgi.cantos_sem_calculo(g.e, aceitas)] == [g.b[onde].id]


def _recusa():
    from estructo.geometria import ligacoes_metalicas as gl
    raise gl.LigacaoInvalida("não coube")


# --- o aviso, a folha e o relatório -------------------------------------------------------------------------------------
def avisos(g, modelo: str = ""):
    """(a folha tem a linha, o aviso da emissão, o relatório, a Central)."""
    from estructo.aco import relatorio as ra
    from estructo.aco.verificacao_edificio import ResultadoMetalicas
    crits = getattr(g.projeto, "criterios", ())
    docs, da_emissao = md.documentos(g.e, crits, modelo=modelo)
    folha = " ".join(o.anotacao.texto for d in docs for o in d.objetos if o.anotacao is not None)
    perfis = ResultadoMetalicas()
    relatorio = ra.pagina(SimpleNamespace(resultado=SimpleNamespace(metalicas=perfis), edificio=g.e, projeto=g.projeto))
    return ("LIGAÇÃO SEM VERIFICAÇÃO" in folha, any("Dimensione em «Ligações do projeto»" in a for a in da_emissao), "TS1-BS1 com TS1-M1" in relatorio,
            any(a.codigo == "ACO-08" for a in il.avisos_da_central(g.projeto, g.e)))


def test_o_aviso_sai_com_o_calculo_e_volta_sem_ele(g):
    fazer(g, lgm.TOPO, g.b["BS1"], g.b["M1"])
    fazer(g, lgm.NO, g.b["M1"], g.b["BS1"], g.b["D1"])
    assert avisos(g) == (True,) * 4
    x = do_canto(g)
    assert avisos(g) == (True,) * 4                          # calculada, mas o 3D ainda é o de antes
    importar(g)
    assert avisos(g) == (False,) * 4
    # reprovada, desatualizada ou com a chapa mexida à mão, volta
    for estraga in ("reprova", "gira", "chapa"):
        h = copy.deepcopy(g)
        y = h.e.ligacoes_projeto[0]
        if estraga == "reprova":
            y.resultado["ok"] = False
        elif estraga == "gira":
            y.entrada["portico"]["angulo"] += 2.0
            y.resultado["assinatura"] = lgp.assinatura(y.entrada)
        else:
            chapa(h, next(m for m in h.e.ligacoes_metalicas if m.id == y.lugares[0].macro), "CH").espessura += 3.0
        assert avisos(h) == (True,) * 4, estraga
    assert x.lugares


def test_so_o_canto_sem_conta_fica_no_aviso(g):
    """O detalhe calculado só no apoio da esquerda; o da direita, lançado à mão, segue no aviso."""
    fazer(g, lgm.TOPO, g.b["BS1"], g.b["M9"])
    fazer(g, lgm.NO, g.b["M9"], g.b["BS1"], g.b["D8"])
    aprovada(g, lj.nova(leitura(g), cantos(g)[:1]))
    importar(g)
    aceitas = il.cantos_aceitos(g.projeto, g.e)
    assert len(aceitas) == 2 and [c.apoio for c in lgi.cantos_sem_calculo(g.e, aceitas)] == [g.b["M9"].id]
    assert avisos(g) == (True, True, False, True)


def test_esforcos_do_portico_antigo_nao_valem(g):
    """A ligação com esforços lidos vale para a chave do pórtico em que foram lidos."""
    x = do_canto(g)
    x.origem, x.modelo = lgp.DO_PORTICO, "a"
    importar(g)
    y = g.e.ligacoes_projeto[0]
    y.origem, y.modelo = lgp.DO_PORTICO, "a"
    assert len(il.cantos_aceitos(g.projeto, g.e, "a")) == 4 and not il.cantos_aceitos(g.projeto, g.e, "b")
    assert not il.cantos_aceitos(None, g.e)


def test_a_viga_curva_com_calculo_tambem_sai_do_aviso():
    """O arco W 310 × 38,7 de R = 20 m, com a tangente horizontal no pilar, é uma viga em mesa de pilar para a calculadora."""
    g = galpao()
    fim = 5.0 + math.sqrt(20.0**2 - 2.5**2) - 20.0
    corda = math.hypot(2.5, fim - 5.0)
    g.e.barras_metalicas.append(bm.BarraMetalica("VC2", inicio=(0.0, 0.0, 5.0), fim=(0.0, 2.5, fim), perfil="W 310 × 38,7", funcao="Barra",
                                                 flecha=20.0 - math.sqrt(20.0**2 - corda**2 / 4)))
    x, = [x for x in lp.lugares(g.e) if g.e.barras_metalicas[-1].id in x.pecas]
    assert x.calculavel and x.no != lgp.CANTO
    y = aprovada(g, lj.nova(leitura(g), [x]))
    importar(g)
    assert lgi.cantos_sem_calculo(g.e) and not lgi.cantos_sem_calculo(g.e, il.cantos_aceitos(g.projeto, g.e))
    y = g.e.ligacoes_projeto[0]
    y.resultado["ok"] = False
    assert lgi.cantos_sem_calculo(g.e, il.cantos_aceitos(g.projeto, g.e))


# --- o que muda no modelo -----------------------------------------------------------------------------------------------
def test_o_modelo_que_muda_desatualiza(g):
    do_canto(g)
    importar(g)
    y = g.e.ligacoes_projeto[0]
    g.b["BS1"].perfil = "W 150 × 29,8"
    s = il.situacao(g.e, y)
    assert s.nome == il.DESATUALIZADA and "W 150 × 29,8" in s.motivo


def test_reler_mantem_o_resultado_e_atualiza_o_angulo(g):
    l = leitura(g)
    x = lj.nova(l, cantos(g))
    x.resultado = {"ok": True, "aproveitamento": 0.8, "assinatura": lgp.assinatura(x.entrada)}
    assert lj.reler(l, copy.deepcopy(x)).resultado == x.resultado
    y = copy.deepcopy(x)
    y.entrada["portico"]["angulo"] = 20.0
    assert gd.ler(lj.reler(l, y).entrada).portico.angulo == pytest.approx(ANGULO, abs=0.01)


# --- o arquivo ----------------------------------------------------------------------------------------------------------
def test_o_lugar_guarda_as_duas_macros():
    q = lgp.LugarDaLigacao(["a", "b", "c"], "m", 0, "n")
    assert q.macros == ("m", "n") and lgp.LugarDaLigacao(["a", "b"], "m").macros == ("m",)
    assert json.loads(json.dumps(q.__dict__))["macro_no"] == "n"


def test_vai_e_volta_do_arquivo(g, tmp_path):
    from estructo.modelo import arquivo_provisorio as ap
    do_canto(g)
    importar(g)
    ap.salvar(g.projeto, tmp_path / "x.estructo")
    lido = ap.abrir(tmp_path / "x.estructo")
    lido = getattr(lido, "projeto", lido)
    e = next(e for e in lido.edificios if e.id == g.e.id)
    assert e.ligacoes_projeto == g.e.ligacoes_projeto and il.situacao(e, e.ligacoes_projeto[0]).nome == il.NO_3D


# --- a conta ------------------------------------------------------------------------------------------------------------
def test_calcula_com_os_esforcos_do_portico(g):
    p = trocar(lj.nova(leitura(g), cantos(g)), elemento=60.0)
    r = lm.calcular(lt.montar(gd.ler(p.entrada)))
    assert r.casos and {"Chapas", "Soldas", "Parafusos"} <= {v.grupo for v in r.verificacoes}
