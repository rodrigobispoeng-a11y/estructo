"""MET.20l: a placa de base e os chumbadores no detalhe da sapata e do bloco (D-3552). Medidas contadas à mão; pilar HP 250 × 62,0 (d 246, bf 256)."""
import copy
import dataclasses

import pytest

from estructo.aplicacao import catalogo as cat
from estructo.aplicacoes import bloco_desenho as bd
from estructo.aplicacoes import blocos_do_modelo as bdm
from estructo.aplicacoes import detalhar
from estructo.aplicacoes import do_modelo as dm
from estructo.aplicacoes import pilar_de_aco_desenho as pda
from estructo.aplicacoes import sapata as sa
from estructo.aplicacoes import sapata_desenho as sd
from estructo.fundacoes.blocos import contrato as ct
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.blocos import para_contrato
from tests.test_macros_de_ligacao_met28 import fazer
from tests.test_macros_de_ligacao_met28 import galpao as galpao_

PLACA = dict(largura=400.0, comprimento=440.0, espessura=25.0, graute=50.0, borda=60.0, na_largura=2, no_comprimento=2, diametro='1"', embutimento=460.0)


def galpao():
    """Sapata no 1º pilar, blocos de 1, 2, 4 e 3 estacas nos seguintes."""
    g = galpao_()
    f = g.e.pavimentos[0]
    ids = [q.id for q in g.e.pilares]
    cm.aplicar(g.e, cat.criar_sapata(g.e, f.id, [ids[0]], b=200.0, l=240.0))
    f.sapatas[0].folga = 0.15
    for ident, n in zip(ids[1:], (1, 2, 4, 3)):
        cm.aplicar(g.e, cat.criar_bloco(g.e, f.id, [ident], estacas=n, diametro=40.0, espacamento=3.0, altura=80.0))
    return g


def com_placas(**mudar):
    g = galpao()
    for q, tipo in zip(g.e.pilares, (ps.COM_PLACA, ps.GANCHO, ps.QUIMICO, ps.COM_PLACA, ps.PARABOLT)):
        fazer(g, lgm.BASE, q, **{**PLACA, "chumbador": tipo, **mudar})
    return g


def _sapata(g):
    f = g.e.pavimentos[0]
    return dm.dados_da_sapata(g.e, f.id, f.sapatas[0], sa.dados_iniciais())


def _blocos(g):
    f = g.e.pavimentos[0]
    return [para_contrato(g.e, f.id, b) for b in f.blocos]


def desenhos(g) -> dict:
    d = {"sapata": sd.documento(sa.detalhar(_sapata(g)))}
    for b in _blocos(g):
        arm, documento = bdm._armar(b)
        d[f"bloco-{len(b.estacas)}"] = documento(dataclasses.replace(b, id=f"B{len(b.estacas)}"), arm)
    return d


@pytest.fixture(scope="module")
def g():
    return com_placas()


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def _linhas(doc):
    return [(o.nivel, *((x.tipo, [tuple(p) for p in x.pontos], getattr(x, "texto", "")) if (x := o.anotacao or o.primitiva) is not None else ())) for o in doc.objetos]


def test_medidas_da_placa_no_detalhe(g):
    """Chapa de 400 × 440 no centro do pilar; os furos a 60 mm da borda: ±140 e ±160. Ponta: 50 + 25 + 9,5 + 3 × 25,4 + 10 = 170,7, para cima de 10 em 10."""
    d = _sapata(g)
    [p] = d.placas[g.e.pilares[0].nome]
    assert sorted({round(abs(v), 4) for q in p.contorno for v in q}) == [0.2, 0.22]
    assert sorted({round(abs(v), 4) for q in p.chumbadores for v in q}) == [0.14, 0.16]
    assert (p.espessura, p.graute, p.embutimento, p.ponta, p.bitola) == (25.0, 50.0, 460.0, 180.0, '1"') and p.medidas == pytest.approx((440.0, 400.0))
    assert pda.textos_da_placa(p) == ["PLACA 440 × 400 × 25 mm", '4 CHUMB. ø1", EMBUT. 460 mm']


def test_ida_e_volta_no_documento(g):
    d = _sapata(g)
    assert d.placas and sa.de_dict(sa.para_dict(d)) == d
    for b in _blocos(g):
        assert b.pilares[0].placas and ct.bloco_de_dict(ct.bloco_para_dict(b)) == b


class _Folha:
    mm = 0.05

    def __init__(self):
        self.linhas, self.textos = [], []

    def prim(self, _nivel, tipo, pontos, fechada=False, raio=0.0):
        self.linhas.append((tipo, [tuple(p) for p in pontos]))

    def texto(self, _nivel, texto, onde, alinhar="centro"):
        self.textos.append((texto, onde))


