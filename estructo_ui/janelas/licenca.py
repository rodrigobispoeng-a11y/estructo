"""Arquivo › Licença (G15.2, D-920): ativação com o login do site EstructoCalc, situação da licença neste computador e
liberação para trocar de máquina. A mesma janela abre sozinha na primeira abertura da cópia instalada.

A conversa com o site roda fora da linha da interface (até 15 s sem resposta); a janela só mostra «Conferindo…».
"""
from __future__ import annotations

import contextlib
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from estructo.licenca import cliente
from estructo.licenca.comprovante import Estado, Modo, Situacao, instante
from estructo.licenca.servico import Licenca

TOLERANCIA_TEXTO = ("Sem internet, o Estructo funciona por 30 dias desde a última renovação (renovada sozinha a cada "
                    "abertura com internet). Depois disso abre em leitura e emissão: abrir, ver, emitir e salvar "
                    "continuam; nenhum projeto se perde.")


def _data(texto: str | None) -> str:
    if not texto:
        return "—"
    try:
        return instante(texto).astimezone().strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return texto


def _data_curta(texto: str | None) -> str:
    if not texto:
        return "—"
    partes = texto[:10].split("-")
    return "/".join(reversed(partes)) if len(partes) == 3 else texto


PLANOS = {"mensal": "Mensal", "anual": "Anual", "passe30": "Passe de 30 dias", "beta": "Cortesia (beta)",
          "escritorio": "Uso interno do escritório"}


