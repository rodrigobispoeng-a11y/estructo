"""Janela de andamento do processamento global (pedido do Eng. Rodrigo, 22/11/2026).

«Ao clicar em calcular ou nos botões verificar, o programa trava» e «o dimensionamento do edifício sempre deve passar
pelo processamento global; quero uma janela de progresso e andamento». O cálculo (`estructo.execucao_global.executar`)
roda numa linha de execução própria (`QThread`), fora da linha da interface: a tela continua respondendo, a janela
mostra os passos (○ a rodar, ✱ rodando, ✓ pronto, ✗ com erro), a barra de progresso do passo e do total, o tempo
decorrido e o registro do que já foi feito. «Cancelar» pede a parada no próximo ponto de checagem (entre plantas e a
cada lance de pilar); o que já ficou pronto volta para a janela principal e a janela fecha sozinha (CN.1, 16/12/2026).

A janela é modal: durante o processamento o modelo não se edita (o cálculo lê o modelo na outra linha). Ao terminar,
fecha sozinha quando «Fechar ao terminar» está marcado (padrão, lembrado entre sessões) e tudo fechou sem erro;
senão fica aberta com o resumo até o usuário clicar em Fechar.
"""
from __future__ import annotations

import time

from PySide6.QtCore import QSettings, Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QProgressBar,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo import execucao_global as eg
from estructo_ui import coleta_lixo
from estructo_ui.janelas.em_segundo_plano import PILHA

SIMBOLO = {"espera": "○", "rodando": "✱", "ok": "✓", "erro": "✗", "pulado": "–"}
CHAVE_FECHAR = "processamento/fechar_ao_terminar"


class LinhaDoCalculo(QThread):
    """Roda `executar` fora da linha da interface; o andamento e o resultado voltam por sinais (fila do Qt)."""
    andamento = Signal(object)          # eg.Andamento
    pronto = Signal(object)             # eg.ResultadoGlobal
    falhou = Signal(str)

    def __init__(self, projeto, edificio, grupos, processos: int = 1, pai=None, detalhar: bool = False,
                 pavimento: str = "") -> None:
        super().__init__(pai)
        self.projeto, self.edificio, self.grupos, self.processos = projeto, edificio, tuple(grupos), processos
        self.detalhar, self.pavimento = detalhar, pavimento
        self.pedido_cancelar = False
        # pilha folgada como em `em_segundo_plano`: cópias profundas e grelhas são recursivas e a pilha padrão de uma
        # linha secundária no Windows é de 1 MB (estouro = queda sem mensagem)
        self.setStackSize(PILHA)

    def run(self) -> None:
        try:
            r = eg.executar(self.projeto, self.edificio, self.grupos, aviso=self.andamento.emit,
                            cancelar=lambda: self.pedido_cancelar, processos=self.processos,
                            detalhar=self.detalhar, pavimento=self.pavimento)
        except Exception as erro:   # noqa: BLE001 (erro inesperado não pode matar o programa sem aviso)
            self.falhou.emit(f"{type(erro).__name__}: {erro}")
            return
        self.pronto.emit(r)


