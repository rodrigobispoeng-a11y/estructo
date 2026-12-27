"""MET.21g: a lista de perfis da peça de aço, como no CYPE 3D: todos os da família com o aproveitamento, verde o que passa e vermelho o que
não passa. Clicar noutro pergunta se troca no modelo. A conta é `estructo.aco.lista_de_perfis`; quem abriu a janela faz a troca."""
from __future__ import annotations

import math

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo.aco import lista_de_perfis as lp
from estructo.modelo import perfis_metalicos as pf
from estructo.unidades import formatar_numero
from estructo_ui.janelas import em_segundo_plano as sp
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COLUNAS = ("", "Perfil", "Massa (kg/m)", "Resistência", "Esbeltez", "Flecha", "Aproveitamento", "Governa")
NOTA = ("Percentuais com os esforços de agora. O peso e a rigidez do perfil novo entram ao processar de novo.")
SUBSTITUIR, PROCESSAR = "substituir", "processar"


def _pct(v: float | None) -> str:
    return "—" if v is None else "não resiste" if not math.isfinite(v) else "> 999 %" if v > 9.995 else f"{100 * v:.0f} %"


class JanelaListaDePerfis(QDialog):
    def __init__(self, projeto, edificio, elemento_id: str, aplicar=None, pai: QWidget | None = None) -> None:
        """`aplicar(trocas)`: troca no modelo; True se mudou. `escolha`: SUBSTITUIR ou PROCESSAR depois de aceita."""
        super().__init__(pai)
        self.setObjectName("janelaListaDePerfis")
        self.projeto, self.edificio, self._aplicar = projeto, edificio, aplicar
        self.grupos = lp.grupos_da_peca(edificio, elemento_id)
        self.lista: list[lp.PerfilDaLista] = []
        self.escolha = ""
        self._verificador = None
        self._prontas: dict[int, list[lp.PerfilDaLista]] = {}
        self.setWindowTitle("Perfis")
        self.resize(820, 640)
        coluna = QVBoxLayout(self)
        coluna.setSpacing(10)
        topo = QHBoxLayout()
        self.titulo = QLabel()
        self.titulo.setObjectName("listaDePerfisTitulo")
        self.titulo.setStyleSheet("font-weight:600;")
        topo.addWidget(self.titulo)
        self.trecho = QComboBox()                        # o pilar com lances de perfis diferentes tem uma lista para cada um
        self.trecho.setObjectName("listaDePerfisTrecho")
        for g in self.grupos:
            self.trecho.addItem(f"Lances em {g.atual}")
        self.trecho.setVisible(len(self.grupos) > 1)
        if self.grupos:
            self.setWindowTitle(f"Perfis para {self._pecas()}")
        self.trecho.currentIndexChanged.connect(lambda _i: self.calcular())
        topo.addWidget(self.trecho)
        topo.addStretch(1)
        self.so_passam = QCheckBox("Só os que passam")
        self.so_passam.setObjectName("listaDePerfisSoPassam")
        self.so_passam.toggled.connect(lambda _l: self._mostrar())
        topo.addWidget(self.so_passam)
        coluna.addLayout(topo)
        self.tabela = t = QTableWidget(0, len(COLUNAS))
        t.setObjectName("listaDePerfisTabela")
        t.setHorizontalHeaderLabels(COLUNAS)
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)      # a seleção cobriria o verde e o vermelho
        t.verticalHeader().hide()
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        t.horizontalHeader().setStretchLastSection(True)
        t.itemClicked.connect(lambda item: self.escolher(self.tabela.item(item.row(), 1).text()))
        coluna.addWidget(t, 1)
        nota = QLabel(NOTA)
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        rodape = QHBoxLayout()
        rodape.addStretch(1)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.reject)
        rodape.addWidget(fechar)
        coluna.addLayout(rodape)

    def _pecas(self) -> str:
        nomes = self.grupo.nomes
        return ", ".join(nomes) if len(nomes) <= 6 else f"{', '.join(nomes[:6])} e mais {len(nomes) - 6}"

    @property
    def grupo(self):
        return self.grupos[self.trecho.currentIndex()]

    def calcular(self) -> bool:
        """Verifica a família inteira; False se a peça não tem como ser verificada (o motivo vai no título)."""
        k = self.trecho.currentIndex()
        if k not in self._prontas:
            def conta(aviso):
                if self._verificador is None:
                    self._verificador = lp.verificador(self.projeto, self.edificio)
                return lp.listar(self._verificador, self.grupos[k], aviso)
            try:
                self._prontas[k] = sp.executar(conta, "Verificando os perfis da família", self, "Perfis", com_aviso=True)
            except Exception as erro:                        # noqa: BLE001 (o pórtico que não monta diz por quê)
                self.lista = []
                self._mostrar()
                self.titulo.setText(f"Não foi possível calcular: {erro}")
                return False
        self.lista = self._prontas[k]
        self._mostrar()
        return bool(self.lista)

    def _mostrar(self) -> None:
        g, t = self.grupo, self.tabela
        passam = sum(x.passa for x in self.lista)
        self.titulo.setText(f"{pf.perfil(g.atual).familia}: {passam} de {len(self.lista)} passam" if self.lista
                            else "A peça está fora do pórtico: sem esforços para verificar.")
        linhas = [x for x in self.lista if x.passa or x.perfil == g.atual or not self.so_passam.isChecked()]
        t.setRowCount(len(linhas))
        for r, x in enumerate(linhas):
            cor = QColor(CORES.verde_ok if x.passa else CORES.ambar if x.motivo else CORES.vermelho)
            textos = ("✓" if x.passa else "?" if x.motivo else "✗", x.perfil, formatar_numero(x.massa, 1), _pct(x.resistencia), _pct(x.esbeltez), _pct(x.flecha),
                      _pct(x.aproveitamento), x.motivo[:1].upper() + x.motivo[1:] if x.motivo else x.governa)
            for c, texto in enumerate(textos):
                celula = QTableWidgetItem(texto)
                if c not in (1, 7):
                    celula.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                valor = {3: x.resistencia, 4: x.esbeltez, 5: x.flecha}.get(c)
                if c in (0, 6):
                    celula.setForeground(cor)
                elif valor is not None and valor > 1.0 + 1e-6:
                    celula.setForeground(QColor(CORES.vermelho))
                if x.perfil == g.atual:
                    fonte = celula.font()
                    fonte.setBold(True)
                    celula.setFont(fonte)
                    celula.setBackground(QColor(CORES.selecao_lista))
                    celula.setToolTip("O perfil da peça no modelo")
                t.setItem(r, c, celula)
            if x.perfil == g.atual:
                t.setCurrentCell(r, 1)
                t.scrollToItem(t.item(r, 1), QAbstractItemView.ScrollHint.PositionAtCenter)

    def perguntar(self, texto: str, detalhe: str) -> str:
        """SUBSTITUIR, PROCESSAR ou vazio."""
        caixa = QMessageBox(QMessageBox.Icon.Question, "Substituir o perfil", texto, QMessageBox.StandardButton.NoButton, self)
        caixa.setInformativeText(detalhe)
        botoes = {caixa.addButton("Substituir e processar", QMessageBox.ButtonRole.AcceptRole): PROCESSAR,
                  caixa.addButton("Substituir", QMessageBox.ButtonRole.AcceptRole): SUBSTITUIR}
        cancelar = caixa.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        caixa.setEscapeButton(cancelar)
        caixa.exec()
        return next((v for b, v in botoes.items() if b is caixa.clickedButton()), "")

    def escolher(self, perfil: str) -> bool:
        """O clique na linha: pergunta e troca no modelo."""
        g = self.grupo
        if perfil == g.atual:
            return False
        x = next(q for q in self.lista if q.perfil == perfil)
        massa = x.massa - pf.perfil(g.atual).massa
        situacao = f"Não verificado: {x.motivo}" if x.motivo else f"{'Passa' if x.passa else 'Não passa'}: aproveitamento de {_pct(x.aproveitamento)}"
        escolha = self.perguntar(f"Substituir {g.atual} por {perfil} em {self._pecas()}?",
                                 f"{situacao}. {'+' if massa >= 0 else '−'}{formatar_numero(abs(massa), 1)} kg/m.")
        if escolha and self._aplicar is not None and self._aplicar(lp.trocas(g, perfil)):
            self.escolha = escolha
            self.accept()
            return True
        self._mostrar()                                  # a linha marcada volta a ser a do modelo
        return False