class JanelaLicenca(QDialog):
    def __init__(self, licenca: Licenca, pai: QWidget | None = None, primeira: bool = False,
                 ao_mudar: Callable[[Situacao], None] | None = None) -> None:
        super().__init__(pai)
        self.licenca = licenca
        self.primeira = primeira
        self.ao_mudar = ao_mudar
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._futuro: Future | None = None
        self._ao_terminar: Callable | None = None
        self._relogio = QTimer(self)
        self._relogio.setInterval(100)
        self._relogio.timeout.connect(self._conferir_futuro)
        self.setObjectName("janelaLicenca")
        self.setWindowTitle("Licença do Estructo")
        self.setMinimumWidth(620)
        coluna = QVBoxLayout(self)
        coluna.setSpacing(10)
        self.titulo = titulo = QLabel()
        titulo.setObjectName("tituloLicenca")
        titulo.setStyleSheet("font-size: 15pt; font-weight: 600;")      # sem cor: o tema define
        coluna.addWidget(titulo)

        # tarja da situação (cor + ícone de texto + frase: estado nunca só por cor)
        self.tarja = QFrame()
        self.tarja.setObjectName("tarjaLicenca")
        linha_tarja = QVBoxLayout(self.tarja)
        linha_tarja.setContentsMargins(12, 8, 12, 8)
        self.rotulo_estado = QLabel()
        self.rotulo_estado.setObjectName("estadoLicenca")
        fonte_estado = QFont(self.rotulo_estado.font())
        fonte_estado.setWeight(QFont.Weight.DemiBold)
        self.rotulo_estado.setFont(fonte_estado)
        self.rotulo_motivo = QLabel()
        self.rotulo_motivo.setWordWrap(True)
        linha_tarja.addWidget(self.rotulo_estado)
        linha_tarja.addWidget(self.rotulo_motivo)
        coluna.addWidget(self.tarja)

        # dados do comprovante
        self.grupo_dados = QGroupBox("Licença neste computador")
        form = QFormLayout(self.grupo_dados)
        self.campos: dict[str, QLabel] = {}
        for chave, rotulo in (("email", "Conta"), ("plano", "Plano"), ("assinatura", "Assinatura até"),
                              ("computador", "Computador"), ("renovada", "Última renovação"),
                              ("valido", "Vale sem internet até")):
            valor = QLabel("—")
            valor.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.campos[chave] = valor
            form.addRow(rotulo, valor)
        coluna.addWidget(self.grupo_dados)

        # ativação com o login do site
        self.grupo_ativar = QGroupBox("Entrar com a conta do site EstructoCalc")
        form_ativar = QFormLayout(self.grupo_ativar)
        self.email = QLineEdit()
        self.email.setObjectName("emailLicenca")
        self.email.setPlaceholderText("seu e-mail no estructocalc.com.br")
        self.senha = QLineEdit()
        self.senha.setObjectName("senhaLicenca")
        self.senha.setEchoMode(QLineEdit.EchoMode.Password)
        self.senha.setPlaceholderText("a mesma senha do site")
        self.senha.returnPressed.connect(self.ativar)
        form_ativar.addRow("E-mail", self.email)
        form_ativar.addRow("Senha", self.senha)
        linha_ativar = QHBoxLayout()
        self.link_site = QLabel(f'<a href="{cliente.url_base()}/conta">Criar conta ou assinar no site</a>')
        self.link_site.setOpenExternalLinks(False)
        self.link_site.linkActivated.connect(lambda url: QDesktopServices.openUrl(QUrl(url)))
        linha_ativar.addWidget(self.link_site)
        linha_ativar.addStretch(1)
        self.botao_ativar = QPushButton("Ativar")
        self.botao_ativar.setObjectName("botaoAtivarLicenca")
        self.botao_ativar.setProperty("papel", "principal")
        self.botao_ativar.clicked.connect(self.ativar)
        linha_ativar.addWidget(self.botao_ativar)
        form_ativar.addRow(linha_ativar)
        self.aviso_senha = QLabel("A senha vai só para o site, por conexão segura; o Estructo não a guarda.")
        self.aviso_senha.setObjectName("notaLicenca")
        self.aviso_senha.setWordWrap(True)
        form_ativar.addRow(self.aviso_senha)
        coluna.addWidget(self.grupo_ativar)

        self.explicacao = QLabel(TOLERANCIA_TEXTO)
        self.explicacao.setObjectName("notaLicenca")
        self.explicacao.setWordWrap(True)
        coluna.addWidget(self.explicacao)

        self.mensagem = QLabel()
        self.mensagem.setObjectName("mensagemLicenca")
        self.mensagem.setWordWrap(True)
        self.mensagem.hide()
        coluna.addWidget(self.mensagem)

        botoes = QHBoxLayout()
        self.botao_liberar = QPushButton("Liberar este computador")
        self.botao_liberar.setObjectName("botaoLiberarLicenca")
        self.botao_liberar.setToolTip("Solta a licença deste computador no site, para ativar em outro. Este passa a "
                                      "abrir em leitura e emissão.")
        self.botao_liberar.clicked.connect(self.liberar)
        self.botao_renovar = QPushButton("Renovar agora")
        self.botao_renovar.setObjectName("botaoRenovarLicenca")
        self.botao_renovar.clicked.connect(self.renovar)
        self.botao_trocar = QPushButton("Trocar de conta…")
        self.botao_trocar.setObjectName("botaoTrocarConta")
        self.botao_trocar.clicked.connect(self._mostrar_troca)
        self._trocando = False
        botoes.addWidget(self.botao_liberar)
        botoes.addWidget(self.botao_renovar)
        botoes.addWidget(self.botao_trocar)
        botoes.addStretch(1)
        self.botao_fechar = QPushButton("Fechar")
        self.botao_fechar.setObjectName("botaoFecharLicenca")
        self.botao_fechar.clicked.connect(self.accept)
        botoes.addWidget(self.botao_fechar)
        coluna.addLayout(botoes)
        self.atualizar()

    # --- apresentação ---------------------------------------------------------------
    def atualizar(self, situacao: Situacao | None = None) -> None:
        s = situacao or self.licenca.situacao()
        self.situacao = s
        if s.estado == Estado.ATIVA:
            aviso, texto = ("ambar", "⚠  Licença ativa, renovação pendente") if (s.dias_restantes or 0) <= 7 \
                else ("ok", "✓  Licença ativa")
            motivo = f"Vale sem internet por mais {s.dias_restantes} dia(s)."
        elif s.modo == Modo.LEITURA:
            aviso, texto, motivo = "erro", "✕  Leitura e emissão", (
                f"{s.motivo} Abrir, ver, emitir e salvar continuam liberados; editar, processar e dimensionar "
                "voltam assim que a licença for ativada.")
        else:
            aviso, texto, motivo = "info", "ℹ  Licença não exigida", s.motivo
        self.tarja.setProperty("aviso", aviso)
        self.tarja.style().unpolish(self.tarja)
        self.tarja.style().polish(self.tarja)
        self.rotulo_estado.setText(texto)
        self.rotulo_motivo.setText(motivo)
        d = s.dados or {}
        self.campos["email"].setText(d.get("email") or "—")
        self.campos["plano"].setText(PLANOS.get(d.get("plano", ""), d.get("plano") or "—"))
        self.campos["assinatura"].setText(_data_curta(d.get("assinatura_ate")) if d.get("assinatura_ate") else
                                          ("sem vencimento" if d.get("plano") == "escritorio" else "—"))
        self.campos["computador"].setText(f"{self.licenca.nome_maquina}  ·  {self.licenca.maquina[:12]}")
        self.campos["renovada"].setText(_data(d.get("emitido_em")))
        self.campos["valido"].setText(_data(d.get("valido_ate")))
        ligada = self.licenca.ligada
        ativa = s.estado == Estado.ATIVA
        self.titulo.setText("Ative o Estructo neste computador" if self.primeira and not ativa and ligada
                            else "Licença do Estructo")
        self.grupo_ativar.setVisible(ligada and (not ativa or self._trocando))
        self.grupo_ativar.setTitle("Entrar com outra conta do site" if ativa else
                                   "Entrar com a conta do site EstructoCalc")
        self.botao_ativar.setText("Ativar com esta conta" if ativa else "Ativar")
        self.botao_trocar.setVisible(ligada and ativa and not self._trocando)
        tem_token = bool(self.licenca.guardado.token)
        self.botao_liberar.setVisible(ligada and tem_token)
        self.botao_renovar.setVisible(ligada and tem_token)
        self.botao_fechar.setText("Continuar em leitura e emissão" if self.primeira and s.modo == Modo.LEITURA
                                  else "Fechar")
        if ligada and not self._trocando and not self.email.text() and d.get("email"):
            self.email.setText(d["email"])

    def _mostrar_troca(self) -> None:
        self._trocando = True
        self.email.clear()
        self.atualizar(self.situacao)
        self.email.setFocus()
        self.adjustSize()

    def _mostrar(self, texto: str, erro: bool = False) -> None:
        self.mensagem.setText(("✕  " if erro else "✓  ") + texto)
        self.mensagem.show()

    def _ocupado(self, sim: bool, texto: str = "") -> None:
        for b in (self.botao_ativar, self.botao_liberar, self.botao_renovar, self.email, self.senha):
            b.setEnabled(not sim)
        if sim:
            self.mensagem.setText(texto)
            self.mensagem.show()

    # --- conversa com o site (fora da linha da interface) ---------------------------
    def _em_segundo_plano(self, funcao: Callable, ao_terminar: Callable[[object, BaseException | None], None],
                          texto: str) -> None:
        self._ocupado(True, texto)
        self._ao_terminar = ao_terminar
        self._futuro = self._executor.submit(funcao)
        self._relogio.start()

    def _conferir_futuro(self) -> None:
        if self._futuro is None or not self._futuro.done():
            return
        self._relogio.stop()
        futuro, self._futuro = self._futuro, None
        self._ocupado(False)
        erro = futuro.exception()
        self._ao_terminar(None if erro else futuro.result(), erro)

    def esperar(self, segundos: float = 20.0) -> None:
        """Testes: espera a conversa com o site terminar e entrega o resultado."""
        if self._futuro is not None:
            with contextlib.suppress(Exception):   # o erro chega pelo conferir
                self._futuro.result(timeout=segundos)
            self._conferir_futuro()

    def _texto_erro(self, erro: BaseException) -> str:
        if isinstance(erro, cliente.SemConexao):
            return "Sem conexão com o site EstructoCalc. Confira a internet e tente de novo."
        return str(erro) or erro.__class__.__name__

    def _mudou(self, situacao: Situacao) -> None:
        self.atualizar(situacao)
        if self.ao_mudar is not None:
            self.ao_mudar(situacao)

    def ativar(self) -> None:
        email, senha = self.email.text().strip(), self.senha.text()
        if not email or not senha:
            self._mostrar("Informe o e-mail e a senha do site EstructoCalc.", erro=True)
            return

        def terminou(situacao, erro):
            self.senha.clear()
            if erro is not None:
                self._mostrar(self._texto_erro(erro), erro=True)
                return
            self._trocando = False
            self._mudou(situacao)
            self._mostrar("Licença ativada neste computador.")
            self.adjustSize()

        self._em_segundo_plano(lambda: self.licenca.ativar(email, senha), terminou, "Conferindo no site…")

    def renovar(self) -> None:
        def terminou(situacao, erro):
            if erro is not None:
                self._mostrar(self._texto_erro(erro), erro=True)
            elif situacao is None:
                self._mostrar("Sem conexão com o site; vale o comprovante guardado.", erro=True)
            else:
                self._mudou(situacao)
                self._mostrar("Licença renovada.")

        self._em_segundo_plano(self.licenca.renovar, terminou, "Renovando…")

    def liberar(self) -> None:
        resposta = QMessageBox.question(
            self, "Liberar este computador",
            "Soltar a licença deste computador para ativar em outro?\n\nEste computador passa a abrir em leitura e "
            "emissão até ser ativado de novo. Nenhum projeto é alterado.")
        if resposta != QMessageBox.StandardButton.Yes:
            return
        self.liberar_sem_perguntar()

    def liberar_sem_perguntar(self) -> None:
        def terminou(_r, erro):
            if erro is not None:
                self._mostrar(self._texto_erro(erro), erro=True)
                return
            self._mudou(self.licenca.situacao())
            self._mostrar("Computador liberado. Ative no outro computador com a mesma conta.")

        self._em_segundo_plano(self.licenca.liberar, terminou, "Liberando no site…")

    def done(self, resultado: int) -> None:
        self._relogio.stop()
        self._executor.shutdown(wait=False, cancel_futures=True)
        super().done(resultado)
