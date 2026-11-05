"""Configurações do programa (D.1): preferências do usuário, não do projeto.

Abas Geral (unidades sugeridas para projetos novos, idioma, tema), Atalhos (lista do registro de
comandos com conflito detectado), Pastas (diálogos de arquivo) e Recuperação automática.

A janela não grava nada: OK devolve `valores()` e `atalhos_alterados()`, e a janela principal
grava as preferências e aplica os atalhos no registro. Preferência de interface não é dado do
projeto, então não passa pelo `QUndoStack` (nada do modelo muda aqui).
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QKeySequence, QStandardItemModel
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout,
    QHeaderView, QKeySequenceEdit, QLabel, QLineEdit, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem,
    QTabWidget, QVBoxLayout, QWidget,
)

from estructo.unidades import PERFIS, unidade_de_apresentacao
from estructo_ui.comandos import RegistroComandos, conflitos_de_atalho, sequencia_normalizada
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.janela_principal_util import faixa_aviso
from estructo_ui.janelas.projeto import OPCOES_PERFIL
from estructo_ui.preferencias import (
    IDIOMAS, INTERVALO_MAXIMO_MIN, INTERVALO_MINIMO_MIN, TEMAS, TEMAS_DISPONIVEIS, TIPOS_PASTA, ValoresPreferencias,
)
from estructo_ui.tema.qt import icone

ABAS_CONFIGURACOES = ("Geral", "Atalhos", "Pastas", "Recuperação automática")
COL_COMANDO, COL_LOCAL, COL_ATALHO, COL_PADRAO, COL_SITUACAO = range(5)
TEXTO_EM_CONSTRUCAO = "em construção"
TEXTO_UNIDADES_PROJETO = ("Vale para projetos novos: é o perfil sugerido no assistente Novo projeto. "
                          "As unidades de um projeto existente ficam no próprio projeto "
                          "(Propriedades do projeto, grupo Unidades e norma) e não mudam aqui.")
TEXTO_TECLA_SIMPLES = ("Atalho de uma tecla só (sem Ctrl, Alt ou Shift) vale apenas nas vistas de desenho, "
                       "para não atrapalhar a digitação em campos e tabelas.")
TEXTO_RECUPERACAO = ("Enquanto houver alterações não salvas, uma cópia do projeto é gravada na pasta abaixo "
                     "a cada intervalo. Salvar normalmente apaga a cópia. Se o programa fechar de forma "
                     "inesperada, a cópia é oferecida na próxima abertura.")


class EstadoCampo(QWidget):
    """Ícone + texto (estado nunca só por cor, PLANEJAMENTO 3.1)."""

    def __init__(self) -> None:
        super().__init__()
        linha = QHBoxLayout(self)
        linha.setContentsMargins(0, 0, 0, 0)
        self.simbolo = QLabel()
        self.texto = QLabel()
        self.texto.setWordWrap(True)
        linha.addWidget(self.simbolo)
        linha.addWidget(self.texto, 1)
        self.nome_icone = ""
        self.mostrar("", "")

    def mostrar(self, nome_icone: str, texto: str) -> None:
        self.nome_icone = nome_icone
        if nome_icone:
            self.simbolo.setPixmap(icone(nome_icone).pixmap(16, 16))
        else:
            self.simbolo.clear()
        self.simbolo.setVisible(bool(nome_icone))
        self.texto.setText(texto)
        self.setVisible(bool(texto))


def _secundario(texto: str) -> QLabel:
    rotulo = QLabel(texto)
    rotulo.setWordWrap(True)
    rotulo.setProperty("papel", "secundario")
    return rotulo


def _caminho_valido(texto: str) -> bool:
    return bool(texto.strip()) and Path(texto.strip()).is_absolute()


class CampoPasta(QWidget):
    """Caminho da pasta, botão Procurar e estado (pasta inexistente ou caminho inválido)."""

    TEXTO_INEXISTENTE = "Pasta não encontrada agora; enquanto não existir, os diálogos abrem em Documentos."

    def __init__(self, titulo_dialogo: str, ao_mudar, texto_inexistente: str | None = None) -> None:
        super().__init__()
        self.titulo_dialogo = titulo_dialogo
        self.texto_inexistente = texto_inexistente or self.TEXTO_INEXISTENTE
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        linha = QHBoxLayout()
        self.editor = QLineEdit()
        self.botao = QPushButton(icone("abrir"), "Procurar…")
        linha.addWidget(self.editor, 1)
        linha.addWidget(self.botao)
        coluna.addLayout(linha)
        self.estado = EstadoCampo()
        coluna.addWidget(self.estado)
        self.botao.clicked.connect(self.procurar)
        self.editor.textChanged.connect(lambda _t: (self.atualizar(), ao_mudar()))

    def texto(self) -> str:
        return self.editor.text().strip()

    def valido(self) -> bool:
        return _caminho_valido(self.texto())

    def procurar(self) -> None:
        inicial = self.texto() if Path(self.texto()).is_dir() else ""
        escolhida = QFileDialog.getExistingDirectory(self, self.titulo_dialogo, inicial)
        if escolhida:
            self.editor.setText(str(Path(escolhida)))

    def atualizar(self) -> None:
        if not self.valido():
            self.editor.setProperty("estado", "invalido")
            self.estado.mostrar("erro", "Informe o caminho completo da pasta.")
        elif not Path(self.texto()).is_dir():
            self.editor.setProperty("estado", "aviso")
            self.estado.mostrar("aviso", self.texto_inexistente)
        else:
            self.editor.setProperty("estado", "")
            self.estado.mostrar("", "")
        self.editor.style().unpolish(self.editor)
        self.editor.style().polish(self.editor)


class JanelaConfiguracoes(QDialog):
    def __init__(self, valores: ValoresPreferencias, registro: RegistroComandos, pai: QWidget | None = None, *,
                 perfil_do_projeto: str | None = None, corrigidas: list[str] | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaConfiguracoes")
        self.setWindowTitle("Configurações do programa")
        self.resize(900, 620)
        self.iniciais = valores
        self.registro = registro
        self._atalhos_iniciais = registro.atalhos()
        self._atalhos = dict(self._atalhos_iniciais)

        coluna = QVBoxLayout(self)
        cabecalho = _secundario("Preferências deste usuário neste computador. Não ficam gravadas no projeto.")
        coluna.addWidget(cabecalho)
        if corrigidas:
            self.aviso_corrigidas = faixa_aviso(
                f"{len(corrigidas)} preferência(s) gravada(s) com valor inválido voltaram ao padrão: "
                + ", ".join(corrigidas) + ".", "ambar", "aviso")
            coluna.addWidget(self.aviso_corrigidas)
        self.abas = QTabWidget()
        self.abas.setObjectName("abasConfiguracoes")
        self.abas.addTab(self._aba_geral(valores, perfil_do_projeto), icone("menu"), ABAS_CONFIGURACOES[0])
        self.abas.addTab(self._aba_atalhos(), icone("pesquisar"), ABAS_CONFIGURACOES[1])
        self.abas.addTab(self._aba_pastas(valores), icone("abrir"), ABAS_CONFIGURACOES[2])
        self.abas.addTab(self._aba_recuperacao(valores), icone("salvar"), ABAS_CONFIGURACOES[3])
        coluna.addWidget(self.abas, 1)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self._ok)
        self.barra.cancelar.connect(self.reject)
        self._preencher_atalhos()
        self._atualizar()

    def mostrar_aba(self, nome: str) -> None:
        self.abas.setCurrentIndex(ABAS_CONFIGURACOES.index(nome))

    # --- Geral -------------------------------------------------------------------------
    def _aba_geral(self, valores: ValoresPreferencias, perfil_do_projeto: str | None) -> QWidget:
        pagina = QWidget()
        coluna = QVBoxLayout(pagina)

        grupo_unidades = QGroupBox("Unidades de apresentação")
        f = QFormLayout(grupo_unidades)
        self.perfil = QComboBox()
        self.perfil.setObjectName("perfilUnidades")
        for rotulo, dado in OPCOES_PERFIL:
            self.perfil.addItem(rotulo, dado)
        self.perfil.setCurrentIndex(max(0, self.perfil.findData(valores.perfil_unidades)))
        self.resumo_unidades = _secundario("")
        f.addRow("Perfil para projetos novos", self.perfil)
        f.addRow("", self.resumo_unidades)
        nota = faixa_aviso(TEXTO_UNIDADES_PROJETO, "info", "info")
        for rotulo in nota.findChildren(QLabel):
            rotulo.setWordWrap(True)
        f.addRow(nota)
        self.perfil_do_projeto = QLabel(
            f"Projeto aberto: {perfil_do_projeto} (força em {unidade_de_apresentacao('forca', perfil_do_projeto)})"
            if perfil_do_projeto in PERFIS else "Nenhum projeto aberto.")
        self.perfil_do_projeto.setObjectName("perfilDoProjeto")
        f.addRow("", self.perfil_do_projeto)
        coluna.addWidget(grupo_unidades)

        grupo_idioma = QGroupBox("Idioma dos rótulos")
        fi = QFormLayout(grupo_idioma)
        self.idioma = QComboBox()
        self.idioma.setObjectName("idioma")
        for codigo, nome in IDIOMAS.items():
            self.idioma.addItem(f"{nome} ({codigo})", codigo)
        self.idioma.setCurrentIndex(max(0, self.idioma.findData(valores.idioma)))
        fi.addRow("Idioma", self.idioma)
        fi.addRow("", _secundario(f"Outros idiomas: {TEXTO_EM_CONSTRUCAO}."))
        coluna.addWidget(grupo_idioma)

        grupo_tema = QGroupBox("Tema")
        ft = QFormLayout(grupo_tema)
        self.tema = QComboBox()
        self.tema.setObjectName("tema")
        modelo: QStandardItemModel = self.tema.model()
        for codigo, nome in TEMAS.items():
            disponivel = codigo in TEMAS_DISPONIVEIS
            self.tema.addItem(nome if disponivel else f"{nome} ({TEXTO_EM_CONSTRUCAO})", codigo)
            item = modelo.item(self.tema.count() - 1)
            item.setEnabled(disponivel)
            if not disponivel:
                item.setToolTip("Os tokens visuais ainda só têm o tema claro.")
        self.tema.setCurrentIndex(max(0, self.tema.findData(valores.tema)))
        ft.addRow("Tema", self.tema)
        ft.addRow("", _secundario(f"Tema escuro: {TEXTO_EM_CONSTRUCAO} (as cores das áreas gráficas mudam por "
                                  "tokens, sem mudar a disposição das telas)."))
        coluna.addWidget(grupo_tema)
        coluna.addStretch(1)

        self.perfil.currentIndexChanged.connect(lambda _i: self._atualizar())
        self.idioma.currentIndexChanged.connect(lambda _i: self._atualizar())
        self.tema.currentIndexChanged.connect(lambda _i: self._atualizar())
        return pagina

    # --- Atalhos -----------------------------------------------------------------------
    def _aba_atalhos(self) -> QWidget:
        pagina = QWidget()
        coluna = QVBoxLayout(pagina)
        linha = QHBoxLayout()
        self.filtro = QLineEdit()
        self.filtro.setObjectName("filtroAtalhos")
        self.filtro.setPlaceholderText("Filtrar por comando, aba ou atalho")
        self.filtro.addAction(icone("pesquisar"), QLineEdit.ActionPosition.LeadingPosition)
        self.filtro.setClearButtonEnabled(True)
        linha.addWidget(self.filtro, 1)
        self.botao_restaurar_todos = QPushButton(icone("desfazer"), "Restaurar todos os padrões")
        linha.addWidget(self.botao_restaurar_todos)
        coluna.addLayout(linha)
        self.estado_atalhos = EstadoCampo()
        self.estado_atalhos.setObjectName("estadoAtalhos")
        coluna.addWidget(self.estado_atalhos)

        self.tabela_atalhos = QTableWidget(0, 5)
        self.tabela_atalhos.setObjectName("tabelaAtalhos")
        self.tabela_atalhos.setHorizontalHeaderLabels(["Comando", "Aba › grupo", "Atalho", "Padrão", "Situação"])
        self.tabela_atalhos.verticalHeader().setVisible(False)
        self.tabela_atalhos.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela_atalhos.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabela_atalhos.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela_atalhos.setAlternatingRowColors(True)
        cab = self.tabela_atalhos.horizontalHeader()
        cab.setSectionResizeMode(COL_COMANDO, QHeaderView.ResizeMode.ResizeToContents)
        cab.setSectionResizeMode(COL_LOCAL, QHeaderView.ResizeMode.ResizeToContents)
        cab.setSectionResizeMode(COL_ATALHO, QHeaderView.ResizeMode.ResizeToContents)
        cab.setSectionResizeMode(COL_PADRAO, QHeaderView.ResizeMode.ResizeToContents)
        cab.setSectionResizeMode(COL_SITUACAO, QHeaderView.ResizeMode.Stretch)
        coluna.addWidget(self.tabela_atalhos, 1)

        editor = QGroupBox("Atalho do comando selecionado")
        linha_editor = QHBoxLayout(editor)
        self.rotulo_selecionado = QLabel("Selecione um comando na lista.")
        self.rotulo_selecionado.setObjectName("comandoSelecionado")
        self.editor_atalho = QKeySequenceEdit()
        self.editor_atalho.setObjectName("editorAtalho")
        self.editor_atalho.setMaximumSequenceLength(1)
        self.editor_atalho.setClearButtonEnabled(True)
        self.botao_sem_atalho = QPushButton("Sem atalho")
        self.botao_padrao = QPushButton("Voltar ao padrão")
        linha_editor.addWidget(self.rotulo_selecionado, 1)
        linha_editor.addWidget(QLabel("Atalho"))
        linha_editor.addWidget(self.editor_atalho)
        linha_editor.addWidget(self.botao_sem_atalho)
        linha_editor.addWidget(self.botao_padrao)
        coluna.addWidget(editor)
        coluna.addWidget(_secundario(TEXTO_TECLA_SIMPLES))

        self.filtro.textChanged.connect(lambda _t: self._filtrar())
        self.tabela_atalhos.itemSelectionChanged.connect(self._ao_selecionar_atalho)
        self.editor_atalho.keySequenceChanged.connect(self._ao_editar_atalho)
        self.botao_sem_atalho.clicked.connect(lambda: self.definir_atalho_pendente(self.comando_selecionado(), ""))
        self.botao_padrao.clicked.connect(self._voltar_ao_padrao)
        self.botao_restaurar_todos.clicked.connect(self.restaurar_todos_os_padroes)
        self._linha_de: dict[str, int] = {}
        self._editando = False
        return pagina

    def _preencher_atalhos(self) -> None:
        comandos = self.registro.todos()
        self.tabela_atalhos.setRowCount(len(comandos))
        for linha, c in enumerate(comandos):
            self._linha_de[c.id] = linha
            item = QTableWidgetItem(icone(c.icone), c.rotulo)
            item.setData(Qt.ItemDataRole.UserRole, c.id)
            self.tabela_atalhos.setItem(linha, COL_COMANDO, item)
            local = f"{c.aba} › {c.grupo}" if c.aba else "Geral (fora do ribbon)"
            self.tabela_atalhos.setItem(linha, COL_LOCAL, QTableWidgetItem(local))
            self.tabela_atalhos.setItem(linha, COL_ATALHO, QTableWidgetItem())
            self.tabela_atalhos.setItem(linha, COL_PADRAO, QTableWidgetItem(c.atalho_padrao or "—"))
            self.tabela_atalhos.setItem(linha, COL_SITUACAO, QTableWidgetItem())
        self._mostrar_atalhos()
        self._ao_selecionar_atalho()

    def conflitos(self) -> dict[str, list[str]]:
        return conflitos_de_atalho(self._atalhos)

    def _mostrar_atalhos(self) -> None:
        conflitos = self.conflitos()
        for id_comando, linha in self._linha_de.items():
            atual = self._atalhos[id_comando]
            self.tabela_atalhos.item(linha, COL_ATALHO).setText(atual or "—")
            situacao = self.tabela_atalhos.item(linha, COL_SITUACAO)
            if id_comando in conflitos:
                outros = ", ".join(f"'{self.registro.obter(o).rotulo}'" for o in conflitos[id_comando])
                situacao.setIcon(icone("erro"))
                situacao.setText(f"Conflito: {atual} também é de {outros}")
            elif atual != sequencia_normalizada(self.registro.obter(id_comando).atalho_padrao):
                situacao.setIcon(icone("info"))
                situacao.setText("Alterado pelo usuário")
            else:
                # padrão: sem ícone, para o conflito e a alteração se destacarem na lista
                situacao.setIcon(QIcon())
                situacao.setText("Padrão" if atual else "")
        quantos = len(conflitos)
        if quantos:
            self.estado_atalhos.mostrar("erro", f"{quantos} comandos com atalho repetido. Troque um deles para "
                                                "poder confirmar.")
        else:
            self.estado_atalhos.mostrar("ok", "Nenhum atalho repetido.")
        self._filtrar()

    def _filtrar(self) -> None:
        from estructo_ui.comandos import normalizar
        alvo = normalizar(self.filtro.text().strip())
        for id_comando, linha in self._linha_de.items():
            textos = " ".join(normalizar(self.tabela_atalhos.item(linha, col).text())
                              for col in (COL_COMANDO, COL_LOCAL, COL_ATALHO))
            self.tabela_atalhos.setRowHidden(linha, bool(alvo) and alvo not in textos)

    def comando_selecionado(self) -> str | None:
        linhas = self.tabela_atalhos.selectionModel().selectedRows()
        if not linhas:
            return None
        return self.tabela_atalhos.item(linhas[0].row(), COL_COMANDO).data(Qt.ItemDataRole.UserRole)

    def selecionar_comando(self, id_comando: str) -> None:
        self.tabela_atalhos.selectRow(self._linha_de[id_comando])

    def _ao_selecionar_atalho(self) -> None:
        id_comando = self.comando_selecionado()
        habilitado = id_comando is not None
        for w in (self.editor_atalho, self.botao_sem_atalho, self.botao_padrao):
            w.setEnabled(habilitado)
        self._editando = True
        try:
            if id_comando is None:
                self.rotulo_selecionado.setText("Selecione um comando na lista.")
                self.editor_atalho.clear()
            else:
                self.rotulo_selecionado.setText(self.registro.obter(id_comando).rotulo)
                self.editor_atalho.setKeySequence(QKeySequence(self._atalhos[id_comando]))
        finally:
            self._editando = False

    def _ao_editar_atalho(self, sequencia: QKeySequence) -> None:
        if self._editando:
            return
        self.definir_atalho_pendente(self.comando_selecionado(), sequencia.toString())

    def _voltar_ao_padrao(self) -> None:
        id_comando = self.comando_selecionado()
        if id_comando is not None:
            self.definir_atalho_pendente(id_comando, self.registro.obter(id_comando).atalho_padrao)

    def definir_atalho_pendente(self, id_comando: str | None, texto: str) -> None:
        """Muda o atalho na lista (só grava no OK). Conflito fica marcado e impede o OK."""
        if id_comando is None:
            return
        self._atalhos[id_comando] = sequencia_normalizada(texto)
        if self.comando_selecionado() == id_comando:
            self._ao_selecionar_atalho()
        self._mostrar_atalhos()
        self._atualizar()

    def restaurar_todos_os_padroes(self) -> None:
        self._atalhos = {c.id: sequencia_normalizada(c.atalho_padrao) for c in self.registro.todos()}
        self._ao_selecionar_atalho()
        self._mostrar_atalhos()
        self._atualizar()

    def atalhos_alterados(self) -> dict[str, str]:
        return {i: t for i, t in self._atalhos.items() if t != self._atalhos_iniciais[i]}

    # --- Pastas ------------------------------------------------------------------------
    def _aba_pastas(self, valores: ValoresPreferencias) -> QWidget:
        pagina = QWidget()
        coluna = QVBoxLayout(pagina)
        grupo = QGroupBox("Pastas padrão dos diálogos de arquivo")
        f = QFormLayout(grupo)
        self.pastas: dict[str, CampoPasta] = {}
        usos = {"projetos": "Abrir e salvar projeto.",
                "bibliotecas": "Aplicar biblioteca e salvar como biblioteca.",
                "exportacoes": f"Exportações (DXF, IFC, PDF): {TEXTO_EM_CONSTRUCAO}; a pasta fica guardada para elas."}
        for tipo, nome in TIPOS_PASTA.items():
            campo = CampoPasta(f"Pasta de {nome.lower()}", self._atualizar)
            campo.setObjectName(f"pasta_{tipo}")
            campo.editor.setText(valores.pastas.get(tipo, ""))
            campo.atualizar()
            self.pastas[tipo] = campo
            f.addRow(nome, campo)
            f.addRow("", _secundario(usos[tipo]))
        coluna.addWidget(grupo)
        coluna.addStretch(1)
        return pagina

    # --- Recuperação -------------------------------------------------------------------
    def _aba_recuperacao(self, valores: ValoresPreferencias) -> QWidget:
        pagina = QWidget()
        coluna = QVBoxLayout(pagina)
        grupo = QGroupBox("Recuperação automática")
        f = QFormLayout(grupo)
        self.recuperacao_ativa = QCheckBox("Salvar cópia de recuperação do projeto aberto")
        self.recuperacao_ativa.setObjectName("recuperacaoAtiva")
        self.recuperacao_ativa.setChecked(valores.recuperacao_ativa)
        self.intervalo = QSpinBox()
        self.intervalo.setObjectName("intervaloRecuperacao")
        self.intervalo.setRange(INTERVALO_MINIMO_MIN, INTERVALO_MAXIMO_MIN)
        self.intervalo.setSuffix(" min")
        self.intervalo.setValue(valores.recuperacao_intervalo_min)
        self.intervalo.setToolTip(f"De {INTERVALO_MINIMO_MIN} a {INTERVALO_MAXIMO_MIN} minutos")
        self.pasta_recuperacao = CampoPasta("Pasta das cópias de recuperação", self._atualizar,
                                            "Pasta ainda não existe; é criada na primeira cópia.")
        self.pasta_recuperacao.setObjectName("pastaRecuperacao")
        self.pasta_recuperacao.editor.setText(valores.recuperacao_pasta)
        self.pasta_recuperacao.atualizar()
        f.addRow(self.recuperacao_ativa)
        f.addRow("Intervalo", self.intervalo)
        f.addRow("Pasta", self.pasta_recuperacao)
        f.addRow("", _secundario(TEXTO_RECUPERACAO + " Prefira uma pasta local, fora da sincronização "
                                 "com a nuvem."))
        coluna.addWidget(grupo)
        coluna.addStretch(1)
        self.recuperacao_ativa.toggled.connect(lambda _m: self._atualizar())
        self.intervalo.valueChanged.connect(lambda _v: self._atualizar())
        return pagina

    # --- resultado ---------------------------------------------------------------------
    def valores(self) -> ValoresPreferencias:
        return ValoresPreferencias(
            perfil_unidades=self.perfil.currentData(), idioma=self.idioma.currentData(), tema=self.tema.currentData(),
            pastas={t: c.texto() for t, c in self.pastas.items()},
            recuperacao_ativa=self.recuperacao_ativa.isChecked(),
            recuperacao_intervalo_min=self.intervalo.value(),
            recuperacao_pasta=self.pasta_recuperacao.texto())

    def erros(self) -> list[str]:
        erros = []
        if self.conflitos():
            erros.append("atalhos repetidos (aba Atalhos)")
        for tipo, campo in self.pastas.items():
            if not campo.valido():
                erros.append(f"pasta de {TIPOS_PASTA[tipo].lower()} sem caminho completo")
        if not self.pasta_recuperacao.valido():
            erros.append("pasta de recuperação sem caminho completo")
        return erros

    def alterado(self) -> bool:
        return self.valores() != self.iniciais or bool(self.atalhos_alterados())

    def _atualizar(self) -> None:
        if not hasattr(self, "barra"):
            return   # ainda montando as abas
        perfil = self.perfil.currentData()
        self.resumo_unidades.setText(" · ".join(
            f"{nome} {unidade_de_apresentacao(g, perfil)}" for nome, g in (
                ("força", "forca"), ("momento", "momento"), ("cargas", "pressao"), ("comprimentos", "comprimento"),
                ("seções", "dimensao_secao"), ("armadura", "comprimento_armadura"), ("resistência", "resistencia"))))
        ativa = self.recuperacao_ativa.isChecked()
        self.intervalo.setEnabled(ativa)
        self.pasta_recuperacao.setEnabled(ativa)
        erros = self.erros()
        alterado = self.alterado()
        self.barra.botao_aplicar.setEnabled(alterado and not erros)
        if erros:
            self.barra.motivo.setText("Corrija: " + "; ".join(erros))
        else:
            self.barra.motivo.setText("" if alterado else "Nada alterado")

    def _ok(self) -> None:
        if self.barra.botao_aplicar.isEnabled():
            self.accept()


__all__ = ["JanelaConfiguracoes", "ABAS_CONFIGURACOES", "TEXTO_EM_CONSTRUCAO"]
