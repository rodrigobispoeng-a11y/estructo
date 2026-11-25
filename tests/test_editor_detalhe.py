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
    # pedido de 24/11 22h40: sem seleção, o comando pede o objeto em vez de recusar; Esc volta ao Selecionar
    assert ed.usar("Mover") and ed.vista._escolha is not None
    ed.vista.ativar_selecionar()
    assert ed.vista._escolha is None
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


def test_ferros_no_editor_opcoes_faixa_editar_e_salvar(qtbot, tmp_path):
    # P.3d3: opções do ferro (CA-60 ø5), estribo por dois cantos, faixa nele, edição pela janela do ferro (marca 7,
    # c/20) com desfazer, ferro genérico fechado pelo C, e a biblioteca grava os ferros
    j, ed = _editor(qtbot, tmp_path)
    ed.perguntar_ferro = lambda valores, edicao=False, ganchos_no_eixo=False: {**valores, "aco": "60A", "bitola": 5.0,
                                                                               "gancho": 135}
    assert ed.escolher_opcoes_ferro() and ed.opcoes_ferro["bitola"] == 5.0
    assert ed.usar("Estribo") and ed.botoes["Estribo"].isChecked()
    ed.vista.clicar_ponto((3.0, 0.0))
    ed.vista.clicar_ponto((3.2, 0.5))
    estribo = ed.vista.doc.objetos[-1]
    assert estribo.ferro is not None and estribo.ferro.uso == "estribo" and estribo.ferro.marca == 1
    ed.vista.selecionar([estribo.id])
    assert ed.usar("Faixa")
    ed.vista.clicar_ponto((4.0, 0.0))
    ed.vista.clicar_ponto((4.0, 1.44))
    assert ed.vista.doc.objetos[-1].ferro.faixa[2] == 0.15
    ed.vista.selecionar([estribo.id])
    ed.perguntar_ferro = lambda valores, edicao=False, ganchos_no_eixo=False: {**valores, "marca": 7,
                                                                               "espacamento": 0.20}
    assert ed.editar_ferro()
    f = next(o for o in ed.vista.doc.objetos if o.id == estribo.id).ferro
    assert (f.marca, f.faixa[2]) == (7, 0.20)
    ed.vista.desfazer()
    assert next(o for o in ed.vista.doc.objetos if o.id == estribo.id).ferro.marca == 1
    assert ed.usar("Ferro genérico")
    for p in [(6.0, 0.0), (6.5, 0.0), (6.5, 0.5)]:
        ed.vista.clicar_ponto(p)
    ed.vista.fechar_ferramenta()
    generico = ed.vista.doc.objetos[-1].ferro
    assert generico.fechada and generico.marca == 2
    assert ed.salvar()
    d = next(x for x in dt.abrir(j.caminho).detalhes if x.id == j.detalhe_atual().id)
    assert [f.tipo for f in d.ferros] == ["estribo", "generico"]


def test_editar_ferro_pede_um_ferro(qtbot, tmp_path):
    _j, ed = _editor(qtbot, tmp_path)
    # pedido de 24/11 22h40: sem seleção, o botão pede o ferro (clique) em vez de recusar
    assert ed.editar_ferro() and ed.vista._escolha is not None and ed.vista._escolha[2]


def test_janela_do_ferro_valores(qtbot):
    from estructo_ui.janelas.ferro import JanelaFerro
    j = JanelaFerro({"aco": "60A", "bitola": 5.0, "gancho_fim": 90, "espacamento": 0.125, "pino": None})
    qtbot.addWidget(j)
    v = j.valores()
    assert (v["aco"], v["bitola"], v["gancho_fim"], v["gancho_inicio"], v["marca"], v["pino"]) == \
        ("60A", 5.0, 90, None, None, None)
    assert v["espacamento"] == 0.125
    j.aco.setCurrentIndex(j.aco.findData("50A"))          # o 5,0 não é bitola do CA-50: cai numa nominal dele
    assert j.valores()["bitola"] in (6.3, 8.0, 10.0)
    e = JanelaFerro({"aco": "50A", "bitola": 12.5, "marca": 3}, edicao=True)
    qtbot.addWidget(e)
    assert "gancho_fim" not in e.valores() and e.valores()["marca"] == 3
    um = JanelaFerro({"marca": 1}, edicao=True, ganchos_no_eixo=True)
    qtbot.addWidget(um)
    assert um.marca.text() == "1" and not um.bitola.isEnabled() and not um.aco.isEnabled()


