"""MET.28c: a viga que vai até a chapa na alma do pilar U, a viga de pavimento inclinada e a barra de treliça cortada (limites da D-3204).

As medidas esperadas são contas de geometria feitas à mão com as seções do catálogo Gerdau, em mm: U 10" × 29,76 (d 254, bf 69,6, tw 9,63),
W 310 × 38,7 (d 310, bf 165, tf 9,7), W 200 × 15,0 (d 200, bf 100, tf 5,2) e HP 250 × 62,0 (tw 10,5). No pilar girado 90° ou não, a viga
chega na direção da largura do U, cuja seção tem a largura centrada no eixo do pilar: a alma vai de 34,8 a 34,8 − 9,63 = 25,17 mm.
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_macros_de_ligacao_met28 import caixa, chapa, fazer, galpao

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import poligonos as pg
from estructo.geometria.pecas_de_aco import prismas
from estructo.geometria.solidos_metalicos import das_vigas
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import perfis_metalicos as pf

ALMA = 34.8 - 9.63                 # mm, do eixo do pilar à face de dentro da alma do U


@pytest.fixture
def g():
    return galpao()


@pytest.fixture
def sem_tipicas(monkeypatch):
    """Só o corte: sem a ligação típica que os critérios passaram a pôr na viga inclinada e no pilar U (MET.28d)."""
    from estructo.aco import ligacoes_tipicas as lt
    monkeypatch.setattr(lt, "montar", lambda edificio, *_a: lt.Tipicas(edificio))


def pilar_u(g, angulo: float):
    """O P3, em que a V1 acaba, vira um U: em 180° ele abre para a viga; em 0°, dá as costas."""
    for lance in g.p3.lances:
        lance.perfil = 'U 10" × 29,76'
    g.p3.angulo = angulo


def inclinar(g, viga, queda: float):
    viga.dfs_fim = viga.dfs + queda


def volume(faces) -> float:
    """Do poliedro, por tetraedros a partir da origem."""
    return abs(sum(float(np.dot(f[0], np.cross(a, b))) for f in faces for a, b in zip(f[1:], f[2:]))) / 6.0


# --- a viga na alma do pilar U ------------------------------------------------------------------------------------------
def test_a_viga_vai_ate_a_chapa_na_alma_do_u(g, sem_tipicas):
    pilar_u(g, math.pi)
    assert caixa(g, g.v1)[3] == pytest.approx(12.0)                                 # o eixo lançado acaba no centro do pilar
    [x] = fazer(g, lgm.TOPO, g.v1, g.p3)
    c = chapa(g, x, "CH")
    face = 12.0 + (ALMA - c.espessura) / 1000                                       # a chapa encosta na alma; a viga, na chapa
    assert caixa(g, g.v1)[3] == pytest.approx(face, abs=2e-4)
    assert max(q.caixa[1][0] for q in prismas(g.e, {g.v1.id})) == pytest.approx(face, abs=2e-4)
    f = fb.fabricacao(g.e)
    assert not any("não se encostam" in a for a in f.avisos)
    # da chapa de topo típica (16 mm) na alma do HP do meio, a 5,25 mm do eixo, à chapa da macro
    [peca] = [p for m in f.marcas for p in m.pecas if f.conjuntos.get(m.marca) and p.nome == "V1"]
    a, b = peca.geometria.do_perfil
    assert b - a == pytest.approx(1000 * (face - 6.0) - 5.25 - 16.0, abs=0.2)


def test_pelas_costas_do_u_nao_sobra_um_toco_dentro_dele(g):
    """A viga acaba no eixo do pilar, dentro da caixa do U: depois da alma sobravam 25 mm de perfil."""
    pilar_u(g, 0.0)
    assert caixa(g, g.v1)[3] == pytest.approx(12.0 - 0.0348, abs=2e-4)
    assert not any("trecho curto" in a for a in fb.fabricacao(g.e).avisos)
    [x] = fazer(g, lgm.TOPO, g.v1, g.p3)                                            # os parafusos ficam na parte reta da alma, de 254 − 2 (tf + r)
    assert caixa(g, g.v1)[3] == pytest.approx(12.0 - 0.0348 - chapa(g, x, "CH").espessura / 1000, abs=2e-4)


# --- a viga inclinada ---------------------------------------------------------------------------------------------------
def test_viga_inclinada_fabricada_com_as_pontas_a_prumo(g, sem_tipicas):
    """V2 desce 1,2 m em 12: tan θ = 0,1. Entre as almas, 6000 − 10,5 mm em planta; no eixo, vezes 1,004988; o perfil cortado a prumo passa
    do eixo h/2 · tan θ = 15,5 mm em cada ponta."""
    inclinar(g, g.v2, 1.2)
    f = fb.fabricacao(g.e)
    pecas = [p for m in f.vigas for p in m.pecas if p.elemento_id == g.v2.id]
    assert len(pecas) == 2 and len({p.forma for p in pecas}) == 1
    comprimento = 5989.5 * math.sqrt(1.01) + 2 * 15.5
    for p in pecas:
        assert p.comprimento == pytest.approx(comprimento, abs=0.1)
        assert p.peso == pytest.approx(38.7 * comprimento / 1000, abs=0.02)
        # as pontas no prumo: cada face tem o mesmo x; o volume é a área da seção pelo comprimento no eixo
        faces = [np.array([p.ponto(*q) for q in face]) for face in cs.faces_do_perfil(p)]
        xs = np.vstack(faces)[:, 0]
        assert xs.max() - xs.min() == pytest.approx(5989.5, abs=0.1)
        area = 1e6 * pg.area(pf.contorno(pf.perfil(p.perfil)))
        assert volume(cs.faces_do_perfil(p)) == pytest.approx(area * 5989.5 * math.sqrt(1.01), rel=1e-4)
    assert any("sem lugar para a ligação típica" in a and "V2" in a for a in f.avisos)


def test_a_mesma_viga_virada_tem_a_mesma_marca_e_a_que_sobe_outra(g, sem_tipicas):
    inclinar(g, g.v1, 1.2)
    g.v2.pontos = [(12.0, 5.0), (6.0, 5.0), (0.0, 5.0)]                              # desce para o outro lado: a mesma peça, girada
    inclinar(g, g.v2, 1.2)
    g.mez.vigas.remove(g.v3)
    formas = {p.forma for m in fb.fabricacao(g.e).vigas for p in m.pecas if p.elemento_id in (g.v1.id, g.v2.id)}
    assert len(formas) == 1
    c = next(p for m in fb.fabricacao(g.e).vigas for p in m.pecas if p.elemento_id == g.v1.id)
    from dataclasses import replace
    um_lado = replace(c, pontas=(c.pontas[0], ()))
    assert um_lado.forma != c.forma and um_lado._virado(1).forma == um_lado.forma


@pytest.mark.parametrize("tipo, recuo", [(lgm.TOPO, 16.0), (lgm.SIMPLES, (256.0 - 10.5) / 2 + 10.0), (lgm.VIGA_SOLDADA, 0.0)])
def test_viga_inclinada_ligada_ao_pilar(g, tipo, recuo):
    """O corte é a prumo, a `recuo` da alma do HP (na chapa simples, 10 mm fora das mesas dele)."""
    inclinar(g, g.v2, 1.2)
    [x] = fazer(g, tipo, g.v2, g.e.pilares[3])
    assert caixa(g, g.v2)[0] == pytest.approx((5.25 + recuo) / 1000, abs=2e-4)
    if tipo != lgm.VIGA_SOLDADA:
        c = chapa(g, x, "CH")
        n = c.u if tipo == lgm.SIMPLES else c.normal
        assert abs(n[0]) == pytest.approx(1.0) and abs(n[2]) < 1e-9                  # a chapa fica no esquadro do pilar
        assert not any("não se encostam" in a for a in fb.fabricacao(g.e).avisos)


def test_as_duas_pontas_da_viga_inclinada_na_mesma_alma_dividem_os_parafusos(g):
    """No P5 a V2 chega dos dois lados da alma de 10,5 mm. Entre as faces de fora das chapas de 16 mm o eixo desce 42,5 · 0,1 = 4,25 mm: a
    segunda chapa sobe esse tanto e os seis parafusos são os mesmos."""
    inclinar(g, g.v2, 1.2)
    [x] = fazer(g, lgm.TOPO, g.v2, g.e.pilares[4])
    chapas = [c for c in g.e.chapas_metalicas if c.id in x.criadas.values()]
    grupos = [q for q in g.e.parafusos_metalicos if q.id in x.criadas.values()]
    assert len(chapas) == 2 and len(grupos) == 1
    assert not any("cortando a borda" in a or "não se encostam" in a for a in fb.fabricacao(g.e).avisos)


def test_emenda_da_viga_inclinada_e_no_esquadro_do_perfil(g, sem_tipicas):
    """As talas pedem as pontas paralelas: o corte é perpendicular ao eixo. A folga de 10 mm no eixo dá 10 · cos θ em planta; a mesa de cima
    adianta h/2 · sen θ e a de baixo atrasa o mesmo."""
    inclinar(g, g.v2, 1.2)
    fazer(g, lgm.TALAS, g.v2)
    a, b = sorted(das_vigas(g.e, {g.v2.id})[g.v2.id], key=lambda s: s.caixa[0])[:2]
    d = np.array([1.0, 0.0, -0.1]) / math.sqrt(1.01)
    sa, sb = np.array(a.vertices) @ d, np.array(b.vertices) @ d
    assert sb[np.array(b.vertices)[:, 0] < 4.0].min() - sa.max() == pytest.approx(0.010, abs=2e-4)
    na_ponta = np.array(a.vertices)[sa > sa.max() - 1e-4]
    assert np.ptp(na_ponta[:, 0]) == pytest.approx(0.310 * 0.1 / math.sqrt(1.01), abs=2e-4)
    pecas = [p for m in fb.fabricacao(g.e).vigas for p in m.pecas if p.elemento_id == g.v2.id]
    assert sorted(sum(bool(n) for n in p.pontas) for p in pecas) == [1, 1, 2]


def test_viga_inclinada_apoiada_em_viga(g):
    """V3 desce 0,5 m em 5 e chega à alma da V1 no mesmo topo: recorta em cima e a peça sai 12,9 mm depois do eixo (tw/2 + 10)."""
    inclinar(g, g.v3, 0.5)
    fazer(g, lgm.SIMPLES, g.v3, g.v1)
    assert caixa(g, g.v3)[1] == pytest.approx((5.8 / 2 + 10.0) / 1000, abs=1e-4)
    [p] = [p for m in fb.fabricacao(g.e).vigas for p in m.pecas if p.elemento_id == g.v3.id]
    [r] = p.recortes
    assert r[3] == pytest.approx(100.0) and r[0] == pytest.approx(p.s0) and len(p.furos) == 2
    # a peça inteira fica do lado de cá do corte, e em cima não sobra lasca da mesa junto dele
    pontos = np.array([p.ponto(*q) for face in cs.faces_do_perfil(p) for q in face])
    assert pontos[:, 1].min() == pytest.approx(12.9, abs=0.1)
    locais = np.vstack(cs.faces_do_perfil(p))
    assert locais[locais[:, 0] < r[1] - 10.0 - 1.0][:, 2].max() <= r[2] + 0.1


def test_viga_no_apoio_inclinado_recorta_pela_altura_dele_ali(g):
    """V2 desce 1,2 m em 12; a V3 chega a x = 3, onde o topo dela está 0,30 m abaixo do nível, e tem o topo no mesmo ponto. A mesa da V2 tem
    9,7/cos θ = 9,75 mm a prumo e desce mais 0,1 · 50 = 5 mm na largura da V3: com a folga de 10 mm, 24,75 → 25 mm, de 5 em 5."""
    inclinar(g, g.v2, 1.2)
    g.v3.dfs = g.v3.dfs + 0.30
    [x] = fazer(g, lgm.SIMPLES, g.v3, g.v2)
    [r] = gl.gerar(g.e, x).recortes
    folga = gl.FOLGA_DO_RECORTE
    assert 1000 * (r[4] - r[3]) == pytest.approx(5.0 * math.ceil((9.7 * math.sqrt(1.01) + 5.0 + folga) / 5.0))


def test_viga_quebrada_continua_recusada(g):
    g.v2.pontos = [(0.0, 5.0), (6.0, 5.5), (12.0, 5.0)]
    inclinar(g, g.v2, 1.2)
    with pytest.raises(cm.ComandoRecusado, match="eixo quebrado"):
        fazer(g, lgm.EMENDA_TOPO, g.v2)
    assert any("eixo quebrado" in a and "V2" in a for a in fb.fabricacao(g.e).avisos)


def test_repeticao_com_outra_inclinacao(g, sem_tipicas):
    """O mezanino repetido, com a V2 inclinada só numa das repetições: 2 barras inclinadas e 2 horizontais, nos dois sentidos da exceção."""
    from estructo.modelo import pavimento_tipo as pt
    g.mez.repeticoes = 2
    for do_tipo, da_segunda in ((None, 1.2), (1.2, None)):
        g.v2.dfs_fim = do_tipo
        g.v2.excecoes = {pt.chave(g.mez.id, 2): {"dfs_fim": da_segunda}}
        pecas = [p for m in fb.fabricacao(g.e).vigas for p in m.pecas if p.elemento_id == g.v2.id]
        assert sorted(any(p.pontas) for p in pecas) == [False, False, True, True]
        alturas = sorted((float(q.caixa[0][2]), float(q.caixa[1][2])) for q in prismas(g.e, {g.v2.id}))
        assert np.array(alturas) == pytest.approx(np.array(sorted((s.caixa[2], s.caixa[5]) for s in das_vigas(g.e, {g.v2.id})[g.v2.id])), abs=2e-3)


def test_vigas_u_inclinadas_espelhadas_tem_marcas_diferentes(g, sem_tipicas):
    """Uma sobe e a outra desce, com a alma do mesmo lado: por giro não coincidem, só por espelho. A lançada ao contrário é a mesma peça."""
    def formas():
        return [{p.forma for m in fb.fabricacao(g.e).vigas for p in m.pecas if p.elemento_id == v.id and any(p.pontas)} for v in (g.v1, g.v2)]
    g.mez.vigas.remove(g.v3)
    for v, queda in ((g.v1, 1.2), (g.v2, -1.2)):
        v.perfil = 'U 10" × 29,76'
        inclinar(g, v, queda)
    a, b = formas()
    assert a and b and not a & b
    g.v2.pontos, g.v2.dfs_fim = g.v2.pontos[::-1], g.v2.dfs + 1.2
    a, b = formas()
    assert a == b


def test_viga_que_entra_num_nucleo_de_concreto_nao_perde_o_trecho_de_dentro():
    """Só o toco dentro do perfil de aço sai: num U de concreto de 3 m com parede de 0,20, a barra segue da parede até o fim do eixo."""
    from estructo.geometria import solidos_metalicos as sm
    u = [(0.0, -1.5), (3.0, -1.5), (3.0, -1.3), (0.2, -1.3), (0.2, 1.3), (3.0, 1.3), (3.0, 1.5), (0.0, 1.5)]
    from types import SimpleNamespace
    v = SimpleNamespace(pontos=[(-5.0, 0.0), (1.5, 0.0)], dfs=0.0, dfs_fim=None, h=0.31)
    for perfil in ({}, {"perfil": "U"}):
        p = SimpleNamespace(contorno=u, caixa=(0.0, -1.5, -5.0, 3.0, 1.5, 5.0), z0=-5.0, z1=5.0, **perfil)
        [(_alma, secao, _n)] = sm._pilares_no_caminho(v, 0.0, [p])
        assert bool(secao) is bool(perfil)


# --- a barra de treliça cortada -----------------------------------------------------------------------------------------
@pytest.fixture
def tesoura(g):
    macro = cj.ConjuntoMetalico("TS1", cj.TESOURA, [(0.0, 9.0, 6.0), (12.0, 9.0, 6.0)], parametros={"alma": "De pé"})
    g.h.executar(cj.lancar(g.e, macro))
    [t] = fb.fabricacao(g.e).trelicas
    g.barras = dict(t.peca.barras)
    g.antes = t.peca
    return g


def cortar(g):
    """Uma chapa de nó no banzo de baixo, com a diagonal que chega nele. Devolve (diagonal, a ligação)."""
    por_id = {b.id: b for b in g.e.barras_metalicas}
    banzo = next(b for b in g.barras.values() if b.funcao == "Banzo inferior")
    for d in (b for b in g.barras.values() if b.funcao == "Diagonal"):
        try:
            [x] = fazer(g, lgm.NO, por_id[banzo.id], por_id[d.id])
            return d, x
        except cm.ComandoRecusado:
            continue
    raise AssertionError("nenhuma diagonal chega ao banzo")


def test_o_peso_da_trelica_desconta_o_pedaco_cortado(tesoura):
    g = tesoura
    d, x = cortar(g)
    [m] = [m for m in fb.fabricacao(g.e).trelicas]
    t = m.peca
    [c] = [c for c in x.cortes if c[0] == d.id]
    eixo = np.subtract(d.fim, d.inicio) / d.comprimento
    ao_corte = float(np.subtract(c[1], d.inicio) @ eixo)
    fica = max(ao_corte, d.comprimento - ao_corte)                                  # o lado que não vai para o nó
    assert 0.02 < d.comprimento - fica < 0.6
    # encostada na chapa, a barra anda 23 mm para o lado inteira, sem entortar (MET.29h): a ponta dela é a do corte da macro, medida no eixo
    def pontas(x):
        [p] = x.cortadas[d.id]
        return sorted(float((np.array(p.ponto(s, 0.0, 0.0)) / 1000 - d.inicio) @ eixo) for s in (p.s0, p.s1))
    k = 0 if ao_corte < d.comprimento / 2 else 1
    assert pontas(t)[k] == pytest.approx(ao_corte, abs=1e-6)
    # a outra ponta segue cortada na face do banzo, como antes da macro (MET.22b)
    assert pontas(t)[1 - k] == pytest.approx(pontas(g.antes)[1 - k], abs=1e-6)
    assert t.comprimento_da(d) == pytest.approx(pontas(t)[1] - pontas(t)[0], abs=1e-6) and t.comprimento_da(d) < fica
    das_chapas = sum(q.chapa.peso for q in t.chapas)
    massa = pf.perfil(d.perfil).massa
    assert t.peso == pytest.approx(g.antes.peso - massa * (g.antes.comprimento_da(d) - t.comprimento_da(d)) + das_chapas, abs=0.005)
    assert t.forma != g.antes.forma


def test_a_trelica_cortada_no_desenho_no_3d_e_nas_listas(tesoura):
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.aplicacoes import pecas_e_conjuntos as pc
    from estructo.aplicacoes.metalica_cena import _da_trelica
    g = tesoura
    d, _x = cortar(g)
    f = fb.fabricacao(g.e)
    t = f.trelicas[0].peca
    corte = f"{1000 * t.comprimento_da(d):.0f}"
    folha = next(x for x in md.documentos(g.e)[0] if x.nome == f.trelicas[0].marca)
    textos = [o.anotacao.texto for o in folha.objetos if o.anotacao is not None]
    assert corte in [s.replace(".", "") for s in textos] and "CORTE (mm)" in textos and not any(s.startswith("* de eixo a eixo") for s in textos)
    assert all(f.chapas[c.chapa] in textos for c in t.chapas) and t.chapas
    [corpo] = [c for (_k, b), c in zip(t.barras, _da_trelica("TS1", t).corpos) if b.id == d.id]
    v = np.vstack(corpo.faces)
    eixo = np.subtract(d.fim, d.inicio) / d.comprimento
    assert np.ptp(v @ eixo) == pytest.approx(1000 * t.comprimento_da(d), abs=0.5)
    item = next(i for i in pc.quadro(g.e, f=f).grupos[pc.CONJUNTOS] if i.marca == f.trelicas[0].marca)
    assert sum(p.quantidade * p.peso for p in item.partes) == pytest.approx(t.peso, abs=0.01)


def test_a_trelica_sem_ligacao_no_modelo_sai_cortada_na_face_dos_banzos(tesoura):
    """MET.22b: sem ligação lançada, só as barras da alma encurtam; os banzos ficam inteiros."""
    t = tesoura.antes
    assert set(t.cortadas) == {b.id for b in tesoura.barras.values()} and not t.chapas
    for b in tesoura.barras.values():
        assert t.comprimento_da(b) == pytest.approx(b.comprimento, abs=1e-6) if b.funcao.startswith("Banzo") else t.comprimento_da(b) < b.comprimento - 0.01
    assert t.peso == pytest.approx(sum(pf.perfil(b.perfil).massa * t.comprimento_da(b) for b in tesoura.barras.values()))


# --- as pranchas --------------------------------------------------------------------------------------------------------
def test_a_viga_inclinada_sai_na_planta_do_pavimento_dela(g):
    from estructo.aplicacoes import metalica_desenho as md
    antes = [(n.nome, n.z) for n in md.montar(g.e).niveis]
    inclinar(g, g.v2, 1.2)
    niveis = md.montar(g.e).niveis
    assert [(n.nome, n.z) for n in niveis] == antes
    assert sum(v.elemento_id == g.v2.id for v in niveis[0].vigas) == 2


def test_o_pilar_com_chapa_da_macro_continua_com_a_base_dos_criterios(g):
    """A chapa simples soldada no P4 faz dele um conjunto do modelo: os 4 chumbadores e o grout da base típica ficam."""
    from estructo.aplicacoes import metalica_desenho as md
    antes = md.montar(g.e)
    chumbadores, bases = len(antes.o.cena.chumbadores), len(antes.bases)
    fazer(g, lgm.SIMPLES, g.v2, g.e.pilares[3])
    depois = md.montar(g.e)
    assert len(depois.o.cena.chumbadores) == chumbadores == 4 * 6
    assert len(depois.o.cena.grouts) == len(antes.o.cena.grouts) == 6 and len(depois.bases) == bases
