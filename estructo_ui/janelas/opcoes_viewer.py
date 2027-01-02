"""Opções do «Gerar viewer» (Emitir › Cliente e obra): armaduras, IFC embutido, senha das pranchas e, desde o G14V.13
(pedido do Eng. Rodrigo, 09/12/2026), a lista dos IFC da coordenação que vão junto com a estrutura.

Botões grandes com símbolo, como pedem as regras da thread «APARENCIA E BOTÕES» (06/12/2026).
"""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QGroupBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QSizePolicy, QToolButton, QVBoxLayout, QWidget)

from estructo.bim.viewer.coordenacao import LIMITE_SITE, IFCDaCoordenacao, tamanho_mb
from estructo.modelo.modelos_ifc import COR_DISCIPLINA
from estructo_ui.tema import ESPACOS
from estructo_ui.tema.qt import icone
from estructo_ui.vista3d.painel_ifc import amostra


# maior razão viewer/.ifc medida (09/12/2026, IFC do edifício-exemplo com armaduras: 2,8 MB → 0,71 MB)
RAZAO_PIOR = 0.25


def botao_grande(rotulo: str, nome_icone: str, dica: str, acao) -> QToolButton:
    b = QToolButton()
    b.setText(rotulo)
    b.setIcon(icone(nome_icone))
    b.setIconSize(QSize(ESPACOS.icone_grande_px, ESPACOS.icone_grande_px))
    b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
    b.setProperty("grande", True)
    b.setAutoRaise(True)
    b.setMinimumWidth(84)
    b.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    b.setToolTip(dica)
    b.clicked.connect(acao)
    return b


