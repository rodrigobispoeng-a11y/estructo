"""IU.F22 (06/12/2026): janela de diálogo criada e fechada dentro de um comando sai da memória quando o comando acaba;
a que fica guardada num atributo ou continua aberta (janela solta) não é tocada."""
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication, QDialog

from estructo_ui.comandos import Comando
from estructo_ui.janela_principal import JanelaPrincipal


def _executar(j, cid):
    """O comando e, como com o engenheiro parado depois dele, a varredura adiada das janelas fechadas (JA.20)."""
    j.registro.executar(cid)
    j._varrer_janelas_adiadas(forcar=True)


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
        _executar(j, "teste.iuf22_temp")
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)   # deleteLater
    _executar(j, "teste.iuf22_guarda")
    _executar(j, "teste.iuf22_solta")
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    restantes = {w.objectName() for w in _vivas(j)}
    assert restantes == {"guardada", "solta"}
    # a solta escondida depois (seleção na planta) nasceu num comando anterior: fica
    j.findChild(QDialog, "solta").hide()
    _executar(j, "teste.iuf22_temp")
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    _executar(j, "teste.iuf22_temp")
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
            _executar(j, "teste.iuf22_nada")
            QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            assert shiboken6.isValid(janela) and shiboken6.isValid(janela.lista)
            _executar(j, "modelagem.consistencia")       # sem projeto: só o aviso na barra
            j.alternar_janela_consistencia()
            assert j.janela_consistencia is janela and janela.isVisible()
            j.alternar_janela_consistencia()
            assert not janela.isVisible()
        # a temporária (ninguém guarda) continua saindo com a principal congelada
        _executar(j, "teste.iuf22_temp2")
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert _vivas(j) == []
    finally:
        gc.unfreeze()


class _JanelaComClosure(QDialog):
    """Janela de comando típica: sinais dos botões ligados a closures que guardam a própria janela."""

    def __init__(self, pai):
        super().__init__(pai)
        from PySide6.QtWidgets import QPushButton
        b = QPushButton("ok", self)
        b.clicked.connect(lambda: self.accept())


def test_ja10_segunda_janela_livre_da_classe_sai_sem_varrer_o_heap(qtbot, monkeypatch):
    """JA.10 (20/12/2026): a varredura do `gc.get_referrers` (60–190 ms na OBRA-7) roda só na 1ª janela livre de cada
    classe; a seguinte, com a mesma assinatura (referências e filhos), sai sem varredura. Uma referência a mais (lista
    de outro objeto, inclusive congelada pelo coletor, que a varredura não vê) muda a assinatura: a janela fica."""
    import gc

    import shiboken6

    from estructo_ui import janela_principal as jp

    j = JanelaPrincipal()
    qtbot.addWidget(j)
    jp._ASSINATURA_LIVRE.pop(_JanelaComClosure, None)
    varreduras = []
    original = gc.get_referrers

    def contar(obj):                      # um argumento só: `*objs` faria uma tupla que guarda a janela
        varreduras.append(1)
        return original(obj)

    monkeypatch.setattr(gc, "get_referrers", contar)
    guardadas = []
    criadas = []

    def abrir_e_fechar():
        d = _JanelaComClosure(j)
        criadas.append(d)
        d.show()
        d.reject()
        criadas.remove(d)

    def abrir_e_guardar():
        d = _JanelaComClosure(j)
        guardadas.append(d)               # guardada fora da janela principal
        d.show()
        d.reject()

    for cid, f in (("teste.ja10_temp", abrir_e_fechar), ("teste.ja10_guarda", abrir_e_guardar)):
        j.registro.registrar(Comando(cid, cid, ""))
        j.registro.definir_acao(cid, f)

    _executar(j, "teste.ja10_temp")
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert len(varreduras) == 1 and j.findChildren(_JanelaComClosure) == []
    for _ in range(3):
        _executar(j, "teste.ja10_temp")
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert len(varreduras) == 1 and j.findChildren(_JanelaComClosure) == []      # sem varredura nova
    _executar(j, "teste.ja10_guarda")
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert len(varreduras) == 2 and shiboken6.isValid(guardadas[0])
    # guardada numa lista congelada (a varredura não a vê): a assinatura difere e a janela fica
    gc.collect()
    gc.freeze()
    try:
        guardadas.clear()
        _executar(j, "teste.ja10_guarda")
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert shiboken6.isValid(guardadas[0])
    finally:
        gc.unfreeze()


def test_ja20_varredura_sai_da_hora_de_fechar_e_espera_o_engenheiro_parado(qtbot, monkeypatch):
    """JA.20 (20/12/2026): a varredura do heap da 1ª janela livre de uma classe (~140 ms na OBRA-7) não roda mais no
    fim do comando que fechou a janela: a janela fica marcada e sai na varredura adiada, que só corre com o engenheiro
    parado há `CALMA_VARREDURA_S` (mexendo, ela se reagenda). A 2ª janela da classe sai na hora pela assinatura."""
    import gc

    from estructo import prioridade
    from estructo_ui import janela_principal as jp

    j = JanelaPrincipal()
    qtbot.addWidget(j)
    jp._ASSINATURA_LIVRE.pop(_JanelaComClosure, None)
    varreduras = []
    original = gc.get_referrers

    def contar(obj):
        varreduras.append(1)
        return original(obj)

    monkeypatch.setattr(gc, "get_referrers", contar)
    criadas = []

    def abrir_e_fechar():
        d = _JanelaComClosure(j)
        criadas.append(d)
        d.show()
        d.reject()
        criadas.remove(d)

    j.registro.registrar(Comando("teste.ja20_temp", "temp", ""))
    j.registro.definir_acao("teste.ja20_temp", abrir_e_fechar)
    j.registro.executar("teste.ja20_temp")
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert varreduras == [] and len(j.findChildren(_JanelaComClosure)) == 1      # nada na hora de fechar
    assert j._relogio_varredura.isActive()
    # o engenheiro mexendo: a varredura espera e se reagenda
    monkeypatch.setattr(prioridade, "segundos_sem_entrada", lambda agora=None: 0.1)
    j._relogio_varredura.stop()
    j._varrer_janelas_adiadas()
    assert varreduras == [] and j._relogio_varredura.isActive()
    # parado: varre, libera e guarda a assinatura
    monkeypatch.setattr(prioridade, "segundos_sem_entrada", lambda agora=None: 5.0)
    j._varrer_janelas_adiadas()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert len(varreduras) == 1 and j.findChildren(_JanelaComClosure) == []
    # a seguinte sai na hora, sem varredura
    j.registro.executar("teste.ja20_temp")
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert len(varreduras) == 1 and j.findChildren(_JanelaComClosure) == []
