"""BP.1: central de perfis e materiais (pedido do Eng. Rodrigo, 26/12/2026): a biblioteca padrão por categorias, os perfis e os materiais do
escritório e as propriedades com que o cálculo trabalha. As regras são de `estructo.aco.biblioteca`; aqui só a tela.

Cada mudança grava na hora no arquivo da biblioteca, lido de novo antes: outra máquina pode ter gravado nele.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QAbstractTableModel, QLocale, QModelIndex, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout,
                               QHeaderView, QInputDialog, QLabel, QLineEdit, QMessageBox, QPushButton, QSplitter, QTableView, QTableWidget,
                               QTableWidgetItem, QTabWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from estructo.aco import biblioteca as bb
from estructo.modelo import perfis_metalicos as pf
from estructo.unidades import formatar_numero
from estructo_ui.janelas.central_fechamentos import PainelFechamentos
from estructo_ui.janelas.central_materiais import PainelMateriais
from estructo_ui.janelas.croqui_perfil_metalico import CroquiPerfil
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

FABRICA, ESCRITORIO, PROJETO = "Biblioteca padrão", "Biblioteca do escritório", "Do projeto aberto"
PAPEL = Qt.ItemDataRole.UserRole
FILTRO = f"Perfis e materiais (*{bb.EXTENSAO})"
_USO, _NOME, _MEDIDAS = 0, 1, ("h", "b", "tw", "tf", "b_inf", "tf_inf", "enrijecedor")
_DE_BAIXO = {"b_inf": 0, "tf_inf": 1}
_TITULO = {"h": "d\nmm", "b": "b\nmm", "tw": "tw\nmm", "tf": "tf\nmm", "b_inf": "bi\nmm", "tf_inf": "tfi\nmm", "enrijecedor": "D\nmm"}
_LARGURA = {"Massa": 58, "A": 56, "Ix": 74, "Iy": 66}
_DICA = {"h": "Altura ou diâmetro", "b": "Largura", "tw": "Espessura da alma, da chapa ou da parede", "tf": "Espessura da mesa", "b_inf": "Largura da mesa de baixo",
         "tf_inf": "Espessura da mesa de baixo", "enrijecedor": "Enrijecedor de borda"}


class ModeloPerfis(QAbstractTableModel):
    """As propriedades de cada perfil só são calculadas na linha que aparece, ou todas ao ordenar por uma delas."""

    def __init__(self, ao_marcar) -> None:
        super().__init__()
        self.perfis: list[pf.Perfil] = []
        self.colunas: list[str] = ["", "Perfil"]
        self._ao_marcar = ao_marcar
        self._props: dict[str, dict[str, tuple[float, int]]] = {}

    def definir(self, perfis: list[pf.Perfil]) -> None:
        self.beginResetModel()
        self.perfis, self._props = list(perfis), {}
        formas = {p.forma for p in perfis}
        fora = ({"tf"} if formas <= {"L", "TC", "TR", "Ue", "2L", "2Ue", "2U"} or {p.familia for p in perfis} <= set(pf.DOBRADOS) else set()) \
            | (set() if formas & {"Ue", "2Ue"} else {"enrijecedor"}) | ({"b"} if formas == {"TC"} else set()) \
            | (set() if any(p.mesas for p in perfis) else set(_DE_BAIXO))
        self.medidas = [m for m in _MEDIDAS if m not in fora]
        self.colunas = ["", "Perfil", "Massa\nkg/m", *(_TITULO[m] for m in self.medidas), "A\ncm²", "Ix\ncm⁴", "Wx\ncm³", "Zx\ncm³",
                        "Iy\ncm⁴", "Wy\ncm³"]
        self.endResetModel()

    def rowCount(self, _pai=QModelIndex()) -> int:  # noqa: N802, B008
        return len(self.perfis)

    def columnCount(self, _pai=QModelIndex()) -> int:  # noqa: N802, B008
        return len(self.colunas)

    def valor(self, p: pf.Perfil, c: int) -> tuple[float, int]:
        if 3 <= c < 3 + len(self.medidas):
            m = self.medidas[c - 3]
            if m in _DE_BAIXO:
                return pf.mesas_do_i(p)[1][_DE_BAIXO[m]] if p.forma == "I" else 0.0, -1
            return pf.mesas_do_i(p)[0][m == "tf"] if p.mesas and m in ("b", "tf") else getattr(p, m), -1
        if p.nome not in self._props:
            self._props[p.nome] = {s: (v, casas) for s, v, _u, casas in bb.propriedades(p)}
        return self._props[p.nome][self.colunas[c].split("\n")[0]]

    def data(self, i, papel=Qt.ItemDataRole.DisplayRole):
        p = self.perfis[i.row()]
        c = i.column()
        if papel == Qt.ItemDataRole.DisplayRole:
            if c == _USO:
                return None
            if c == _NOME:
                return p.nome
            v, casas = self.valor(p, c)
            return pf._mm(round(v, 2)) if casas < 0 else formatar_numero(v, casas)
        if papel == Qt.ItemDataRole.CheckStateRole and c == _USO:
            return Qt.CheckState.Unchecked if pf.fora_de_uso(p) else Qt.CheckState.Checked
        if papel == Qt.ItemDataRole.TextAlignmentRole and c > _NOME:
            return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        if papel == Qt.ItemDataRole.ForegroundRole and pf.fora_de_uso(p):
            return QColor(CORES.texto_desabilitado)
        if papel == Qt.ItemDataRole.ToolTipRole and c == _USO:
            if p.categoria:
                return "Perfil do escritório: aparece em todas as listas"
            return "Segue os perfis de que é feito" if p.nome != pf.nome_do_componente(p) else "Marcado: aparece nas listas e na busca do mais leve"
        return None

    def headerData(self, k, orientacao, papel=Qt.ItemDataRole.DisplayRole):  # noqa: N802
        if orientacao != Qt.Orientation.Horizontal:
            return None
        if papel == Qt.ItemDataRole.DisplayRole:
            return self.colunas[k] or "Uso"
        if papel == Qt.ItemDataRole.ToolTipRole and 3 <= k < 3 + len(self.medidas):
            return _DICA[self.medidas[k - 3]]
        return None

    def flags(self, i):
        marca = i.column() == _USO and pode_tirar_de_uso(self.perfis[i.row()])
        return super().flags(i) | (Qt.ItemFlag.ItemIsUserCheckable if marca else Qt.ItemFlag.NoItemFlags)

    def setData(self, i, valor, papel=Qt.ItemDataRole.EditRole):  # noqa: N802
        if papel != Qt.ItemDataRole.CheckStateRole:
            return False
        return self._ao_marcar([self.perfis[i.row()].nome], Qt.CheckState(valor) == Qt.CheckState.Checked)

    def sort(self, c, ordem=Qt.SortOrder.AscendingOrder):
        if c < 0 or not self.perfis:
            return
        self.layoutAboutToBeChanged.emit()
        antes = self.persistentIndexList()
        nomes = [self.perfis[i.row()].nome for i in antes]
        chave = (lambda p: pf.fora_de_uso(p)) if c == _USO else (lambda p: p.nome) if c == _NOME else (lambda p: self.valor(p, c)[0])
        self.perfis.sort(key=chave, reverse=ordem == Qt.SortOrder.DescendingOrder)
        linha = {p.nome: r for r, p in enumerate(self.perfis)}
        self.changePersistentIndexList(antes, [self.index(linha[n], i.column()) for n, i in zip(nomes, antes)])
        self.layoutChanged.emit()

    def repintar(self) -> None:
        if self.perfis:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.perfis) - 1, len(self.colunas) - 1))


def pode_tirar_de_uso(p: pf.Perfil) -> bool:
    return not p.categoria and p.nome == pf.nome_do_componente(p)


class TabelaPropriedades(QTableWidget):
    def __init__(self) -> None:
        super().__init__(0, 2)
        self.setObjectName("propriedadesDoPerfil")
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.horizontalHeader().hide()
        self.verticalHeader().hide()
        self.verticalHeader().setDefaultSectionSize(24)
        self.setShowGrid(False)
        self.setAlternatingRowColors(True)
        self.setColumnCount(4)
        for c in range(4):
            self.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeMode.Stretch if c % 2 else QHeaderView.ResizeMode.ResizeToContents)

    def definir(self, p: pf.Perfil | None) -> None:
        """Em dois pares de colunas: a metade de cima da lista à esquerda."""
        props = bb.propriedades(p) if p is not None else []
        meia = (len(props) + 1) // 2
        self.clearContents()
        self.setRowCount(meia)
        for k, (simbolo, v, unidade, casas) in enumerate(props):
            r, c = k % meia, 2 * (k // meia)
            self.setItem(r, c, QTableWidgetItem(simbolo))
            valor = QTableWidgetItem(f"{formatar_numero(v, casas)} {unidade}")
            valor.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.setItem(r, c + 1, valor)
        self.setFixedHeight(24 * meia + 4)


class JanelaPerfil(QDialog):
    """As medidas de um perfil do escritório, com a seção e as propriedades ao vivo."""

    def __init__(self, d: bb.PerfilProprio, categorias: list[str], titulo: str, conferir, em_uso: bool = False, pode_trocar: bool = False,
                 pai: QWidget | None = None) -> None:
        """`conferir(definicao)`: o motivo de não poder guardar, ou vazio."""
        super().__init__(pai)
        self.setObjectName("janelaPerfil")
        self.setWindowTitle(titulo)
        self.resize(820, 560)
        self._conferir, self.original = conferir, d
        coluna = QVBoxLayout(self)
        corpo = QHBoxLayout()
        coluna.addLayout(corpo, 1)
        self.form = form = QFormLayout()
        form.setVerticalSpacing(8)
        esquerda = QVBoxLayout()
        esquerda.addLayout(form)
        corpo.addLayout(esquerda, 0)
        self.nome = QLineEdit(d.nome)
        self.nome.setObjectName("perfilNome")
        self.nome.setMaxLength(bb.NOME_MAXIMO)
        self.nome.setMinimumWidth(230)
        self.categoria = QComboBox()
        self.categoria.setObjectName("perfilCategoria")
        self.categoria.setEditable(True)
        self.categoria.addItems(categorias)
        self.categoria.setCurrentText(d.categoria)
        self.categoria.setToolTip("Escolha uma categoria ou escreva o nome de uma nova")
        self.tipo = QComboBox()
        self.tipo.setObjectName("perfilTipo")
        self.tipo.addItems(list(bb.TIPOS))
        self.tipo.setCurrentText(d.tipo)
        form.addRow("Nome", self.nome)
        form.addRow("Categoria", self.categoria)
        form.addRow("Tipo de seção", self.tipo)
        self.mesa = QComboBox()
        self.mesa.setObjectName("perfilMesa")
        for chave, texto in bb.MESAS.items():
            self.mesa.addItem(texto, chave)
        self.mesa.setCurrentIndex(self.mesa.findData(d.mesa))
        self.mesa.setToolTip("Face de dentro da mesa: 16,67 % no padrão americano, 8 % na UPN até 300 mm e 5 % acima, paralela na UPE")
        form.addRow("Mesa", self.mesa)
        self.medidas: dict[str, QDoubleSpinBox] = {}
        for campo, unidade in (("h", "mm"), ("b", "mm"), ("enrijecedor", "mm"), ("tw", "mm"), ("tf", "mm"), ("b_inf", "mm"),
                               ("tf_inf", "mm"), ("raio", "mm"), ("area", "cm²"), ("massa", "kg/m")):
            c = self.medidas[campo] = QDoubleSpinBox()
            c.setObjectName(f"perfil_{campo}")
            c.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
            c.setGroupSeparatorShown(False)
            c.setRange(0.0, 5000.0)
            c.setDecimals(2)
            c.setSuffix(f" {unidade}")
            c.setValue(getattr(d, campo))
            c.valueChanged.connect(self._mudou if campo in ("area", "massa") else self._mudou_a_medida)
            form.addRow(QLabel(), c)
        self.uso = QLabel("O perfil está em uso no projeto aberto. As medidas novas entram com outro nome, para o que já foi calculado "
                          "não trocar de seção." if em_uso else "")
        self.uso.setWordWrap(True)
        self.uso.setVisible(em_uso)
        pintar(self.uso, lambda: f"color:{CORES.texto_secundario};")
        esquerda.addWidget(self.uso)
        self.trocar = QCheckBox("Trocar também nas peças do edifício")
        self.trocar.setObjectName("perfilTrocar")
        self.trocar.setVisible(em_uso and pode_trocar)
        self.trocar.setChecked(em_uso and pode_trocar)
        esquerda.addWidget(self.trocar)
        esquerda.addStretch(1)
        direita = QVBoxLayout()
        self.croqui = CroquiPerfil()
        self.propriedades = TabelaPropriedades()
        direita.addWidget(self.croqui, 1)
        direita.addWidget(self.propriedades)
        corpo.addLayout(direita, 1)
        rodape = QHBoxLayout()
        self.motivo = QLabel()
        self.motivo.setObjectName("perfilMotivo")
        self.motivo.setWordWrap(True)
        pintar(self.motivo, lambda: f"color:{CORES.vermelho};")
        rodape.addWidget(self.motivo, 1)
        self.salvar = QPushButton("Salvar")
        self.salvar.setObjectName("perfilSalvar")
        self.salvar.setDefault(True)
        self.salvar.setProperty("papel", "principal")
        self.salvar.clicked.connect(self.accept)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        rodape.addWidget(cancelar)
        rodape.addWidget(self.salvar)
        coluna.addLayout(rodape)
        self.nome.textChanged.connect(self._mudou)
        self.categoria.currentTextChanged.connect(self._mudou)
        self.tipo.currentTextChanged.connect(self._trocar_tipo)
        self.mesa.currentIndexChanged.connect(self._mudou_a_medida)
        self._trocar_tipo()

    def _trocar_tipo(self) -> None:
        t = bb.TIPOS[self.tipo.currentText()]
        rotulos = {"h": "Diâmetro externo" if t.forma == "TC" else "Aba em pé" if t.forma == "L" else "Altura",
                   "b": "Aba deitada" if t.forma == "L" else "Largura",
                   "enrijecedor": "Enrijecedor", "tw": "Espessura da alma" if "tf" in t.medidas else "Espessura", "tf": "Espessura da mesa",
                   "b_inf": "Largura da mesa de baixo", "tf_inf": "Espessura da mesa de baixo",
                   "raio": "Raio entre alma e mesa" if t.forma != "L" else "Raio entre as abas", "area": "Área publicada", "massa": "Massa publicada"}
        if "b_inf" in t.medidas:
            rotulos |= {"b": "Largura da mesa de cima", "tf": "Espessura da mesa de cima"}
        self.form.setRowVisible(self.mesa, t.familia == pf.U_LAMINADO)
        for campo, c in self.medidas.items():
            opcional = campo in t.opcionais
            visivel = opcional or campo in t.medidas
            self.form.labelForField(c).setText(rotulos[campo])
            self.form.setRowVisible(c, visivel)
            c.setSpecialValueText("" if not opcional else {"h": "igual à deitada", "raio": "calculado"}.get(campo, "calculada"))
            c.setToolTip("" if not opcional else "Zero: abas iguais. Na treliça parafusada e na dupla cantoneira, é a aba que encosta na chapa"
                         if campo == "h" else "Zero: o programa calcula pelas medidas")
        self._mudou()

    def definicao(self) -> bb.PerfilProprio:
        t = bb.TIPOS[self.tipo.currentText()]
        valem = {c: round(v.value(), 2) if c in t.medidas or c in t.opcionais else 0.0 for c, v in self.medidas.items()}
        return bb.PerfilProprio(self.nome.text().strip(), self.tipo.currentText(), self.categoria.currentText().strip(),
                                mesa=self.mesa.currentData() if t.familia == pf.U_LAMINADO else pf.MESA_AMERICANA, **valem)

    def _mudou_a_medida(self) -> None:
        """A área e a massa publicadas eram da seção de antes: voltam a ser calculadas."""
        for campo in ("area", "massa"):
            self.medidas[campo].blockSignals(True)
            self.medidas[campo].setValue(0)
            self.medidas[campo].blockSignals(False)
        self._mudou()

    def _mudou(self) -> None:
        d = self.definicao()
        motivo = ""
        try:
            p = bb.perfil(d if d.nome else replace(d, nome="novo"))      # o desenho não espera o nome
        except ValueError as erro:
            p, motivo = None, str(erro)
        motivo = motivo or self._conferir(d)
        self.croqui.aviso = "Complete as medidas para ver a seção"
        self.croqui.definir_perfil(p)
        self.propriedades.definir(p)
        self.motivo.setText(motivo[:1].upper() + motivo[1:])
        self.salvar.setEnabled(not motivo)


class CentralDePerfis(QDialog):
    def __init__(self, caminho: str | Path, trocar=None, abrir_materiais=None, pai: QWidget | None = None) -> None:
        """`trocar(antigo, novo)`: troca o perfil das peças do edifício de trabalho; True se mudou. `abrir_materiais()`: os do projeto."""
        super().__init__(pai)
        self.setObjectName("centralDePerfis")
        self.setWindowTitle("Perfis e materiais")
        self.resize(1440, 800)
        self.caminho, self._trocar = Path(caminho), trocar
        self.mudou = False
        coluna = QVBoxLayout(self)
        self.abas = QTabWidget()
        self.abas.addTab(self._aba_perfis(), "Perfis")
        self.materiais = PainelMateriais(self, abrir_materiais)
        self.abas.addTab(self.materiais, "Materiais")
        self.fechamentos = PainelFechamentos(self)
        self.abas.addTab(self.fechamentos, "Telhas e painéis")
        coluna.addWidget(self.abas, 1)
        rodape = QHBoxLayout()
        self.importar = QPushButton("Importar…")
        self.importar.setToolTip("Traz os perfis, os materiais, as telhas e os painéis de um arquivo de biblioteca; os de nome já existente ficam como estão")
        self.importar.clicked.connect(lambda: self.importar_arquivo())
        self.exportar = QPushButton("Exportar…")
        self.exportar.setToolTip("Grava uma cópia da biblioteca do escritório para levar a outra máquina")
        self.exportar.clicked.connect(lambda: self.exportar_arquivo())
        self.aviso = QLabel()
        self.aviso.setObjectName("centralDePerfisAviso")
        self.aviso.setWordWrap(True)
        pintar(self.aviso, lambda: f"color:{CORES.texto_secundario};")
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.accept)
        rodape.addWidget(self.importar)
        rodape.addWidget(self.exportar)
        rodape.addWidget(self.aviso, 1)
        rodape.addWidget(fechar)
        coluna.addLayout(rodape)
        self.aviso.setText(self._ler())
        self.recarregar()

    # --- montagem -------------------------------------------------------------------------------------------------
    def _aba_perfis(self) -> QWidget:
        aba = QWidget()
        linha = QHBoxLayout(aba)
        divisor = QSplitter()
        linha.addWidget(divisor)
        esquerda = QWidget()
        col = QVBoxLayout(esquerda)
        col.setContentsMargins(0, 0, 0, 0)
        self.arvore = QTreeWidget()
        self.arvore.setObjectName("categoriasDePerfis")
        self.arvore.setHeaderHidden(True)
        self.arvore.currentItemChanged.connect(lambda *_: self._listar())
        col.addWidget(self.arvore, 1)
        botoes = QHBoxLayout()
        self.nova_categoria = QPushButton("Nova categoria…")
        self.nova_categoria.clicked.connect(lambda: self.criar_categoria())
        self.outra_categoria = QPushButton("Renomear…")
        self.outra_categoria.setToolTip("Com o nome de outra categoria, junta as duas")
        self.outra_categoria.clicked.connect(lambda: self.renomear_categoria())
        botoes.addWidget(self.nova_categoria)
        botoes.addWidget(self.outra_categoria)
        col.addLayout(botoes)
        meio = QWidget()
        col = QVBoxLayout(meio)
        col.setContentsMargins(0, 0, 0, 0)
        topo = QHBoxLayout()
        self.busca = QLineEdit()
        self.busca.setObjectName("buscaDePerfis")
        self.busca.setPlaceholderText("Buscar em todas as categorias: W 310, 38,7…")
        self.busca.setClearButtonEnabled(True)
        self.busca.textChanged.connect(lambda _t: self._listar())
        self.contagem = QLabel()
        pintar(self.contagem, lambda: f"color:{CORES.texto_secundario};")
        topo.addWidget(self.busca, 1)
        topo.addWidget(self.contagem)
        col.addLayout(topo)
        self.modelo = ModeloPerfis(self.marcar_uso)
        self.tabela = t = QTableView()
        t.setObjectName("tabelaDePerfis")
        t.setModel(self.modelo)
        t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        t.setAlternatingRowColors(True)
        t.verticalHeader().hide()
        t.verticalHeader().setDefaultSectionSize(25)
        t.setSortingEnabled(True)
        t.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        t.selectionModel().selectionChanged.connect(lambda *_: self._mostrar())
        t.doubleClicked.connect(lambda i: i.column() != _USO and self.editar_ou_copiar())
        col.addWidget(t, 1)
        botoes = QHBoxLayout()
        self.novo = QPushButton("Novo perfil…")
        self.novo.clicked.connect(lambda: self.criar())
        self.copiar = QPushButton("Copiar para editar…")
        self.copiar.setToolTip("Faz uma cópia do perfil na biblioteca do escritório, com as medidas livres")
        self.copiar.clicked.connect(lambda: self.copiar_para_editar())
        self.editar = QPushButton("Editar…")
        self.editar.clicked.connect(lambda: self.editar_proprio())
        self.apagar = QPushButton("Apagar")
        self.apagar.clicked.connect(lambda: self.apagar_proprios())
        self.trazer = QPushButton("Trazer para o escritório")
        self.trazer.setToolTip("Guarda na biblioteca do escritório o perfil que veio no projeto")
        self.trazer.clicked.connect(lambda: self.trazer_do_projeto())
        self.uso = QPushButton("Tirar de uso")
        self.uso.clicked.connect(lambda: self.alternar_uso())
        for b in (self.novo, self.copiar, self.editar, self.apagar, self.trazer):
            botoes.addWidget(b)
        botoes.addStretch(1)
        botoes.addWidget(self.uso)
        col.addLayout(botoes)
        direita = QWidget()
        col = QVBoxLayout(direita)
        col.setContentsMargins(0, 0, 0, 0)
        self.titulo = QLabel()
        self.titulo.setStyleSheet("font-weight:600;")
        self.croqui = CroquiPerfil()
        self.propriedades = TabelaPropriedades()
        self.origem = QLabel()
        self.origem.setWordWrap(True)
        pintar(self.origem, lambda: f"color:{CORES.texto_secundario};")
        for w, peso in ((self.titulo, 0), (self.origem, 0), (self.croqui, 1), (self.propriedades, 0)):
            col.addWidget(w, peso)
        meio.layout().setContentsMargins(8, 0, 8, 0)
        for w in (esquerda, meio, direita):
            divisor.addWidget(w)
        divisor.setSizes([250, 850, 320])
        divisor.setStretchFactor(1, 1)
        return aba

    # --- biblioteca -----------------------------------------------------------------------------------------------
    def _ler(self) -> str:
        """Relê o arquivo; o motivo, se não abrir."""
        try:
            b = bb.abrir(self.caminho)
        except bb.ArquivoInvalido as erro:
            return f"A biblioteca do escritório não abriu: {erro}"
        if b != bb.do_escritorio():
            bb.fixar()
            bb.usar(b)
        return ""

    def mudar(self, fazer) -> bool:
        """`fazer(biblioteca)` sobre a versão atual do arquivo, que é gravada e passa a valer."""
        try:
            b = bb.abrir(self.caminho)
            fazer(b)
            bb.gravar(b, self.caminho)
        except (ValueError, OSError) as erro:
            QMessageBox.warning(self, "Perfis e materiais", f"Não foi possível gravar a biblioteca do escritório:\n{erro}")
            return False
        bb.fixar()
        bb.usar(b)
        self.mudou = True
        self.aviso.setText("")
        return True

    def em_uso(self) -> set[str]:
        return bb.fixados()

    # --- lista ----------------------------------------------------------------------------------------------------
    def recarregar(self, escolher: tuple | None = None, perfil: str = "") -> None:
        """Refaz a árvore. `escolher`: (origem, categoria); sem ela, fica onde estava."""
        atual = self.arvore.currentItem()
        escolher = escolher or (atual.data(0, PAPEL) if atual is not None else (FABRICA, bb.CATEGORIAS_DE_FABRICA[0][1][0][0]))
        contas: dict[str, int] = {}
        for p in pf.catalogo().values():
            contas[p.categoria or p.familia] = contas.get(p.categoria or p.familia, 0) + 1
        self.arvore.blockSignals(True)
        self.arvore.clear()
        nos: dict[tuple, QTreeWidgetItem] = {}

        def no(pai, texto: str, chave: tuple) -> QTreeWidgetItem:
            item = QTreeWidgetItem([texto])
            item.setData(0, PAPEL, chave)
            (pai.addChild if isinstance(pai, QTreeWidgetItem) else pai.addTopLevelItem)(item)
            nos[chave] = item
            return item
        raiz = no(self.arvore, FABRICA, (FABRICA, ""))
        for grupo, categorias in bb.CATEGORIAS_DE_FABRICA:
            pai = no(raiz, grupo, (FABRICA, grupo))
            for nome, familias in categorias:
                no(pai, f"{nome} ({sum(contas.get(f, 0) for f in familias)})", (FABRICA, nome))
        raiz = no(self.arvore, ESCRITORIO, (ESCRITORIO, ""))
        b = bb.do_escritorio()
        for c in b.categorias:
            no(raiz, f"{c} ({sum(p.categoria == c for p in b.perfis)})", (ESCRITORIO, c))
        if soltos := bb.so_do_projeto()[0]:
            no(self.arvore, f"{PROJETO} ({len(soltos)})", (PROJETO, ""))
        self.arvore.expandAll()
        self.arvore.blockSignals(False)
        self.arvore.setCurrentItem(nos.get(tuple(escolher)) or nos[(FABRICA, bb.CATEGORIAS_DE_FABRICA[0][1][0][0])])
        self._listar()
        if perfil:
            self.selecionar(perfil)
        self.materiais.recarregar()
        self.fechamentos.recarregar()

    def onde(self) -> tuple[str, str]:
        item = self.arvore.currentItem()
        return tuple(item.data(0, PAPEL)) if item is not None else (FABRICA, "")

    def _da_categoria(self) -> list[pf.Perfil]:
        origem, categoria = self.onde()
        catalogo = pf.catalogo()
        if origem == PROJETO:
            return [catalogo[n] for n in bb.so_do_projeto()[0]]
        if origem == ESCRITORIO:
            return [catalogo[p.nome] for p in bb.do_escritorio().perfis if not categoria or p.categoria == categoria]
        familias = {f for grupo, categorias in bb.CATEGORIAS_DE_FABRICA for nome, fs in categorias if categoria in ("", grupo, nome) for f in fs}
        return [p for p in catalogo.values() if p.familia in familias and not p.categoria]

    def _listar(self) -> None:
        termos = self.busca.text().casefold().replace(".", ",").split()
        lista = [p for p in pf.catalogo().values() if all(t in p.nome.casefold() for t in termos)] if termos else self._da_categoria()
        self.modelo.definir(lista)
        c = self.tabela.horizontalHeader()
        if c.sortIndicatorSection() >= 0:
            c.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        self.tabela.setColumnWidth(_USO, 40)
        self.tabela.setColumnWidth(_NOME, 150)
        for k in range(2, self.modelo.columnCount()):
            self.tabela.setColumnWidth(k, _LARGURA.get(self.modelo.colunas[k].split("\n")[0], 44 if k < 3 + len(self.modelo.medidas) else 60))
        n, fora = len(lista), sum(map(pf.fora_de_uso, lista))
        self.contagem.setText(f"{n} {'perfil' if n == 1 else 'perfis'}" + (f", {fora} fora de uso" if fora else ""))
        if lista:
            self.tabela.selectRow(0)
        self._mostrar()

    def selecionar(self, nome: str) -> None:
        for r, p in enumerate(self.modelo.perfis):
            if p.nome == nome:
                self.tabela.selectRow(r)
                self.tabela.scrollTo(self.modelo.index(r, _NOME))

    def selecionados(self) -> list[pf.Perfil]:
        return [self.modelo.perfis[i.row()] for i in self.tabela.selectionModel().selectedRows()]

    def _mostrar(self) -> None:
        sel = self.selecionados()
        p = sel[0] if sel else None
        self.titulo.setText(p.nome if p else "")
        self.croqui.aviso = "Escolha um perfil" if self.modelo.perfis else "Nenhum perfil com esse nome" if self.busca.text() else "Nenhum perfil nesta categoria"
        self.croqui.definir_perfil(p)
        self.propriedades.definir(p)
        so_projeto = bb.so_do_projeto()[0]
        no_escritorio = {x.nome for x in bb.do_escritorio().perfis}
        self.origem.setText("" if p is None else f"{p.familia}, tabela publicada" if not p.categoria and p.nome == pf.nome_do_componente(p)
                            else p.familia if not p.categoria else f"{PROJETO}, {p.familia}" if p.nome in so_projeto
                            else f"{ESCRITORIO}, {p.categoria}")
        fabrica = [x for x in sel if pode_tirar_de_uso(x)]
        self.copiar.setEnabled(len(sel) == 1 and (bool(p.categoria) or bool(fabrica)))
        self.editar.setEnabled(len(sel) == 1 and p.nome in no_escritorio)
        self.apagar.setEnabled(bool(sel) and all(x.nome in no_escritorio for x in sel))
        self.trazer.setVisible(bool(so_projeto))
        self.trazer.setEnabled(bool(sel) and all(x.nome in so_projeto for x in sel))
        self.uso.setEnabled(bool(fabrica) and len(fabrica) == len(sel))
        self.uso.setText("Pôr em uso" if fabrica and all(map(pf.fora_de_uso, fabrica)) else "Tirar de uso")
        origem, categoria = self.onde()
        self.outra_categoria.setEnabled(origem == ESCRITORIO and bool(categoria))

    # --- uso ------------------------------------------------------------------------------------------------------
    def marcar_uso(self, nomes: list[str], em_uso: bool) -> bool:
        def fazer(b: bb.Biblioteca) -> None:
            b.fora_de_uso = sorted(set(b.fora_de_uso) - set(nomes) if em_uso else {*b.fora_de_uso, *nomes})
        feito = self.mudar(fazer)
        if feito:
            self.modelo.repintar()
            fora = sum(map(pf.fora_de_uso, self.modelo.perfis))
            self.contagem.setText(f"{len(self.modelo.perfis)} perfis" + (f", {fora} fora de uso" if fora else ""))
            self._mostrar()
        return feito

    def alternar_uso(self) -> None:
        sel = [p for p in self.selecionados() if pode_tirar_de_uso(p)]
        self.marcar_uso([p.nome for p in sel], all(map(pf.fora_de_uso, sel)))

    # --- categorias -----------------------------------------------------------------------------------------------
    def _pedir_texto(self, titulo: str, rotulo: str, valor: str = "") -> str:
        texto, ok = QInputDialog.getText(self, titulo, rotulo, text=valor)
        return texto.strip() if ok else ""

    def criar_categoria(self) -> None:
        nome = self._pedir_texto("Nova categoria", "Nome da categoria:")
        if nome and self.mudar(lambda b: nome in b.categorias or b.categorias.append(nome)):
            self.recarregar((ESCRITORIO, nome))

    def renomear_categoria(self) -> None:
        antiga = self.onde()[1]
        nova = self._pedir_texto("Renomear categoria", "Nome da categoria:", antiga)
        if nova and nova != antiga and self.mudar(lambda b: bb.renomear_categoria(b, antiga, nova)):
            self.recarregar((ESCRITORIO, nova))

    # --- perfis do escritório -------------------------------------------------------------------------------------
    def _categoria_nova(self) -> str:
        origem, categoria = self.onde()
        return categoria if origem == ESCRITORIO and categoria else (bb.do_escritorio().categorias or [bb.CATEGORIA_PADRAO])[0]

    def _motivo(self, d: bb.PerfilProprio, no_lugar_de: str, usados: set[str]) -> str:
        if d.nome in usados and not bb.mesma_secao(bb.definicoes()[0].get(d.nome), d):
            return f"{d.nome} está em uso no projeto aberto com outras medidas: escolha outro nome"
        try:
            bb.guardar_perfil(bb.copia(bb.do_escritorio()), d, no_lugar_de)
        except ValueError as erro:
            return str(erro)
        return ""

    def _editar(self, d: bb.PerfilProprio, titulo: str, no_lugar_de: str = "", usado: str = "") -> bool:
        """Abre as medidas e guarda. `usado`: o nome, em uso no projeto, de onde a definição veio."""
        usados = self.em_uso()
        janela = JanelaPerfil(d, bb.do_escritorio().categorias, titulo, lambda x: self._motivo(x, no_lugar_de, usados), bool(usado),
                              self._trocar is not None, self)
        if not janela.exec():
            return False
        novo = janela.definicao()
        if not self.mudar(lambda b: bb.guardar_perfil(b, novo, no_lugar_de)):
            return False
        if usado and janela.trocar.isChecked() and novo.nome != usado:
            self.aviso.setText(f"{usado} trocado por {novo.nome} nas peças do edifício. Processe de novo." if self._trocar(usado, novo.nome)
                               else f"Nenhuma peça do edifício foi trocada: {usado} continua nelas.")
        self.recarregar((ESCRITORIO, novo.categoria), novo.nome)
        return True

    def criar(self) -> bool:
        nome = bb.nome_livre(bb.do_escritorio(), "Perfil novo")
        return self._editar(bb.PerfilProprio(nome, bb.I_SOLDADO, self._categoria_nova(), h=400, b=200, tw=6.3, tf=12.5), "Novo perfil")

    def copiar_para_editar(self) -> bool:
        sel = self.selecionados()
        if len(sel) != 1 or not self.copiar.isEnabled():
            return False
        p = sel[0]
        proprio = bb.definicoes()[0].get(p.nome)
        nome = bb.nome_livre(bb.do_escritorio(), p.nome)
        d = replace(proprio, nome=nome) if proprio else bb.de_catalogo(p, nome, self._categoria_nova())
        return self._editar(d, f"Copiar {p.nome}")

    def editar_proprio(self) -> bool:
        sel = self.selecionados()
        if len(sel) != 1 or not self.editar.isEnabled():
            return False
        d = next(x for x in bb.do_escritorio().perfis if x.nome == sel[0].nome)
        if d.nome not in self.em_uso():
            return self._editar(replace(d), f"Editar {d.nome}", d.nome)
        return self._editar(replace(d, nome=bb.nome_livre(bb.do_escritorio(), d.nome)), f"Editar {d.nome}", usado=d.nome)

    def editar_ou_copiar(self) -> bool:
        return self.editar_proprio() if self.editar.isEnabled() else self.copiar_para_editar()

    def apagar_proprios(self) -> bool:
        nomes = [p.nome for p in self.selecionados()]
        em_uso = sorted(self.em_uso() & set(nomes))
        texto = f"Apagar {nomes[0]} da biblioteca do escritório?" if len(nomes) == 1 else f"Apagar {len(nomes)} perfis da biblioteca do escritório?"
        if em_uso:
            texto += f"\n\n{', '.join(em_uso)}: em uso no projeto aberto, que guarda as medidas dele."
        if QMessageBox.question(self, "Apagar", texto) != QMessageBox.StandardButton.Yes:
            return False

        def fazer(b: bb.Biblioteca) -> None:
            b.perfis = [p for p in b.perfis if p.nome not in nomes]
        feito = self.mudar(fazer)
        self.recarregar()
        return feito

    def trazer_do_projeto(self) -> bool:
        """O que o escritório não tem entra com o nome dele; o que tem com outras medidas entra com um nome livre."""
        soltos = bb.so_do_projeto()[0]
        escolhidos = [soltos[p.nome] for p in self.selecionados() if p.nome in soltos]
        entraram = []

        def fazer(b: bb.Biblioteca) -> None:
            for d in escolhidos:
                novo = replace(d, nome=bb.nome_livre(b, d.nome))
                bb.guardar_perfil(b, novo)
                entraram.append(novo)
        if not escolhidos or not self.mudar(fazer):
            return False
        self.recarregar((ESCRITORIO, entraram[-1].categoria), entraram[-1].nome)
        self.aviso.setText("Na biblioteca do escritório: " + ", ".join(d.nome for d in entraram))
        return True

    # --- arquivo --------------------------------------------------------------------------------------------------
    def importar_arquivo(self, caminho: str = "") -> bool:
        caminho = caminho or QFileDialog.getOpenFileName(self, "Importar perfis e materiais", str(self.caminho.parent), FILTRO)[0]
        if not caminho:
            return False
        try:
            outra = bb.abrir(caminho)
        except bb.ArquivoInvalido as erro:
            QMessageBox.warning(self, "Importar perfis e materiais", str(erro))
            return False
        contas: list[tuple[list[str], list[str]]] = []
        if not self.mudar(lambda b: contas.append(bb.juntar(b, outra))):
            return False
        entraram, ficaram = contas[0]
        self.recarregar((ESCRITORIO, ""))
        self.aviso.setText(f"Importados: {len(entraram)}." + (f" Já existiam e ficaram como estavam: {', '.join(ficaram)}." if ficaram else ""))
        return True

    def exportar_arquivo(self, caminho: str = "") -> bool:
        caminho = caminho or QFileDialog.getSaveFileName(self, "Exportar perfis e materiais", bb.NOME_ARQUIVO, FILTRO)[0]
        if not caminho:
            return False
        try:
            bb.gravar(bb.do_escritorio(), caminho)
        except (ValueError, OSError) as erro:
            QMessageBox.warning(self, "Exportar perfis e materiais", str(erro))
            return False
        self.aviso.setText(f"Biblioteca exportada: {Path(caminho).name}")
        return True
