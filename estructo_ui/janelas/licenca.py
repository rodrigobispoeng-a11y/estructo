"""Licença do Estructo (D-923, Eng. Rodrigo, 02/01/2027): entrar com a conta do site e o gerenciador de licenças.

1. Entrar: e-mail e senha do cadastro no site.
2. Gerenciador: as licenças da pessoa pelo número de série; escolher uma disponível e «Instalar» neste computador. Quem não
   tem nenhuma licença no cadastro vê «Testar por 15 dias». «OK» abre o programa e só acende com licença ou teste valendo.

A mesma janela é o portão da abertura (`portao=True`: sem licença, sair fecha o programa) e o Arquivo › Licença. A conversa
com o site roda fora da linha da interface (até 15 s sem resposta).
"""
from __future__ import annotations

import contextlib
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo.licenca import cliente
from estructo.licenca.comprovante import Estado, Modo, Situacao, instante
from estructo.licenca.servico import EM_USO, Licenca

STATUS = {"disponivel": "Disponível", "instalada": "Instalada", "bloqueada": "Bloqueada", "vencida": "Vencida"}
DIAS_TESTE = 15
REPETIR_PEDIDO_S, LIMITE_ESPERA_S = 5, 150


def _dia(texto: str | None) -> str:
    return "/".join(reversed(texto[:10].split("-"))) if texto else "Sem prazo"


