"""MET.28o: a viga inclinada nas «Ligações do projeto» (D-4373) e o recorte da viga inclinada de altura variável (D-4372).

Contas à mão com a inclinação de 1 em 5: cos θ = 5/√26 = 0,980581 e sen θ = 0,196116. Medidas do catálogo, em mm: W 410 × 38,8 (d 399, tf 8,8), W 310 × 38,7 (d 310,
bf 165, tw 5,8, tf 9,7) e W 610 × 174,0 (d 616, bf 325, tw 14, tf 21,6)."""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import replace

import numpy as np
import pytest
from test_ligacoes_do_projeto_met29 import chapa, do_projeto, galpao, importar, macro
from test_ligacoes_do_projeto_met29d import aprovada
from test_macros_altura_variavel_as4j import PILAR, Y, Z, fazer, obra

from estructo import criterios as cr
from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_tipos as lt
from estructo.aco.ligacao_mef import LigacaoInvalida
from estructo.aco.secoes import secao
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_da_biblioteca as lb
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
from estructo.geometria.solidos import solidos_do_elemento
from estructo.geometria.solidos_metalicos import das_vigas
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp

W31, W41 = "W 310 × 38,7", "W 410 × 38,8"
SEN, COS = 1 / math.sqrt(26), 5 / math.sqrt(26)
FACE = 0.0029                                                # tw/2 da V1
MEIO = 4.0 - 0.155                                           # o meio da altura da V1


def com(*vigas):
    """O galpão com barras que saem da linha da V1, em x = 3 m: (quanto sobe por metro, m do meio da V1, para que lado de y, perfil)."""
    g = galpao()
    for k, (sobe, acima, lado, *perfil) in enumerate(vigas):
        z = MEIO + acima
        g.e.barras_metalicas.append(bm.BarraMetalica(f"B{k + 7}", inicio=(3.0, 0.0, z), fim=(3.0, 4.8 * lado, z + 4.8 * sobe), perfil=(perfil or [W41])[0], funcao="Viga"))
    return g


def leitura(g, esforcos=None):
    return lj.Leitura(g.projeto, g.e, lp.lugares(g.e), esforcos)


def das_barras(g, lida=None):
    ids = {b.id for b in g.e.barras_metalicas}
    return [x for x in (lida.lugares if lida else lp.lugares(g.e)) if x.pecas[0] in ids and x.pecas[1] == g.e.pavimentos[1].vigas[0].id]


# --- o recorte da altura variável inclinada ------------------------------------------------------------------------------------
def _na_altura_da_mesa(v, zt, zb):
    """m, onde começa o que a viga tem na altura de cada mesa do apoio, perto dele; `v`: vértices."""
    faixas = v[(v[:, 2] > zt - 0.0216) & (v[:, 0] < 1)], v[(v[:, 2] < zb + 0.0216) & (v[:, 0] < 1)]
    return [float(q[:, 0].min()) for q in faixas if len(q)]