class DialogoOpcoesViewer(QDialog):
    """`ifcs`: os IFC federados no edifício (`coordenacao.ifcs_do_edificio`); `senha_disponivel`: há a senha de
    publicação do site neste computador."""

    def __init__(self, ifcs: list[IFCDaCoordenacao], senha_disponivel: bool, visiveis: set[str] | None = None,
                 pai: QWidget | None = None, relatorios: tuple[dict[str, bool], str] | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("dialogoOpcoesViewer")
        self.setWindowTitle("Gerar viewer para cliente e obra")
        self.setMinimumWidth(660)
        col = QVBoxLayout(self)
        col.addWidget(QLabel("O viewer abre em qualquer navegador, sem instalar nada. Incluir também:"))
        self.armaduras = QCheckBox("Armaduras dos detalhes gerados e cabos das lajes protendidas (arquivo maior e "
                                   "geração mais lenta)")
        self.ifc = QCheckBox("Modelo IFC da estrutura embutido, com o botão «Baixar IFC»")
        self.armaduras.setChecked(True)
        self.ifc.setChecked(True)
        col.addWidget(self.armaduras)
        col.addWidget(self.ifc)
        # G14V.12 (08/12/2026, senha por obra, decisão do Eng. Rodrigo)
        self.senha = QCheckBox("Pranchas e relatórios só com a senha da obra (o 3D continua aberto pelo QR)")
        self.senha.setObjectName("senhaPranchasViewer")
        self.senha.setToolTip("O Estructo gera a senha e a mantém nas próximas publicações; o site guarda só o hash.")
        self.senha.setEnabled(senha_disponivel)
        self.senha.setChecked(senha_disponivel)
        col.addWidget(self.senha)

        # G14V.14 (22/12/2026): os relatórios na aba «Relatórios» do viewer
        pode, frase = relatorios or ({}, "")
        grupo_r = QGroupBox("Relatórios (para ver e baixar no viewer)")
        rcol = QVBoxLayout(grupo_r)
        self.relatorios: dict[str, QCheckBox] = {}
        for chave, texto in (("resumo", "Resumo estrutural"),
                             ("geral", "Relatório geral de vigas, de todos os pavimentos")):
            c = QCheckBox(texto)
            c.setObjectName(f"relatorio_{chave}_viewer")
            c.setEnabled(bool(pode.get(chave)))
            c.setChecked(bool(pode.get(chave)))
            rcol.addWidget(c)
            self.relatorios[chave] = c
        self.nota_relatorios = QLabel(frase)
        self.nota_relatorios.setWordWrap(True)
        self.nota_relatorios.setVisible(bool(frase))
        rcol.addWidget(self.nota_relatorios)
        col.addWidget(grupo_r)

        # G14V.13: IFC da coordenação
        grupo = QGroupBox("Modelos das outras disciplinas (IFC da coordenação)")
        gcol = QVBoxLayout(grupo)
        self.lista = QListWidget()
        self.lista.setObjectName("listaIfcViewer")
        self.lista.setMinimumHeight(140)
        visiveis = {i.id for i in ifcs} if visiveis is None else visiveis
        for item in ifcs:
            texto = f"{item.nome}   ·   {item.disciplina}   ·   "
            texto += tamanho_mb(item.tamanho) if item.existe else "arquivo não encontrado"
            w = QListWidgetItem(amostra(COR_DISCIPLINA.get(item.disciplina, "")), texto)
            w.setData(Qt.ItemDataRole.UserRole, item.id)
            w.setData(Qt.ItemDataRole.UserRole + 1, item.tamanho)
            w.setToolTip(item.caminho)
            if item.existe:
                w.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsSelectable)
                w.setCheckState(Qt.CheckState.Checked if item.id in visiveis else Qt.CheckState.Unchecked)
            else:
                w.setFlags(Qt.ItemFlag.NoItemFlags)
                w.setCheckState(Qt.CheckState.Unchecked)
            self.lista.addItem(w)
        if not ifcs:
            vazio = QListWidgetItem("Nenhum IFC federado neste edifício (BIM › Importar IFC).")
            vazio.setFlags(Qt.ItemFlag.NoItemFlags)
            self.lista.addItem(vazio)
        linha = QHBoxLayout()
        linha.addWidget(self.lista, 1)
        botoes = QVBoxLayout()
        self.botao_todos = botao_grande("Marcar\ntodos", "mostrar_tudo", "Levar todos os IFC ao viewer",
                                        lambda: self._marcar(True))
        self.botao_nenhum = botao_grande("Nenhum", "ifc_visibilidade", "Só a estrutura, sem os IFC",
                                         lambda: self._marcar(False))
        for b in (self.botao_todos, self.botao_nenhum):
            b.setEnabled(bool(ifcs))
            botoes.addWidget(b)
        botoes.addStretch(1)
        linha.addLayout(botoes)
        gcol.addLayout(linha)
        self.resumo = QLabel()
        self.resumo.setObjectName("resumoIfcViewer")
        self.resumo.setWordWrap(True)
        gcol.addWidget(self.resumo)
        col.addWidget(grupo)
        self.lista.itemChanged.connect(lambda *_: self._resumir())
        self._resumir()

        rodape = QHBoxLayout()
        rodape.addStretch(1)
        self.botao_gerar = botao_grande("Gerar\nviewer", "gerar_viewer", "Gravar o viewer (e publicar, se houver a "
                                        "senha do site neste computador)", self.accept)
        self.botao_cancelar = botao_grande("Cancelar", "fechar", "Fechar sem gerar", self.reject)
        rodape.addWidget(self.botao_gerar)
        rodape.addWidget(self.botao_cancelar)
        col.addLayout(rodape)
        self.resize(self.minimumWidth(), self.sizeHint().height())   # MA.4: em tela baixa o Qt encolhia e cortava os botões

    def _itens(self) -> list[QListWidgetItem]:
        return [self.lista.item(k) for k in range(self.lista.count())
                if self.lista.item(k).flags() & Qt.ItemFlag.ItemIsUserCheckable]

    def _marcar(self, sim: bool) -> None:
        for w in self._itens():
            w.setCheckState(Qt.CheckState.Checked if sim else Qt.CheckState.Unchecked)

    def escolhidos(self) -> list[str]:
        return [w.data(Qt.ItemDataRole.UserRole) for w in self._itens() if w.checkState() == Qt.CheckState.Checked]

    def _resumir(self) -> None:
        marcados = [w for w in self._itens() if w.checkState() == Qt.CheckState.Checked]
        if not self._itens():
            self.resumo.setText("")
            return
        soma = sum(int(w.data(Qt.ItemDataRole.UserRole + 1) or 0) for w in marcados)
        texto = (f"{len(marcados)} de {len(self._itens())} IFC marcado(s), {tamanho_mb(soma)} em arquivos .ifc. "
                 "O viewer leva a geometria comprimida (de 4 % a 25 % do .ifc nos modelos medidos); o tamanho final "
                 f"aparece ao gerar, e acima de {tamanho_mb(LIMITE_SITE)} o Estructo avisa e não publica.")
        if soma * RAZAO_PIOR > LIMITE_SITE:
            texto += " Com estes IFC o viewer pode passar do limite do site."
        self.resumo.setText(texto)
        self.resumo.setStyleSheet("color: #B3261E;" if soma * RAZAO_PIOR > LIMITE_SITE else "")

    def opcoes(self) -> dict:
        from estructo.bim.viewer import publicar as pub
        return {"armaduras": self.armaduras.isChecked(), "ifc": self.ifc.isChecked(),
                "logins": [pub.LOGIN_OBRA] if self.senha.isChecked() else [],
                "coordenacao": self.escolhidos(),
                "relatorios": [k for k, c in self.relatorios.items() if c.isChecked()]}
