"""Queda do programa no editor de documento (13/12/2026, thread «Acabar com os fechamentos inesperados do programa»):
editar o texto (ou a altura) de uma chamada, ou o nível de um objeto, pelo painel Propriedades remonta o painel dentro
do sinal do próprio campo; `QFormLayout.removeRow` apagava o campo dentro do sinal dele e o Qt6Core caía com violação
de acesso. Oráculo: depois da edição o objeto tem o valor novo, o painel tem campos novos e o campo antigo continua
vivo (escondido) até o laço de eventos voltar, quando é apagado."""
from __future__ import annotations

import shiboken6

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_documento as fd
from estructo_ui.desenho2d.documento_vista import VistaDocumento
from estructo_ui.folha.propriedades_editor import PainelPropriedades


def _montar(qtbot):
    doc = dd.DocumentoDesenho()
    doc.escala = 50
    f = fd.nova("Texto com chamada", texto="VER DETALHE")
    dif = None
    for p in [(0, 0), (1, 1)]:
        dif = f.clicar(doc, [], p) or dif
    if dif is None:
        dif = f.concluir(doc)
    cd.aplicar(doc, dif)
    vista = VistaDocumento(doc)
    qtbot.addWidget(vista)
    painel = PainelPropriedades(vista)
    qtbot.addWidget(painel)
    vista.selecionar([doc.objetos[-1].id])
    return doc, vista, painel


def test_editar_texto_e_altura_da_chamada_pelo_painel_nao_apaga_o_campo_no_sinal(qtbot):
    doc, vista, painel = _montar(qtbot)
    texto, altura = painel.campos["texto"], painel.campos["altura"]
    texto.setText("VER CORTE A")
    texto.editingFinished.emit()
    assert doc.objetos[-1].anotacao.texto == "VER CORTE A"
    assert painel.campos["texto"] is not texto
    for antigo in (texto, altura):
        assert shiboken6.isValid(antigo) and antigo.isHidden()
    qtbot.waitUntil(lambda: not shiboken6.isValid(texto) and not shiboken6.isValid(altura), timeout=3000)
    nova = painel.campos["altura"]
    nova.setValue(5.0)
    nova.editingFinished.emit()
    assert doc.objetos[-1].anotacao.altura_texto == 5.0


def test_trocar_o_nivel_pelo_painel_nao_apaga_o_combo_no_sinal(qtbot):
    doc, vista, painel = _montar(qtbot)
    vista.comando_documento(cd.criar_nivel, "Anotações")
    combo = painel.campos["nivel"]
    combo.setCurrentIndex(combo.findData(doc.niveis[-1].numero))
    assert doc.objetos[-1].nivel == doc.niveis[-1].numero
    assert shiboken6.isValid(combo) and painel.campos["nivel"] is not combo