@pytest.mark.parametrize("tipo, comeca", ((lgm.TOPO, 0.1725), (lgm.SIMPLES, 0.1725), (lgm.CANTONEIRAS, 0.1725), (lgm.ENCONTRO, 0.177)))
@pytest.mark.parametrize("sobe", (0.20, -0.20, 0.10, -0.10))
@pytest.mark.parametrize("alturas, posicao", (("600/300", "Meio"), ("300/600", "Abaixo"), ("300/600", "Acima")))
def test_a_mesa_da_viga_de_altura_variavel_para_antes_da_do_apoio(alturas, posicao, sobe, tipo, comeca):
    """As mesas do apoio vão a 162,5 mm do eixo: a da viga começa 10 mm além, na quina mais próxima. No recorte sem chapa, o comprimento vai de 5 em 5 mm da face da
    alma, que fica a 7: 155,5 + 10 → 170, a 177. O 3D e a fabricação são contas separadas."""
    g = obra(("VX", (0.0, Y, Z), (4.0, Y, Z + 4 * sobe), f"IV {alturas} × 200 × 8 × 12,5", posicao), ("VA", (0.0, Y - 3, Z), (0.0, Y + 3, Z), PILAR, posicao))
    [x] = fazer(g, tipo, g.VX, g.VA)
    assert not x.problema, x.problema
    do_apoio = np.array([p for s in solidos_do_elemento(g.e, g.VA.id) for p in s.vertices])[:, 2]
    zt, zb = do_apoio.max(), do_apoio.min()
    no_3d = _na_altura_da_mesa(np.array([p for s in solidos_do_elemento(g.e, g.VX.id) for p in s.vertices]), zt, zb)
    if x.recortes and tipo != lgm.TOPO:
        c = next(q for m in fb.fabricacao(g.e).marcas if g.VX.id in m.elementos for q in m.pecas if hasattr(q, "bocas"))
        feita = (np.vstack(cs.faces_do_perfil(c)) @ np.array(c.origem[1:]) + np.array(c.origem[0])) / 1000
        assert _na_altura_da_mesa(feita, zt, zb) == pytest.approx(no_3d, abs=2e-4)
    # a quina que encosta na altura da mesa do apoio, e não abaixo dela, pode ficar até 5 mm além
    assert all(comeca - 1e-4 <= q <= comeca + 0.005 for q in no_3d), no_3d
    if alturas == "600/300":
        assert min(no_3d) == pytest.approx(comeca, abs=1e-4)


def test_o_recorte_segue_a_mesa_da_altura_variavel():
    """Na ponta de 300 mm da viga que cresce, o recorte tira da mesa que ela tem ali, e não da de 600."""
    g = obra(("VX", (0.0, Y, Z), (4.0, Y, Z), "IV 300/600 × 200 × 8 × 12,5", "Abaixo"), ("VA", (0.0, Y - 3, Z), (0.0, Y + 3, Z), PILAR, "Abaixo"))
    [x] = fazer(g, lgm.ENCONTRO, g.VX, g.VA)
    v = np.array([p for s in solidos_do_elemento(g.e, g.VX.id) for p in s.vertices])
    [(_i, a, _b, v0, v1, _r)] = x.recortes
    na_ponta = v[v[:, 0] < a[0] + 0.001]
    s = a[0] / 4.0                                           # a altura vai de 300 a 600 em 4 m
    assert v1 == pytest.approx(0.300)
    assert na_ponta[:, 2].max() - na_ponta[:, 2].min() == pytest.approx(0.300 + 0.300 * s - (v1 - v0), abs=1e-4)


def _nas_faces(solidos):
    """Pontos a cada 2 mm nas arestas de todas as faces, para achar também o que atravessa sem ter vértice dentro."""
    return np.vstack([v[a] + np.linspace(0, 1, 2 + int(np.linalg.norm(v[b] - v[a]) / 0.002))[:, None] * (v[b] - v[a])
                      for x in solidos for v in [np.array(x.vertices)] for t in x.triangulos for a, b in zip(t, t[1:] + t[:1]) if min(abs(v[a][1] % 50), abs(v[b][1] % 50)) < 0.6])


def _malha_fechada(x) -> bool:
    lados = Counter((a, b) for t in x.triangulos for a, b in zip(t, t[1:] + t[:1]))
    return all(lados[b, a] == n for (a, b), n in lados.items())


def _folga_ate_a_mesa(p, ao_longo):
    """m, de cada mesa da W 410 × 38,8 (z de 4,0 a 3,601) ao que a viga tem na altura dela: `ao_longo`, a coordenada que sai do eixo do apoio."""
    x, z = p[:, ao_longo] % 50, p[:, 2]
    faixas = (z < 4.0 - 1e-5) & (z > 4.0 - 0.0088 + 1e-5), (z > 3.601 + 1e-5) & (z < 3.601 + 0.0088 - 1e-5)
    return [float(x[q].min()) - 0.070 for q in faixas if q.any()]


