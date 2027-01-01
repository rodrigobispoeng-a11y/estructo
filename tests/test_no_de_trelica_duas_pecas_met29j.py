"""MET.29j: a dupla cantoneira no nó de treliça, como diagonal e como banzo da tesoura, na lista de ligações, no cálculo e no 3D (D-3268).

O 3D se confere contra a geometria da análise (`lt.montar`), que é outro código, no plano da chapa e a partir do encontro das linhas lançadas. As outras medidas são
contas à mão com o catálogo, em mm: L 2" × 3/16" (aba 50,8, t 4,76), L 3" × 1/4" (aba 76,2, t 6,35), W 150 × 22,5 (d 152, tw 5,8).
"""
from __future__ import annotations

import copy
import math

import numpy as np
import pytest
from shapely.geometry import Polygon
from test_ligacoes_do_projeto_met29 import galpao, importar, macro
from test_no_de_trelica_no_3d_met29h import PERPENDICULAR, W15, aprovada, com_pilar, no_da_altura, nos, trocar

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp

L2, L3, U6 = 'L 2" × 3/16"', 'L 3" × 1/4"', 'U 6" × 12,20'
DUPLA, BANZO = f"2{L2} (8 mm)", f"2{L3} (8 mm)"
ALMA_OU_ABA = {DUPLA: 2 * 4.76, BANZO: 2 * 6.35, L2: 4.76, U6: 5.08}                  # mm, o que cada barra põe em volta da chapa


def tesoura(**valores):
    """O galpão com uma tesoura de duas águas ao lado, de 12 m, toda de duplas cantoneiras afastadas 8 mm."""
    g = galpao()
    v = {"banzo_superior": BANZO, "banzo_inferior": BANZO, "montante": DUPLA, "diagonal": DUPLA, "montante_do_apoio": "W 150 × 22,5", **valores}
    g.h.executar(cj.lancar(g.e, cj.ConjuntoMetalico("TS1", cj.TESOURA, [(20.0, 0.0, 6.0), (32.0, 0.0, 6.0)], parametros=v)))
    return g


def leitura(g):
    """Sem pórtico: a tesoura está solta ao lado do galpão, e os esforços são os de exemplo."""
    return lj.Leitura(g.projeto, g.e, lp.lugares(g.e), None)


def em_banzo(g):
    por_id = {b.id: b for b in g.e.barras_metalicas}
    return [x for x in nos(g) if por_id[x.pecas[0]].nome.startswith(("TS1-BS", "TS1-BI"))]


def em_no(g):
    return [x for x in nos(g) if len(x.barras) == 2]


