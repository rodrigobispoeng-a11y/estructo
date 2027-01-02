"""Licença na abertura e com o programa aberto (D-920, D-923). `LicencaMixin`: métodos da `JanelaPrincipal`.

- `abrir_com_licenca`: o portão, chamado pelo `app.py` antes da janela principal. Sem licença nem teste valendo, pede para
  entrar e instalar; se a pessoa sai, o programa fecha.
- Com o programa aberto: confere a cada minuto e renova de minuto em minuto em segundo plano, o que também diz
  ao site que a licença está aberta aqui. Sem internet há 12 horas, a barra de
  estado mostra quanto falta para fechar; na última hora, um aviso. Terminou (24 horas, teste, bloqueio ou
  aberta em outro computador): a edição para
  (`estructo.licenca.modo.livre_em_leitura`) e a janela de licença pede para entrar de novo ou fechar o Estructo, com a
  pergunta de sempre para salvar.
"""
from __future__ import annotations

import contextlib
import time
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import timedelta

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox, QToolButton

from estructo.licenca import cliente, modo
from estructo.licenca.comprovante import Estado, Modo, Situacao
from estructo.licenca.servico import Licenca

AVISO_SEM_INTERNET = timedelta(hours=12)
AVISO_FINAL = timedelta(hours=1)
CONFERIR_MS = 60_000
RENOVAR_S = 50                              # a cada conferência; é por este sinal que outro computador pede a licença
PERGUNTAR_DE_NOVO_S = 600                   # quem cancelou o fechamento para salvar é perguntado de novo


def _licenca_do_programa() -> Licenca:
    from estructo import versao
    return Licenca(versao=versao.atual().numero)


def abrir_com_licenca(splash=None, licenca: Licenca | None = None) -> Licenca | None:
    """A licença, se o programa pode abrir; None se a pessoa saiu sem instalar."""
    licenca = licenca or _licenca_do_programa()
    valendo = licenca.registrar_abertura().modo == Modo.COMPLETO
    motivo = ""
    if splash is not None and licenca.guardado.token:
        splash.avancar(50, "Conferindo a licença…")
    try:
        # com o comprovante valendo, internet lenta não segura a abertura
        renovada = licenca.renovar(tempo=5 if valendo else cliente.TEMPO_LIMITE)
        if renovada is None and not valendo and licenca.guardado.token:
            motivo = ("Sem internet para confirmar a licença. Para abrir sem internet, marque antes, em Arquivo › Licença, «Usar "
                      "sem internet neste computador».")
    except (cliente.Recusado, ValueError) as erro:
        motivo = str(erro)
    if licenca.situacao().modo == Modo.COMPLETO:
        return licenca
    from estructo_ui.janelas.licenca import resolver_licenca
    app = QApplication.instance()
    if splash is not None:
        splash.hide()
    app.setQuitOnLastWindowClosed(False)    # senão fechar esta janela encerraria o programa antes da principal
    try:
        entrou = resolver_licenca(licenca, motivo=motivo)
    finally:
        app.setQuitOnLastWindowClosed(True)
    if entrou and splash is not None:
        splash.show()
    return licenca if entrou else None


