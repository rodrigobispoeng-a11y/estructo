"""Pedido do Eng. Rodrigo de 05/12/2026, 23h13 (Cuiabá): na tabela de ferros (todos os elementos) o texto encostava
na linha de cima. Na tela do editor o texto se apoiava pela altura da caixa da fonte (que inclui a descida das
letras), não pela linha de base: subia ~0,6 mm (texto de 2,5 mm). Agora a âncora é o meio da base, como no DXF e no
PDF, e o vão até a linha de cima é o do modelo (0,94 mm nos títulos de 2,5 mm na faixa de 4,38 mm)."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPointF

from estructo.desenho import tabela_aco as ta
from estructo.desenho.relacao_ferros import desenho_do_objeto
from tests.test_editor_pedidos_23_11_noite import _doc_livre, _vista


def test_modelo_centra_os_textos_na_faixa():
    # cálculo à mão: faixa de 4,38 mm e maiúsculas de 2,5 mm → base a (4,38 + 2,5) / 2 = 3,44 mm do topo
    assert ta.BASE_TITULO_MM == pytest.approx((ta.TITULO_MM + ta.TEXTO_GRANDE_MM) / 2, abs=0.01)
    # linha de 3,5 mm e valores de 2,0 mm → base a 2,75 mm do topo
    assert ta.BASE_VALOR_MM == pytest.approx((ta.LINHA_MM + ta.TEXTO_MM) / 2, abs=0.01)


def test_texto_da_tabela_na_tela_apoiado_na_linha_de_base(qtbot):
    from estructo_ui.desenho2d.texto_romans import TextoCad
    doc = _doc_livre()
    v = _vista(doc, qtbot)
    item = v.itens["TAB"]
    tab = next(o for o in doc.objetos if o.id == "TAB").tabela
    rep = desenho_do_objeto(tab, v.doc, v.escala_vista)
    textos = [c for c in item.childItems() if isinstance(c, TextoCad)]
    assert len(textos) == len(rep.textos) > 5
    for txt, t in zip(textos, rep.textos):
        base = txt.mapToScene(QPointF(txt.boundingRect().width() / 2, txt.linha_de_base()))
        assert base.x() == pytest.approx(t.pontos[0][0], abs=1e-6)
        assert base.y() == pytest.approx(t.pontos[0][1], abs=1e-6)