@pytest.mark.parametrize("ao_contrario", (False, True))
@pytest.mark.parametrize("tipo", (lgm.TOPO, lgm.SIMPLES, lgm.CANTONEIRAS, lgm.ENCONTRO))
@pytest.mark.parametrize("sobe", (0.35, 0.50, -0.50))
@pytest.mark.parametrize("perfil", ("W 530 × 74,0", "IV 600/400 × 200 × 8 × 12,5"))
def test_na_viga_ingreme_a_mesa_que_acaba_antes_do_eixo(perfil, sobe, tipo, ao_contrario):
    """A viga alta e íngreme tem uma das mesas avançando muito além do ponto em que o eixo dela começa: o recorte dessa mesa acaba atrás dele, e tem de sair do mesmo jeito."""
    z = 4.0 - 0.1995
    a, b, nome = (50.0, 0.0, z), (54.0, 0.0, z + 4 * sobe), perfil
    if ao_contrario:
        a, b, nome = b, a, perfil.replace("600/400", "400/600")
    g = obra(("VX", a, b, nome, "Meio"), ("VA", (50.0, -3.0, z), (50.0, 3.0, z), W41, "Meio"))
    [x] = fazer(g, tipo, g.VX, g.VA)
    assert not x.problema and len(x.recortes) == 2
    solidos = solidos_do_elemento(g.e, g.VX.id)
    folgas = _folga_ate_a_mesa(_nas_faces(solidos), 0)
    assert folgas and min(folgas) >= 0.010 - 1e-4 and all(map(_malha_fechada, solidos))
    assert min(p[0] for q in solidos for p in q.vertices) == pytest.approx(x.cortes[0][1][0], abs=1e-4)          # nada passa do corte
    if tipo != lgm.TOPO:
        c = next(q for m in fb.fabricacao(g.e).marcas if g.VX.id in m.elementos for q in m.pecas if hasattr(q, "bocas"))
        feita = (np.vstack(cs.faces_do_perfil(c)) @ np.array(c.origem[1:]) + np.array(c.origem[0])) / 1000
        achou = _folga_ate_a_mesa(feita, 0)
        assert not achou or min(achou) >= 0.010 - 1e-4
        fim = [np.array(r[2]) for r in x.recortes]                                 # os dois acabam no mesmo lugar da macro
        no_eixo = lambda q: float((1000 * q - np.array(c.origem[0])) @ np.array(c.origem[1]))  # noqa: E731
        assert sorted(b if a <= c.s0 + 0.1 else a for a, b, *_r in c.recortes) == pytest.approx(sorted(map(no_eixo, fim)), abs=0.01)


@pytest.mark.parametrize("ao_contrario", (False, True))
@pytest.mark.parametrize("tipo", (lgm.TOPO, lgm.SIMPLES, lgm.ENCONTRO))
@pytest.mark.parametrize("sobe", (0.35, 0.50, -0.50))
def test_na_viga_de_pavimento_ingreme(sobe, tipo, ao_contrario):
    g = galpao()
    m = g.e.pavimentos[1]
    for v in m.vigas:
        v.perfil, v.h, v.b = W41, 0.399, 0.140
    pontos, dfs = [(3.0, 0.0), (3.0, 4.8)], [0.0, -4.8 * sobe]
    if ao_contrario:
        pontos, dfs = pontos[::-1], dfs[::-1]
    m.vigas.append(b := el.Viga(nome="V9", pontos=pontos, perfil="W 530 × 74,0", dfs=dfs[0], dfs_fim=dfs[1]))
    [x] = fazer(g, tipo, b, m.vigas[0])
    solidos = das_vigas(g.e, {b.id})[b.id]
    folgas = _folga_ate_a_mesa(_nas_faces(solidos), 1)
    assert not x.problema and folgas and min(folgas) >= 0.010 - 1e-4 and all(map(_malha_fechada, solidos))
    assert min(p[1] for q in solidos for p in q.vertices) == pytest.approx(x.cortes[0][1][1], abs=1e-4)


