"""PS.5b: documento de desenho da armação da piscina (cortes A-A e B-B, croquis, tabela de ferros, resumo e notas)."""
import math
import sys

import pytest

sys.path.insert(0, "tests")
from test_piscina_ps3_modelo import _edificio

from estructo.aplicacoes import piscina_desenho as pd
from estructo.desenho import documento as dd
from estructo.desenho import dxf_documento as dx
from estructo.desenho import relacao_ferros as rf
from estructo.piscinas import armacao as ar
from estructo.piscinas import processamento as pp


@pytest.fixture(scope="module")
def calc():
    e, pav, pis = _edificio()
    return pp.calcular(None, e, pav, pis)


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def test_tabela_igual_a_armacao(calc):
    """A tabela do detalhe da piscina: as posições das paredes (o fundo é detalhado como laje, PS.5d)."""
    arm = ar.armar(calc)
    doc = pd.documento(calc)
    linhas = rf.posicoes(doc)
    assert [(p.marca, p.bitola_mm, p.quantidade, p.comprimento_cm) for p in linhas] == \
        [(int(q.nome[1:]), q.diametro, q.quantidade, q.comprimento) for q in arm.posicoes if q.parte == "parede"]
    assert sum(1 for o in doc.objetos if o.tabela is not None) == 2         # tabela de ferros e resumo


def test_titulos_cortes_e_notas(calc):
    t = _textos(pd.documento(calc))
    assert {"PISCINA PIS1", "(ESCALA 1:25)", "CORTE A-A", "CORTE B-B", "NOTAS:"} <= set(t)
    assert any("D-830" in x for x in t)


def test_barras_cortadas_do_fundo_a_mao(calc):
    """No corte A-A (ao longo de x, laje de 4,40 m), as barras do fundo paralelas a y aparecem em pontos: inferior e
    superior, ⌊(4,40 − 2·0,05)/s⌋ + 1 cada; nas paredes cortadas (PA1.2 e PA1.4, 2 faces cada), as horizontais em
    ⌊(1,20 − 0,045)/s⌋ + 1 pontos por face."""
    arm = ar.armar(calc)
    f = pd.sd._Folha(25)
    objs = pd._corte(f, calc, arm, "x")
    circulos = [o for o in objs if o.primitiva is not None and o.primitiva.tipo == "Círculo"]

    def s_de(sup, d, rot):
        pos = arm.posicao(sup, d, rot)
        tr = next(x for x in pos.trechos if (x.superficie, x.direcao, x.rotulo) == (sup, d, rot))
        return float(tr.barra.split("c/")[1]) / 100

    esperado = sum(math.floor(4.30 / s_de("LF1", "b", r) + 1e-6) + 1 for r in ("inferior", "superior"))
    esperado += sum(math.floor(1.155 / s_de(p, "a", r) + 1e-6) + 1 for p in ("PA1.2", "PA1.4")
                    for r in ("interna", "externa"))
    assert len(circulos) == esperado


def test_exporta_dxf_e_refaz(calc, tmp_path):
    doc = pd.documento(calc)
    dx.exportar(doc, tmp_path / "pis1.dxf")
    assert (tmp_path / "pis1.dxf").stat().st_size > 0
    dif = pd.refazer(doc, calc, escala=50)
    assert dif.criados and len(dif.apagados) == len(doc.objetos)
    assert isinstance(doc, dd.DocumentoDesenho) and doc.aplicacao["tipo"] == "piscina"


def test_escala_recusada(calc):
    with pytest.raises(ValueError):
        pd.documento(calc, escala=33)


def test_detalhar_elementos_gera_a_piscina():
    """O «Detalhar elementos» (tipo «piscinas») põe o documento da piscina no projeto, um por piscina, no pavimento."""
    from estructo.aplicacoes import detalhar as dtl
    from estructo.modelo import Obra, Projeto
    from estructo.modelo import comandos as cm
    e, pav, _pis = _edificio()
    p = Projeto(obra=Obra("X", autores=["A"]), edificios=[e])
    r = dtl.detalhar(p, e, tipos=("piscinas",))
    cm.aplicar(e, r.diferenca)
    docs = [d for d in e.documentos if d.tipo == "armadura_piscina"]
    assert len(docs) == 1 and docs[0].pavimento_id == pav.id and docs[0].nome == "PIS1"
    from estructo.desenho import arvore_detalhes as ad
    assert ad.pasta_efetiva(docs[0]) == "contencoes"


def test_croquis_fora_da_secao_alinhados_com_a_barra(calc):
    """Igual ao muro de arrimo (pedido de 28/11/2026 15h56): o croqui da vertical da parede fica fora da seção, à
    esquerda da parede da esquerda, com a perna deitada na cota da barra no corte (fundo + c_solo + as duas camadas da
    malha inferior + ø/2); o das horizontais fica embaixo do corte, com o reto começando no canto externo + c_solo."""
    arm = ar.armar(calc)
    doc = pd.documento(calc)
    ferros = {o.ferro.marca: o.ferro for o in doc.objetos if o.ferro is not None}
    x_min_secao = -2.2                       # o A-A fica na origem do modelo: o fundo vai de x = −2,20 a 2,20
    n4 = arm.posicao("PA1.1", "b", "interna")
    f4 = ferros[int(n4.nome[1:])]
    assert max(x for x, _ in f4.pontos) < x_min_secao                        # fora da seção, à esquerda
    # cota da perna deitada no A-A (o primeiro corte, na origem): −0,25 + 0,05 + 2·0,016 + 0,005
    assert min(y for _, y in f4.pontos) == pytest.approx(-0.25 + 0.05 + 0.032 + 0.005)
    n3 = arm.posicao("PA1.1", "a", "interna")
    f3 = ferros[int(n3.nome[1:])]
    assert min(x for x, _ in f3.pontos) == pytest.approx(-2.1 - 0.1 + 0.05)  # canto externo + c_solo
    assert max(y for _, y in f3.pontos) < -0.25                               # embaixo do corte
