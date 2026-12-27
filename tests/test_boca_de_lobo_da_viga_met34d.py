"""MET.34d: a boca de lobo da viga do pavimento em tubo e o gabarito do tubo de conjunto soldado (D-3465).

As medidas esperadas são contas à mão, em mm, com os tubos TC 141,30 × 3,75 (raio 70,65) e TC 88,90 × 2,65 (raios 44,45 por fora e 41,80 por
dentro), como em `test_boca_de_lobo_met34b`: na coroa a ponta fica a 70,65 do eixo do outro tubo e na sela a √(70,65² − 41,80²) = 56,957.
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_boca_de_lobo_met34b import (  # noqa: F401
    GRANDE,
    PEQUENO,
    QUADRADO,
    RI,
    RO,
    R,
    barra,
    fazer,
    g,
)
from test_recorte_no_encontro_met34 import fabricada, fechada, malha

from estructo.aco import fabricacao as fb
from estructo.aco import gabarito_tubo as gt
from estructo.geometria.solidos_metalicos import das_vigas
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps

SELA = math.sqrt(R ** 2 - RI ** 2)


def viga(g, nome, a, b, perfil=PEQUENO, **campos):  # noqa: F811
    v = el.Viga(nome=nome, pontos=[a, b], perfil=perfil, **campos)
    g.mez.vigas.append(v)
    return v


def par(g, fim=(23.0, 23.0), apoiada=True, **campos):  # noqa: F811
    """A viga VT, em Y, chega em x = 23 à VG, em X sobre y = 20: as duas com o topo no nível do pavimento, e a VT no meio da altura da outra."""
    grande = viga(g, "VG", (20.0, 20.0), (26.0, 20.0), GRANDE)
    pequena = viga(g, "VT", (23.0, 20.0), fim, dfs=(R - RO) / 1000, **campos)
    pequena.apoios = [grande.id] if apoiada else []
    return grande, pequena


def ponta_em_y(g, v, y0=20.0):  # noqa: F811
    """Os vértices da ponta do lado de y0, em mm: (x − 23000, y − y0, z do eixo da VG)."""
    eixo = g.cota - R / 1000
    return [(1000 * (x - 23), 1000 * (y - y0), 1000 * (z - eixo)) for x, y, z in malha(g, v) if y - y0 < 0.5]


@pytest.fixture(autouse=True)
def _cota(g):  # noqa: F811
    g.cota = next(i.cota for i in g.e.instancias_de(g.mez.id))


@pytest.mark.parametrize("apoiada", [True, False])
def test_no_esquadro_a_sela_e_a_coroa(g, apoiada):  # noqa: F811
    grande, pequena = par(g, apoiada=apoiada)
    [x] = fazer(g, lgm.ENCONTRO, pequena, grande)
    assert x.pecas == [pequena.id, grande.id] and len(x.bocas) == 1
    ponta = ponta_em_y(g, pequena)
    assert len(ponta) == 48
    assert [y for _x, y, z in ponta if abs(z) < 0.01] == pytest.approx([R, R], abs=1e-3)
    assert [y for _x, y, z in ponta if abs(abs(z) - RO) < 0.01] == pytest.approx([SELA, SELA], abs=1e-3)
    [s] = das_vigas(g.e, {pequena.id})[pequena.id]
    assert fechada(s)
    # o aço: a área do polígono de 48 lados vezes o comprimento médio, entre o da sela e o da coroa
    area = 24 * math.sin(math.pi / 24) * (RO ** 2 - RI ** 2) * 1e-6
    assert area * (3.0 - R / 1000) < s.volume_exato < area * (3.0 - SELA / 1000)


def test_a_viga_pesa_e_mede_como_a_barra_igual(g):  # noqa: F811
    """O mesmo tubo lançado como barra (MET.34b) é o oráculo do volume, da peça da fábrica e do gabarito."""
    grande, pequena = par(g)
    fazer(g, lgm.ENCONTRO, pequena, grande)
    outra, b = barra(g, "B1", (30.0, 0.0, 10.0), (36.0, 0.0, 10.0), GRANDE), barra(g, "B2", (33.0, 0.0, 10.0), (33.0, 3.0, 10.0), PEQUENO)
    fazer(g, lgm.ENCONTRO, b, outra)
    from estructo.geometria.solidos import solidos_do_elemento
    [s], [t] = das_vigas(g.e, {pequena.id})[pequena.id], solidos_do_elemento(g.e, b.id)
    assert s.volume_exato == pytest.approx(t.volume_exato, rel=2e-5)          # o contorno da viga é arredondado ao µm: 1,2e-5 já no tubo inteiro
    c, d = fabricada(g, pequena), fabricada(g, b)
    assert c.comprimento == pytest.approx(3000.0 - SELA, abs=1e-3) == d.comprimento
    [x], [y] = gt.do_conjunto(c), gt.do_conjunto(d)
    assert x.ponta == y.ponta == 0 and x.altura == pytest.approx(y.altura)
    assert [q for f in x.faixas for p in f.curva for q in p] == pytest.approx([q for f in y.faixas for p in f.curva for q in p], abs=1e-3)


def test_torta_em_planta_o_bico_e_o_calcanhar(g):  # noqa: F811
    grande, pequena = par(g, (26.0, 23.0))
    fazer(g, lgm.ENCONTRO, pequena, grande)
    c = math.cos(math.pi / 4)
    ponta = [((x + y) * c, (y - x) * c, z) for x, y, z in ponta_em_y(g, pequena)]                 # (ao longo, de lado, altura)
    assert sorted(s for s, _u, z in ponta if abs(z) < 0.01) == pytest.approx([R / c - RI, R / c + RO], abs=1e-3)
    assert [s for s, _u, z in ponta if abs(abs(z) - RO) < 0.01] == pytest.approx([SELA / c] * 2, abs=1e-3)


def test_inclinada(g):  # noqa: F811
    """A VT sobe 1 m em 3 m: no plano vertical dos eixos as geratrizes de cima e de baixo não mudam a distância ao eixo da VG medida na perpendicular."""
    grande, pequena = par(g, dfs_fim=(R - RO) / 1000 - 1.0)
    fazer(g, lgm.ENCONTRO, pequena, grande)
    from estructo.geometria.pecas_de_aco import prismas
    [q] = prismas(g.e, {pequena.id})
    [s] = das_vigas(g.e, {pequena.id})[pequena.id]
    assert fechada(s)
    alfa = math.atan2(1.0, 3.0)
    ponta = [v for v in s.vertices if v[1] < 20.5]
    # cada vértice: o ponto da parede na mesma geratriz que toca o cilindro da VG, de raio R em volta do eixo dela
    eixo = g.cota - R / 1000
    d = (0.0, math.cos(alfa), math.sin(alfa))
    p0 = q.origem
    for x, y, z in ponta:
        w = [1000 * (a - b) for a, b in zip((x, y, z), p0)]
        ao_longo = sum(a * b for a, b in zip(w, d))
        fora = [a - ao_longo * b for a, b in zip(w, d)]
        assert math.hypot(*fora) == pytest.approx(RO, abs=1e-3)
        perto = min(math.hypot(1000 * (y - 20.0) - fora[1] * (1 - r / RO), 1000 * (z - eixo) - fora[2] * (1 - r / RO)) for r in (RO, RI))
        assert perto >= R - 1e-3
    # a barra que a fábrica corta vai da geratriz mais comprida de uma ponta à da outra, que é cortada a prumo: RO · tan α além do eixo
    c = fabricada(g, pequena)
    assert c.bocas and c.bocas[0] and not c.bocas[1]
    ao_longo = [1000 * sum(a * b for a, b in zip(v, d)) for v in s.vertices]
    topo = g.cota - (R - RO) / 1000 + 1.0                       # a geratriz de cima, no fim da linha; o eixo fica RO / cos α abaixo, a prumo
    no_eixo = 1000 * sum(a * b for a, b in zip((23.0, 23.0, topo - RO / math.cos(alfa) / 1000), d))
    assert max(ao_longo) == pytest.approx(no_eixo + RO / 3, abs=0.01)
    assert c.comprimento == pytest.approx(max(ao_longo) - min(ao_longo), abs=0.01)


def test_nas_duas_pontas_em_pilar_e_em_tubo_quadrado(g):  # noqa: F811
    """Entre dois pilares redondos, 3 m de eixo a eixo: a peça mede 3000 − 2 · √(70,65² − 42,35²), do canto de dentro da parede do quadrado."""
    novos = [el.Pilar(nome=n, x=30.0, y=y, nasce_pavimento_id=g.p1.nasce_pavimento_id, morre_pavimento_id=g.p1.morre_pavimento_id,
                      lances=[el.LancePilar(q.pavimento_id, perfil=GRANDE) for q in g.p1.lances]) for n, y in (("PA", 30.0), ("PB", 33.0))]
    g.e.pilares += novos
    v = viga(g, "VQ", (30.0, 30.0), (30.0, 33.0), QUADRADO)
    feitas = fazer(g, lgm.ENCONTRO, v, *novos)
    assert len(feitas) == 2 and all(len(x.bocas) == 1 for x in feitas)
    [s] = das_vigas(g.e, {v.id})[v.id]
    assert fechada(s)
    canto = math.sqrt(R ** 2 - (45.0 - 2.65) ** 2)
    ys = [1000 * (p[1] - 30.0) for p in s.vertices]
    assert (min(ys), max(ys)) == pytest.approx((canto, 3000 - canto), abs=1e-3)
    c = fabricada(g, v)
    assert c.comprimento == pytest.approx(3000 - 2 * canto, abs=1e-3)
    assert [x.ponta for x in gt.do_conjunto(c)] == [0, 1]


def test_em_cada_repeticao(g):  # noqa: F811
    grande, pequena = par(g)
    g.mez.repeticoes = 3
    fazer(g, lgm.ENCONTRO, pequena, grande)
    cotas = [i.cota for i in g.e.instancias_de(g.mez.id)]
    solidos = sorted(das_vigas(g.e, {pequena.id})[pequena.id], key=lambda s: s.caixa[2])
    assert len(cotas) == len(solidos) == 3
    for cota, s in zip(sorted(cotas), solidos):
        assert min(1000 * (y - 20.0) for _x, y, _z in s.vertices) == pytest.approx(SELA, abs=1e-3)
        assert max(z for *_p, z in s.vertices) == pytest.approx(cota - (R - RO) / 1000, abs=1e-5)
    pecas = [p for m in fb.fabricacao(g.e).vigas for p in m.pecas if p.elemento_id == pequena.id]
    assert len(pecas) == 3 and all(p.comprimento == pytest.approx(3000.0 - SELA, abs=1e-3) for p in pecas)


def test_marca_igual_na_outra_ponta(g):  # noqa: F811
    """Duas vigas iguais, uma cortada no começo e a outra no fim, são a mesma peça vista da outra ponta: uma marca só."""
    grande, a = par(g)
    b = viga(g, "VU", (24.5, 23.0), (24.5, 20.0), dfs=(R - RO) / 1000)
    b.apoios = [grande.id]
    fazer(g, lgm.ENCONTRO, a, grande)
    fazer(g, lgm.ENCONTRO, b, grande)
    [marca] = [m for m in fb.fabricacao(g.e).vigas if a.id in {p.elemento_id for p in m.pecas}]
    assert {p.elemento_id for p in marca.pecas} == {a.id, b.id}


def test_a_linha_que_para_na_face_e_a_que_desliga(g):  # noqa: F811
    from dataclasses import replace
    grande, pequena = par(g)
    pequena.pontos[0] = (23.0, 20.0 + R / 1000)               # a linha para na face: a ponta entra na curva mesmo assim
    [x] = fazer(g, lgm.ENCONTRO, pequena, grande)
    assert min(y for _x, y, _z in ponta_em_y(g, pequena)) == pytest.approx(SELA, abs=1e-3)
    g.h.executar(lgm.lancar(g.e, replace(x, parametros={**x.parametros, "boca": False})))
    assert {round(y, 2) for _x, y, _z in ponta_em_y(g, pequena)} == {R}


# --- o gabarito do tubo de conjunto soldado -----------------------------------------------------------------------------
def soldado(g, b2=((23.0, 0.0, 10.0), (23.0, 3.0, 10.0)), principal="B1", perfil=PEQUENO):  # noqa: F811
    """O tubo B2 em boca de lobo no B1, soldados na fábrica. A marca do conjunto, com o tubo cortado e a ligação dele."""
    a, b = barra(g, "B1", (20.0, 0.0, 10.0), (26.0, 0.0, 10.0), GRANDE), barra(g, "B2", *b2, perfil)
    fazer(g, lgm.ENCONTRO, b, a)
    sozinho = gt.do_conjunto(fabricada(g, b))
    de, para = (a, b) if principal == "B1" else (b, a)
    g.e.soldas_metalicas.append(ps.SoldaMetalica(principal=de.id, secundarias=[para.id]))
    f = fb.fabricacao(g.e)
    [m] = [m for m in f.marcas if any({a.id, b.id} <= set(ids) for ids in f.conjuntos.get(m.marca, ()))]
    return m, sozinho


def test_no_conjunto_o_papel_e_o_mesmo_com_os_lados_do_desenho_dele(g):  # noqa: F811
    m, [antes] = soldado(g)
    [(nome, tubo, [x])] = gt.da_marca(m)
    assert nome == f"{m.marca}-P2" and tubo.nome == PEQUENO
    assert x.faixas[0].curva == antes.faixas[0].curva and x.altura == antes.altura
    # o B1 está deitado em X; o B2 sai dele em Y, que no desenho do conjunto é a frente ou o fundo: a ponta cortada fica do lado do B1
    longe = np.concatenate([np.array(q) for q in m.peca.geometria.perfis[1][0].faces]).mean(0)
    assert abs(longe[1]) > 1000 and abs(longe[2]) < 100
    assert x.nome == ("ponta de trás" if longe[1] < 0 else "ponta da frente")
    # quem olha por fora com a ponta para cima vê as quatro geratrizes, e a esquerda e a direita são as do eixo do B1
    lados = [n for *_q, n in x.faixas[0].geratrizes]
    assert {lados[0], lados[2]} == {"à esquerda", "à direita"} and {lados[1], x.emenda} == {gt.CIMA, gt.BAIXO}


@pytest.mark.parametrize("sentido", [1, -1])
def test_no_conjunto_cada_lado_do_papel_cai_no_lado_que_ele_diz(g, sentido):  # noqa: F811
    """Tubo quadrado subindo inclinado, nos dois sentidos: a faixa «em cima» é a da face que no desenho do conjunto está em cima, com a curva dela."""
    pontos = ((23.0, 0.0, 10.0), (24.0, 0.0, 11.5))
    m, _antes = soldado(g, pontos[::sentido], perfil=QUADRADO)
    [(_nome, _p, [x])] = gt.da_marca(m)
    assert x.ponta == (0 if sentido > 0 else 1)
    parte = m.peca.geometria.perfis[1][0]
    v = np.unique(np.round(np.concatenate([np.array(q) for q in parte.faces]), 3), axis=0)
    eixo = m.peca.geometria.perfis[0][0]
    do_b1 = np.concatenate([np.array(q) for q in eixo.faces])[:, 1:].mean(0)
    perto = v[np.linalg.norm(v[:, 1:] - do_b1, axis=1) < 250]
    longe = v[np.linalg.norm(v[:, 1:] - do_b1, axis=1) > 250].mean(0)
    d = longe - perto.mean(0)
    assert x.nome == ("ponta de baixo" if d[2] > 0 else "ponta de cima")
    d = d / np.linalg.norm(d)
    normais = {"à esquerda": (-1, 0, 0), "à direita": (1, 0, 0), gt.FRENTE: (0, -1, 0), gt.TRAS: (0, 1, 0)}
    assert {q.geratrizes[0][2] for q in x.faixas} == set(normais)
    diferencas = []
    for q in x.faixas:
        n = np.array(normais[q.geratrizes[0][2]], float)
        n -= n @ d * d
        n /= np.linalg.norm(n)
        meio, direita = perto @ n, np.cross(-d, n)            # quem olha a face por fora, com a ponta para cima
        na_face = perto[meio > meio.max() - 0.01]
        assert len(na_face) > 4
        xs, ys = zip(*[(a - q.x0 - 45.0, y) for a, y in q.curva])
        centro = ((na_face @ direita).max() + (na_face @ direita).min()) / 2
        diferencas += [float(p @ d) + np.interp(p @ direita - centro, xs, ys) for p in na_face]
    # cada vértice da ponta, nas quatro faces, à mesma distância da borda reta: a curva de cada faixa é a da face que ela diz
    assert max(diferencas) - min(diferencas) < 0.1


def test_no_conjunto_o_tubo_principal(g):  # noqa: F811
    m, [antes] = soldado(g, principal="B2")
    [(nome, tubo, [x])] = gt.da_marca(m)
    assert nome == m.marca and tubo.nome == PEQUENO and x.faixas[0].curva == antes.faixas[0].curva
    s = np.concatenate([np.array(q) for q in m.peca.geometria.perfis[0][0].faces])[:, 0]
    outro = np.concatenate([np.array(q) for q in m.peca.geometria.perfis[1][0].faces])[:, 0].mean()
    assert x.nome == (gt.PONTAS[0] if outro < s.mean() else gt.PONTAS[1])


def test_no_conjunto_vai_ao_dxf_e_a_prancha(g, tmp_path):  # noqa: F811
    from estructo.aplicacoes import exportar_cnc as ec
    from estructo.aplicacoes import metalica_desenho as md
    m, _antes = soldado(g)
    [linha] = [x for x in ec.linhas(g.e) if x.gabaritos]
    assert linha.marca == f"{m.marca}-P2" and [c.marca for c in linha.lugares] == [m.marca]
    [alvo] = ec.gravar([linha], tmp_path, (ec.DXF,)).arquivos
    assert alvo.name == f"{m.marca}-P2.dxf"
    [item] = [x for x in md.inventario(md.montar(g.e)) if x.grupo == md.GRUPO_GABARITOS]
    assert item.nome == f"Gabarito {m.marca}-P2"
    com, _a = md.documentos(g.e, (), md.Escolha(desenhos=frozenset({item.nome}), inteira=True))
    textos = " ".join(o.anotacao.texto for d in com if d.nome == item.nome for o in d.objetos if o.anotacao is not None)
    assert f"do conjunto {m.marca}" in textos and "na posição do desenho do conjunto" in textos


def test_o_gabarito_da_viga_do_pavimento_na_prancha(g):  # noqa: F811
    from estructo.aplicacoes import metalica_desenho as md
    grande, pequena = par(g)
    fazer(g, lgm.ENCONTRO, pequena, grande)
    [item] = [x for x in md.inventario(md.montar(g.e)) if x.grupo == md.GRUPO_GABARITOS]
    assert item.elementos == {pequena.id}