@pytest.mark.parametrize("ao_contrario", (False, True))
@pytest.mark.parametrize("cima, baixo", ((300.0, None), (400.0, None), (None, 400.0), (450.0, 100.0)))
def test_o_recorte_mais_fundo_que_meia_altura_conta_da_mesa_que_tira(cima, baixo, ao_contrario):
    """A alma tem 700 no eixo do apoio e 300 a 4 m: a mesa está a 350 − 200·x/4 (mm, x em m) da linha lançada, e a borda do recorte fica a essa distância menos o que se tirou, dos dois lados do meio."""
    a, b, nome = (50.0, 0.0, Z), (54.0, 0.0, Z), "IV 700/300 × 200 × 8 × 12,5"
    if ao_contrario:
        a, b, nome = b, a, "IV 300/700 × 200 × 8 × 12,5"
    g = obra(("VX", a, b, nome, "Meio"), ("VA", (50.0, -3.0, Z), (50.0, 3.0, Z), "W 610 × 174,0", "Meio"))
    [x] = fazer(g, lgm.ENCONTRO, g.VX, g.VA, recorte_cima=cima, recorte_baixo=baixo)
    assert not x.problema
    [solido] = solidos_do_elemento(g.e, g.VX.id)
    c = next(q for m in fb.fabricacao(g.e).marcas if g.VX.id in m.elementos for q in m.pecas if hasattr(q, "bocas"))
    feita = np.vstack(cs.faces_do_perfil(c)) @ np.array(c.origem[1:]) + np.array(c.origem[0])
    assert _malha_fechada(solido)
    for tira, lado in ((cima, 1), (baixo, -1)):
        if tira is None:
            continue
        fim = next(1000 * (r[2][0] - 50.0) for r in x.recortes if (r[3] + r[4]) * lado > 0)
        for pontos in (1000 * np.array(solido.vertices), feita):
            alma = pontos[abs(abs(pontos[:, 1]) - 4.0) < 0.1] - (50000.0, 0.0, 1000 * Z)
            na_borda = alma[abs(alma[:, 0] - fim) < 0.05]
            deve = lado * (350.0 - 200.0 * fim / 4000.0 - tira)
            assert min(abs(na_borda[:, 2] - deve)) < 0.15, (na_borda, deve)


def test_recorte_no_encontro_no_meio_do_apoio_de_altura_variavel():
    """O apoio vai de 700 a 400 mm em 6 m, com o topo reto: no meio ele tem 550, e a W 530 (529 mm), com o topo no mesmo nível, bate nas duas mesas de 16. Em cima saem
    16 + 10 = 26 → 30. Contada na ponta de 700, a mesa de baixo passaria longe da viga; aqui ela também se recorta."""
    g = obra(("VX", (50.0, 0.0, Z), (54.0, 0.0, Z), "W 530 × 74,0", "Acima"), ("VA", (50.0, -3.0, Z), (50.0, 3.0, Z), "IV 700/400 × 250 × 8 × 16", "Acima"))
    [x] = fazer(g, lgm.ENCONTRO, g.VX, g.VA)
    assert sorted(round(1000 * (r[4] - r[3])) for r in x.recortes)[-1] == 30 and len(x.recortes) == 2


def test_a_viga_esconsa_de_altura_variavel_aceita_o_recorte_que_a_reta_aceita():
    """A 56° em planta a altura da viga continua a mesma: 80 + 80 cabem em 300 mm de alma."""
    g = obra(("VX", (0.0, Y, Z), (4.0, Y + 6.0, Z), "IV 320/300 × 200 × 8 × 12,5", "Meio"), ("VA", (0.0, Y - 9, Z), (0.0, Y + 9, Z), W31, "Meio"))
    [x] = fazer(g, lgm.ENCONTRO, g.VX, g.VA, recorte_cima=80.0, recorte_baixo=80.0)
    assert not x.problema and len(x.recortes) == 2


