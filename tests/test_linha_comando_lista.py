"""Pedido do Eng. Rodrigo (11/11/2026): ao digitar na linha de comando abre uma lista suspensa com os comandos que
começam pelo texto (M → Mover, Mirror/Espelhar, Modificar, Malha de eixos…); a primeira opção é sempre a do acelerador
(a abreviatura digitada)."""
from PySide6.QtCore import Qt


def _janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.show()
    qtbot.waitExposed(janela)
    return janela


def test_sugestoes_comecam_pelo_acelerador(qtbot):
    janela = _janela(qtbot)
    ids = [c.id for c, _r in janela.registro.sugestoes("M", so_implementados=False)]
    assert ids[0] == "editar.mover"                             # M é o acelerador do Mover
    for esperado in ("editar.espelhar", "comando.modificar", "desenho.malha_eixos"):
        assert esperado in ids
    assert len(ids) == len(set(ids))
    rotulos = dict((c.id, r) for c, r in janela.registro.sugestoes("M", so_implementados=False))
    assert "Mirror" in rotulos["editar.espelhar"]               # o nome em inglês entra na lista (como no AutoCAD)
    assert janela.registro.sugestoes("la", so_implementados=False)[0][0].id == "modelagem.laje"   # LA → Laje
    assert janela.registro.sugestoes("L", so_implementados=False)[0][0].id == "desenho.linha"
    assert janela.registro.sugestoes("malha", so_implementados=False)[0][0].id == "desenho.malha_eixos"
    assert janela.registro.sugestoes("", so_implementados=False) == []
    # só os comandos que a janela sabe executar, quando pedido
    assert all(janela.registro.implementado(c.id) for c, _r in janela.registro.sugestoes("M"))


def test_lista_suspensa_na_linha_de_comando(qtbot):
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio
    from estructo.modelo.pre_moldado import METALICA
    from estructo_ui.comandos import normalizar
    janela = _janela(qtbot)
    projeto = Projeto(obra=Obra("X", autores=["A"]))           # IU.RM1: os comandos de aço só existem no edifício metálico
    adicionar_edificio(projeto, Edificio(nome="A", uso="Residencial", tipo_estrutura=METALICA,
                                         pavimentos=[Pavimento("Fundação", 0.0, 1.0, "Fundação")]))
    janela.definir_projeto(projeto)
    linha = janela.linha_comando
    linha.setFocus()
    qtbot.keyClicks(linha, "M")
    popup = janela.completador_comando.popup()
    qtbot.waitUntil(popup.isVisible)
    modelo = popup.model()
    assert modelo.rowCount() >= 3
    assert modelo.index(0, 0).data(Qt.ItemDataRole.UserRole) == "editar.mover"
    assert popup.currentIndex().row() == 0                     # Enter direto pega a primeira (o acelerador)
    qtbot.keyClicks(linha, "a")                                # "Ma": a lista acompanha o texto, também sem o acento
    assert any(modelo.index(i, 0).data(Qt.ItemDataRole.UserRole) == "metalica.maos_francesas" for i in range(modelo.rowCount()))
    assert all("ma" in normalizar(modelo.index(i, 0).data()) for i in range(modelo.rowCount()))
    linha.clear()
    assert not popup.isVisible()
    # escolher na lista executa o comando
    vistos = []
    janela.registro.executado.connect(vistos.append)
    qtbot.keyClicks(linha, "PL")
    qtbot.waitUntil(popup.isVisible)
    assert popup.model().index(0, 0).data(Qt.ItemDataRole.UserRole) == "desenho.polilinha"
    qtbot.keyClick(popup, Qt.Key.Key_Return)
    assert vistos and vistos[-1] == "desenho.polilinha" and linha.text() == ""
