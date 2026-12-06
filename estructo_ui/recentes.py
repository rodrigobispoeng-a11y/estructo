"""Edifícios recentes na tela inicial (pedido do Eng. Rodrigo, 07/11/2026), como o Início do Revit.

Sem projeto aberto, a aba Início mostra uma miniatura por edifício dos projetos abertos ou salvos
recentemente. Duplo clique abre o projeto e seleciona o edifício na árvore.

Miniatura (pedido do Eng. Rodrigo, 05/12/2026, thread «LAYOUT E INTERFACE»: «mostre as miniaturas do edifício em 3D»):
a vista 3D isométrica do próprio edifício, a mesma dos «Itens da pasta» (`principal/miniaturas_modelo`), lida da pasta
de miniaturas do arquivo do projeto. Edifício que ainda não tem a vista 3D guardada (projeto não aberto desde então)
fica com o esquema de andares até a próxima abertura ou o próximo Salvar.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget,
)

from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

CHAVE = "inicio/edificios_recentes"
MAXIMO = 24
TAMANHO = 120                 # esquema de andares (sem a vista 3D guardada): quadrado, centrado no quadro
LARGURA, ALTURA = 160, 120    # quadro da miniatura, 4:3 como a vista 3D guardada (288 × 216 px)


@dataclass(frozen=True)
class Recente:
    caminho: str
    edificio_id: str
    edificio: str
    obra: str
    andares: int
    data: str          # ISO, para ordenar

    @property
    def data_texto(self) -> str:
        try:
            return datetime.fromisoformat(self.data).strftime("%d/%m/%Y, %H:%M")
        except ValueError:
            return self.data


def ler(configuracoes) -> list[Recente]:
    try:
        bruto = json.loads(configuracoes.value(CHAVE, "[]") or "[]")
        return [Recente(**r) for r in bruto if isinstance(r, dict)]
    except (TypeError, ValueError):
        return []


def registrar(configuracoes, projeto, caminho: str, agora: datetime | None = None) -> list[Recente]:
    """Põe os edifícios do projeto no topo da lista (sem repetir caminho + edifício)."""
    if not caminho or projeto is None:
        return ler(configuracoes)
    data = (agora or datetime.now()).isoformat(timespec="minutes")
    novos = [Recente(str(caminho), e.id, e.nome, projeto.obra.nome, len(e.instancias()), data)
             for e in projeto.edificios]
    chaves = {(r.caminho, r.edificio_id) for r in novos}
    lista = (novos + [r for r in ler(configuracoes) if (r.caminho, r.edificio_id) not in chaves])[:MAXIMO]
    configuracoes.setValue(CHAVE, json.dumps([asdict(r) for r in lista], ensure_ascii=False))
    return lista


def remover(configuracoes, caminho: str) -> None:
    lista = [r for r in ler(configuracoes) if r.caminho != caminho]
    configuracoes.setValue(CHAVE, json.dumps([asdict(r) for r in lista], ensure_ascii=False))


def imagem_3d_guardada(caminho: str, edificio_id: str) -> QImage | None:
    """A vista 3D do edifício guardada na pasta de miniaturas do projeto; None se ainda não há."""
    from estructo_ui.principal.miniaturas_modelo import MiniaturasModelo, _nome_arquivo, chave_edificio
    pasta = MiniaturasModelo.pasta_do_projeto(caminho)
    arq = pasta / _nome_arquivo(chave_edificio(edificio_id)) if pasta is not None else None
    if arq is None or not arq.is_file():
        return None
    img = QImage(str(arq))
    return None if img.isNull() else img


def icone(recente: Recente) -> QPixmap:
    """Quadro 160 × 120 (2× para alta densidade): a vista 3D do edifício ou, sem ela, o esquema de andares."""
    from estructo_ui.navegador import miniatura
    k = 2
    quadro = QPixmap(LARGURA * k, ALTURA * k)
    quadro.setDevicePixelRatio(k)
    quadro.fill(QColor(CORES.fundo_vista))
    p = QPainter(quadro)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    img = imagem_3d_guardada(recente.caminho, recente.edificio_id)
    if img is not None:
        img = img.scaled(LARGURA * k, ALTURA * k, Qt.AspectRatioMode.KeepAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
        p.drawImage(QRectF((LARGURA - img.width() / k) / 2, (ALTURA - img.height() / k) / 2,
                           img.width() / k, img.height() / k), img)
    else:
        esquema = miniatura("edificio", TAMANHO, andares=recente.andares)
        p.drawPixmap(int((LARGURA - TAMANHO) / 2), int((ALTURA - TAMANHO) / 2), esquema)
    p.setPen(QPen(QColor(CORES.borda), 1))
    p.drawRect(QRectF(0.5, 0.5, LARGURA - 1, ALTURA - 1))
    p.end()
    return quadro


class PaginaRecentes(QWidget):
    """Grade de miniaturas: classificar por data ou nome, buscar, Novo e Abrir."""
    recenteAberto = Signal(object)    # Recente
    novoProjeto = Signal()
    abrirProjeto = Signal()

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("paginaRecentes")
        self.recentes: list[Recente] = []
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(24, 18, 24, 18)
        titulo = QLabel("Recentes")
        titulo.setObjectName("tituloRecentes")
        titulo.setStyleSheet("font-size: 18pt;")
        coluna.addWidget(titulo)
        barra = QHBoxLayout()
        self.botao_novo = QPushButton("Novo projeto…")
        self.botao_abrir = QPushButton("Abrir projeto…")
        self.botao_novo.clicked.connect(self.novoProjeto)
        self.botao_abrir.clicked.connect(self.abrirProjeto)
        barra.addWidget(self.botao_novo)
        barra.addWidget(self.botao_abrir)
        barra.addSpacing(16)
        barra.addWidget(QLabel("Classificar por"))
        self.ordem = QComboBox()
        self.ordem.addItems(["Data de modificação", "Nome do edifício", "Obra"])
        barra.addWidget(self.ordem)
        barra.addStretch(1)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText("Procurar edifícios recentes")
        self.busca.setMinimumWidth(240)               # a dica inteira cabe (IU.6)
        self.busca.setMaximumWidth(320)
        barra.addWidget(self.busca)
        coluna.addLayout(barra)
        # IU.6 (28/11/2026): o aviso de lista vazia fica logo abaixo dos botões, não no rodapé da página
        self.vazio = QLabel("Nenhum edifício recente. Crie um projeto (Ctrl+N) ou abra um (Ctrl+O); os edifícios "
                            "aparecem aqui da próxima vez.")
        self.vazio.setObjectName("avisoSemRecentes")
        pintar(self.vazio, lambda: f"color:{CORES.texto_secundario}; padding-top: 12px;")
        coluna.addWidget(self.vazio)
        self.grade = QListWidget()
        self.grade.setObjectName("gradeRecentes")
        self.grade.setViewMode(QListWidget.ViewMode.IconMode)
        self.grade.setIconSize(QSize(LARGURA, ALTURA))
        self.grade.setGridSize(QSize(LARGURA + 30, ALTURA + 78))
        self.grade.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.grade.setMovement(QListWidget.Movement.Static)
        self.grade.setWordWrap(True)
        self.grade.setSpacing(8)
        pintar(self.grade, lambda: f"QListWidget#gradeRecentes {{ background:{CORES.fundo_vista}; border:none; }}")
        self.grade.itemDoubleClicked.connect(lambda item: self.recenteAberto.emit(item.data(Qt.ItemDataRole.UserRole)))
        coluna.addWidget(self.grade, 1)
        self.ordem.currentIndexChanged.connect(lambda *_: self._preencher())
        self.busca.textChanged.connect(lambda *_: self._preencher())

    def mostrar(self, recentes: list[Recente]) -> None:
        self.recentes = list(recentes)
        self._preencher()

    def visiveis(self) -> list[Recente]:
        filtro = self.busca.text().strip().casefold()
        lista = [r for r in self.recentes if not filtro or filtro in f"{r.edificio} {r.obra}".casefold()]
        if self.ordem.currentIndex() == 1:
            lista.sort(key=lambda r: r.edificio.casefold())
        elif self.ordem.currentIndex() == 2:
            lista.sort(key=lambda r: (r.obra.casefold(), r.edificio.casefold()))
        else:
            lista.sort(key=lambda r: r.data, reverse=True)
        return lista

    def _preencher(self) -> None:
        self.grade.clear()
        for r in self.visiveis():
            texto = f"{r.edificio}\n{r.obra or Path(r.caminho).stem}\n{r.data_texto}"
            item = QListWidgetItem(QIcon(icone(r)), texto)
            item.setData(Qt.ItemDataRole.UserRole, r)
            item.setToolTip(f"{r.caminho}\n{r.andares} pavimento(s)\nDuplo clique abre o edifício")
            item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            self.grade.addItem(item)
        self.vazio.setVisible(not self.recentes)
