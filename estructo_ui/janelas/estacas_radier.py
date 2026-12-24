"""SE.5b, Lajes › Estacas do radier: a tabela das estacas da laje sobre base elástica (posição, dados, molas e carga admissível) e a distribuição em
malha. Os valores voltam em unidades internas; quem altera o modelo é `comandos_modelador.definir_estacas_radier`."""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QPushButton, QSpinBox, QTableWidget, QVBoxLayout)

from estructo import unidades as un
from estructo.modelo import comandos_modelador as cmd
from estructo.modelo.comandos import ComandoRecusado
from estructo.modelo.elementos import EstacaRadier, _novo_id
from estructo_ui.entrada import CampoNumerico

CABECA = (("Articulada", False), ("Engastada", True))
# campo, título, grandeza, unidade (None: a de apresentação), casas
CAMPOS = (("x", "x", "comprimento", "m", 3), ("y", "y", "comprimento", "m", 3), ("diametro", "Diâmetro", "dimensao_secao", None, 0),
          ("comprimento", "Comprimento", "comprimento", "m", 2), ("embutimento", "Embutimento", "dimensao_secao", None, 1),
          ("mola_vertical", "Mola vertical", "forca_por_comprimento", None, 0), ("mola_horizontal", "Mola horizontal", "forca_por_comprimento", None, 0),
          ("carga_admissivel", "Carga admissível", "forca", None, 1))
COLUNA_CABECA = 6                         # depois do embutimento


