"""BP.1: a aba «Materiais» da central: os aços, os parafusos, os eletrodos e os chumbadores (BP.4) de fábrica e os do escritório e, só para
consulta, os concretos e as armaduras."""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import QLocale, Qt
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QListWidget, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo.aco import ancoragem, ligacoes
from estructo.aco import biblioteca as bb
from estructo.aco import materiais as mt
from estructo.aco import meios_proprios as mp
from estructo.modelo.biblioteca_materiais import BIBLIOTECA_PADRAO
from estructo.unidades import formatar_numero
from estructo_ui.janelas.central_meios import JanelaMeio
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

ACOS, PARAFUSOS, ELETRODOS, CHUMBADORES, CONCRETO = "Aços estruturais", "Parafusos", "Eletrodos", "Chumbadores", "Concreto e armaduras"
NOTAS = {
    ACOS: "Os das normas são fixos: copie um para criar o do escritório. O fu é o menor da faixa do produto.",
    PARAFUSOS: "Os das normas ASTM e ISO 898-1 são fixos: copie um para criar o do escritório.",
    ELETRODOS: "Resistência mínima à tração do metal da solda. Os da NBR 8800:2024 são fixos: copie um para criar o do escritório.",
    CHUMBADORES: "Os aços que cada tipo de chumbador aceita e, no parabolt, os produtos. O da Tabela 18 da NBR 8800 é sempre em ASTM A36.",
    CONCRETO: "O que «Incluir biblioteca padrão» põe no projeto. Os concretos e as armaduras se editam em cada projeto.",
}
TIPOS_DO_GRUPO = {PARAFUSOS: (mp.PARAFUSO,), ELETRODOS: (mp.ELETRODO,), CHUMBADORES: tuple(mp.CHUMBADORES)}
_TIPO_DO_CHUMBADOR = {v: k for k, v in mp.CHUMBADORES.items()}
PARABOLT_DE_PARTIDA = ancoragem.ACOS[ancoragem.PARABOLT][0].nome
_NOVO = {ACOS: "Novo aço…", PARAFUSOS: "Novo parafuso…", ELETRODOS: "Novo eletrodo…", CHUMBADORES: "Novo chumbador…"}


NOVOS = {PARAFUSOS: mp.Meio("Parafuso novo", mp.PARAFUSO, 640, 800), ELETRODOS: mp.Meio("Eletrodo novo", mp.ELETRODO, fub=485),
         CHUMBADORES: mp.Meio("Chumbador novo", mp.BARRA_GANCHO, 250, 400)}


def _mpa(v: float) -> str:
    return formatar_numero(v, 1 if v % 1 else 0)


def _ate(d: float) -> str:
    return formatar_numero(d, 1) if d < 100 else "sem limite"


def _origem(grupo: str, nome: str) -> str:
    """De onde vem o item: o do projeto aberto que difere do escritório, o do escritório ou o de fábrica."""
    soltos, b = bb.so_do_projeto(), bb.do_escritorio()
    if nome in (soltos.acos if grupo == ACOS else soltos.meios):
        return "Projeto aberto"
    return "Escritório" if any(x.nome == nome for x in (b.acos if grupo == ACOS else b.meios)) else "Norma" if nome != PARABOLT_DE_PARTIDA else "Partida"


def itens(grupo: str) -> list[tuple[str, str]]:
    """(tipo, nome) de cada linha de `linhas`; o tipo só importa nos meios de ligação."""
    if grupo == ACOS:
        return [("", a.nome) for a in mt.acos()]
    if grupo == PARAFUSOS:
        return [(mp.PARAFUSO, c.nome) for c in ligacoes.classes()]
    if grupo == ELETRODOS:
        return [(mp.ELETRODO, n) for n in ligacoes.eletrodos()]
    if grupo == CHUMBADORES:
        return [(_TIPO_DO_CHUMBADOR.get(t, ""), a.nome) for t in ancoragem.TIPOS
                for a in (ancoragem.acos_do(t) if t in ancoragem.ACOS else (ancoragem.A36,))]
    return [("", m.nome) for m in BIBLIOTECA_PADRAO]


