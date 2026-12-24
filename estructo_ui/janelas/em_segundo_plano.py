"""Cálculo curto fora da linha da interface, com a tela respondendo (revisão do editor de armaduras, 27/11/2026).

«Verifique a otimização do editor, de forma que não ocorram travamentos nem delays» (Eng. Rodrigo, 27/11/2026): o
«Refazer pelo cálculo» de um detalhe resolve a grelha do pavimento (alguns segundos). Ele roda numa `QThread`; a linha
da interface espera num laço de eventos próprio, com uma janela modal de andamento (barra indeterminada), de modo que
a tela redesenha e não fica «Não respondendo», e o modelo não se edita enquanto o cálculo o lê (regra de 22/11/2026,
#567: nada de cálculo na linha da interface). Para quem chama, a função continua síncrona: devolve o resultado ou
levanta a exceção do cálculo.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QEventLoop, QObject, Qt, QThread, Signal
from PySide6.QtWidgets import QApplication, QProgressDialog, QPushButton, QWidget

from estructo_ui import coleta_lixo

# abaixo disto a janela de andamento nem aparece (evita piscar nos cálculos rápidos)
ATRASO_DA_JANELA_MS = 400
PILHA = 64 * 1024 * 1024
# quantos trabalhos estão rodando agora (04/12/2026): o salvamento automático e a cópia de recuperação esperam, mesmo
# nos primeiros instantes em que a janela de andamento ainda não apareceu
em_curso = 0


class _Ponte(QObject):
    """Leva o aviso do cálculo (outra linha) até a janela de andamento (linha da interface), por sinal enfileirado."""
    aviso = Signal(int, int, str)


class SemFecharPeloSistema(QObject):
    """CN.1 (16/12/2026): barra o fechamento vindo do sistema (X da janela, Alt+F4) enquanto um trabalho prende a tela.
    O Qt não o trata como entrada do usuário: ele passava pelo filtro dos cliques e pelo `ExcludeUserInputEvents` e
    rodava o Cancelar da janela (e a pergunta «Descartar?») dentro do laço de espera do trabalho. O `close()` do próprio
    programa passa."""

    def __init__(self) -> None:
        super().__init__()
        self.fechar_barrados = 0

    def eventFilter(self, _alvo, evento) -> bool:  # noqa: N802 (nome do Qt)
        if evento.type() == QEvent.Type.Close and evento.spontaneous():
            evento.ignore()
            self.fechar_barrados += 1
            return True
        return False


class _SemEntrada(SemFecharPeloSistema):
    """IU.F44 (11/12/2026): nenhuma entrada do usuário (teclado, mouse, roda, toque, menu de contexto, soltar arrastado)
    chega à tela enquanto a linha do cálculo roda, desde o primeiro instante. A janela modal de andamento só aparece
    depois de `ATRASO_DA_JANELA_MS`; antes, um clique ou atalho editava o modelo enquanto o cálculo (ou o texto do
    Ctrl+S) o lia, e o salvar marcava como salvo o que não foi gravado. A tela segue redesenhando. Só passa o soltar de
    um botão que já estava apertado quando o cálculo começou (o arrasto em curso termina direito)."""

    BLOQUEADOS = frozenset({
        QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease, QEvent.Type.MouseButtonDblClick,
        QEvent.Type.Wheel, QEvent.Type.KeyPress, QEvent.Type.KeyRelease, QEvent.Type.ShortcutOverride,
        QEvent.Type.Shortcut, QEvent.Type.ContextMenu, QEvent.Type.TouchBegin, QEvent.Type.TouchUpdate,
        QEvent.Type.TouchEnd, QEvent.Type.TabletPress, QEvent.Type.TabletRelease, QEvent.Type.DragEnter,
        QEvent.Type.DragMove, QEvent.Type.Drop, QEvent.Type.NativeGesture, QEvent.Type.Gesture})

    def __init__(self, livre: QWidget | None = None) -> None:
        super().__init__()
        self.livre = livre                                # a janela de andamento com «Cancelar» (NLFG.2) aceita entrada
        self.apertados = QApplication.mouseButtons()      # os que já estavam apertados podem ser soltos
        self.barrados = 0

    def eventFilter(self, alvo, evento) -> bool:  # noqa: N802 (nome do Qt)
        tipo = evento.type()
        if self.livre is not None and (alvo is self.livre or alvo is self.livre.windowHandle() or (
                isinstance(alvo, QWidget) and self.livre.isAncestorOf(alvo))):
            return tipo == QEvent.Type.Close and super().eventFilter(alvo, evento)
        if tipo == QEvent.Type.Close:
            # CN.1 (16/12/2026, «ao clicar em Cancelar no editor de armaduras ou numa calculadora, às vezes o programa
            # trava e não fecha»): o X da janela passava e rodava o Cancelar DENTRO do laço de espera do cálculo; o
            # editor perguntava «Descartar as mudanças?», a pergunta ficava sob a janela de andamento e sem aceitar
            # clique (este filtro), e o laço do cálculo não voltava mais. Fica barrado como os cliques.
            return super().eventFilter(alvo, evento)
        if tipo not in self.BLOQUEADOS:
            return False
        if tipo == QEvent.Type.MouseButtonRelease and evento.button() & self.apertados:
            self.apertados &= ~evento.button()
            return False
        self.barrados += 1
        return True


class _Linha(QThread):
    def __init__(self, funcao) -> None:
        super().__init__()
        # pilha folgada: a cópia profunda dos detalhes e a montagem da grelha são recursivas e a pilha padrão de uma
        # linha secundária é menor que a da principal (o Windows dá 1 MB)
        self.setStackSize(PILHA)
        self.funcao = funcao
        self.resultado = None
        self.erro: BaseException | None = None

    def run(self) -> None:
        try:
            self.resultado = self.funcao()
        except BaseException as erro:   # noqa: BLE001 (volta para a linha da interface, que a levanta)
            self.erro = erro


def executar(funcao, texto: str, pai: QWidget | None = None, titulo: str = "Calculando", com_aviso: bool = False,
             janela: bool = True, cancelavel: bool = False):
    """`funcao()` numa linha própria; devolve o que ela devolver ou levanta o que ela levantar. `titulo`: o da janela
    de andamento (04/12/2026: «Salvar projeto», «Exportar IFC»...). Com `com_aviso` (Q.5h5, cálculos de minutos), a
    função é chamada como `funcao(aviso)`, e `aviso(feitos, total, texto)` atualiza o texto e a barra da janela
    (total 0: barra indeterminada). Sem `janela` (IU.F24), quem chama já mostra a sua (`andamento_passos`): a tela
    responde do mesmo jeito, sem uma segunda janela de andamento. `cancelavel` (NLFG.2, com `com_aviso`): a janela tem o
    botão «Cancelar», e `aviso.cancelar()` diz ao cálculo se ele foi apertado; quem para é o cálculo, com a exceção dele."""
    # a coleta de lixo do Python roda na linha que aloca: na outra linha ela destruiria janelas e objetos do Qt já
    # soltos (o Qt só os destrói na linha da interface) e o programa cai (queda achada nos testes, 27/11/2026). Coleta
    # aqui antes, fica parada durante o cálculo e volta depois, de novo nesta linha (`estructo_ui.coleta_lixo`; no
    # programa a automática já fica desligada o tempo todo e a coleta é sempre desta linha).
    global em_curso
    em_curso += 1
    try:
        with coleta_lixo.sem_coleta_automatica():
            return _executar(funcao, texto, pai, titulo, com_aviso, janela, cancelavel)
    finally:
        em_curso -= 1


def _executar(funcao, texto, pai, titulo="Calculando", com_aviso=False, mostrar=True, cancelavel=False):
    janela = QProgressDialog(texto, "", 0, 0, pai)
    ponte = None
    if com_aviso:
        ponte = _Ponte()

        def mostrar_aviso(feitos, total, txt):   # (o nome `mostrar` é o do argumento: com aviso a janela sempre aparecia)
            janela.setMaximum(max(total, 0))
            janela.setValue(min(feitos, total) if total > 0 else 0)
            if txt:
                janela.setLabelText(txt)
        ponte.aviso.connect(mostrar_aviso, Qt.ConnectionType.QueuedConnection)
        f0, pedido = funcao, [False]

        def aviso(feitos=0, total=0, texto="") -> None:
            ponte.aviso.emit(int(feitos or 0), int(total or 0), "" if pedido[0] else str(texto or ""))
        aviso.cancelar = lambda: pedido[0]
        funcao = lambda: f0(aviso)
    linha = _Linha(funcao)
    laco = QEventLoop()
    janela.setObjectName("andamentoSegundoPlano")
    janela.setWindowTitle(titulo)
    if cancelavel and com_aviso:
        def cancelar() -> None:                    # o Qt esconde a janela no cancelar; ela fica até o cálculo parar
            pedido[0] = True
            botao.setEnabled(False)
            janela.setLabelText("Cancelando…")
            janela.show()
        botao = QPushButton("Cancelar")
        botao.setObjectName("cancelarSegundoPlano")
        janela.setCancelButton(botao)
        janela.canceled.connect(cancelar)
    else:
        janela.setCancelButton(None)               # o cálculo é curto e não tem ponto de parada
    janela.setWindowModality(Qt.WindowModality.ApplicationModal)
    janela.setMinimumDuration(ATRASO_DA_JANELA_MS if mostrar else 2**31 - 1)
    app = QApplication.instance()
    sem_entrada = _SemEntrada(janela if cancelavel else None) if app is not None else None

    solto = [False]

    def soltar() -> None:
        """Devolve a tela: tira o filtro da entrada, desliga os avisos e esconde a janela de andamento. Uma vez só."""
        if solto[0]:
            return
        solto[0] = True
        if sem_entrada is not None:
            app.removeEventFilter(sem_entrada)
        if ponte is not None:
            ponte.aviso.disconnect()               # aviso atrasado não mostra de novo a janela escondida
        if cancelavel and com_aviso:
            janela.canceled.disconnect()           # o fechar da janela também emite o cancelar
        janela.reset()                             # esconde a janela de andamento e para o relógio de mostrar

    def terminou() -> None:
        # CN.1 (16/12/2026): a tela se solta assim que a linha termina, não só quando o laço de espera volta. Se algo
        # abriu uma janela modal dentro do laço (uma pergunta), o laço só volta depois que ela for respondida: com a
        # janela de andamento por cima e a entrada barrada ela não tinha resposta e o programa ficava parado de vez.
        if not solto[0]:
            soltar()
            laco.quit()
    linha.finished.connect(terminou, Qt.ConnectionType.QueuedConnection)   # o quit chega dentro do exec
    if sem_entrada is not None:
        app.installEventFilter(sem_entrada)        # IU.F44: a tela não aceita edição enquanto a linha lê o modelo
    try:
        linha.start()
        if not linha.isFinished():
            janela.setValue(0)                     # arma o atraso de `minimumDuration`
            laco.exec()
        linha.wait()
    finally:
        soltar()                                   # o aviso de fim que chegar depois daqui não mexe em nada
    janela.close()
    janela.deleteLater()
    if linha.erro is not None:
        raise linha.erro
    return linha.resultado