def conferir(g, ligacao, k: int = 0):
    """A chapa, os furos e as barras do 3D contra os da análise."""
    p, por_id = gd.ler(ligacao.entrada), {b.id: b for b in g.e.barras_metalicas}
    analise, m = lt.montar(p), macro(g, ligacao, k)
    x = next(q for q in lp.lugares(g.e) if q.pecas == tuple(ligacao.lugares[k].pecas))
    a = math.radians(x.barras[0].angulo)
    d, Y, n = (np.array(v) for v in (x.pontas[0].X, x.pontas[0].Y, x.pontas[0].Z))
    X, Z, no = math.cos(a) * d - math.sin(a) * n, math.sin(a) * d + math.cos(a) * n, np.array(x.ponto)
    if apoio := por_id.get(x.pecas[0]):
        ao_longo = np.array(apoio.fim) - np.array(apoio.inicio)
        assert abs(Z @ ao_longo) == pytest.approx(np.linalg.norm(ao_longo), rel=1e-6)
    vista = lambda q: (1000 * float((np.array(q) - no) @ X), 1000 * float((np.array(q) - no) @ Z))  # noqa: E731
    x0 = 1000 * (lt._costas_do_banzo(p.pilar.secao)[1] if lt.banzo_parafusado(p) else lt._face(p)) - p.no_x  # noqa: SLF001
    c = next(q for q in g.e.chapas_metalicas if q.id == m.criadas["CH"])
    no3d = Polygon([vista(c.ponto(u, v, 0.0)) for u, v in c.contorno])
    calculada = Polygon([(1000 * q[0] - x0, 1000 * q[2]) for q in analise.peca(lt.CHAPA_DE_NO).poligonos[0]])
    assert no3d.symmetric_difference(calculada).area < 0.002 * calculada.area and no3d.hausdorff_distance(calculada) < 0.3
    assert c.espessura == p.t_chapa == x.entre_as_duas
    grupos = [q for q in g.e.parafusos_metalicos if q.id in m.criadas.values()]
    furos = sorted(tuple(np.round(vista(q), 1)) for grupo in grupos for q in grupo.lugares)
    assert np.array(furos) == pytest.approx(np.array(sorted((round(1000 * b.centro[0] - x0, 1), round(1000 * b.centro[2], 1)) for b in analise.parafusos)), abs=0.15)
    # cada parafuso aperta a chapa entre as duas abas da mesma barra
    for grupo in grupos:
        for q in pa.pegas(g.e, grupo):
            quem = [t[0] for t in q.trechos]
            [barra] = {i for i in quem if i != c.id}
            perfil = por_id[barra].perfil
            assert len(quem) == (3 if perfil.startswith("2") else 2) and (len(quem) == 2 or quem[1] == c.id)
            assert 1000 * q.espessura == pytest.approx(8.0 + ALMA_OU_ABA[perfil], abs=0.02)
    for i, diagonal, inicio, na_analise in zip(x.pecas[1:], p.diagonais, lt.comeco_das_barras(p), lt._barras_na_chapa(p, x0 / 1000 + p.no_x / 1000)):  # noqa: SLF001
        duas = pa.prismas(g.e, {i})
        assert len(duas) == diagonal.pecas
        b = math.radians(diagonal.angulo)
        u, v = np.array([math.cos(b), math.sin(b)]), np.array([-math.sin(b), math.cos(b)])
        pontos = np.array([vista(w) for q in duas for f in q.faces for w in f])
        meus = pontos[pontos @ u < 1000 * (duas[0].s1 - duas[0].s0) / 2]
        assert min(meus @ u) == pytest.approx(inicio, abs=1.5)
        no_calculo = 1000 * np.array(na_analise.contorno().exterior.coords) - (x0, 0.0)
        assert (min(meus @ v), max(meus @ v)) == pytest.approx((min(no_calculo @ v), max(no_calculo @ v)), abs=0.5)
        # uma de cada lado da chapa, encostadas nela
        if diagonal.pecas == 1:
            ys = [1000 * float((w - no) @ Y) for f in duas[0].faces for w in f]
            if diagonal.barra.secao.forma in lt.TUBOS:       # com o eixo no meio da chapa
                assert max(ys) == pytest.approx(-min(ys), abs=0.01) and max(ys) > 4.0
                continue
            assert min(ys) == pytest.approx(4.0, abs=0.01) or max(ys) == pytest.approx(-4.0, abs=0.01)
            continue
        dela = sorted((min(ys), max(ys)) for q in duas for ys in [[1000 * float((w - no) @ Y) for f in q.faces for w in f]])
        assert dela[0][1] == pytest.approx(-4.0, abs=0.01) and dela[1][0] == pytest.approx(4.0, abs=0.01)
    return m


# --- os lugares ---------------------------------------------------------------------------------------------------------
def test_nos_da_tesoura():
    """Os 13 nós em que o banzo passa inteiro e a cumeeira, onde ele acaba (MET.29w); nas metades simétricas os detalhes são os mesmos."""
    g = tesoura()
    meus = em_banzo(g)
    assert len(meus) == 14 and [x.ponto[0] for x in meus if x.banzo_acaba] == [26.0] and all(x.apoio == lt.MESA and x.entre_as_duas == 8.0 and x.perfis[1] == BANZO for x in meus)
    por_no = {round(x.ponto[0], 3): x for x in meus if x.ponto[2] < 6.01}
    for x0, x in por_no.items():
        espelho = por_no[round(52.0 - x0, 3)]
        assert x.iguais == espelho.iguais or x is espelho
    assert all(not b.atras and b.pecas == 2 and b.peca == (L3 if x.banzo_acaba and b.angulo > 45 else L2) for x in meus for b in x.barras)


def test_banzo_que_termina_no_apoio_nao_recebe_a_chapa():
    """No apoio o banzo acaba no montante da ponta: a chapa não é a do banzo contínuo."""
    assert not {round(q.ponto[0], 2) for q in em_banzo(tesoura())} & {20.0, 32.0}


