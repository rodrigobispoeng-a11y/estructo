"""P.4e2: ferros em 3D com o menu de avisos de colisão (PLANEJAMENTO 11.5, 12.4 e 12.5).

A janela usa a mesma `Vista3D` do modelo (navegação, corte, medir, vistas padrão), carregada com os sólidos da
`colisao.cena`: um tubo por barra, os hospedeiros translúcidos e um marcador por aviso. Ao lado, o menu de avisos da
`propostas.SessaoColisao`: lista com filtro por classe e por elemento, a proposta do item, aceitar, recusar, desfazer
e "Ir para colisão" (câmera no ponto com a caixa de corte em volta).

Seleção ligada: clicar numa barra no 3D emite `barrasSelecionadas` com o ID dela (o editor 2D seleciona o mesmo
objeto); `selecionar_barras` faz o caminho de volta. Com `aplicar` (o editor do documento), aceitar não mexe na sessão:
a proposta vai como comando do documento (desfazer do editor) e o editor recarrega a janela com as barras novas.
"""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QPushButton, QSlider, QSplitter, QVBoxLayout, QWidget)

from estructo.cena3d import CaixaCorte, PlanoCorte

from estructo.colisao import cena as cn
from estructo.colisao import ocorrencias as oc
from estructo.colisao import propostas as pr
from estructo.colisao import propriedades as pp
from estructo_ui.vista3d.widget import Vista3D

COR_CONCRETO_ESCURO = (0.30, 0.32, 0.35)     # 27/11/2026: concreto no fundo escuro (o cinza claro virava névoa)
COR_SELECAO_ESCURO = (1.0, 1.0, 1.0)          # seleção no fundo escuro: branca, longe de todas as cores das bitolas
# estilo «Detalhe BIM» (Eng. Rodrigo, 30/11/2026, imagens de BIM de referência): ferros em cores vivas pela função,
# concreto claro frio, translúcido ou opaco peça a peça, e sombra no chão pelo sol. O estilo «Padrão» continua o de antes.
ESTILOS = (("padrao", "Padrão"), ("bim", "Detalhe BIM"))
COR_LONGITUDINAL_BIM = (0.86, 0.24, 0.22)      # vermelho vivo
COR_ESTRIBO_BIM = (0.00, 0.56, 0.58)           # verde-azulado
COR_CONCRETO_BIM = (0.86, 0.89, 0.92)          # concreto translúcido: cinza-claro frio
COR_CONCRETO_OPACO_BIM = (0.80, 0.81, 0.82)    # peça opaca: cinza-concreto claro
COR_SOMBRA_BIM = (0.74, 0.75, 0.77)            # sombra das peças opacas e dos ferros sobre o fundo branco
COR_SOMBRA_TRANSLUCIDA_BIM = (0.90, 0.91, 0.92)    # sombra do concreto translúcido: mais clara (passa luz)
# chão da sombra: na cota mais baixa quando há fundação (ela se apoia no terreno); sem fundação (viga, laje, pilar
# solto) o elemento fica no ar, 0,50 m acima do chão, para a sombra não cair dentro dele (hipótese de aparência)
FOLGA_CHAO_BIM = 0.50

CLASSES = (("", "Todas as classes"), ("C1", "C1 Interpenetração"), ("C2", "C2 Espaçamento"),
           ("C3", "C3 Cobrimento"), ("C4", "C4 Concretagem"), ("C5", "C5 Fora do concreto"),
           ("NO", "Nó viga–pilar"))


def _rotulo(item) -> str:
    if isinstance(item, oc.NoVigaPilar):
        return f"Nó (grave): {item.mensagem}"
    return f"{item.classe} ({item.severidade}): {item.mensagem}"


def _renderers(janela) -> list:
    rs = janela.GetRenderers()
    rs.InitTraversal()
    return [rs.GetNextItem() for _ in range(rs.GetNumberOfItems())]


