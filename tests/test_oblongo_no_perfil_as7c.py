"""AS.7c: furo oblongo no perfil e na chapa de ligação (ADVANCE-STEEL.md).

Contas à mão. Parafuso de 3/4" (19,05 mm), furo de 21 mm: o pouco alongado tem 19,05 + 6 = 25 mm, 4 a mais que a largura. A viga chega à
alma do pilar HP 250 × 62,0, de 246 mm de altura: os furos a ±50 mm do eixo ficam a 73 e 173 mm da borda da seção. Linhas da chapa de topo a 80 e 120 mm uma da outra."""
from __future__ import annotations

import copy
import math
import pickle

import numpy as np
import pytest
from shapely.geometry import Polygon
from test_macros_de_ligacao_met28 import chapa, fazer, g  # noqa: F401
from test_trabalho_em_chapas_as7 import achar, refazer, textos_da_folha

from estructo.aco import cnc_dstv as nc
from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aco import numeracao as nm
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import trabalho_em_chapas as tc
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario


@pytest.fixture
def topo(g):  # noqa: F811
    """(obra, ligação, chapa, grupo de parafusos): a V1 no pilar P1 por chapa de topo, 3 linhas de 2 parafusos."""
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=16.0, sobra_cima=20.0, sobra_baixo=20.0, largura=180.0, linhas=3, borda=70.0, passos="80; 120")
    return g, x, chapa(g, x, "CH"), grupo(g, x)


def grupo(g, x):  # noqa: F811
    return next(p for p in g.e.parafusos_metalicos if p.id == x.criadas["PF"])


def do_pilar(g):  # noqa: F811
    """(marca, linha do CNC) do P1."""
    from estructo.aplicacoes import exportar_cnc as ec
    m = next(m for m in fb.fabricacao(g.e, g.projeto.criterios).marcas if g.p1.id in m.elementos or getattr(m.peca, "elemento_id", "") == g.p1.id)
    return m, next(x for x in ec.linhas(g.e, g.projeto.criterios) if x.marca == m.perfil)


def da_alma(x) -> list:
    """Os da ligação: os outros furos da alma ficam na ponta de cima, a mais de 6 m."""
    return sorted((f for f in x.peca.furos if f.x < 6000), key=lambda f: (f.x, f.y))


# --- o comando ----------------------------------------------------------------------------------------------------------
def test_grupo_inteiro_muda_e_o_desfazer_volta(topo):
    g, x, c, _p = topo  # noqa: F811
    [p] = refazer(g, tc.alongar_furos(g.e, [g.p1.id], tc.POUCO_ALONGADO), grupo(g, x).id)
    assert p.oblongos == [(g.p1.id, 25.0, False)] and len(p.lugares) == 6
    # o muito alongado, 2,5 × 19,05 = 47,6, vai ao milímetro de baixo; a chapa guarda a forma dela ao lado da do pilar
    [p] = refazer(g, tc.alongar_furos(g.e, [c.id], tc.MUITO_ALONGADO, 90.0), p.id)
    assert p.oblongos == [(g.p1.id, 25.0, False), (c.id, 47.0, True)] and achar(g, c.id).oblongos == []
    [p] = refazer(g, tc.alongar_furos(g.e, [g.p1.id], tc.REDONDO), p.id)
    assert p.oblongos == [(c.id, 47.0, True)]


def test_o_que_o_comando_recusa(topo):
    g, _x, c, _p = topo  # noqa: F811
    for ids, resto, motivo in (([g.v1.id], {}, "não tem furos"), ([g.p1.id], {"angulo": 30.0}, "a 0° ou a 90°"),
                               ([c.id], {"tipo": tc.POR_MEDIDA, "comprimento": 21.0}, "passar da largura"), ([c.id], {"tipo": tc.REDONDO}, "já estão")):
        with pytest.raises(cm.ComandoRecusado, match=motivo):
            tc.alongar_furos(g.e, ids, **resto)


