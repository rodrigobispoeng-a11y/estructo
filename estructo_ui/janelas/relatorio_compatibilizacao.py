"""Relatório de compatibilização na tela (thread «Visualizador 3D», pedidos do Eng. Rodrigo de 27/11/2026): uma janela no
modelo da Lista de emissão, mas, no lugar das folhas, as disciplinas do projeto, em cartões (EST × ARQ, EST × HID,
EST × SAN e EST × ELE sempre; as outras quando têm anotação). Clicar no cartão abre a disciplina: os itens dela, também
em cartões com a captura em miniatura, e, do item escolhido, a vista capturada, a ficha e os comentários.

Navega entre disciplinas (anterior/próxima), entre itens (anterior/próximo, na ordem do PDF: abertos primeiro) e entre os
comentários. Troca o status, acrescenta comentário, abre o item na vista 3D (câmera e marcações de quando foi feito) e
gera o PDF. Trabalha sobre uma cópia; OK grava numa alteração só (SubstituirAnotacoes), como a lista de emissão.
"""
from __future__ import annotations

import copy
import datetime
import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton,
    QScrollArea,
    QSplitter, QStackedWidget, QVBoxLayout, QWidget,
)

from estructo.desenho.relatorio_compatibilizacao import comentarios, navegacao
from estructo.modelo import Edificio, Projeto
from estructo.modelo.anotacoes import (DESCRICAO, DESCRICAO_DISCIPLINA, DISCIPLINAS, DISCIPLINAS_PRINCIPAIS,
                                       STATUS_ABERTOS, STATUS_ANOTACAO, Anotacao, Comentario, apagar_comentario,
                                       comentarios_do_item, contagem_por_status, da_area, resolver_comentario)
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

TODOS_STATUS = "Todos os status"
ABERTOS = "Abertos (pendente, em análise)"
_TOKEN_STATUS = {"Pendente": "vermelho", "Em análise": "ambar", "Resolvida": "verde_ok", "Cancelada": "texto_desabilitado"}


def cor_status(status: str) -> str:
    """Cor do status no tema atual (IU.9: lida na hora, não gravada ao importar)."""
    return getattr(CORES, _TOKEN_STATUS.get(status, "texto"))
MINIATURA = (168, 96)          # px, captura no cartão do item
VISTA = (560, 320)             # px, captura no painel do item
LARGURA_MARCA = 64             # px, coluna «resolvido» de cada comentário
LARGURA_BOTAO_COMENTARIO = 92  # px, Resolver/Reabrir e Apagar com a mesma largura: ícones alinhados


def disciplinas_da_tela(anotacoes: list[Anotacao]) -> list[str]:
    """Os cartões da janela: as principais sempre, as outras só com anotação, na ordem de DISCIPLINAS."""
    return [d for d in DISCIPLINAS if d in DISCIPLINAS_PRINCIPAIS or da_area(anotacoes, d)]


def itens_da_disciplina(anotacoes: list[Anotacao], disciplina: str) -> list[Anotacao]:
    """Na ordem do PDF: abertos (pendente, em análise) antes, cada grupo na ordem de criação."""
    lista = da_area(anotacoes, disciplina)
    return [a for a in lista if a.status in STATUS_ABERTOS] + [a for a in lista if a.status not in STATUS_ABERTOS]


def _estilo_cartao(nome: str, escolhido: bool = False) -> str:
    borda = CORES.petroleo if escolhido else CORES.borda
    return (f"QFrame#{nome} {{ background:{CORES.fundo_vista}; border:{2 if escolhido else 1}px solid {borda};"
            f" border-radius:8px; }} QFrame#{nome}:hover {{ border-color:{CORES.petroleo}; "
            f"background:{CORES.hover_botao}; }} QFrame#{nome} QLabel {{ background:transparent; border:none; }}")


class _Clicavel(QFrame):
    clicado = Signal()

    def __init__(self, nome: str) -> None:
        super().__init__()
        self.setObjectName(nome)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, evento) -> None:      # noqa: N802 (Qt)
        if evento.button() == Qt.MouseButton.LeftButton:
            self.clicado.emit()
        super().mouseReleaseEvent(evento)


