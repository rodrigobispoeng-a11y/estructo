"""Botão direito no edifício da árvore (pedido do Eng. Rodrigo, 21/11/2026): Duplicar, Editar e Apagar edifício.
Oráculo: o edifício-exemplo tem N pavimentos; a cópia tem os mesmos N com ids novos e o nome «<nome> (cópia)»;
apagar tira o edifício e os critérios dele; o desfazer (configurações) volta cada passo."""
from __future__ import annotations

from estructo.modelo import Obra, Projeto
from estructo_ui.janela_principal import JanelaPrincipal
from tools.exemplo_3d import edificio_exemplo


def _janela(qtbot):
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    janela.pedir_modo_duplicar = lambda e: ("novo", "")            # Duplicar pergunta o motivo (variantes, 21/11)
    return janela, ed


def test_menu_tem_as_tres_acoes():
    assert JanelaPrincipal.ACOES_EDIFICIO == ("Duplicar edifício", "Editar edifício", "Renomear edifício",
                                              "Apagar edifício")


def test_duplicar_e_apagar_com_desfazer(qtbot):
    janela, ed = _janela(qtbot)
    projeto = janela.projeto
    n_criterios = len(projeto.criterios)
    assert janela.acao_no_edificio("Duplicar edifício", ed.id)
    assert [e.nome for e in projeto.edificios] == [ed.nome, f"{ed.nome} (cópia)"]
    copia = projeto.edificios[1]
    assert len(copia.pavimentos) == len(ed.pavimentos)
    assert not {p.id for p in copia.pavimentos} & {p.id for p in ed.pavimentos}
    assert janela.nos["Edifícios"].rowCount() == 2
    janela.confirmar_apagar_edificio = lambda e: True
    assert janela.acao_no_edificio("Apagar edifício", ed.id)
    assert [e.nome for e in projeto.edificios] == [f"{ed.nome} (cópia)"]
    assert not any(c.alvo in {ed.id, *(p.id for p in ed.pavimentos)} for c in projeto.criterios)
    janela.pilha_configuracoes.undo()
    assert [e.id for e in projeto.edificios] == [ed.id, copia.id]
    janela.pilha_configuracoes.undo()
    assert [e.id for e in projeto.edificios] == [ed.id] and len(projeto.criterios) == n_criterios
    janela.confirmar_apagar_edificio = lambda e: False
    assert not janela.acao_no_edificio("Apagar edifício", ed.id)
    assert len(projeto.edificios) == 1


def test_nome_padrao_do_escritorio():
    """Modelo do Eng. Rodrigo (21/11/2026): E2026XXX-RES-FULANO-R0. Ano 2026, nº 12 → E2026012; Residencial → RES;
    «Construtora Alfa Ltda» → ALFA (sem razão social); revisão 0 → R0. «São João» → SAOJOAO (sem acento e espaço).
    Sem cliente, a parte sai; uso não definido → EDF; nome já usado → sufixo -2."""
    from estructo.modelo.titulos import sigla_do_cliente, sugerir_nome_edificio
    assert sugerir_nome_edificio("Residencial", "Construtora Alfa Ltda", 2026, 12) == "E2026012-RES-ALFA-R0"
    assert sigla_do_cliente("São João Empreendimentos") == "SAOJOAO"
    assert sugerir_nome_edificio("", "", 2027, 1, 2) == "E2027001-EDF-R2"
    assert sugerir_nome_edificio("Escritórios", "Fulano", 2026, 5, 0, ["E2026005-ESC-FULANO-R0"]) == \
        "E2026005-ESC-FULANO-R0-2"