# --- o que o modelo dá à calculadora -------------------------------------------------------------------------------------------
@pytest.mark.parametrize("lado", (1, -1))
@pytest.mark.parametrize("sobe", (0.2, -0.2))
def test_o_lugar_da_viga_inclinada(sobe, lado):
    g = com((sobe, 0.020, lado))
    [x] = das_barras(g)
    z = MEIO + 0.020 + FACE * sobe                           # onde o eixo cruza a face da alma
    assert x.no == lgp.VIGA and x.calculavel and x.medida(0) == lp.Medida(W41, sobe=sobe) and x.medida(1) == lp.Medida(W31)
    [p] = x.pontas
    assert p.o == pytest.approx((3.0, lado * FACE, z)) and x.desnivel == round(1000 * (4.0 - z) - 199.5 / COS)
    s = math.copysign(SEN, sobe)
    assert p.X == pytest.approx((0.0, lado * COS, s)) and p.Z == pytest.approx((0.0, -lado * s, COS)) and p.Y == pytest.approx((-lado, 0.0, 0.0))
    assert lp.cabem(lgp.VIGA, *x.medidas, x.desnivel) == ((lt.TOPO,), "")


@pytest.mark.parametrize("sobe, perfil, motivo", ((0.7, W41, "mais de 30°"), (0.2, "IV 410/300 × 140 × 6,3 × 9,5", "chega inclinada à viga de apoio")))
def test_as_inclinadas_que_continuam_de_fora(sobe, perfil, motivo):
    achados = das_barras(com((sobe, 0.0, 1, perfil)))
    assert [x.motivo for x in achados if motivo in x.motivo] and not any(x.calculavel for x in achados)


def test_a_quase_nivelada_segue_como_horizontal():
    [x] = [x for x in das_barras(com((0.01, 0.0, 1)))]
    assert x.calculavel and x.medidas == () and x.pontas[0].X == pytest.approx((0.0, 1.0, 0.0))


@pytest.mark.parametrize("articulada", (True, False))
def test_os_esforcos_vem_nos_eixos_da_viga(articulada):
    """Da V1 a outra W 310 entre os pilares, 1 m mais alta a 5 m dela: 10 kN/m de permanente e o peso próprio. Com as pontas articuladas, cada uma leva metade da carga, a prumo: na viga,
    Vz = −R·cos θ e, na normal, −R·sen θ em baixo e +R·sen θ em cima; a soma das duas pontas fica a prumo de qualquer jeito."""
    g = galpao()
    g.e.barras_metalicas.append(bm.BarraMetalica("B8", inicio=(0.0, 5.0, MEIO + 1.0), fim=(6.0, 5.0, MEIO + 1.0), perfil=W31, funcao="Viga"))
    b = bm.BarraMetalica("B7", inicio=(3.0, 0.0, MEIO), fim=(3.0, 5.0, MEIO + 1.0), perfil=W41, funcao="Viga", carga_permanente=10.0, articulada_inicio=articulada,
                         articulada_fim=articulada)
    g.e.barras_metalicas.append(b)
    esforcos = lp.Esforcos(g.projeto, g.e, portico_resolvido(g.projeto, g.e, "teste", extras=False))
    dois = sorted((x for x in lp.lugares(g.e) if x.pecas[0] == b.id and x.no == lgp.VIGA), key=lambda x: x.ponto[1])
    assert [x.medida(0).sobe for x in dois] == pytest.approx([0.2, -0.2]) and all(x.calculavel for x in dois)
    gama = {c: cr.valor_efetivo(c, g.projeto.criterios, g.e.norma, edificio=g.e.id).valor for c in ("metalicas_gama_permanente", "metalicas_gama_peso_proprio")}
    q = gama["metalicas_gama_permanente"] * 10.0 + gama["metalicas_gama_peso_proprio"] * secao(W41).area * 7850 * 9.81 / 1000
    ds = [esforcos.no_lugar(x) for x in dois]
    k = int(ds[0].valores[:, 2].argmin())
    total = q * (5.0 - 2 * FACE) / COS                       # a carga é por metro de barra; a dos pedaços até o eixo do apoio não passa pela ligação
    no_mundo = sum(d.valores[k, :3] @ np.array([p.X, p.Y, p.Z]) for d, x in zip(ds, dois) for p in x.pontas)
    assert no_mundo == pytest.approx((0.0, 0.0, -total), rel=0.01, abs=0.02)
    if articulada:
        assert all(d.rotulada for d in ds) and lp.tipo_de_partida(dois[0], ds[0]) == lt.TOPO
        assert ds[0].valores[k] == pytest.approx((-total / 2 * SEN, 0, -total / 2 * COS, 0, 0, 0), rel=0.02, abs=0.05)
        assert ds[1].valores[k] == pytest.approx((total / 2 * SEN, 0, -total / 2 * COS, 0, 0, 0), rel=0.02, abs=0.05)