class CartaoDisciplina(_Clicavel):
    """Cartão da disciplina: sigla, nome, total de itens e a contagem por status."""

    def __init__(self, disciplina: str, anotacoes: list[Anotacao]) -> None:
        super().__init__("cartaoDisciplina")
        self.disciplina = disciplina
        self.setStyleSheet(_estilo_cartao("cartaoDisciplina"))
        self.setMinimumSize(230, 150)
        lista = da_area(anotacoes, disciplina)
        contagem = contagem_por_status(lista)
        self.abertos = sum(contagem[s] for s in STATUS_ABERTOS)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        sigla = QLabel(disciplina)
        pintar(sigla, lambda: f"font-size:15pt; font-weight:700; color:{CORES.texto};")
        nome = QLabel(DESCRICAO_DISCIPLINA[disciplina].capitalize())
        pintar(nome, lambda: f"color:{CORES.texto_secundario};")
        total = QLabel(f"{len(lista)} item(ns)" if lista else "Nenhum item")
        total.setObjectName("totalDisciplina")
        pintar(total, lambda: f"font-size:12pt; font-weight:600; color:{CORES.petroleo if lista else CORES.texto_desabilitado};")
        linha = QGridLayout()                 # 2 × 2: pendente, em análise / resolvida, cancelada
        linha.setHorizontalSpacing(12)
        for k, s in enumerate(STATUS_ANOTACAO):
            r = QLabel(f"● {contagem[s]} {s.lower()}")
            pintar(r, lambda s=s: f"color:{cor_status(s) if contagem[s] else CORES.texto_desabilitado}; font-size:9pt;")
            linha.addWidget(r, k // 2, k % 2)
        linha.setColumnStretch(2, 1)
        lay.addWidget(sigla)
        lay.addWidget(nome)
        lay.addStretch(1)
        lay.addWidget(total)
        lay.addLayout(linha)
        self.setToolTip(f"Abrir as anotações e vistas de {disciplina} ({DESCRICAO_DISCIPLINA[disciplina]})")


def _pixmap(caminho: str, tamanho: tuple[int, int]) -> QPixmap | None:
    if not caminho or not os.path.isfile(caminho):
        return None
    p = QPixmap(caminho)
    if p.isNull():
        return None
    return p.scaled(*tamanho, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)


class CartaoItem(_Clicavel):
    """Cartão do item: captura em miniatura, número, título, status e quantos comentários tem."""

    def __init__(self, anotacao: Anotacao, numero: str, caminho_captura: str, escolhido: bool = False) -> None:
        super().__init__("cartaoItem")
        self.anotacao = anotacao
        self.setStyleSheet(_estilo_cartao("cartaoItem", escolhido))
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        mini = QLabel()
        mini.setObjectName("miniaturaItem")
        mini.setFixedSize(*MINIATURA)
        mini.setAlignment(Qt.AlignmentFlag.AlignCenter)
        p = _pixmap(caminho_captura, MINIATURA)
        if p is not None:
            mini.setPixmap(p)
        else:
            mini.setText("sem captura")
            pintar(mini, lambda: f"color:{CORES.texto_desabilitado}; background:{CORES.fundo_campo_somente_leitura};")
        texto = QVBoxLayout()
        titulo = QLabel(f"{numero}  {anotacao.titulo}")
        titulo.setWordWrap(True)
        pintar(titulo, lambda: f"font-weight:600; color:{CORES.texto};")
        status = QLabel(f"● {anotacao.status}")
        pintar(status, lambda: f"color:{cor_status(anotacao.status)};")
        n = len(comentarios(anotacao))
        anexos = len(getattr(anotacao, "anexos", []))
        info = QLabel(" · ".join(x for x in (anotacao.categoria, anotacao.elemento, f"{n} comentário(s)",
                                             f"{anexos} anexo(s)" if anexos else "") if x))
        pintar(info, lambda: f"color:{CORES.texto_secundario}; font-size:8pt;")
        texto.addWidget(titulo)
        texto.addWidget(status)
        texto.addWidget(info)
        texto.addStretch(1)
        lay.addWidget(mini)
        lay.addLayout(texto, 1)


class JanelaRelatorioCompatibilizacao(QDialog):
    def __init__(self, projeto: Projeto, edificio: Edificio, pasta_base: str | None = None,
                 pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaRelatorioCompatibilizacao")
        self.setWindowTitle(f"Relatório de compatibilização — {edificio.nome}")
        self.resize(1180, 720)
        self.projeto, self.edificio, self.pasta_base = projeto, edificio, pasta_base
        self.anotacoes: list[Anotacao] = copy.deepcopy(edificio.anotacoes)
        self._original = copy.deepcopy(edificio.anotacoes)
        autores = getattr(getattr(projeto, "obra", None), "autores", None) or []
        self.autor = autores[0] if autores else ""
        self.hoje = datetime.date.today().strftime("%d/%m/%Y")
        self.disciplina: str | None = None          # None = tela dos cartões das disciplinas
        self.item: Anotacao | None = None
        self.anotacao_para_abrir: str | None = None  # «Abrir na vista 3D»: a janela principal abre ao fechar
        self.pedir_pdf = False                       # «Gerar PDF»: a janela principal grava ao fechar
        self.pdf_disciplina: str | None = None       # None = todas as disciplinas
        self.pedir_3d = False                        # «Abrir 3D da compatibilização»: a principal abre ao fechar

        coluna = QVBoxLayout(self)
        self.paginas = QStackedWidget()
        self.paginas.addWidget(self._pagina_disciplinas())
        self.paginas.addWidget(self._pagina_disciplina())
        coluna.addWidget(self.paginas, 1)
        self.resumo = QLabel()
        self.resumo.setObjectName("resumoCompatibilizacao")
        self.resumo.setWordWrap(True)
        pintar(self.resumo, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.resumo)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self.mostrar_disciplinas()

    # --- montagem ------------------------------------------------------------------------------------------------
    def _pagina_disciplinas(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        topo = QHBoxLayout()
        titulo = QLabel("Disciplinas")
        pintar(titulo, lambda: f"font-size:14pt; font-weight:700; color:{CORES.texto};")
        self.botao_pdf = QPushButton("Gerar PDF")
        self.botao_pdf.setObjectName("gerarPdfCompatibilizacao")
        self.botao_pdf.setToolTip("Grava o relatório em PDF ao lado do projeto, com o que foi alterado aqui, e abre: "
                                  "todas as disciplinas ou uma só (pedido de 27/11/2026)")
        self.botao_pdf.setMenu(self._menu_pdf(self.botao_pdf))
        # pedido de 27/11/2026: o 3D da estrutura com os IFC das disciplinas, cada um com o seu estilo, mesma origem
        self.botao_3d_compat = QPushButton("Abrir 3D da compatibilização")
        self.botao_3d_compat.setObjectName("abrir3dCompatibilizacao")
        self.botao_3d_compat.setToolTip("Fecha o relatório (guardando o que mudou) e abre a vista 3D da estrutura, onde se carregam os IFC das outras disciplinas "
                                        "(arquitetura, hidráulica, sanitário, elétrica), cada um com o seu estilo")
        self.botao_3d_compat.clicked.connect(self.abrir_3d_da_compatibilizacao)
        topo.addWidget(titulo)
        topo.addStretch(1)
        topo.addWidget(self.botao_3d_compat)
        topo.addWidget(self.botao_pdf)
        lay.addLayout(topo)
        self.grade = QGridLayout()
        self.grade.setSpacing(12)
        lay.addLayout(self.grade)
        lay.addStretch(1)
        return w

    def _pagina_disciplina(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        topo = QHBoxLayout()
        self.botao_voltar = QPushButton("‹ Disciplinas")
        self.botao_voltar.setObjectName("voltarDisciplinas")
        self.botao_voltar.setToolTip("Volta aos cartões das disciplinas")
        self.botao_disc_anterior = QPushButton("< Disciplina anterior")
        self.botao_disc_anterior.setObjectName("disciplinaAnterior")
        self.botao_disc_proxima = QPushButton("Próxima disciplina >")
        self.botao_disc_proxima.setObjectName("proximaDisciplina")
        self.titulo_disciplina = QLabel()
        self.titulo_disciplina.setObjectName("tituloDisciplina")
        pintar(self.titulo_disciplina, lambda: f"font-size:14pt; font-weight:700; color:{CORES.texto};")
        self.botao_pdf_disc = QPushButton("Gerar PDF")
        self.botao_pdf_disc.setObjectName("gerarPdfDisciplina")
        self.botao_pdf_disc.setToolTip("PDF desta disciplina ou de todas")
        self.botao_pdf_disc.setMenu(self._menu_pdf(self.botao_pdf_disc))
        self.filtro = QComboBox()
        self.filtro.setObjectName("filtroStatusCompatibilizacao")
        self.filtro.addItems((TODOS_STATUS, ABERTOS, *STATUS_ANOTACAO))
        topo.addWidget(self.botao_voltar)
        topo.addWidget(self.titulo_disciplina, 1)
        topo.addWidget(QLabel("Status"))
        topo.addWidget(self.filtro)
        topo.addWidget(self.botao_disc_anterior)
        topo.addWidget(self.botao_disc_proxima)
        topo.addWidget(self.botao_pdf_disc)
        lay.addLayout(topo)

        divisor = QSplitter(Qt.Orientation.Horizontal)
        self.rolagem_itens = QScrollArea()
        self.rolagem_itens.setWidgetResizable(True)
        self.rolagem_itens.setMinimumWidth(420)
        self.lista_itens = QWidget()
        self.col_itens = QVBoxLayout(self.lista_itens)
        self.col_itens.setSpacing(8)
        self.rolagem_itens.setWidget(self.lista_itens)
        divisor.addWidget(self.rolagem_itens)

        painel = QWidget()
        pl = QVBoxLayout(painel)
        nav = QHBoxLayout()
        self.botao_item_anterior = QPushButton("< Item anterior")
        self.botao_item_anterior.setObjectName("itemAnterior")
        self.botao_item_proximo = QPushButton("Próximo item >")
        self.botao_item_proximo.setObjectName("proximoItem")
        self.titulo_item = QLabel()
        self.titulo_item.setObjectName("tituloItem")
        self.titulo_item.setWordWrap(True)
        pintar(self.titulo_item, lambda: f"font-size:12pt; font-weight:700; color:{CORES.texto};")
        nav.addWidget(self.botao_item_anterior)
        nav.addWidget(self.titulo_item, 1)
        nav.addWidget(self.botao_item_proximo)
        pl.addLayout(nav)
        self.vista = QLabel()
        self.vista.setObjectName("vistaItem")
        self.vista.setMinimumSize(*VISTA)
        self.vista.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pintar(self.vista, lambda: f"background:{CORES.fundo_campo_somente_leitura}; border:1px solid {CORES.borda};")
        pl.addWidget(self.vista, 3)
        self.ficha = QLabel()
        self.ficha.setObjectName("fichaItem")
        self.ficha.setWordWrap(True)
        pintar(self.ficha, lambda: f"color:{CORES.texto_secundario};")
        pl.addWidget(self.ficha)
        acoes = QHBoxLayout()
        self.novo_status = QComboBox()
        self.novo_status.setObjectName("novoStatusCompatibilizacao")
        self.novo_status.addItems(STATUS_ANOTACAO)
        self.botao_status = QPushButton("Trocar status")
        self.botao_status.setObjectName("trocarStatusCompatibilizacao")
        self.botao_3d = QPushButton("Abrir na vista 3D")
        self.botao_3d.setObjectName("abrirItemNa3D")
        self.botao_3d.setToolTip("Fecha o relatório (guardando o que mudou) e abre a vista 3D na câmera do item, com "
                                 "as marcações")
        acoes.addWidget(self.novo_status)
        acoes.addWidget(self.botao_status)
        acoes.addStretch(1)
        acoes.addWidget(self.botao_3d)
        pl.addLayout(acoes)
        # anexos do item (28/11/2026): dois cliques abrem o arquivo; «Anexar arquivo…» copia para junto do projeto
        linha_anexos = QHBoxLayout()
        rotulo_anexos = QLabel("Anexos")
        pintar(rotulo_anexos, lambda: f"font-weight:600; color:{CORES.texto};")
        self.botao_anexar = QPushButton("Anexar arquivo…")
        self.botao_anexar.setObjectName("anexarItem")
        self.botao_anexar.setToolTip("Copia um arquivo (PDF, imagem, DWG…) para a pasta dos anexos ao lado do projeto e "
                                     "o liga a este item")
        self.botao_abrir_anexo = QPushButton("Abrir")
        self.botao_abrir_anexo.setObjectName("abrirAnexo")
        self.botao_abrir_anexo.setToolTip("Abre o anexo escolhido no programa padrão do Windows (dois cliques também)")
        self.botao_remover_anexo = QPushButton("Remover")
        self.botao_remover_anexo.setObjectName("removerAnexo")
        self.botao_remover_anexo.setToolTip("Tira o anexo escolhido do item (a cópia do arquivo fica na pasta)")
        linha_anexos.addWidget(rotulo_anexos, 1)
        for b in (self.botao_anexar, self.botao_abrir_anexo, self.botao_remover_anexo):
            linha_anexos.addWidget(b)
        pl.addLayout(linha_anexos)
        self.lista_anexos = QListWidget()
        self.lista_anexos.setObjectName("anexosItem")
        self.lista_anexos.setMaximumHeight(90)
        pl.addWidget(self.lista_anexos)
        rotulo = QLabel("Comentários")
        pintar(rotulo, lambda: f"font-weight:600; color:{CORES.texto};")
        pl.addWidget(rotulo)
        self.lista_comentarios = QListWidget()
        self.lista_comentarios.setObjectName("comentariosItem")
        self.lista_comentarios.setWordWrap(True)
        pl.addWidget(self.lista_comentarios, 2)
        novo = QHBoxLayout()
        self.campo_comentario = QLineEdit()
        self.campo_comentario.setObjectName("novoComentario")
        self.campo_comentario.setPlaceholderText("Escreva um comentário e tecle Enter")
        self.botao_comentar = QPushButton("Comentar")
        self.botao_comentar.setObjectName("comentarItem")
        novo.addWidget(self.campo_comentario, 1)
        novo.addWidget(self.botao_comentar)
        pl.addLayout(novo)
        divisor.addWidget(painel)
        divisor.setSizes([440, 700])
        lay.addWidget(divisor, 1)

        self.botao_voltar.clicked.connect(self.mostrar_disciplinas)
        self.botao_disc_anterior.clicked.connect(lambda: self.passar_disciplina(-1))
        self.botao_disc_proxima.clicked.connect(lambda: self.passar_disciplina(+1))
        self.botao_item_anterior.clicked.connect(lambda: self.passar_item(-1))
        self.botao_item_proximo.clicked.connect(lambda: self.passar_item(+1))
        self.filtro.currentIndexChanged.connect(lambda *_: self._listar_itens())
        self.botao_status.clicked.connect(lambda: self.trocar_status(self.novo_status.currentText()))
        self.botao_comentar.clicked.connect(lambda: self.comentar(self.campo_comentario.text()))
        self.campo_comentario.returnPressed.connect(lambda: self.comentar(self.campo_comentario.text()))
        self.botao_3d.clicked.connect(self.abrir_na_vista_3d)
        self.botao_anexar.clicked.connect(lambda: self.anexar())
        self.botao_abrir_anexo.clicked.connect(lambda: self.abrir_anexo(self._anexo_escolhido()))
        self.botao_remover_anexo.clicked.connect(lambda: self.remover_anexo(self._anexo_escolhido()))
        self.lista_anexos.itemDoubleClicked.connect(lambda item: self.abrir_anexo(item.data(Qt.ItemDataRole.UserRole)))
        self.lista_anexos.currentItemChanged.connect(lambda *_: self._botoes_anexo())
        return w

    # --- dados ---------------------------------------------------------------------------------------------------
    def disciplinas(self) -> list[str]:
        return disciplinas_da_tela(self.anotacoes)

    def itens(self) -> list[Anotacao]:
        """Os itens da disciplina aberta que passam no filtro, na ordem do PDF."""
        if self.disciplina is None:
            return []
        filtro = self.filtro.currentText()
        return [a for a in itens_da_disciplina(self.anotacoes, self.disciplina)
                if filtro == TODOS_STATUS or (filtro == ABERTOS and a.status in STATUS_ABERTOS) or a.status == filtro]

    def numeros(self) -> dict[str, str]:
        """Número de cada item como no PDF (k.j: seção da disciplina, posição do item)."""
        grupos = [(d, itens_da_disciplina(self.anotacoes, d)) for d in DISCIPLINAS if da_area(self.anotacoes, d)]
        return {item["anotacao"].id: item["numero"] for item in navegacao(grupos)}

    def caminho_captura(self, a: Anotacao) -> str:
        if not a.captura:
            return ""
        return a.captura if os.path.isabs(a.captura) or not self.pasta_base else os.path.join(self.pasta_base,
                                                                                               a.captura)

    def alterado(self) -> bool:
        return self.anotacoes != self._original

    # --- navegação -----------------------------------------------------------------------------------------------
    def mostrar_disciplinas(self) -> None:
        self.disciplina, self.item = None, None
        while self.grade.count():
            w = self.grade.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        self.cartoes_disciplina: list[CartaoDisciplina] = []
        for k, d in enumerate(self.disciplinas()):
            cartao = CartaoDisciplina(d, self.anotacoes)
            cartao.clicado.connect(lambda d=d: self.abrir_disciplina(d))
            self.grade.addWidget(cartao, k // 4, k % 4)
            self.cartoes_disciplina.append(cartao)
        self.paginas.setCurrentIndex(0)
        self._resumo()

    def abrir_disciplina(self, disciplina: str) -> None:
        self.disciplina = disciplina
        self.titulo_disciplina.setText(f"{disciplina} ({DESCRICAO_DISCIPLINA[disciplina]})")
        lista = self.disciplinas()
        k = lista.index(disciplina)
        self.botao_disc_anterior.setEnabled(k > 0)
        self.botao_disc_proxima.setEnabled(k + 1 < len(lista))
        self.item = None
        self.paginas.setCurrentIndex(1)
        self._listar_itens()

    def passar_disciplina(self, passo: int) -> None:
        lista = self.disciplinas()
        if self.disciplina in lista:
            k = lista.index(self.disciplina) + passo
            if 0 <= k < len(lista):
                self.abrir_disciplina(lista[k])

    def escolher_item(self, a: Anotacao | None) -> None:
        self.item = a
        self._listar_itens()

    def passar_item(self, passo: int) -> None:
        itens = self.itens()
        if self.item in itens:
            k = itens.index(self.item) + passo
            if 0 <= k < len(itens):
                self.escolher_item(itens[k])

    # --- ações ---------------------------------------------------------------------------------------------------
    def trocar_status(self, status: str) -> None:
        if self.item is not None and status in STATUS_ANOTACAO:
            self.item.status = status
            self._listar_itens()

    def resolver(self, chave: str, resolvido: bool = True) -> None:
        """Comentário resolvido (fica riscado, e «resolvido» no PDF) ou reaberto (pedido de 27/11/2026)."""
        if self.item is not None and resolver_comentario(self.item, chave, resolvido):
            self._listar_itens()

    def apagar(self, chave: str) -> None:
        if self.item is not None and apagar_comentario(self.item, chave):
            self._listar_itens()

    def _listar_comentarios(self, a: Anotacao) -> None:
        """Uma linha por comentário, com Resolver (ou Reabrir) e Apagar."""
        from PySide6.QtWidgets import QListWidgetItem, QToolButton

        from estructo_ui.tema.qt import icone
        self.linhas_comentario: dict[str, QWidget] = {}
        for c, (chave, texto, resolvido, quem) in enumerate(comentarios_do_item(a), start=1):
            rotulo = f"{c}. {texto}" + (f" ({quem})" if quem else "")
            item = QListWidgetItem()          # o texto vai no rótulo da linha (o do item ficaria pintado por baixo)
            item.setData(Qt.ItemDataRole.UserRole, rotulo + (" — resolvido" if resolvido else ""))
            linha = QWidget()
            linha.setObjectName("linhaComentario")
            lay = QHBoxLayout(linha)
            lay.setContentsMargins(4, 2, 4, 2)
            t = QLabel(rotulo)
            t.setWordWrap(True)
            t.setTextFormat(Qt.TextFormat.PlainText)
            fonte = t.font()
            fonte.setStrikeOut(resolvido)
            t.setFont(fonte)
            pintar(t, lambda resolvido=resolvido: f"color:{CORES.texto_desabilitado if resolvido else CORES.texto};")
            lay.addWidget(t, 1)
            # colunas de largura fixa (pedido de 27/11/2026: ícones alinhados em todas as linhas)
            marca = QLabel("resolvido" if resolvido else "")
            marca.setObjectName("marcaResolvido")
            marca.setFixedWidth(LARGURA_MARCA)
            marca.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            pintar(marca, lambda: f"color:{CORES.verde_ok}; font-size:8pt;")
            lay.addWidget(marca)
            b_res = QToolButton()
            b_res.setObjectName("resolverComentario")
            b_res.setIcon(icone("resolver_comentario"))
            b_res.setText("Reabrir" if resolvido else "Resolver")
            b_res.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            b_res.setAutoRaise(True)
            b_res.setToolTip("Reabre o comentário" if resolvido else "Marca o comentário como resolvido (fica riscado)")
            b_res.clicked.connect(lambda _c=False, k=chave, r=resolvido: self.resolver(k, not r))
            b_apa = QToolButton()
            b_apa.setObjectName("apagarComentario")
            b_apa.setIcon(icone("apagar"))
            b_apa.setText("Apagar")
            b_apa.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            b_apa.setAutoRaise(True)
            b_apa.setToolTip("Apaga o comentário (texto marcado: sai das marcações; a captura gravada não muda)"
                             if chave != DESCRICAO else "Apaga a descrição do item")
            b_apa.clicked.connect(lambda _c=False, k=chave: self.apagar(k))
            for b in (b_res, b_apa):
                b.setFixedWidth(LARGURA_BOTAO_COMENTARIO)
                b.setStyleSheet("text-align:left; padding-left:4px;")
                lay.addWidget(b)
            item.setSizeHint(linha.sizeHint())
            self.lista_comentarios.addItem(item)
            self.lista_comentarios.setItemWidget(item, linha)
            self.linhas_comentario[chave] = linha

    # --- anexos (28/11/2026) --------------------------------------------------------------------------------------
    pasta_anexos = None                 # a janela principal dá a pasta ao lado do projeto

    def caminho_anexo(self, x) -> str:
        return x.caminho if os.path.isabs(x.caminho) or not self.pasta_base else os.path.join(self.pasta_base,
                                                                                              x.caminho)

    def _anexo_escolhido(self) -> str | None:
        item = self.lista_anexos.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def _botoes_anexo(self) -> None:
        tem = self._anexo_escolhido() is not None
        self.botao_abrir_anexo.setEnabled(tem)
        self.botao_remover_anexo.setEnabled(tem)

    def _listar_anexos(self, a: Anotacao | None) -> None:
        self.lista_anexos.clear()
        for x in (a.anexos if a is not None else []):
            quem = " · ".join(v for v in (x.autor, x.data) if v)
            item = QListWidgetItem(f"{x.nome}" + (f"  ({quem})" if quem else ""))
            item.setData(Qt.ItemDataRole.UserRole, x.id)
            existe = os.path.exists(self.caminho_anexo(x))
            item.setToolTip(self.caminho_anexo(x) if existe else f"Arquivo não encontrado: {x.caminho}")
            if not existe:
                item.setForeground(QColor(CORES.texto_secundario))
            self.lista_anexos.addItem(item)
        self.botao_anexar.setEnabled(a is not None)
        self._botoes_anexo()

    def pedir_arquivos_anexo(self) -> list[str]:
        """Arquivos escolhidos (os testes trocam por uma função)."""
        from PySide6.QtWidgets import QFileDialog
        caminhos, _f = QFileDialog.getOpenFileNames(self, "Anexar arquivo ao item", self.pasta_base or "",
                                                    "Todos os arquivos (*)")
        return caminhos

    def anexar(self, caminhos: list[str] | None = None) -> list:
        """Copia os arquivos para a pasta dos anexos e os liga ao item escolhido. Devolve os anexos novos."""
        import datetime
        import tempfile

        from estructo.modelo.anotacoes import anexar
        a = self.item
        if a is None:
            return []
        caminhos = self.pedir_arquivos_anexo() if caminhos is None else caminhos
        pasta = self.pasta_anexos or os.path.join(tempfile.gettempdir(), "estructo-anexos")
        hoje = datetime.date.today().strftime("%d/%m/%Y")
        novos = []
        for c in caminhos:
            try:
                novos.append(anexar(a, c, pasta, self.autor, hoje))
            except OSError:
                continue
        if novos:
            self._listar_anexos(a)
            self._listar_itens()
        return novos

    def abrir_anexo(self, anexo_id: str | None) -> bool:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        x = next((x for x in (self.item.anexos if self.item else []) if x.id == anexo_id), None)
        if x is None or not os.path.exists(self.caminho_anexo(x)):
            return False
        return QDesktopServices.openUrl(QUrl.fromLocalFile(self.caminho_anexo(x)))

    def remover_anexo(self, anexo_id: str | None) -> bool:
        a = self.item
        x = next((x for x in (a.anexos if a else []) if x.id == anexo_id), None)
        if x is None:
            return False
        a.anexos.remove(x)
        self._listar_anexos(a)
        self._listar_itens()
        return True

    def comentar(self, texto: str) -> Comentario | None:
        texto = texto.strip()
        if self.item is None or not texto:
            return None
        c = Comentario(texto=texto, autor=self.autor, data=self.hoje)
        self.item.comentarios.append(c)
        self.campo_comentario.clear()
        self._listar_itens()
        self.lista_comentarios.setCurrentRow(self.lista_comentarios.count() - 1)
        return c

    def abrir_na_vista_3d(self) -> None:
        if self.item is not None:
            self.anotacao_para_abrir = self.item.id
            self.accept()

    def abrir_3d_da_compatibilizacao(self) -> None:
        """Fecha guardando o que mudou; a janela principal abre a vista 3D com os IFC das disciplinas."""
        self.pedir_3d = True
        self.accept()

    def _menu_pdf(self, pai) -> "QMenu":
        from PySide6.QtWidgets import QMenu
        menu = QMenu(pai)
        menu.setObjectName("menuPdfCompatibilizacao")
        menu.aboutToShow.connect(lambda m=menu: self._montar_menu_pdf(m))
        return menu

    def _montar_menu_pdf(self, menu) -> None:
        """Todas as disciplinas, e cada disciplina com item (a aberta primeiro, quando há uma aberta)."""
        menu.clear()
        todas = menu.addAction("Todas as disciplinas")
        todas.setObjectName("pdfTodas")
        todas.triggered.connect(lambda: self.gerar_pdf(None))
        menu.addSeparator()
        ordem = self.disciplinas()
        if self.disciplina in ordem:
            ordem = [self.disciplina] + [d for d in ordem if d != self.disciplina]
        for d in ordem:
            n = len(da_area(self.anotacoes, d))
            a = menu.addAction(f"{d} ({DESCRICAO_DISCIPLINA[d]}) · {n} item(ns)")
            a.setObjectName(f"pdf_{d}")
            a.setEnabled(n > 0)
            a.triggered.connect(lambda _c=False, d=d: self.gerar_pdf(d))

    def gerar_pdf(self, disciplina: str | None = None) -> None:
        """Fecha guardando o que mudou; a janela principal grava o PDF de todas (None) ou de uma disciplina."""
        self.pedir_pdf = True
        self.pdf_disciplina = disciplina
        self.accept()

    # --- tela ----------------------------------------------------------------------------------------------------
    def _listar_itens(self) -> None:
        while self.col_itens.count():
            w = self.col_itens.takeAt(0).widget()
            if w is not None:
                w.hide()                # some já (o deleteLater só apaga na volta ao laço de eventos)
                w.deleteLater()
        itens = self.itens()
        if self.item not in itens:
            self.item = itens[0] if itens else None
        numeros = self.numeros()
        self.cartoes_item: list[CartaoItem] = []
        for a in itens:
            cartao = CartaoItem(a, numeros.get(a.id, ""), self.caminho_captura(a), a is self.item)
            cartao.clicado.connect(lambda a=a: self.escolher_item(a))
            self.col_itens.addWidget(cartao)
            self.cartoes_item.append(cartao)
        if not itens:
            vazio = QLabel("Nenhum item nesta disciplina." if self.filtro.currentText() == TODOS_STATUS
                           else "Nenhum item com este status.")
            pintar(vazio, lambda: f"color:{CORES.texto_secundario};")
            self.col_itens.addWidget(vazio)
        self.col_itens.addStretch(1)
        self._mostrar_item(numeros)
        self._resumo()

    def _mostrar_item(self, numeros: dict[str, str]) -> None:
        a = self.item
        itens = self.itens()
        k = itens.index(a) if a in itens else -1
        self.botao_item_anterior.setEnabled(k > 0)
        self.botao_item_proximo.setEnabled(0 <= k < len(itens) - 1)
        for w in (self.botao_status, self.novo_status, self.campo_comentario, self.botao_comentar):
            w.setEnabled(a is not None)
        self.botao_3d.setEnabled(a is not None and bool(a.camera))
        self.lista_comentarios.clear()
        self._listar_anexos(a)
        if a is None:
            self.titulo_item.setText("")
            self.vista.clear()
            self.vista.setText("Escolha um item")
            self.ficha.setText("")
            return
        self.titulo_item.setText(f"{numeros.get(a.id, '')}  {a.titulo}")
        p = _pixmap(self.caminho_captura(a), (max(VISTA[0], self.vista.width() - 4),
                                              max(VISTA[1], self.vista.height() - 4)))
        if p is not None:
            self.vista.setPixmap(p)
        else:
            self.vista.clear()
            self.vista.setText(f"Captura não encontrada: {a.captura}" if a.captura else "Item sem captura")
        self.ficha.setText(" · ".join([f"<b style='color:{cor_status(a.status)}'>{a.status}</b>",
                                       a.categoria, a.autor or "autor não informado", a.data or "sem data",
                                       a.elemento or "sem elemento", a.origem]))
        self.novo_status.setCurrentText(a.status)
        self._listar_comentarios(a)
        self.botao_3d.setToolTip("Fecha o relatório (guardando o que mudou) e abre a vista 3D na câmera do item, com as "
                                 "marcações" if a.camera else "Este item não foi feito na vista 3D (sem câmera)")

    def resizeEvent(self, evento) -> None:  # noqa: N802 (Qt): a vista do item acompanha o tamanho do painel
        super().resizeEvent(evento)
        if self.item is not None and self.paginas.currentIndex() == 1:
            self._mostrar_item(self.numeros())

    def _resumo(self) -> None:
        lista = [a for a in self.anotacoes if a.disciplina]
        contagem = contagem_por_status(lista)
        partes = [f"{n} {s.lower()}" for s, n in contagem.items() if n]
        self.resumo.setText(f"{len(lista)} item(ns) de compatibilização: " + (", ".join(partes) or "nenhum")
                            + ". Clique no cartão para abrir as anotações e vistas da disciplina.")
        barra = getattr(self, "barra", None)
        if barra is not None:           # 28/11/2026: o OK acende com status, comentário ou anexo mudado
            alterado = self.alterado()
            barra.botao_aplicar.setEnabled(alterado)
            barra.motivo.setText("" if alterado else "Nada alterado")