class JanelaEstacasRadier(QDialog):
    def __init__(self, edificio, laje, comprimento_padrao: float, pai=None) -> None:
        super().__init__(pai)
        self.edificio, self.laje = edificio, laje
        self.setObjectName("janelaEstacasRadier")
        self.setWindowTitle(f"Estacas do radier {laje.nome}")
        coluna = QVBoxLayout(self)
        coluna.addWidget(self._malha())
        titulos = [f"{t}\n({u or un.unidade_de_apresentacao(g)})" for _c, t, g, u, _n in CAMPOS]
        self.tabela = QTableWidget(0, len(CAMPOS) + 2)
        self.tabela.setObjectName("tabelaEstacasRadier")
        self.tabela.setHorizontalHeaderLabels(["Estaca", *titulos[:COLUNA_CABECA - 1], "Cabeça", *titulos[COLUNA_CABECA - 1:]])
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.linhas: list[tuple[EstacaRadier, QLineEdit, QComboBox, dict[str, CampoNumerico]]] = []
        for e in laje.estacas:
            self._linha(e)
        coluna.addWidget(self.tabela, 1)
        faixa = QHBoxLayout()
        for nome, texto, acao, dica in (
                ("adicionarEstaca", "Adicionar", self.adicionar, "Mais uma estaca, com os dados da linha escolhida"),
                ("excluirEstaca", "Excluir", self.excluir, "Tira as linhas escolhidas"),
                ("repetirEstaca", "Repetir dados em todas", self.repetir, "Diâmetro, comprimento, molas e carga da linha escolhida em todas as estacas")):
            b = QPushButton(texto)
            b.setObjectName(nome)
            b.setToolTip(dica)
            b.setAutoDefault(False)
            b.clicked.connect(acao)
            faixa.addWidget(b)
        faixa.addStretch(1)
        coluna.addLayout(faixa)
        padrao = un.formatar_numero(comprimento_padrao, 1)
        nota = QLabel(f"Comprimento 0: o dos critérios, {padrao} m. Mola vertical 0: as molas vêm da sondagem, com o efeito de grupo. "
                      "Carga admissível 0: a da sondagem.")
        nota.setWordWrap(True)
        coluna.addWidget(nota)
        self.erro = QLabel()
        self.erro.setObjectName("erroEstacasRadier")
        self.erro.setWordWrap(True)
        self.erro.hide()
        coluna.addWidget(self.erro)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)
        self.resize(1180, 560)

    def _malha(self) -> QGroupBox:
        grupo = QGroupBox("Distribuir em malha")
        faixa = QHBoxLayout(grupo)
        self.nx, self.ny = QSpinBox(), QSpinBox()
        for s, nome in ((self.nx, "malhaNx"), (self.ny, "malhaNy")):
            s.setObjectName(nome)
            s.setRange(1, 60)
            s.setValue(3)
            s.setMinimumWidth(64)
        ultima = self.laje.estacas[-1] if self.laje.estacas else EstacaRadier()
        self.diametro = CampoNumerico("dimensao_secao", ultima.diametro, casas=0, minimo=0.10, maximo=3.0)
        self.comprimento = CampoNumerico("comprimento", ultima.comprimento, unidade="m", casas=2, minimo=0.0, maximo=80.0)
        self.borda = CampoNumerico("comprimento", max(1.0, 1.5 * ultima.diametro), unidade="m", casas=2, minimo=0.0)
        for rotulo, campo in (("Em x", self.nx), ("Em y", self.ny), ("Eixo até a borda", self.borda), ("Diâmetro", self.diametro),
                              ("Comprimento", self.comprimento)):
            forma = QFormLayout()
            forma.addRow(rotulo, campo)
            faixa.addLayout(forma)
        b = QPushButton("Distribuir")
        b.setObjectName("distribuirEstacas")
        b.setToolTip("Troca todas as estacas da tabela pelas da malha")
        b.setAutoDefault(False)
        b.clicked.connect(self.distribuir)
        faixa.addWidget(b)
        return grupo

    # --- linhas ------------------------------------------------------------------------------------------------------
    def _linha(self, e: EstacaRadier) -> None:
        k = self.tabela.rowCount()
        self.tabela.insertRow(k)
        nome, cabeca = QLineEdit(e.nome), QComboBox()
        for texto, valor in CABECA:
            cabeca.addItem(texto, valor)
        cabeca.setCurrentIndex(int(e.engastada))
        campos = {c: CampoNumerico(g, getattr(e, c), unidade=u, casas=n, minimo=None if c in ("x", "y") else 0.0, minimo_inclusivo=c != "diametro")
                  for c, _t, g, u, n in CAMPOS}
        for campo in campos.values():
            campo.rotulo_unidade.hide()                      # a unidade já está no título da coluna
        self.tabela.setCellWidget(k, 0, nome)
        for j, campo in enumerate(campos.values(), 1):
            self.tabela.setCellWidget(k, j + (j >= COLUNA_CABECA), campo)
        self.tabela.setCellWidget(k, COLUNA_CABECA, cabeca)
        self.linhas.append((e, nome, cabeca, campos))

    def _lida(self, k: int) -> EstacaRadier:
        e, nome, cabeca, campos = self.linhas[k]
        lidos = {c: w.valor() for c, w in campos.items()}
        return replace(e, nome=nome.text().strip(), engastada=bool(cabeca.currentData()), **{c: float(v) for c, v in lidos.items() if isinstance(v, (int, float))})

    def estacas(self) -> list[EstacaRadier]:
        return [self._lida(k) for k in range(len(self.linhas))]

    def _refazer(self, estacas) -> None:
        self.tabela.setRowCount(0)
        self.linhas.clear()
        for e in estacas:
            self._linha(e)

    def _escolhidas(self) -> list[int]:
        return sorted({i.row() for i in self.tabela.selectionModel().selectedRows()})

    def _nomes(self, quantos: int, fora: set[str]) -> list[str]:
        """Os próximos livres no edifício e nesta tabela."""
        achados = cmd.nomes_de_estacas(self.edificio, quantos + len(fora) + len(self.laje.estacas))
        proprios = [e.nome for e in self.laje.estacas]                       # os nomes desta laje voltam a valer quando a estaca sai
        return sorted((n for n in {*achados, *proprios} if n not in fora), key=lambda n: (len(n), n))[:quantos]

    def adicionar(self) -> None:
        escolhida = self._escolhidas()
        base = self._lida(escolhida[-1]) if escolhida else self._lida(len(self.linhas) - 1) if self.linhas else EstacaRadier()
        [nome] = self._nomes(1, {e.nome for e in self.estacas()})
        self._linha(replace(base, id=_novo_id(), nome=nome))
        self.tabela.selectRow(self.tabela.rowCount() - 1)

    def excluir(self) -> None:
        fora = set(self._escolhidas())
        self._refazer([e for k, e in enumerate(self.estacas()) if k not in fora])

    def repetir(self) -> None:
        escolhida = self._escolhidas()
        if not escolhida:
            self._avisar("Escolha a linha com os dados que valem para todas.")
            return
        base, atuais = self._lida(escolhida[0]), self.estacas()
        self._refazer([replace(base, id=e.id, nome=e.nome, x=e.x, y=e.y) for e in atuais])

    def distribuir(self) -> None:
        atuais = self.estacas()
        base = replace(atuais[-1] if atuais else EstacaRadier(), diametro=float(self.diametro.valor()), comprimento=float(self.comprimento.valor()))
        try:
            pontos = cmd.malha_de_estacas(cmd.com_aberturas(self.edificio, self.laje), self.nx.value(), self.ny.value(), float(self.borda.valor()), base.diametro)
        except ComandoRecusado as recusa:
            self._avisar(f"Malha: {recusa}.")
            return
        if not pontos:
            self._avisar("Malha: nenhuma estaca cabe no radier com essas medidas.")
            return
        self._avisar("")
        nomes = self._nomes(len(pontos), set())
        self._refazer([replace(base, id=_novo_id(), nome=n, x=x, y=y) for n, (x, y) in zip(nomes, pontos)])

    def _avisar(self, texto: str) -> None:
        self.erro.setText(texto)
        self.erro.setVisible(bool(texto))

    def accept(self) -> None:
        if any(not w.valido() for *_z, campos in self.linhas for w in campos.values()):
            self._avisar("Corrija os campos marcados.")
            return
        try:
            cmd.definir_estacas_radier(self.edificio, self.laje.id, self.estacas())
        except ComandoRecusado as recusa:
            self._avisar(f"{recusa}.")
            return
        super().accept()


__all__ = ["JanelaEstacasRadier"]