def _qimage(vtk_img):
    """vtkImageData RGB → QImage (linha de cima primeiro)."""
    import numpy as np
    from PySide6.QtGui import QImage
    from vtkmodules.util.numpy_support import vtk_to_numpy
    w, h, _ = vtk_img.GetDimensions()
    arr = vtk_to_numpy(vtk_img.GetPointData().GetScalars())
    n = arr.shape[1] if arr.ndim > 1 else 1
    arr = np.ascontiguousarray(arr.reshape(h, w, n)[::-1, :, :3])
    return QImage(arr.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()


class JanelaArmaduras3D(QWidget):
    barrasSelecionadas = Signal(list)       # IDs das barras escolhidas no 3D
    sessaoMudou = Signal()                  # aceitar, recusar ou desfazer

    def __init__(self, barras, hospedeiros=(), titulo: str = "", aplicar=None, parent=None, contatos=(),
                 pecas=(), nos=(), janela=None, deslocar=None) -> None:
        super().__init__(parent, Qt.WindowType.Window)
        # P.6h8e (Eng. Rodrigo, 28/11/2026: «mostrar um trecho da cortina com armaduras de cada vez ... como uma caixa
        # deslizante»): `janela` = {total, comprimento, passo, inicio} e `deslocar(inicio)` → (barras, hospedeiros,
        # contatos, pecas) do pedaço novo
        self.janela_cortina = dict(janela) if janela else None
        self._deslocar = deslocar
        self.setObjectName("janelaArmaduras3d")
        self.setWindowTitle(f"Estructo • Ferros em 3D{' • ' + titulo if titulo else ''}")
        self._aplicar = aplicar
        self.motivo_sem_aceitar = ""          # P.4e3a: desenho de aplicação, corrigido nos dados dela
        self.sessao = pr.SessaoColisao(list(barras), list(hospedeiros), tuple(contatos))
        self.pecas = list(pecas)              # W.8: sólidos só de vista (ancoragens da protendida), fora da colisão
        self.nos = list(nos)                  # (nome, mínimo, máximo) das caixas dos nós
        self.secoes: list[tuple[str, int, float]] = []      # (nome, eixo, posição m) das seções criadas
        linha = QHBoxLayout(self)
        linha.setContentsMargins(0, 0, 0, 0)
        divisor = QSplitter(Qt.Orientation.Horizontal, self)
        linha.addWidget(divisor)
        self.vista = Vista3D(self)
        for acao in (self.vista.acao_em_janela, self.vista.separador_em_janela, self.vista.acao_menu_em_janela):
            acao.setVisible(False)
        self.vista.elementoClicado.connect(self._clicado)
        if hasattr(self.vista.renderer, "definir_realista"):   # aço com brilho e luz de estúdio (23/11/2026)
            self.vista.renderer.definir_realista(True)
            # 27/11/2026 (Eng. Rodrigo): o clique e a pré-seleção atravessam o concreto translúcido até a barra
            self.vista.renderer.tipos_sem_escolha = frozenset({cn.TIPO_HOSPEDEIRO})
            self.vista.ligar_preselecao(True)
        divisor.addWidget(self.vista)

        painel = QWidget(divisor)
        painel.setObjectName("menuAvisosColisao")
        coluna = QVBoxLayout(painel)
        coluna.addWidget(self._painel_visualizacao())
        coluna.addWidget(self._painel_propriedades())
        titulo_lista = QLabel("Avisos de colisão")
        titulo_lista.setObjectName("tituloAvisosColisao")
        titulo_lista.setStyleSheet("font-weight:600;")
        coluna.addWidget(titulo_lista)
        self.filtro_classe = QComboBox()
        self.filtro_classe.setObjectName("filtroClasseColisao")
        for chave, texto in CLASSES:
            self.filtro_classe.addItem(texto, chave)
        self.filtro_classe.currentIndexChanged.connect(self._preencher)
        coluna.addWidget(self.filtro_classe)
        self.filtro_elemento = QComboBox()
        self.filtro_elemento.setObjectName("filtroElementoColisao")
        self.filtro_elemento.currentIndexChanged.connect(self._preencher)
        coluna.addWidget(self.filtro_elemento)
        # D-382: o alerta leve do cobrimento pelo envolvente sai em toda barra no cobrimento nominal exato; fica na
        # sessão, mas a lista e o 3D só o mostram a pedido
        self.mostrar_leves = QCheckBox("Mostrar alertas leves")
        self.mostrar_leves.setObjectName("mostrarLevesColisao")
        self.mostrar_leves.setToolTip("Alertas de severidade leve (cobrimento pelo diâmetro envolvente, concretagem)")
        self.mostrar_leves.toggled.connect(lambda _l: self._carregar())
        coluna.addWidget(self.mostrar_leves)
        self.lista = QListWidget()
        self.lista.setObjectName("listaColisoes")
        self.lista.setWordWrap(True)
        self.lista.currentRowChanged.connect(self._item_escolhido)
        self.lista.itemDoubleClicked.connect(lambda _i: self.ir_para_colisao())
        coluna.addWidget(self.lista, 1)
        self.proposta = QLabel("")
        self.proposta.setObjectName("propostaColisao")
        self.proposta.setWordWrap(True)
        coluna.addWidget(self.proposta)
        botoes = QHBoxLayout()
        self.botao_ir = QPushButton("Ir para colisão")
        self.botao_ir.setObjectName("irParaColisao")
        self.botao_ir.setToolTip("Leva a câmera ao ponto do aviso, com a caixa de corte em volta")
        self.botao_ir.clicked.connect(self.ir_para_colisao)
        self.botao_aceitar = QPushButton("Aceitar")
        self.botao_aceitar.setObjectName("aceitarColisao")
        self.botao_aceitar.setToolTip("Aplica a proposta como comando (com desfazer) e verifica de novo")
        self.botao_aceitar.clicked.connect(self.aceitar)
        self.botao_recusar = QPushButton("Recusar")
        self.botao_recusar.setObjectName("recusarColisao")
        self.botao_recusar.clicked.connect(self.recusar)
        self.botao_desfazer = QPushButton("Desfazer")
        self.botao_desfazer.setObjectName("desfazerColisao")
        self.botao_desfazer.clicked.connect(self.desfazer)
        self.botao_desfazer.setVisible(aplicar is None)         # no editor, o desfazer é o do documento
        for b in (self.botao_ir, self.botao_aceitar, self.botao_recusar, self.botao_desfazer):
            botoes.addWidget(b)
        coluna.addLayout(botoes)
        self.botao_mostrar = QPushButton("Mostrar tudo")
        self.botao_mostrar.setObjectName("mostrarTudoColisao")
        self.botao_mostrar.setToolTip("Tira a caixa de corte e enquadra todas as barras")
        self.botao_mostrar.clicked.connect(self.mostrar_tudo)
        coluna.addWidget(self.botao_mostrar)
        divisor.addWidget(painel)
        divisor.setSizes([900, 340])
        self._visiveis: list[int] = []        # índice em sessao.pendentes() de cada linha da lista
        self._carregar(enquadrar=True)
        self.resize(1240, 780)

    # --- conteúdo --------------------------------------------------------------------------------------------------
    def _mostra(self, item) -> bool:
        return self.mostrar_leves.isChecked() or getattr(item, "severidade", "grave") != "leve"

    def _carregar(self, enquadrar: bool = False) -> None:
        pend = self.sessao.pendentes()
        marcados = [(k, i) for k, (i, _p) in enumerate(pend) if self._mostra(i)]
        solidos = self.solidos_da_vista()
        for k, item in marcados:                     # o marcador guarda o índice em pendentes()
            m = cn.solidos((), (), [item])[0]
            solidos.append(replace(m, id=f"{cn.PREFIXO_COLISAO}{k}", elemento_id=f"{cn.PREFIXO_COLISAO}{k}"))
        self.vista.cena.carregar_solidos(solidos)
        if hasattr(self.vista.renderer, "definir_sombra"):
            self.vista.renderer.definir_sombra(self.camadas_da_sombra(solidos) if self.detalhe_bim() else ())
        self._anotacoes_bim()
        elementos = sorted({b.elemento for b in self.sessao.barras if b.elemento})
        atual = self.filtro_elemento.currentData()
        self.filtro_elemento.blockSignals(True)
        self.filtro_elemento.clear()
        self.filtro_elemento.addItem("Todos os elementos", "")
        for e in elementos:
            self.filtro_elemento.addItem(e, e)
        k = self.filtro_elemento.findData(atual) if atual else 0
        self.filtro_elemento.setCurrentIndex(max(k, 0))
        self.filtro_elemento.blockSignals(False)
        self.filtro_elemento.setVisible(bool(elementos))
        self._preencher()
        if enquadrar:
            self.vista.enquadrar()
        else:
            self.vista.desenhar()

    # --- propriedades da barra escolhida (Eng. Rodrigo, 27/11/2026) -------------------------------------------------
    def _painel_propriedades(self) -> QWidget:
        caixa = QGroupBox("Propriedades da barra")
        caixa.setObjectName("propriedadesBarra3d")
        linha = QVBoxLayout(caixa)
        self.propriedades = QLabel()
        self.propriedades.setObjectName("textoPropriedadesBarra3d")
        self.propriedades.setWordWrap(True)
        self.propriedades.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        linha.addWidget(self.propriedades)
        self._mostrar_propriedades([])
        return caixa

    def _mostrar_propriedades(self, ids) -> None:
        por_id = {b.id: b for b in self.sessao.barras}
        barras = [por_id[i] for i in ids if i in por_id]
        if not barras:
            self.propriedades.setText("<i>Clique numa barra para ver as propriedades dela "
                                      "(Ctrl + clique soma à seleção).</i>")
            return
        if len({(b.marca, b.elemento) for b in barras}) == 1 and barras[0].marca is not None or len(barras) == 1:
            # uma posição (a barra clicada, ou a distribuição toda que o editor devolve): as propriedades da barra
            # clicada e, havendo várias, a quantidade e os totais
            b = next((x for x in barras if x.id == getattr(self, "_clicada", None)), barras[0])
            linhas = list(pp.propriedades(b))
            if len(barras) > 1:
                n, comp, kg = pp.resumo(barras)
                linhas += [("Selecionadas", str(n)), ("Comprimento total", f"{comp:.3f} m".replace(".", ",")),
                           ("Peso total", f"{kg:.2f} kg".replace(".", ","))]
            linhas.append(("Iguais na vista", str(pp.iguais(b, self.sessao.barras))))
        else:
            n, comp, kg = pp.resumo(barras)
            posicoes = sorted({b.marca for b in barras if b.marca is not None})
            linhas = [("Barras", str(n)),
                      ("Posições", ", ".join(f"N{m}" for m in posicoes) or "—"),
                      ("Comprimento total", f"{comp:.3f} m".replace(".", ",")),
                      ("Peso total", f"{kg:.2f} kg".replace(".", ","))]
        self.propriedades.setText("<table cellspacing='0' cellpadding='2'>" + "".join(
            f"<tr><td style='color:#666;padding-right:10px'>{r}</td><td><b>{v}</b></td></tr>" for r, v in linhas)
            + "</table>")

    # --- visualização (frente «Detalhe de armadura em 3D», pedidos do Eng. Rodrigo de 23/11/2026) -----------------
    def _fundo_mudou(self, escuro: bool) -> None:
        """No escuro, o concreto translúcido claro virava névoa sobre as barras: concreto escuro e seleção branca
        (o azul da seleção se confundia com o ø6,3)."""
        self.vista.renderer.cor_selecao = COR_SELECAO_ESCURO if escuro else None
        self.vista.renderer.definir_selecao(self.vista.renderer.selecao)
        self.vista.definir_fundo_escuro(escuro)
        self._carregar()

    def _cor_mudou(self, _i=None) -> None:
        # no Detalhe BIM o fundo fica claro (o estilo é o fundo branco da referência)
        self.fundo_escuro.setChecked(self.cor.currentData() == "bitola" and not self.detalhe_bim())
        self._carregar()

    def _painel_visualizacao(self) -> QWidget:
        caixa = QGroupBox("Visualização")
        caixa.setObjectName("visualizacaoArmaduras3d")
        externo = QVBoxLayout(caixa)
        topo = QGridLayout()                  # estilo e peças opacas, acima do resto
        g = QGridLayout()
        externo.addLayout(topo)
        externo.addLayout(g)
        g.addWidget(QLabel("Modo"), 0, 0)
        self.modo = QComboBox()
        self.modo.setObjectName("modoVista3d")
        for chave, texto in (("completa", "Completa"), ("parcial", "Parcial (caixa no terço do meio)"),
                             ("nos", "Nós")):
            self.modo.addItem(texto, chave)
        self.modo.setItemData(2, "Os nós (apoios) do elemento, um de cada vez", Qt.ItemDataRole.ToolTipRole)
        self.modo.currentIndexChanged.connect(self._modo_mudou)
        g.addWidget(self.modo, 0, 1, 1, 2)
        self.escolha_no = QComboBox()
        self.escolha_no.setObjectName("noVista3d")
        for nome, _a, _b in self.nos:
            self.escolha_no.addItem(nome)
        self.escolha_no.currentIndexChanged.connect(lambda _i: self._modo_mudou())
        self.escolha_no.setVisible(False)
        g.addWidget(self.escolha_no, 1, 1, 1, 2)
        if not self.nos:
            self.modo.model().item(2).setEnabled(False)
        rotulo_estilo = QLabel("Estilo")
        self.estilo = QComboBox()
        self.estilo.setObjectName("estiloVista3d")
        for chave, texto in ESTILOS:
            self.estilo.addItem(texto, chave)
        self.estilo.setToolTip("Estilo: Padrão (o de sempre) ou Detalhe BIM (fundo branco, ferros em cores vivas pela "
                               "função, concreto translúcido ou opaco peça a peça e sombra no chão). Volta a qualquer "
                               "momento.")
        self.estilo.currentIndexChanged.connect(self._estilo_mudou)
        g.addWidget(QLabel("Cor"), 2, 0)
        self.cor = QComboBox()
        self.cor.setObjectName("corVista3d")
        self.cor.addItem("Realista (aço)", "aco")
        self.cor.addItem("Por bitola", "bitola")
        self.cor.currentIndexChanged.connect(self._cor_mudou)
        g.addWidget(self.cor, 2, 1, 1, 2)
        self.cor.insertItem(1, "Pela função", "funcao")
        self.cor.setItemData(1, "Longitudinal em vermelho, estribos e transversais em verde-azulado",
                             Qt.ItemDataRole.ToolTipRole)
        self.legenda = QLabel("")
        self.legenda.setObjectName("legendaBitolas")
        self.legenda.setWordWrap(True)
        self.legenda.setVisible(False)
        g.addWidget(self.legenda, 3, 0, 1, 2)
        # 27/11/2026 (Eng. Rodrigo: «contraste maior ao ver as barras coloridas»): fundo escuro, ligado sozinho ao
        # passar para a cor por bitola (as cores vivas saltam no escuro, como a tela dos editores); desligável
        self.fundo_escuro = QCheckBox("Fundo escuro")
        self.fundo_escuro.setObjectName("fundoEscuroVista3d")
        self.fundo_escuro.toggled.connect(self._fundo_mudou)
        g.addWidget(self.fundo_escuro, 3, 2)
        # o estilo fica na primeira linha da grade, acima do modo
        topo.addWidget(rotulo_estilo, 0, 0)
        topo.addWidget(self.estilo, 0, 1)
        topo.setColumnStretch(1, 1)
        # Detalhe BIM: cada peça de concreto translúcida ou opaca (fundações opacas de início, como na referência)
        self.opacas = QListWidget()
        self.opacas.setObjectName("pecasOpacas3d")
        self.opacas.setToolTip("Peças de concreto opacas no estilo Detalhe BIM (as outras ficam translúcidas, com a "
                               "opacidade da barra do concreto)")
        for h in self.sessao.hospedeiros:
            item = QListWidgetItem(h.id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if getattr(h, "papel", "") == "fundacao"
                               else Qt.CheckState.Unchecked)
            self.opacas.addItem(item)
        self.opacas.itemChanged.connect(lambda _i: self._carregar())
        self.opacas.setMaximumHeight(90)
        self.rotulo_opacas = QLabel("Peças opacas")
        topo.addWidget(self.rotulo_opacas, 1, 0)
        topo.addWidget(self.opacas, 1, 1)
        self.rotulo_opacas.setVisible(False)
        self.opacas.setVisible(False)
        # chamadas «ø@esp» e cotas presas ao modelo (01/12/2026), em Romans; só no Detalhe BIM, ligadas de início
        anot = QHBoxLayout()
        self.ver_chamadas = QCheckBox("Chamadas")
        self.ver_chamadas.setObjectName("chamadasBim3d")
        self.ver_chamadas.setToolTip("Chamadas das posições (quantidade, N, bitola e espaçamento: «40 N3 ø6,3 c/15»)")
        self.ver_cotas = QCheckBox("Cotas")
        self.ver_cotas.setObjectName("cotasBim3d")
        self.ver_cotas.setToolTip("Cotas das peças de concreto (cm), presas ao modelo")
        self.botao_prancha = QPushButton("Enviar à prancha")
        self.botao_prancha.setObjectName("enviarPrancha3d")
        self.botao_prancha.setToolTip("Leva esta vista, em alta resolução, à prancha do detalhe 2D, ao lado dele, com "
                                      "título e escala gráfica (desfazer pelo editor)")
        self.botao_prancha.clicked.connect(self.enviar_a_prancha)
        for c in (self.ver_chamadas, self.ver_cotas):
            c.setChecked(True)
            c.toggled.connect(lambda _l: self._anotacoes_bim())
            anot.addWidget(c)
        anot.addStretch(1)
        anot.addWidget(self.botao_prancha)
        self.linha_anotacoes = QWidget()
        self.linha_anotacoes.setLayout(anot)
        anot.setContentsMargins(0, 0, 0, 0)
        topo.addWidget(self.linha_anotacoes, 2, 0, 1, 2)
        self.linha_anotacoes.setVisible(False)
        # visível e transparência por grupo
        self.grupos_vista: dict[str, tuple[QCheckBox, QSlider]] = {}
        tem_ativa = any(b.uso == "cordoalha" for b in self.sessao.barras) or bool(self.pecas)
        linha = 4
        for chave, texto, opac in (("concreto", "Concreto", 25), ("passiva", "Armadura", 100),
                                   ("ativa", "Armadura ativa", 100)):
            if chave == "ativa" and not tem_ativa:
                continue
            ver = QCheckBox(texto)
            ver.setObjectName(f"ver_{chave}")
            ver.setChecked(True)
            ver.toggled.connect(lambda _l: self._carregar())
            barra = QSlider(Qt.Orientation.Horizontal)
            barra.setObjectName(f"opacidade_{chave}")
            barra.setRange(5, 100)
            barra.setValue(opac)
            barra.setToolTip("Opacidade (%)")
            barra.valueChanged.connect(lambda _v: self._carregar())
            g.addWidget(ver, linha, 0)
            g.addWidget(barra, linha, 1, 1, 2)
            self.grupos_vista[chave] = (ver, barra)
            linha += 1
        # seções, elevação e caixa de vista
        self.pos_secao = QDoubleSpinBox()
        self.pos_secao.setObjectName("posicaoSecao3d")
        self.pos_secao.setDecimals(2)
        self.pos_secao.setSuffix(" m")
        self.pos_secao.setRange(-1e4, 1e4)
        self.pos_secao.setToolTip("Posição da seção ao longo do eixo do elemento")
        nova = QPushButton("Criar seção")
        nova.setObjectName("criarSecao3d")
        nova.setToolTip("Corta uma fatia do elemento na posição dada e olha de frente para ela")
        nova.clicked.connect(lambda: self.criar_secao(self.pos_secao.value()))
        g.addWidget(nova, linha, 0)
        g.addWidget(self.pos_secao, linha, 1, 1, 2)
        linha += 1
        self.lista_secoes = QComboBox()
        self.lista_secoes.setObjectName("secoes3d")
        self.lista_secoes.setPlaceholderText("Seções criadas")
        self.lista_secoes.activated.connect(lambda k: self.ir_para_secao(k))
        g.addWidget(self.lista_secoes, linha, 0, 1, 3)
        linha += 1
        elev = QPushButton("Elevação")
        elev.setObjectName("elevacao3d")
        elev.setToolTip("Corta no meio da largura e olha de frente, na projeção ortogonal")
        elev.clicked.connect(self.elevacao)
        self.botao_caixa = QPushButton("Caixa de vista")
        self.botao_caixa.setObjectName("caixaVista3d")
        self.botao_caixa.setCheckable(True)
        self.botao_caixa.setToolTip("Caixa em volta do elemento; arraste as faces para mostrar só o trecho de dentro")
        self.botao_caixa.toggled.connect(self.caixa_de_vista)
        iso = QPushButton("Isométrica")
        iso.setObjectName("isometrica3d")
        iso.clicked.connect(self.isometrica)
        g.addWidget(elev, linha, 0)
        g.addWidget(self.botao_caixa, linha, 1)
        g.addWidget(iso, linha, 2)
        linha += 1
        self.botao_enquadrar = QPushButton("Enquadrar")         # Eng. Rodrigo, 23/11/2026
        self.botao_enquadrar.setObjectName("enquadrar3d")
        self.botao_enquadrar.setToolTip("Enquadra o que está visível, sem mudar a direção da vista")
        self.botao_enquadrar.clicked.connect(self.enquadrar)
        g.addWidget(self.botao_enquadrar, linha, 0, 1, 3)
        linha += 1
        self.botao_renderizar = QPushButton("Renderizar…")       # ray tracing (30/11/2026)
        self.botao_renderizar.setObjectName("renderizar3d")
        from estructo_ui.tema.qt import icone
        self.botao_renderizar.setIcon(icone("renderizar"))
        self.botao_renderizar.setToolTip("Renderizar: imagem foto-realista da vista atual por ray tracing (luz e "
                                         "sombras reais, concreto translúcido como na vista), com presets de estilo; "
                                         "grava em PNG")
        self.botao_renderizar.clicked.connect(self.renderizar)
        g.addWidget(self.botao_renderizar, linha, 0, 1, 3)
        linha += 1
        if self.janela_cortina and self._deslocar is not None:
            self._caixa_deslizante(g, linha)
        return caixa

    def _caixa_deslizante(self, g: QGridLayout, linha: int) -> None:
        """A caixa deslizante da cortina: o pedaço de `comprimento` m anda ao longo dela no passo das estacas; ao soltar
        a barra, as peças do pedaço novo entram e são verificadas de novo."""
        j = self.janela_cortina
        passos = max(0, int(round((j["total"] - j["comprimento"]) / j["passo"])))
        self.deslizante = QSlider(Qt.Orientation.Horizontal)
        self.deslizante.setObjectName("caixaDeslizanteCortina")
        self.deslizante.setRange(0, passos)
        self.deslizante.setValue(int(round(j["inicio"] / j["passo"])))
        self.deslizante.setToolTip(f"Desloca o trecho de {j['comprimento']:.2f} m ao longo da cortina, no espaçamento "
                                   "das estacas".replace(".", ","))
        self.rotulo_janela = QLabel("")
        self.rotulo_janela.setObjectName("rotuloCaixaDeslizante")
        self._rotular_janela(self.deslizante.value())
        self.deslizante.valueChanged.connect(self._rotular_janela)
        self.deslizante.sliderReleased.connect(self._deslocar_agora)
        self.deslizante.valueChanged.connect(lambda _v: None if self.deslizante.isSliderDown()
                                             else self._deslocar_agora())
        g.addWidget(QLabel("Trecho"), linha, 0)
        g.addWidget(self.deslizante, linha, 1, 1, 2)
        g.addWidget(self.rotulo_janela, linha + 1, 0, 1, 3)
        self.deslizante.setEnabled(passos > 0)

    def _inicio_do_valor(self, v: int) -> float:
        j = self.janela_cortina
        return min(v * j["passo"], j["total"] - j["comprimento"])

    def _rotular_janela(self, v: int) -> None:
        j = self.janela_cortina
        x0 = self._inicio_do_valor(v)
        texto = f"De {x0:.2f} a {x0 + j['comprimento']:.2f} m, de {j['total']:.2f} m da cortina"
        self.rotulo_janela.setText(texto.replace(".", ","))

    def _deslocar_agora(self) -> None:
        x0 = self._inicio_do_valor(self.deslizante.value())
        if abs(x0 - self.janela_cortina["inicio"]) < 1e-9:
            return
        self.janela_cortina["inicio"] = x0
        barras, hosp, contatos, pecas = self._deslocar(x0)
        self.recarregar(barras, hosp, contatos, pecas)
        self.vista.enquadrar()

    def enquadrar(self) -> None:
        self.vista.enquadrar()

    def _visivel(self, chave: str) -> bool:
        par = self.grupos_vista.get(chave)
        return par is None or par[0].isChecked()

    def _opacidade(self, chave: str, padrao: float) -> float:
        par = self.grupos_vista.get(chave)
        return padrao if par is None else par[1].value() / 100.0

    def solidos_da_vista(self) -> list:
        """Os sólidos com os grupos ligados (concreto, armadura, armadura ativa), a cor escolhida e a opacidade de
        cada grupo."""
        barras = self.sessao.barras
        ativas = {b.id for b in barras if b.uso == "cordoalha"}
        por_bitola = self.cor.currentData() == "bitola"
        if hasattr(self.vista.renderer, "definir_cores_vivas"):
            self.vista.renderer.definir_cores_vivas(por_bitola)
        saida = []
        op_p, op_a = self._opacidade("passiva", 1.0), self._opacidade("ativa", 1.0)
        for b, x in zip(barras, cn.solidos(barras)):
            if b.id in ativas:
                if not self._visivel("ativa"):
                    continue
                from estructo.protensao.ancoragem_3d import COR_CAPA     # W.8a: capa de PEAD azul do VigaCalc
                saida.append(replace(x, cor=cn.cor_da_bitola(b.bitola) if por_bitola else COR_CAPA, opacidade=op_a))
                continue
            if not self._visivel("passiva"):
                continue
            saida.append(replace(x, cor=self._cor_da_barra(b), opacidade=op_p))
        if self._visivel("concreto"):
            op_c = self._opacidade("concreto", cn.OPACIDADE_HOSPEDEIRO)
            escuro = self.fundo_escuro.isChecked()
            if self.detalhe_bim():
                opacas = self.pecas_opacas()
                for h, x in zip(self.sessao.hospedeiros, cn.solidos((), self.sessao.hospedeiros)):
                    if x.cor != cn.COR_HOSPEDEIRO:                  # enchimento e pré-moldado: cor e opacidade próprias
                        saida.append(x)
                    elif h.id in opacas:
                        saida.append(replace(x, opacidade=1.0, cor=COR_CONCRETO_OPACO_BIM))
                    else:
                        saida.append(replace(x, opacidade=min(op_c, 0.999), cor=COR_CONCRETO_BIM))
            else:
                saida += [replace(x, opacidade=op_c, **({"cor": COR_CONCRETO_ESCURO}
                                                        if escuro and x.cor == cn.COR_HOSPEDEIRO else {}))
                          for x in cn.solidos((), self.sessao.hospedeiros)]
        if self._visivel("ativa"):
            saida += [replace(x, opacidade=min(x.opacidade, op_a)) for x in self.pecas]
        self.legenda.setVisible(por_bitola)
        if por_bitola:
            self.legenda.setText("  ".join(
                f"<span style='color:rgb({int(c[0] * 255)},{int(c[1] * 255)},{int(c[2] * 255)})'>■</span>"
                f" ø{phi:g}".replace(".", ",") for phi, c in cn.legenda_bitolas(barras)))
        return saida

    # --- estilo «Detalhe BIM» (Eng. Rodrigo, 30/11/2026) ------------------------------------------------------------
    def detalhe_bim(self) -> bool:
        return self.estilo.currentData() == "bim"

    def pecas_opacas(self) -> set[str]:
        return {self.opacas.item(k).text() for k in range(self.opacas.count())
                if self.opacas.item(k).checkState() == Qt.CheckState.Checked}

    def _cor_da_barra(self, b) -> tuple:
        modo = self.cor.currentData()
        if modo == "bitola":
            return cn.cor_da_bitola(b.bitola)
        if modo == "funcao":
            return COR_LONGITUDINAL_BIM if b.papel == "longitudinal" else COR_ESTRIBO_BIM
        return cn.COR_ACO

    def _estilo_mudou(self, _i=None) -> None:
        bim = self.detalhe_bim()
        self.rotulo_opacas.setVisible(bim)
        self.opacas.setVisible(bim)
        self.linha_anotacoes.setVisible(bim)
        # o Detalhe BIM chega com os ferros pela função e o fundo claro; voltar ao Padrão devolve a cor realista
        self.cor.blockSignals(True)
        self.cor.setCurrentIndex(self.cor.findData("funcao" if bim else "aco"))
        self.cor.blockSignals(False)
        self.fundo_escuro.blockSignals(True)
        self.fundo_escuro.setChecked(False)
        self.fundo_escuro.blockSignals(False)
        self.vista.renderer.cor_selecao = None
        self.vista.definir_fundo_escuro(False)
        if hasattr(self.vista.renderer, "definir_detalhe_bim"):
            self.vista.renderer.definir_detalhe_bim(bim)
        self._carregar()

    def renderizar(self):
        """A janela «Renderizar» com os sólidos e a câmera desta vista (ray tracing, 30/11/2026)."""
        from estructo_ui.vista3d.renderizar import DialogoRenderizar
        d = DialogoRenderizar(self, self.vista.cena.mostrados(), self.vista.renderer.camera())
        d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        d.show()
        self.dialogo_render = d
        return d

    def _anotacoes_bim(self) -> None:
        """Chamadas e cotas do Detalhe BIM (estructo.colisao.anotacoes3d), por cima da vista; fora do estilo, nada."""
        from estructo.colisao import anotacoes3d as an
        if getattr(self, "camada_bim", None) is None:
            if not hasattr(self.vista.renderer, "ren"):
                return
            from estructo_ui.vista3d.anotacoes_bim import CamadaAnotacoesBIM
            self.camada_bim = CamadaAnotacoesBIM(self.vista.renderer)
        bim = self.detalhe_bim()
        barras = self.sessao.barras if bim and self._visivel("passiva") else []
        pecas = self.sessao.hospedeiros if bim and self._visivel("concreto") else []
        pts = [p for b in self.sessao.barras for p in b.pontos]
        for h in self.sessao.hospedeiros:
            if hasattr(h, "contorno"):
                pts += [h.global_((u, v, w)) for u, v in h.contorno for w in (0.0, h.comprimento)]
        caixa = (tuple(min(p[k] for p in pts) for k in range(3)), tuple(max(p[k] for p in pts) for k in range(3))) \
            if pts else None
        self.camada_bim.definir(an.chamadas(barras) if self.ver_chamadas.isChecked() else [],
                                an.cotas(pecas) if self.ver_cotas.isChecked() else [], caixa)
        self.vista.desenhar()

    # --- detalhe 3D na prancha (01/12/2026) --------------------------------------------------------------------------
    enviar_detalhe = None       # (jpeg, largura px, altura px, largura da vista em m, nome) → aviso; quem abre liga

    def imagem_alta(self, fator: int = 3):
        """A vista em projeção paralela, `fator` vezes a resolução da tela (traços e textos das anotações na mesma
        proporção): (QImage, largura da vista em m no plano da câmera)."""
        from vtkmodules.vtkFiltersHybrid import vtkRenderLargeImage
        ren = self.vista.renderer
        cam = ren.ren.GetActiveCamera()
        paralela = bool(cam.GetParallelProjection())
        if not paralela:                   # escala gráfica só vale na projeção paralela: mantém o enquadramento
            import math
            d = cam.GetDistance()
            cam.SetParallelScale(d * math.tan(math.radians(cam.GetViewAngle()) / 2))
            cam.ParallelProjectionOn()
        camada = getattr(self, "camada_bim", None)
        try:
            ren.janela.Render()
            w, h = ren.janela.GetSize()
            linhas, textos = camada.tracos() if camada is not None else ([], [])
            if camada is not None:             # as anotações saem por cima, pintadas na imagem grande (sem ladrilhos)
                camada.oculta = True
            # só o modelo: o cubo de navegação e outras camadas (renderers à parte) se repetiriam em cada ladrilho
            outros = [r for r in _renderers(ren.janela) if r is not ren.ren and r.GetDraw()]
            for r in outros:
                r.DrawOff()
            grande = vtkRenderLargeImage()
            grande.SetInput(ren.ren)
            grande.SetMagnification(int(fator))
            grande.Update()
            img = _qimage(grande.GetOutput())
            largura_m = 2.0 * cam.GetParallelScale() * w / max(h, 1)
            if linhas or textos:
                from estructo_ui.vista3d.anotacoes_bim import pintar
                pintar(img, linhas, textos, float(img.width()) / max(w, 1), h)
        finally:
            for r in locals().get("outros", ()):
                r.DrawOn()
            if camada is not None:
                camada.oculta = False
            if not paralela:
                cam.ParallelProjectionOff()
            ren.janela.Render()
        return img, largura_m

    def enviar_a_prancha(self) -> str | None:
        from PySide6.QtCore import QBuffer, QIODevice
        if self.enviar_detalhe is None:
            self._aviso("Enviar à prancha: abra os ferros em 3D pelo detalhe do elemento (editor da prancha).")
            return None
        img, largura_m = self.imagem_alta()
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buf, "JPG", 92)
        try:
            aviso = self.enviar_detalhe(bytes(buf.data()), img.width(), img.height(), largura_m,
                                        self.windowTitle().split(" • ")[-1])
        except ValueError as erro:
            aviso = f"Enviar à prancha: {erro}"
        self._aviso(aviso)
        return aviso

    def _aviso(self, texto: str) -> None:
        self.proposta.setText(texto)

    def camadas_da_sombra(self, solidos) -> list:
        """Sombra no chão do Detalhe BIM: os sólidos projetados pelo sol no plano da cota mais baixa (estructo.geometria
        .sombra); o concreto translúcido numa camada mais clara por baixo, os opacos e os ferros por cima."""
        import numpy as np
        from estructo.geometria.sombra import direcao_sol, projetar
        malhas = [x for x in solidos if getattr(x, "vertices", ()) and not x.id.startswith(cn.PREFIXO_COLISAO)]
        if not malhas:
            return []
        z0 = min(x.z0 for x in malhas)
        if not any(getattr(h, "papel", "") == "fundacao" for h in self.sessao.hospedeiros):
            z0 -= FOLGA_CHAO_BIM
        sol = direcao_sol()
        camadas = []
        for translucida, cor in ((True, COR_SOMBRA_TRANSLUCIDA_BIM), (False, COR_SOMBRA_BIM)):
            vs, ts, n = [], [], 0
            for x in malhas:
                if (x.opacidade < 1.0) != translucida:
                    continue
                v = projetar(x.vertices, sol, z0)
                vs.append(v)
                ts.append(np.asarray(x.triangulos, dtype=np.int64) + n)
                n += len(v)
            if vs:
                camadas.append((np.vstack(vs), np.vstack(ts), cor))
        return camadas

    def _eixos(self) -> tuple[int, tuple, tuple]:
        """(eixo principal, mínimo, máximo) da caixa das barras: o eixo mais longo é o do elemento."""
        pts = [p for b in self.sessao.barras for p in b.pontos] or [(0.0, 0.0, 0.0)]
        mn = tuple(min(p[i] for p in pts) for i in range(3))
        mx = tuple(max(p[i] for p in pts) for i in range(3))
        i = max(range(3), key=lambda k: mx[k] - mn[k])
        return i, mn, mx

    def _modo_mudou(self) -> None:
        modo = self.modo.currentData()
        self.escolha_no.setVisible(modo == "nos")
        i, mn, mx = self._eixos()
        folga = 0.05
        if modo == "parcial":
            a = [c - folga for c in mn]
            b = [c + folga for c in mx]
            t = (mx[i] - mn[i]) / 3.0
            a[i], b[i] = mn[i] + t, mx[i] - t
            self.vista.ajustar_caixa_corte(tuple(a), tuple(b))
        elif modo == "nos" and self.nos:
            _nome, a, b = self.nos[max(0, self.escolha_no.currentIndex())]
            self.vista.ajustar_caixa_corte(a, b)
            self.vista.enquadrar()
        else:
            self.mostrar_tudo()

    def criar_secao(self, posicao: float, espessura: float = 0.04) -> str:
        """Seção numa posição (m) do eixo do elemento: uma fatia de `espessura` vista de frente, na ortogonal."""
        i, _mn, _mx = self._eixos()
        nome = f"S{len(self.secoes) + 1}"
        self.secoes.append((nome, i, float(posicao)))
        self.lista_secoes.addItem(f"{nome}: {'XYZ'[i]} = {posicao:.2f} m".replace(".", ","))
        self.lista_secoes.setCurrentIndex(len(self.secoes) - 1)
        self.ir_para_secao(len(self.secoes) - 1, espessura)
        return nome

    def ir_para_secao(self, k: int, espessura: float = 0.04) -> None:
        if not (0 <= k < len(self.secoes)):
            return
        _nome, i, x = self.secoes[k]
        _i, mn, mx = self._eixos()
        a = [c - 0.1 for c in mn]
        b = [c + 0.1 for c in mx]
        a[i], b[i] = x - espessura / 2.0, x + espessura / 2.0
        self.vista.ajustar_caixa_corte(tuple(a), tuple(b))
        self.vista.vista_padrao(("direita", "tras", "topo")[i])
        self._enquadrar_caixa(tuple(a), tuple(b), i)

    def _enquadrar_caixa(self, a, b, i: int) -> None:
        """Câmera ortogonal olhando ao longo do eixo `i`, enquadrando a caixa (a, b) com 20 % de folga."""
        from dataclasses import replace as _rep
        cam = self.vista.cena.camera
        alvo = tuple((a[k] + b[k]) / 2.0 for k in range(3))
        d = [0.0, 0.0, 0.0]
        d[i] = 1.0
        dist = 3.0 * max(b[k] - a[k] for k in range(3))
        lados = [b[k] - a[k] for k in range(3) if k != i]
        pos = tuple(alvo[k] + dist * d[k] for k in range(3))
        cima = (0.0, 1.0, 0.0) if i == 2 else (0.0, 0.0, 1.0)
        cam = _rep(cam, alvo=alvo, posicao=pos, cima=cima, ortogonal=True, escala_ortogonal=1.2 * max(lados))
        self.vista.cena.camera = cam
        self.vista.renderer.definir_camera(cam)
        self.vista.desenhar()

    def elevacao(self) -> None:
        """Corte no meio da largura (o lado de trás fica) e a vista de frente, ortogonal."""
        i, mn, mx = self._eixos()
        self.botao_caixa.blockSignals(True)
        self.botao_caixa.setChecked(False)
        self.botao_caixa.blockSignals(False)
        if self.vista.caixa_corte.isChecked():
            self.vista.caixa_corte.setChecked(False)
        meio = tuple((mn[k] + mx[k]) / 2.0 for k in range(3))
        if i == 1:                                     # elemento ao longo de Y: olha de +X, fica o lado −X
            self.vista.cena.cortar(PlanoCorte(meio, (-1.0, 0.0, 0.0)))
            self.vista.vista_padrao("direita")
        else:                                          # ao longo de X ou de Z: olha de −Y, fica o lado +Y
            self.vista.cena.cortar(PlanoCorte(meio, (0.0, 1.0, 0.0)))
            self.vista.vista_padrao("frente")

    def caixa_de_vista(self, ligada: bool) -> None:
        self.vista.definir_caixa_corte(ligada)
        if ligada and not self.vista.caixa_corte.isChecked():
            self.vista.caixa_corte.blockSignals(True)
            self.vista.caixa_corte.setChecked(True)
            self.vista.caixa_corte.blockSignals(False)

    def isometrica(self) -> None:
        self.vista.vista_padrao("iso")

    def recarregar(self, barras, hospedeiros=None, contatos=None, pecas=None) -> None:
        """Barras novas (o documento mudou): verifica de novo; os recusados continuam recusados."""
        if pecas is not None:
            self.pecas = list(pecas)
        recusados = set(self.sessao.recusados)
        hosp = self.sessao.hospedeiros if hospedeiros is None else list(hospedeiros)
        cont = self.sessao.contatos if contatos is None else tuple(contatos)
        self.sessao = pr.SessaoColisao(list(barras), hosp, cont, recusados=recusados)
        self._carregar()

    def _preencher(self) -> None:
        classe, elemento = self.filtro_classe.currentData() or None, self.filtro_elemento.currentData() or None
        todos = self.sessao.pendentes()
        filtrados = {id(i) for i, _p in self.sessao.pendentes(classe, elemento)}
        self._visiveis = [k for k, (i, _p) in enumerate(todos) if id(i) in filtrados and self._mostra(i)]
        self.lista.blockSignals(True)
        self.lista.clear()
        for k in self._visiveis:
            QListWidgetItem(_rotulo(todos[k][0]), self.lista)
        self.lista.blockSignals(False)
        vazio = not self._visiveis
        if vazio:
            leves = sum(1 for i, _p in todos if not self._mostra(i))
            self.proposta.setText("Nenhum aviso de colisão." if not todos else
                                  f"Nenhum aviso neste filtro ({leves} alerta(s) leve(s) oculto(s))." if leves else
                                  "Nenhum aviso neste filtro.")
        for b in (self.botao_ir, self.botao_aceitar, self.botao_recusar):
            b.setEnabled(not vazio)
        self.botao_desfazer.setEnabled(bool(self.sessao.historico))
        if not vazio:
            self.lista.setCurrentRow(0)
            self._item_escolhido(0)

    def _atual(self) -> int | None:
        r = self.lista.currentRow()
        return self._visiveis[r] if 0 <= r < len(self._visiveis) else None

    def _item_escolhido(self, linha: int) -> None:
        if not (0 <= linha < len(self._visiveis)):
            return
        item, prop = self.sessao.pendentes()[self._visiveis[linha]]
        self.proposta.setText(f"Proposta: {prop.descricao}")
        self.botao_aceitar.setEnabled(bool(prop.mudancas) and not self.motivo_sem_aceitar)
        self.botao_aceitar.setToolTip(self.motivo_sem_aceitar or "Aplica a proposta como comando (com desfazer) e "
                                                                  "verifica de novo")

    # --- ações -----------------------------------------------------------------------------------------------------
    def ir_para_colisao(self) -> None:
        k = self._atual()
        if k is None:
            return
        item = self.sessao.pendentes()[k][0]
        camera, caixa = cn.ir_para(item)
        self.vista.cena.camera = camera
        self.vista.renderer.definir_camera(camera)
        self.vista.ajustar_caixa_corte(caixa.minimo, caixa.maximo)
        self.vista.selecionar(cn.barras_do_item(item))
        self._mostrar_propriedades(list(cn.barras_do_item(item)))
        self.barrasSelecionadas.emit(list(cn.barras_do_item(item)))

    def mostrar_tudo(self) -> None:
        if self.vista.caixa_corte.isChecked():
            self.vista.caixa_corte.setChecked(False)
        self.vista.cena.cortar(None)
        self.vista.enquadrar()

    def aceitar(self) -> None:
        k = self._atual()
        if k is None:
            return
        prop = self.sessao.pendentes()[k][1]
        if self._aplicar is not None:
            self._aplicar(prop)                  # o editor executa o comando e chama recarregar
        else:
            self.sessao.aceitar([k])
            self._carregar()
        self.sessaoMudou.emit()

    def recusar(self) -> None:
        k = self._atual()
        if k is None:
            return
        self.sessao.recusar(k)
        self._carregar()
        self.sessaoMudou.emit()

    def desfazer(self) -> None:
        if self.sessao.desfazer():
            self._carregar()
            self.sessaoMudou.emit()

    # --- seleção ligada ao 2D --------------------------------------------------------------------------------------
    def _clicado(self, ident: str, aditivo: bool) -> None:
        if ident.startswith(cn.PREFIXO_COLISAO):
            k = int(ident[len(cn.PREFIXO_COLISAO):])
            if k in self._visiveis:
                self.lista.setCurrentRow(self._visiveis.index(k))
            return
        if ident.startswith(cn.PREFIXO_HOSPEDEIRO):
            ident = ""
        self._clicada = ident or None
        atuais = set(self.vista.cena.selecao) if aditivo else set()
        ids = sorted(atuais ^ {ident}) if ident else ([] if not aditivo else sorted(atuais))
        self.vista.selecionar(ids)
        self._mostrar_propriedades(ids)
        self.barrasSelecionadas.emit(ids)

    def selecionar_barras(self, ids) -> None:
        """Seleção vinda do 2D: destaca as barras com esses IDs (os que não são barra ficam de fora)."""
        barras = {b.id for b in self.sessao.barras}
        escolhidas = [i for i in ids if i in barras]
        self.vista.selecionar(escolhidas)
        self._mostrar_propriedades(escolhidas)

    def closeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        self.vista.fechar()
        super().closeEvent(evento)
