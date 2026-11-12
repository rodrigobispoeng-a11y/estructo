"""P.2b: editor de detalhe típico. Item de tela: as ferramentas e a gravação têm oráculo em
tests/test_ferramentas_documento.py e tests/test_documento_desenho.py; aqui, o caminho na tela."""
from __future__ import annotations

from estructo.desenho import comandos_documento as cd
from estructo.desenho import detalhes_tipicos as dt
from tests.test_detalhes_tipicos_tela import _biblioteca


def _editor(qtbot, tmp_path):
    from estructo_ui.janelas.detalhes_tipicos import JanelaDetalhesTipicos
    j = JanelaDetalhesTipicos(_biblioteca(tmp_path), pode_inserir=True)
    qtbot.addWidget(j)
    j.categorias.setCurrentRow([j.categorias.item(k).text() for k in range(j.categorias.count())].index("Vigas"))
    editor = j.abrir_editor(j.detalhe_atual())
    qtbot.addWidget(editor)
    return j, editor


def test_editar_desenhar_e_salvar_na_biblioteca(qtbot, tmp_path):
    j, ed = _editor(qtbot, tmp_path)
    assert ed.vista.doc.nome == "Gancho" and len(ed.vista.doc.objetos) == 4 and not ed.alterado
    assert ed.usar("Círculo")
    assert ed.pedido.text() == "Círculo: Centro" and ed.botoes["Círculo"].isChecked()
    ed.vista.clicar_ponto((2.0, 0.0))
    ed.vista.clicar_ponto((2.1, 0.0))
    assert ed.pedido.text() == "Selecionar" and ed.alterado and ed.windowTitle().endswith("*")
    assert ed.botao_selecionar.isChecked() and not ed.botoes["Círculo"].isChecked()
    ed.perguntar_texto = lambda titulo: "FURO Ø10"
    assert ed.usar("Texto")
    ed.vista.clicar_ponto((2.0, 0.3))
    ed.nome.setText("Gancho revisado")
    assert ed.salvar() and not ed.alterado
    volta = dt.abrir(j.caminho)
    d = next(x for x in volta.detalhes if x.id == j.detalhe_atual().id)
    assert d.nome == "Gancho revisado" and d.categoria == "Vigas"
    assert [p.tipo for p in d.primitivas] == ["Linha", "Arco", "Círculo"]
    assert [a.texto for a in d.anotacoes if a.tipo == "Texto"] == ["N1", "FURO Ø10"]


def test_recusa_avisa_e_fechar_pergunta_com_mudanca(qtbot, tmp_path):
    j, ed = _editor(qtbot, tmp_path)
    assert not ed.usar("Mover") and "Selecione" in ed.mensagem.text() and ed.botao_selecionar.isChecked()
    ed.vista.selecionar([ed.vista.doc.objetos[0].id])
    ed.vista.setFocus()
    ed.vista.comando(cd.apagar)
    assert ed.alterado
    perguntas = []
    ed.confirmar = lambda texto: perguntas.append(texto) or False
    ed.show()
    ed.reject()
    assert perguntas == ["Descartar as mudanças não salvas do detalhe?"] and ed.isVisible()   # recusou: fica aberta
    assert dt.abrir(j.caminho).detalhes[0].primitivas[0].tipo == "Linha"   # nada gravado sem Salvar
    ed.vista.desfazer()
    ed.nome.setText("   ")
    assert not ed.salvar() and "nome" in ed.mensagem.text()
    ed.confirmar = lambda texto: True
    ed.reject()
    assert not ed.isVisible()


def test_janela_da_biblioteca_abre_o_editor_e_mostra_o_salvo(qtbot, tmp_path):
    j, ed = _editor(qtbot, tmp_path)
    ed.nome.setText("Gancho 2")
    assert ed.salvar()
    j.abrir_editor = lambda d: type("E", (), {"exec": lambda self: None, "salvo": ed.salvo})()
    assert j.editar()
    assert j.detalhe_atual().nome == "Gancho 2" and "editado" in j.mensagem.text()
    assert j.botao_editar.isEnabled()