def texto_restante(situacao: Situacao) -> str:
    """«13 dias», «1 dia», «5 h», «40 min»: o que falta do comprovante."""
    minutos = int(situacao.restante.total_seconds() // 60) if situacao.restante is not None else 0
    if minutos >= 48 * 60:
        return f"{minutos // 1440} dias"
    return f"{minutos // 60} h" if minutos >= 60 else f"{minutos} min"


def _hora(texto: str | None) -> str:
    return instante(texto).astimezone().strftime("%d/%m às %H:%M") if texto else ""


def perguntar_em_uso(em_uso: dict, pai: QWidget | None, aberto: bool = False, gerenciar: bool = True) -> str:
    """A licença está em outro computador: «aqui», «gerenciar» ou «sair» (a pessoa escolhe qual fica)."""
    computador = em_uso.get("computador")
    caixa = QMessageBox(QMessageBox.Icon.Question, "Licença em uso", f"Esta licença está em uso no computador {computador}.",
                        QMessageBox.StandardButton.NoButton, pai)
    caixa.setObjectName("perguntaLicencaEmUso")
    if em_uso.get("conectado"):
        explicacao = ("O Estructo roda em um computador por vez. Se você usar aqui, ele para lá em até 2 minutos, e quem estiver "
                      "lá ainda pode salvar o projeto.")
    else:
        caixa.setIcon(QMessageBox.Icon.Warning)
        explicacao = (f"{computador} está sem internet ou foi reservado para uso sem internet, e por isso a licença continua presa "
                      f"a ele. Conecte-o e feche o Estructo lá. Sem isso, ela fica livre em {_hora(em_uso.get('livre_em'))}.")
    caixa.setInformativeText(explicacao)
    texto = ("Tentar de novo" if not em_uso.get("conectado") else "Continuar aqui e parar lá" if aberto else
             "Usar aqui e parar lá")
    aqui = caixa.addButton(texto, QMessageBox.ButtonRole.AcceptRole)
    outra = caixa.addButton("Gerenciar licenças…", QMessageBox.ButtonRole.ActionRole) if gerenciar else None
    sair = caixa.addButton("Fechar aqui" if aberto else "Sair" if gerenciar else "Cancelar", QMessageBox.ButtonRole.RejectRole)
    caixa.setDefaultButton(aqui)
    caixa.setEscapeButton(sair)
    caixa.exec()
    return {aqui: "aqui", outra: "gerenciar"}.get(caixa.clickedButton(), "sair")


class EsperaLicenca(QProgressDialog):
    """«Usar aqui»: repete o pedido até o outro computador parar, ele ficar sem internet ou a pessoa desistir."""

    def __init__(self, assumir: Callable[[], Situacao | None], computador: str, pai: QWidget | None) -> None:
        super().__init__(f"Esperando o computador {computador} parar o Estructo…\nLeva até 2 minutos.", "Desistir", 0, 0, pai)
        self.setWindowTitle("Licença em uso")
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setMinimumDuration(0)
        self.setMinimumWidth(420)
        self.setAutoClose(False)
        self.setAutoReset(False)
        self.assumir, self.conseguiu, self.erro = assumir, False, None
        self._limite = time.monotonic() + LIMITE_ESPERA_S
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._futuro = self._executor.submit(assumir)
        self._relogio = QTimer(self)
        self._relogio.setInterval(100)
        self._relogio.timeout.connect(self._conferir)
        self._relogio.start()
        self._proxima: float | None = None

    def _conferir(self) -> None:
        if self._proxima is not None:
            if time.monotonic() >= self._proxima:
                self._proxima, self._futuro = None, self._executor.submit(self.assumir)
            return
        if not self._futuro.done():
            return
        self.erro = self._futuro.exception()
        if self.erro is None and self._futuro.result() is None:
            self.erro = cliente.SemConexao("sem conexão")
        esperando = isinstance(self.erro, cliente.Recusado) and self.erro.codigo == EM_USO and self.erro.dados.get("conectado")
        if esperando and time.monotonic() < self._limite:
            self._proxima = time.monotonic() + REPETIR_PEDIDO_S
            return
        self._relogio.stop()
        self.conseguiu = self.erro is None
        self.done(0)

    def exec(self) -> int:
        resultado = super().exec()
        self._relogio.stop()
        self._executor.shutdown(wait=False, cancel_futures=True)
        return resultado


def usar_aqui(assumir: Callable[[], Situacao | None], em_uso: dict, pai: QWidget | None, aberto: bool = False,
              gerenciar: bool = True) -> tuple[str, str]:
    """Pergunta qual computador fica e espera o outro parar. («aqui» se conseguiu, «gerenciar» ou «sair»; motivo do erro)."""
    while True:
        resposta = perguntar_em_uso(em_uso, pai, aberto, gerenciar)
        if resposta != "aqui":
            return resposta, ""
        espera = EsperaLicenca(assumir, em_uso.get("computador", ""), pai)
        espera.exec()
        if espera.conseguiu:
            return "aqui", ""
        if isinstance(espera.erro, cliente.Recusado) and espera.erro.codigo == EM_USO:
            em_uso = espera.erro.dados          # desistiu, ou o outro computador está sem internet: pergunta de novo
            continue
        return "gerenciar", texto_do_erro(espera.erro)


def texto_do_erro(erro: BaseException | None) -> str:
    if erro is None:
        return ""
    if isinstance(erro, cliente.SemConexao):
        return "Sem conexão com o site. Confira a internet e tente de novo."
    return str(erro) or erro.__class__.__name__


def resolver_licenca(licenca: Licenca, pai: QWidget | None = None, motivo: str = "",
                     ao_mudar: Callable[[Situacao], None] | None = None) -> bool:
    """O programa não pode seguir sem licença: escolher o computador ou abrir o gerenciador. False: a pessoa saiu."""
    if licenca.em_uso:
        resposta, motivo = usar_aqui(lambda: licenca.renovar(assumir=True), licenca.em_uso, pai, aberto=pai is not None)
        if resposta == "sair":
            return False
        if licenca.situacao().modo == Modo.COMPLETO:
            if ao_mudar is not None:
                ao_mudar(licenca.situacao())
            return True
    return JanelaLicenca(licenca, pai, portao=True, ao_mudar=ao_mudar, motivo=motivo).exec() == QDialog.DialogCode.Accepted


class JanelaLicenca(QDialog):
    def __init__(self, licenca: Licenca, pai: QWidget | None = None, portao: bool = False,
                 ao_mudar: Callable[[Situacao], None] | None = None, motivo: str = "") -> None:
        super().__init__(pai)
        self.licenca = licenca
        self.portao = portao
        self.ao_mudar = ao_mudar
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._futuro: Future | None = None
        self._ao_terminar: Callable | None = None
        self._relogio = QTimer(self)
        self._relogio.setInterval(100)
        self._relogio.timeout.connect(self._conferir_futuro)
        self.setObjectName("janelaLicenca")
        self.setWindowTitle("Licença do Estructo")
        self.setMinimumSize(720, 470)
        coluna = QVBoxLayout(self)
        coluna.setSpacing(12)
        self.titulo = QLabel()
        self.titulo.setObjectName("tituloLicenca")
        self.titulo.setStyleSheet("font-size: 15pt; font-weight: 600;")      # sem cor: o tema define
        coluna.addWidget(self.titulo)

        # tarja da situação (cor + símbolo + frase: estado nunca só por cor)
        self.tarja = QFrame()
        self.tarja.setObjectName("tarjaLicenca")
        linha_tarja = QVBoxLayout(self.tarja)
        linha_tarja.setContentsMargins(12, 8, 12, 8)
        self.rotulo_estado, self.rotulo_motivo = QLabel(), QLabel()
        self.rotulo_estado.setObjectName("estadoLicenca")
        fonte = QFont(self.rotulo_estado.font())
        fonte.setWeight(QFont.Weight.DemiBold)
        self.rotulo_estado.setFont(fonte)
        self.rotulo_motivo.setWordWrap(True)
        linha_tarja.addWidget(self.rotulo_estado)
        linha_tarja.addWidget(self.rotulo_motivo)
        coluna.addWidget(self.tarja)

        self.paginas = QStackedWidget()
        self.pagina_entrar, self.pagina_licencas = self._montar_entrar(), self._montar_licencas()
        self.paginas.addWidget(self.pagina_entrar)
        self.paginas.addWidget(self.pagina_licencas)
        coluna.addWidget(self.paginas, 1)

        self.sem_internet = QCheckBox("Usar sem internet neste computador (ao fechar, a licença fica presa a ele por até 24 horas)")
        self.sem_internet.setObjectName("usarSemInternet")
        self.sem_internet.setToolTip("Ao fechar o Estructo, a licença fica presa a este computador por até 24 horas, para abrir "
                                     "sem internet.\nNesse tempo ela não abre em outro. Vale para o próximo fechamento.")
        self.sem_internet.toggled.connect(lambda sim: setattr(self.licenca, "reservar", sim))
        coluna.addWidget(self.sem_internet)

        self.mensagem = QLabel()
        self.mensagem.setObjectName("mensagemLicenca")
        self.mensagem.setWordWrap(True)
        self.mensagem.hide()
        coluna.addWidget(self.mensagem)

        botoes = QHBoxLayout()
        self.botao_reconectar = self._botao("Tentar de novo sem entrar", "botaoReconectarLicenca", self.reconectar)
        self.botao_reconectar.setToolTip("Com a internet de volta, confirma a licença que já está neste computador.")
        botoes.addWidget(self.botao_reconectar)
        botoes.addStretch(1)
        self.botao_sair = self._botao("Sair do Estructo" if portao else "Fechar", "botaoSairLicenca", self.reject)
        self.botao_ok = self._botao("OK", "botaoOkLicenca", self.accept, principal=True)
        botoes.addWidget(self.botao_sair)
        botoes.addWidget(self.botao_ok)
        coluna.addLayout(botoes)
        self.atualizar()
        if motivo:
            self._mostrar(motivo, erro=True)

    def _botao(self, texto: str, nome: str, acao: Callable, principal: bool = False) -> QPushButton:
        botao = QPushButton(texto)
        botao.setObjectName(nome)
        botao.setAutoDefault(False)
        if principal:
            botao.setProperty("papel", "principal")
        botao.clicked.connect(lambda: acao())
        return botao

    # --- páginas ------------------------------------------------------------------------
    def _montar_entrar(self) -> QWidget:
        pagina = QWidget()
        coluna = QVBoxLayout(pagina)
        coluna.setContentsMargins(0, 0, 0, 0)
        grupo = QGroupBox("Entrar com a sua conta")
        form = QFormLayout(grupo)
        self.email = QLineEdit()
        self.email.setObjectName("emailLicenca")
        self.email.setPlaceholderText("o e-mail do seu cadastro no site")
        self.senha = QLineEdit()
        self.senha.setObjectName("senhaLicenca")
        self.senha.setEchoMode(QLineEdit.EchoMode.Password)
        self.senha.returnPressed.connect(self.entrar)
        self.email.returnPressed.connect(self.senha.setFocus)
        form.addRow("E-mail", self.email)
        form.addRow("Senha", self.senha)
        linha = QHBoxLayout()
        self.link_site = QLabel(f'<a href="{cliente.url_base()}/conta">Criar cadastro ou recuperar a senha</a>')
        self.link_site.linkActivated.connect(lambda url: QDesktopServices.openUrl(QUrl(url)))
        linha.addWidget(self.link_site)
        linha.addStretch(1)
        self.botao_entrar = self._botao("Entrar", "botaoEntrarLicenca", self.entrar, principal=True)
        linha.addWidget(self.botao_entrar)
        form.addRow(linha)
        nota = QLabel("A senha vai só para o site, por conexão segura. O Estructo não a guarda.")
        nota.setObjectName("notaLicenca")
        nota.setWordWrap(True)
        form.addRow(nota)
        coluna.addWidget(grupo)
        coluna.addStretch(1)
        return pagina

    def _montar_licencas(self) -> QWidget:
        pagina = QWidget()
        coluna = QVBoxLayout(pagina)
        coluna.setContentsMargins(0, 0, 0, 0)
        linha = QHBoxLayout()
        self.rotulo_conta = QLabel()
        linha.addWidget(self.rotulo_conta)
        linha.addStretch(1)
        self.botao_atualizar = self._botao("Atualizar lista", "botaoAtualizarLicencas", self.atualizar_lista)
        self.botao_trocar = self._botao("Trocar de conta", "botaoTrocarConta", self.trocar_conta)
        linha.addWidget(self.botao_atualizar)
        linha.addWidget(self.botao_trocar)
        coluna.addLayout(linha)

        self.tabela = QTableWidget(0, 4)
        self.tabela.setObjectName("tabelaLicencas")
        self.tabela.setHorizontalHeaderLabels(["Número de série", "Situação", "Computadores", "Válida até"])
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabela.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela.verticalHeader().hide()
        cabecalho = self.tabela.horizontalHeader()
        cabecalho.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        cabecalho.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tabela.itemSelectionChanged.connect(self._ajustar_botoes)
        coluna.addWidget(self.tabela, 1)

        self.sem_licencas = QLabel()
        self.sem_licencas.setWordWrap(True)
        self.sem_licencas.setAlignment(Qt.AlignmentFlag.AlignCenter)
        coluna.addWidget(self.sem_licencas, 1)

        linha = QHBoxLayout()
        self.botao_instalar = self._botao("Instalar neste computador", "botaoInstalarLicenca", self.instalar, principal=True)
        self.botao_desinstalar = self._botao("Desinstalar", "botaoDesinstalarLicenca", self.desinstalar)
        self.botao_desinstalar.setToolTip("Tira a licença deste computador; se ela só está em outros, tira de todos.")
        self.botao_testar = self._botao(f"Testar por {DIAS_TESTE} dias", "botaoTestarLicenca", self.testar, principal=True)
        linha.addWidget(self.botao_instalar)
        linha.addWidget(self.botao_desinstalar)
        linha.addWidget(self.botao_testar)
        linha.addStretch(1)
        coluna.addLayout(linha)
        return pagina

    # --- apresentação -------------------------------------------------------------------
    def atualizar(self, situacao: Situacao | None = None) -> None:
        s = self.situacao = situacao or self.licenca.situacao()
        ativa, ligada = s.estado == Estado.ATIVA, self.licenca.ligada
        serie = (s.dados or {}).get("serie")
        if ativa and s.teste:
            aviso, texto, motivo = "ambar", f"⏳  Teste: restam {texto_restante(s)}", (
                "O programa está completo. Depois do teste, só abre com uma licença instalada.")
        elif ativa:
            aviso, texto, motivo = "ok", f"✓  Licença {serie} instalada neste computador", (
                f"Sem internet, funciona por mais {texto_restante(s)}. Com internet, renova sozinha.")
        elif s.modo == Modo.LEITURA:
            aviso, texto, motivo = "erro", "✕  Sem licença neste computador", s.motivo
            if self.licenca.sessao and s.estado == Estado.SEM_ATIVACAO:
                motivo = ("Escolha uma licença disponível e clique em «Instalar neste computador»." if self.licenca.licencas
                          else "Para abrir o programa, use o teste ou peça uma licença.")
        else:
            aviso, texto, motivo = "info", "ℹ  Licença não exigida", s.motivo
        self.tarja.setProperty("aviso", aviso)
        self.tarja.style().unpolish(self.tarja)
        self.tarja.style().polish(self.tarja)
        self.rotulo_estado.setText(texto)
        self.rotulo_motivo.setText(motivo)

        conectado = bool(self.licenca.sessao)
        self.titulo.setText("Gerenciador de licenças" if conectado else "Entrar no Estructo" if ligada
                            else "Licença do Estructo")
        self.paginas.setVisible(ligada)
        self.paginas.setCurrentWidget(self.pagina_licencas if conectado else self.pagina_entrar)
        if not self.email.text():
            self.email.setText(self.licenca.email or (s.dados or {}).get("email") or "")
        self.rotulo_conta.setText(f"Conta: {self.licenca.email}")
        self._preencher_tabela()
        self.sem_internet.setVisible(ativa and not s.teste)
        self.sem_internet.setChecked(self.licenca.reservar)
        self.botao_reconectar.setVisible(ligada and not conectado and not ativa and bool(self.licenca.guardado.token))
        self.botao_ok.setVisible(self.portao or conectado)
        self.botao_sair.setVisible(self.portao or not conectado)
        self._ajustar_botoes()

    def _preencher_tabela(self) -> None:
        licencas = self.licenca.licencas
        antes = self.selecionada()
        self.tabela.setVisible(bool(licencas))
        self.sem_licencas.setVisible(not licencas)
        self.tabela.setRowCount(len(licencas))
        # a que já estava escolhida; senão a deste computador, uma disponível ou a primeira
        ordem = [lambda x: antes is not None and x["serie"] == antes["serie"], self._daqui,
                 lambda x: x["status"] == "disponivel", lambda _x: True]
        escolhida = next((i for criterio in ordem for i, x in enumerate(licencas) if criterio(x)), None)
        for i, x in enumerate(licencas):
            nomes = ", ".join((c.get("nome") or "Computador") + (" (este)" if c["maquina"] == self.licenca.maquina else
                                                                 " (em uso)" if c.get("em_uso") else "")
                              for c in x["computadores"])
            for j, texto in enumerate((x["serie"], STATUS.get(x["status"], x["status"]), nomes or "—",
                                       _dia(x.get("valido_ate")))):
                item = QTableWidgetItem(texto)
                if j == 1 and x["status"] == "instalada":
                    fonte = QFont(self.tabela.font())
                    fonte.setWeight(QFont.Weight.DemiBold)
                    item.setFont(fonte)
                self.tabela.setItem(i, j, item)
        if escolhida is not None:
            self.tabela.selectRow(escolhida)
        else:
            self.tabela.clearSelection()
        oferta = (f"Você pode usar o programa completo por {DIAS_TESTE} dias.\n" if self.licenca.teste == "disponivel" else
                  "O teste deste cadastro está em curso.\n" if self.licenca.teste == "em_curso" else
                  "O teste já foi usado neste computador ou nesta conta.\n")
        self.sem_licencas.setText(f"Ainda não há licença neste cadastro. {oferta}Para continuar depois, peça uma licença ao "
                                  "responsável pelo Estructo e clique em «Atualizar lista».")

    def _daqui(self, x: dict) -> bool:
        return any(c["maquina"] == self.licenca.maquina for c in x["computadores"])

    def selecionada(self) -> dict | None:
        linhas = self.tabela.selectionModel().selectedRows()
        serie = self.tabela.item(linhas[0].row(), 0).text() if linhas else None
        return next((x for x in self.licenca.licencas if x["serie"] == serie), None)

    def _ajustar_botoes(self) -> None:
        livre, x = self._futuro is None, self.selecionada()
        for b in (self.botao_entrar, self.email, self.senha, self.botao_atualizar, self.botao_trocar, self.tabela,
                  self.botao_reconectar):
            b.setEnabled(livre)
        self.botao_instalar.setVisible(bool(self.licenca.licencas))
        self.botao_desinstalar.setVisible(bool(self.licenca.licencas))
        self.botao_instalar.setEnabled(livre and x is not None and x["status"] in ("disponivel", "instalada")
                                       and not (self._daqui(x) and self.situacao.estado == Estado.ATIVA))
        self.botao_desinstalar.setEnabled(livre and x is not None and bool(x["computadores"]))
        # teste: só para quem não tem nenhuma licença no cadastro; fica apagado quando já foi usado
        self.botao_testar.setVisible(not self.licenca.licencas)
        teste_valendo = self.situacao.estado == Estado.ATIVA and self.situacao.teste
        self.botao_testar.setEnabled(livre and self.licenca.teste in ("disponivel", "em_curso") and not teste_valendo)
        self.botao_testar.setText("Continuar o teste" if self.licenca.teste == "em_curso" and not teste_valendo
                                  else f"Testar por {DIAS_TESTE} dias")
        self.botao_testar.setToolTip("O teste já foi usado neste computador ou nesta conta." if self.licenca.teste == "usado"
                                     else "Programa completo, uma vez por computador e por cadastro.")
        self.botao_ok.setEnabled(livre and (self.situacao.estado == Estado.ATIVA or not self.portao))

    def _mostrar(self, texto: str, erro: bool = False) -> None:
        self.mensagem.setText(("✕  " if erro else "✓  ") + texto)
        self.mensagem.show()

    # --- conversa com o site (fora da linha da interface) ---------------------------------
    def _pedir(self, funcao: Callable, texto: str, sucesso: str = "", assumir: Callable | None = None) -> None:
        """`assumir`: o que fazer se a licença está aberta em outro computador e a pessoa escolhe usar aqui."""
        if self._futuro is not None:
            return

        def terminou(erro: BaseException | None) -> None:
            self.senha.clear()
            if isinstance(erro, cliente.Recusado) and erro.codigo == "sessao":
                self.licenca.sair()
            self.atualizar()
            if self.ao_mudar is not None:
                self.ao_mudar(self.situacao)
            if isinstance(erro, cliente.Recusado) and erro.codigo == EM_USO and assumir is not None:
                self.mensagem.hide()
                resposta, motivo = usar_aqui(assumir, erro.dados, self, gerenciar=False)
                self.atualizar()
                if self.ao_mudar is not None:
                    self.ao_mudar(self.situacao)
                if resposta == "aqui":
                    self._mostrar(sucesso)
                elif motivo:
                    self._mostrar(motivo, erro=True)
                return
            if erro is not None:
                self._mostrar(texto_do_erro(erro), erro=True)
            elif sucesso:
                self._mostrar(sucesso)
            else:
                self.mensagem.hide()

        self._ao_terminar = terminou
        self._futuro = self._executor.submit(funcao)
        self._ajustar_botoes()
        self.mensagem.setText(texto)
        self.mensagem.show()
        self._relogio.start()

    def _conferir_futuro(self) -> None:
        if self._futuro is None or not self._futuro.done():
            return
        self._relogio.stop()
        futuro, self._futuro = self._futuro, None
        self._ao_terminar(futuro.exception())

    def esperar(self, segundos: float = 20.0) -> None:
        """Testes: espera a conversa com o site terminar e entrega o resultado."""
        if self._futuro is not None:
            with contextlib.suppress(Exception):   # o erro chega pelo conferir
                self._futuro.result(timeout=segundos)
            self._conferir_futuro()

    def entrar(self) -> None:
        email, senha = self.email.text().strip(), self.senha.text()
        if not email or not senha:
            self._mostrar("Informe o e-mail e a senha do seu cadastro no site.", erro=True)
            return
        self._pedir(lambda: self.licenca.entrar(email, senha), "Conferindo no site…")

    def trocar_conta(self) -> None:
        self.licenca.sair()
        self.email.clear()
        self.mensagem.hide()
        self.atualizar()
        self.email.setFocus()

    def atualizar_lista(self) -> None:
        self._pedir(self.licenca.listar, "Consultando o site…")

    def _conferida(self, acao: Callable[[], Situacao]) -> Callable[[], Situacao]:
        """Comprovante recém-emitido que já chega sem valer: o relógio deste computador está errado."""
        def rodar() -> Situacao:
            situacao = acao()
            if situacao.estado != Estado.ATIVA:
                raise RuntimeError("A data ou a hora deste computador está errada. Acerte no Windows e tente de novo.")
            return situacao
        return rodar

    def instalar(self) -> None:
        x = self.selecionada()
        if x is not None:
            self._pedir(self._conferida(lambda: self.licenca.instalar(x["serie"])), "Instalando a licença…",
                        f"Licença {x['serie']} instalada. Clique em OK para continuar.",
                        self._conferida(lambda: self.licenca.instalar(x["serie"], assumir=True)))

    def testar(self) -> None:
        self._pedir(self._conferida(self.licenca.testar), "Liberando o teste…", "Teste liberado. Clique em OK para continuar.")

    def desinstalar(self) -> None:
        x = self.selecionada()
        if x is None:
            return
        daqui = self._daqui(x)
        onde = "deste computador" if daqui else "de " + ", ".join(c.get("nome") or "outro computador" for c in x["computadores"])
        consequencia = "O Estructo deixa de funcionar aqui" if daqui else "O Estructo deixa de funcionar lá"
        alvo = self.licenca.maquina if daqui else None        # de longe, o site recusa se ela estiver em uso
        if QMessageBox.question(self, "Desinstalar a licença", f"Desinstalar a licença {x['serie']} {onde}?\n\n{consequencia} "
                                "até instalar outra licença. Nenhum projeto é alterado.") == QMessageBox.StandardButton.Yes:
            self._pedir(lambda: self.licenca.desinstalar(x["serie"], alvo), "Desinstalando…",
                        f"Licença {x['serie']} desinstalada.")

    def reconectar(self) -> None:
        def renovar(assumir: bool = False) -> Situacao:
            situacao = self.licenca.renovar(assumir=assumir)
            if situacao is None:
                raise cliente.SemConexao("sem conexão")
            return situacao
        self._pedir(self._conferida(renovar), "Confirmando a licença…", "Licença confirmada. Clique em OK para continuar.",
                    self._conferida(lambda: renovar(True)))

    def done(self, resultado: int) -> None:
        self._relogio.stop()
        self._executor.shutdown(wait=False, cancel_futures=True)
        super().done(resultado)