def test_linha_em_ferro_no_editor(qtbot, tmp_path):
    # P.3e: a linha do detalhe "Gancho" vira ferro ø12,5 (opções do ferro), aparece desenhada e o Ctrl+Z volta
    _j, ed = _editor(qtbot, tmp_path)
    linha = next(o for o in ed.vista.doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Linha")
    assert not ed.linha_em_ferro() and "selecionado" in ed.mensagem.text()
    ed.opcoes_ferro["bitola"] = 12.5
    ed.vista.selecionar([linha.id])
    assert ed.linha_em_ferro()
    novo = next(o for o in ed.vista.doc.objetos if o.id == linha.id)
    assert novo.ferro is not None and novo.ferro.bitola == 12.5 and linha.id in ed.vista.itens
    ed.vista.desfazer()
    assert next(o for o in ed.vista.doc.objetos if o.id == linha.id).primitiva is not None


def _marca_dois(ed):
    from estructo.desenho import comandos_documento as cd
    o = [x for x in ed.vista.doc.objetos if x.ferro is not None][-1]
    assert ed.vista.comando_documento(cd.editar_forma_ferro, o.id, marca=2)


def test_renumerar_ferros_no_editor(qtbot, tmp_path):
    # P.3f: dois retos iguais desenhados com marcas 1 e 2 viram N1 e N1; a prévia lista só o que muda; Ctrl+Z volta
    from estructo_ui.janelas.renumerar_ferros import JanelaRenumerarFerros
    _j, ed = _editor(qtbot, tmp_path)
    assert not ed.renumerar_ferros() and "Não há ferros" in ed.mensagem.text()
    for y in (2.0, 3.0):
        ed.usar("Ferro reto")
        ed.vista.clicar_ponto((0.0, y))
        ed.vista.clicar_ponto((1.0, y))
    # a marca automática (22/11/2026) já dá N1 ao ferro igual: a marca 2 entra à mão, como num desenho antigo
    _marca_dois(ed)
    assert [o.ferro.marca for o in ed.vista.doc.objetos if o.ferro] == [1, 2]
    vistos = {}

    def perguntar(prop, desc):
        j = JanelaRenumerarFerros(prop, desc)
        qtbot.addWidget(j)
        vistos["linhas"] = [j.lista.item(k).text() for k in range(j.lista.count())]
        return j.escolhidos()
    ed.perguntar_renumeracao = perguntar
    assert ed.renumerar_ferros()
    assert vistos["linhas"] == ["N2 → N1   N2 ø 10 C=100"]
    assert [o.ferro.marca for o in ed.vista.doc.objetos if o.ferro] == [1, 1]
    assert not ed.renumerar_ferros() and "já estão" in ed.mensagem.text()
    ed.vista.desfazer()
    assert [o.ferro.marca for o in ed.vista.doc.objetos if o.ferro] == [1, 2]


def test_tabela_e_resumo_pelos_botoes_do_editor(qtbot, tmp_path):
    # P.3g2: os botões põem a tabela de ferros e o resumo de aço num clique; o editor volta ao Selecionar
    j, ed = _editor(qtbot, tmp_path)
    assert "Tabela de ferros" in ed.botoes and "Resumo de aço" in ed.botoes
    assert ed.usar("Tabela de ferros")
    ed.vista.clicar_ponto((8.0, 2.0))
    o = ed.vista.doc.objetos[-1]
    assert o.tabela is not None and o.tabela.tipo == "tabela_resumo" and tuple(o.tabela.origem) == (8.0, 2.0)
    assert ed.usar("Resumo de aço")
    ed.vista.clicar_ponto((8.0, 0.0))
    assert ed.vista.doc.objetos[-1].tabela.tipo == "resumo"
    assert o.id in ed.vista.itens


def test_conferencia_continua_lista_e_seleciona(qtbot, tmp_path):
    # P.3g3: a lista de avisos se refaz a cada mudança; clicar num aviso seleciona os ferros apontados
    j, ed = _editor(qtbot, tmp_path)
    assert ed.conferencia.count() == 0
    assert ed.usar("Ferro reto")
    ed.vista.clicar_ponto((10.0, 0.0))
    ed.vista.clicar_ponto((11.0, 0.0))
    assert ed.usar("Ferro reto")
    ed.vista.clicar_ponto((10.0, 1.0))
    ed.vista.clicar_ponto((11.0, 1.0))                   # mesmo ferro com a marca seguinte: aviso MESMA-FORMA
    _marca_dois(ed)
    ids = [o.id for o in ed.vista.doc.objetos if o.ferro is not None]
    assert ed.conferencia.count() == 1
    item = ed.conferencia.item(0)
    assert "Renumerar" in item.text()
    ed.vista.selecionar([])
    ed.conferencia.itemClicked.emit(item)
    assert sorted(ed.vista.selecionados) == sorted(ids)
    assert "1" in ed.titulo_conferencia.text()
    ed.vista.desfazer()                                  # some o segundo ferro: some o aviso
    assert ed.conferencia.count() == 0


def test_exportar_dxf_e_reabrir_na_biblioteca_com_os_ferros(qtbot, tmp_path):
    # P.5: o editor grava o DXF; a janela Detalhes típicos reabre esse DXF com os ferros (não como desenho simples)
    j, ed = _editor(qtbot, tmp_path)
    assert ed.usar("Ferro reto")
    ed.vista.clicar_ponto((10.0, 0.0))
    ed.vista.clicar_ponto((11.0, 0.0))
    destino = tmp_path / "gancho.dxf"
    ed.perguntar_destino_dxf = lambda: str(destino)
    assert ed.exportar_dxf() and destino.exists() and "Gravados" in ed.mensagem.text()
    antes = len(j.biblioteca.detalhes)
    j.perguntar_arquivo_dxf = lambda: str(destino)
    j.perguntar_texto = lambda titulo, atual="": "Gancho reaberto"
    j.nome.setText("Gancho reaberto")
    assert j.importar_dxf()
    assert len(j.biblioteca.detalhes) == antes + 1
    novo = next(d for d in j.biblioteca.detalhes if d.nome == "Gancho reaberto")
    assert len(novo.ferros) == 1 and novo.ferros[0].pontos == [(10.0, 0.0), (11.0, 0.0)]
    assert novo.escala == ed.vista.doc.escala


def test_editar_ferro_mantem_a_quantidade_fixa_da_faixa(qtbot, tmp_path):
    # revisão do P.6a2a (D-153): faixa de 2,9 m com 25 barras escritas C/12 (a conta daria teto(2,9/0,12) + 1 = 26).
    # Trocar só a marca mantém as 25; trocar o espaçamento volta à conta: teto(2,9/0,15) + 1 = 21
    from estructo.desenho import comandos_documento as cd
    from estructo.desenho import ferro_desenho as fdz
    j, ed = _editor(qtbot, tmp_path)
    assert ed.usar("Ferro reto")
    ed.vista.clicar_ponto((10.0, 0.0))
    ed.vista.clicar_ponto((12.0, 0.0))
    (o,) = [x for x in ed.vista.doc.objetos if x.ferro is not None]
    assert ed.vista.comando_documento(cd.editar_ferro, o.id, faixa=[(13.0, -1.45), (13.0, 1.45), 0.12, 25])
    ed.vista.selecionar([o.id])
    ed.perguntar_ferro = lambda valores, edicao=False, ganchos_no_eixo=False: {**valores, "marca": 4}
    assert ed.editar_ferro()
    f = next(x for x in ed.vista.doc.objetos if x.id == o.id).ferro
    assert (f.marca, fdz.quantidade_total(f)) == (4, 25)
    ed.vista.selecionar([o.id])
    ed.perguntar_ferro = lambda valores, edicao=False, ganchos_no_eixo=False: {**valores, "espacamento": 0.15}
    assert ed.editar_ferro()
    f = next(x for x in ed.vista.doc.objetos if x.id == o.id).ferro
    assert fdz.quantidade_total(f) == 21
