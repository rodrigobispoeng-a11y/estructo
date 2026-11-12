"""P.2b: editor de detalhe típico. Item de tela: as ferramentas e a gravação têm oráculo em
tests/test_ferramentas_documento.py e tests/test_documento_desenho.py; aqui, o caminho na tela."""
from __future__ import annotations

import json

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


def test_niveis_no_editor_com_desfazer_e_gravados(qtbot, tmp_path):
    """P.2b2: criar, renomear, esconder e levar ao nível pelo histórico; os níveis vão para a biblioteca (D-137)."""
    j, ed = _editor(qtbot, tmp_path)
    ed.perguntar_texto = lambda titulo, atual="": "Ferros"
    assert ed.novo_nivel()
    assert ed.nivel.currentData() == 2 and ed.vista.nivel_atual == 2
    linha = ed.vista.doc.objetos[0].id
    ed.vista.selecionar([linha])
    assert ed.levar_ao_nivel() and ed.vista.doc.objetos[0].nivel == 2
    ed.perguntar_texto = lambda titulo, atual="": "Ferros N1"
    assert ed.renomear_nivel() and ed.vista.doc.nivel(2).nome == "Ferros N1"
    ed.ver_nivel.click()                                             # esconde o nível 2
    assert not ed.vista.doc.nivel(2).visivel and linha not in ed.vista.itens
    ed.vista.desfazer()
    assert ed.vista.doc.nivel(2).visivel and linha in ed.vista.itens and ed.ver_nivel.isChecked()
    ed.nivel.setCurrentIndex(ed.nivel.findData(2))
    assert not ed._comando_nivel(cd.apagar_nivel) and "objeto" in ed.mensagem.text()
    assert ed.salvar()
    d = next(x for x in dt.abrir(j.caminho).detalhes if x.nome == "Gancho")
    assert d.niveis == [[1, "Geral"], [2, "Ferros N1"]] and d.nivel_objetos == [2, 1, 1, 1]
    ed.nome.setText("Gancho B")
    assert ed.salvar()
    ed.vista.desfazer()                                              # o nome também se desfaz (fica alterado)
    assert ed.vista.doc.nome == "Gancho" and ed.nome.text() == "Gancho" and ed.alterado


def test_redefinir_os_inseridos_depois_de_salvar(qtbot, tmp_path, monkeypatch):
    """P.2c: salvo o detalhe, a janela principal oferece levar o conteúdo novo aos inseridos; só os marcados mudam e
    o Ctrl+Z da janela volta."""
    import math
    from estructo.desenho import detalhes_tipicos as dt_
    from estructo.modelo import comandos as cm
    from tests.test_cortes_edicao import _janela
    janela, planta, ed_mod, tipo = _janela(qtbot)
    gancho = dt_.abrir(_biblioteca(tmp_path)).detalhes[0]
    janela._detalhe_a_inserir = gancho
    for p in [(10.0, 5.0), (20.0, 5.0)]:                                 # pela inserção da tela: nomes DTn
        assert janela._inserir_detalhe(planta, p)
    for _p, d in cm.detalhes_inseridos(ed_mod, gancho.id):
        d.angulo = math.pi / 4
    novo = dt_.de_dict(dt_.para_dict(gancho))
    novo.primitivas[0].pontos = [(0.0, 0.0), (2.0, 0.0)]
    assert janela.redefinir_detalhes_inseridos(gancho) is None          # nada muda: nem pergunta
    vistos = []

    def perguntar(detalhe, inseridos):
        vistos.extend(inseridos)
        return [inseridos[1][1].id]                                      # só o segundo
    monkeypatch.setattr(janela, "perguntar_redefinicao", perguntar)
    assert janela.redefinir_detalhes_inseridos(novo) == "1 inserido(s) redefinido(s)"
    assert [n for n, _d in vistos] == [f"{ed_mod.nome} › Tipo"] * 2
    a, b = [d for _p, d in cm.detalhes_inseridos(ed_mod, gancho.id)]
    assert dt_.de_dict(a.conteudo).primitivas[0].pontos == [(0.0, 0.0), (1.0, 0.0)]
    assert dt_.de_dict(b.conteudo).primitivas[0].pontos == [(0.0, 0.0), (2.0, 0.0)]
    assert b.angulo == math.pi / 4 and b.pontos[0] == (20.0, 5.0) and b.nome.startswith("DT") and a.nome != b.nome
    janela.pilha_desfazer.undo()
    b = cm.detalhes_inseridos(ed_mod, gancho.id)[1][1]
    assert dt_.de_dict(b.conteudo).primitivas[0].pontos == [(0.0, 0.0), (1.0, 0.0)]
    monkeypatch.setattr(janela, "perguntar_redefinicao", lambda d, i: None)
    assert janela.redefinir_detalhes_inseridos(novo) == "Os inseridos ficaram como estavam"


def test_janela_de_redefinir_marca_so_os_que_mudam(qtbot, tmp_path):
    import math
    from estructo.desenho import detalhes_tipicos as dt_
    from estructo_ui.janelas.redefinir_detalhes import JanelaRedefinirDetalhes
    gancho = dt_.abrir(_biblioteca(tmp_path)).detalhes[0]
    novo = dt_.de_dict(dt_.para_dict(gancho))
    novo.nome = "Gancho 2"
    igual = dt_.desenho_de_insercao(novo, (0.0, 0.0))
    igual.conteudo = json.loads(json.dumps(igual.conteudo))              # pontos em listas, como lido do arquivo
    velho = dt_.desenho_de_insercao(gancho, (1.0, 2.0), math.pi)
    j = JanelaRedefinirDetalhes(novo, [("Tipo", velho), ("Cobertura", igual)])
    qtbot.addWidget(j)
    assert j.escolhidos() == [velho.id]
    assert "muda" in j.lista.item(0).text() and "já igual" in j.lista.item(1).text()
    assert j.lista.item(0).text().startswith(velho.nome)
