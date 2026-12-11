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
from PySide6.QtWidgets import QApplication, QProgressDialog, QWidget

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


class _SemEntrada(QObject):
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

    def __init__(self) -> None:
        super().__init__()
        self.apertados = QApplication.mouseButtons()      # os que já estavam apertados podem ser soltos
        self.barrados = 0

    def eventFilter(self, _alvo, evento) -> bool:  # noqa: N802 (nome do Qt)
        tipo = evento.type()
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
             janela: bool = True):
    """`funcao()` numa linha própria; devolve o que ela devolver ou levanta o que ela levantar. `titulo`: o da janela
    de andamento (04/12/2026: «Salvar projeto», «Exportar IFC»...). Com `com_aviso` (Q.5h5, cálculos de minutos), a
    função é chamada como `funcao(aviso)`, e `aviso(feitos, total, texto)` atualiza o texto e a barra da janela
    (total 0: barra indeterminada). Sem `janela` (IU.F24), quem chama já mostra a sua (`andamento_passos`): a tela
    responde do mesmo jeito, sem uma segunda janela de andamento."""
    # a coleta de lixo do Python roda na linha que aloca: na outra linha ela destruiria janelas e objetos do Qt já
    # soltos (o Qt só os destrói na linha da interface) e o programa cai (queda achada nos testes, 27/11/2026). Coleta
    # aqui antes, fica parada durante o cálculo e volta depois, de novo nesta linha (`estructo_ui.coleta_lixo`; no
    # programa a automática já fica desligada o tempo todo e a coleta é sempre desta linha).
    global em_curso
    em_curso += 1
    try:
        with coleta_lixo.sem_coleta_automatica():
            return _executar(funcao, texto, pai, titulo, com_aviso, janela)
    finally:
        em_curso -= 1


def _executar(funcao, texto, pai, titulo="Calculando", com_aviso=False, mostrar=True):
    janela = QProgressDialog(texto, "", 0, 0, pai)
    ponte = None
    if com_aviso:
        ponte = _Ponte()

        def mostrar(feitos, total, txt):
            janela.setMaximum(max(total, 0))
            janela.setValue(min(feitos, total) if total > 0 else 0)
            if txt:
                janela.setLabelText(txt)
        ponte.aviso.connect(mostrar, Qt.ConnectionType.QueuedConnection)
        f0 = funcao
        funcao = lambda: f0(lambda feitos=0, total=0, texto="": ponte.aviso.emit(int(feitos or 0), int(total or 0),
                                                                                    str(texto or "")))
    linha = _Linha(funcao)
    laco = QEventLoop()
    janela.setObjectName("andamentoSegundoPlano")
    janela.setWindowTitle(titulo)
    janela.setCancelButton(None)                   # o cálculo é curto e não tem ponto de parada
    janela.setWindowModality(Qt.WindowModality.ApplicationModal)
    janela.setMinimumDuration(ATRASO_DA_JANELA_MS if mostrar else 2**31 - 1)
    linha.finished.connect(laco.quit, Qt.ConnectionType.QueuedConnection)   # o quit chega dentro do exec
    app = QApplication.instance()
    sem_entrada = _SemEntrada() if app is not None else None
    if sem_entrada is not None:
        app.installEventFilter(sem_entrada)        # IU.F44: a tela não aceita edição enquanto a linha lê o modelo
    try:
        linha.start()
        if not linha.isFinished():
            janela.setValue(0)                     # arma o atraso de `minimumDuration`
            laco.exec()
        linha.wait()
    finally:
        if sem_entrada is not None:
            app.removeEventFilter(sem_entrada)
    if ponte is not None:
        ponte.aviso.disconnect()                   # avisos ainda na fila não chegam à janela que vai ser destruída
    janela.reset()
    janela.close()
    janela.deleteLater()
    if linha.erro is not None:
        raise linha.erro
    return linha.resultado
