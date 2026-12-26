"""P.12c-escada: calculadora de escada lisa isolada (Ferramentas › Calculadora › Escada, botão `calculadora.escada`).

À esquerda, o lance (vão em projeção, largura, h, espelho e piso), as cargas e os materiais; à direita, a geometria
(α, hm), as cargas, Md e Vd, a armadura principal, a de distribuição, o negativo de cada ponta (apoiada ou engastada,
P.12c-escada3) e a cortante sem estribos, pelo motor da escada
lisa (`aplicacoes.escada_lisa_calculo`, hipóteses do D-891). A tela não calcula: monta a entrada e converte unidades.
"""
from __future__ import annotations

import math

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo import unidades as un
from estructo.aplicacoes import escada_lisa_calculo as ec
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO,
    DESATUALIZADO,
    FALHA,
    CabecalhoFerramenta,
    FaixaEstado,
    FaixaInfo,
    aplicar_estilo,
    botao_principal,
    campo_numero,
    cartao,
    secao_formulario,
)
from estructo_ui.janelas import cenas_calculadoras as cenas
from estructo_ui.janelas.croqui_calculadora import CroquiEscada
from estructo_ui.janelas.esquema_3d import QuadroEsquema
from estructo_ui.textos_tela import nas_unidades_da_tela
from estructo_ui.exportar_calculadora import Exportador

_numero = campo_numero