# --- no 3D -----------------------------------------------------------------------------------------------------------------------
def _no_3d(g, x, k=0):
    """A ligação aprovada `x`, posta no 3D, e a macro de um dos lugares dela."""
    x = aprovada(g, x)
    s = il.situacao(g.e, x)
    assert (s.nome, s.motivo) == (il.PRONTA, "")
    r = importar(g)
    x = do_projeto(g, x.id)
    assert r.fora == [] and il.situacao(g.e, x).nome == il.NO_3D
    return x, macro(g, x, k)


def _da_calculadora(x, k, p):
    """Do ponto da calculadora (m, com X = 0 no meio da alma do apoio) ao edifício: ela tem X deitado, e a ponta traz os eixos da viga."""
    lado = math.copysign(1.0, x.pontas[k].X[1])
    return np.array(x.pontas[k].o) + np.array([-lado * p[1], lado * (p[0] - FACE), p[2]])


@pytest.mark.parametrize("sobe, acima, lado", ((0.2, 0.020, 1), (-0.2, 0.020, 1), (0.2, 0.0, -1)))
def test_o_3d_e_a_ligacao_calculada(sobe, acima, lado):
    """A chapa de topo, os parafusos, as chapas de reforço e as mesas recortadas caem no mesmo lugar nas duas contas."""
    g = com((sobe, acima, lado))
    lida = leitura(g)
    [lugar] = das_barras(g, lida)
    y = lj.nova(lida, [lugar])
    assert y.entrada["tipo"] == lt.TOPO and y.entrada["viga"]["sobe"] == sobe and y.origem == lgp.DE_EXEMPLO
    y.entrada = gd.guardar(lt.com_reforco(gd.ler(y.entrada)))
    y, m = _no_3d(g, y)
    calculada = gd.montar(y.entrada)
    cantos = {"Chapa de topo": "CH", "Reforço da alma, esquerdo": "RA1", "Reforço da alma, direito": "RA2"}
    feitos = {nome: np.array([c.ponto(*a) for a in c.contorno]) for nome, chave in cantos.items() for c in [chapa(g, m, chave)]}
    for nome, q in feitos.items():
        certos = np.array([_da_calculadora(lugar, 0, c) for c in calculada.peca(nome).poligonos[0]])
        ordem = lambda v: v[np.lexsort(np.round(v[:, 1:], 4).T)][:, 1:]  # noqa: E731
        if nome == "Chapa de topo":                          # a da calculadora é o plano do meio dela
            assert (q[:, 0].min(), q[:, 0].max()) == pytest.approx((certos[:, 0].min(), certos[:, 0].max()), abs=1e-4)
            assert (q[:, 2].min(), q[:, 2].max()) == pytest.approx((certos[:, 2].min(), certos[:, 2].max()), abs=6e-4)
        else:                                                # o desnível entra na conta em mm inteiros
            assert ordem(q) == pytest.approx(ordem(certos), abs=6e-4)
    furos = sorted(tuple(np.round(p, 6)) for q in g.e.parafusos_metalicos if q.id == m.criadas["PF"] for p in q.lugares)
    certos = sorted((round(q[0], 6), round(q[2], 6)) for b in calculada.parafusos for q in [_da_calculadora(lugar, 0, b.centro)])
    assert np.array([(p[0], p[2]) for p in furos]) == pytest.approx(np.array(certos), abs=6e-4)
    b = next(q for q in g.e.barras_metalicas if q.id == lugar.pecas[0])
    v = np.array([p for s in solidos_do_elemento(g.e, b.id) for p in s.vertices]) * (1, lado, 1)
    na_mesa = v[(v[:, 2] > 4.0 - 0.0097) & (v[:, 1] < 1.0)]
    assert len(na_mesa) and na_mesa[:, 1].min() >= 0.0925 - 1e-4            # a mesa da V1 vai a 82,5, mais 10


