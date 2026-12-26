"""Fatia de blocos (21/11/2026): resultados do dimensionamento dos blocos sobre estacas (Dimensionamento › Fundações ›
Resultados).

Uma linha por bloco: pilares, estacas, dimensões, a maior carga característica, a maior reação característica contra a
admissível, as barras inferiores em x e em y e a situação das verificações (estacas G1/G3; bielas, nós e ancoragens).
Valores na unidade de apresentação do projeto (tf no perfil TQS). Embaixo, os avisos da Central do bloco selecionado.
Só mostra: o cálculo é `estructo.fundacoes.blocos.processamento` (sem Qt).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHeaderView, QLabel, QListWidget, QTableWidget, QTableWidgetItem, QVBoxLayout)

from estructo_ui.textos_tela import nas_unidades_da_tela
from estructo import unidades as un
from estructo.fundacoes.blocos import processamento as pb


def colunas() -> tuple[str, ...]:
    uf = un.unidade_de_apresentacao("forca")
    c = list(pb.COLUNAS)
    c[4], c[5] = f"Nk máx ({uf})", f"Rk máx / adm ({uf})"
    return tuple(c)


def linhas(edificio, proc) -> list[tuple[str, ...]]:
    """As linhas da tabela (sem Qt, para o teste), com as forças na unidade de apresentação."""
    uf = un.unidade_de_apresentacao("forca")
    saida = []
    for ln in pb.linhas(edificio, proc):
        nk = "" if ln[4] is None else un.formatar_numero(un.de_interna(float(ln[4]), "forca", uf), 2)
        reac = ln[5]
        if reac:
            reac = " / ".join(p if p == "—" else un.formatar_numero(un.de_interna(float(p), "forca", uf), 1)
                              for p in (x.strip() for x in reac.split("/")))
        saida.append((*ln[:4], nk, reac, *ln[6:]))
    return saida


def verificacoes(proc, bloco_id: str) -> list[str]:
    """Os avisos da Central do bloco (gravidade e texto) e as pendências do detalhe automático."""
    b = proc.blocos.get(bloco_id)
    if b is None:
        return []
    saida = [f"{a.gravidade.capitalize()} {a.codigo}: {a.mensagem}" for a in b.avisos_central()]
    saida += [f"Detalhe: {a}" for a in b.avisos]
    if b.erro:
        saida.append(f"Erro: {b.erro}")
    return [nas_unidades_da_tela(t) for t in saida] or ["Sem avisos: reações, bielas, nós e ancoragens atendem."]


class JanelaResultadosBlocos(QDialog):
    def __init__(self, proc, edificio, parent=None):
        super().__init__(parent)
        self.proc = proc
        self.setObjectName("resultadosBlocos")
        self.setWindowTitle(f"Resultados dos blocos • {edificio.nome}")
        col = QVBoxLayout(self)
        col.addWidget(QLabel(f"<b>{edificio.nome}</b>: ações do pórtico espacial na fundação; blocos rígidos por "
                             "bielas e tirantes (NBR 6118:2023, 22.3 e 22.7), flexíveis pelo modelo sólido (22.7.2.2, "
                             "D-650), e estacas pela NBR 6122:2022. Selecione um bloco "
                             "para ver as verificações."))
        dados = linhas(edificio, proc)
        cols = colunas()
        self._ids = [b.bloco_id for b in proc.ordenados()]
        self.tabela = QTableWidget(len(dados), len(cols))
        self.tabela.setObjectName("tabelaResultadosBlocos")
        self.tabela.setHorizontalHeaderLabels(cols)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setStretchLastSection(True)
        for i, ln in enumerate(dados):
            for j, t in enumerate(ln):
                it = QTableWidgetItem(t)
                if j in (4, 5):
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.tabela.setItem(i, j, it)
        col.addWidget(self.tabela, 1)
        col.addWidget(QLabel("Verificações do bloco selecionado"))
        self.lista = QListWidget()
        self.lista.setObjectName("verificacoesBloco")
        self.lista.setWordWrap(True)
        col.addWidget(self.lista, 1)
        if proc.avisos:
            col.addWidget(QLabel("Avisos do processamento"))
            avisos = QListWidget()
            for a in proc.avisos:
                avisos.addItem(nas_unidades_da_tela(a))
            col.addWidget(avisos)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botoes.rejected.connect(self.reject)
        # Q.7 (D-650): bloco flexível, o sólido 3D com o campo de tensões na combinação crítica
        self.botao_solido = botoes.addButton("Sólido 3D e tensões…", QDialogButtonBox.ButtonRole.ActionRole)
        self.botao_solido.setObjectName("botaoSolidoResultados")
        self.botao_solido.setToolTip("Bloco flexível: campo de tensões, reações, cortes e dimensionamento pelo modelo "
                                     "sólido, na combinação crítica (as outras no seletor)")
        self.botao_solido.clicked.connect(self.abrir_solido)
        self.janela_solido = None
        col.addWidget(botoes)
        self.tabela.currentCellChanged.connect(lambda r, *_: self._mostrar(r))
        if dados:
            self.tabela.selectRow(0)
            self._mostrar(0)
        self.resize(1250, 620)

    def _bloco_selecionado(self):
        linha = self.tabela.currentRow()
        return self.proc.blocos.get(self._ids[linha]) if 0 <= linha < len(self._ids) else None

    def abrir_solido(self) -> None:
        from estructo_ui.blocos.campo_tensoes import JanelaBlocoFlexivel
        item = self._bloco_selecionado()
        if item is None or item.flexivel is None:
            return
        env = item.flexivel
        nome = env.critica()
        carga = next(c for c in env.cargas if c.nome == nome)
        self.janela_solido = JanelaBlocoFlexivel(env.bloco, carga, envoltoria=env)
        self.janela_solido.setWindowTitle(f"Bloco {item.nome} — sólido 3D — {nome}")
        self.janela_solido.resize(1400, 900)
        self.janela_solido.show()
        self.janela_solido.calcular()

    def _mostrar(self, linha: int) -> None:
        if hasattr(self, "botao_solido"):
            item = self.proc.blocos.get(self._ids[linha]) if 0 <= linha < len(self._ids) else None
            self.botao_solido.setEnabled(item is not None and item.flexivel is not None)
        self.lista.clear()
        if 0 <= linha < len(self._ids):
            for t in verificacoes(self.proc, self._ids[linha]):
                self.lista.addItem(t)
