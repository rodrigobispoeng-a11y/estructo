"""MET.24b: a barra da calculadora de perfil metálico por elementos finitos de casca (botão «Elementos finitos» dela).

À esquerda a barra em 3D com tensões, modos de flambagem e colapso em cores; à direita as opções do modelo e a verificação, ao lado da conta
da norma. O cálculo é do núcleo `aco.perfil_mef`; a tela só monta as opções, mostra e converte unidades.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from estructo import unidades as un
from estructo.aco import barra_carregada as bc
from estructo.aco import concordancia as cc
from estructo.aco import dobrados as do
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacoes as lig
from estructo.aco import perfil_malha as pm
from estructo.aco import perfil_mef as pf
from estructo_ui import tema
from estructo_ui.exportar_calculadora import Exportador
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO,
    FALHA,
    CabecalhoFerramenta,
    CartaoIndicador,
    FaixaEstado,
    FaixaInfo,
    aplicar_estilo,
    botao_calcular,
    campo_numero,
    cartao,
    marcar_desatualizado,
    secao_formulario,
)
from estructo_ui.janelas import vista_ligacao as vl
from estructo_ui.janelas.calculadora_perfil_metalico import _pct, _preencher, _tabela
from estructo_ui.janelas.croqui_perfil_metalico import cor_do_aproveitamento
from estructo_ui.janelas.esquema_3d import _estilo_dos_botoes
from estructo_ui.tema.qt import pintar

TENSAO, FLAMBAGEM, COLAPSO, PLASTICA = "tensao", "flambagem", "colapso", "plastica"
VISTAS = (("Tensões", TENSAO, "Tensão de von Mises com a carga de cálculo, em regime elástico"),
          ("Flambagem", FLAMBAGEM, "Os modos de flambagem elástica e quantas vezes a carga cada um aguenta"),
          ("Colapso", COLAPSO, "Tensão de von Mises na carga de colapso, com escoamento, imperfeição e grandes deslocamentos"),
          ("Deformação plástica", PLASTICA, "Onde o aço escoou na carga de colapso"))
FORA_DA_RESISTENCIA = ("Flecha", "Esbeltez", "Espaçamento", "Linha", "Escora", "Força por terça")   # o que a casca não verifica
MALHAS = (("Rápida", 5.0), ("Normal", 8.0), ("Fina", 11.0))


def _vezes(v: float) -> str:
    return "—" if not math.isfinite(v) or v > 999 else f"{un.formatar_numero(v, 2)} ×"


class VistaDaBarra(vl.VistaLigacao):
    def enquadrar(self) -> None:
        """A barra comprida fica à esquerda da legenda."""
        super().enquadrar()
        cam = self.ren.GetActiveCamera()
        cam.Zoom(0.86)
        cam.SetWindowCenter(0.10, 0.0)
        self.pedir_desenho()


class JanelaPerfilMEF(QWidget):
    def __init__(self, dados: bc.DadosBarra, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setWindowTitle("Perfil metálico por elementos finitos")
        self.resize(1600, 960)
        aplicar_estilo(self, so_folha=True)
        self.dados = dados
        self.resultado: pf.ResultadoMEF | None = None
        self.qual = TENSAO
        self.u_f, self.u_m, self.u_q = (un.unidade_de_apresentacao(g) for g in ("forca", "momento", "forca_por_comprimento"))
        secao = bc.secao_da_barra(dados.perfil, dados.afastamento, dados.solda_continua)
        self.soldado = secao.forma == "I" and secao.soldado

        self.divisor = QSplitter()
        self.divisor.addWidget(self._montar_vista())
        self.divisor.addWidget(self._montar_painel(secao))
        self.divisor.setStretchFactor(0, 1)
        self.divisor.setSizes([950, 650])
        cabecalho = CabecalhoFerramenta("Perfil metálico por elementos finitos")
        self.calcular_bt = cabecalho.adicionar_acao(botao_calcular(self.calcular))
        self.exportador = Exportador(self, "Perfil metálico por elementos finitos", nome=lambda: self.dados.nome,
                                     memorial=lambda: (self.pagina_modelo, self.pagina_verificacao)).no_cabecalho(cabecalho)
        self.exportador.botao_dxf.hide()                           # não há desenho a exportar
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        cc.addWidget(FaixaInfo("Barra inteira em cascas, com aço elastoplástico e grandes deslocamentos (NBR 8800:2024, 4.10.2.4) · acompanha a conta da norma, "
                               "não a substitui", f"m · mm · {self.u_f}"))
        cc.addWidget(self.divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)
        marcar_desatualizado(self.estado)
        self._previa(secao)

    # --- montagem ----------------------------------------------------------------------------------------------------
    def _montar_vista(self) -> QWidget:
        self.estado = FaixaEstado()
        self.vista = VistaDaBarra()
        self.combinacao, self.modo = QComboBox(), QComboBox()
        for w, nome, dica in ((self.combinacao, "combinacaoMEF", "Combinação de ações mostrada"), (self.modo, "modoMEF", "Modo de flambagem mostrado")):
            w.setObjectName(nome)
            w.setToolTip(dica)
            w.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.ver_deformada, self.ver_malha = QCheckBox("Deformada ampliada"), QCheckBox("Malha")
        self.ver_deformada.setChecked(True)
        self.escala = QLabel()
        self.escala.setObjectName("textoSecundario")
        self.botoes: dict[str, QPushButton] = {}
        grupo = QButtonGroup(self)
        cores = QHBoxLayout()
        cores.setSpacing(6)
        for rotulo, chave, dica in VISTAS:
            b = QPushButton(rotulo)
            b.setCheckable(True)
            b.setObjectName("botaoEsquema")
            b.setToolTip(dica)
            grupo.addButton(b)
            self.botoes[chave] = b
            b.clicked.connect(lambda _=False, c=chave: self.ver(c))
            cores.addWidget(b)
        self.botoes[TENSAO].setChecked(True)
        cores.addStretch(1)
        cores.addWidget(self.modo)
        cores.addWidget(self.combinacao)
        opcoes = QHBoxLayout()
        opcoes.setSpacing(12)
        for w in (self.ver_deformada, self.ver_malha, self.escala):
            opcoes.addWidget(w)
        opcoes.addStretch(1)
        self.combinacao.currentIndexChanged.connect(lambda *_: self._combinacao_mudou())
        self.modo.currentIndexChanged.connect(lambda *_: self.redesenhar())
        for w in (self.ver_deformada, self.ver_malha):
            w.toggled.connect(lambda *_: self.redesenhar())
        self.barra = QWidget()
        cb = QVBoxLayout(self.barra)
        cb.setContentsMargins(0, 0, 0, 0)
        cb.setSpacing(6)
        cb.addLayout(cores)
        cb.addLayout(opcoes)
        pintar(self.barra, _estilo_dos_botoes)
        self.barra.hide()
        caixa = QWidget()
        cv = QVBoxLayout(caixa)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.addWidget(self.barra)
        cv.addWidget(self.vista, 1)
        lado = QWidget()
        ld = QVBoxLayout(lado)
        ld.setContentsMargins(0, 0, 0, 0)
        ld.addWidget(self.estado)
        ld.addWidget(cartao(caixa), 1)
        return lado

    def _montar_painel(self, secao) -> QWidget:
        d, n = self.dados, un.formatar_numero

        def lista(itens, atual=None) -> QComboBox:
            w = QComboBox()
            for rotulo, dado in itens:
                w.addItem(rotulo, dado)
            w.setCurrentIndex(max(w.findData(atual), 0))
            w.currentIndexChanged.connect(lambda *_: marcar_desatualizado(self.estado))
            return w
        def acao(c: bc.Carga) -> str:
            partes = [(c.q, "forca_por_comprimento", self.u_q, ""), (c.qx, "forca_por_comprimento", self.u_q, " no plano das mesas"),
                      (c.p, "forca", self.u_f, f" em x = {n(d.posicao_p, 2)} m"), (c.n, "forca", self.u_f, " de compressão" if c.n > 0 else " de tração")]
            return " · ".join(f"{n(un.de_interna(abs(v) if k == 3 else v, g, u), 2)} {u}{onde}" for k, (v, g, u, onde) in enumerate(partes) if v) or "—"
        self.barra_tab = _tabela("tabelaBarraMEF", ("Barra", "Dado"), 1)
        travas = f"{d.travamentos} entre os apoios" if d.travamentos else "só nos apoios"
        linhas = [("Perfil e aço", f"{d.perfil} · {d.aco}"), ("Vão e apoio", f"{n(d.vao, 2)} m · {d.esquema.lower()}"),
                  ("Travamento lateral", travas + (" · mesa de cima contida" if d.mesa_contida else "")),
                  ("Permanente G", acao(d.permanente) + (" · mais o peso próprio" if d.peso_proprio else "")), ("Variável Q", acao(d.variavel)),
                  ("Vento V", acao(d.vento))]
        if d.inclinacao:
            linhas.insert(2, ("Inclinação", f"{n(d.inclinacao, 1)}°"))
        _preencher(self.barra_tab, linhas)
        self.barra_tab.setFixedHeight(len(linhas) * 32 + 44)
        self.ponto = lista([(p, p) for p in pm.PONTOS_DA_CARGA], pm.SOBRE_A_ALMA)
        self.ponto.setToolTip("A altura da carga muda a flambagem lateral: em cima derruba a barra, embaixo ajuda a segurar")
        self.travada = lista([(t, t) for t in pm.TRAVADAS])
        self.travada.setToolTip("Que mesa os travamentos intermediários seguram de lado")
        self.travada.setEnabled(d.travamentos > 0)
        self.malha = lista(MALHAS, 8.0)
        self.malha.setToolTip("Rápida para estudar, normal para verificar; a fina demora mais")
        self.torta, self.ondulada = campo_numero(200, 5000, 1000, 0), campo_numero(50, 1000, 200, 0)
        self.torta.setPrefix("L / ")
        self.ondulada.setPrefix("largura / ")
        self.torta.setToolTip("Quanto a barra já nasce torta, na forma do primeiro modo da barra inteira")
        self.ondulada.setToolTip("Quanto a chapa já nasce ondulada, na forma do primeiro modo de chapa")
        self.residual = QCheckBox("Tensão residual de fabricação (0,3·fy nas mesas)")
        self.residual.setChecked(True)
        self.residual.setEnabled(secao.forma == "I")
        self.residual.toggled.connect(lambda *_: marcar_desatualizado(self.estado))
        menor = 1000 * min(secao.tw, *((e for _, e in secao.mesas) if secao.mesas else (secao.tf,)))
        perna = next((float(p) for p in range(3, 20) if lig.conferir_perna(p, menor).ok), 5.0) if self.soldado else 5.0
        self.perna, self.eletrodo = campo_numero(3, 20, perna, 1, "mm"), lista([(f"{k} ({fw:.0f} MPa)", k) for k, fw in lig.ELETRODOS.items()], "E70")
        for w in (self.torta, self.ondulada, self.perna):
            w.valueChanged.connect(lambda *_: marcar_desatualizado(self.estado))
        modelo = secao_formulario("Modelo", "▦", (("Carga aplicada em", self.ponto), ("Travamento segura", self.travada), ("Malha", self.malha),
                                                   ("Barra torta", self.torta), ("Chapa ondulada", self.ondulada), (None, self.residual)))
        solda = secao_formulario("Solda entre a alma e as mesas", "◣", (("Perna do filete, dos dois lados", self.perna), ("Eletrodo", self.eletrodo)))
        solda.setVisible(self.soldado)
        pagina = QWidget()
        cp = QVBoxLayout(pagina)
        cp.setContentsMargins(0, 6, 0, 0)
        for w in (self.barra_tab, modelo, solda):
            cp.addWidget(w)
        cp.addStretch(1)
        self.pagina_modelo = pagina

        self.ind_colapso, self.ind_flambagem, self.ind_solda = (CartaoIndicador("Colapso", "⤓"), CartaoIndicador("Flambagem elástica", "∿"),
                                                                CartaoIndicador("Solda alma-mesa", "◣"))
        self.ind_solda.setVisible(self.soldado)
        cartoes = QHBoxLayout()
        cartoes.setSpacing(8)
        for c in (self.ind_colapso, self.ind_flambagem, self.ind_solda):
            cartoes.addWidget(c, 1)
        self.comparacao = _tabela("tabelaComparacaoMEF", ("Aproveitamento da resistência", "Uso", "O que governa"), 2)
        self.comparacao.setFixedHeight(2 * 32 + 44)
        self.combinacoes = _tabela("tabelaCombinacoesMEF", ("Combinação", "Tensão máxima", "Fator crítico", "Primeiro modo", "Colapso"))
        self.modos_tab = _tabela("tabelaModosMEF", ("Modo", "Tipo", "Fator crítico"), 1)
        self.soldas = _tabela("tabelaSoldasMEF", ("Solda", "Grandeza", "Valor", "Item da norma"))
        self.avisos = QListWidget()
        self.avisos.setWordWrap(True)
        self.avisos.setMaximumHeight(110)
        self.abas = QTabWidget()
        for w, nome in ((self.combinacoes, "Combinações"), (self.modos_tab, "Modos de flambagem"), (self.soldas, "Solda")):
            self.abas.addTab(w, nome)
        self.abas.setTabVisible(2, self.soldado)
        self.combinacoes.setToolTip("Clique numa linha para ver a combinação no 3D")
        self.combinacoes.itemSelectionChanged.connect(lambda: self.combinacao.setCurrentIndex(max(self.combinacoes.currentRow(), 0)))
        self.modos_tab.setToolTip("Clique numa linha para ver o modo no 3D")
        self.modos_tab.itemSelectionChanged.connect(self._modo_escolhido)
        verificacao = QWidget()
        lv = QVBoxLayout(verificacao)
        lv.setContentsMargins(0, 6, 0, 0)
        lv.setSpacing(8)
        lv.addLayout(cartoes)
        lv.addWidget(self.comparacao)
        figuras = QWidget()                                        # as vistas 3D do memorial, sem lugar na tela
        figuras.setFixedHeight(0)
        lf = QVBoxLayout(figuras)
        lf.setContentsMargins(0, 0, 0, 0)
        for rotulo, chave, _ in VISTAS:
            lf.addWidget(FiguraDaBarra(self, chave))
            lf.addWidget(QLabel(f"{rotulo}, na combinação escolhida na tela"))
        lv.addWidget(figuras)
        lv.addWidget(self.abas, 1)
        lv.addWidget(self.avisos)
        self.pagina_verificacao = verificacao
        self.paginas = QTabWidget()
        self.paginas.addTab(pagina, "Modelo")
        self.paginas.addTab(verificacao, "Verificação")
        self.paginas.setMinimumWidth(520)
        return self.paginas

    # --- cálculo -----------------------------------------------------------------------------------------------------
    def opcoes(self) -> pf.Opcoes:
        return pf.Opcoes(ponto_da_carga=self.ponto.currentData(), travada=self.travada.currentData(), finura=self.malha.currentData(),
                         torta=1 / self.torta.value(), ondulada=1 / self.ondulada.value(), residual=self.residual.isChecked(),
                         perna=self.perna.value() if self.soldado else 0.0, eletrodo=self.eletrodo.currentData())

    def calcular(self) -> bool:
        from estructo_ui.janelas import em_segundo_plano
        d, op = self.dados, self.opcoes()
        try:
            r = em_segundo_plano.executar(
                lambda aviso: pf.verificar(d, op, avanco=lambda texto, parte: aviso(int(100 * parte), 100, texto), cancelar=aviso.cancelar),
                "Analisando a barra por elementos finitos…", self, titulo="Perfil metálico por elementos finitos", com_aviso=True, cancelavel=True)
        except pf.Cancelado:
            self.estado.definir(FALHA, "cálculo cancelado")
            return False
        except ValueError as erro:
            self.estado.definir(FALHA, str(erro))
            return False
        self._mostrar(r)
        return True

    def pela_norma(self) -> bc.Verificacao | None:
        """O que governa a resistência na conta da calculadora; None quando ela não calcula a barra."""
        try:
            vs = [v for v in bc.calcular(self.dados).verificacoes if not v.nome.startswith(FORA_DA_RESISTENCIA)]
        except ValueError:
            return None
        return max(vs, key=lambda v: v.aproveitamento, default=None)

    # --- resultado ---------------------------------------------------------------------------------------------------
    def _mostrar(self, r: pf.ResultadoMEF) -> None:
        self.resultado = r
        t, n, c = tema.tokens(), un.formatar_numero, r.critica
        k = c.colapso
        teto = k.parada == pf.FOLGA
        self.ind_colapso.definir(("≥ " if teto else "") + _vezes(k.fator), f"{c.nome} · {k.parada.lower()}", t[cor_do_aproveitamento(k.aproveitamento)])
        menor = min(r.combinacoes, key=lambda x: x.critico)
        self.ind_flambagem.definir(_vezes(menor.critico), f"{menor.modos[0].tipo.lower()} · {menor.nome}" if menor.modos else "a barra não flamba")
        if r.soldas:
            pior = max(r.soldas, key=lambda s: s.pela_forca)
            self.ind_solda.definir(_pct(pior.pela_forca), f"{pior.mesa.lower()} · x = {n(pior.x, 2)} m",
                                   t[cor_do_aproveitamento(pior.pela_forca if all(s.aproveitamento <= 1 for s in r.soldas) else 2.0)])
        v = self.pela_norma()
        linhas = [("Por elementos finitos", ("até " if teto else "") + _pct(k.aproveitamento), f"{c.nome}: {k.parada.lower()}"),
                  ("Pela conta da norma", _pct(v.aproveitamento), v.modo or v.nome) if v else
                  ("Pela conta da norma", "—", "a calculadora não verifica esta barra pela norma")]
        _preencher(self.comparacao, linhas)
        for w in (self.combinacao, self.modo, self.combinacoes, self.modos_tab):
            w.blockSignals(True)
        self.combinacao.clear()
        self.combinacao.addItems([x.nome for x in r.combinacoes])
        self.combinacao.setCurrentIndex(r.combinacoes.index(c))
        _preencher(self.combinacoes, [(x.nome, f"{n(x.tensao.max(), 0)} MPa", _vezes(x.critico), x.modos[0].tipo if x.modos else "—",
                                       "—" if x.colapso is None else ("≥ " if x.colapso.parada == pf.FOLGA else "") + _vezes(x.colapso.fator))
                                      for x in r.combinacoes])
        for w in (self.combinacao, self.modo, self.combinacoes, self.modos_tab):
            w.blockSignals(False)
        self._tabela_da_solda(r)
        self.avisos.clear()
        sem = [x for x in r.combinacoes if x.colapso is None]
        for a in (*(("Colapso só nas combinações que podem governar, pela tensão e pelo fator crítico.",) if sem else ()),
                  *((f"Barra torta e chapas onduladas no colapso: {'; '.join(k.imperfeicao)}.",) if k.imperfeicao else ()), *r.avisos,
                  "Não verifica flecha, esbeltez nem o enrugamento da alma no apoio e sob carga concentrada."):
            self.avisos.addItem(a)
        self.barra.show()
        self.paginas.setCurrentWidget(self.pagina_verificacao)
        if not r.ok and k.fator >= 1:
            texto = "a solda entre a alma e as mesas não atende"
        else:
            texto = f"{r.secao.nome} {'atende' if r.ok else 'não atende'}: colapso com {'mais de ' if teto else ''}{n(k.fator, 2)} vezes a carga de cálculo"
        self.estado.definir(ATUALIZADO, f"{texto} · {len(r.malha.quads)} elementos", nao_atende=not r.ok)
        self._combinacao_mudou()
        self.vista.vista_inicial()

    def _tabela_da_solda(self, r: pf.ResultadoMEF) -> None:
        def forca(v: float) -> str:
            return f"{un.formatar_numero(un.de_interna(v, 'forca_por_comprimento', self.u_q), 2)} {self.u_q}"
        linhas = []
        for s in r.soldas:
            linhas += [(s.mesa, "Ao longo do cordão", forca(s.longitudinal), "5.4.5"),
                       ("", "Atravessada, no plano da alma", forca(s.transversal), "5.4.5"), ("", "Combinação", s.combinacao, ""), ("", "Seção", f"x = {un.formatar_numero(s.x, 2)} m", "")]
            for c in s.conferencias:
                medida = c.unidade == "mm"
                valor = (lambda v: f"{un.formatar_numero(v, 1)} mm") if medida else forca
                linhas += [("", c.titulo, f"{valor(c.sd)} {'≥' if medida else '≤'} {valor(c.rd)}", c.item),
                           ("", "Situação", ("✓" if c.ok else "✕") + ("" if medida else f" {_pct(c.aproveitamento)}"), "")]
        _preencher(self.soldas, linhas)

    def _combinacao_mudou(self) -> None:
        if self.resultado is None:
            return
        c = self.combinacao_atual()
        self.modo.blockSignals(True)
        self.modo.clear()
        self.modo.addItems([f"Modo {i}: {m.tipo.lower()} · {_vezes(m.fator)}" for i, m in enumerate(c.modos, 1)])
        self.modo.blockSignals(False)
        self.modos_tab.blockSignals(True)
        _preencher(self.modos_tab, [(str(i), m.tipo, _vezes(m.fator)) for i, m in enumerate(c.modos, 1)])
        self.modos_tab.blockSignals(False)
        for chave in (COLAPSO, PLASTICA):
            self.botoes[chave].setEnabled(c.colapso is not None)
        self.botoes[FLAMBAGEM].setEnabled(bool(c.modos))
        self.ver(self.qual if self.botoes[self.qual].isEnabled() else TENSAO)

    def _modo_escolhido(self) -> None:
        self.modo.setCurrentIndex(max(self.modos_tab.currentRow(), 0))
        if self.botoes[FLAMBAGEM].isEnabled():
            self.ver(FLAMBAGEM)

    def combinacao_atual(self) -> pf.Combinacao:
        return self.resultado.combinacoes[max(self.combinacao.currentIndex(), 0)]

    # --- 3D ----------------------------------------------------------------------------------------------------------
    @staticmethod
    def _corpos(secao, malha: pm.Malha, u: np.ndarray | None = None, escala: float = 0.0) -> tuple[list[vl.Corpo], np.ndarray]:
        dona = malha.chapa[malha.tira]
        pecas = []
        for i, c in enumerate(malha.contorno.chapas):
            k = int(np.argmax(dona == i))
            pecas.append(SimpleNamespace(nome=f"{c.nome} {i}", normal=malha.eixos[k, 2], t=c.t, grupo=lm.PERFIL, poligonos=(np.zeros((1, 3)),), barra=""))
        raios = {"": cc.da_secao(secao)} if secao.forma in ("I", "U", "L") and not do.e_dobrada(secao) else {}      # a linha média do dobrado já traz a curva
        g = SimpleNamespace(pecas=pecas, parafusos=(), soldas=(), base=None, raios=raios)
        return vl.corpos(g, malha.nos, malha.quads, dona, u, escala), dona

    def _previa(self, secao) -> None:
        """A barra ainda sem cálculo."""
        try:
            m = pm.gerar(pm.contorno(secao), self.dados.vao)
        except ValueError as erro:
            self.estado.definir(FALHA, str(erro))
            self.calcular_bt.setEnabled(False)
            return
        self.vista.mostrar(self._corpos(secao, m)[0])
        self.vista.vista_inicial()

    def redesenhar(self) -> None:
        r = self.resultado
        if r is None:
            return
        c, qual, m = self.combinacao_atual(), self.qual, r.malha
        i = max(self.modo.currentIndex(), 0)
        u = c.modos[i].forma if qual == FLAMBAGEM else c.u if qual == TENSAO else c.colapso.u
        maior = max(float(np.linalg.norm(u[:, :3], axis=1).max()), 1e-9)
        alvo = max(0.35 * r.secao.h, self.dados.vao / 40)                          # o maior deslocamento no desenho
        escala = 0.0 if not self.ver_deformada.isChecked() else alvo / maior if qual == FLAMBAGEM else max(1.0, alvo / maior)
        if qual == PLASTICA:
            v, titulo, maximo = 100 * c.colapso.plastica, "%", max(100 * float(c.colapso.plastica.max()), 0.1)
        elif qual == FLAMBAGEM:
            v, titulo, maximo = None, "relativo", 1.0
        else:
            v, titulo, maximo = (c.tensao if qual == TENSAO else c.colapso.tensao), "MPa", None
        lista, dona = self._corpos(r.secao, m, u, escala)
        if v is None:
            no = np.linalg.norm(u[:, :3], axis=1) / maior
            campo = {x.nome: no for x in lista}
        else:
            valores = vl.valores_nos_nos(len(m.nos), m.quads, dona, v)
            campo = {f"{p.nome} {k}": valores[k] for k, p in enumerate(m.contorno.chapas) if k in valores}
        self.modo.setVisible(qual == FLAMBAGEM)
        self.escala.setText("" if qual == FLAMBAGEM else f"Maior deslocamento: {un.formatar_numero(1000 * maior, 1)} mm"
                            + (f" · desenhado {un.formatar_numero(escala, 0 if escala >= 10 else 1)} vezes maior" if escala > 1.05 else ""))
        self.vista.mostrar(lista, None, campo, titulo, self.ver_malha.isChecked(), maximo)

    def ver(self, qual: str) -> None:
        self.qual = qual
        self.botoes[qual].setChecked(True)
        self.redesenhar()

    def closeEvent(self, evento) -> None:                       # noqa: N802 (nome do Qt)
        self.vista.encerrar()
        super().closeEvent(evento)


class FiguraDaBarra(QWidget):
    """O lugar de uma das vistas 3D no memorial; na tela não ocupa espaço."""

    def __init__(self, janela: JanelaPerfilMEF, qual: str) -> None:
        super().__init__()
        self.janela, self.qual = janela, qual
        self.setFixedHeight(0)

    def imagem_do_memorial(self, w: int, h: int):
        j, antes = self.janela, self.janela.qual
        j.ver(self.qual)
        img = j.vista.imagem_do_memorial(w, h)
        j.ver(antes)
        return img
