"""Janela de Processamento (D.2P, pedidos PRC-01 e PRC-03 de 07/11/2026). Sem cálculo.

Global por grupos (com atalhos "Somente esforços", "Esforços e armaduras" e "Tudo") ou só um pavimento. A tabela
mostra o plano: o que rodaria, o que está bloqueado e por quê. Desde 22/11/2026 o "Processar" registra o plano no
painel Processamento e a janela principal o executa na janela de andamento (`janelas.andamento`).
"""
from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
    QPushButton, QRadioButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from estructo.modelo import Edificio
from estructo.modelo.emissao import ATUALIZAR, EMITIDA
from estructo.processamento import (
    ATALHOS, BLOQUEADO, CHAVES, DO_PAVIMENTO, ESFORCOS_E_ARMADURAS, GLOBAL, GRUPOS, PAVIMENTO, RODA, TITULO, Plano,
    assinaturas_da_analise, montar_plano,
)
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COLUNAS = ("Grupo", "Situação", "Motivo")


class JanelaProcessamento(QDialog):
    def __init__(self, edificio: Edificio, escopo: str = GLOBAL, pavimento_id: str = "",
                 pai: QWidget | None = None, criterios=(), trrf: int | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaProcessamento")
        self.setWindowTitle(f"Processamento — {edificio.nome}")
        self.resize(900, 700)
        self.edificio = edificio
        self.criterios = tuple(criterios)      # critérios do projeto entram na comparação (D-16)
        self.trrf = trrf                       # INC.3: 0 = o plano avisa que o incêndio não roda
        # uma vez só: a janela é modal, o modelo não muda com ela aberta (obra grande: 0,2 s por conta)
        self._da_analise = assinaturas_da_analise(edificio, self.criterios)
        coluna = QVBoxLayout(self)

        topo = QHBoxLayout()
        self.botao_global = QRadioButton("Processamento global")
        self.botao_pavimento = QRadioButton("Só o pavimento")
        grupo_escopo = QButtonGroup(self)
        for b in (self.botao_global, self.botao_pavimento):
            grupo_escopo.addButton(b)
            topo.addWidget(b)
        self.planta = QComboBox()
        self.planta.setObjectName("plantaProcessamento")
        for p in sorted(edificio.pavimentos, key=lambda p: -p.cota):
            self.planta.addItem(p.nome, p.id)
        self.planta.setCurrentIndex(max(self.planta.findData(pavimento_id), 0))
        topo.addWidget(self.planta)
        topo.addStretch(1)
        coluna.addLayout(topo)

        caixa = QGroupBox("O que processar")
        grade = QGridLayout(caixa)
        self.marcas: dict[str, QCheckBox] = {}
        for k, (chave, titulo, descricao) in enumerate(GRUPOS):
            marca = QCheckBox(titulo)
            marca.setObjectName(f"grupo_{chave}")
            marca.setToolTip(descricao)
            marca.setChecked(chave in ESFORCOS_E_ARMADURAS)
            marca.toggled.connect(lambda *_: self._atualizar())
            self.marcas[chave] = marca
            grade.addWidget(marca, k // 4, k % 4)
        atalhos = QHBoxLayout()
        atalhos.addWidget(QLabel("Atalhos:"))
        self.botoes_atalho: dict[str, QPushButton] = {}
        for nome, chaves in ATALHOS.items():
            botao = QPushButton(nome)
            botao.clicked.connect(lambda _=False, c=chaves: self.escolher(c))
            self.botoes_atalho[nome] = botao
            atalhos.addWidget(botao)
        atalhos.addStretch(1)
        grade.addLayout(atalhos, len(GRUPOS) // 4 + 1, 0, 1, 4)
        coluna.addWidget(caixa)

        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setObjectName("planoProcessamento")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.tabela.verticalHeader().hide()
        coluna.addWidget(self.tabela, 1)
        self.resumo = QLabel()
        self.resumo.setObjectName("resumoProcessamento")
        self.resumo.setWordWrap(True)
        coluna.addWidget(self.resumo)
        self.aviso = aviso = QLabel()
        aviso.setWordWrap(True)
        pintar(aviso, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(aviso)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("Processar")
        coluna.addWidget(self.barra)

        self.botao_global.toggled.connect(lambda *_: self._atualizar())
        self.planta.currentIndexChanged.connect(lambda *_: self._atualizar())
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        (self.botao_pavimento if escopo == PAVIMENTO else self.botao_global).setChecked(True)
        self._atualizar()

    # --- dados ---------------------------------------------------------------------------
    def escopo(self) -> str:
        return PAVIMENTO if self.botao_pavimento.isChecked() else GLOBAL

    def grupos(self) -> tuple[str, ...]:
        return tuple(c for c in CHAVES if self.marcas[c].isChecked())

    def escolher(self, chaves) -> None:
        for c, marca in self.marcas.items():
            marca.blockSignals(True)
            marca.setChecked(c in chaves)
            marca.blockSignals(False)
        self._atualizar()

    def plano(self) -> Plano:
        return montar_plano(self.edificio, self.edificio.processamento, self.escopo(), self.grupos(),
                            self.planta.currentData() or "", self.criterios, self._da_analise, self.trrf)

    def descricao(self) -> str:
        """Linha do painel Processamento ao confirmar."""
        p = self.plano()
        alvo = "global" if p.escopo == GLOBAL else f"do pavimento {self.planta.currentText()}"
        return f"Plano {alvo}: {', '.join(TITULO[c] for c in p.roda)}."

    # --- tela ----------------------------------------------------------------------------
    def _atualizar(self) -> None:
        pavimento = self.escopo() == PAVIMENTO
        self.planta.setEnabled(pavimento)
        self.aviso.setText(
            "Processar refaz o dimensionamento e os detalhes só da planta escolhida, com os esforços do último global; os "
            "detalhes das outras plantas ficam como estão." if pavimento else
            "Processar roda o pórtico, as grelhas e vigas, os pilares e as fundações numa janela de andamento, sem travar a "
            "tela; os demais grupos ainda não têm execução.")
        for c, marca in self.marcas.items():   # no pavimento, os grupos do global ficam cinza (só no global)
            marca.setEnabled(not pavimento or c in DO_PAVIMENTO)
        for botao in self.botoes_atalho.values():
            botao.setEnabled(not pavimento)
        plano = self.plano()
        self.tabela.setRowCount(len(plano.itens))
        cores = {RODA: CORES.verde_ok, BLOQUEADO: CORES.vermelho}
        for r, item in enumerate(plano.itens):
            for k, texto in enumerate((item.titulo, item.situacao, item.motivo)):
                celula = QTableWidgetItem(texto)
                if item.situacao in cores and k == 1:
                    celula.setForeground(QColor(cores[item.situacao]))
                elif item.situacao not in cores:
                    celula.setForeground(QColor(CORES.texto_secundario))
                self.tabela.setItem(r, k, celula)
        self.tabela.resizeColumnsToContents()
        self.tabela.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        partes = [] if plano.bloqueio else [f"{len(plano.roda)} grupo(s) rodariam."]
        if plano.plantas_alteradas:
            partes.append(f"Modelo alterado desde o último global ({len(plano.plantas_alteradas)} parte(s)).")
        elif self.edificio.processamento.existe:
            data = self.edificio.processamento.data
            partes.append("Esforços em dia: o modelo não mudou depois do último global"
                          + (f" ({data})." if data else "."))
        marcadas = [f for f in self.edificio.folhas if f.desatualizada]        # SF.1: só as que mostram a mudança
        if marcadas:
            emitidas = sum(1 for f in marcadas if f.status in (EMITIDA, ATUALIZAR))
            partes.append(f"{len(marcadas)} folha(s) desatualizada(s)"
                          + (f", {emitidas} já emitida(s)." if emitidas else "."))
        if plano.bloqueio:
            partes.insert(0, plano.bloqueio)
        self.resumo.setText(" ".join(partes))
        pintar(self.resumo, lambda: f"color:{CORES.vermelho if plano.bloqueio else CORES.texto};")
        self.barra.botao_aplicar.setEnabled(plano.pode_rodar)
        self.barra.motivo.setText("Processamento bloqueado" if plano.bloqueio else "")