class JanelaAndamento(QDialog):
    def __init__(self, projeto, edificio, grupos, pai: QWidget | None = None, processos: int = 1,
                 titulo: str = "Processamento global", configuracoes: QSettings | None = None,
                 detalhar: bool = False, pavimento: str = "") -> None:
        super().__init__(pai)
        self.setObjectName("janelaAndamento")
        self._nome = "Processamento do pavimento" if pavimento else "Processamento global"
        self.setWindowTitle(f"{titulo} — {edificio.nome}")
        self.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)
        self.resize(640, 520)
        self.configuracoes = configuracoes if configuracoes is not None else QSettings()
        self.resultado: eg.ResultadoGlobal | None = None
        self.erro_inesperado = ""
        self.passos = eg.passos_do_plano(edificio, grupos, detalhar, eg.trrf_do_projeto(projeto))
        self._estado = {p: "espera" for p in self.passos}
        self._inicio = time.monotonic()
        self._fim: float | None = None
        coluna = QVBoxLayout(self)

        self.lista_passos = QTreeWidget()
        self.lista_passos.setObjectName("passosAndamento")
        self.lista_passos.setHeaderLabels(("", "Passo", "Situação", "Tempo"))
        self.lista_passos.setRootIsDecorated(False)
        self.lista_passos.setSelectionMode(QTreeWidget.SelectionMode.NoSelection)
        self._itens: dict[str, QTreeWidgetItem] = {}
        for p in self.passos:
            item = QTreeWidgetItem(("○", eg.TITULOS[p], "a rodar", ""))
            self.lista_passos.addTopLevelItem(item)
            self._itens[p] = item
        for k in range(4):
            self.lista_passos.resizeColumnToContents(k)
        self.lista_passos.setColumnWidth(1, 200)
        self.lista_passos.setMaximumHeight(36 + 26 * max(len(self.passos), 1))
        coluna.addWidget(self.lista_passos)

        self.texto = QLabel("Preparando…")
        self.texto.setObjectName("textoAndamento")
        self.texto.setWordWrap(True)
        coluna.addWidget(self.texto)
        self.barra_passo = QProgressBar()
        self.barra_passo.setObjectName("barraPasso")
        self.barra_passo.setRange(0, 0)            # indeterminada até o passo dizer quantos itens tem
        coluna.addWidget(self.barra_passo)
        linha_total = QHBoxLayout()
        linha_total.addWidget(QLabel("Total"))
        self.barra_total = QProgressBar()
        self.barra_total.setObjectName("barraTotal")
        self.barra_total.setRange(0, max(len(self.passos), 1) * 100)
        self.barra_total.setValue(0)
        linha_total.addWidget(self.barra_total, 1)
        self.tempo = QLabel("0:00")
        self.tempo.setObjectName("tempoAndamento")
        linha_total.addWidget(self.tempo)
        coluna.addLayout(linha_total)

        self.registro = QListWidget()
        self.registro.setObjectName("registroAndamento")
        coluna.addWidget(self.registro, 1)

        rodape = QHBoxLayout()
        self.fechar_ao_terminar = QCheckBox("Fechar ao terminar sem erros")
        self.fechar_ao_terminar.setObjectName("fecharAoTerminar")
        self.fechar_ao_terminar.setChecked(self.configuracoes.value(CHAVE_FECHAR, True, type=bool))
        self.fechar_ao_terminar.toggled.connect(lambda v: self.configuracoes.setValue(CHAVE_FECHAR, bool(v)))
        rodape.addWidget(self.fechar_ao_terminar)
        rodape.addStretch(1)
        self.botao_cancelar = QPushButton("Cancelar")
        self.botao_cancelar.setObjectName("cancelarAndamento")
        self.botao_fechar = QPushButton("Fechar")
        self.botao_fechar.setObjectName("fecharAndamento")
        self.botao_fechar.setProperty("papel", "principal")
        self.botao_fechar.setEnabled(False)
        rodape.addWidget(self.botao_cancelar)
        rodape.addWidget(self.botao_fechar)
        coluna.addLayout(rodape)
        self.botao_cancelar.clicked.connect(self.cancelar)
        self.botao_fechar.clicked.connect(self.accept)

        self.relogio = QTimer(self)
        self.relogio.setInterval(500)
        self.relogio.timeout.connect(self._atualizar_tempo)
        self.relogio.timeout.connect(coleta_lixo.coletar_se_preciso)
        self.linha = LinhaDoCalculo(projeto, edificio, grupos, processos, self, detalhar=detalhar,
                                    pavimento=pavimento)
        self.linha.andamento.connect(self._ao_andar)
        self.linha.pronto.connect(self._ao_terminar)
        self.linha.falhou.connect(self._ao_falhar)

    # --- execução -------------------------------------------------------------------------------
    def iniciar(self) -> None:
        self._inicio = time.monotonic()
        if not self.passos:
            self._ao_terminar(eg.ResultadoGlobal(()))
            return
        n = self.linha.processos
        self.registro.addItem(f"{self._nome} iniciado: " + ", ".join(eg.TITULOS[p] for p in self.passos)
                              + f" ({n} processador{'es' if n > 1 else ''})")
        self.relogio.start()
        self.linha.start()

    def exec(self) -> int:
        # estabilidade (28/11/2026): com o cálculo na outra linha, a coleta automática do Python não pode rodar lá
        # (desfaria ciclos com objetos do Qt fora da linha deles e o programa cai); ela fica parada durante o
        # processamento e o relógio da janela coleta aqui, na linha da interface (`estructo_ui.coleta_lixo`)
        QTimer.singleShot(0, self.iniciar)
        with coleta_lixo.sem_coleta_automatica():
            return super().exec()

    def executar_aqui(self) -> int:
        """O mesmo processamento na linha atual, sem laço de eventos próprio (testes: `exec` trocado por este nas
        fixtures). A janela recebe o andamento e o resultado pelos mesmos métodos."""
        self._inicio = time.monotonic()
        if self.passos:
            self.linha.run()
        else:
            self._ao_terminar(eg.ResultadoGlobal(()))
        return 1

    def cancelar(self) -> None:
        if self.linha.isRunning():
            self.linha.pedido_cancelar = True
            self.botao_cancelar.setEnabled(False)
            self.botao_cancelar.setText("Cancelando…")
            self.texto.setText("Cancelando: o passo em curso para no próximo ponto de checagem…")
            self.registro.addItem("Cancelamento pedido pelo usuário")

    def reject(self) -> None:       # Esc: cancela; só fecha depois que a linha do cálculo terminar
        if self.linha.isRunning():
            self.cancelar()
            return
        super().reject()

    def closeEvent(self, evento) -> None:
        if self.linha.isRunning():
            self.cancelar()
            evento.ignore()
            return
        super().closeEvent(evento)

    # --- andamento ------------------------------------------------------------------------------
    def _ao_andar(self, a: eg.Andamento) -> None:
        if a.passo not in self._itens:
            return
        item = self._itens[a.passo]
        k = self.passos.index(a.passo)
        if a.estado == "rodando":
            self._estado[a.passo] = "rodando"
            item.setText(0, SIMBOLO["rodando"])
            item.setText(2, f"{a.feitos} de {a.total}" if a.total else "rodando")
            self.texto.setText(a.texto)
            if a.fracao is not None:
                self.barra_passo.setRange(0, 1000)
                self.barra_passo.setValue(round(1000 * a.fracao))
                self.barra_total.setValue(k * 100 + round(100 * a.fracao))
            elif a.total:
                self.barra_passo.setRange(0, a.total)
                self.barra_passo.setValue(a.feitos)
                self.barra_total.setValue(k * 100 + int(100 * a.feitos / a.total))
            else:
                self.barra_passo.setRange(0, 0)
                self.barra_total.setValue(k * 100)
            return
        self._estado[a.passo] = a.estado
        item.setText(0, SIMBOLO[a.estado])
        item.setText(2, "concluído" if a.estado == "ok" else a.texto[:80])
        if a.estado == "erro":
            for col in range(4):
                item.setForeground(col, Qt.GlobalColor.red)
            item.setToolTip(2, a.texto)
        self.barra_total.setValue((k + 1) * 100)
        self.barra_passo.setRange(0, 1)
        self.barra_passo.setValue(1)
        self.registro.addItem(f"{eg.TITULOS[a.passo]}: {a.texto}")
        self.registro.scrollToBottom()

    def _ao_terminar(self, r: eg.ResultadoGlobal) -> None:
        self.resultado = r
        self._fim = time.monotonic()
        self.relogio.stop()
        self._atualizar_tempo()
        for p, seg in r.duracao.items():
            if p in self._itens:
                self._itens[p].setText(3, _tempo(seg))
        for p, item in self._itens.items():
            if self._estado[p] in ("espera", "rodando"):
                item.setText(0, SIMBOLO["pulado"])
                item.setText(2, "cancelado" if r.cancelado else "não rodou")
        if r.cancelado:
            resumo = "Processamento cancelado; o que já estava pronto foi mantido."
        elif r.ok:
            resumo = f"{self._nome} concluído."
        else:
            n = len(r.erros) + len(r.erros_vigas)
            resumo = f"{self._nome} concluído com {n} erro(s); veja os passos marcados com ✗."
        self.texto.setText(resumo)
        self.registro.addItem(resumo)
        self.registro.scrollToBottom()
        self.barra_passo.setRange(0, 1)
        self.barra_passo.setValue(1)
        if not r.cancelado:
            self.barra_total.setValue(self.barra_total.maximum())
        self.botao_cancelar.setEnabled(False)
        self.botao_cancelar.setText("Cancelar")
        self.botao_fechar.setEnabled(True)
        self.botao_fechar.setFocus()
        if r.cancelado:
            # CN.1 (decisão do Eng. Rodrigo, 16/12/2026, «Fechar sozinha ao cancelar»): quem cancela quer sair; a
            # janela fecha assim que o cálculo para, e o que já estava pronto segue para a janela principal
            QTimer.singleShot(300, self, self.accept)
        elif r.ok and self.fechar_ao_terminar.isChecked():
            QTimer.singleShot(600, self.accept)

    def _ao_falhar(self, mensagem: str) -> None:
        self.erro_inesperado = mensagem
        self._ao_terminar(eg.ResultadoGlobal(self.passos, erros={"": mensagem}))
        self.registro.addItem(f"Erro inesperado: {mensagem}")

    def _atualizar_tempo(self) -> None:
        fim = self._fim if self._fim is not None else time.monotonic()
        self.tempo.setText(_tempo(fim - self._inicio))


def _tempo(segundos: float) -> str:
    s = round(segundos)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"
