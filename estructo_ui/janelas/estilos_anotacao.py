"""Estilos de anotação (pedido do Eng. Rodrigo, 11/11/2026 09h20): tag, texto com chamada, nota e título da planta.

À esquerda, o tipo e os estilos dele (o em uso marcado com ★); à direita, os valores do estilo escolhido (altura em mm
de papel, fonte, negrito, itálico, cor e o que é do tipo). Novo, duplicar, renomear, excluir e "usar nos novos".
Embaixo: gravar o conjunto como o padrão do usuário (edifícios novos começam com ele), voltar ao padrão do usuário,
exportar e importar (.ESTANOT). O domínio está em `estructo.desenho.estilos_anotacao`.
"""
from __future__ import annotations

import copy

from PySide6.QtCore import QLocale, Signal
from PySide6.QtGui import QUndoCommand
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout,
    QInputDialog, QLabel, QListWidget, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from estructo.desenho import estilos_anotacao as ea
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

CORES_ESTILO = (("Cor da layer", ""), ("Vermelho", "#FF0000"), ("Amarelo", "#FFFF00"), ("Verde", "#00FF00"),
                ("Ciano", "#00FFFF"), ("Azul", "#0000FF"), ("Magenta", "#FF00FF"), ("Cinza", "#808080"),
                ("Branco", "#FFFFFF"))
CORES_FUNDO = (("Amarelo", "#FFF176"), ("Laranja", "#FFD180"), ("Verde", "#B9F6CA"), ("Azul", "#80D8FF"),
               ("Rosa", "#FF8A80"), ("Lilás", "#E1BEE7"), ("Cinza", "#E0E0E0"))
ROTULOS = {"altura_texto": "Altura do texto", "fonte": "Fonte", "negrito": "Negrito", "italico": "Itálico",
           "cor": "Cor", "terminacao": "Ponta da chamada", "forma_tag": "Forma da tag",
           "margem": "Margem do texto à borda", "borda": "Estilo da borda", "espessura_borda": "Espessura da borda",
           "largura": "Largura da caixa", "cor_fundo": "Cor do fundo", "opacidade": "Opacidade (0 a 1)"}
MARCA_EM_USO = "  ★ em uso"


class SubstituirEstilosAnotacao(QUndoCommand):
    """Troca os estilos de anotação do edifício (pilha das configurações, como o esquema de plotagem)."""

    def __init__(self, projeto, edificio, dados: dict) -> None:
        super().__init__(f"Estilos de anotação de {edificio.nome}")
        self.projeto, self.edificio = projeto, edificio
        self.antes, self.depois = copy.deepcopy(edificio.estilos_anotacao or {}), copy.deepcopy(dados)

    def _aplicar(self, valor: dict) -> None:
        self.edificio.estilos_anotacao = copy.deepcopy(valor)
        if hasattr(self.projeto, "registrar_alteracao"):
            self.projeto.registrar_alteracao()

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


