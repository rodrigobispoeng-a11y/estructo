"""Cálculo curto fora da linha da interface, com a tela respondendo (revisão do editor de armaduras, 27/11/2026).

«Verifique a otimização do editor, de forma que não ocorram travamentos nem delays» (Eng. Rodrigo, 27/11/2026): o
«Refazer pelo cálculo» de um detalhe resolve a grelha do pavimento (alguns segundos). Ele roda numa `QThread`; a linha
da interface espera num laço de eventos próprio, com uma janela modal de andamento (barra indeterminada), de modo que
a tela redesenha e não fica «Não respondendo», e o modelo não se edita enquanto o cálculo o lê (regra de 22/11/2026,
#567: nada de cálculo na linha da interface). Para quem chama, a função continua síncrona: devolve o resultado ou
levanta a exceção do cálculo.
"""
from __future__ import annotations

from PySide6.QtCore import QEventLoop, Qt, QThread
from PySide6.QtWidgets import QProgressDialog, QWidget

from estructo_ui import coleta_lixo

# abaixo disto a janela de andamento nem aparece (evita piscar nos cálculos rápidos)
ATRASO_DA_JANELA_MS = 400
PILHA = 64 * 1024 * 1024
# quantos trabalhos estão rodando agora (04/12/2026): o salvamento automático e a cópia de recuperação esperam, mesmo
# nos primeiros instantes em que a janela de andamento ainda não apareceu
em_curso = 0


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


def executar(funcao, texto: str, pai: QWidget | None = None, titulo: str = "Calculando"):
    """`funcao()` numa linha própria; devolve o que ela devolver ou levanta o que ela levantar. `titulo`: o da janela
    de andamento (04/12/2026: «Salvar projeto», «Exportar IFC»...)."""
    # a coleta de lixo do Python roda na linha que aloca: na outra linha ela destruiria janelas e objetos do Qt já
    # soltos (o Qt só os destrói na linha da interface) e o programa cai (queda achada nos testes, 27/11/2026). Coleta
    # aqui antes, fica parada durante o cálculo e volta depois, de novo nesta linha (`estructo_ui.coleta_lixo`; no
    # programa a automática já fica desligada o tempo todo e a coleta é sempre desta linha).
    global em_curso
    em_curso += 1
    try:
        with coleta_lixo.sem_coleta_automatica():
            return _executar(funcao, texto, pai, titulo)
    finally:
        em_curso -= 1


def _executar(funcao, texto, pai, titulo="Calculando"):
    linha = _Linha(funcao)
    laco = QEventLoop()
    janela = QProgressDialog(texto, "", 0, 0, pai)
    janela.setObjectName("andamentoSegundoPlano")
    janela.setWindowTitle(titulo)
    janela.setCancelButton(None)                   # o cálculo é curto e não tem ponto de parada
    janela.setWindowModality(Qt.WindowModality.ApplicationModal)
    janela.setMinimumDuration(ATRASO_DA_JANELA_MS)
    linha.finished.connect(laco.quit, Qt.ConnectionType.QueuedConnection)   # o quit chega dentro do exec
    linha.start()
    if not linha.isFinished():
        janela.setValue(0)                         # arma o atraso de `minimumDuration`
        laco.exec()
    linha.wait()
    janela.reset()
    janela.close()
    janela.deleteLater()
    if linha.erro is not None:
        raise linha.erro
    return linha.resultado