def test_perto_de_um_furo_muda_so_o_grupo_dele(g):  # noqa: F811
    [a] = fazer(g, lgm.TOPO, g.v1, g.p1, linhas=2, passos="80")
    [b] = fazer(g, lgm.BASE, g.p1)
    furo = next(p for q, p, _d in pa.furos_dos_grupos(g.e, g.p1.id) if q.id == grupo(g, a).id)
    [p] = refazer(g, tc.alongar_furos(g.e, [g.p1.id], perto={g.p1.id: [furo]}), grupo(g, a).id)
    assert p.oblongos and all(not q.oblongos for q in g.e.parafusos_metalicos if q.id != p.id)
    # a chapa de base só tem chumbadores, que têm furo próprio
    with pytest.raises(cm.ComandoRecusado, match="não tem furos"):
        tc.alongar_furos(g.e, [chapa(g, b, "CH").id])


def test_a_ligacao_refeita_guarda_o_furo(topo):
    g, x, c, _p = topo  # noqa: F811
    g.h.executar(tc.alongar_furos(g.e, [g.p1.id, c.id], tc.POR_MEDIDA, 0.0, 40.0))
    novo = copy.deepcopy(x)
    novo.parametros["espessura"] = 19.0
    g.h.executar(lgm.lancar(g.e, [novo]))
    p = grupo(g, next(k for k in g.e.ligacoes_metalicas if k.id == x.id))
    assert {i for i, *_r in p.oblongos} == {g.p1.id, chapa(g, x, "CH").id} and {o[1:] for o in p.oblongos} == {(40.0, False)}
    assert chapa(g, x, "CH").espessura == 19.0


def test_grava_e_le(topo):
    g, _x, _c, p = topo  # noqa: F811
    g.h.executar(tc.alongar_furos(g.e, [g.p1.id], tc.POR_MEDIDA, 90.0, 33.5))
    lido = de_dicionario(para_dicionario(g.projeto))
    assert next(q for q in lido.edificios[0].parafusos_metalicos if q.id == p.id).oblongos == [(g.p1.id, 33.5, True)]


def test_largura_alongada_nao_se_confunde_com_a_redonda():
    a, b = ps.FuroAlongado(21.0, 25.0, False), ps.FuroAlongado(21.0, 25.0, True)
    assert a != 21.0 and a != b and a == ps.FuroAlongado(21.0, 25.0, False) and len({a, b, 21.0}) == 3
    assert a / 2 == 10.5 and pickle.loads(pickle.dumps(a)) == a


# --- a fabricação ---------------------------------------------------------------------------------------------------------
def test_cnc_do_pilar(topo):
    """Na norma DSTV o oblongo começa no centro da primeira meia volta: 2 mm antes do centro do furo, e anda 4."""
    g, _x, _c, _p = topo  # noqa: F811
    _m, antes = do_pilar(g)
    redondos = da_alma(antes)
    xs = sorted({f.x for f in redondos})
    assert [b - a for a, b in zip(xs, xs[1:])] == [120.0, 80.0] and {f.y for f in redondos} == {73.0, 173.0}
    assert all(f.alongado == 0 for f in redondos)
    g.h.executar(tc.alongar_furos(g.e, [g.p1.id]))
    _m, ao_longo = do_pilar(g)
    assert [(f.face, f.x, f.y, f.d, f.alongado, f.angulo) for f in da_alma(ao_longo)] == [(f.face, f.x - 2, f.y, 21.0, 4.0, 0.0) for f in redondos]
    g.h.executar(tc.alongar_furos(g.e, [g.p1.id], tc.POR_MEDIDA, 90.0, 31.0))
    _m, atravessado = do_pilar(g)
    assert [(f.x, f.y, f.alongado, f.angulo) for f in da_alma(atravessado)] == [(f.x, f.y - 5, 10.0, 90.0) for f in redondos]
    assert not atravessado.avisos and "BO" in nc.escrever(atravessado.peca)


