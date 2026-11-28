"""PS.5d: o fundo da piscina detalhado como laje (pedido do Eng. Rodrigo, 28/11/2026 15h48): plantas positiva e
negativa no padrão da planta de lajes, com as marcas da piscina. Oráculos à mão sobre a piscina de teste
(fundo LF1 4,40 × 2,40 m, h = 0,25 m; cobrimento 4,5 cm na água e 5 cm no solo; ø16 c/17,5 nas duas malhas)."""
import math
import sys

import pytest

sys.path.insert(0, "tests")
from test_piscina_ps3_modelo import _edificio

from estructo.aplicacoes import piscina_desenho as pd
from estructo.aplicacoes import piscina_fundo_desenho as pf
from estructo.desenho import dxf_documento as dx
from estructo.desenho import ferro_desenho as fd
from estructo.desenho import relacao_ferros as rf
from estructo.piscinas import armacao as ar
from estructo.piscinas import processamento as pp


@pytest.fixture(scope="module")
def calc():
    e, pav, pis = _edificio()
    return pp.calcular(None, e, pav, pis)


def _ferros(doc):
    return [o.ferro for o in doc.objetos if o.ferro is not None]


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def test_duas_plantas_como_laje(calc):
    docs = pf.documentos(calc)
    assert [d.nome for d in docs] == ["PIS1 LF1 - Armadura positiva", "PIS1 LF1 - Armadura negativa"]
    for d in docs:
        assert d.tipo == "armadura_laje" and d.escala == 25            # piscina toda em 1:25 (28/11 17h11)
        assert fd.formato_dos_ferros(d) == fd.FORMATO_LAJE and d.aplicacao["tipo"] == "piscina"
        assert not any(o.tabela is not None for o in d.objetos)        # sem tabela no detalhe, como a laje
        t = _textos(d)
        assert {"LF1", "h=25", "(ESCALA 1:25)", f"PISCINA {d.nome}"} <= set(t)
        assert {"PA1.1 20/145", "PA1.2 20/145"} <= set(t)             # 1,20 m acima do fundo + 0,25 m da laje


def test_quantidades_e_comprimentos_a_mao(calc):
    """Paralelas a x: ⌊(2,40 − 2·0,05)/0,175⌋ + 1 = ⌊13,14⌋ + 1 = 14; paralelas a y: ⌊(4,40 − 0,10)/0,175⌋ + 1 =
    ⌊24,57⌋ + 1 = 25, em cada malha. C = dobra + reto + dobra = ⌈(0,25 − 0,045 − 0,05)·100⌉·2 + (4,40 − 0,10)·100 =
    16 + 430 + 16 = 462 (x) e 16 + 230 + 16 = 262 (y)."""
    for d in pf.documentos(calc):
        assert [(p.marca, p.bitola_mm, p.quantidade, p.comprimento_cm) for p in rf.posicoes(d)] == \
            [(1, 16.0, 14, 462), (2, 16.0, 25, 262)]


def test_faixa_e_dobras_rebatidas(calc):
    """A faixa vai de borda a borda menos o cobrimento do solo; positiva: U para cima (x) e para a esquerda (y);
    negativa ao contrário, como a planta de lajes."""
    pos_, neg_ = pf.documentos(calc)
    for doc, sg in ((pos_, 1.0), (neg_, -1.0)):
        fx, fy = sorted(_ferros(doc), key=lambda f: f.marca)
        (x0, y0), (x1, y1) = fx.faixa[0], fx.faixa[1]
        assert math.isclose(y0, -1.15) and math.isclose(y1, 1.15) and math.isclose(x0, x1)
        assert fx.faixa[2] == pytest.approx(0.175) and fx.faixa[3] == 14
        reta_y = fx.pontos[1][1]
        assert fx.pontos[0][1] - reta_y == pytest.approx(sg * 0.16)
        assert math.isclose(fx.pontos[1][0], -2.15) and math.isclose(fx.pontos[2][0], 2.15)
        assert (fy.faixa[0][0], fy.faixa[1][0]) == pytest.approx((-2.15, 2.15))
        assert fy.pontos[0][0] - fy.pontos[1][0] == pytest.approx(-sg * 0.16)


def test_soma_com_o_detalhe_da_piscina_igual_a_armacao(calc):
    """O fundo nas plantas e as paredes no detalhe: cada N da piscina aparece com a quantidade toda."""
    arm = ar.armar(calc)
    total: dict[int, int] = {}
    for d in [pd.documento(calc), *pf.documentos(calc)]:
        for p in rf.posicoes(d):
            total[p.marca] = total.get(p.marca, 0) + p.quantidade
    assert total == {int(p.nome[1:]): p.quantidade for p in arm.posicoes}
    assert all(not any(t.superficie == "LF1" for t in p.trechos) for p in arm.posicoes if p.parte == "parede")


def test_exporta_dxf(calc, tmp_path):
    for i, d in enumerate(pf.documentos(calc)):
        dx.exportar(d, tmp_path / f"f{i}.dxf")
        assert (tmp_path / f"f{i}.dxf").stat().st_size > 0


def test_escala_recusada(calc):
    with pytest.raises(ValueError):
        pf.documento(calc, "inferior", escala=33)


def test_detalhar_elementos_gera_as_plantas_do_fundo():
    from estructo.aplicacoes import detalhar as dtl
    from estructo.desenho import arvore_detalhes as ad
    from estructo.modelo import Obra, Projeto
    from estructo.modelo import comandos as cm
    e, pav, _pis = _edificio()
    p = Projeto(obra=Obra("X", autores=["A"]), edificios=[e])
    r = dtl.detalhar(p, e, tipos=("piscinas",))
    cm.aplicar(e, r.diferenca)
    fundo = [d for d in e.documentos if d.tipo == "armadura_laje"]
    assert sorted(d.nome for d in fundo) == ["PIS1 LF1 - Armadura negativa", "PIS1 LF1 - Armadura positiva"]
    assert all(d.pavimento_id == pav.id and ad.pasta_efetiva(d) == "lajes" for d in fundo)
    # «Refazer pelo cálculo» acha o detalhador da piscina
    dif = dtl.refazer_pelo_calculo(p, e, fundo[0].id)
    assert dif.alterados
