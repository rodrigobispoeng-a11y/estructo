"""Editor do ferro longitudinal do pilar (pedido do Eng. Rodrigo, 22/11/2026): escala vertical reduzida, os pisos de
baixo e de cima em cinza médio e a cota de quanto a ponta passa de cada piso. Oráculos à mão em cada teste."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_editor_secao_pilar import _doc, _n1  # noqa: E402

from estructo_ui.janelas.forma_ferro import pisos_do_ferro  # noqa: E402


def test_pisos_mais_perto_de_cada_ponta():
    """Pisos 0, 3, 6, 9 m. Barra de −0,6 a 3,5 m: o de baixo é o 0 (mais perto de −0,6) e o de cima, acima dele, o 3.
    Barra de 2,95 a 6,5 m: 3 e 6. Barra só abaixo do último piso: um piso só."""
    niv = [(0.0, "FUND"), (3.0, "TERREO"), (6.0, "1PAV"), (9.0, "COB")]
    assert pisos_do_ferro([(0, -0.6), (0, 3.5)], niv) == [(0.0, "FUND"), (3.0, "TERREO")]
    assert pisos_do_ferro([(0, 2.95), (0, 6.5)], niv) == [(3.0, "TERREO"), (6.0, "1PAV")]
    assert pisos_do_ferro([(0, 8.9), (0, 9.4)], niv) == [(9.0, "COB")]


def test_janela_do_n1_com_pisos_e_passagem(qtbot):
    """P9 de um lance (FUND 0, TERREO 3,0 m): o N1 vai de −0,60 (arranque) a 3,00 m. Passa 60 cm abaixo do piso de baixo
    e nada acima. Esticando o trecho vertical em 50 cm, a ponta passa 50 cm acima do TERREO (a medida é pela face e a
    ponta é o eixo: 3,5 m a menos de 1 mm)."""
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo_ui.janelas.forma_ferro import JanelaFormaFerro
    doc = _doc()
    o = _n1(doc)[0]
    ed = JanelaDocumentoProjeto(doc)
    qtbot.addWidget(ed)
    niveis = ed.niveis_do_ferro(o.ferro)
    assert niveis == [(0.0, "FUND"), (3.0, "TERREO")]
    estribo = next(x for x in doc.objetos if x.ferro is not None and x.ferro.uso == "estribo")
    assert ed.niveis_do_ferro(estribo.ferro) is None
    j = JanelaFormaFerro(o.ferro, niveis=niveis)
    qtbot.addWidget(j)
    j.resize(1000, 560)
    d = j.desenho
    assert d.niveis == niveis and d.fator_vertical == pytest.approx(0.25)
    assert d.passagens() == [(0.0, pytest.approx(-0.6), pytest.approx(60.0))]
    # escala vertical: 1 m na vertical ocupa 1/4 do que 1 m ocupa na horizontal
    a, b, c = d.tela((0.0, 0.0)), d.tela((1.0, 0.0)), d.tela((0.0, 1.0))
    assert (a.y() - c.y()) == pytest.approx(0.25 * (b.x() - a.x()))
    vertical = max(j.trechos, key=lambda i: j.trechos[i].value())
    j.trechos[vertical].setValue(j.trechos[vertical].value() + 50.0)
    assert d.passagens() == [(0.0, pytest.approx(-0.6), pytest.approx(60.0)),
                             (3.0, pytest.approx(3.5, abs=1e-3), pytest.approx(50.0))]
    d.grab()                                                     # pinta sem erro com os pisos e as cotas


def test_editar_a_cota_da_passagem_muda_o_ferro(qtbot):
    """Pedido do Eng. Rodrigo (22/11/2026): a cota da passagem também edita. N1 de −0,60 a 3,00 (FUND 0, TERREO 3):
    - passagem de cima = 80 cm: a ponta de cima vai a 3,80 e a de baixo fica em −0,60 (60 cm abaixo);
    - depois passagem de baixo = 40 cm: a de baixo sobe a −0,40 e a de cima fica em 3,80;
    - o trecho vertical cresce 80 − 20 = 60 cm no total (de 410,6 para 470,6) e o comando leva o deslocamento."""
    from estructo.desenho import comandos_documento as cd
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo_ui.janelas.forma_ferro import JanelaFormaFerro
    doc = _doc()
    o = _n1(doc)[0]
    ed = JanelaDocumentoProjeto(doc)
    qtbot.addWidget(ed)
    j = JanelaFormaFerro(o.ferro, niveis=ed.niveis_do_ferro(o.ferro))
    qtbot.addWidget(j)
    j.resize(1000, 560)
    d = j.desenho
    assert set(d.caixas_passagens()) == {"baixo"}
    vertical = max(j.trechos, key=lambda i: j.trechos[i].value())
    v0 = j.trechos[vertical].value()
    j.definir_passagem("cima", 80.0)
    assert d.passagens() == [(0.0, pytest.approx(-0.6, abs=1e-3), pytest.approx(60.0, abs=0.1)),
                             (3.0, pytest.approx(3.8, abs=1e-3), pytest.approx(80.0, abs=0.1))]
    j.definir_passagem("baixo", 40.0)
    assert d.passagens() == [(0.0, pytest.approx(-0.4, abs=1e-3), pytest.approx(40.0, abs=0.1)),
                             (3.0, pytest.approx(3.8, abs=1e-3), pytest.approx(80.0, abs=0.1))]
    assert j.trechos[vertical].value() == pytest.approx(v0 + 60.0, abs=0.1)
    v = j.valores()
    assert v["deslocar"][1] == pytest.approx(0.2, abs=1e-3)
    cd.aplicar(doc, cd.editar_forma_ferro(doc, o.id, **v))
    ys = [y for _x, y in next(x for x in doc.objetos if x.id == o.id).ferro.pontos]
    assert (min(ys), max(ys)) == (pytest.approx(-0.4, abs=1e-3), pytest.approx(3.8, abs=1e-3))