@pytest.mark.parametrize("vigas, dois", ((((0.2, 0.0, 1), (0.2, 0.0, -1)), False), (((0.2, 0.0, 1), (-0.2, 0.0, -1)), True), (((0.2, 0.0, 1), (0.0, 0.0, -1, W31)), True)))
def test_vigas_dos_dois_lados(vigas, dois):
    """Em cumeeira, o detalhe das duas é um só; na mesma reta uma sobe e a outra desce, e cada uma tem o seu."""
    g = com(*vigas)
    lida = leitura(g)
    meus = das_barras(g, lida)
    [grupo] = [q for q in lp.agrupar(g.e, g.projeto, lida.lugares, None) if q.lugares[0].pecas in {x.pecas for x in meus}]
    assert len(grupo.lugares) == 2 and grupo.tipo == lt.TOPO and (grupo.diferentes is not None) == dois
    x, _m = _no_3d(g, lj.nova(lida, grupo.lugares, grupo.tipo))
    assert x.dois_detalhes == dois and "outra" in x.entrada
    if dois:
        assert (x.entrada["viga"]["sobe"], x.entrada["outra"]["viga"].get("sobe", 0.0)) == (0.2, vigas[1][0])
        assert lj.reler(leitura(g), x).entrada == x.entrada


def test_mudar_a_inclinacao_desatualiza_e_reler_acerta():
    g = com((0.2, 0.0, 1))
    lida = leitura(g)
    x, _m = _no_3d(g, lj.nova(lida, das_barras(g, lida)))
    b = g.e.barras_metalicas[0]
    b.fim = (3.0, 4.8, MEIO + 4.8 * 0.25)
    s = il.situacao(g.e, x)
    assert s.nome == il.DESATUALIZADA and "a inclinação da viga no nó é +25,0 %, e o cálculo usou +20,0 %" in s.motivo
    assert lj.reler(leitura(g), x).entrada["viga"]["sobe"] == 0.25
    b.inicio, b.fim = (3.0, 0.0, MEIO + 0.0045), (3.0, 4.8, MEIO + 0.0045)              # nivelada, com o topo onde estava
    s = il.situacao(g.e, x)
    assert s.nome == il.DESATUALIZADA and "a inclinação da viga no nó é nenhuma, e o cálculo usou +20,0 %" in s.motivo
    assert "sobe" not in lj.reler(leitura(g), x).entrada["viga"]


