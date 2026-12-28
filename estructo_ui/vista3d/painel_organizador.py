"""Painel «Organizador» da janela 3D (G.2, 28/11/2026, como o Organizador do Trimble Connect).

Cada grupo aparece com a amostra da cor, o nome, quantas peças tem e se é manual ou por regra, e com o olho (a caixa de
marcar). O clique seleciona as peças do grupo na vista; dois cliques editam (a regra, ou o nome do grupo manual). A barra
cria grupo da seleção, grupo por regra e os grupos por tipo de uma vez, troca a cor, renomeia e exclui.
"""
from __future__ import annotations

import weakref

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction, QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QFrame, QLabel, QLineEdit,
                               QListWidgetItem, QToolBar, QVBoxLayout)

from estructo_ui.tema.qt import icone
from estructo_ui.vista3d.lista_com_marca import ListaComMarca

TIPOS_ORGANIZADOR = ("Pilar", "Viga", "Laje", "Sapata", "Bloco", "Estaca", "Tubulão", "Escada", "Muro", "Consolo",
                     "Barra metálica", "Chapa metálica", "Parafusos", "Furos", "Fechamento")
# cores dos grupos por tipo (as da planta e do DXF 3D, mais claras para o concreto): pilar vermelho, viga verde, laje
# cinza, fundações laranja, escada ciano, muro azul
CORES_POR_TIPO = {"Pilar": (0.86, 0.36, 0.36), "Viga": (0.42, 0.70, 0.45), "Laje": (0.72, 0.72, 0.72),
                  "Sapata": (0.93, 0.62, 0.30), "Bloco": (0.93, 0.62, 0.30), "Estaca": (0.80, 0.50, 0.25),
                  "Tubulão": (0.80, 0.50, 0.25),
                  "Escada": (0.35, 0.72, 0.78), "Muro": (0.40, 0.52, 0.82), "Parede": (0.40, 0.52, 0.82),
                  "Consolo": (0.90, 0.50, 0.44), "Barra metálica": (0.30, 0.52, 0.60),
                  "Chapa metálica": (0.85, 0.62, 0.25), "Parafusos": (0.35, 0.35, 0.38), "Furos": (0.20, 0.20, 0.22),
                  "Fechamento": (0.62, 0.70, 0.76)}
ROTULO_TIPO = {"Pilar": "Pilares", "Viga": "Vigas", "Laje": "Lajes", "Sapata": "Sapatas", "Bloco": "Blocos",
               "Estaca": "Estacas", "Tubulão": "Tubulões", "Escada": "Escadas", "Muro": "Muros", "Parede": "Paredes",
               "Consolo": "Consolos", "Barra metálica": "Barras metálicas",
               "Chapa metálica": "Chapas metálicas", "Parafusos": "Parafusos", "Furos": "Furos",
               "Fechamento": "Telhas e painéis"}


def amostra(cor, tamanho: int = 14) -> QIcon:
    pm = QPixmap(tamanho, tamanho)
    if cor is None:
        pm.fill(Qt.GlobalColor.transparent)
        from PySide6.QtGui import QPainter, QPen
        p = QPainter(pm)
        p.setPen(QPen(QColor("#9AA3AD"), 1, Qt.PenStyle.DashLine))
        p.drawRect(1, 1, tamanho - 3, tamanho - 3)
        p.end()
    else:
        pm.fill(QColor.fromRgbF(*cor))
    return QIcon(pm)


class DialogoRegraGrupo(QDialog):
    """Nome e regra do grupo: tipos, pavimentos e trecho do nome (todos ao mesmo tempo)."""

    def __init__(self, pavimentos, grupo=None, pai=None) -> None:
        super().__init__(pai)
        self.setWindowTitle("Grupo por regra" if grupo is None else f"Editar {grupo.nome}")
        forma = QFormLayout(self)
        self.nome = QLineEdit(grupo.nome if grupo else "")
        forma.addRow("Nome", self.nome)
        self.tipos: dict[str, QCheckBox] = {}
        caixa = QFrame()
        col = QVBoxLayout(caixa)
        col.setContentsMargins(0, 0, 0, 0)
        for t in TIPOS_ORGANIZADOR:
            c = QCheckBox(ROTULO_TIPO[t])
            c.setChecked(bool(grupo and t in grupo.tipos))
            col.addWidget(c)
            self.tipos[t] = c
        forma.addRow("Tipos", caixa)
        self.pavimentos: dict[str, QCheckBox] = {}
        caixa_p = QFrame()
        col_p = QVBoxLayout(caixa_p)
        col_p.setContentsMargins(0, 0, 0, 0)
        for pid, nome in pavimentos:
            c = QCheckBox(nome)
            c.setChecked(bool(grupo and pid in grupo.pavimentos))
            col_p.addWidget(c)
            self.pavimentos[pid] = c
        forma.addRow("Pavimentos", caixa_p)
        self.texto = QLineEdit(grupo.texto if grupo else "")
        self.texto.setPlaceholderText("ex.: P1, V3 (parte do nome)")
        forma.addRow("Nome contém", self.texto)
        nota = QLabel("Nenhum marcado num campo = todos. A regra pega o que passa em todos os campos.")
        nota.setWordWrap(True)
        forma.addRow(nota)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        forma.addRow(botoes)

    def regra(self) -> dict:
        return {"nome": self.nome.text().strip(), "tipos": [t for t, c in self.tipos.items() if c.isChecked()],
                "pavimentos": [p for p, c in self.pavimentos.items() if c.isChecked()], "texto": self.texto.text()}


