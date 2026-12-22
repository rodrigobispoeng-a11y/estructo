"""Janela Detalhes típicos (J.20, pedido do Eng. Rodrigo, 11/11/2026 20h22): a biblioteca do escritório em categorias
próprias, a prévia do detalhe e os caminhos para cadastrar (importar DXF ou o que foi desenhado na planta) e para
inserir na planta. Cada mudança grava a biblioteca na hora (estructo.desenho.detalhes_tipicos)."""
from __future__ import annotations

import math
from collections import Counter
from pathlib import Path

from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QPainterPath, QPen
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QFrame, QGraphicsScene, QGraphicsView, QGroupBox,
                               QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QPushButton, QSizePolicy, QSpinBox, QToolButton, QVBoxLayout,
                               QWidget)

from estructo.desenho import detalhes_tipicos as dt
from estructo_ui.folha.desenho_vista import FUNDO_CAD
from estructo_ui.ribbon import quebrar_rotulo
from estructo_ui.tema import ESPACOS
from estructo_ui.tema.qt import icone


def _linha_da_cota(a) -> list:
    """Prévia da cota: a linha de cota na posição do terceiro ponto e as duas linhas de chamada."""
    (x1, y1), (x2, y2), (px, py) = a.pontos
    if a.tipo == "Cota linear":
        o = a.orientacao or ("horizontal" if abs(x2 - x1) >= abs(y2 - y1) else "vertical")
        a1, a2 = ((x1, py), (x2, py)) if o == "horizontal" else ((px, y1), (px, y2))
    else:
        dx, dy = x2 - x1, y2 - y1
        n = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / n, dx / n
        k = (px - x1) * nx + (py - y1) * ny
        a1, a2 = (x1 + k * nx, y1 + k * ny), (x2 + k * nx, y2 + k * ny)
    return [(a1, a2), ((x1, y1), a1), ((x2, y2), a2)]


def desenhar_previa(cena, vista, d: dt.DetalheTipico) -> None:
    """A prévia de um detalhe na cena (y para cima já na vista): geometria, contorno das hachuras, linhas das cotas e
    textos, enquadrada na vista. Também serve à separação da folha (P.2d)."""
    desenho = dt.desenho_de_insercao(d, (0.0, 0.0))
    prims, anots = dt.expandir(desenho, d.escala)     # na escala do detalhe: f = 1
    caneta = QPen(QColor("#1E2633"), 1.0)
    caneta.setCosmetic(True)
    caminho = QPainterPath()
    for p in prims:
        if p.tipo in ("Linha", "Polilinha"):
            caminho.moveTo(*p.pontos[0])
            for q in p.pontos[1:]:
                caminho.lineTo(*q)
            if p.fechada:
                caminho.closeSubpath()
        elif p.tipo == "Círculo":
            caminho.addEllipse(QPointF(*p.pontos[0]), p.raio, p.raio)
        else:
            cx, cy = p.pontos[0]
            caminho.moveTo(cx + p.raio * math.cos(p.inicio), cy + p.raio * math.sin(p.inicio))
            caminho.arcTo(QRectF(cx - p.raio, cy - p.raio, 2 * p.raio, 2 * p.raio),
                          -math.degrees(p.inicio), -math.degrees(p.varredura))
    mm = d.escala / 1000.0                           # 1 mm de papel em m do detalhe
    for a, _orig in anots:                           # prévia simples: contorno das hachuras, linhas das cotas
        if a.tipo == "Hachura":
            caminho.moveTo(*a.pontos[0])
            for q in a.pontos[1:]:
                caminho.lineTo(*q)
            caminho.closeSubpath()
        elif a.tipo in ("Cota linear", "Cota alinhada") and len(a.pontos) == 3:
            for p, q in _linha_da_cota(a):
                caminho.moveTo(*p)
                caminho.lineTo(*q)
        if a.tipo in ("Texto", "Nota", "Título") and a.texto:
            t = cena.addSimpleText(a.texto.splitlines()[0])
            altura = t.boundingRect().height() or 1.0
            k = a.altura_texto * mm / altura
            from PySide6.QtGui import QTransform
            t.setTransform(QTransform().scale(k, -k).rotate(-math.degrees(a.angulo)))
            t.setPos(*a.pontos[0])
            t.setBrush(QColor("#1E2633"))
    cena.addPath(caminho, caneta)
    r = cena.itemsBoundingRect()
    if r.isValid() and r.width() > 0 and r.height() > 0:
        vista.fitInView(r.adjusted(-r.width() * 0.05, -r.height() * 0.05, r.width() * 0.05, r.height() * 0.05),
                        Qt.AspectRatioMode.KeepAspectRatio)