@pytest.mark.parametrize("a_mais", (0.0, 0.0002, 0.0005))
def test_pares_na_mesma_reta_quase_iguais_ficam_juntos(a_mais):
    g = com((0.2, 0.0, 1), (-0.2, 0.0, -1))
    g.e.barras_metalicas += [bm.BarraMetalica(f"C{k}", inicio=(4.5, 0.0, MEIO), fim=(4.5, 4.8 * lado, MEIO + 4.8 * sobe), perfil=W41, funcao="Viga")
                             for k, (sobe, lado) in enumerate(((0.2, 1), (-0.2 - a_mais, -1)))]
    lida = leitura(g)
    y = lj.nova(lida, das_barras(g, lida))
    assert y.dois_detalhes and len(y.lugares) == 4 and y.entrada["viga"]["sobe"] == 0.2
    [grupo] = [q for q in lp.agrupar(g.e, g.projeto, lida.lugares, None) if {x.pecas for x in q.lugares} & {x.pecas for x in das_barras(g, lida)}]
    assert len(grupo.lugares) == 4


def test_inclinacoes_diferentes_nao_recebem_o_mesmo_detalhe():
    g = com((0.2, 0.0, 1))
    b = bm.BarraMetalica("B8", inicio=(4.5, 0.0, MEIO), fim=(4.5, 4.8, MEIO + 4.8 * 0.21), perfil=W41, funcao="Viga")
    g.e.barras_metalicas.append(b)
    lida = leitura(g)
    a, c = das_barras(g, lida)
    assert a.desnivel == pytest.approx(c.desnivel, abs=1.0) and a.forma != c.forma
    with pytest.raises(LigacaoInvalida, match="mesmos perfis"):
        lj.nova(lida, [a, c])


def test_o_detalhe_da_biblioteca_fica_com_a_inclinacao_da_obra():
    g = com((0.2, 0.0, 1))
    lida = leitura(g)
    x = lj.nova(lida, das_barras(g, lida))
    d = lb.da_ligacao(g.e, x)
    assert "viga" not in d.entrada
    p = gd.ler(x.entrada)
    mais = replace(d, entrada={**d.entrada, "sobra_sup": p.sobra_sup - 10.0})
    y = lb.com_detalhe(x, mais)
    assert y.entrada["viga"] == x.entrada["viga"] and y.entrada["sobra_sup"] == p.sobra_sup - 10.0
    curto = replace(d, entrada={**d.entrada, "recorte_cima": p.recorte_cima - 15.0})             # o da viga nivelada: a mesa subiria até a do apoio
    with pytest.raises(LigacaoInvalida, match="bate na mesa de cima"):
        lb.com_detalhe(x, curto)


# --- na tela --------------------------------------------------------------------------------------------------------------------
def test_a_janela_so_tem_chapa_de_topo_e_a_inclinacao_travada(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    g = com((0.2, 0.0, 1))
    j.definir_projeto(g.projeto)
    j.ligacoes.abrir_lista().sugerir_bt.click()
    x = next(x for x in g.e.ligacoes_projeto if x.no == lgp.VIGA and x.entrada["viga"].get("sobe"))
    arvore = j.ligacoes.abrir_lista().arvore                  # ela relê o projeto na volta seguinte do laço de eventos
    qtbot.waitUntil(lambda: f"{W41} a +20,0 % em {W31}" in [arvore.topLevelItem(k).text(1) for k in range(arvore.topLevelItemCount())], timeout=5000)
    j.ligacoes.abrir(x.id)
    v = j.ligacoes.calculadoras[x.id]
    try:
        assert not v.mudada and "Não vai ao 3D" not in v.calc.faixa.texto.text(), v.calc.faixa.texto.text()
        assert [v.calc.tipo.itemData(k) for k in range(v.calc.tipo.count())] == [lt.TOPO]
        assert v.calc.sobe_viga.value() == 20.0 and not v.calc.sobe_viga.isEnabled() and v.calc.dados().viga.sobe == 0.2
    finally:
        j.ligacoes.fechar()
