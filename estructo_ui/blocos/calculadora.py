"""P.12c: calculadora de bloco sobre estacas isolado (aba Calculadora da etapa Ferramentas, botão `calculadora.bloco`).

Entrada à esquerda (arranjo padrão, estaca, bloco, pilar retangular centrado, materiais e esforços característicos por
caso: G, Q, vento 0° e vento 90°); "Calcular" monta o bloco (`blocos.arranjos.bloco_padrao`), gera as combinações
(`blocos.cargas.gerar`, ELU e característica) e abre o visualizador do Q.8a à direita, que faz o cálculo. A tela
não calcula: só monta a entrada. Espaçamento e folga de borda vêm dos critérios do catálogo (padrões).

P.12d1 (proposta de interface de 14/11/2026): cabeçalho com o Calcular, uma lateral redimensionável em seções
recolhíveis (Geometria; Pilar e materiais; Capacidades das estacas; Casos de carga) e o visualizador sem lateral
própria. Editar qualquer entrada marca o resultado como desatualizado; entrada inválida mantém o resultado anterior
identificado como anterior (faixa de estado do visualizador).
"""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QHeaderView, QLabel, QScrollArea, QSplitter, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.fundacoes.blocos import arranjos as ar
from estructo.fundacoes.blocos import cargas as cg
from estructo.fundacoes.blocos.contrato import Esforcos
from estructo.fundacoes.blocos.criterios import parametros
from estructo_ui.janelas import cenas_calculadoras as cenas
from estructo_ui.janelas.croqui_calculadora import CroquiBloco
from estructo_ui.janelas.esquema_3d import QuadroEsquema
from estructo_ui.blocos.vista3d_bloco import desenho_adiado
from estructo_ui.blocos.visualizador import AVISO_TQS, DETALHE_TQS, VisualizadorBloco
from estructo_ui.exportar_calculadora import Exportador
from estructo_ui.ferramenta_isolada import ATUALIZADO
from estructo_ui.ferramenta_isolada import campo_numero as _numero
from estructo_ui.ferramenta_isolada import (
    CabecalhoFerramenta, FaixaAviso, SecaoRecolhivel, aplicar_estilo, botao_principal)
from estructo_ui.sapatas.lancamento import CampoGrandeza
from estructo_ui.tema.qt import icone_claro

CASOS = (("G", cg.PERMANENTE, None), ("Q", cg.VARIAVEL, None), ("Vento 0°", cg.VENTO, 0.0),
         ("Vento 90°", cg.VENTO, 90.0))
COLUNAS = (("N", "forca"), ("Mx", "momento"), ("My", "momento"), ("Vx", "forca"), ("Vy", "forca"))
# Valores de abertura em tf e tf·m. O pilar abre comprimido em todas as combinações: tracionado, o detalhe pediria as
# barras dele (Q.5d3), que a calculadora isolada não tem. Vento com G favorável (1,0·G + 1,4·V, N = 110):
# My = 3 + 1,4·4 = 8,6 < N·bx/6 = 11,0 e Mx = 1,4·4 = 5,6 < N·by/6 = 7,3
PADRAO_CASOS = {"G": (110.0, 0.0, 3.0, 0.0, 0.0), "Q": (40.0, 0.0, 1.0, 0.0, 0.0),
                "Vento 0°": (0.0, 0.0, 4.0, 2.5, 0.0), "Vento 90°": (0.0, -4.0, 0.0, 0.0, 2.5)}


