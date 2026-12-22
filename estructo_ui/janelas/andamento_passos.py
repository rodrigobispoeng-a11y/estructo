"""Janela de andamento com barra de progresso para o que demora na linha da interface (pedido do Eng. Rodrigo,
04/12/2026).

«Tudo que precisar ter algum tipo de carregamento antes de apresentar o resultado deve ter uma tela de carregamento
com o progresso [...] porque senão o usuário fica sem entender e acha que o programa simplesmente travou.»

Para o trabalho que precisa ficar na linha da interface (monta vistas do Qt, como a planta de fôrmas da folha, ou
mexe no modelo aberto), a janela mostra o passo em curso e a barra (feitos/total). A cada aviso a tela é repintada
sem aceitar cliques nem teclas (`ExcludeUserInputEvents`): o usuário vê o andamento e não mexe no modelo no meio da
conta. Cálculo puro, sem Qt, continua indo para outra linha (`em_segundo_plano.executar`).

A janela só aparece se o trabalho passar de `ATRASO_MS` (nada pisca nas ações rápidas). O domínio recebe o aviso
como uma função comum `aviso(feitos, total, texto)`, sem importar Qt.

    with andamento(self, "Gerar detalhamento") as a:
        gf.gerar(..., aviso=a.avisar)
"""
from __future__ import annotations

import time
from contextlib import contextmanager

from PySide6.QtCore import QEventLoop, Qt
from PySide6.QtWidgets import QApplication, QProgressDialog, QWidget

ATRASO_MS = 300

# quantas janelas de andamento foram abertas (os testes de varredura conferem que o comando lento avisou)
avisos_recebidos = 0


class Andamento:
    def __init__(self, pai: QWidget | None, titulo: str, texto: str = "", total: int = 0,
                 atraso_ms: int = ATRASO_MS, relogio=time.monotonic) -> None:
        self.pai, self.titulo, self.atraso_s = pai, titulo, atraso_ms / 1000.0
        self.relogio = relogio
        self.inicio = relogio()
        self.janela: QProgressDialog | None = None
        self.texto, self.feitos, self.total = texto or titulo, 0, max(int(total), 0)
        self.passos: list[str] = []          # o que foi avisado (testes e registro)
        # CN.1 (16/12/2026): o X de uma janela (fechamento do sistema) não é entrada do usuário para o
        # `ExcludeUserInputEvents` e rodava o Cancelar dela no meio do trabalho; fica barrado até o fim
        from estructo_ui.janelas.em_segundo_plano import SemFecharPeloSistema
        self._app = QApplication.instance()
        self.sem_fechar = SemFecharPeloSistema() if self._app is not None else None
        if self.sem_fechar is not None:
            self._app.installEventFilter(self.sem_fechar)

    # --- o aviso que o domínio chama ------------------------------------------------------------------------------
    def avisar(self, feitos: int | None = None, total: int | None = None, texto: str | None = None) -> None:
        global avisos_recebidos
        avisos_recebidos += 1
        if total is not None:
            self.total = max(int(total), 0)
        if feitos is not None:
            self.feitos = max(int(feitos), 0)
        if texto:
            self.texto = texto
            if not self.passos or self.passos[-1] != texto:
                self.passos.append(texto)
        # com dois passos ou mais a janela abre já no primeiro (o aviso vem ANTES do passo, que pode ser o demorado);
        # um passo só espera o atraso, para não piscar
        if self.janela is None and (self.total >= 2 or self.relogio() - self.inicio >= self.atraso_s):
            self._abrir()
        if self.janela is not None:
            self._mostrar()

    def passo(self, texto: str) -> None:
        """Um passo a mais de `total` (o domínio que só conta passos)."""
        self.avisar(self.feitos + (1 if self.passos else 0), None, texto)

    # --- janela ---------------------------------------------------------------------------------------------------
    def _abrir(self) -> None:
        j = QProgressDialog(self.texto, "", 0, self.total, self.pai)
        j.setObjectName("andamentoPassos")
        j.setWindowTitle(self.titulo)
        j.setCancelButton(None)
        j.setWindowModality(Qt.WindowModality.ApplicationModal)
        j.setMinimumDuration(0)
        j.setAutoClose(False)
        j.setAutoReset(False)
        j.setMinimumWidth(460)
        self.janela = j
        j.show()

    def _mostrar(self) -> None:
        j = self.janela
        j.setMaximum(self.total)                 # total 0 = barra em movimento (sem contagem)
        j.setLabelText(self.texto)
        if self.total:
            j.setValue(min(self.feitos, self.total))
        QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)

    def fechar(self) -> None:
        if self.sem_fechar is not None:
            self._app.removeEventFilter(self.sem_fechar)
            self.sem_fechar = None
        if self.janela is not None:
            self.janela.close()
            self.janela.deleteLater()
            self.janela = None


@contextmanager
def andamento(pai: QWidget | None, titulo: str, texto: str = "", total: int = 0, atraso_ms: int = ATRASO_MS):
    a = Andamento(pai, titulo, texto, total, atraso_ms)
    try:
        yield a
    finally:
        a.fechar()