def test_afastamentos_diferentes_no_mesmo_no():
    g = tesoura(diagonal=f"2{L2} (9,5 mm)")
    ruins = [x for x in nos(g, False) if "chapas diferentes" in x.motivo]
    assert ruins and "8 e 9,5 mm" in ruins[0].motivo


@pytest.mark.parametrize("angulo, trata", ((0.0, True), (math.pi / 2, False)))
def test_a_chapa_fica_entre_as_costas(angulo, trata):
    g = galpao()
    for pav in g.e.pavimentos:
        pav.vigas.clear()
    g.e.barras_metalicas.append(bm.BarraMetalica("CV1", inicio=(0, 0, 1.0), fim=(6, 0, 3.0), perfil=DUPLA, funcao="Contraventamento", angulo=angulo))
    assert len(nos(g, trata)) == 2
    if not trata:
        assert all("as costas das duas cantoneiras" in x.motivo for x in nos(g, False))


# --- a ligação e o 3D ---------------------------------------------------------------------------------------------------
def test_todos_os_nos_da_tesoura_no_3d():
    """Cada nó com o detalhe da conta: a chapa de 8 mm entre as cantoneiras do banzo e das barras, sem solda."""
    g = tesoura()
    lida = leitura(g)
    for x in em_banzo(g):
        y = lj.nova(lida, [x], nomes=[q.nome for q in g.e.ligacoes_projeto])
        assert y.entrada["t_chapa"] == 8.0 and y.entrada["pilar"]["perfil"] == L3 and {d["pecas"] for d in y.entrada["diagonais"]} == {2}
        aprovada(g, y)
    r = importar(g)
    assert not r.fora and r.lugares == 14 and not g.e.soldas_metalicas
    for y in g.e.ligacoes_projeto:
        assert il.situacao(g.e, y).nome == il.NO_3D
        conferir(g, y)
    g.h.desfazer()
    assert not g.e.chapas_metalicas


def test_dupla_na_mesa_do_banzo_w():
    """Diagonais duplas soldadas pela chapa na alma do W 150: a solda existe e a chapa tem os 8 mm do afastamento."""
    g = com_pilar(PERPENDICULAR, diagonal=DUPLA)
    x = aprovada(g, lj.nova(leitura(g), [no_da_altura(g, 1.2)]))
    assert not importar(g).fora
    x = next(y for y in g.e.ligacoes_projeto if y.id == x.id)
    conferir(g, x)
    assert len(g.e.soldas_metalicas) == 1 and x.entrada["pilar"]["perfil"] == W15


def test_detalhe_mudado_na_calculadora():
    g = tesoura()
    x0 = max(em_banzo(g), key=lambda q: len(q.barras))
    x = aprovada(g, lj.nova(leitura(g), [x0]))
    d = gd.ler(x.entrada).diagonais
    d[0].n, d[1].gabarito = 3, 30.0
    x = aprovada(g, trocar(x, diagonais=d, n_banzo=5, gabarito_banzo=42.0, entre_furos=50.0, ponta=30.0))
    assert not importar(g).fora
    m = conferir(g, next(y for y in g.e.ligacoes_projeto if y.id == x.id))
    assert m.parametros["n_banzo"] == 5 and sorted(len(q.lugares) for q in g.e.parafusos_metalicos) == [2, 2, 3, 5]


def test_chapa_calculada_que_nao_cabe_entre_as_cantoneiras():
    g = tesoura()
    x = aprovada(g, trocar(lj.nova(leitura(g), em_banzo(g)[:1]), t_chapa=9.5))
    s = il.situacao(g.e, x)
    assert s.nome == il.PRONTA and "afastados 8 mm, e a chapa calculada tem 9,5" in s.motivo
    # trocadas as barras pelas da chapa de 9,5, vai
    for b in g.e.barras_metalicas:
        b.perfil = b.perfil.replace("(8 mm)", "(9,5 mm)")
    assert not importar(g).fora and g.e.chapas_metalicas[0].espessura == 9.5