class JanelaEstilosAnotacao(QDialog):
    padraoGravado = Signal(dict)          # "Gravar como meu padrão": a janela principal grava nas configurações

    def __init__(self, dados: dict | None, padrao_usuario: dict | None = None, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaEstilosAnotacao")
        self.setWindowTitle("Estilos de anotação")
        self.resize(760, 520)
        self._original = ea.para_dados(self._ler(dados))
        self.conjunto = self._ler(dados)
        self.padrao_usuario = copy.deepcopy(padrao_usuario or {})
        self._carregando = False
        self.renomeados: dict[tuple[str, str], str] = {}   # (tipo, nome original) → nome novo: os desenhos acompanham
        coluna = QVBoxLayout(self)
        aviso = QLabel("O estilo em uso vale para os desenhos novos; mudar um estilo muda os desenhos dele. "
                       "Tamanhos em mm no papel (seguem a escala da vista). Os estilos ficam no edifício e vão no "
                       "template.")
        aviso.setWordWrap(True)
        pintar(aviso, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(aviso)
        meio = QHBoxLayout()
        esquerda = QVBoxLayout()
        self.tipo = QComboBox()
        self.tipo.setObjectName("campo_tipo")
        for t in ea.TIPOS:
            self.tipo.addItem(ea.NOMES_TIPO[t], t)
        self.tipo.currentIndexChanged.connect(lambda *_: self._listar())
        esquerda.addWidget(self.tipo)
        self.lista = QListWidget()
        self.lista.setObjectName("listaEstilos")
        self.lista.currentRowChanged.connect(lambda *_: self._mostrar())
        esquerda.addWidget(self.lista, 1)
        botoes = QHBoxLayout()
        self.botoes: dict[str, QPushButton] = {}
        for chave, rotulo, acao in (("novo", "Novo…", self.novo), ("duplicar", "Duplicar…", self.duplicar),
                                    ("renomear", "Renomear…", self.renomear), ("excluir", "Excluir", self.excluir)):
            b = QPushButton(rotulo)
            b.setObjectName(f"botao_{chave}")
            b.clicked.connect(lambda _=False, f=acao: f())
            self.botoes[chave] = b
            botoes.addWidget(b)
        esquerda.addLayout(botoes)
        usar = QPushButton("Usar nos novos")
        usar.setObjectName("botao_usar")
        usar.clicked.connect(lambda: self.usar_nos_novos())
        self.botoes["usar"] = usar
        esquerda.addWidget(usar)
        meio.addLayout(esquerda, 1)

        self.form = QFormLayout()
        self.campos: dict[str, QWidget] = {}
        self.linhas: dict[str, tuple[QLabel, QWidget]] = {}
        for campo in ("altura_texto", "fonte", "negrito", "italico", "cor", "terminacao", "forma_tag", "margem",
                      "borda", "espessura_borda", "largura", "cor_fundo", "opacidade"):
            widget = self._campo(campo)
            rotulo = QLabel(ROTULOS[campo])
            self.form.addRow(rotulo, widget)
            self.linhas[campo] = (rotulo, widget)
        direita = QWidget()
        direita.setLayout(self.form)
        meio.addWidget(direita, 2)
        coluna.addLayout(meio, 1)

        arquivos = QHBoxLayout()
        for chave, rotulo, acao in (("gravar_padrao", "Gravar como meu padrão", self.gravar_padrao),
                                    ("usar_padrao", "Voltar ao meu padrão", self.usar_padrao),
                                    ("exportar", "Exportar…", self.exportar), ("importar", "Importar…", self.importar)):
            b = QPushButton(rotulo)
            b.setObjectName(f"botao_{chave}")
            b.clicked.connect(lambda _=False, f=acao: f())
            self.botoes[chave] = b
            arquivos.addWidget(b)
        arquivos.addStretch(1)
        coluna.addLayout(arquivos)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self._listar()

    @staticmethod
    def _ler(dados) -> ea.EstilosAnotacao:
        try:
            return ea.ler(dados or {})
        except ea.EstilosAnotacaoInvalidos:
            return ea.ler({})

    # --- campos -------------------------------------------------------------------------
    def _campo(self, campo: str) -> QWidget:
        if campo in ea.FAIXAS:
            w = QDoubleSpinBox()
            w.setRange(*ea.FAIXAS[campo])
            w.setDecimals(2)
            w.setSingleStep(0.05 if campo in ("espessura_borda", "opacidade") else 0.25)
            w.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
            if campo != "opacidade":
                w.setSuffix(" mm")
            w.valueChanged.connect(lambda *_: self._editar())
        elif campo in ea.ESCOLHAS:
            w = QComboBox()
            w.addItems(list(ea.ESCOLHAS[campo]))
            w.currentIndexChanged.connect(lambda *_: self._editar())
        elif campo in ("negrito", "italico"):
            w = QCheckBox()
            w.toggled.connect(lambda *_: self._editar())
        else:                                                   # cor e cor do fundo
            combo = QComboBox()
            for nome, valor in (CORES_ESTILO if campo == "cor" else CORES_FUNDO):
                combo.addItem(nome, valor)
            combo.currentIndexChanged.connect(lambda *_: self._editar())
            self.campos[campo] = combo
            combo.setObjectName(f"campo_{campo}")
            outra = QPushButton("Outra cor…")
            outra.clicked.connect(lambda _=False, c=campo: self._outra_cor(c))
            w = QWidget()
            linha = QHBoxLayout(w)
            linha.setContentsMargins(0, 0, 0, 0)
            linha.addWidget(combo, 1)
            linha.addWidget(outra)
            return w
        w.setObjectName(f"campo_{campo}")
        self.campos[campo] = w
        return w

    def _outra_cor(self, campo: str) -> None:
        from PySide6.QtGui import QColor
        escolhida = QColorDialog.getColor(QColor(self.campos[campo].currentData() or "#FFFFFF"), self, ROTULOS[campo])
        if escolhida.isValid():
            self.definir_cor(campo, escolhida.name().upper())

    def definir_cor(self, campo: str, valor: str) -> None:
        combo = self.campos[campo]
        if combo.findData(valor) < 0:
            combo.addItem(valor, valor)
        combo.setCurrentIndex(combo.findData(valor))

    def _valor(self, campo: str):
        w = self.campos[campo]
        if isinstance(w, QDoubleSpinBox):
            return round(w.value(), 2)
        if isinstance(w, QCheckBox):
            return w.isChecked()
        if campo in ("cor", "cor_fundo"):
            return w.currentData() or ""
        return w.currentText()

    def _definir(self, campo: str, valor) -> None:
        w = self.campos[campo]
        if isinstance(w, QDoubleSpinBox):
            w.setValue(float(valor))
        elif isinstance(w, QCheckBox):
            w.setChecked(bool(valor))
        elif campo in ("cor", "cor_fundo"):
            self.definir_cor(campo, valor)
        else:
            w.setCurrentText(valor)

    # --- lista --------------------------------------------------------------------------
    def tipo_atual(self) -> str:
        return self.tipo.currentData()

    def estilo_atual(self) -> ea.EstiloAnotacao | None:
        estilos = self.conjunto.do_tipo(self.tipo_atual())
        k = self.lista.currentRow()
        return estilos[k] if 0 <= k < len(estilos) else None

    def _listar(self, nome: str | None = None) -> None:
        tipo = self.tipo_atual()
        estilos = self.conjunto.do_tipo(tipo)
        anterior = nome or (self.estilo_atual().nome if self.lista.count() and self.estilo_atual() else None)
        self.lista.blockSignals(True)
        self.lista.clear()
        for e in estilos:
            self.lista.addItem(e.nome + (MARCA_EM_USO if self.conjunto.em_uso.get(tipo) == e.nome else ""))
        nomes = [e.nome for e in estilos]
        self.lista.setCurrentRow(nomes.index(nome) if nome in nomes else
                                 nomes.index(self.conjunto.em_uso.get(tipo, ea.NOME_PADRAO))
                                 if self.conjunto.em_uso.get(tipo) in nomes and anterior is None else 0)
        self.lista.blockSignals(False)
        self._mostrar()

    def _mostrar(self) -> None:
        est = self.estilo_atual()
        if est is None:
            return
        self._carregando = True
        for campo, (rotulo, widget) in self.linhas.items():
            visivel = campo in ea.CAMPOS[est.tipo]
            rotulo.setVisible(visivel)
            widget.setVisible(visivel)
            self._definir(campo, getattr(est, campo))
        self._carregando = False
        padrao = est.nome == ea.NOME_PADRAO
        self.botoes["renomear"].setEnabled(not padrao)
        self.botoes["excluir"].setEnabled(not padrao)
        self.botoes["usar"].setEnabled(self.conjunto.em_uso.get(est.tipo) != est.nome)
        self._atualizar()

    def _editar(self) -> None:
        if self._carregando:
            return
        est = self.estilo_atual()
        if est is None:
            return
        for campo in ea.CAMPOS[est.tipo]:
            setattr(est, campo, self._valor(campo))
        self._atualizar()

    # --- ações --------------------------------------------------------------------------
    def perguntar_nome(self, titulo: str, atual: str = "") -> str | None:
        """Gancho dos testes."""
        nome, ok = QInputDialog.getText(self, titulo, "Nome do estilo:", text=atual)
        return nome.strip() if ok and nome.strip() else None

    def _nome_livre(self, nome: str) -> bool:
        if self.conjunto.estilo(self.tipo_atual(), nome) is not None:
            self.barra.motivo.setText(f"Já existe o estilo {nome} neste tipo")
            return False
        return True

    def novo(self, nome: str | None = None) -> bool:
        nome = nome or self.perguntar_nome("Novo estilo")
        if not nome or not self._nome_livre(nome):
            return False
        est = ea.padrao_do_tipo(self.tipo_atual())
        est.nome = nome
        self.conjunto.estilos.append(est)
        self._listar(nome)
        return True

    def duplicar(self, nome: str | None = None) -> bool:
        base = self.estilo_atual()
        nome = nome or self.perguntar_nome("Duplicar estilo", f"{base.nome} (cópia)")
        if not nome or not self._nome_livre(nome):
            return False
        est = copy.deepcopy(base)
        est.nome = nome
        self.conjunto.estilos.append(est)
        self._listar(nome)
        return True

    def renomear(self, nome: str | None = None) -> bool:
        est = self.estilo_atual()
        if est is None or est.nome == ea.NOME_PADRAO:
            return False
        nome = nome or self.perguntar_nome("Renomear estilo", est.nome)
        if not nome or nome == est.nome or not self._nome_livre(nome):
            return False
        if self.conjunto.em_uso.get(est.tipo) == est.nome:
            self.conjunto.em_uso[est.tipo] = nome
        original = next((k[1] for k, v in self.renomeados.items() if k[0] == est.tipo and v == est.nome), est.nome)
        self.renomeados[(est.tipo, original)] = nome
        est.nome = nome
        self._listar(nome)
        return True

    def excluir(self) -> bool:
        est = self.estilo_atual()
        if est is None or est.nome == ea.NOME_PADRAO:
            return False
        self.conjunto.estilos.remove(est)
        if self.conjunto.em_uso.get(est.tipo) == est.nome:
            self.conjunto.em_uso[est.tipo] = ea.NOME_PADRAO
        self._listar(ea.NOME_PADRAO)
        return True

    def usar_nos_novos(self) -> None:
        est = self.estilo_atual()
        if est is not None:
            self.conjunto.em_uso[est.tipo] = est.nome
            self._listar(est.nome)

    def gravar_padrao(self) -> None:
        self.padrao_usuario = self.dados()
        self.padraoGravado.emit(copy.deepcopy(self.padrao_usuario))
        self.barra.motivo.setText("Gravado como o seu padrão (edifícios novos começam com estes estilos)")

    def usar_padrao(self) -> None:
        self.conjunto = self._ler(self.padrao_usuario)
        self._listar()

    def exportar(self, caminho: str | None = None) -> bool:
        if caminho is None:
            caminho, _ = QFileDialog.getSaveFileName(self, "Exportar estilos de anotação", "",
                                                     f"Estilos de anotação (*{ea.EXTENSAO})")
            if not caminho:
                return False
            if not caminho.upper().endswith(ea.EXTENSAO):
                caminho += ea.EXTENSAO
        ea.exportar(self.dados(), caminho)
        return True

    def importar(self, caminho: str | None = None) -> bool:
        if caminho is None:
            caminho, _ = QFileDialog.getOpenFileName(self, "Importar estilos de anotação", "",
                                                     f"Estilos de anotação (*{ea.EXTENSAO} *.estanot *.json)")
            if not caminho:
                return False
        try:
            self.conjunto = ea.ler(ea.importar(caminho))
        except ea.EstilosAnotacaoInvalidos as erro:
            QMessageBox.critical(self, "Estilos de anotação", f"{caminho}\n\n{erro}")
            return False
        self._listar()
        return True

    # --- resultado ----------------------------------------------------------------------
    def dados(self) -> dict:
        return ea.para_dados(self.conjunto)

    def alterado(self) -> bool:
        return self.dados() != self._original

    def _atualizar(self) -> None:
        alterado = self.alterado()
        self.barra.botao_aplicar.setEnabled(alterado)
        if not self.barra.motivo.text().startswith("Gravado"):
            self.barra.motivo.setText("" if alterado else "Nada alterado")