def test_renomear_com_nome_padrao(qtbot):
    from estructo_ui.janelas.edificio import DialogoRenomearEdificio
    janela, ed = _janela(qtbot)
    ed.uso = "Residencial"
    janela.projeto.obra.cliente = "Fulano"
    dialogo = DialogoRenomearEdificio(janela.projeto, ed, janela)
    qtbot.addWidget(dialogo)
    dialogo.ano.setValue(2026)
    dialogo.sequencia.setValue(7)
    assert dialogo.sugerir() == "E2026007-RES-FULANO-R0" and dialogo.nome_escolhido() == "E2026007-RES-FULANO-R0"
    janela.acao_no_edificio("Duplicar edifício", ed.id)
    outro = DialogoRenomearEdificio(janela.projeto, janela.projeto.edificios[1], janela)
    qtbot.addWidget(outro)
    outro.nome.setText(ed.nome)
    outro._aceitar()
    assert outro.result() == 0                                     # repetido: continua aberta
    janela.pedir_nome_edificio = lambda e: "E2026007-RES-FULANO-R0"
    assert janela.acao_no_edificio("Renomear edifício", ed.id)
    assert ed.nome == "E2026007-RES-FULANO-R0" and janela.nos["Edifícios"].child(0).text() == ed.nome
    janela.pilha_configuracoes.undo()
    assert ed.nome != "E2026007-RES-FULANO-R0"


def test_variante_pelo_duplicar_fica_dentro_do_principal_compara_e_vira_principal(qtbot):
    """Pedido de 21/11/2026 (variantes completas): Duplicar pergunta «Variante» ou «Edifício novo»; a variante fica na
    pasta «Variantes» do principal, o menu dela compara e torna principal; Ctrl+Z volta."""
    from estructo.modelo import variantes as va
    janela, ed = _janela(qtbot)
    projeto = janela.projeto
    janela.pedir_modo_duplicar = lambda e: ("variante", "teste sem P12")
    assert janela.acao_no_edificio("Duplicar edifício", ed.id)
    v1 = projeto.edificios[-1]
    assert v1.variante_de == ed.id and v1.nome == f"{ed.nome}-V1" and v1.variante["descricao"] == "teste sem P12"
    janela._atualizar_no_edificios()
    raiz = janela.nos["Edifícios"]
    assert [raiz.child(i).data() for i in range(raiz.rowCount())] == [("edificio", ed.id)]
    no_ed = raiz.child(0)
    pasta = next(no_ed.child(i) for i in range(no_ed.rowCount()) if no_ed.child(i).data() == ("variantes", ed.id))
    assert pasta.text() == "Variantes (1)" and pasta.child(0).text() == f"{v1.nome} — teste sem P12"
    v1.pilares.pop()
    vistas = []
    janela.mostrar_comparacao = lambda v: vistas.append(va.comparar(projeto, ed, v)) or vistas[-1]
    assert janela.acao_no_edificio("Comparar com o principal", v1.id)
    assert any("removido" in d for d in vistas[0])
    assert janela.acao_no_edificio("Tornar principal", v1.id)
    assert v1.variante_de == "" and ed.variante_de == v1.id
    janela.pilha_configuracoes.undo()
    assert v1.variante_de == ed.id and ed.variante_de == ""
    # «Edifício novo» continua independente
    janela.pedir_modo_duplicar = lambda e: ("novo", "")
    assert janela.acao_no_edificio("Duplicar edifício", ed.id)
    assert projeto.edificios[-1].variante_de == ""


def test_apagar_principal_com_variantes_passa_o_lugar_a_primeira(qtbot):
    janela, ed = _janela(qtbot)
    projeto = janela.projeto
    janela.pedir_modo_duplicar = lambda e: ("variante", "a")
    janela.acao_no_edificio("Duplicar edifício", ed.id)
    janela.acao_no_edificio("Duplicar edifício", ed.id)
    v1, v2 = projeto.edificios[1:]
    janela.confirmar_apagar_edificio = lambda e: True
    assert janela.acao_no_edificio("Apagar edifício", ed.id)
    assert projeto.edificios == [v1, v2] and v1.variante_de == "" and v2.variante_de == v1.id
    janela.pilha_configuracoes.undo()
    assert projeto.edificios[0] is ed and v1.variante_de == ed.id and v2.variante_de == ed.id