class CalculadoraBloco(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora — bloco sobre estacas")
        self.resize(1500, 900)
        crit = parametros()
        self.visualizador: VisualizadorBloco | None = None
        self._calculado = None
        self._arranjo_calculado = None

        self.n = QComboBox()
        for n in ar.CATALOGO:
            self.n.addItem(str(n), n)
        self.arranjo = QComboBox()
        self.n.currentIndexChanged.connect(self._arranjos)
        self.diametro = _numero(0.2, 2.0, 0.40, 2, "m")
        self.fator = _numero(2.0, 6.0, crit.espacamento_min_d, 2, "× D")
        self.adm_c = CampoGrandeza("forca", 0.0, 1e5, 90 * un.KN_POR_TF, 1.0)
        self.adm_t = CampoGrandeza("forca", 0.0, 1e5, 15 * un.KN_POR_TF, 1.0)
        self.altura = _numero(0.3, 5.0, 1.10, 2, "m")
        self.embutimento = _numero(0.0, 0.3, 0.05, 2, "m")
        # Q.4d (D-700): solo sobre o topo do bloco; o γ vem dos critérios (blocos_gama_solo)
        self.altura_solo = _numero(0.0, 10.0, 0.0, 2, "m")
        self.altura_solo.setToolTip("Altura de solo sobre o topo do bloco: entra com o peso próprio (γ do critério "
                                    "«Blocos: peso específico do solo sobre o bloco»)")
        self.bx = _numero(0.1, 5.0, 0.60, 2, "m")
        self.by = _numero(0.1, 5.0, 0.40, 2, "m")
        self.fck = _numero(20.0, 90.0, 25.0, 0, "MPa")
        self.cobrimento = _numero(0.02, 0.10, 0.05, 3, "m")
        self.adm_c.setToolTip("Zero: sem verificação geotécnica à compressão")
        self.adm_t.setToolTip("Zero: sem verificação geotécnica à tração")

        # P.12d1: uma lateral só, redimensionável, em seções recolhíveis
        self.secoes: dict[str, SecaoRecolhivel] = {}
        # JA.14 (20/12/2026, notebook): a janela é montada de fora para dentro (janela → corpo → divisor → rolagem →
        # entrada) antes de encher a entrada. De dentro para fora, cada nível pendurava a árvore inteira já cheia no
        # de cima e o Qt refazia fonte, paleta e estilo de todos os filhos a cada vez
        self.calcular_bt = botao_principal("Calcular")
        self.calcular_bt.setDefault(True)
        self.calcular_bt.setShortcut("F5")
        self.calcular_bt.setToolTip("Calcula com as entradas atuais (F5)")
        self.calcular_bt.clicked.connect(self.calcular)
        self.calcular_bt.setIcon(icone_claro("processar"))
        cabecalho = CabecalhoFerramenta(
            "Bloco sobre estacas", "Bloco isolado com pilar retangular centrado; não lê o modelo nem o pórtico.")
        cabecalho.adicionar_acao(self.calcular_bt)
        # P.12d6 (07/12/2026): detalhe de armaduras em DXF e memorial de cálculo em PDF
        self.exportador = Exportador(
            self, "Bloco sobre estacas", documentos=self.documentos_do_detalhe,
            em_dia=lambda: self.visualizador is not None and self.visualizador.faixa_estado.estado == ATUALIZADO,
            situacao=lambda: (self.visualizador.faixa_estado.texto.text() if self.visualizador is not None
                              else "")).no_cabecalho(cabecalho)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(cabecalho)
        corpo = QWidget()
        lay.addWidget(corpo, 1)
        lc = QVBoxLayout(corpo)
        lc.setContentsMargins(12, 10, 12, 10)
        lc.setSpacing(10)
        self.faixa_tqs = FaixaAviso(AVISO_TQS)
        self.faixa_tqs.setToolTip(DETALHE_TQS)
        lc.addWidget(self.faixa_tqs)
        self.divisor = QSplitter(Qt.Orientation.Horizontal)
        lc.addWidget(self.divisor, 1)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setMinimumWidth(320)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        self.area = QWidget()
        self._layout_area = QVBoxLayout(self.area)
        self._layout_area.setContentsMargins(0, 0, 0, 0)
        self.divisor.addWidget(rolagem)
        self.divisor.addWidget(self.area)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([360, 1140])
        self.divisor.setHandleWidth(10)
        entrada = QWidget()
        rolagem.setWidget(entrada)
        col = QVBoxLayout(entrada)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(10)
        for titulo, linhas in (("Geometria", (("Quantidade", self.n), ("Arranjo", self.arranjo),
                                              ("Diâmetro", self.diametro),
                                              ("Espaçamento entre eixos", self.fator), ("Altura h", self.altura),
                                              ("Embutimento das estacas", self.embutimento),
                                              ("Solo sobre o bloco", self.altura_solo))),
                               ("Pilar e materiais", (("Pilar bx", self.bx), ("Pilar by", self.by),
                                                      ("fck", self.fck), ("Cobrimento", self.cobrimento))),
                               ("Capacidades das estacas", (("Admissível à compressão", self.adm_c),
                                                            ("Admissível à tração", self.adm_t)))):
            sec = SecaoRecolhivel(titulo)
            f = QFormLayout()
            f.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            f.setVerticalSpacing(8)
            for rot, w in linhas:
                f.addRow(rot, w)
            sec.layout_conteudo.addLayout(f)
            col.addWidget(sec)
            self.secoes[titulo] = sec
        # 07/12/2026 (Eng. Rodrigo): croqui da geometria vivo com os campos, sem calcular
        self.croqui = CroquiBloco()
        self.secao_croqui = SecaoRecolhivel("Geometria do bloco")     # figura, fora de `secoes` (entradas)
        self.secao_croqui.layout_conteudo.addWidget(
            QuadroEsquema(self.croqui, lambda: cenas.bloco(self.croqui), "Corte e planta"))
        col.insertWidget(1, self.secao_croqui)
        self.secoes["Capacidades das estacas"].definir_aberta(False)    # como na proposta: recolhidas
        sec = SecaoRecolhivel("Casos de carga", aberta=False)
        self.secoes[sec.titulo] = sec
        explica = QLabel("Esforços <b>característicos</b> no topo do bloco, por caso; o domínio gera as combinações "
                         "de ELU e de serviço.")
        explica.setWordWrap(True)
        self.unidades = {g: un.unidade_de_apresentacao(g) for g in ("forca", "momento")}
        self.tabela = QTableWidget(len(CASOS), len(COLUNAS))
        self.tabela.setVerticalHeaderLabels([c[0] for c in CASOS])
        self.tabela.setHorizontalHeaderLabels([f"{c}\n({self.unidades[g]})" for c, g in COLUNAS])
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for i, (nome, _, _) in enumerate(CASOS):
            for j, ((_, grandeza), val) in enumerate(zip(COLUNAS, PADRAO_CASOS[nome])):
                interna = val * un.KN_POR_TF
                texto = f"{un.de_interna(interna, grandeza, self.unidades[grandeza]):.2f}".rstrip("0").rstrip(".")
                item = QTableWidgetItem(texto.replace(".", ","))
                item.setData(Qt.ItemDataRole.UserRole, (item.text(), interna))         # valor exato (kN)
                self.tabela.setItem(i, j, item)
        self.tabela.setStyleSheet("QTableWidget::item, QHeaderView::section { padding: 2px; }")   # «112,35» cabe na coluna
        self.tabela.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.tabela.setFixedHeight(172)                                                        # os quatro casos à vista
        nota = QLabel("Convenção (eixos do bloco): N > 0 compressão; My > 0 comprime +x; Mx > 0 comprime −y.")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        sec.layout_conteudo.addWidget(explica)
        sec.layout_conteudo.addWidget(self.tabela)
        sec.layout_conteudo.addWidget(nota)
        col.addWidget(sec)
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("mensagemEntrada")
        col.addWidget(self.erro)
        col.addStretch(1)
        aplicar_estilo(self)
        self.n.setCurrentIndex(list(ar.CATALOGO).index(4))
        self._arranjos()
        # P.12d1: qualquer edição que afeta o cálculo deixa o resultado na tela como desatualizado
        for w in (self.diametro, self.fator, self.adm_c, self.adm_t, self.altura, self.embutimento, self.altura_solo,
                  self.bx, self.by,
                  self.fck, self.cobrimento):
            w.valueChanged.connect(self._entrada_mudou)
        self.n.currentIndexChanged.connect(self._entrada_mudou)
        self.arranjo.currentIndexChanged.connect(self._entrada_mudou)
        self.tabela.itemChanged.connect(self._entrada_mudou)
        self._atualizar_croqui()
        self.calcular()

    def _atualizar_croqui(self) -> None:
        try:
            self.croqui.definir(self._bloco_sem_solo())
        except (ValueError, KeyError, TypeError, AttributeError):    # arranjo em troca ou campo fora: sem figura
            self.croqui.definir(None)

    def _entrada_mudou(self, *_args) -> None:
        self._atualizar_croqui()
        if self.visualizador is not None:
            self.visualizador.marcar_desatualizado()

    def _arranjos(self) -> None:
        self.arranjo.clear()
        for a in ar.CATALOGO[self.n.currentData()]:
            self.arranjo.addItem(a.nome, a)

    def casos(self) -> list[cg.CasoCarga]:
        saida = []
        for i, (nome, tipo, direcao) in enumerate(CASOS):
            vals = []
            for j, (campo, grandeza) in enumerate(COLUNAS):
                item = self.tabela.item(i, j)
                guardado = item.data(Qt.ItemDataRole.UserRole) if item else None
                if guardado and guardado[0] == item.text():
                    vals.append(guardado[1])                   # não editado: o valor exato, sem o arredondamento
                    continue
                try:
                    v = un.ler_numero((item.text() if item else "") or "0")
                except ValueError as erro:
                    raise ValueError(f"{nome}, {campo}: número inválido") from erro
                vals.append(un.para_interna(v, grandeza, self.unidades[grandeza]))
            if not any(vals):
                continue
            N, Mx, My, Vx, Vy = vals
            saida.append(cg.CasoCarga(nome, tipo, {"P1": Esforcos(N=N, Mx=Mx, My=My, Vx=Vx, Vy=Vy)},
                                      direcao=direcao))
        return saida

    def bloco(self):
        b = self._bloco_sem_solo()
        return replace(b, solo=parametros(elemento=b.id).gama_solo * self.altura_solo.value())

    def _bloco_sem_solo(self):
        return ar.bloco_padrao(self.arranjo.currentData(), self.diametro.value(), self.altura.value(), self.bx.value(),
                               self.by.value(), fator=self.fator.value(), folga=parametros().folga_borda,
                               embutimento=self.embutimento.value(), fck=self.fck.value(),
                               cobrimento=self.cobrimento.value(), adm_compressao=self.adm_c.interna() or None,
                               adm_tracao=self.adm_t.interna() or None)

    def calcular(self) -> None:
        arranjo = self.arranjo.currentData()
        try:
            bloco = self.bloco()
            if self.visualizador is not None and arranjo is self._arranjo_calculado:
                # a treliça editada na tela continua valendo com o mesmo arranjo de estacas
                bloco = replace(bloco, edicao_trelica=self.visualizador.bloco.edicao_trelica)
            casos = self.casos()
            if not casos:
                raise ValueError("informe ao menos um caso de carga")
            combs, avisos = cg.gerar(casos, finalidades=(cg.ELU, cg.CARACTERISTICA))
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            if self.visualizador is not None:
                self.visualizador.marcar_falha(f"Entrada inválida: {erro}.")
            return
        self.erro.setText("\n".join(f"⚠ {a}" for a in avisos))
        contexto = None
        if self.visualizador is not None:
            contexto = self.visualizador.contexto()
            self._layout_area.removeWidget(self.visualizador)
            self.visualizador.deleteLater()
        self._calculado = combs                     # P.12d6: as combinações do último Calcular, para o detalhe
        self._arranjo_calculado = arranjo
        # item 11 do 3º ranking de desempenho (13/12/2026): o 3D desenha uma vez só, depois de repor o contexto
        with desenho_adiado():
            self.visualizador = VisualizadorBloco(bloco, combs, parent=self.area)   # JA.14: já no lugar (sem pendurar a árvore cheia)
            self.visualizador.faixa_tqs.hide()      # a faixa do TQS fica uma só, no alto da janela
            if contexto is not None:               # mesma combinação, métodos, camadas e aba de antes
                self.visualizador.aplicar_contexto(contexto)
        self._layout_area.addWidget(self.visualizador)

    def documentos_do_detalhe(self) -> list:
        """P.12d6: o detalhe do bloco do último Calcular pelo mesmo caminho do bloco lançado: treliça em todas as
        combinações (`calculo.calcular_bloco`), armação dimensionada (`processamento._armar`) e o desenho do arranjo
        (`blocos_do_modelo._armar`)."""
        from estructo.aplicacoes import blocos_do_modelo as bm
        from estructo.fundacoes.blocos import calculo as ck
        from estructo.fundacoes.blocos import processamento as pb
        from estructo_ui.exportar_calculadora import ErroExportacao
        if self._calculado is None:
            raise ErroExportacao("Sem resultado: clique em Calcular (F5).")
        bloco, combs = self.visualizador.bloco, self._calculado      # o da tela: com a treliça editada nela
        crit = parametros(elemento=bloco.id)
        item = pb.BlocoProcessado(bloco.id, bloco.id, "", list(combs))
        item.resultado = ck.calcular_bloco(bloco, item.combinacoes, crit)
        if item.resultado.erro_reacoes is None and not any(c.erro for c in item.resultado.combinacoes):
            pb._armar(item, bloco, crit)
        if item.armacao is None:
            raise ErroExportacao(f"O bloco não detalha: {item.erro or 'sem armação'}")
        arm, desenhar = bm._armar(bloco, int(crit.estacas_bloco_maior), item.armacao)
        return [desenhar(bloco, arm)]