def test_barra_que_deixa_de_ser_dupla_desatualiza():
    g = tesoura()
    x = aprovada(g, lj.nova(leitura(g), em_banzo(g)[:1]))
    b = next(b for b in g.e.barras_metalicas if b.id == x.lugares[0].pecas[1])
    b.perfil = L2
    s = il.situacao(g.e, x)
    assert s.nome == il.DESATUALIZADA and s.motivo == f"o perfil no nó é {L2}, e o cálculo usou 2{L2}"
    y = lj.reler(leitura(g), x)
    assert y.entrada["diagonais"][0]["pecas"] == 1 and y.entrada["t_chapa"] == 8.0


def test_calculada_com_duas_pecas_e_lancada_com_uma():
    """A conta de duas cantoneiras não vai a um nó lançado com uma: o corte duplo dos parafusos não existe lá."""
    g = com_pilar()
    x = lj.nova(leitura(g), [no_da_altura(g, 1.2)])
    d = gd.ler(x.entrada).diagonais
    d[0].pecas = 2
    x = aprovada(g, trocar(x, diagonais=d))
    assert il.situacao(g.e, x).nome == il.DESATUALIZADA and not importar(g).lugares


def solto(ponta: float, perfis=(DUPLA, DUPLA), sobe: float = 0.0, banzo: str = BANZO):
    """Um banzo com um nó de duas barras a 45°, que passa `ponta` (m) do nó."""
    g = galpao()
    a, no = np.array([20.0, 0.0, 6.0]), np.array([22.0, 0.0, 6.0 + 2 * sobe])
    e = (no - a) / np.linalg.norm(no - a)
    n = np.array([-e[2], 0.0, e[0]])
    g.e.barras_metalicas.append(bm.BarraMetalica("BI", inicio=tuple(a), fim=tuple(no + ponta * e), perfil=banzo, angulo=math.pi))
    for k, (s, p) in enumerate(zip((1, -1), perfis), 1):
        g.e.barras_metalicas.append(bm.BarraMetalica(f"D{k}", inicio=tuple(no), fim=tuple(no + 1.2 * (n + s * e)), perfil=p))
    return g


@pytest.mark.parametrize("n, cabe", ((3, True), (8, False)))
def test_parafusos_do_banzo_nao_passam_da_ponta_dele(n, cabe):
    """O banzo passa 130 mm do nó. Três parafusos a cada 40 mm vão até 40; oito, até 140, já fora dele."""
    g = solto(0.13)
    x = aprovada(g, trocar(lj.nova(leitura(g), em_no(g)), n_banzo=n))
    r = importar(g)
    if cabe:
        assert not r.fora
        conferir(g, g.e.ligacoes_projeto[0])
    else:
        assert "passam da ponta de BI" in r.fora[0][1] and il.situacao(g.e, x).nome != il.NO_3D


def test_chapa_soldada_nao_passa_da_ponta_do_banzo():
    g = solto(0.30, (L2, L2), banzo=W15)
    aprovada(g, trocar(lj.nova(leitura(g), em_no(g)), altura_chapa=700.0))
    assert "passa da ponta de BI" in importar(g).fora[0][1]


@pytest.mark.parametrize("fora", (0.0, 0.049))
def test_chapa_no_canto_do_pilar_com_a_viga(fora):
    """Diagonal a 60° do encontro do P1 com a V1: o pé da chapa na viga se corta na face do pilar, e o contorno «Cobre as barras» continua valendo, também com a
    viga um pouco fora do plano da chapa."""
    g = galpao()
    pav = next(p for p in g.e.pavimentos if p.vigas)
    v = pav.vigas[0]
    (x0, y0), (x1, y1) = v.pontos[0][:2], v.pontos[-1][:2]
    c, s = (x1 - x0) / math.hypot(x1 - x0, y1 - y0), (y1 - y0) / math.hypot(x1 - x0, y1 - y0)
    c, s = c * math.sqrt(1 - fora ** 2) - s * fora, s * math.sqrt(1 - fora ** 2) + c * fora
    alto = 3.84
    g.e.barras_metalicas.append(bm.BarraMetalica("D", inicio=(x0, y0, alto), fim=(x0 + 1.5 * c * math.cos(math.pi / 3), y0 + 1.5 * s * math.cos(math.pi / 3),
                                                                                       alto - 1.5 * math.sin(math.pi / 3)), perfil=L2))
    pilar = min(g.e.pilares, key=lambda p: math.hypot(p.x - x0, p.y - y0))
    f = gl.gerar(g.e, lgm.LigacaoMetalica("CN1", lgm.NO, [pilar.id, v.id, g.e.barras_metalicas[-1].id], {**lgm.padroes(lgm.NO), "forma": lgm.ENVOLVE}))
    assert f.chapas["CH"].contorno and {q.principal for q in f.soldas.values()} == {pilar.id, v.id}