class CalculadoraEscada(QWidget):
    def __init__(self, parent: QWidget | None = None, calcular_ao_abrir: bool = True) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora de escada lisa")
        self.resize(1400, 860)
        self.resultado = None
        self.u_area = un.unidade_de_apresentacao("pressao")
        self.u_mom = un.unidade_de_apresentacao("momento")
        self.u_forca = un.unidade_de_apresentacao("forca")
        d = ec.DadosEscadaLisa()

        def carga(v):
            return _numero(0.0, 1e3, un.de_interna(v, "pressao", self.u_area), 3, self.u_area)

        self.nome = QLineEdit(d.nome)
        self.vao = _numero(0.5, 12.0, d.vao, 2, "m")
        self.largura = _numero(0.5, 5.0, d.largura, 2, "m")
        self.h = _numero(0.06, 0.40, d.h, 3, "m")
        self.espelho = _numero(0.10, 0.25, d.espelho, 3, "m")
        self.piso = _numero(0.15, 0.40, d.piso, 3, "m")
        self.revestimento = carga(d.revestimento)
        self.acidental = carga(d.acidental)
        self.fck = _numero(20.0, 90.0, d.fck, 0, "MPa")
        self.cobrimento = _numero(0.015, 0.06, d.cobrimento, 3, "m")
        self.patamar = _numero(0.0, 6.0, d.patamar, 2, "m")
        self.lado_patamar = QComboBox()
        self.lado_patamar.addItem("No topo (chegada)", "topo")
        self.lado_patamar.addItem("No pé (saída)", "pé")
        self.psi2 = _numero(0.0, 1.0, d.psi2, 2)
        self.psi2.setToolTip("Tabela 11.2: 0,3 residencial; 0,4 comercial e público")
        self.t0 = _numero(0.5, 60.0, d.t0, 1, "meses")
        self.t0.setToolTip("Idade da aplicação da carga de longa duração (17.3.2.1.2)")

        def vinculo(dica):
            c = QComboBox()
            c.addItem("Apoiada", "apoiado")
            c.addItem("Engastada", "engastado")
            c.setToolTip(dica)
            return c
        self.vinculo_pe = vinculo("Apoiada (borda sem continuidade): negativo mínimo de borda, Tabela 19.1 (0,67·ρmín), "
                                  "em 0,15·ℓ da face (19.3.3.2). Engastada (contínua com laje ou viga rígida): negativo "
                                  "pelo momento de engaste; positivo e flecha do biapoiado mantidos.")
        self.vinculo_topo = vinculo(self.vinculo_pe.toolTip())

        secao = secao_formulario

        nota = QLabel("Positivo e flecha pelo lance biapoiado (com o patamar, se houver), vão em projeção entre eixos; "
                      "negativo das pontas pelo vínculo (Pontas); h na perpendicular à rampa; peso próprio pela "
                      "espessura média h/cos α + e/2. Acidental de escadas com acesso público (NBR 6120).")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        self.secoes = {
            "Lance": secao("Lance", "⟋", (("Nome", self.nome), ("Vão em projeção", self.vao),
                                         ("Largura", self.largura), ("Espessura h", self.h),
                                         ("Espelho e", self.espelho), ("Piso p", self.piso), (None, nota))),
            "Patamar": secao("Patamar", "▬", (("Comprimento (0 = sem)", self.patamar), ("Posição", self.lado_patamar))),
            "Pontas": secao("Pontas", "⊓", (("Pé (saída)", self.vinculo_pe), ("Topo (chegada)", self.vinculo_topo))),
            "Cargas": secao("Cargas", "↧", (("Revestimento", self.revestimento), ("Acidental", self.acidental),
                                            ("ψ2 (quase permanente)", self.psi2), ("t0 da flecha", self.t0))),
            "Materiais": secao("Materiais", "▦", (("fck", self.fck), ("Cobrimento", self.cobrimento)))}
        self.calcular_bt = botao_principal("Calcular")
        self.calcular_bt.setShortcut("F5")
        self.calcular_bt.clicked.connect(self.calcular)
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("textoErro")
        self.estado = FaixaEstado()

        entrada = QWidget()
        col = QVBoxLayout(entrada)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(10)
        # AB.3 (06/12/2026): perfil do lance no alto, vivo com os campos; a armadura aparece depois do Calcular
        self.croqui = CroquiEscada()
        col.addWidget(cartao(QuadroEsquema(self.croqui, lambda: cenas.escada(self.croqui), "Perfil"), "Esquema"))
        for sec in self.secoes.values():
            col.addWidget(sec)
        col.addWidget(self.erro)
        col.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidget(entrada)
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setMinimumWidth(380)

        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        self.resumo.setTextFormat(Qt.TextFormat.RichText)
        self.tabela = QTableWidget(0, 5)
        self.tabela.setObjectName("tabelaEscadaLisa")
        self.tabela.setHorizontalHeaderLabels(("Verificação", "Solicitante", "Resistente / mínimo", "Adotado",
                                               "Situação"))
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tabela.setWordWrap(True)           # a coluna Verificação quebra em duas linhas quando falta largura
        self.tabela.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.tabela.horizontalHeader().sectionResized.connect(lambda *_: self.tabela.resizeRowsToContents())
        self.avisos = QListWidget()
        self.avisos.setWordWrap(True)
        direita = QWidget()
        ld = QVBoxLayout(direita)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(self.estado)
        ld.addWidget(self.resumo)
        ld.addWidget(self.tabela, 2)
        ld.addWidget(QLabel("Avisos"))
        ld.addWidget(self.avisos, 1)
        self.divisor = QSplitter()
        self.divisor.addWidget(rolagem)
        self.divisor.addWidget(direita)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([380, 1020])

        cabecalho = CabecalhoFerramenta("Calculadora de escada lisa")
        cabecalho.adicionar_acao(self.calcular_bt)
        # P.12d6 (07/12/2026): detalhe de armaduras em DXF e memorial de cálculo em PDF
        self.exportador = Exportador(self, "Calculadora de escada lisa",
                                     documentos=self.documentos_do_detalhe).no_cabecalho(cabecalho)
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.addWidget(FaixaInfo("Cálculo isolado · não vinculado ao modelo · lance armado como laje em uma direção "
                               "(NBR 6118:2023)", f"m · {self.u_area}"))
        cc.addWidget(self.divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)
        for w in entrada.findChildren(QDoubleSpinBox):
            w.valueChanged.connect(self._entrada_mudou)
        for combo in (self.lado_patamar, self.vinculo_pe, self.vinculo_topo):
            combo.currentIndexChanged.connect(self._entrada_mudou)
        self.patamar.valueChanged.connect(lambda v: self.lado_patamar.setEnabled(v > 0))
        self.lado_patamar.setEnabled(d.patamar > 0)
        if calcular_ao_abrir:                       # JA.6: o programa abre a janela e calcula logo depois
            self.calcular()
        aplicar_estilo(self)

    def _atualizar_croqui(self, principal: str = "") -> None:
        try:
            self.croqui.definir(self.dados(), principal)
        except (ValueError, TypeError):
            self.croqui.definir(None)

    def _entrada_mudou(self, *_args) -> None:
        self._atualizar_croqui()
        if self.estado.estado == ATUALIZADO:
            self.estado.definir(DESATUALIZADO, "os dados mudaram depois do último cálculo; clique em Calcular (F5)")

    def dados(self) -> ec.DadosEscadaLisa:
        p = lambda w: un.para_interna(w.value(), "pressao", self.u_area)
        return ec.DadosEscadaLisa(self.nome.text().strip() or "E1", self.vao.value(), self.largura.value(),
                                  self.h.value(), self.espelho.value(), self.piso.value(), p(self.revestimento),
                                  p(self.acidental), self.fck.value(), self.cobrimento.value(),
                                  patamar=self.patamar.value(), lado_patamar=self.lado_patamar.currentData(),
                                  psi2=self.psi2.value(), t0=self.t0.value(),
                                  vinculo_pe=self.vinculo_pe.currentData(), vinculo_topo=self.vinculo_topo.currentData())

    def _linha_negativo(self, neg, arm):
        n = un.formatar_numero
        c = neg.camada
        if neg.vinculo == "apoiado":
            sol = "Md = 0"
        else:
            md = un.de_interna(c.md, "momento", self.u_mom)
            sol = f"Md = {n(md, 3)} {self.u_mom}/m → As = {n(c.as_calc, 2)} cm²/m"
        return (f"Negativo do {neg.ponta} ({neg.vinculo[:-1]}a)", sol, f"As,mín = {n(c.as_min, 2)} cm²/m",
                f"{arm(c)} · ext. {math.ceil(100 * neg.extensao - 1e-6)} cm", c.ok and not c.avisos)

    def _dica_negativo(self, neg) -> str:
        n = un.formatar_numero
        if neg.vinculo == "apoiado":
            return f"Extensão da face do apoio: {neg.regra_extensao}"
        return (f"Momento nulo a {n(neg.momento_nulo, 2)} m do eixo; ℓb,nec = {n(100 * neg.ancoragem, 1)} cm. "
                f"Extensão da face do apoio: {neg.regra_extensao}")

    def calcular(self) -> bool:
        try:
            r = ec.calcular(self.dados())
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            self.estado.definir(FALHA, str(erro))
            self.resultado = None                       # a tela não mostra o resultado de outros dados
            self.resumo.setText("")
            self.tabela.setRowCount(0)
            self.avisos.clear()
            self._atualizar_croqui()
            return False
        self.erro.setText("")
        self.resultado = r
        n = un.formatar_numero
        area = lambda v: f"{n(un.de_interna(v, 'pressao', self.u_area), 3)} {self.u_area}"
        self.resumo.setText(
            f"<b>{r.dados.nome}</b>: α = {n(math.degrees(r.alfa), 1)}°, hm = {n(100 * r.hm, 1)} cm; peso próprio "
            f"{area(r.peso_proprio)}, carga total {area(r.carga)} (em projeção)"
            + (f"; patamar {n(r.dados.patamar, 2)} m no {r.dados.lado_patamar} com {area(r.carga_patamar)}, "
               f"vão total {n(r.dados.vao_total, 2)} m" if r.dados.patamar > 0 else "")
            + f"; Md máximo a {n(r.x_md, 2)} m do pé; maior reação característica "
            f"{n(un.de_interna(r.reacao, 'forca', self.u_forca), 3)} {self.u_forca}/m.")
        md = un.de_interna(r.md, "momento", self.u_mom)
        vd = un.de_interna(r.vd, "forca", self.u_forca)
        v1 = un.de_interna(r.vrd1, "forca", self.u_forca)

        def arm(c):
            return f"Ø {n(c.bitola, 1)} c/ {n(100 * c.espacamento, 1)} ({n(c.as_efetiva, 2)} cm²/m)"

        linhas = (
            ("Flexão: principal (longitudinal)",
             f"Md = {n(md, 3)} {self.u_mom}/m → As = {n(r.principal.as_calc, 2)} cm²/m",
             f"As,mín = {n(r.principal.as_min, 2)} cm²/m", arm(r.principal),
             r.principal.ok and not r.principal.avisos),
            ("Distribuição (transversal)", "—", f"As,mín = {n(r.distribuicao.as_min, 2)} cm²/m",
             arm(r.distribuicao), r.distribuicao.ok),
            *(self._linha_negativo(neg, arm) for neg in r.negativos.values()),
            ("Cortante sem estribos (19.4.1)", f"Vd = {n(vd, 3)} {self.u_forca}/m",
             f"VRd1 = {n(v1, 3)} {self.u_forca}/m", "—", r.cortante_ok),
            ("Flecha (17.3.2.1)", f"at = {n(r.flecha.at, 2)} cm" + (" (fissurada)" if r.flecha.fissurada else ""),
             f"ℓ/{r.dados.limite_flecha} = {n(r.flecha.lim, 2)} cm", f"ai = {n(r.flecha.ai, 2)} cm; "
             f"αf = {n(r.flecha.alpha_f, 2)}", r.flecha_ok))
        self.tabela.setRowCount(len(linhas))
        for i, (*valores, ok) in enumerate(linhas):
            for j, v in enumerate((*valores, "Atende" if ok else "Não atende")):
                item = QTableWidgetItem(v)
                camadas = (r.principal, r.distribuicao, *(g.camada for g in r.negativos.values()))
                if j == 2 and i < len(camadas):
                    item.setToolTip(camadas[i].regra_min)
                if j == 3 and 2 <= i < len(camadas):
                    item.setToolTip(self._dica_negativo(list(r.negativos.values())[i - 2]))
                self.tabela.setItem(i, j, item)
        self.tabela.resizeRowsToContents()
        self._atualizar_croqui(f"{arm(r.principal)}")
        self.avisos.clear()
        for a in r.avisos:
            self.avisos.addItem(nas_unidades_da_tela(a))
        if self.avisos.count() == 0:
            self.avisos.addItem("Sem avisos.")
        self.estado.definir(ATUALIZADO, "todas as verificações atendem" if r.ok else "há verificação que não atende",
                            nao_atende=not r.ok)
        return True

    def documentos_do_detalhe(self) -> list:
        """P.12d6b: planta e corte A-A pelo desenho das escadas do modelo, com o arranjo do cálculo."""
        from estructo.aplicacoes import calculadoras_detalhe as cdet
        return [cdet.documento_escada(self.resultado)] if self.resultado is not None else []
