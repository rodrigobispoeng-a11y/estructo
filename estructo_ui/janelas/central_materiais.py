"""BP.1: a aba «Materiais» da central: os aços das normas e os do escritório e, só para consulta, o que o cálculo usa de parafusos, eletrodos,
chumbadores, concretos e armaduras."""
from __future__ import annotations

from PySide6.QtCore import QLocale, Qt
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QListWidget, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo.aco import ancoragem, ligacoes
from estructo.aco import biblioteca as bb
from estructo.aco import materiais as mt
from estructo.modelo.biblioteca_materiais import BIBLIOTECA_PADRAO
from estructo.unidades import formatar_numero
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

ACOS, PARAFUSOS, ELETRODOS, CHUMBADORES, CONCRETO = "Aços estruturais", "Parafusos", "Eletrodos", "Chumbadores", "Concreto e armaduras"
NOTAS = {
    ACOS: "Os das normas são fixos: copie um para criar o do escritório. O fu é o menor da faixa do produto.",
    PARAFUSOS: "Resistências das normas ASTM e ISO 898-1. Só para consulta.",
    ELETRODOS: "Resistência mínima à tração do metal da solda, da NBR 8800:2024. Só para consulta.",
    CHUMBADORES: "Os aços que cada tipo de chumbador aceita. Só para consulta.",
    CONCRETO: "O que «Incluir biblioteca padrão» põe no projeto. Os concretos e as armaduras se editam em cada projeto.",
}


def linhas(grupo: str) -> tuple[tuple[str, ...], list[tuple[str, ...]]]:
    """(cabeçalho, linhas) de cada grupo."""
    mpa = lambda v: formatar_numero(v, 1 if v % 1 else 0)
    if grupo == ACOS:
        proprios = {a.nome for a in bb.do_escritorio().acos}
        do_projeto = bb.so_do_projeto()[1]
        origem = lambda n: "Projeto aberto" if n in do_projeto else "Escritório" if n in proprios else "Norma"
        return ("Aço", "fy (MPa)", "fu (MPa)", "fu/fy", "Origem"), [(a.nome, mpa(a.fy), mpa(a.fu), formatar_numero(a.fu / a.fy, 2), origem(a.nome))
                                                                     for a in mt.acos()]
    if grupo == PARAFUSOS:
        return ("Classe", "fyb (MPa)", "fub (MPa)", "Diâmetro até (mm)"), [
            (c.nome, mpa(c.fyb), mpa(c.fub), formatar_numero(c.d_max, 1) if c.d_max < 100 else "sem limite") for c in ligacoes.CLASSES]
    if grupo == ELETRODOS:
        return ("Eletrodo", "fw (MPa)"), [(n, mpa(v)) for n, v in ligacoes.ELETRODOS.items()]
    if grupo == CHUMBADORES:
        return ("Tipo", "Aço", "fy (MPa)", "fu (MPa)"), [(ancoragem.TIPOS[t], a.nome, mpa(a.fyb), mpa(a.fub))
                                                         for t in ancoragem.TIPOS for a in ancoragem.ACOS.get(t, (ancoragem.A36,))]
    return ("Material", "Tipo", "fck ou fyk (MPa)", "Peso específico (kN/m³)"), [
        (m.nome, m.tipo, mpa(m.resistencia), formatar_numero(m.peso_especifico, 1)) for m in BIBLIOTECA_PADRAO]