def test_a_marca_do_pilar_muda(topo, monkeypatch):
    """As marcas fixas guardam a assinatura da forma: ao longo, atravessado e redondo são três peças, e voltar atrás devolve a primeira."""
    g, *_ = topo  # noqa: F811
    assinar, feitas = nm.assinatura, []
    monkeypatch.setattr(nm, "assinatura", lambda forma: feitas.append(assinar(forma)) or feitas[-1])

    def todas():
        feitas.clear()
        fb.fabricacao(g.e, g.projeto.criterios)
        return tuple(sorted(feitas))
    formas = [todas()]
    for tipo, angulo in ((tc.POUCO_ALONGADO, 0.0), (tc.POUCO_ALONGADO, 90.0), (tc.REDONDO, 0.0)):
        g.h.executar(tc.alongar_furos(g.e, [g.p1.id], tipo, angulo))
        formas.append(todas())
    assert formas[0] == formas[3] and len(set(formas)) == 3


def test_chapa_de_ligacao_sai_com_o_oblongo(topo):
    """180 × 350 (310 + 20 + 20) menos seis furos de 21 × 19 com as duas meias voltas de 8 lados: 8 · 10,5² · sen 22,5° = 337,5 mm²."""
    g, _x, c, _p = topo  # noqa: F811
    antes = nm.assinatura(nm.da_chapa(cs.chapa_exata(g.e, c)))
    g.h.executar(tc.alongar_furos(g.e, [c.id], tc.POR_MEDIDA, 0.0, 40.0))
    exata = cs.chapa_exata(g.e, achar(g, c.id))
    assert exata.furos == () and [o[2:4] for o in exata.oblongos] == [(21.0, 40.0)] * 6
    assert Polygon(exata.contorno, exata.vazios).area == pytest.approx(180 * 350 - 6 * (8 * 10.5 ** 2 * math.sin(math.radians(22.5)) + 21 * 19), abs=1.0)
    assert nm.assinatura(nm.da_chapa(exata)) != antes
    assert pa.furos_da_chapa(g.e, achar(g, c.id)) == []


def test_o_3d_mostra_a_volta_do_furo(topo):
    """O contorno na alma do pilar: 25 na vertical, 21 na horizontal, no plano dela."""
    g, x, c, _p = topo  # noqa: F811
    g.h.executar(tc.alongar_furos(g.e, [g.p1.id]))
    voltas = [np.array(v) for v in pa.contornos_no_grupo(g.e, grupo(g, x), g.p1.id)]
    assert len(voltas) == 6 and all(np.ptp(v, axis=0) == pytest.approx([0, 0.021, 0.025], abs=1e-4) for v in voltas)
    from estructo.aplicacoes import metalica_cena as mc
    ø = ps.FuroAlongado(21.0, 25.0, False)
    anel = mc._anel_do_oblongo(ø, np.array([1.0, 0, 0]), np.array([0, 0, 1.0]))  # noqa: SLF001
    assert np.ptp(anel, axis=0) == pytest.approx([0, 21.0, 25.0], abs=0.1)
    # na chapa, redonda, a volta tem 21 nos dois sentidos
    assert np.ptp(np.array(pa.contornos_no_grupo(g.e, grupo(g, x), c.id)[0]), axis=0) == pytest.approx([0, 0.021, 0.021], abs=3e-4)


def test_folha_do_pilar_chama_o_oblongo(topo):
    g, *_ = topo  # noqa: F811
    from estructo.aplicacoes import metalica_desenho as md
    g.h.executar(tc.alongar_furos(g.e, [g.p1.id]))
    m, _x = do_pilar(g)
    docs, _avisos = md.documentos(g.e, (), md.Escolha(desenhos=frozenset({m.marca})))
    textos = [t for d in docs for t in textos_da_folha(d)]
    assert sum("6 obl. 21 × 25" in t for t in textos) == 1, textos
