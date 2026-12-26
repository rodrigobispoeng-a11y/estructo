"""Pedido do Eng. Rodrigo (07/12/2026 00h58 Cuiabá): «no editor de armaduras, permita selecionar e apagar a tarja».

Vale para as tarjas «IGUALADO» (nível 249) e «IMPOSSÍVEL DIMENSIONAR» (nível 244): no editor elas ficam em nível livre
e se selecionam; o Delete (e o «Apagar» da ribbon e do menu) tira a faixa e o texto dela juntos, num passo só de
desfazer. Numa planta com duas tarjas, apagar uma deixa a outra.

Oráculo à mão: tarja em caixa 2 × 1 m (centro 1; 0,5) e outra em caixa 2 × 1 m com centro (6; 5,5); o texto de cada
uma tem o meio no centro da sua caixa, dentro da sua faixa e fora da outra.
"""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPointF

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import tarja_igualado as tj
from estructo.desenho.ferro_desenho import Ferro


def _ids(doc, nivel):
    faixa = [o.id for o in doc.objetos if o.nivel == nivel and o.primitiva is not None]
    texto = [o.id for o in doc.objetos if o.nivel == nivel and o.anotacao is not None]
    return faixa, texto


def _impossivel():
    doc = dd.DocumentoDesenho(tipo="armadura_laje", nome="Térreo", escala=50)
    tj.tarjar_impossivel(doc, (0.0, 0.0, 2.0, 1.0))
    tj.tarjar_impossivel(doc, (5.0, 5.0, 7.0, 6.0))
    return doc


def test_a_faixa_leva_o_texto_e_o_texto_leva_a_faixa_so_da_propria_tarja():
    doc = _impossivel()
    faixas, textos = _ids(doc, tj.N_TARJA_IMPOSSIVEL)
    assert len(faixas) == len(textos) == 2
    assert cd.partes_da_tarja(doc, [faixas[0]]) == [faixas[0], textos[0]]
    assert cd.partes_da_tarja(doc, [textos[1]]) == [faixas[1], textos[1]]
    dif = cd.apagar_e_renumerar(doc, [textos[0]])
    cd.aplicar(doc, dif)
    assert {o.id for o in doc.objetos} == {faixas[1], textos[1]}
    cd.reverter(doc, dif)                                   # um Ctrl+Z volta a tarja inteira
    assert len(doc.objetos) == 4


def test_tarja_igualado_fica_livre_e_selecionavel_no_editor():
    f = dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], marca=1), id="F1")
    doc = dd.DocumentoDesenho(tipo="armadura_viga", nome="V1", escala=50, objetos=[f],
                              niveis=[dd.NivelDesenho(220, "Armaduras")], aplicacao={"objetos": ["F1"]})
    tj.tarjar(doc, "V1=V2")
    cd.aplicar(doc, cd.travar_niveis_do_editor(doc))
    assert not doc.nivel(tj.N_TARJA).travado
    faixas, textos = _ids(doc, tj.N_TARJA)
    assert all(cd.selecionavel_no_editor(doc, o) for o in doc.objetos if o.nivel == tj.N_TARJA)
    cd.aplicar(doc, cd.apagar(doc, faixas))
    assert [o.id for o in doc.objetos] == ["F1"]          # o ferro fica


@pytest.fixture
def vista(qtbot):
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    v = VistaDocumento(_impossivel())
    v.so_armaduras = True
    qtbot.addWidget(v)
    v.resize(800, 600)
    v.show()
    v.enquadrar()
    return v


def test_clique_no_texto_seleciona_e_delete_apaga_a_tarja(vista, qtbot):
    from PySide6.QtCore import Qt
    _faixas, textos = _ids(vista.doc, tj.N_TARJA_IMPOSSIVEL)
    pos = QPointF(vista.canvas.mapFromScene(QPointF(1.0, 0.5)))
    vista.selecionar([])
    vista.clique_esquerdo(pos)
    if vista._caixa is not None:
        vista.soltar_caixa(pos)
    sel = list(vista.selecionados)
    assert sel and set(sel) <= set(cd.partes_da_tarja(vista.doc, [textos[0]]))
    qtbot.keyClick(vista, Qt.Key.Key_Delete)
    assert len(vista.doc.objetos) == 2 and textos[0] not in {o.id for o in vista.doc.objetos}
