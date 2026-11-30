"""P.6a3b: janela da aplicação de sapata. O formulário à esquerda (forma, pilares e faixas sob
eles (P.6a4b), cobrimento, aço e o arranjo das malhas) e o documento de desenho à direita; cada campo mudado refaz o documento pelo comando `sapata_desenho.refazer`
(com desfazer e refazer), sem botão "Aplicar". Dado inválido não muda o desenho e a mensagem diz o porquê. O que foi
desenhado à mão no documento fica a cada refazer (D-153). Sem cálculo aqui: tudo vem de `estructo.aplicacoes`."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QLocale, Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QFrame,
                               QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton, QScrollArea,
                               QSpinBox, QSplitter, QTabWidget, QVBoxLayout, QWidget)

from estructo.aplicacoes import conferencia_armadura as conf
from estructo.aplicacoes import sapata as sp
from estructo.aplicacoes import sapata_desenho as sd
from estructo.desenho import documento as dd
from estructo.desenho.ferros import BITOLAS
from estructo_ui.desenho2d.documento_vista import VistaDocumento
from estructo_ui.janelas.conferencia_armadura import TabelaConferencia
from estructo_ui.janelas.esquema_sapata import EsquemaSapata
from estructo_ui.textos_tela import sem_codigos
from estructo_ui.ferramenta_isolada import (
    BarraContexto, CabecalhoFerramenta, FaixaAviso, FaixaInfo, Rodape, SecaoRecolhivel, aplicar_estilo, cartao)

LOCAL_BR = QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil)
ESCALAS = (("Automática", None), ("1:20", 20), ("1:25", 25), ("1:50", 50))


COLUNAS_PILAR = ("nome", "bx", "by", "x", "y", "eixo", "phi", "n", "s", "apagar")
# P.12d3: cada pilar ocupa duas linhas da grade (lados e centro em cima, a faixa embaixo): chave → (linha, coluna)
POSICAO_PILAR = {"nome": (0, 0), "bx": (0, 1), "by": (0, 2), "x": (0, 3), "y": (0, 4), "apagar": (0, 5),
                 "rotulo_faixa": (1, 0), "eixo": (1, 1), "phi": (1, 2), "n": (1, 3), "s": (1, 4)}


dados_iniciais = sp.dados_iniciais                # P.4a do detalhar: o caso inicial mora no domínio


def _spin(nome: str, minimo: float, maximo: float, sufixo: str = " cm", casas: int = 1) -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setObjectName(nome)
    s.setLocale(LOCAL_BR)
    s.setRange(minimo, maximo)
    s.setDecimals(casas)
    s.setSuffix(sufixo)
    s.setKeyboardTracking(False)               # refaz ao terminar de digitar, não a cada tecla
    s.setMinimumWidth(64)                      # P.12d3: a grade encolhe com o painel, sem rolagem lateral
    return s


class JanelaSapata(QDialog):
    def __init__(self, doc: dd.DocumentoDesenho | None = None, caminho: str | Path | None = None,
                 parent=None, gravar_no_projeto=None) -> None:
        super().__init__(parent)
        self.setObjectName("janelaSapata")
        # P.7i: `gravar_no_projeto(doc) -> str` grava o detalhe no projeto aberto (a janela principal liga)
        self._gravar_no_projeto = gravar_no_projeto
        self.resize(1280, 800)
        self.caminho = Path(caminho) if caminho else None
        self._carregando = False
        self._aplicando = False
        doc = doc if doc is not None else sd.novo(dados_iniciais())
        self.vista = VistaDocumento(doc)
        self.vista.setObjectName("vistaSapata")
        self.vista.documentoMudou.connect(self._ao_mudar_documento)

        # --- formulário (P.12d3: inspector em abas Geometria, Pilares, Armaduras e Desenho, como na proposta) ------
        self.nome = QLineEdit()
        self.nome.setObjectName("nomeSapata")
        self.B = _spin("ladoB", 20.0, 2000.0)
        self.L = _spin("ladoL", 20.0, 2000.0)
        self.h = _spin("alturaH", 10.0, 500.0)
        self.trapezoidal = QCheckBox("Trapezoidal")
        self.trapezoidal.setObjectName("trapezoidal")
        self.h0 = _spin("alturaH0", 5.0, 500.0)
        self.folga = _spin("folgaPlataforma", 0.0, 200.0)
        self.cobrimento = _spin("cobrimento", 1.0, 20.0)
        self.magro = _spin("magro", 0.0, sd.MAGRO_MAX * 100)

        # Geometria: forma em dois botões (a caixa "Trapezoidal" continua sendo o dado; os botões só a espelham)
        aba_geo = QWidget()
        cg = QVBoxLayout(aba_geo)
        cg.setContentsMargins(14, 12, 14, 12)
        cg.setSpacing(10)
        # grade em duas colunas (B, L, h, h0 à esquerda; cobrimento, magro e folga à direita), como na proposta
        g = QGridLayout()
        g.setHorizontalSpacing(12)
        g.setVerticalSpacing(8)
        g.addWidget(QLabel("Nome da sapata"), 0, 0)
        g.addWidget(self.nome, 0, 1, 1, 3)
        forma = QHBoxLayout()
        self.botao_retangular = QPushButton("▭  Retangular")
        self.botao_retangular.setObjectName("formaRetangular")
        self.botao_trapezoidal = QPushButton("⏢  Trapezoidal")
        self.botao_trapezoidal.setObjectName("formaTrapezoidal")
        for b, valor in ((self.botao_retangular, False), (self.botao_trapezoidal, True)):
            b.setCheckable(True)
            b.setProperty("papel", "forma")
            b.setMinimumWidth(140)
            b.clicked.connect(lambda _c=False, v=valor: self.trapezoidal.setChecked(v))
            forma.addWidget(b)
        forma.addStretch(1)
        self.trapezoidal.hide()
        g.addWidget(QLabel("Forma"), 1, 0)
        g.addLayout(forma, 1, 1, 1, 3)
        self._rotulos_geo: dict = {}
        for (rotulo, campo, linha, col) in (("B (lado em x)", self.B, 2, 0), ("L (lado em y)", self.L, 3, 0),
                                            ("h (altura)", self.h, 4, 0), ("h0 (na borda)", self.h0, 5, 0),
                                            ("Cobrimento", self.cobrimento, 2, 2), ("Concreto magro", self.magro, 3, 2),
                                            ("Folga da plataforma", self.folga, 5, 2)):
            r = QLabel(rotulo)
            self._rotulos_geo[campo] = r
            g.addWidget(r, linha, col)
            g.addWidget(campo, linha, col + 1)
        g.setColumnStretch(1, 1)
        g.setColumnStretch(3, 1)
        cg.addLayout(g)
        cg.addWidget(self.trapezoidal)
        esquema = QFrame()
        esquema.setObjectName("cartaoFerramenta")
        esquema.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        ce = QVBoxLayout(esquema)
        ce.setContentsMargins(12, 8, 12, 8)
        te = QLabel("Esquema (corte A-A — sem escala)")
        te.setObjectName("tituloCartao")
        ce.addWidget(te)
        self.esquema = EsquemaSapata()
        ce.addWidget(self.esquema)
        cg.addWidget(esquema)
        resumo = QFrame()
        resumo.setObjectName("cartaoFerramenta")
        resumo.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        rr = QGridLayout(resumo)
        rr.setContentsMargins(12, 8, 12, 8)
        t = QLabel("Resumo")
        t.setObjectName("tituloCartao")
        rr.addWidget(t, 0, 0, 1, 2)
        self.resumo_pilares = QLabel()
        self.resumo_malhas = QLabel()
        self.resumo_malhas.setWordWrap(True)
        ir_pilares = QPushButton("› Ir para Pilares")
        ir_armaduras = QPushButton("› Ir para Armaduras")
        for k, (rot, botao) in enumerate(((self.resumo_pilares, ir_pilares), (self.resumo_malhas, ir_armaduras)),
                                         start=1):
            botao.setProperty("papel", "link")
            rr.addWidget(rot, k, 0)
            rr.addWidget(botao, k, 1)
        ir_pilares.clicked.connect(lambda: self.abas.setCurrentIndex(1))
        ir_armaduras.clicked.connect(lambda: self.abas.setCurrentIndex(2))
        cg.addWidget(resumo)
        self.aviso_fck = FaixaAviso("fck não informado")
        cg.addWidget(self.aviso_fck)
        cg.addWidget(FaixaInfo("Informar o fck não executa verificação estrutural."))
        cg.addStretch(1)

        # Pilares: um cartão por pilar (nome, lados, centro; na linha de baixo a faixa sob o pilar)
        aba_pil = QWidget()
        cp = QVBoxLayout(aba_pil)
        cp.setContentsMargins(14, 12, 14, 12)
        cp.setSpacing(10)
        cp.addWidget(FaixaInfo("Coordenadas x e y do centro de cada pilar a partir do centro da sapata (cm). "
                               "Faixa sob o pilar: armadura transversal opcional (sapata associada)."))
        pilares = QFrame()
        pilares.setObjectName("cartaoFerramenta")
        pilares.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.grade_pilares = QGridLayout(pilares)
        self.grade_pilares.setContentsMargins(10, 8, 10, 8)
        self.grade_pilares.setVerticalSpacing(6)
        for k, t in enumerate(("Pilar", "bx", "by", "x", "y", "")):
            r = QLabel(f"<b>{t}</b>")
            self.grade_pilares.addWidget(r, 0, k)
        self.linhas_pilar: list[dict] = []
        self.novo_pilar_botao = QPushButton("+ Novo pilar")
        self.novo_pilar_botao.setObjectName("novoPilar")
        self.novo_pilar_botao.clicked.connect(self.novo_pilar)
        cp.addWidget(pilares)
        cp.addWidget(self.novo_pilar_botao, 0, Qt.AlignmentFlag.AlignLeft)
        cp.addStretch(1)

        # Armaduras: aço e malhas; o resumo traz só as ativas
        self.aco = QComboBox()
        self.aco.setObjectName("acoSapata")
        for a in BITOLAS:
            self.aco.addItem(f"CA-{a[:2]}", a)
        aba_arm = QWidget()
        ca = QVBoxLayout(aba_arm)
        ca.setContentsMargins(14, 12, 14, 12)
        ca.setSpacing(10)
        fa = QFormLayout()
        fa.addRow("Aço", self.aco)
        ca.addLayout(fa)
        malhas = SecaoRecolhivel("Armaduras da sapata")
        g = QGridLayout()
        for k, t in enumerate(("Malha", "ø (mm)", "Barras", "s (cm)")):
            g.addWidget(QLabel(f"<b>{t}</b>"), 0, k)
        self.malhas: dict[str, tuple] = {}
        for i, chave in enumerate(sp.ORDEM_MALHAS, start=1):
            usar = QCheckBox(sp.NOME_MALHA[chave].replace("Malha ", "").replace(", barras paralelas a", " ∥"))
            usar.setObjectName(f"usar_{chave}")
            bit = QComboBox()
            bit.setObjectName(f"bitola_{chave}")
            n = QSpinBox()
            n.setObjectName(f"barras_{chave}")
            n.setRange(1, 999)
            n.setKeyboardTracking(False)
            s = _spin(f"espacamento_{chave}", 2.0, 100.0, " cm", 3)     # 13,125 cm sem perder a casa
            for k, w in enumerate((usar, bit, n, s)):
                g.addWidget(w, i, k)
            self.malhas[chave] = (usar, bit, n, s)
        malhas.layout_conteudo.addLayout(g)
        ca.addWidget(malhas)
        # conferência adotada × calculada (22/11/2026): só no detalhe que veio do processamento
        self.secao_conferencia = SecaoRecolhivel("Conferência com o cálculo (adotada × calculada)")
        self.secao_conferencia.setObjectName("secaoConferencia")
        self.tabela_conferencia = TabelaConferencia()
        self.secao_conferencia.layout_conteudo.addWidget(self.tabela_conferencia)
        self.faixa_conferencia = FaixaAviso("")
        self.secao_conferencia.layout_conteudo.addWidget(self.faixa_conferencia)
        ca.addWidget(self.secao_conferencia)
        res = SecaoRecolhivel("Resumo (armaduras ativas)")
        self.resumo_armaduras = QLabel()
        self.resumo_armaduras.setObjectName("resumoArmaduras")
        self.resumo_armaduras.setTextFormat(Qt.TextFormat.RichText)
        res.layout_conteudo.addWidget(self.resumo_armaduras)
        ca.addWidget(res)
        self.info_armaduras = FaixaInfo("Armaduras informadas — não verificadas nesta janela.")
        ca.addWidget(self.info_armaduras)
        ir_faixas = QPushButton("↗ Faixas sob pilares: editar na aba Pilares")
        ir_faixas.setProperty("papel", "link")
        ir_faixas.clicked.connect(lambda: self.abas.setCurrentIndex(1))
        ca.addWidget(ir_faixas, 0, Qt.AlignmentFlag.AlignLeft)
        ca.addStretch(1)

        # Desenho: materiais indicados, escala e avisos
        self.fck = _spin("fckSapata", 0.0, 100.0, " MPa", 0)
        self.fck.setSpecialValueText("não informado")
        self.escala = QComboBox()
        self.escala.setObjectName("escalaSapata")
        for rotulo, v in ESCALAS:
            self.escala.addItem(rotulo, v)
        aba_des = QWidget()
        cd = QVBoxLayout(aba_des)
        cd.setContentsMargins(14, 12, 14, 12)
        cd.setSpacing(10)
        fd = QFormLayout()
        fd.addRow("fck indicado no desenho", self.fck)
        cd.addLayout(fd)
        cd.addWidget(QLabel("<b>Avisos do detalhamento</b>"))
        self.avisos = QListWidget()
        self.avisos.setObjectName("avisosSapata")
        cd.addWidget(self.avisos, 1)
        cd.addWidget(FaixaInfo("A navegação e o zoom da prévia não mudam o que vai para o DXF."))

        self.abas = QTabWidget()
        self.abas.setObjectName("abasSapata")
        for w, t in ((aba_geo, "Geometria"), (aba_pil, "Pilares"), (aba_arm, "Armaduras"), (aba_des, "Desenho")):
            rol = QScrollArea()
            rol.setWidgetResizable(True)
            rol.setFrameShape(QScrollArea.Shape.NoFrame)
            rol.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            rol.setWidget(w)
            self.abas.addTab(rol, t)

        # desenho: barra (Enquadrar, escala) + documento + aviso principal
        barra = BarraContexto()
        enquadrar = QPushButton("⛶  Enquadrar")
        enquadrar.setObjectName("enquadrarSapata")
        enquadrar.clicked.connect(self.vista.enquadrar)
        barra.adicionar("", enquadrar)
        barra.fim()
        barra.adicionar("Escala:", self.escala)
        self.faixa_avisos = FaixaAviso("")
        lado_desenho = QWidget()
        cdes = QVBoxLayout(lado_desenho)
        cdes.setContentsMargins(0, 0, 0, 0)
        cdes.setSpacing(8)
        cdes.addWidget(barra)
        cdes.addWidget(cartao(self.vista), 1)
        cdes.addWidget(self.faixa_avisos)

        divisor = QSplitter()
        divisor.addWidget(self.abas)
        divisor.addWidget(lado_desenho)
        divisor.setStretchFactor(1, 1)
        divisor.setSizes([560, 1000])          # ~ 64 % para o desenho, ajustável
        divisor.setHandleWidth(10)

        rodape = Rodape()
        self.botoes: dict[str, QPushButton] = {}
        for texto, nome, acao, dica in (("↶", "desfazerSapata", self.vista.desfazer, "Desfazer"),
                                        ("↷", "refazerSapata", self.vista.refazer, "Refazer")):
            b = QPushButton(texto)
            b.setObjectName(nome)
            b.setToolTip(dica)
            b.setAccessibleName(dica)
            b.clicked.connect(acao)
            rodape.adicionar(b)
            self.botoes[nome] = b
        self.estado_documento = QLabel()
        self.estado_documento.setObjectName("estadoDocumento")
        self.origem_armadura = QLabel("Armaduras informadas — não verificadas nesta janela.")
        rodape.adicionar(self.origem_armadura)
        rodape.adicionar(self.estado_documento, 1)
        for texto, nome, acao, papel in (("Abrir…", "abrirSapata", self.abrir, ""),
                                         *((("Gravar no projeto", "gravarNoProjetoSapata", self.gravar_no_projeto,
                                             ""),) if gravar_no_projeto is not None else ()),
                                         ("💾  Salvar", "salvarSapata", self.salvar, "principal"),
                                         ("Exportar DXF…", "exportarSapata", self.exportar_dxf, ""),
                                         ("✕  Fechar", "fecharSapata", self.reject, "")):
            b = QPushButton(texto)
            b.setObjectName(nome)
            if papel:
                b.setProperty("papel", papel)
            b.clicked.connect(acao)
            rodape.adicionar(b)
            self.botoes[nome] = b
        self.mensagem = QLabel("")
        self.mensagem.setObjectName("mensagemSapata")
        self.mensagem.setWordWrap(True)

        self.cabecalho = CabecalhoFerramenta("Sapata — desenho e detalhamento")
        corpo = QWidget()
        lc = QVBoxLayout(corpo)
        lc.setContentsMargins(12, 10, 12, 6)
        lc.setSpacing(8)
        lc.addWidget(FaixaInfo("Edição do detalhamento · sem dimensionamento nesta janela"))
        lc.addWidget(divisor, 1)
        lc.addWidget(self.mensagem)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(self.cabecalho)
        raiz.addWidget(corpo, 1)
        raiz.addWidget(rodape)
        self._salvo = caminho is not None
        aplicar_estilo(self)

        self._ligar()
        self._preencher()
        self._marcar_estado()
        # enquadra depois do layout dimensionado (P.12d3); depois só pelo botão, sem perder o zoom de trabalho
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0, self.vista.canvas, self.vista.enquadrar)   # contexto: não roda se a janela fechou
        self.vista.enquadrar()

    # --- formulário ↔ dados -----------------------------------------------------------------------------------------
    def _ligar(self) -> None:
        for w in (self.B, self.L, self.h, self.h0, self.folga, self.cobrimento, self.magro, self.fck):
            w.valueChanged.connect(self.aplicar)
        self.nome.editingFinished.connect(self.aplicar)
        self.trapezoidal.toggled.connect(self._habilitar_trapezoidal)
        self.trapezoidal.toggled.connect(self.aplicar)
        self.aco.currentIndexChanged.connect(self._ao_trocar_aco)
        self.escala.currentIndexChanged.connect(self.aplicar)
        for usar, bit, n, s in self.malhas.values():
            usar.toggled.connect(self.aplicar)
            bit.currentIndexChanged.connect(self.aplicar)
            n.valueChanged.connect(self.aplicar)
            s.valueChanged.connect(self.aplicar)

    def _habilitar_trapezoidal(self, ligado: bool) -> None:
        """h0 e folga só valem na trapezoidal: desabilitados e escondidos fora dela (o valor fica guardado)."""
        self.h0.setEnabled(ligado)
        self.folga.setEnabled(ligado)
        for campo in (self.h0, self.folga):
            campo.setVisible(ligado)
            self._rotulos_geo[campo].setVisible(ligado)
        self.botao_retangular.setChecked(not ligado)
        self.botao_trapezoidal.setChecked(ligado)

    def _bitolas(self, combo: QComboBox, atual: float) -> None:
        """Refaz a lista de bitolas do aço sem disparar o campo (quem chama aplica depois)."""
        bloqueado = combo.blockSignals(True)
        try:
            combo.clear()
            for b in BITOLAS[self.aco.currentData()]:
                combo.addItem(f"{b:g}".replace(".", ","), b)
            k = combo.findData(atual)
            combo.setCurrentIndex(k if k >= 0 else 0)
        finally:
            combo.blockSignals(bloqueado)

    def _ao_trocar_aco(self) -> None:
        if self._carregando:
            return
        self._carregando = True
        for _u, bit, _n, _s in self.malhas.values():
            self._bitolas(bit, bit.currentData())
        for linha in self.linhas_pilar:
            self._bitolas(linha["phi"], linha["phi"].currentData())
        self._carregando = False
        self.aplicar()

    def _preencher(self) -> None:
        """Os campos com os dados gravados no documento."""
        app = self.vista.doc.aplicacao
        d = sp.de_dict(app["dados"]) if app.get("tipo") == "sapata" else dados_iniciais()
        self._carregando = True
        try:
            self.nome.setText(d.nome)
            self.B.setValue(d.B * 100)
            self.L.setValue(d.L * 100)
            self.h.setValue(d.h * 100)
            self.trapezoidal.setChecked(d.h0 is not None)
            self._habilitar_trapezoidal(d.h0 is not None)
            self.h0.setValue((d.h0 if d.h0 is not None else d.h / 2) * 100)
            self.folga.setValue((d.folga or 0.0) * 100)
            self.cobrimento.setValue(d.cobrimento * 100)
            self.magro.setValue(app.get("magro", sd.MAGRO_PADRAO) * 100)
            self.aco.setCurrentIndex(max(self.aco.findData(d.aco), 0))
            self.fck.setValue(d.fck or 0.0)
            self.escala.setCurrentIndex(max(self.escala.findData(app.get("escala")), 0))
            self._preencher_pilares(d)
            for chave, (usar, bit, n, s) in self.malhas.items():
                malha = d.malhas.get(chave)
                usar.setChecked(malha is not None)
                self._bitolas(bit, malha.phi if malha else 10.0)
                n.setValue(malha.n if malha else 10)
                s.setValue((malha.s if malha else 0.15) * 100)
            self._mostrar_avisos(d)
        finally:
            self._carregando = False

    # --- pilares ----------------------------------------------------------------------------------------------------
    def _linha_pilar(self) -> dict:
        """Os campos de um pilar na grade: nome, lados e centro (cm) e a faixa (eixo, ø, barras, s)."""
        k = len(self.linhas_pilar) + 1
        nome = QLineEdit()
        nome.setObjectName(f"nomePilar{k}")
        campos = {"nome": nome}
        for chave, (a, b) in (("bx", (5.0, 1000.0)), ("by", (5.0, 1000.0)), ("x", (-1000.0, 1000.0)),
                              ("y", (-1000.0, 1000.0))):
            campos[chave] = _spin(f"pilar{chave}{k}", a, b, "")
        eixo = QComboBox()
        eixo.setObjectName(f"faixaEixo{k}")
        for rotulo, v in (("sem", None), ("x", "x"), ("y", "y")):
            eixo.addItem(rotulo, v)
        phi = QComboBox()
        phi.setObjectName(f"faixaBitola{k}")
        self._bitolas(phi, 12.5)
        n = QSpinBox()
        n.setObjectName(f"faixaBarras{k}")
        n.setRange(1, 999)
        n.setKeyboardTracking(False)
        sp_ = _spin(f"faixaEspacamento{k}", 2.0, 100.0, "", 3)
        for w in (nome, eixo, phi, n):
            w.setMinimumWidth(56)
        apagar = QPushButton("×")
        apagar.setObjectName(f"apagarPilar{k}")
        apagar.setToolTip("Apagar o pilar")
        apagar.setFixedWidth(30)
        apagar.setStyleSheet("padding: 0px; font-weight: 700;")
        rotulo = QLabel("Faixa ∥ · ø · barras · s")
        rotulo.setObjectName("textoSecundario")
        eixo.setToolTip("Faixa sob o pilar: direção das barras (sem, x ou y)")
        phi.setToolTip("Bitola da faixa (mm)")
        n.setToolTip("Quantidade de barras da faixa")
        sp_.setToolTip("Espaçamento da faixa (cm)")
        campos.update(eixo=eixo, phi=phi, n=n, s=sp_, apagar=apagar, contorno=None, rotulo_faixa=rotulo)
        self._posicionar(campos, len(self.linhas_pilar))
        nome.editingFinished.connect(self.aplicar)
        for chave in ("bx", "by", "x", "y", "s"):
            campos[chave].valueChanged.connect(self.aplicar)
        n.valueChanged.connect(self.aplicar)
        eixo.currentIndexChanged.connect(self.aplicar)
        phi.currentIndexChanged.connect(self.aplicar)
        apagar.clicked.connect(lambda _c=False, l=campos: self.apagar_pilar(l))
        self.linhas_pilar.append(campos)
        return campos

    def _posicionar(self, campos: dict, k: int) -> None:
        """Põe os campos do k-ésimo pilar (0 = primeiro) nas duas linhas dele na grade."""
        for chave, (dl, c) in POSICAO_PILAR.items():
            self.grade_pilares.removeWidget(campos[chave])
            self.grade_pilares.addWidget(campos[chave], 1 + 2 * k + dl, c)

    def _remover_linha(self, linha: dict) -> None:
        """Tira o pilar da grade; os de baixo sobem."""
        k = self.linhas_pilar.index(linha)
        for chave in POSICAO_PILAR:
            self.grade_pilares.removeWidget(linha[chave])
            linha[chave].deleteLater()
        self.linhas_pilar.pop(k)
        for i, l in enumerate(self.linhas_pilar[k:], start=k):
            self._posicionar(l, i)

    def _preencher_pilares(self, d: sp.SapataDados) -> None:
        """A grade com os pilares de `d`: reaproveita as linhas que existem (o campo em edição não some), cria ou
        tira só as que sobram ou faltam no fim."""
        while len(self.linhas_pilar) > len(d.pilares):
            self._remover_linha(self.linhas_pilar[-1])
        while len(self.linhas_pilar) < len(d.pilares):
            self._linha_pilar()
        for l, (nome, contorno) in zip(self.linhas_pilar, d.pilares):
            xs, ys = zip(*contorno)
            l["nome"].setText(nome)
            l["bx"].setValue((max(xs) - min(xs)) * 100)
            l["by"].setValue((max(ys) - min(ys)) * 100)
            l["x"].setValue((max(xs) + min(xs)) / 2 * 100)
            l["y"].setValue((max(ys) + min(ys)) / 2 * 100)
            l["contorno"] = [tuple(p) for p in contorno]
            fx = d.faixas.get(nome)
            l["eixo"].setCurrentIndex(max(l["eixo"].findData(fx.eixo if fx else None), 0))
            self._bitolas(l["phi"], fx.phi if fx else 12.5)
            l["n"].setValue(fx.n if fx else 5)
            l["s"].setValue((fx.s if fx else 0.10) * 100)

    def _pilares(self) -> list:
        """(nome, contorno, faixa ou None) de cada linha. O contorno gravado (pilar não retangular) fica enquanto os
        lados e o centro dos campos forem os da caixa dele; mudou um deles, vira o retângulo dos campos."""
        saida = []
        for k, l in enumerate(self.linhas_pilar, start=1):
            bx, by, cx, cy = (l[c].value() / 100 for c in ("bx", "by", "x", "y"))
            ret = [(cx - bx / 2, cy - by / 2), (cx + bx / 2, cy - by / 2), (cx + bx / 2, cy + by / 2),
                   (cx - bx / 2, cy + by / 2)]
            contorno = l["contorno"]
            if contorno:
                xs, ys = zip(*contorno)
                caixa = ((max(xs) - min(xs)), (max(ys) - min(ys)), (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2)
                if not all(abs(a - b) < 5e-5 for a, b in zip(caixa, (bx, by, cx, cy))):
                    contorno = None
            eixo = l["eixo"].currentData()
            faixa = sp.FaixaPilar(eixo, l["phi"].currentData(), l["n"].value(), l["s"].value() / 100) if eixo else None
            saida.append((l["nome"].text().strip() or f"P{k}", contorno or ret, faixa))
        return saida

    def novo_pilar(self) -> bool:
        """Um pilar 40 × 40 no centro, com o próximo nome livre (o usuário o leva ao lugar)."""
        usados = {l["nome"].text().strip() for l in self.linhas_pilar}
        k = next(i for i in range(1, 1000) if f"P{i}" not in usados)
        self._carregando = True
        l = self._linha_pilar()
        l["nome"].setText(f"P{k}")
        l["bx"].setValue(40.0)
        l["by"].setValue(40.0)
        l["n"].setValue(5)
        l["s"].setValue(10.0)
        self._carregando = False
        return self.aplicar()

    def _guardar_contornos(self, d: sp.SapataDados) -> None:
        for l, (_nome, contorno) in zip(self.linhas_pilar, d.pilares):
            l["contorno"] = [tuple(p) for p in contorno]

    def apagar_pilar(self, linha: dict) -> bool:
        """Tira o pilar (e a faixa dele) e refaz; recusado pela validação, a grade fica como estava."""
        if linha not in self.linhas_pilar:
            return False
        self._remover_linha(linha)
        feito = self.aplicar()
        if not feito:
            self._preencher()
        return feito

    def _gravado(self) -> sp.SapataDados | None:
        """Os dados gravados no documento (o que só o arquivo traz: posições e trecho das malhas, estribos)."""
        app = self.vista.doc.aplicacao
        try:
            return sp.de_dict(app["dados"]) if app.get("tipo") == "sapata" else None
        except (ValueError, KeyError):
            return None

    def _malha(self, chave: str, phi: float, n: int, s: float) -> sp.Malha:
        """A malha dos campos com o que só o arquivo traz (P.6a4c): trecho e vão da plataforma ficam; as posições dadas
        ficam enquanto a quantidade for a mesma (mudou n, a malha volta a cobrir a base)."""
        antes = self._gravado().malhas.get(chave) if self._gravado() else None
        if antes is None:
            return sp.Malha(phi, n, s)
        if abs(s - antes.s) <= 0.5e-5 + 1e-12:
            # o campo mostra s em cm com 3 casas: o espaçamento do processamento (14,09375 cm) volta arredondado
            # (14,094) e as 9 barras deixariam de caber na base por 0,002 cm; o campo não mexido guarda o gravado
            s = antes.s
        return sp.Malha(phi, n, s, coordenadas=antes.coordenadas if antes.n == n else None, trecho=antes.trecho,
                        vao=antes.vao)

    def dados(self) -> sp.SapataDados:
        """Os dados dos campos (m); a validação é a de `sapata.validar`."""
        trap = self.trapezoidal.isChecked()
        malhas = {chave: self._malha(chave, bit.currentData(), n.value(), s.value() / 100)
                  for chave, (usar, bit, n, s) in self.malhas.items() if usar.isChecked()}
        return sp.SapataDados(nome=self.nome.text().strip() or "S1", B=self.B.value() / 100, L=self.L.value() / 100,
                              h=self.h.value() / 100, h0=self.h0.value() / 100 if trap else None,
                              cobrimento=self.cobrimento.value() / 100, aco=self.aco.currentData(),
                              fck=self.fck.value() or None, malhas=malhas,
                              pilares=[(nome, contorno) for nome, contorno, _f in self._pilares()],
                              faixas={nome: f for nome, _c, f in self._pilares() if f is not None},
                              folga=self.folga.value() / 100 if trap else None,
                              estribos=self._gravado().estribos if self._gravado() else None,
                              compativel_sapatacalc=bool(self._gravado() and self._gravado().compativel_sapatacalc))

    def aplicar(self, *_args) -> bool:
        """Refaz o documento com os dados dos campos (comando com desfazer). Igual ao que já está: nada muda."""
        if self._carregando:
            return False
        d = self.dados()
        erros = sp.validar(d)
        if erros:
            self.mensagem.setText("Dados inválidos, o desenho não mudou: " + "; ".join(map(sem_codigos, erros)))
            return False
        app = self.vista.doc.aplicacao
        escala, magro = self.escala.currentData(), self.magro.value() / 100
        if (app.get("tipo") == "sapata" and app.get("dados") == sp.para_dict(d) and app.get("escala") == escala
                and abs(app.get("magro", -1) - magro) < 1e-9):
            return False
        self._aplicando = True
        try:
            feito = self.vista.comando_documento(sd.refazer, d, escala, magro)
        finally:
            self._aplicando = False
        if feito:
            self._guardar_contornos(d)
            self._mostrar_avisos(d)
            self.mensagem.setText(f"Sapata {d.nome} refeita")
        return feito

    def _mostrar_avisos(self, d: sp.SapataDados) -> None:
        self.avisos.clear()
        try:
            avisos = list(sp.detalhar(d).avisos)
        except ValueError as erro:
            avisos = [str(erro)]
        self.avisos.addItems(avisos)
        # P.12d3: o primeiro aviso fica sob o desenho; todos na aba Desenho
        self.faixa_avisos.texto.setText(avisos[0] + (f"  (+{len(avisos) - 1} na aba Desenho)" if len(avisos) > 1
                                                     else "") if avisos else "")
        self.faixa_avisos.setVisible(bool(avisos))
        self.aviso_fck.setVisible(not d.fck)
        self._mostrar_resumo(d)

    def definir_origem_armadura(self, texto: str) -> None:
        """Quem abre a janela diz de onde veio a malha (ex.: a calculadora, com a malha inferior do cálculo)."""
        self.origem_armadura.setText(texto)
        self.info_armaduras.texto.setText(texto)

    def _mostrar_resumo(self, d: sp.SapataDados) -> None:
        """Resumos da Geometria e da Armaduras: só as malhas ativas (desmarcada não entra)."""
        self.resumo_pilares.setText(f"▯  Pilares: {len(d.pilares)}")
        ativas = [k for k in sp.ORDEM_MALHAS if k in d.malhas]
        partes = []
        for face, plural in (("inferior", "inferiores"), ("superior", "superiores")):
            eixos = [k.split("_")[1].upper() for k in ativas if k.startswith(face)]
            if eixos:
                partes.append(f"{plural if len(eixos) > 1 else face}: {' e '.join(eixos)}")
        self.resumo_malhas.setText(("▦  Malhas " if len(ativas) > 1 else "▦  Malha ") +
                                   ("; ".join(partes) if partes else "— nenhuma ativa"))
        bx = None
        if d.pilares:
            xs = [x for x, _y in d.pilares[0][1]]
            bx = (max(xs) - min(xs)) * 100
        self.esquema.mostrar(d.B * 100, d.h * 100, self.magro.value(), bx,
                             d.h0 * 100 if d.h0 is not None else None,
                             d.folga * 100 if d.folga is not None else None)
        linhas = []
        for k in ativas:
            m = d.malhas[k]
            nome = sp.NOME_MALHA[k].replace("Malha ", "")
            linhas.append(f"▦ <b>{nome}</b>: ø {m.phi:g} mm — {m.n} barras — s = "
                          f"{m.s * 100:.3f} cm".replace(".", ","))
        self.resumo_armaduras.setText("<br>".join(linhas) or "Nenhuma malha ativa.")
        self._mostrar_conferencia(d)
        self.cabecalho.titulo.setText(f"Estructo / Sapata {d.nome} — desenho e detalhamento")

    def conferencia(self, d: sp.SapataDados | None = None) -> list:
        """As linhas da conferência dos dados atuais com a exigência do processamento guardada no detalhe."""
        exigido = self.vista.doc.aplicacao.get("exigido")
        if not exigido:
            return []
        return conf.conferir_sapata(d if d is not None else self.dados(), exigido)

    def _mostrar_conferencia(self, d: sp.SapataDados) -> None:
        linhas = self.conferencia(d)
        self.secao_conferencia.setVisible(bool(linhas))
        if not linhas:
            return
        self.tabela_conferencia.mostrar(linhas)
        falhas = conf.avisos(linhas)
        qtd = f"{len(falhas)} posição" if len(falhas) == 1 else f"{len(falhas)} posições"
        self.faixa_conferencia.texto.setText(
            f"{qtd} abaixo da armadura calculada: corrija ou use «Refazer pelo cálculo»." if falhas else "")
        self.faixa_conferencia.setVisible(bool(falhas))
        texto = ("Armaduras conferidas com o processamento: " + (f"ABAIXO do calculado em {qtd}" if falhas
                                                                  else "todas atendem"))
        self.origem_armadura.setText(texto)
        self.info_armaduras.texto.setText(texto)

    def confirmar(self, texto: str) -> bool:
        from PySide6.QtWidgets import QMessageBox
        return QMessageBox.question(self, "Armadura abaixo do cálculo", texto) == QMessageBox.StandardButton.Yes

    def _marcar_estado(self) -> None:
        self.estado_documento.setText("Prévia atualizada automaticamente · " +
                                      ("documento salvo" if self._salvo else "alterações não salvas"))

    def _ao_mudar_documento(self) -> None:
        """Desfazer e refazer trazem os dados de antes: os campos acompanham (o comando dos próprios campos não refaz a
        grade, para não tirar o campo em edição)."""
        self._salvo = False
        self._marcar_estado()
        if self._carregando or self._aplicando:
            return
        self._preencher()

    # --- arquivo ----------------------------------------------------------------------------------------------------
    def perguntar_arquivo(self, salvar: bool) -> str | None:
        filtro = f"Desenho do Estructo (*{dd.EXTENSAO_DOCUMENTO})"
        if salvar:
            sugestao = str(self.caminho or Path.home() / f"{self.vista.doc.nome or 'sapata'}{dd.EXTENSAO_DOCUMENTO}")
            caminho, _ = QFileDialog.getSaveFileName(self, "Salvar sapata", sugestao, filtro)
        else:
            caminho, _ = QFileDialog.getOpenFileName(self, "Abrir sapata", str(Path.home()), filtro)
        return caminho or None

    def perguntar_destino_dxf(self) -> str | None:
        sugestao = str((self.caminho.parent if self.caminho else Path.home()) / f"{self.vista.doc.nome or 'sapata'}.dxf")
        caminho, _ = QFileDialog.getSaveFileName(self, "Exportar DXF", sugestao, "Desenho DXF (*.dxf)")
        return caminho or None

    def gravar_no_projeto(self) -> bool:
        """P.7i (DOC-16): grava o detalhe no projeto aberto; ele aparece na árvore do edifício, com miniatura."""
        if self._gravar_no_projeto is None:
            return False
        falhas = conf.avisos(self.conferencia())
        if falhas and not self.confirmar("A armadura adotada está abaixo da calculada:\n\n" + "\n".join(falhas) +
                                         "\n\nGravar no projeto assim mesmo? O erro ARM-01 fica na Central de avisos."):
            self.mensagem.setText("Não foi gravado no projeto: armadura abaixo da calculada")
            return False
        mensagem = self._gravar_no_projeto(self.vista.doc)
        self.mensagem.setText(mensagem or "Não foi gravado no projeto")
        return bool(mensagem)

    def salvar(self) -> bool:
        caminho = self.caminho or self.perguntar_arquivo(True)
        if not caminho:
            return False
        try:
            dd.gravar(self.vista.doc, caminho)
        except (OSError, ValueError) as erro:
            self.mensagem.setText(f"Não foi possível salvar: {erro}")
            return False
        self.caminho = Path(caminho)
        self._salvo = True
        self._marcar_estado()
        self.mensagem.setText(f"Sapata gravada em {caminho}")
        return True

    def abrir(self) -> bool:
        caminho = self.perguntar_arquivo(False)
        if not caminho:
            return False
        try:
            doc = dd.ler(caminho)
        except (OSError, ValueError) as erro:
            self.mensagem.setText(f"Não foi possível abrir: {erro}")
            return False
        erros = sd.validar_aplicacao(doc.aplicacao)          # antes de trocar vista, caminho e campos
        if erros:
            self.mensagem.setText("Não foi possível abrir: " + "; ".join(erros))
            return False
        antes, historico = self.vista.doc, self.vista.historico
        try:
            self.vista.abrir(doc)
            self._preencher()
        except (TypeError, ValueError) as erro:          # defesa: o que a validação não pegou volta tudo
            self.vista.abrir(antes)
            self.vista.historico = historico               # o desfazer de antes continua valendo
            self._preencher()
            self.mensagem.setText(f"Não foi possível abrir: {erro}")
            return False
        self.caminho = Path(caminho)
        self._salvo = True
        self._marcar_estado()
        self.vista.enquadrar()
        self.mensagem.setText(f"Sapata aberta de {caminho}")
        return True

    def exportar_dxf(self) -> bool:
        from estructo.desenho import dxf_documento as dx
        caminho = self.perguntar_destino_dxf()
        if not caminho:
            return False
        try:
            _dxf, rel = dx.exportar(self.vista.doc, caminho)
        except (OSError, ValueError) as erro:
            self.mensagem.setText(f"Não foi possível exportar: {erro}")
            return False
        self.mensagem.setText(f"DXF gravado em {caminho}. {rel.resumo()}")
        return True