@pytest.mark.parametrize("k, fundo", [(0, -0.46), (1, -0.46), (2, -0.46), (4, -0.46)])
def test_corte_do_chumbador_a_mao(g, k, fundo):
    """O graute de 0 a 5 cm, a placa até 7,5, a ponta do chumbador a 18 e o fundo a 46 cm do topo do concreto. No J a barra dobra para dentro."""
    placas = _sapata(g).placas[g.e.pilares[0].nome] if k == 0 else next(b for b in _blocos(g) if b.pilares[0].id == g.e.pilares[k].id).pilares[0].placas_no_bloco()
    f = _Folha()
    pda.placas_no_corte(f, 1, placas, "x", 0.0)
    zs = [z for _t, pts in f.linhas for _u, z in pts]
    assert min(zs) == pytest.approx(fundo) and max(zs) == pytest.approx(0.18) and pda.pe_do_perfil(placas, 0.0) == pytest.approx(0.075)
    us = [u for _t, pts in f.linhas for u, _z in pts]
    centro = sum(q[0] for q in placas[0].contorno) / 4
    assert max(us) - centro == pytest.approx(centro - min(us)) and max(us) - min(us) == pytest.approx(max(abs(a[0] - b[0]) for a in placas[0].contorno for b in placas[0].contorno))


def test_os_detalhes_mostram_a_placa(g):
    sem = desenhos(galpao())
    for nome, doc in desenhos(g).items():
        t = _textos(doc)
        assert t.count("PLACA 440 × 400 × 25 mm") == 1 and t.count('4 CHUMB. ø1", EMBUT. 460 mm') == 1, nome
        nivel = sd.N_PILAR if nome == "sapata" else bd.N_PILAR
        circulos = [o for o in doc.objetos if o.nivel == nivel and o.primitiva is not None and o.primitiva.tipo == "Círculo"]
        assert len(circulos) == 4 and {round(o.primitiva.raio, 5) for o in circulos} == {0.0127}
        assert not [x for x in [*t, *_textos(sem[nome])] if "rranque" in x.lower()] and not [x for x in _textos(sem[nome]) if "PLACA" in x or "CHUMB" in x]


def test_topo_fora_do_nivel_nao_leva_a_placa(g):
    e = copy.deepcopy(g.e)
    f = e.pavimentos[0]
    f.sapatas[0].desnivel_topo = f.blocos[0].desnivel_topo = 0.30
    assert not dm.dados_da_sapata(e, f.id, f.sapatas[0], sa.dados_iniciais()).placas and not para_contrato(e, f.id, f.blocos[0]).pilares[0].placas


def test_pilar_de_concreto_nao_muda(g):
    """Os mesmos detalhes, com o pilar tratado como de concreto: nem a placa do 3D muda uma linha."""
    d = _sapata(g)
    puro = dataclasses.replace(d, perfis={})
    assert _linhas(sd.documento(sa.detalhar(puro))) == _linhas(sd.documento(sa.detalhar(dataclasses.replace(puro, placas={}))))
    for b in _blocos(g):
        um = dataclasses.replace(b, pilares=tuple(dataclasses.replace(q, perfis=()) for q in b.pilares))
        zero = dataclasses.replace(b, pilares=tuple(dataclasses.replace(q, perfis=(), placas=()) for q in b.pilares))
        (a, documento), (c, _d) = bdm._armar(um), bdm._armar(zero)
        assert _linhas(documento(um, a)) == _linhas(documento(zero, c))


def test_so_agrupa_com_a_mesma_placa():
    """Duas sapatas iguais sob pilares iguais saem num detalhe só; com a placa de uma diferente, não."""
    g = galpao_()
    f = g.e.pavimentos[0]
    for q in g.e.pilares[:2]:
        cm.aplicar(g.e, cat.criar_sapata(g.e, f.id, [q.id], b=200.0, l=240.0))
        fazer(g, lgm.BASE, q, **PLACA)
    lidas = lambda: [detalhar.assinatura_sapata(dm.dados_da_sapata(g.e, f.id, s, sa.dados_iniciais())) for s in f.sapatas]  # noqa: E731
    a, b = lidas()
    assert a == b
    x = copy.deepcopy(g.e.ligacoes_metalicas[0])
    x.parametros["embutimento"] = 400.0
    g.h.executar(lgm.lancar(g.e, [x]))
    a, b = lidas()
    assert a != b
