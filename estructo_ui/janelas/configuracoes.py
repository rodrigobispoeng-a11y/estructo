"""Configurações do programa (D.1): unidades, idioma, tema, atalhos, pastas e recuperação."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QKeyCombination, QObject, Qt
from PySide6.QtGui import QKeyEvent, QKeySequence
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from estructo.unidades import GRANDEZAS, PERFIS, unidade_de_apresentacao
from estructo_ui.comandos import RegistroComandos
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.preferencias import (
    IDIOMAS, INTERVALOS_RECUPERACAO, INTERVALOS_SALVAMENTO, PROCESSOS_GLOBAL, TEMAS, VERSOES_SALVAMENTO, Preferencias,
    pasta_recuperacao_padrao,
)
from estructo_ui.tema import CORES, TAMANHOS_TEXTO
from estructo_ui.tema.qt import pintar

ROTULOS_GRANDEZA = {
    "comprimento": "Comprimento (vãos, cotas)", "dimensao_secao": "Dimensão de seção",
    "comprimento_armadura": "Bitola e cobrimento", "forca": "Força", "momento": "Momento",
    "forca_por_comprimento": "Carga distribuída", "pressao": "Carga por área / pressão",
    "resistencia": "Resistência e módulo", "peso_especifico": "Peso específico", "area_secao": "Área de seção",
    "inercia": "Momento de inércia", "angulo": "Ângulo",
}
COLUNAS_ATALHOS = ("Comando", "Aba", "Atalho", "Padrão")


def _normalizar(texto: str) -> str:
    return QKeySequence(texto).toString() if texto.strip() else ""


# Atalho gravado ao apertar a combinação na célula (pedido do Eng. Rodrigo, 05/12/2026, thread «LAYOUT E INTERFACE»).
# Teclas que sozinhas navegam na tabela ou fecham a janela; com Ctrl, Alt ou Shift viram atalho.
_NAVEGACAO = {Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Tab, Qt.Key.Key_Backtab,
              Qt.Key.Key_PageUp, Qt.Key.Key_PageDown, Qt.Key.Key_Home, Qt.Key.Key_End, Qt.Key.Key_Escape,
              Qt.Key.Key_Return, Qt.Key.Key_Enter}
_SO_MODIFICADOR = {Qt.Key.Key_Control, Qt.Key.Key_Shift, Qt.Key.Key_Alt, Qt.Key.Key_Meta, Qt.Key.Key_AltGr,
                   Qt.Key.Key_CapsLock, Qt.Key.Key_NumLock, Qt.Key.Key_unknown}
_MODIFICADORES = (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier
                  | Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.MetaModifier)


def sequencia_da_tecla(evento: QKeyEvent) -> str | None:
    """Texto do atalho apertado ("Ctrl+K"); "" para apagar (Delete ou Backspace sozinhos); None: não é atalho."""
    tecla = Qt.Key(evento.key())
    mods = evento.modifiers() & _MODIFICADORES
    if tecla in _SO_MODIFICADOR:
        return None
    if mods == Qt.KeyboardModifier.NoModifier:
        if tecla in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            return ""
        if tecla in _NAVEGACAO:
            return None
    if tecla == Qt.Key.Key_Backtab:                  # Shift+Tab chega como Backtab
        tecla = Qt.Key.Key_Tab
    return QKeySequence(QKeyCombination(mods, tecla)).toString()


class _CapturaAtalho(QObject):
    """Na coluna Atalho, a tecla apertada vira o atalho do comando, sem digitar o texto."""

    def __init__(self, janela: "JanelaConfiguracoes") -> None:
        super().__init__(janela)
        self.janela = janela

    def eventFilter(self, alvo, evento) -> bool:  # noqa: N802 (Qt)
        if evento.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress):
            tabela = self.janela.tabela_atalhos
            if tabela.currentColumn() == 2 and tabela.currentRow() >= 0:
                seq = sequencia_da_tecla(evento)
                if seq is not None:
                    evento.accept()                      # nenhum atalho da janela principal dispara no meio
                    if evento.type() == QEvent.Type.KeyPress:
                        self.janela.gravar_atalho(tabela.currentRow(), seq)
                    return True
        return False


class JanelaConfiguracoes(QDialog):
    def __init__(self, preferencias: Preferencias, registro: RegistroComandos, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaConfiguracoes")
        self.setWindowTitle("Configurações do Estructo")
        self.resize(760, 560)
        self.original = preferencias
        self.registro = registro
        self.comandos = sorted(registro.todos(), key=lambda c: (c.aba, c.rotulo))
        self.atalhos_originais = {c.id: _normalizar(registro.atalho(c.id)) for c in self.comandos}
        coluna = QVBoxLayout(self)
        self.abas = QTabWidget()
        coluna.addWidget(self.abas, 1)

        # Geral
        geral = QWidget()
        f = QFormLayout(geral)
        self.perfil = QComboBox()
        self.perfil.setObjectName("perfilPadrao")
        for nome in PERFIS:
            self.perfil.addItem(f"{nome} (força em {unidade_de_apresentacao('forca', nome)})", nome)
        self.perfil.setCurrentIndex(max(self.perfil.findData(preferencias.perfil_unidades), 0))
        self.idioma = QComboBox()
        for rotulo, valor in IDIOMAS:
            self.idioma.addItem(rotulo, valor)
        self.tema = QComboBox()
        for rotulo, valor in TEMAS:
            self.tema.addItem(rotulo, valor)
        f.addRow("Unidades de projetos novos", self.perfil)
        self.tabela_unidades = QTableWidget(0, 2)
        self.tabela_unidades.setObjectName("tabelaUnidades")
        self.tabela_unidades.setHorizontalHeaderLabels(("Grandeza", "Unidade na tela"))
        self.tabela_unidades.verticalHeader().hide()
        self.tabela_unidades.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela_unidades.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        # IU.6: a coluna da unidade na largura do título (antes cortava «Unidade na tela»)
        self.tabela_unidades.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tabela_unidades.setMaximumHeight(260)
        f.addRow(self.tabela_unidades)
        f.addRow("Idioma dos rótulos", self.idioma)
        f.addRow("Tema", self.tema)
        # IU.3 (pedido de 28/11/2026): tamanho do texto de toda a interface, aplicado ao confirmar
        self.tamanho_texto = QComboBox()
        self.tamanho_texto.setObjectName("tamanhoTexto")
        for nome, (base, _titulo, _aba) in TAMANHOS_TEXTO.items():
            self.tamanho_texto.addItem(f"{nome} ({base} pt)", nome)
        self.tamanho_texto.setCurrentIndex(max(self.tamanho_texto.findData(preferencias.tamanho_texto), 0))
        self.tamanho_texto.setToolTip("Tamanho das letras do ribbon, da árvore, das propriedades, das dicas e das "
                                      "janelas. Os desenhos não mudam.")
        f.addRow("Tamanho do texto", self.tamanho_texto)
        self.vista_escura = QCheckBox("Fundo escuro nas vistas (como no CAD)")
        self.vista_escura.setChecked(preferencias.vista_escura)
        f.addRow(self.vista_escura)
        self.ocultar_em_construcao = QCheckBox("Ocultar no ribbon os comandos ainda em construção")
        self.ocultar_em_construcao.setChecked(preferencias.ocultar_em_construcao)
        self.ocultar_em_construcao.setToolTip("Desmarcado, eles aparecem em cinza, com a dica «em construção».")
        f.addRow(self.ocultar_em_construcao)
        nota = QLabel("Cada projeto guarda as próprias unidades (Projeto › Propriedades). O tema escuro fica na "
                      "aba Ver.")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        f.addRow(nota)
        # J.23 (pedido de 11/11/2026 22h32): salvamento automático incremental
        self.salvamento = QCheckBox("Salvar o projeto automaticamente, guardando versões numeradas")
        self.salvamento.setObjectName("salvamentoAutomatico")
        self.salvamento.setChecked(preferencias.salvamento_automatico)
        self.intervalo_salvamento = QComboBox()
        self.intervalo_salvamento.setObjectName("intervaloSalvamento")
        for minutos in INTERVALOS_SALVAMENTO:
            self.intervalo_salvamento.addItem(f"a cada {minutos} min", minutos)
        self.intervalo_salvamento.setCurrentIndex(
            max(self.intervalo_salvamento.findData(preferencias.intervalo_salvamento), 0))
        self.versoes = QComboBox()
        self.versoes.setObjectName("versoesSalvamento")
        for n in VERSOES_SALVAMENTO:
            self.versoes.addItem(f"{n} versão" if n == 1 else f"{n} versões", n)
        self.versoes.setCurrentIndex(max(self.versoes.findData(preferencias.versoes_salvamento), 0))
        f.addRow(self.salvamento)
        f.addRow("Salvamento automático", self.intervalo_salvamento)
        f.addRow("Guardar as últimas", self.versoes)
        nota_salv = QLabel("Só com o projeto já salvo uma vez (com arquivo). Antes de gravar, o arquivo anterior vira "
                           "Obra.0001.estr, Obra.0002.estr… na pasta Obra_versoes, ao lado do projeto; as versões mais velhas "
                           "saem.")
        nota_salv.setWordWrap(True)
        pintar(nota_salv, lambda: f"color:{CORES.texto_secundario};")
        f.addRow(nota_salv)
        for w in (self.intervalo_salvamento, self.versoes):
            self.salvamento.toggled.connect(w.setEnabled)
            w.setEnabled(preferencias.salvamento_automatico)
        # Processos do global (Eng. Rodrigo, 24/11/2026): automático pela memória livre ou um número fixo
        self.processos_global = QComboBox()
        self.processos_global.setObjectName("processosGlobal")
        for n in PROCESSOS_GLOBAL:
            self.processos_global.addItem("Automático (pela memória livre)" if n == 0 else
                                          f"{n} processo" if n == 1 else f"{n} processos", n)
        self.processos_global.setCurrentIndex(max(self.processos_global.findData(preferencias.processos_global), 0))
        f.addRow("Processos do global", self.processos_global)
        nota_proc = QLabel("Automático: processadores menos um, até 6, limitados pela memória livre. Um número fixo é "
                           "usado sempre, sem olhar a memória; cada processo roda na prioridade ociosa (só usa o "
                           "processador que os outros programas deixam livre).")
        nota_proc.setWordWrap(True)
        pintar(nota_proc, lambda: f"color:{CORES.texto_secundario};")
        f.addRow(nota_proc)
        self.abas.addTab(geral, "Geral")

        # Pastas e recuperação
        pastas = QWidget()
        f = QFormLayout(pastas)
        self.pasta_projetos = self._campo_pasta(f, "Pasta padrão de projetos", preferencias.pasta_projetos)
        self.pasta_bibliotecas = self._campo_pasta(f, "Pasta padrão de bibliotecas", preferencias.pasta_bibliotecas)
        self.recuperacao = QCheckBox("Salvar cópia de recuperação do projeto alterado")
        self.recuperacao.setChecked(preferencias.recuperacao)
        self.intervalo = QComboBox()
        for minutos in INTERVALOS_RECUPERACAO:
            self.intervalo.addItem(f"a cada {minutos} min", minutos)
        self.intervalo.setCurrentIndex(max(self.intervalo.findData(preferencias.intervalo_recuperacao), 0))
        f.addRow(self.recuperacao)
        f.addRow("Frequência", self.intervalo)
        self.pasta_recuperacao = self._campo_pasta(f, "Pasta de recuperação", preferencias.pasta_recuperacao)
        self.pasta_recuperacao.setPlaceholderText(pasta_recuperacao_padrao())
        self.recuperacao.toggled.connect(self.intervalo.setEnabled)
        self.intervalo.setEnabled(preferencias.recuperacao)
        self.abas.addTab(pastas, "Pastas e recuperação")

        # IA (MCP), ADR-0008: servidor local para a IA, desligado por padrão
        ia = QWidget()
        f = QFormLayout(ia)
        self.ia_ao_abrir = QCheckBox("Servidor MCP ligado (só nesta máquina, 127.0.0.1): liga agora e ao abrir cada projeto")
        self.ia_ao_abrir.setObjectName("iaMcpAoAbrir")
        self.ia_ao_abrir.setChecked(preferencias.ia_mcp_ao_abrir)
        self.ia_nivel = QComboBox()
        self.ia_nivel.setObjectName("iaMcpNivel")
        for nivel, dica in (("Leitura", "a IA só consulta o modelo"),
                            ("Proposta", "a IA propõe; você aceita ou recusa cada proposta"),
                            ("Execução", "a IA executa comandos que se desfazem; Ctrl+Z desfaz")):
            self.ia_nivel.addItem(f"{nivel}: {dica}", nivel)
        self.ia_nivel.setCurrentIndex(max(self.ia_nivel.findData(preferencias.ia_mcp_nivel), 0))
        f.addRow(self.ia_ao_abrir)
        f.addRow("Nível inicial da sessão", self.ia_nivel)
        nota = QLabel("O nível é sempre escolha sua: a IA não o troca. A barra de estado mostra se o servidor está "
                      "ligado; o painel Propostas da IA lista o que a IA pediu.")
        nota.setWordWrap(True)
        f.addRow(nota)
        self.abas.addTab(ia, "IA (MCP)")

        # Atalhos
        atalhos = QWidget()
        caixa = QVBoxLayout(atalhos)
        self.tabela_atalhos = QTableWidget(len(self.comandos), len(COLUNAS_ATALHOS))
        self.tabela_atalhos.setObjectName("tabelaAtalhos")
        self.tabela_atalhos.setHorizontalHeaderLabels(COLUNAS_ATALHOS)
        self.tabela_atalhos.verticalHeader().hide()
        for r, c in enumerate(self.comandos):
            for k, texto in enumerate((c.rotulo, c.aba or "—", self.atalhos_originais[c.id], c.atalho_padrao)):
                item = QTableWidgetItem(texto)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)   # o atalho entra pela tecla apertada
                if k == 2:
                    item.setToolTip("Aperte a combinação de teclas; Delete ou Backspace apaga o atalho")
                self.tabela_atalhos.setItem(r, k, item)
        self.tabela_atalhos.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._captura = _CapturaAtalho(self)
        self.tabela_atalhos.installEventFilter(self._captura)
        dica = QLabel("Clique na célula «Atalho» do comando e aperte a combinação de teclas: ela é gravada na hora. "
                      "Delete ou Backspace apaga o atalho.")
        dica.setObjectName("dicaAtalhos")
        dica.setWordWrap(True)
        pintar(dica, lambda: f"color:{CORES.texto_secundario};")
        caixa.addWidget(dica)
        caixa.addWidget(self.tabela_atalhos)
        botoes = QHBoxLayout()
        self.botao_padrao_atalhos = QPushButton("Restaurar atalhos padrão")
        botoes.addWidget(self.botao_padrao_atalhos)
        botoes.addStretch(1)
        caixa.addLayout(botoes)
        self.abas.addTab(atalhos, "Atalhos")

        self.pendencias = QLabel()
        self.pendencias.setWordWrap(True)
        coluna.addWidget(self.pendencias)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)

        self.perfil.currentIndexChanged.connect(lambda *_: self._mostrar_unidades())
        self._mostrar_unidades()
        for sinal in (self.perfil.activated, self.intervalo.activated, self.intervalo_salvamento.activated,
                      self.versoes.activated, self.processos_global.activated, self.idioma.activated,
                      self.tema.activated, self.tamanho_texto.activated, self.ia_nivel.activated,
                      self.recuperacao.toggled, self.salvamento.toggled, self.vista_escura.toggled,
                      self.ia_ao_abrir.toggled, self.ocultar_em_construcao.toggled):
            sinal.connect(lambda *_: self._atualizar())
        for campo in (self.pasta_projetos, self.pasta_bibliotecas, self.pasta_recuperacao):
            campo.textChanged.connect(lambda *_: self._atualizar())
        self.tabela_atalhos.itemChanged.connect(lambda *_: self._atualizar())
        self.botao_padrao_atalhos.clicked.connect(self.restaurar_atalhos_padrao)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self._atualizar()

    def _mostrar_unidades(self) -> None:
        """Unidades do perfil escolhido; o perfil TQS segue o padrão do TQS (docs/inventario/TQSW.md 2.3)."""
        perfil = self.perfil.currentData()
        linhas = [(ROTULOS_GRANDEZA.get(nome, nome), unidade_de_apresentacao(nome, perfil))
                  for nome in GRANDEZAS if nome != "adimensional"]
        self.tabela_unidades.setRowCount(len(linhas))
        for r, (nome, un) in enumerate(linhas):
            self.tabela_unidades.setItem(r, 0, QTableWidgetItem(nome))
            self.tabela_unidades.setItem(r, 1, QTableWidgetItem(un))

    def _campo_pasta(self, form: QFormLayout, rotulo: str, valor: str) -> QLineEdit:
        linha = QHBoxLayout()
        campo = QLineEdit(valor)
        botao = QPushButton("Escolher…")
        botao.clicked.connect(lambda: self._escolher_pasta(campo))
        linha.addWidget(campo, 1)
        linha.addWidget(botao)
        form.addRow(rotulo, linha)
        return campo

    def _escolher_pasta(self, campo: QLineEdit) -> None:
        pasta = QFileDialog.getExistingDirectory(self, "Escolher pasta", campo.text())
        if pasta:
            campo.setText(pasta)

    # --- resultado ---------------------------------------------------------------------
    def preferencias(self) -> Preferencias:
        return Preferencias(self.perfil.currentData(), self.idioma.currentData(), self.tema.currentData(),
                            self.pasta_projetos.text().strip(), self.pasta_bibliotecas.text().strip(),
                            self.recuperacao.isChecked(), int(self.intervalo.currentData()),
                            self.pasta_recuperacao.text().strip(), self.vista_escura.isChecked(),
                            self.salvamento.isChecked(), int(self.intervalo_salvamento.currentData()),
                            int(self.versoes.currentData()), self.ia_ao_abrir.isChecked(),
                            str(self.ia_nivel.currentData()), int(self.processos_global.currentData()),
                            ocultar_em_construcao=self.ocultar_em_construcao.isChecked(),
                            tamanho_texto=str(self.tamanho_texto.currentData()))

    def atalhos(self) -> dict[str, str]:
        return {c.id: _normalizar(self.tabela_atalhos.item(r, 2).text()) for r, c in enumerate(self.comandos)}

    def atalhos_alterados(self) -> dict[str, str]:
        return {k: v for k, v in self.atalhos().items() if v != self.atalhos_originais[k]}

    def conflitos(self) -> list[str]:
        donos: dict[str, list[str]] = {}
        rotulos = {c.id: c.rotulo for c in self.comandos}
        for id_comando, seq in self.atalhos().items():
            if seq:
                donos.setdefault(seq, []).append(rotulos[id_comando])
        return [f"{seq}: {' e '.join(nomes)}" for seq, nomes in donos.items() if len(nomes) > 1]

    def aplicar_atalhos(self) -> None:
        """Grava só os atalhos que mudaram; limpa antes de definir, para permitir trocas entre comandos."""
        alterados = self.atalhos_alterados()
        for id_comando in alterados:
            self.registro.definir_atalho(id_comando, "")
        for id_comando, seq in alterados.items():
            self.registro.definir_atalho(id_comando, seq)

    def gravar_atalho(self, linha: int, seq: str) -> bool:
        """Grava o atalho apertado na linha do comando. Se outro comando já usa a mesma combinação, avisa e pergunta:
        deixar o outro em branco (e gravar aqui) ou cancelar (nada muda)."""
        seq = _normalizar(seq)
        celula = self.tabela_atalhos.item(linha, 2)
        if celula.text() == seq:
            return True
        outros = [r for r, _c in enumerate(self.comandos)
                  if seq and r != linha and _normalizar(self.tabela_atalhos.item(r, 2).text()) == seq]
        if outros:
            if not self.perguntar_conflito(seq, linha, outros):
                return False
            for r in outros:
                self.tabela_atalhos.item(r, 2).setText("")
        celula.setText(seq)
        return True

    def perguntar_conflito(self, seq: str, linha: int, outros: list[int]) -> bool:
        """True: deixar em branco o atalho dos outros comandos; False: cancelar."""
        def nome(r: int) -> str:
            c = self.comandos[r]
            return f"«{c.rotulo}» ({c.aba})" if c.aba else f"«{c.rotulo}»"
        caixa = QMessageBox(QMessageBox.Icon.Warning, "Atalho em uso",
                            f"{seq} já é o atalho de {' e '.join(nome(r) for r in outros)}.\n\n"
                            f"Deixar esse atalho em branco e usar {seq} em {nome(linha)}?", parent=self)
        branco = caixa.addButton("Deixar em branco", QMessageBox.ButtonRole.AcceptRole)
        caixa.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        caixa.setDefaultButton(branco)
        caixa.exec()
        return caixa.clickedButton() is branco

    def restaurar_atalhos_padrao(self) -> None:
        for r, c in enumerate(self.comandos):
            self.tabela_atalhos.item(r, 2).setText(c.atalho_padrao)

    def _atualizar(self) -> None:
        conflitos = self.conflitos()
        alterado = self.preferencias() != self.original or bool(self.atalhos_alterados())
        self.barra.botao_aplicar.setEnabled(alterado and not conflitos)
        self.barra.motivo.setText("Atalho repetido" if conflitos else ("" if alterado else "Nada alterado"))
        self.pendencias.setText(("Atalhos repetidos: " + " • ".join(conflitos)) if conflitos else "")
