"""Licença online na janela principal (G15.2, D-920). Métodos da `JanelaPrincipal` (mixin; `self` é a janela).

- `iniciar_licenca`: o `app.py` chama depois de mostrar a janela. Confere o comprovante guardado (sem internet), aplica
  o modo e, na cópia instalada sem ativação, abre a janela de licença; com ativação, renova em segundo plano.
- Modo de LEITURA E EMISSÃO: o registro de comandos só deixa passar `estructo.licenca.modo.livre_em_leitura`; os
  comandos de domínio (planta, IA) e as janelas de configuração recusam com o aviso. Nada é fechado nem apagado.
- Barra de estado: «LEITURA E EMISSÃO» (vermelho) ou «Licença: N dias sem internet» (âmbar, ≤ 7 dias); clique abre a
  janela.
"""
from __future__ import annotations

import contextlib
from concurrent.futures import Future, ThreadPoolExecutor

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QToolButton

from estructo.licenca import cliente, modo
from estructo.licenca.comprovante import Estado, Modo, Situacao
from estructo.licenca.servico import Licenca

AVISO_DIAS = 7


class LicencaMixin:
    licenca: Licenca | None = None
    situacao_licenca: Situacao | None = None
    janela_licenca = None
    _renovacao: Future | None = None

    @property
    def modo_leitura(self) -> bool:
        return self.situacao_licenca is not None and self.situacao_licenca.modo == Modo.LEITURA

    def iniciar_licenca(self, licenca: Licenca | None = None, perguntar: bool = True, renovar: bool = True) -> None:
        if licenca is None:
            from estructo import versao
            licenca = Licenca(versao=versao.atual().numero)
        self.licenca = licenca
        self.aplicar_licenca(licenca.registrar_abertura())
        if not licenca.ligada:
            return
        if perguntar and self.situacao_licenca.estado in (Estado.SEM_ATIVACAO, Estado.INVALIDA):
            QTimer.singleShot(0, lambda: self.abrir_licenca(primeira=True))
        elif renovar and licenca.guardado.token:
            self._renovar_em_segundo_plano()

    def _renovar_em_segundo_plano(self) -> None:
        """Renovação silenciosa (D-920): sem internet nada muda; recusa do site só vai para a barra de estado."""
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
            if isinstance(erro, cliente.Recusado):
                self.statusBar().showMessage(f"Licença não renovada: {erro}", 10000)
            elif erro is None and futuro.result() is not None:
                self.aplicar_licenca(futuro.result())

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
        dias = situacao.dias_restantes
        if leitura:
            botao.setText("✕  LEITURA E EMISSÃO")
            botao.setProperty("aviso", "erro")
            botao.setToolTip(modo.AVISO_LEITURA)
        elif situacao.estado == Estado.ATIVA and dias is not None and dias <= AVISO_DIAS:
            botao.setText(f"⚠  Licença: {dias} dia(s) sem internet")
            botao.setProperty("aviso", "ambar")
            botao.setToolTip("Conecte-se à internet: a licença renova sozinha ao abrir o Estructo.")
        botao.setVisible(leitura or (situacao.estado == Estado.ATIVA and dias is not None and dias <= AVISO_DIAS))
        botao.style().unpolish(botao)
        botao.style().polish(botao)

    def avisar_modo_leitura(self, _id_comando: str = "") -> None:
        self.statusBar().showMessage(modo.AVISO_LEITURA, 10000)

    def _licenca_permite_edicao(self) -> bool:
        if self.modo_leitura:
            self.avisar_modo_leitura()
            return False
        return True

    def abrir_licenca(self, primeira: bool = False) -> None:
        """Arquivo › Licença (e a primeira abertura da cópia instalada)."""
        from estructo_ui.janelas.licenca import JanelaLicenca
        if self.licenca is None:
            self.iniciar_licenca(perguntar=False, renovar=False)
        self.janela_licenca = JanelaLicenca(self.licenca, self, primeira=primeira, ao_mudar=self.aplicar_licenca)
        if primeira:
            from estructo_ui.splash import fechar_telas_de_carregamento
            fechar_telas_de_carregamento()   # mesma causa da «Recuperar trabalho»: não abrir atrás da tela de carregamento
            self.janela_licenca.exec()
        else:
            self.janela_licenca.show()
