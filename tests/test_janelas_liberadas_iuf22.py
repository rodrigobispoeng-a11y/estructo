"""IU.F22 (06/12/2026): janela de diálogo criada e fechada dentro de um comando sai da memória quando o comando acaba;
a que fica guardada num atributo ou continua aberta (janela solta) não é tocada."""
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication, QDialog

from estructo_ui.comandos import Comando
from estructo_ui.janela_principal import JanelaPrincipal


def _vivas(j):
    return [w for w in j.findChildren(QDialog) if type(w) is QDialog]


def test_dialogo_fechado_no_comando_e_liberado_e_o_guardado_fica(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    nomes = []

    def abrir_e_fechar():
        d = QDialog(j)
        d.setObjectName(f"temporaria{len(nomes)}")
        nomes.append(d.objectName())
        d.show()
        d.reject()                       # o exec() já voltou: escondida, ninguém guarda

    def guardar():
        d = j._dialogo_guardado = QDialog(j)
        d.setObjectName("guardada")
        d.show()
        d.hide()

    def soltar():
        d = QDialog(j)
        d.setObjectName("solta")
        d.show()                         # janela solta continua aberta depois do comando

    for cid, f in (("teste.iuf22_temp", abrir_e_fechar), ("teste.iuf22_guarda", guardar),
                   ("teste.iuf22_solta", soltar)):
        j.registro.registrar(Comando(cid, cid, ""))
        j.registro.definir_acao(cid, f)
    for _ in range(3):
        j.registro.executar("teste.iuf22_temp")
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)   # deleteLater
    j.registro.executar("teste.iuf22_guarda")
    j.registro.executar("teste.iuf22_solta")
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    restantes = {w.objectName() for w in _vivas(j)}
    assert restantes == {"guardada", "solta"}
    # a solta escondida depois (seleção na planta) nasceu num comando anterior: fica
    j.findChild(QDialog, "solta").hide()
    j.registro.executar("teste.iuf22_temp")
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    j.registro.executar("teste.iuf22_temp")
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert {w.objectName() for w in _vivas(j)} == {"guardada", "solta"}


def test_janela_guardada_fica_com_a_principal_congelada_pelo_coletor(qtbot):
    """16/12/2026 (Eng. Rodrigo: «Consistência da planta» dava «Internal C++ object (QListWidget) already deleted»).
    O `coleta_lixo` congela a janela principal (`gc.freeze`) e o `gc.get_referrers` não enxerga a geração permanente:
    a janela da consistência, aberta pelo «!» da barra de estado, fechada e guardada em `janela_consistencia` para ser
    reaberta, era apagada no comando seguinte. Agora fica viva e o botão a reabre (a mesma janela)."""
    import gc

    import shiboken6

    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.registro.registrar(Comando("teste.iuf22_nada", "nada", ""))
    j.registro.definir_acao("teste.iuf22_nada", lambda: None)
    j.registro.registrar(Comando("teste.iuf22_temp2", "temp", ""))
    j.registro.definir_acao("teste.iuf22_temp2", lambda: QDialog(j).reject())
    gc.collect()
    gc.freeze()                                   # como o coleta_lixo.instalar e o congelar_projetos do app.py
    try:
        for _ in range(2):
            j.botao_ocorrencias.click()           # abre fora de comando
            janela = j.janela_consistencia
            janela.close()
            j.registro.executar("teste.iuf22_nada")
            QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            assert shiboken6.isValid(janela) and shiboken6.isValid(janela.lista)
            j.registro.executar("modelagem.consistencia")       # sem projeto: só o aviso na barra
            j.alternar_janela_consistencia()
            assert j.janela_consistencia is janela and janela.isVisible()
            j.alternar_janela_consistencia()
            assert not janela.isVisible()
        # a temporária (ninguém guarda) continua saindo com a principal congelada
        j.registro.executar("teste.iuf22_temp2")
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert _vivas(j) == []
    finally:
        gc.unfreeze()