@pytest.mark.parametrize("sobe", (0.0, 0.35))
@pytest.mark.parametrize("perfis", ((DUPLA, L2), (U6, DUPLA), (L2, L2)))
def test_pecas_misturadas_no_mesmo_no(perfis, sobe):
    """Barra simples, de um lado da chapa, com a dupla, dos dois lados, em banzo duplo horizontal e inclinado."""
    g = solto(2.0, perfis, sobe)
    aprovada(g, lj.nova(leitura(g), em_no(g)))
    assert not importar(g).fora
    conferir(g, g.e.ligacoes_projeto[0])


# --- a macro à mão ------------------------------------------------------------------------------------------------------
def test_macro_a_mao_usa_a_chapa_do_afastamento():
    g = tesoura()
    no = max(em_banzo(g), key=lambda q: len(q.barras))
    [m] = gl.candidatas(g.e, lgm.NO, no.pecas)
    assert m.parametros["espessura"] == 8.0 and m.pecas[0] == no.pecas[0]
    f = gl.gerar(g.e, m)
    assert f.auto["n_banzo"] == 3 and f.auto["gabarito_banzo"] == pytest.approx(76.2 / 2, abs=4.0) and not f.soldas
    m.parametros["espessura"] = 12.5
    with pytest.raises(lgm.LigacaoInvalida, match="afastamento das duas cantoneiras é de 8 mm"):
        gl.gerar(g.e, m)


@pytest.mark.parametrize("forma", (lgm.JUSTA, lgm.RETANGULAR, lgm.ENVOLVE))
def test_macro_soldada_e_contornos(forma):
    """Soldada, a chapa se prende ao banzo pela solda, e nada sai para trás das mesas dele."""
    g = tesoura()
    no = max(em_banzo(g), key=lambda q: len(q.barras))
    [m] = gl.candidatas(g.e, lgm.NO, no.pecas, {**lgm.padroes(lgm.NO), "prender": lgm.SOLDADA, "forma": forma})
    f = gl.gerar(g.e, m)
    assert not f.parafusos and {s.principal for s in f.soldas.values()} == {no.pecas[0], "CH"}
    c = f.chapas["CH"]
    z = [c.ponto(u, v, 0.0)[2] for u, v in c.contorno]
    assert min(z) >= no.ponto[2] - 0.0762 / 2 - 1e-6


@pytest.mark.parametrize("campo, valor, motivo", (("gabarito_banzo", 90.0, "cai fora"), ("desvio", 5.0, "Deslocar a chapa"), ("lado", lgm.FRENTE, "")))
def test_macro_a_mao_recusas(campo, valor, motivo):
    g = tesoura()
    [m] = gl.candidatas(g.e, lgm.NO, em_banzo(g)[0].pecas)
    m.parametros[campo] = valor
    if not motivo:
        assert gl.gerar(g.e, m).chapas                       # as duas ficam dos dois lados, qualquer que seja a posição escolhida
        return
    with pytest.raises(lgm.LigacaoInvalida, match=motivo):
        gl.gerar(g.e, m)


def test_as_outras_macros_recusam_a_dupla():
    g = tesoura()
    b = next(b for b in g.e.barras_metalicas if b.nome == "TS1-BI1")
    with pytest.raises(lgm.LigacaoInvalida, match="dupla cantoneira"):
        gl.gerar(g.e, lgm.LigacaoMetalica("EN1", lgm.ENRIJECEDORES, [b.id], lgm.padroes(lgm.ENRIJECEDORES)))


def test_virado_de_cabeca_para_baixo_e_o_mesmo_no():
    x = max(em_banzo(tesoura()), key=lambda q: len(q.barras))
    y = lp._virado(lp._virado(copy.deepcopy(x)))  # noqa: SLF001
    assert y == x and lp._virado(x).barras[0].vira is not x.barras[-1].vira and lp._virado(x).no == lgp.TRELICA  # noqa: SLF001
