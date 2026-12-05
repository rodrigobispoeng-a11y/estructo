"""Pedido do Eng. Rodrigo (11/11/2026 09h20): estilos de anotação para tag, texto com chamada, nota e título da planta,
com valores prontos (altura, fonte, estilo da letra, cor...), gravados no edifício (e no template) e como padrão do
usuário. Oráculos à mão: 1 mm de papel a 1:50 = 0,05 m no modelo."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QGraphicsSimpleTextItem

from estructo.desenho import estilos_anotacao as ea
from estructo.modelo import Projeto, Obra, validar
from estructo.modelo import comandos as cm
from estructo.modelo import template_edificio as tpl
from estructo.modelo.elementos import ALTURA_TITULO_MM, DesenhoPlanta
from tests.test_cortes_edicao import _janela


def test_padrao_do_programa_e_dicionario_minimo():
    """Sem nada gravado, cada tipo tem só o "Padrão", com os valores de antes (título 8 mm, chamada 2,5 mm), e o
    dicionário do edifício fica vazio; um estilo novo entra no dicionário com todos os campos."""
    conj = ea.ler({})
    assert [e.nome for e in conj.estilos] == ["Padrão"] * 4
    assert conj.atual("Título").altura_texto == ALTURA_TITULO_MM == 8.0
    assert conj.atual("Chamada").altura_texto == DesenhoPlanta().altura_texto == 2.5
    assert ea.para_dados(conj) == {}
    novo = ea.EstiloAnotacao("Escritório", "Tag", altura_texto=3.0, fonte="Verdana", negrito=True, cor="#ff0000",
                             forma_tag="Slot")
    conj.estilos.append(novo)
    conj.em_uso["Tag"] = "Escritório"
    dados = ea.para_dados(conj)
    assert dados["em_uso"] == {"Tag": "Escritório"} and [e["nome"] for e in dados["estilos"]] == ["Escritório"]
    relido = ea.ler(dados)
    assert relido.atual("Tag") == ea.EstiloAnotacao("Escritório", "Tag", altura_texto=3.0, fonte="Verdana",
                                                     negrito=True, cor="#FF0000", forma_tag="Slot")
    campos = ea.campos_para_desenho(relido, "Tag")
    assert campos["estilo_anotacao"] == "Escritório" and campos["forma_tag"] == "Slot" and "largura" not in campos


def test_validacao_aponta_cada_erro():
    erros = ea.validar({"estilos": [{"nome": "A", "tipo": "Tag", "altura_texto": -1.0, "fonte": "Comic",
                                     "cor": "vermelho", "x": 1},
                                    {"nome": "B", "tipo": "Cota"}],
                        "em_uso": {"Nota": "Inexistente"}})
    textos = " | ".join(erros)
    for trecho in ("altura_texto", "fonte", "cor", "x: campo desconhecido", "estilos[1].tipo", "em_uso.Nota"):
        assert trecho in textos
    assert ea.validar({}) == []


def test_arquivo_estanot_ida_e_volta(tmp_path):
    dados = {"estilos": [{"nome": "Grande", "tipo": "Nota", "altura_texto": 4.0, "largura": 80.0,
                          "cor_fundo": "#80D8FF", "opacidade": 0.3}], "em_uso": {"Nota": "Grande"}}
    caminho = ea.exportar(dados, tmp_path / "meus.ESTANOT")
    assert ea.importar(caminho) == ea.para_dados(ea.ler(dados))
    (tmp_path / "ruim.ESTANOT").write_text('{"formato": "outro"}', encoding="utf-8")
    with pytest.raises(ea.EstilosAnotacaoInvalidos):
        ea.importar(tmp_path / "ruim.ESTANOT")


def _janela_com_estilos(qtbot, tmp_path):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.configuracoes = QSettings(str(tmp_path / "config.ini"), QSettings.Format.IniFormat)
    planta.definir_escala(50)
    return janela, planta, ed, tipo


def test_desenho_novo_usa_o_estilo_em_uso_e_acompanha_a_mudanca(qtbot, tmp_path):
    """Tag criada com o estilo em uso "Escritório" (3 mm, Slot, vermelho): o texto mede 3 mm = 0,15 m de maiúscula e
    sai vermelho. Mudar o estilo na janela (4 mm) muda a tag; Ctrl+Z do modelo volta a tag."""
    janela, planta, ed, tipo = _janela_com_estilos(qtbot, tmp_path)
    ed.estilos_anotacao = {"estilos": [{"nome": "Escritório", "tipo": "Tag", "altura_texto": 3.0,
                                        "forma_tag": "Slot", "cor": "#FF0000"}], "em_uso": {"Tag": "Escritório"}}
    janela.perguntar_chamada = lambda t: ("V12", ea.ler(ed.estilos_anotacao).atual(t).terminacao,
                                          ea.ler(ed.estilos_anotacao).atual(t).forma_tag)
    janela.registro.executar("desenho.tag")
    planta.ponto_escolhido((1.0, 1.0))
    planta.ponto_escolhido((3.0, 2.0))
    d = tipo.desenhos[-1]
    assert (d.tipo, d.estilo_anotacao, d.altura_texto, d.forma_tag, d.cor) == ("Tag", "Escritório", 3.0, "Slot",
                                                                              "#FF0000")
    texto = next(i for i in planta.itens_desenho[d.id] if isinstance(i, QGraphicsSimpleTextItem))
    assert texto.brush().color() == QColor("#FF0000")
    assert not [p for p in validar(janela.projeto) if d.nome in p.mensagem]
    from estructo_ui.janelas.estilos_anotacao import JanelaEstilosAnotacao

    def editar(j):
        j.tipo.setCurrentIndex(j.tipo.findData("Tag"))
        j.lista.setCurrentRow(next(k for k, e in enumerate(j.conjunto.do_tipo("Tag")) if e.nome == "Escritório"))
        j.campos["altura_texto"].setValue(4.0)
        assert j.alterado()
        return True
    janela.executar_janela_estilos = editar
    assert janela.editar_estilos_anotacao()
    assert ea.ler(ed.estilos_anotacao).estilo("Tag", "Escritório").altura_texto == 4.0
    assert d.altura_texto == 4.0
    janela.pilha_desfazer.undo()                       # o desenho volta (Ctrl+Z do modelo)
    assert d.altura_texto == 3.0
    assert isinstance(JanelaEstilosAnotacao, type)


def test_janela_novo_duplicar_renomear_excluir_e_usar(qtbot):
    from estructo_ui.janelas.estilos_anotacao import MARCA_EM_USO, JanelaEstilosAnotacao
    j = JanelaEstilosAnotacao({}, None)
    qtbot.addWidget(j)
    j.tipo.setCurrentIndex(j.tipo.findData("Nota"))
    assert not j.campos["largura"].isHidden() and j.campos["forma_tag"].isHidden()
    assert not j.alterado() and not j.botoes["excluir"].isEnabled()       # o Padrão não sai
    assert j.novo("Revisão")
    j.campos["altura_texto"].setValue(3.5)
    j.usar_nos_novos()
    assert j.lista.currentItem().text() == "Revisão" + MARCA_EM_USO
    assert j.duplicar("Revisão 2") and j.renomear("Rev. B")
    assert [e.nome for e in j.conjunto.do_tipo("Nota")] == ["Padrão", "Revisão", "Rev. B"]
    assert j.conjunto.estilo("Nota", "Rev. B").altura_texto == 3.5
    assert not j.novo("Revisão")                                          # nome repetido no tipo
    j.lista.setCurrentRow(1)
    assert j.excluir() and j.conjunto.em_uso["Nota"] == "Padrão"          # o em uso excluído volta ao Padrão
    assert j.alterado() and j.dados()["estilos"][0]["nome"] == "Rev. B"


def test_padrao_do_usuario_vai_para_edificio_novo_e_template(qtbot, tmp_path):
    """Gravar como meu padrão: fica nas configurações do usuário; o edifício novo começa com ele e o template salvo
    desse edifício leva os estilos."""
    janela, planta, ed, tipo = _janela_com_estilos(qtbot, tmp_path)
    dados = {"estilos": [{"nome": "Meu", "tipo": "Título", "altura_texto": 6.0, "negrito": True}],
             "em_uso": {"Título": "Meu"}}
    from estructo_ui.janelas.estilos_anotacao import JanelaEstilosAnotacao
    j = JanelaEstilosAnotacao(dados, None)
    qtbot.addWidget(j)
    j.padraoGravado.connect(janela.gravar_padrao_estilos_anotacao)
    j.gravar_padrao()
    assert janela.padrao_estilos_anotacao() == ea.para_dados(ea.ler(dados))
    from estructo.modelo import edificio_padrao
    novo = edificio_padrao(janela.projeto, "Outro")
    novo.estilos_anotacao = janela.padrao_estilos_anotacao()
    caminho = tpl.salvar(tpl.do_projeto(janela.projeto, novo), tmp_path / "t.estedf")
    lido = tpl.novo_edificio(tpl.ler(caminho))
    assert ea.ler(lido.estilos_anotacao).atual("Título").altura_texto == 6.0
    from estructo_ui.janelas.edificio import JanelaEdificio
    jan = JanelaEdificio(edificio_padrao(janela.projeto, "Do template"), janela, janela.projeto)
    qtbot.addWidget(jan)
    assert jan.carregar_template(str(caminho))
    assert ea.ler(jan.edificio().estilos_anotacao).atual("Título").nome == "Meu"


def test_dados_do_edificio_nao_perdem_esquema_nem_estilos(qtbot, tmp_path):
    """Aplicar os Dados do edifício mantém o esquema de plotagem, a configuração do DWG e os estilos de anotação."""
    janela, planta, ed, tipo = _janela_com_estilos(qtbot, tmp_path)
    ed.esquema_plotagem = {"partes": {"Laje": {"desnivel_negativo": {"modelador": {"hachura_padrao": "Cruzada"}}}}}
    ed.estilos_anotacao = {"em_uso": {}, "estilos": [{"nome": "X", "tipo": "Chamada"}]}
    from estructo_ui.janelas.edificio import JanelaEdificio
    jan = JanelaEdificio(ed, janela, janela.projeto)
    qtbot.addWidget(jan)
    e = jan.edificio()
    assert e.esquema_plotagem == ed.esquema_plotagem and e.estilos_anotacao == ed.estilos_anotacao


def test_titulo_da_planta_novo_com_o_estilo(qtbot, tmp_path):
    janela, planta, ed, tipo = _janela_com_estilos(qtbot, tmp_path)
    ed.estilos_anotacao = {"estilos": [{"nome": "Meu", "tipo": "Título", "altura_texto": 6.0, "italico": True}],
                           "em_uso": {"Título": "Meu"}}
    janela.perguntar_titulo = lambda *a, **k: ("PLANTA", True)      # G.18: o título vai a todas as plantas
    janela.registro.executar("desenho.titulo_planta")
    planta.ponto_escolhido((0.0, 0.0))
    d = tipo.desenhos[-1]
    assert (d.tipo, d.altura_texto, d.italico, d.estilo_anotacao) == ("Título", 6.0, True, "Meu")
    assert cm.alterar(ed, d.id, cor="#00FF00")                  # a cor própria é campo do desenho


def test_renomear_o_estilo_leva_os_desenhos_e_nivel_em_vista_sem_chamada(qtbot, tmp_path):
    janela, planta, ed, tipo = _janela_com_estilos(qtbot, tmp_path)
    ed.estilos_anotacao = {"estilos": [{"nome": "A", "tipo": "Chamada", "altura_texto": 3.0}], "em_uso": {"Chamada": "A"}}
    d = DesenhoPlanta("Chamada", "TC9", pontos=[(0.0, 0.0), (1.0, 1.0)], texto="x", altura_texto=3.0,
                      estilo_anotacao="A")
    tipo.desenhos.append(d)

    def editar(j):
        j.tipo.setCurrentIndex(j.tipo.findData("Chamada"))
        j.lista.setCurrentRow(1)
        assert j.renomear("B")
        j.campos["altura_texto"].setValue(3.5)
        return True
    janela.executar_janela_estilos = editar
    assert janela.editar_estilos_anotacao()
    assert (d.estilo_anotacao, d.altura_texto) == ("B", 3.5)
    nivel = DesenhoPlanta("Nível", "N9", pontos=[(0.0, 0.0), (1.0, -1.0)])
    tipo.desenhos.append(nivel)
    assert janela._executar_dominio(cm.alterar(ed, nivel.id, estilo="vista"))
    assert nivel.pontos == [(0.0, 0.0)]
    assert janela._executar_dominio(cm.alterar(ed, nivel.id, estilo="planta"))
    assert janela._mover_vertice(planta, nivel.id, 1, (1.0, 1.0))
    assert janela._mover_vertice(planta, nivel.id, 0, (1.0, 1.0)) and nivel.pontos == [(1.0, 1.0)]