class JanelaAco(QDialog):
    def __init__(self, a: mt.Aco, titulo: str, conferir, em_uso: bool = False, pai: QWidget | None = None) -> None:
        """`conferir(aco)`: o motivo de não poder guardar, ou vazio."""
        super().__init__(pai)
        self.setObjectName("janelaAco")
        self.setWindowTitle(titulo)
        self.setMinimumWidth(420)
        self._conferir = conferir
        coluna = QVBoxLayout(self)
        form = QFormLayout()
        coluna.addLayout(form)
        self.nome = QLineEdit(a.nome)
        self.nome.setObjectName("acoNome")
        self.nome.setMaxLength(bb.NOME_MAXIMO)
        form.addRow("Nome", self.nome)
        self.campos: dict[str, QDoubleSpinBox] = {}
        for chave, rotulo in (("fy", "Escoamento, fy"), ("fu", "Ruptura, fu")):
            c = self.campos[chave] = QDoubleSpinBox()
            c.setObjectName(f"aco_{chave}")
            c.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
            c.setRange(0, 2000)
            c.setDecimals(1)
            c.setSuffix(" MPa")
            c.setValue(getattr(a, chave))
            c.valueChanged.connect(self._mudou)
            form.addRow(rotulo, c)
        self.uso = QLabel("O aço está em uso no projeto aberto: os valores novos entram com outro nome.")
        self.uso.setWordWrap(True)
        self.uso.setVisible(em_uso)
        self.motivo, self.limites = QLabel(), QLabel()
        self.motivo.setObjectName("acoMotivo")
        self.limites.setObjectName("acoLimites")
        pintar(self.uso, lambda: f"color:{CORES.texto_secundario};")
        pintar(self.motivo, lambda: f"color:{CORES.vermelho};")
        pintar(self.limites, lambda: f"color:{CORES.ambar};")
        for r in (self.uso, self.limites, self.motivo):
            r.setWordWrap(True)
            coluna.addWidget(r)
        coluna.addStretch(1)
        rodape = QHBoxLayout()
        rodape.addStretch(1)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        self.salvar = QPushButton("Salvar")
        self.salvar.setObjectName("acoSalvar")
        self.salvar.setDefault(True)
        self.salvar.setProperty("papel", "principal")
        self.salvar.clicked.connect(self.accept)
        rodape.addWidget(cancelar)
        rodape.addWidget(self.salvar)
        coluna.addLayout(rodape)
        self.nome.textChanged.connect(self._mudou)
        self._mudou()

    def aco(self) -> mt.Aco:
        return mt.Aco(self.nome.text().strip(), *(self.campos[c].value() for c in ("fy", "fu")))

    def _mudou(self) -> None:
        a = self.aco()
        motivo = self._conferir(a)
        self.motivo.setText(motivo[:1].upper() + motivo[1:])
        self.limites.setText("" if motivo else bb.avisos_do_aco(a))
        self.salvar.setEnabled(not motivo)