class PainelOrganizador(QFrame):
    ID = Qt.ItemDataRole.UserRole

    def __init__(self, janela) -> None:
        super().__init__(janela)
        self.setObjectName("tc_painel_organizador")
        self._ref_janela = weakref.ref(janela)
        col = QVBoxLayout(self)
        col.setContentsMargins(12, 10, 6, 6)
        titulo = QLabel("Organizador")
        titulo.setObjectName("tc_titulo_painel")
        col.addWidget(titulo)
        sub = QLabel("Grupos de objetos, manuais ou por regra, com cor e olho próprios")
        sub.setObjectName("tc_subtitulo_painel")
        sub.setWordWrap(True)
        col.addWidget(sub)
        self.ferramentas = QToolBar()
        self.ferramentas.setObjectName("tc_ferramentas_organizador")
        self.ferramentas.setIconSize(QSize(18, 18))
        self.acoes: dict[str, QAction] = {}
        for chave, nome_icone, rotulo, dica, funcao in (
                ("da_selecao", "grupo_selecao", "Grupo da seleção", "Cria um grupo manual com os objetos selecionados "
                 "na vista", lambda: self.janela.novo_grupo_da_selecao()),
                ("por_regra", "grupo_regra", "Grupo por regra", "Cria um grupo pelo tipo, pelo pavimento e por parte "
                 "do nome; acompanha o modelo (elemento novo que passa na regra entra sozinho)",
                 lambda: self.janela.pedir_grupo_por_regra()),
                ("por_tipo", "grupo_tipos", "Grupos por tipo", "Cria um grupo por tipo de elemento do edifício "
                 "(pilares, vigas, lajes…), cada um com a sua cor", lambda: self.janela.grupos_por_tipo()),
                ("cor", "sel_cor", "Cor do grupo", "Escolhe a cor das peças do grupo escolhido (a cor dada a um "
                 "elemento pela barra da seleção vence a do grupo)",
                 lambda: self._no_escolhido(self.janela.pedir_cor_grupo)),
                ("renomear", "renomear_ifc", "Editar", "Edita a regra ou o nome do grupo escolhido (dois cliques "
                 "também)", lambda: self._no_escolhido(self.janela.pedir_editar_grupo)),
                ("excluir", "apagar", "Excluir", "Exclui o grupo escolhido (as peças ficam; só perdem a cor e o olho "
                 "do grupo)", lambda: self._no_escolhido(self.janela.excluir_grupo))):
            a = self.ferramentas.addAction(icone(nome_icone), rotulo)
            a.setObjectName(f"tc_grupo_{chave}")
            a.setToolTip(f"{rotulo}: {dica}")
            a.triggered.connect(funcao)
            self.acoes[chave] = a
        col.addWidget(self.ferramentas)
        self.lista = ListaComMarca()
        self.lista.setObjectName("tc_lista_grupos")
        self.lista.setFrameShape(QFrame.Shape.NoFrame)
        self.lista.setSpacing(2)
        self.lista.linhaClicada.connect(lambda item: self.janela.selecionar_grupo(item.data(self.ID)))
        self.lista.linhaDuploClicada.connect(lambda item: self.janela.pedir_editar_grupo(item.data(self.ID)))
        self.lista.itemChanged.connect(self._olho)
        self.lista.currentItemChanged.connect(lambda *_: self._atualizar_botoes())
        col.addWidget(self.lista, 1)
        self.vazio = QLabel("Nenhum grupo. Selecione objetos e clique em «Grupo da seleção», crie um grupo por regra "
                            "ou use «Grupos por tipo».")
        self.vazio.setObjectName("tc_subtitulo_painel")
        self.vazio.setWordWrap(True)
        col.addWidget(self.vazio)
        self.montar()

    @property
    def janela(self):
        return self._ref_janela()

    def escolhido(self) -> str | None:
        item = self.lista.currentItem()
        return item.data(self.ID) if item is not None else None

    def _no_escolhido(self, funcao) -> None:
        if self.escolhido():
            funcao(self.escolhido())

    def _olho(self, item: QListWidgetItem) -> None:
        self.janela.mostrar_grupo(item.data(self.ID), item.checkState() == Qt.CheckState.Checked)

    def _atualizar_botoes(self) -> None:
        tem = self.escolhido() is not None
        for chave in ("cor", "renomear", "excluir"):
            self.acoes[chave].setEnabled(tem)

    def montar(self, escolher: str | None = None) -> None:
        escolher = escolher or self.escolhido()
        janela = self.janela
        self.lista.blockSignals(True)
        self.lista.clear()
        for g in janela.grupos_3d:
            n = len(janela.membros_grupo(g.id))
            tipo = "por regra" if g.por_regra else "manual"
            item = QListWidgetItem(amostra(g.cor), f"{g.nome}\n{n} {'peça' if n == 1 else 'peças'} · {tipo}")
            item.setData(self.ID, g.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if g.visivel else Qt.CheckState.Unchecked)
            item.setToolTip(f"{g.nome}\nClique: seleciona as peças. Dois cliques: editar. Caixa: mostrar ou esconder")
            self.lista.addItem(item)
            if g.id == escolher:
                self.lista.setCurrentItem(item)
        self.lista.blockSignals(False)
        self.vazio.setVisible(not janela.grupos_3d)
        self._atualizar_botoes()