def linhas(grupo: str) -> tuple[tuple[str, ...], list[tuple[str, ...]]]:
    """(cabeçalho, linhas) de cada grupo."""
    if grupo == ACOS:
        return ("Aço", "fy (MPa)", "fu (MPa)", "fu/fy", "Origem"), [(a.nome, _mpa(a.fy), _mpa(a.fu), formatar_numero(a.fu / a.fy, 2), _origem(grupo, a.nome))
                                                                     for a in mt.acos()]
    if grupo == PARAFUSOS:
        return ("Classe", "fyb (MPa)", "fub (MPa)", "Diâmetro até (mm)", "Por atrito", "Origem"), [
            (c.nome, _mpa(c.fyb), _mpa(c.fub), _ate(c.d_max), "sim" if ligacoes.protensao_de(c) else "não", _origem(grupo, c.nome)) for c in ligacoes.classes()]
    if grupo == ELETRODOS:
        return ("Eletrodo", "fw (MPa)", "Origem"), [(n, _mpa(v), _origem(grupo, n)) for n, v in ligacoes.eletrodos().items()]
    if grupo == CHUMBADORES:
        saida = []
        for (tipo, nome), t in zip(itens(grupo), (t for t in ancoragem.TIPOS for _a in (ancoragem.acos_do(t) if t in ancoragem.ACOS else (0,))), strict=True):
            if t == ancoragem.PARABOLT:
                fy, fu, ate = "da tabela", "da tabela", ", ".join(formatar_numero(d, 1).removesuffix(",0") for d in ancoragem.parabolts(nome))
            else:
                a = ancoragem.aco_do(t, nome) if tipo else ancoragem.A36
                fy, fu, ate = _mpa(a.fyb), _mpa(a.fub), "até " + _ate(a.d_max) if a.d_max < 100 else "sem limite"
            saida.append((ancoragem.TIPOS[t], nome, fy, fu, ate, _origem(grupo, nome)))
        return ("Tipo", "Aço ou produto", "fy (MPa)", "fu (MPa)", "Diâmetros (mm)", "Origem"), saida
    return ("Material", "Tipo", "fck ou fyk (MPa)", "Peso específico (kN/m³)"), [
        (m.nome, m.tipo, _mpa(m.resistencia), formatar_numero(m.peso_especifico, 1)) for m in BIBLIOTECA_PADRAO]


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
    """`central`: a janela que grava a biblioteca (`mudar`, `em_uso`). O dos fechamentos (`central_fechamentos`) troca só de que lista vêm os itens."""
    notas, sem_edicao, objetos = NOTAS, CONCRETO, ("gruposDeMateriais", "tabelaDeMateriais")

    def __init__(self, central, abrir_materiais=None) -> None:
        super().__init__()
        self.central = central
        self._itens: list[tuple[str, str]] = []
        linha = QHBoxLayout(self)
        self.grupos = QListWidget()
        self.grupos.setObjectName(self.objetos[0])
        self.grupos.addItems(list(self.notas))
        self.grupos.setFixedWidth(230)
        self.grupos.setSpacing(3)
        self.grupos.currentRowChanged.connect(lambda _r: self.recarregar())
        linha.addWidget(self.grupos)
        coluna = QVBoxLayout()
        linha.addLayout(coluna, 1)
        self.tabela = t = QTableWidget()
        t.setObjectName(self.objetos[1])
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
        return item.text() if item is not None else next(iter(self.notas))

    def _dados(self, grupo: str) -> tuple:
        """(cabeçalho, linhas, itens)"""
        return *linhas(grupo), itens(grupo)

    def recarregar(self, escolher: str = "") -> None:
        if self.grupos.currentRow() < 0:
            self.grupos.setCurrentRow(0)                     # volta aqui pelo sinal
            return
        grupo, t = self.grupo(), self.tabela
        escolher = escolher or self.selecionado()
        cabecalho, dados, self._itens = self._dados(grupo)
        t.clear()
        t.setColumnCount(len(cabecalho))
        t.setHorizontalHeaderLabels(cabecalho)
        t.setRowCount(len(dados))
        for r, linha in enumerate(dados):
            for c, texto in enumerate(linha):
                celula = QTableWidgetItem(texto)
                if texto[:1].isdigit() and "MPa" in cabecalho[c] or "(m)" in cabecalho[c] or "(mm)" in cabecalho[c] or cabecalho[c] in ("fu/fy", "Peso específico (kN/m³)"):
                    celula.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                t.setItem(r, c, celula)
        for c in range(len(cabecalho)):
            t.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        t.horizontalHeader().setMinimumSectionSize(110)
        t.horizontalHeader().setStretchLastSection(False)
        self.nota.setText(self.notas[grupo])
        r = next((r for r, (_tipo, nome) in enumerate(self._itens) if nome == escolher), 0)
        t.selectRow(r)
        t.scrollToItem(t.item(r, 0))
        for b in (self.novo, self.copiar, self.editar, self.apagar):
            b.setVisible(grupo != self.sem_edicao)
        self.novo.setText(self._novo(grupo))
        self.trazer.setVisible(any(nome in self._soltos() for _tipo, nome in self._itens))
        self.do_projeto.setVisible(grupo == self.sem_edicao and self._tem_projeto)
        self._botoes()

    def _novo(self, grupo: str) -> str:
        return _NOVO.get(grupo, "")

    def _pode_copiar(self, tipo: str) -> bool:
        return self.grupo() == ACOS or bool(tipo)            # o chumbador da Tabela 18 é só o de A36

    def selecionado(self) -> str:
        return self._item()[1]

    def _item(self) -> tuple[str, str]:
        r = self.tabela.currentRow()
        return self._itens[r] if 0 <= r < len(self._itens) else ("", "")

    def _soltos(self) -> dict:
        """Os do projeto aberto que o escritório não tem iguais, no grupo da tela."""
        soltos = bb.so_do_projeto()
        return {} if self.grupo() == CONCRETO else soltos.acos if self.grupo() == ACOS else soltos.meios

    def _do_escritorio(self) -> list:
        b = bb.do_escritorio()
        return b.acos if self.grupo() == ACOS else b.meios if self.grupo() != CONCRETO else []

    def _botoes(self) -> None:
        tipo, nome = self._item()
        proprio = any(a.nome == nome for a in self._do_escritorio())
        self.copiar.setEnabled(bool(nome) and self._pode_copiar(tipo))
        self.editar.setEnabled(proprio)
        self.apagar.setEnabled(proprio)
        self.trazer.setEnabled(nome in self._soltos())

    def _guardar(self, b: bb.Biblioteca, x, no_lugar_de: str = "") -> None:
        (bb.guardar_meio if isinstance(x, mp.Meio) else bb.guardar_aco)(b, x, no_lugar_de)

    def _janela(self, a, titulo: str, conferir, em_uso: bool, tipos: tuple[str, ...]) -> tuple[QDialog, object]:
        """(a janela, o que devolve o item dela)"""
        j = JanelaMeio(a, titulo, conferir, em_uso, tipos, self) if isinstance(a, mp.Meio) else JanelaAco(a, titulo, conferir, em_uso, self)
        return j, j.meio if isinstance(a, mp.Meio) else j.aco

    def _motivo(self, a, no_lugar_de: str, usados: set[str]) -> str:
        if a.nome in usados and next((d[a.nome] for d in bb.definicoes()[1:] if a.nome in d), None) != a:
            return f"{a.nome} está em uso no projeto aberto com outros valores: escolha outro nome"
        try:
            self._guardar(bb.copia(bb.do_escritorio()), a, no_lugar_de)
        except ValueError as erro:
            return str(erro)
        return ""

    def _editar(self, a, titulo: str, no_lugar_de: str = "", em_uso: bool = False, tipos: tuple[str, ...] = ()) -> bool:
        usados = self.central.em_uso()
        conferir = lambda x: self._motivo(x, no_lugar_de, usados)  # noqa: E731
        janela, ler = self._janela(a, titulo, conferir, em_uso, tipos)
        if not janela.exec():
            return False
        novo = ler()
        feito = self.central.mudar(lambda b: self._guardar(b, novo, no_lugar_de))
        self.recarregar(novo.nome)
        return feito

    def criar(self) -> bool:
        if self.grupo() != ACOS:
            novo = NOVOS[self.grupo()]
            return self._editar(replace(novo, nome=bb.nome_livre(bb.do_escritorio(), novo.nome)), _NOVO[self.grupo()].rstrip("…"),
                                tipos=TIPOS_DO_GRUPO[self.grupo()])
        return self._editar(mt.Aco(bb.nome_livre(bb.do_escritorio(), "Aço novo"), 350, 485), "Novo aço")

    def copiar_para_editar(self) -> bool:
        tipo, nome = self._item()
        livre = bb.nome_livre(bb.do_escritorio(), nome if nome != PARABOLT_DE_PARTIDA else "Parabolt novo")
        if self.grupo() == ACOS:
            a = replace(mt.aco(nome), nome=livre)
        else:
            proprio = bb.definicoes().meios.get(nome)
            a = replace(proprio, nome=livre) if proprio else mp.de_fabrica(tipo, nome, livre)
        return self._editar(a, f"Copiar {nome}")

    def editar_proprio(self) -> bool:
        a = next(x for x in self._do_escritorio() if x.nome == self.selecionado())
        if a.nome in self.central.em_uso():
            return self._editar(replace(a, nome=bb.nome_livre(bb.do_escritorio(), a.nome)), f"Editar {a.nome}", em_uso=True)
        return self._editar(a, f"Editar {a.nome}", a.nome)

    def editar_ou_copiar(self) -> bool:
        return self.editar_proprio() if self.editar.isEnabled() else self.copiar.isEnabled() and self.copiar_para_editar()

    def apagar_proprio(self) -> bool:
        nome = self.selecionado()
        item = next(x for x in self._do_escritorio() if x.nome == nome)
        texto = f"Apagar {nome} da biblioteca do escritório?"
        if nome in self.central.em_uso():
            texto += "\n\nEle está em uso no projeto aberto, que guarda os valores dele."
        if QMessageBox.question(self, "Apagar", texto) != QMessageBox.StandardButton.Yes:
            return False

        def fazer(b: bb.Biblioteca) -> None:
            b.acos, b.meios, b.produtos = ([a for a in lista if a != item] for lista in (b.acos, b.meios, b.produtos))
        feito = self.central.mudar(fazer)
        self.recarregar()
        return feito

    def trazer_do_projeto(self) -> bool:
        a = self._soltos()[self.selecionado()]
        novo = replace(a, nome=bb.nome_livre(bb.do_escritorio(), a.nome))
        feito = self.central.mudar(lambda b: self._guardar(b, novo))
        self.recarregar(novo.nome)
        return feito