class JanelaDetalhesTipicos(QDialog):
    """`criar_da_selecao(nome, categoria, escala)` devolve o detalhe montado com o que está selecionado na planta (ou
    uma mensagem de erro); None deixa o botão desligado. `pode_inserir` liga o botão Inserir (planta no modo
    fôrmas). `redefinir(detalhe)`, depois de salvar no editor, oferece trocar o conteúdo dos já inseridos (P.2c)."""

    def __init__(self, caminho: str | Path, criar_da_selecao=None, pode_inserir: bool = True, parent=None,
                 redefinir=None, varios: bool = False, do_modelo=(), imagens_do_modelo=None, editar_bim=None) -> None:
        super().__init__(parent)
        self.editar_bim = editar_bim         # 05/12/2026: editar_bim(id do detalhe BIM salvo) → reabre na janela 3D
        self.setWindowTitle("Detalhes típicos")
        self.setObjectName("janelaDetalhesTipicos")
        self.resize(1240, 720)
        self.caminho = Path(caminho)
        # JA.25: a cópia seguinte da biblioteca (JA.23) só depois de fechar (`done`), fora da montagem da janela
        self.biblioteca = dt.abrir(self.caminho, preparar_seguinte=False)
        # 01/12/2026: os detalhes BIM salvos no modelo entram numa categoria especial (não gravada na biblioteca)
        self.imagens_do_modelo = dict(imagens_do_modelo or {})
        if do_modelo:
            if dt.CATEGORIA_BIM not in self.biblioteca.categorias:
                self.biblioteca.categorias.insert(0, dt.CATEGORIA_BIM)
            self.biblioteca.detalhes.extend(do_modelo)
        self.criar_da_selecao = criar_da_selecao
        self.redefinir = redefinir           # P.2c: redefinir(detalhe) → mensagem (ou None) sobre os já inseridos
        self.escolhido: dt.DetalheTipico | None = None
        # pedido de 25/11/2026: na folha da emissão escolhem-se vários detalhes de uma vez (Ctrl/Shift) e o OK os insere
        self.varios = varios
        self.escolhidos: list[dt.DetalheTipico] = []
        coluna = QVBoxLayout(self)
        # DT.4 (08/12/2026): as ferramentas em botões grandes com desenho próprio, em grupos, no topo (regra de
        # 06/12/2026 da frente «Aparência e botões»: ícone de 32 px, selo na cor da ação, rótulo embaixo)
        faixa = QHBoxLayout()
        faixa.setSpacing(6)
        coluna.addLayout(faixa)
        linha = QHBoxLayout()
        coluna.addLayout(linha, 1)

        # categorias
        esq = QVBoxLayout()
        esq.addWidget(QLabel("Categorias"))
        self.categorias = QListWidget()
        self.categorias.setObjectName("categoriasDetalhes")
        self.categorias.currentRowChanged.connect(lambda _r: self._listar_detalhes())
        esq.addWidget(self.categorias, 1)
        botoes_cat = QHBoxLayout()
        for texto, nome, acao in (("Nova", "novaCategoria", self.nova_categoria),
                                  ("Renomear", "renomearCategoria", self.renomear_categoria),
                                  ("Apagar", "apagarCategoria", self.apagar_categoria)):
            b = QPushButton(texto)
            b.setObjectName(nome)
            b.clicked.connect(acao)
            botoes_cat.addWidget(b)
        esq.addLayout(botoes_cat)
        painel_cat = QWidget()                          # DT.4: os nomes das categorias são curtos; a largura vai à lista
        painel_cat.setLayout(esq)
        esq.setContentsMargins(0, 0, 0, 0)
        painel_cat.setMaximumWidth(240)
        linha.addWidget(painel_cat, 0)

        # detalhes da categoria (DT.4: com a quantidade no título e a busca em todas as categorias)
        meio = QVBoxLayout()
        self.titulo_detalhes = QLabel("Detalhes")
        self.titulo_detalhes.setObjectName("tituloDetalhes")
        meio.addWidget(self.titulo_detalhes)
        self.busca = QLineEdit()
        self.busca.setObjectName("buscaDetalhes")
        self.busca.setPlaceholderText("Procurar em todas as categorias")
        self.busca.setClearButtonEnabled(True)
        self.busca.textChanged.connect(lambda _t: self._listar_detalhes())
        meio.addWidget(self.busca)
        self.detalhes = QListWidget()
        self.detalhes.setObjectName("listaDetalhes")
        if varios:
            self.detalhes.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.detalhes.currentRowChanged.connect(lambda _r: self._mostrar())
        self.detalhes.itemDoubleClicked.connect(lambda _i: self.inserir())
        meio.addWidget(self.detalhes, 1)
        linha.addLayout(meio, 4)

        # prévia e dados: DT.4, o mesmo desenho do editor e da folha (Romans, chamadas, hachuras, cores das camadas)
        dir_ = QVBoxLayout()
        self.cena = QGraphicsScene(self)
        self.previa = QGraphicsView(self.cena)
        self.previa.setObjectName("previaDetalhe")
        self.previa.setMinimumSize(360, 280)
        self.previa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.previa.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.previa.setBackgroundBrush(QBrush(QColor(FUNDO_CAD)))
        self.previa.setFrameShape(QFrame.Shape.NoFrame)
        self.previa.viewport().installEventFilter(self)     # a área já com o tamanho novo
        self._vistas: dict[int, tuple] = {}         # id do detalhe na memória → (VistaDocumento, caixa)
        dir_.addWidget(self.previa, 1)
        self.info = QLabel("")
        self.info.setObjectName("infoDetalhe")
        self.info.setWordWrap(True)
        dir_.addWidget(self.info)
        linha.addLayout(dir_, 7)

        # cadastro: as opções dos botões do grupo Cadastrar, numa linha só
        form = QHBoxLayout()
        self.nome = QLineEdit()
        self.nome.setObjectName("nomeDetalhe")
        self.nome.setPlaceholderText("Nome do detalhe novo (importar ou da seleção)")
        form.addWidget(QLabel("Nome"))
        form.addWidget(self.nome, 3)
        self.escala = QSpinBox()
        self.escala.setObjectName("escalaDetalhe")
        self.escala.setRange(1, 1000)
        self.escala.setValue(dt.ESCALA_PADRAO)
        self.escala.setPrefix("1:")
        form.addSpacing(8)
        form.addWidget(QLabel("Escala do detalhe"))
        form.addWidget(self.escala)
        self.unidade = QComboBox()
        self.unidade.setObjectName("unidadeDxf")
        self.unidade.addItem("Do arquivo (sem unidade: cm)", None)
        for u in ("cm", "mm", "m"):
            self.unidade.addItem(u, u)
        form.addSpacing(8)
        form.addWidget(QLabel("Unidade do DXF"))
        form.addWidget(self.unidade, 1)
        coluna.addLayout(form)
        rodape = QHBoxLayout()
        self.botao_importar = self._botao("Importar DXF", "dt_importar_dxf", "importarDxfDetalhe",
                                          "Um DXF vira um detalhe da categoria escolhida, na escala e na unidade "
                                          "escolhidas abaixo", self.importar_dxf)
        self.botao_pasta = self._botao("Importar pasta", "dt_importar_pasta", "importarPastaDetalhes",
                                       "Cada DXF da pasta vira um detalhe; cada subpasta, uma categoria. Usa a escala "
                                       "e a unidade escolhidas abaixo; arquivos repetidos ficam de fora",
                                       self.importar_pasta)
        self.ultimo_relatorio: list = []
        self.botao_separar = self._botao("Separar folha DXF", "dt_separar_folha", "separarFolhaDxf",
                                         "Uma folha com vários detalhes lado a lado vira vários detalhes (pela "
                                         "distância entre eles), com prévia e nomes; usa a escala e a unidade "
                                         "escolhidas abaixo", self.separar_folha)
        self.botao_selecao = self._botao("Da seleção na planta", "dt_da_selecao", "detalheDaSelecao",
                                         "Textos, cotas, hachuras e notas selecionados e as linhas e formas de "
                                         "construção visíveis viram um detalhe na escala escolhida", self.da_selecao)
        self.botao_selecao.setEnabled(criar_da_selecao is not None)
        self.botao_editar = self._botao("Editar", "editar_detalhe_tipico", "editarDetalhe",
                                        "Abre o detalhe no editor (ferramentas de desenho, níveis, desfazer) e grava "
                                        "de volta na biblioteca", self.editar)
        self.botao_padrao = self._botao("Atualizar pela padrão", "aplicar_biblioteca", "atualizarBibliotecaPadrao",
                                        "Atualizar pela biblioteca padrão: traz os detalhes típicos padrão do "
                                        "escritório (camadas e textos da planta de fôrmas); os que faltam entram e os "
                                        "de mesmo nome são trocados pelos do padrão", self.atualizar_pela_padrao)
        if dt.caminho_da_padrao() is None:
            self.botao_padrao.setEnabled(False)
            self.botao_padrao.setToolTip("A biblioteca padrão do escritório não está instalada (pasta "
                                         f"{dt.PASTA_PADRAO} ao lado do programa)")
        self.botao_apagar = self._botao("Apagar detalhe", "apagar", "apagarDetalhe",
                                        "Apaga o detalhe escolhido da biblioteca (pede confirmação)",
                                        self.apagar_detalhe)
        for titulo, botoes in (("Biblioteca", (self.botao_padrao,)),
                               ("Cadastrar", (self.botao_importar, self.botao_pasta, self.botao_separar,
                                              self.botao_selecao)),
                               ("Detalhe", (self.botao_editar, self.botao_apagar))):
            caixa = QGroupBox(titulo)
            caixa.setMinimumWidth(caixa.fontMetrics().horizontalAdvance(titulo) + 28)
            lay = QHBoxLayout(caixa)
            lay.setContentsMargins(4, 2, 4, 2)
            lay.setSpacing(2)
            for b in botoes:
                lay.addWidget(b, 0, Qt.AlignmentFlag.AlignTop)
            faixa.addWidget(caixa)
        faixa.addStretch(1)
        self.botao_inserir = QPushButton("Inserir na planta")
        self.botao_inserir.setObjectName("inserirDetalhe")
        self.botao_inserir.setIcon(icone("inserir_detalhe_tipico"))
        self.botao_inserir.setIconSize(QSize(ESPACOS.icone_pequeno_px, ESPACOS.icone_pequeno_px))
        self.botao_inserir.setDefault(True)
        self.botao_inserir.setEnabled(False)
        self.pode_inserir = pode_inserir
        if not pode_inserir:
            self.botao_inserir.setToolTip("Para inserir, abra a planta no modo fôrmas (Ctrl+P)")
        if varios:
            self.botao_inserir.setText("OK")
            self.botao_inserir.setToolTip("Insere na folha os detalhes escolhidos (Ctrl ou Shift para vários)")
        self.botao_inserir.clicked.connect(self.inserir)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.reject)
        self.mensagem = QLabel("")
        self.mensagem.setObjectName("mensagemDetalhes")
        self.mensagem.setWordWrap(True)
        rodape.addWidget(self.mensagem, 1)
        rodape.addWidget(self.botao_inserir)
        rodape.addWidget(fechar)
        coluna.addLayout(rodape)
        self._listar_categorias()

    def done(self, resultado: int) -> None:
        super().done(resultado)
        dt.preparar_seguinte()                     # JA.25: a cópia da próxima abertura, com a janela já fechada

    def _botao(self, rotulo: str, nome_icone: str, nome: str, dica: str, acao) -> QToolButton:
        """DT.4: botão grande do padrão AB.1 (ícone de 32 px, rótulo embaixo em até duas linhas)."""
        b = QToolButton()
        b.setObjectName(nome)
        b.setText(quebrar_rotulo(rotulo))
        b.setIcon(icone(nome_icone))
        b.setIconSize(QSize(ESPACOS.icone_grande_px, ESPACOS.icone_grande_px))
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        b.setProperty("grande", True)
        b.setAutoRaise(True)
        b.setMinimumWidth(64)
        b.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        b.setToolTip(dica)
        b.clicked.connect(acao)
        return b

    def eventFilter(self, alvo, evento) -> bool:
        try:
            if evento.type() == QEvent.Type.Resize and alvo is self.previa.viewport():
                self._mostrar_desenho()
        except RuntimeError:                          # a janela já foi destruída
            pass
        return super().eventFilter(alvo, evento)

    # --- ganchos dos testes --------------------------------------------------------------------------------------
    def perguntar_texto(self, titulo: str, atual: str = "") -> str | None:
        texto, ok = QInputDialog.getText(self, titulo, "Nome:", text=atual)
        return texto.strip() if ok and texto.strip() else None

    def perguntar_arquivo_dxf(self) -> str | None:
        caminho, _ = QFileDialog.getOpenFileName(self, "Importar detalhe de DXF", str(self.caminho.parent),
                                                 "Desenho DXF (*.dxf)")
        return caminho or None

    def perguntar_pasta(self) -> str | None:
        pasta = QFileDialog.getExistingDirectory(self, "Importar pasta de detalhes (DXF)", str(self.caminho.parent))
        return pasta or None

    def confirmar(self, texto: str) -> bool:
        return QMessageBox.question(self, "Detalhes típicos", texto) == QMessageBox.StandardButton.Yes

    # --- listas ----------------------------------------------------------------------------------------------------
    def categoria_atual(self) -> str | None:
        item = self.categorias.currentItem()
        return item.text() if item is not None else None

    def detalhe_atual(self) -> dt.DetalheTipico | None:
        item = self.detalhes.currentItem()
        if item is None:
            return None
        ident = item.data(Qt.ItemDataRole.UserRole)
        return next((d for d in self.biblioteca.detalhes if d.id == ident), None)

    def _listar_categorias(self, escolher: str | None = None) -> None:
        atual = escolher or self.categoria_atual()
        self.categorias.blockSignals(True)
        self.categorias.clear()
        for c in self.biblioteca.categorias:
            n = len(dt.da_categoria(self.biblioteca, c))
            item = QListWidgetItem(c)
            item.setToolTip(f"{n} detalhe(s)")
            self.categorias.addItem(item)
        nomes = list(self.biblioteca.categorias)
        self.categorias.setCurrentRow(nomes.index(atual) if atual in nomes else (0 if nomes else -1))
        self.categorias.blockSignals(False)
        self._listar_detalhes()

    def _listar_detalhes(self, escolher: str | None = None) -> None:
        self.detalhes.blockSignals(True)
        self.detalhes.clear()
        cat = self.categoria_atual()
        procura = self.busca.text().strip().lower()
        if procura:          # DT.4: a busca passa por todas as categorias e mostra a de cada achado
            achados = [d for c in self.biblioteca.categorias for d in dt.da_categoria(self.biblioteca, c)
                       if procura in d.nome.lower() or procura in (d.descricao or "").lower()]
            self.titulo_detalhes.setText(f"Detalhes com «{self.busca.text().strip()}» ({len(achados)})")
        else:
            achados = dt.da_categoria(self.biblioteca, cat) if cat else []
            self.titulo_detalhes.setText(f"Detalhes ({len(achados)})" if cat else "Detalhes")
        for d in achados:
            item = QListWidgetItem(f"{d.nome}  (1:{d.escala})" + (f" — {d.categoria}" if procura else ""))
            item.setData(Qt.ItemDataRole.UserRole, d.id)
            item.setToolTip(d.descricao or d.nome)
            self.detalhes.addItem(item)
            if d.id == escolher:
                self.detalhes.setCurrentItem(item)
        if self.detalhes.currentRow() < 0 and self.detalhes.count():
            self.detalhes.setCurrentRow(0)
        self.detalhes.blockSignals(False)
        self._mostrar()

    def _gravar(self) -> bool:
        try:
            dt.gravar(self.biblioteca, self.caminho)
        except (OSError, ValueError) as erro:
            self.mensagem.setText(f"Não foi possível gravar a biblioteca: {erro}")
            return False
        return True

    # --- prévia ----------------------------------------------------------------------------------------------------
    def _mostrar(self) -> None:
        self.cena.clear()
        d = self.detalhe_atual()
        self.botao_apagar.setEnabled(d is not None)
        self.botao_editar.setEnabled(d is not None)
        self.botao_inserir.setEnabled(d is not None and self.pode_inserir)
        if d is None:
            self.info.setText("Nenhum detalhe nesta categoria. Importe um DXF ou crie da seleção na planta.")
            return
        if (d.parametros or {}).get("detalhe_bim"):           # detalhe BIM do modelo: a imagem; edita na janela 3D
            self.botao_apagar.setEnabled(False)
            self.botao_editar.setEnabled(self.editar_bim is not None)
            self._previa_imagem(self.imagens_do_modelo.get(d.id))
            self.info.setText(f"{d.nome} — detalhe BIM salvo no modelo, escala 1:{d.escala}. {d.descricao}")
            return
        self._mostrar_desenho()
        self.info.setText(f"{d.nome} — {d.categoria}, escala 1:{d.escala}; {len(d.primitivas)} traço(s) e "
                          f"{len(d.anotacoes)} anotação(ões). {d.descricao}")

    def _vista_de(self, d: dt.DetalheTipico):
        """O detalhe montado na vista do editor (guardada: trocar de detalhe e voltar não remonta)."""
        chave = (id(d), d.id)
        if chave not in self._vistas:
            from estructo.desenho import documento as dd
            from estructo_ui.desenho2d.documento_vista import VistaDocumento
            try:
                vista = VistaDocumento(dd.de_detalhe(d))
            except Exception:                         # noqa: BLE001 — detalhe que o editor não abre: prévia simples
                return None, None
            caixa = vista.cena.itemsBoundingRect()
            if len(self._vistas) > 12:
                for v, _c in self._vistas.values():
                    v.deleteLater()
                self._vistas.clear()
            self._vistas[chave] = (vista, caixa)
        return self._vistas[chave]

    def _mostrar_desenho(self) -> None:
        """DT.4 (08/12/2026): a prévia é o desenho do editor e da folha (textos em Romans, chamadas com seta, cotas,
        hachuras, cores das camadas no fundo do CAD), do tamanho da área; antes, um esboço de traço único."""
        if not hasattr(self, "detalhes"):
            return
        d = self.detalhe_atual()
        if d is None or (d.parametros or {}).get("detalhe_bim"):
            return
        from estructo_ui.folha.desenho_vista import imagem_da_cena
        self.cena.clear()
        vista, caixa = self._vista_de(d)
        if vista is None or caixa.isEmpty():
            self.previa.resetTransform()
            self.previa.scale(1, -1)                 # o esboço tem y para cima, como a planta
            self.cena.setSceneRect(QRectF())
            desenhar_previa(self.cena, self.previa, d)
            return
        area = self.previa.viewport().size()
        largura, altura = max(area.width(), 16), max(area.height(), 16)
        self.cena.addPixmap(imagem_da_cena(vista.cena, caixa, largura, altura))
        self.cena.setSceneRect(QRectF(0.0, 0.0, largura, altura))
        self.previa.resetTransform()
        self.previa.centerOn(largura / 2, altura / 2)

    def _previa_imagem(self, jpeg) -> None:
        from PySide6.QtGui import QPixmap
        if not jpeg:
            return
        pix = QPixmap()
        pix.loadFromData(jpeg)
        item = self.cena.addPixmap(pix)
        self.previa.resetTransform()
        self.cena.setSceneRect(item.boundingRect())
        self.previa.fitInView(item, Qt.AspectRatioMode.KeepAspectRatio)

    # --- categorias ------------------------------------------------------------------------------------------------
    def nova_categoria(self) -> bool:
        nome = self.perguntar_texto("Nova categoria")
        if nome is None:
            return False
        try:
            dt.criar_categoria(self.biblioteca, nome)
        except ValueError as erro:
            self.mensagem.setText(str(erro))
            return False
        self._gravar()
        self._listar_categorias(nome)
        return True

    def renomear_categoria(self) -> bool:
        cat = self.categoria_atual()
        nome = self.perguntar_texto("Renomear categoria", cat or "") if cat else None
        if nome is None:
            return False
        try:
            dt.renomear_categoria(self.biblioteca, cat, nome)
        except ValueError as erro:
            self.mensagem.setText(str(erro))
            return False
        self._gravar()
        self._listar_categorias(nome)
        return True

    def apagar_categoria(self) -> bool:
        cat = self.categoria_atual()
        if cat is None:
            return False
        try:
            dt.apagar_categoria(self.biblioteca, cat)
        except ValueError as erro:
            self.mensagem.setText(str(erro))
            return False
        self._gravar()
        self._listar_categorias()
        return True

    # --- detalhes --------------------------------------------------------------------------------------------------
    def _nome_novo(self, sugestao: str) -> str | None:
        return self.nome.text().strip() or self.perguntar_texto("Nome do detalhe", sugestao)

    def _cadastrar(self, detalhe: dt.DetalheTipico, aviso: str) -> bool:
        try:
            dt.adicionar(self.biblioteca, detalhe)
        except ValueError as erro:
            self.mensagem.setText(str(erro))
            return False
        if not self._gravar():
            self.biblioteca.detalhes.remove(detalhe)
            return False
        self.nome.clear()
        self.mensagem.setText(aviso)
        self._listar_detalhes(detalhe.id)
        return True

    def importar_dxf(self) -> bool:
        from estructo.desenho import importar_dxf_detalhe as imp
        cat = self.categoria_atual()
        if cat is None:
            self.mensagem.setText("Crie ou escolha uma categoria antes de importar")
            return False
        caminho = self.perguntar_arquivo_dxf()
        if not caminho:
            return False
        nome = self._nome_novo(Path(caminho).stem)
        if nome is None:
            return False
        try:
            import ezdxf
            from estructo.desenho import documento as dd
            from estructo.desenho import dxf_documento as dx
            arquivo = ezdxf.readfile(caminho)
            if dx.do_estructo(arquivo):
                # P.5b: DXF gravado pelo editor: volta com os ferros e a escala dele (id novo: pode ser cópia)
                doc, rel = dx.abrir(arquivo, nome=nome)
                doc.id = dd._novo_id()
                detalhe = dd.para_detalhe(doc, cat, "Reaberto do DXF do Estructo")
            else:
                detalhe, rel = imp.importar(arquivo, nome, cat, self.escala.value(), self.unidade.currentData(),
                                            padrao_forma=True)      # DT.1: camadas e textos da planta de fôrmas
        except (OSError, ValueError, IOError) as erro:
            self.mensagem.setText(f"Não foi possível importar: {erro}")
            return False
        except Exception as erro:                        # DXF corrompido: o ezdxf tem exceções próprias
            self.mensagem.setText(f"DXF ilegível: {erro}")
            return False
        return self._cadastrar(detalhe, rel.resumo())

    def atualizar_pela_padrao(self) -> bool:
        """DT.1: os detalhes da biblioteca padrão do escritório entram na do usuário (`dt.atualizar_pela_padrao`)."""
        caminho = dt.caminho_da_padrao()
        if caminho is None:
            self.mensagem.setText("A biblioteca padrão não está instalada")
            return False
        try:
            padrao = dt.abrir(caminho)
        except dt.ArquivoInvalido as erro:
            self.mensagem.setText(f"Não foi possível ler a biblioteca padrão: {erro}")
            return False
        if not self.confirmar(f"Trazer os {len(padrao.detalhes)} detalhes típicos padrão do escritório? Os de mesmo "
                              "nome e categoria são trocados pelos do padrão; os seus outros detalhes ficam."):
            return False
        novos, atualizados = dt.atualizar_pela_padrao(self.biblioteca, padrao)
        if not self._gravar():
            return False
        self._listar_categorias()
        self.mensagem.setText(f"Biblioteca padrão: {novos} detalhe(s) novo(s), {atualizados} atualizado(s)")
        return True

    def importar_pasta(self) -> bool:
        """J.20d: cadastra de uma vez uma pasta de DXFs (uma categoria por subpasta)."""
        from estructo.desenho import importar_dxf_detalhe as imp
        pasta = self.perguntar_pasta()
        if not pasta:
            return False
        antes = list(self.biblioteca.detalhes), list(self.biblioteca.categorias)
        linhas = imp.importar_pasta(pasta, self.biblioteca, self.escala.value(), self.unidade.currentData(),
                                    padrao_forma=True)              # DT.1
        self.ultimo_relatorio = linhas
        if not any(l.situacao == "importado" for l in linhas):
            self.mensagem.setText("Nenhum DXF novo na pasta" if not linhas else
                                  "Nada importado: " + "; ".join(f"{l.arquivo} ({l.situacao})" for l in linhas[:3]))
            return False
        if not self._gravar():
            self.biblioteca.detalhes[:], self.biblioteca.categorias[:] = antes
            return False
        conta = Counter(l.situacao for l in linhas)
        partes = [f"{conta['importado']} importados"] + [f"{conta[s]} {s}" for s in ("repetido", "já existe", "erro")
                                                          if conta[s]]
        fora = [f"{l.arquivo} ({l.situacao})" for l in linhas if l.situacao != "importado"]
        texto = "Pasta: " + ", ".join(partes)
        if fora:                                         # revisão do J.20d: dizer quais ficaram de fora
            texto += ". Fora: " + "; ".join(fora[:5]) + (f" e mais {len(fora) - 5}" if len(fora) > 5 else "")
        self.mensagem.setText(texto)
        self.mensagem.setWordWrap(True)
        self._listar_categorias()
        return True

    def abrir_separacao(self, folha) -> list | None:
        """Gancho dos testes (P.2d): os detalhes marcados na janela de separação, ou None se cancelou."""
        from estructo_ui.janelas.separar_folha import JanelaSepararFolha
        janela = JanelaSepararFolha(folha, self)
        return janela.escolhidos() if janela.exec() else None

    def separar_folha(self) -> bool:
        """P.2d: importa uma folha DXF e cadastra cada detalhe dela na categoria escolhida (nome repetido ganha
        " (2)", " (3)"…). Grava uma vez; falhou, a biblioteca volta como estava."""
        from estructo.desenho import importar_dxf_detalhe as imp
        cat = self.categoria_atual()
        if cat is None:
            self.mensagem.setText("Crie ou escolha uma categoria antes de separar a folha")
            return False
        caminho = self.perguntar_arquivo_dxf()
        if not caminho:
            return False
        try:
            folha, _rel = imp.importar(caminho, Path(caminho).stem, cat, self.escala.value(),
                                       self.unidade.currentData())
        except Exception as erro:                        # DXF ilegível: o ezdxf tem exceções próprias
            self.mensagem.setText(f"Não foi possível ler a folha: {erro}")
            return False
        escolhidos = self.abrir_separacao(folha)
        if not escolhidos:
            return False
        antes = list(self.biblioteca.detalhes), list(self.biblioteca.categorias)
        usados = {d.nome.lower() for d in dt.da_categoria(self.biblioteca, cat)}
        try:
            for d in escolhidos:
                base, k = d.nome, 2
                while d.nome.lower() in usados:
                    d.nome, k = f"{base} ({k})", k + 1
                usados.add(d.nome.lower())
                dt.adicionar(self.biblioteca, d)
        except ValueError as erro:
            self.biblioteca.detalhes[:], self.biblioteca.categorias[:] = antes
            self.mensagem.setText(str(erro))
            return False
        if not self._gravar():
            self.biblioteca.detalhes[:], self.biblioteca.categorias[:] = antes
            return False
        self.mensagem.setText(f"{len(escolhidos)} detalhe(s) da folha {folha.nome} cadastrados em {cat}")
        self._listar_detalhes(escolhidos[0].id)
        return True

    def da_selecao(self) -> bool:
        cat = self.categoria_atual()
        if cat is None or self.criar_da_selecao is None:
            return False
        nome = self._nome_novo("Detalhe")
        if nome is None:
            return False
        resultado = self.criar_da_selecao(nome, cat, self.escala.value())
        if isinstance(resultado, str):
            self.mensagem.setText(resultado)
            return False
        return self._cadastrar(resultado, f"{nome} criado com o que estava na planta")

    def abrir_editor(self, detalhe: dt.DetalheTipico):
        """Gancho dos testes: a janela do editor (P.2b)."""
        from estructo_ui.janelas.editor_detalhe import JanelaEditorDetalhe
        return JanelaEditorDetalhe(self.biblioteca, self.caminho, detalhe, self)

    def editar(self) -> bool:
        """P.2b: edita o detalhe escolhido; o que foi salvo aparece na lista e na prévia. O detalhe BIM do modelo
        reabre na janela 3D (esta janela fecha para dar lugar a ela)."""
        d = self.detalhe_atual()
        if d is None:
            return False
        if (d.parametros or {}).get("detalhe_bim"):
            if self.editar_bim is None:
                return False
            ident = d.parametros["detalhe_bim"]
            self.reject()
            self.editar_bim(ident)
            return True
        editor = self.abrir_editor(d)
        editor.exec()
        if editor.salvo is None:
            return False
        texto = f"{editor.salvo.nome} editado"
        if self.redefinir is not None:          # P.2c: os já inseridos no projeto, se o usuário quiser
            aviso = self.redefinir(editor.salvo)
            if aviso:
                texto += f". {aviso}"
        self.mensagem.setText(texto)
        self._listar_detalhes(editor.salvo.id)
        return True

    def apagar_detalhe(self) -> bool:
        d = self.detalhe_atual()
        if d is None or not self.confirmar(f"Apagar o detalhe {d.nome} da biblioteca?"):
            return False
        self.biblioteca.detalhes.remove(d)
        self._gravar()
        self._listar_detalhes()
        return True

    def inserir(self) -> bool:
        d = self.detalhe_atual()
        if d is None or not self.pode_inserir:
            return False
        self.escolhido = d
        if self.varios:
            ids = [i.data(Qt.ItemDataRole.UserRole) for i in self.detalhes.selectedItems()] or [d.id]
            self.escolhidos = [x for i in ids for x in self.biblioteca.detalhes if x.id == i]
        else:
            self.escolhidos = [d]
        self.accept()
        return True
