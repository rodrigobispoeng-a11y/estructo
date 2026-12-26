"""FR.3b1: ação local na borda (procedimento França 9074, D-1163) no painel Propriedades da viga."""
from estructo.modelo import elementos as el
from estructo_ui.inspector import Inspector
from estructo_ui.janelas import elementos as jel


def test_painel_da_viga_tem_o_grupo_acoes_na_borda(qtbot):
    i = Inspector()
    qtbot.addWidget(i)
    i.show()
    v = el.Viga(nome="V7", b=0.19, h=0.90, acao_local="Gancho de fachada", acao_local_inversao=0.60)
    i.mostrar(jel.DESCRICAO_VIGA, [jel.AtributosViga(v)], "V7")
    assert "Ações na borda" in i.grupos
    assert i.campos["acao_local"].currentText() == "Gancho de fachada"
    assert i.campos["acao_local_inversao"].editor.text().replace(",", ".") in ("60", "60.0")
    opcoes = [i.campos["acao_local"].itemText(k) for k in range(i.campos["acao_local"].count())]
    assert opcoes == list(el.ACOES_LOCAIS_VIGA)