class PainelMateriais(QWidget):
    """`central`: a janela que grava a biblioteca (`mudar`, `em_uso`)."""

    def __init__(self, central, abrir_materiais=None) -> None:
        super().__init__()
        self.central = central
        linha = QHBoxLayout(self)
        self.grupos = QListWidget()
        self.grupos.setObjectName("gruposDeMateriais")
        self.grupos.addItems(list(NOTAS))
        self.grupos.setFixedWidth(230)
        self.grupos.setSpacing(3)
        self.grupos.currentRowChanged.connect(lambda _r: self.recarregar())
        linha.addWidget(self.grupos)
        coluna = QVBoxLayout()
        linha.addLayout(coluna, 1)
        self.tabela = t = QTableWidget()
        t.setObjectName("tabelaDeMateriais")
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        t.setAlternatingRowColors(True)
        t.verticalHeader().hide()
        t.verticalHeader().setDefaultSectionSize(25)
        t.itemSelectionChanged.connect(self._botoes)
        t.itemDoubleClicked.connect(lambda _i: self.editar_ou_copiar())
        coluna.addWidget(t, 1)
        self.nota = QLabel()
        self.nota.setWordWrap(True)
        pintar(self.nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.nota)
        botoes = QHBoxLayout()
        self.novo, self.copiar, self.editar, self.apagar = (QPushButton(x) for x in ("Novo aço…", "Copiar para editar…", "Editar…", "Apagar"))
        self.novo.clicked.connect(lambda: self.criar())
        self.copiar.clicked.connect(lambda: self.copiar_para_editar())
        self.editar.clicked.connect(lambda: self.editar_proprio())
        self.apagar.clicked.connect(lambda: self.apagar_proprio())
        self.trazer = QPushButton("Trazer para o escritório")
        self.trazer.clicked.connect(lambda: self.trazer_do_projeto())
        self.do_projeto = QPushButton("Materiais do projeto…")
        self.do_projeto.clicked.connect(lambda: abrir_materiais())
        self._tem_projeto = abrir_materiais is not None
        for b in (self.novo, self.copiar, self.editar, self.apagar, self.trazer, self.do_projeto):
            botoes.addWidget(b)
        botoes.addStretch(1)
        coluna.addLayout(botoes)

    def grupo(self) -> str:
        item = self.grupos.currentItem()
        return item.text() if item is not None else ACOS

    def recarregar(self, escolher: str = "") -> None:
        if self.grupos.currentRow() < 0:
            self.grupos.setCurrentRow(0)                     # volta aqui pelo sinal
            return
        grupo, t = self.grupo(), self.tabela
        escolher = escolher or self.selecionado()
        cabecalho, dados = linhas(grupo)
        t.clear()
        t.setColumnCount(len(cabecalho))
        t.setHorizontalHeaderLabels(cabecalho)
        t.setRowCount(len(dados))
        for r, linha in enumerate(dados):
            for c, texto in enumerate(linha):
                celula = QTableWidgetItem(texto)
                if texto[:1].isdigit() and "MPa" in cabecalho[c] or "(mm)" in cabecalho[c] or cabecalho[c] in ("fu/fy", "Peso específico (kN/m³)"):
                    celula.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                t.setItem(r, c, celula)
        for c in range(len(cabecalho)):
            t.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        t.horizontalHeader().setMinimumSectionSize(110)
        t.horizontalHeader().setStretchLastSection(False)
        self.nota.setText(NOTAS[grupo])
        r = next((r for r, linha in enumerate(dados) if linha[0] == escolher), 0)
        t.selectRow(r)
        t.scrollToItem(t.item(r, 0))
        for b in (self.novo, self.copiar, self.editar, self.apagar):
            b.setVisible(grupo == ACOS)
        self.trazer.setVisible(grupo == ACOS and bool(bb.so_do_projeto()[1]))
        self.do_projeto.setVisible(grupo == CONCRETO and self._tem_projeto)
        self._botoes()

    def selecionado(self) -> str:
        r = self.tabela.currentRow()
        return self.tabela.item(r, 0).text() if r >= 0 and self.tabela.item(r, 0) else ""

    def _botoes(self) -> None:
        nome = self.selecionado()
        proprio = any(a.nome == nome for a in bb.do_escritorio().acos)
        self.copiar.setEnabled(bool(nome))
        self.editar.setEnabled(proprio)
        self.apagar.setEnabled(proprio)
        self.trazer.setEnabled(nome in bb.so_do_projeto()[1])

    def _motivo(self, a: mt.Aco, no_lugar_de: str, usados: set[str]) -> str:
        if a.nome in usados and bb.definicoes()[1].get(a.nome) != a:
            return f"{a.nome} está em uso no projeto aberto com outros valores: escolha outro nome"
        try:
            bb.guardar_aco(bb.copia(bb.do_escritorio()), a, no_lugar_de)
        except ValueError as erro:
            return str(erro)
        return ""

    def _editar(self, a: mt.Aco, titulo: str, no_lugar_de: str = "", em_uso: bool = False) -> bool:
        usados = self.central.em_uso()
        janela = JanelaAco(a, titulo, lambda x: self._motivo(x, no_lugar_de, usados), em_uso, self)
        if not janela.exec():
            return False
        novo = janela.aco()
        feito = self.central.mudar(lambda b: bb.guardar_aco(b, novo, no_lugar_de))
        self.recarregar(novo.nome)
        return feito

    def criar(self) -> bool:
        return self._editar(mt.Aco(bb.nome_livre(bb.do_escritorio(), "Aço novo"), 350, 485), "Novo aço")

    def copiar_para_editar(self) -> bool:
        a = mt.aco(self.selecionado())
        return self._editar(mt.Aco(bb.nome_livre(bb.do_escritorio(), a.nome), a.fy, a.fu), f"Copiar {a.nome}")

    def editar_proprio(self) -> bool:
        a = next(x for x in bb.do_escritorio().acos if x.nome == self.selecionado())
        if a.nome in self.central.em_uso():
            return self._editar(mt.Aco(bb.nome_livre(bb.do_escritorio(), a.nome), a.fy, a.fu), f"Editar {a.nome}", em_uso=True)
        return self._editar(a, f"Editar {a.nome}", a.nome)

    def editar_ou_copiar(self) -> bool:
        return self.grupo() == ACOS and (self.editar_proprio() if self.editar.isEnabled() else self.copiar_para_editar())

    def apagar_proprio(self) -> bool:
        nome = self.selecionado()
        texto = f"Apagar {nome} da biblioteca do escritório?"
        if nome in self.central.em_uso():
            texto += "\n\nEle está em uso no projeto aberto, que guarda os valores dele."
        if QMessageBox.question(self, "Apagar", texto) != QMessageBox.StandardButton.Yes:
            return False

        def fazer(b: bb.Biblioteca) -> None:
            b.acos = [a for a in b.acos if a.nome != nome]
        self.central._assumir_projeto()
        feito = self.central.mudar(fazer)
        self.recarregar()
        return feito

    def trazer_do_projeto(self) -> bool:
        a = bb.so_do_projeto()[1][self.selecionado()]
        novo = mt.Aco(bb.nome_livre(bb.do_escritorio(), a.nome), a.fy, a.fu)
        feito = self.central.mudar(lambda b: bb.guardar_aco(b, novo))
        self.recarregar(novo.nome)
        return feito