class LicencaMixin:
    licenca: Licenca | None = None
    situacao_licenca: Situacao | None = None
    janela_licenca = None
    _renovacao: Future | None = None
    _renovada_em = float("-inf")
    _perguntada_em = float("-inf")
    _aviso_final_dado = False

    @property
    def modo_leitura(self) -> bool:
        return self.situacao_licenca is not None and self.situacao_licenca.modo == Modo.LEITURA

    def iniciar_licenca(self, licenca: Licenca | None = None, renovar: bool = True) -> None:
        self.licenca = licenca = licenca or _licenca_do_programa()
        self.aplicar_licenca(licenca.registrar_abertura())
        if licenca.ligada and renovar:
            self._relogio_licenca = QTimer(self)
            self._relogio_licenca.setInterval(CONFERIR_MS)
            self._relogio_licenca.timeout.connect(self.conferir_licenca)
            self._relogio_licenca.start()

    def conferir_licenca(self) -> None:
        """A cada minuto: o prazo anda com o programa aberto (e com o computador suspenso)."""
        situacao = self.licenca.registrar_abertura()
        self.aplicar_licenca(situacao)
        if time.monotonic() - self._renovada_em >= RENOVAR_S:
            self._renovar_em_segundo_plano()
        if self.modo_leitura:
            self._licenca_terminou(situacao.motivo)
        elif situacao.restante is not None and situacao.restante <= AVISO_FINAL and not self._aviso_final_dado:
            self._aviso_final_dado = True
            causa = ("O teste do Estructo termina" if situacao.teste else
                     "O Estructo está sem internet para confirmar a licença e fecha")
            aviso = QMessageBox(QMessageBox.Icon.Warning, "Licença do Estructo", f"{causa} em menos de 1 hora. Salve o projeto.",
                                QMessageBox.StandardButton.Ok, self)
            aviso.setModal(False)
            aviso.show()

    def _licenca_terminou(self, motivo: str) -> None:
        """Entrar de novo ou fechar o programa. Espera se há outra janela pedindo resposta: a edição já está parada."""
        if (QApplication.activeModalWidget() is not None
                or time.monotonic() - self._perguntada_em < PERGUNTAR_DE_NOVO_S):
            return
        from estructo_ui.janelas.licenca import resolver_licenca
        if not resolver_licenca(self.licenca, self, motivo, self.aplicar_licenca):
            self._perguntada_em = time.monotonic()
            self.close()                    # pergunta para salvar; «Cancelar» deixa ver e salvar, sem editar

    def _renovar_em_segundo_plano(self) -> None:
        """Renovação silenciosa: sem internet nada muda; licença bloqueada ou desinstalada no site para na hora."""
        if self._renovacao is not None or not self.licenca.guardado.token:
            return
        self._renovada_em = time.monotonic()
        executor = ThreadPoolExecutor(max_workers=1)
        self._renovacao = executor.submit(self.licenca.renovar)
        executor.shutdown(wait=False)
        relogio = QTimer(self)
        relogio.setInterval(250)

        def conferir():
            if self._renovacao is None or not self._renovacao.done():
                return
            relogio.stop()
            relogio.deleteLater()
            futuro, self._renovacao = self._renovacao, None
            erro = futuro.exception()
            self.aplicar_licenca(self.licenca.situacao())
            if isinstance(erro, cliente.Recusado):
                self._licenca_terminou(str(erro))

        relogio.timeout.connect(conferir)
        relogio.start()

    def esperar_renovacao(self, segundos: float = 20.0) -> None:
        """Testes: espera a renovação em segundo plano e aplica o resultado."""
        if self._renovacao is not None:
            with contextlib.suppress(Exception):   # o erro chega pelo conferir
                self._renovacao.result(timeout=segundos)
            for relogio in self.findChildren(QTimer):
                if relogio.isActive() and relogio.interval() == 250:
                    relogio.timeout.emit()

    def aplicar_licenca(self, situacao: Situacao) -> None:
        self.situacao_licenca = situacao
        leitura = situacao.modo == Modo.LEITURA
        self.registro.livre_na_licenca = modo.livre_em_leitura if leitura else (lambda _id: True)
        botao = getattr(self, "botao_licenca", None)
        if botao is None:
            botao = self.botao_licenca = QToolButton()
            botao.setObjectName("botaoLicenca")
            botao.setAutoRaise(True)
            botao.clicked.connect(lambda: self.abrir_licenca())
            self.statusBar().insertPermanentWidget(0, botao)
        from estructo_ui.janelas.licenca import texto_restante
        ativa = situacao.estado == Estado.ATIVA
        sem_internet = ativa and not situacao.teste and situacao.restante <= AVISO_SEM_INTERNET
        if ativa and situacao.restante > AVISO_FINAL:
            self._aviso_final_dado = False
        if leitura:
            botao.setText("✕  LICENÇA TERMINADA")
            botao.setProperty("aviso", "erro")
            botao.setToolTip(modo.AVISO_LEITURA)
        elif sem_internet:
            botao.setText(f"⚠  Sem internet: fecha em {texto_restante(situacao)}")
            botao.setProperty("aviso", "ambar")
            botao.setToolTip("Conecte-se à internet: a licença se confirma sozinha.")
        elif ativa and situacao.teste:
            botao.setText(f"Teste: restam {texto_restante(situacao)}")
            botao.setProperty("aviso", "ambar" if situacao.restante <= timedelta(days=3) else "")
            botao.setToolTip("Depois do teste, o Estructo só abre com uma licença instalada.")
        botao.setVisible(leitura or sem_internet or (ativa and situacao.teste))
        botao.style().unpolish(botao)
        botao.style().polish(botao)

    def avisar_modo_leitura(self, _id_comando: str = "") -> None:
        self.statusBar().showMessage(modo.AVISO_LEITURA, 10000)

    def _licenca_permite_edicao(self) -> bool:
        if self.modo_leitura:
            self.avisar_modo_leitura()
            return False
        return True

    def abrir_licenca(self) -> None:
        """Arquivo › Licença: o gerenciador com o programa aberto."""
        from estructo_ui.janelas.licenca import JanelaLicenca
        if self.licenca is None:
            self.iniciar_licenca(renovar=False)
        self.janela_licenca = JanelaLicenca(self.licenca, self, ao_mudar=self.aplicar_licenca)
        self.janela_licenca.show()
