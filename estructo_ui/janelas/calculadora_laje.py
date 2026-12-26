"""P.12c-laje: calculadora de laje maciça isolada (Ferramentas › Calculadora › Laje, botão `calculadora.laje`).

À esquerda, a laje retangular (vãos entre eixos, h, cargas) e as vigas de bordo; à direita, λ e a direção de trabalho,
os momentos de cálculo por faixa (grelha do pavimento provisório) e a armadura de cada camada (Md, As calculada, As
mínima e a regra, bitola e espaçamento adotados), pelo mesmo motor das lajes maciças do modelo
(`lajes.calculadora`). A tela não calcula: monta a entrada e converte unidades na borda.

Abas «Planta positiva» e «Planta negativa»: as plantas de armação da laje pelo mesmo desenho das plantas do pavimento
(`lajes.calculadora.plantas`), na vista de documento comum (zoom, enquadrar).

Item 11 do 3º ranking de desempenho (13/12/2026), como o PG.34 do processamento global: o Calcular desenha as plantas
sem o arranjo fino dos textos (`laje_desenho.textos_rapidos`, ~85 % do desenho); «Otimizar textos» as refaz com o
arranjo completo, o mesmo desenho de antes, e o «Detalhe DXF» e o «Memorial PDF» otimizam sozinhos antes de gravar.
"""
from __future__ import annotations

import re

from PySide6.QtCore import QSize
from PySide6.QtWidgets import (
    QComboBox, QDoubleSpinBox, QHeaderView, QLabel, QLineEdit, QListWidget, QPushButton, QScrollArea, QSplitter,
    QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.aplicacoes import laje_desenho as ld
from estructo.lajes import calculadora as cl
from estructo.verificacao_do_elemento import LajeDoEdificio
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO, DESATUALIZADO, FALHA, CabecalhoFerramenta, FaixaEstado, FaixaInfo, aplicar_estilo, botao_principal,
    campo_numero, cartao, secao_formulario)
from estructo_ui.tema.qt import icone_claro
from estructo_ui.janelas import cenas_calculadoras as cenas
from estructo_ui.janelas.croqui_calculadora import CroquiLaje
from estructo_ui.janelas.esquema_3d import QuadroEsquema
from estructo_ui.exportar_calculadora import Exportador
from estructo_ui.textos_tela import nas_unidades_da_tela, sem_codigos

_numero = campo_numero
TIPOS_DE_LADO = (("Borda simples", "simples"), ("Laje vizinha igual", "vizinha"), ("Engaste perfeito", "engaste"))
ROTULOS_LADO = {"x0": "Esquerda (x = 0)", "x1": "Direita (x = lx)", "y0": "Embaixo (y = 0)", "y1": "Em cima (y = ly)"}


class CalculadoraLaje(QWidget):
    def __init__(self, parent: QWidget | None = None, calcular_ao_abrir: bool = True) -> None:
        super().__init__(parent)
        self.setWindowTitle("Calculadora de laje maciça")
        self.resize(1500, 900)
        self.resultado = None
        self.u_area = un.unidade_de_apresentacao("pressao")
        self.u_mom = un.unidade_de_apresentacao("momento")
        d = cl.DadosLajeIsolada()

        def carga(v):
            return _numero(0.0, 1e3, un.de_interna(v, "pressao", self.u_area), 3, self.u_area)

        self.nome = QLineEdit(d.nome)
        self.vao_x = _numero(0.5, 20.0, d.vao_x, 2, "m")
        self.vao_y = _numero(0.5, 20.0, d.vao_y, 2, "m")
        self.h = _numero(0.05, 0.60, d.h, 3, "m")
        self.permanente = carga(d.permanente)
        self.variavel = carga(d.variavel)
        self.b_viga = _numero(0.10, 1.0, d.b_viga, 3, "m")
        self.h_viga = _numero(0.20, 3.0, d.h_viga, 3, "m")

        # P.12c-laje5 (D-892): cada lado com a sua condição (borda simples, laje vizinha igual ou engaste perfeito)
        self.lados: dict[str, QComboBox] = {}
        for lado in ("x0", "x1", "y0", "y1"):
            cb = QComboBox()
            cb.setObjectName(f"ladoLaje_{lado}")
            for rotulo, tipo in TIPOS_DE_LADO:
                cb.addItem(rotulo, tipo)
            cb.setMinimumContentsLength(max(len(r) for r, _t in TIPOS_DE_LADO))
            self.lados[lado] = cb
        nota_cont = QLabel("Laje vizinha igual: do outro lado da viga, uma laje com os mesmos vãos, h e cargas, na "
                           "mesma grelha do modelo, com a plastificação sobre a viga. Engaste perfeito: a mesma "
                           "vizinha sem a plastificação só na viga comum (rotação nula nela); as bordas simples e os "
                           "lados de vizinha igual seguem plastificados, como no modelo.")
        nota_cont.setWordWrap(True)
        nota_cont.setObjectName("textoSecundario")

        secao = secao_formulario

        nota = QLabel("Vigas de bordo sem peso próprio (só a rigidez). O peso próprio da laje "
                      "entra pela grelha; as cargas acima são as adicionais. Materiais e cobrimento: os critérios "
                      "padrão das lajes.")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        self.secoes = {
            "Laje": secao("Laje", "▭", (("Nome", self.nome), ("Vão em x (eixos)", self.vao_x),
                                        ("Vão em y (eixos)", self.vao_y), ("Espessura h", self.h))),
            "Cargas": secao("Cargas", "↧", (("Permanente adicional", self.permanente),
                                            ("Variável (uso)", self.variavel))),
            "Continuidade": secao("Apoios da laje", "⇹", tuple((ROTULOS_LADO[lado], cb) for lado, cb in self.lados.items())
                                  + ((None, nota_cont),)),
            "Vigas de bordo": secao("Vigas de bordo", "▦", (("Largura", self.b_viga), ("Altura", self.h_viga),
                                                            (None, nota)))}
        self.calcular_bt = botao_principal("Calcular")
        self.calcular_bt.setShortcut("F5")
        self.calcular_bt.clicked.connect(self.calcular)
        # item 11 (13/12/2026): o arranjo fino dos textos das plantas, sob pedido (o Calcular desenha o rápido)
        self.otimizar_bt = QPushButton("Otimizar textos")
        self.otimizar_bt.setObjectName("botaoOtimizarTextosLaje")
        self.otimizar_bt.setIcon(icone_claro("textos"))
        self.otimizar_bt.setIconSize(QSize(20, 20))
        self.otimizar_bt.setProperty("papel", "secundario")
        self.otimizar_bt.setMinimumHeight(40)                  # botões grandes (AB.1), na altura do Calcular
        self.otimizar_bt.setToolTip("Refaz as plantas com o arranjo completo dos textos (o Calcular desenha o "
                                    "arranjo rápido, com alguma sobreposição; o Detalhe DXF e o Memorial PDF saem "
                                    "sempre otimizados)")
        self.otimizar_bt.setEnabled(False)
        self.otimizar_bt.clicked.connect(lambda *_: self.otimizar_textos())
        self._resolvida = None                                 # o resultado do último Calcular (para otimizar)
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("textoErro")
        self.estado = FaixaEstado()

        entrada = QWidget()
        col = QVBoxLayout(entrada)
        col.setContentsMargins(0, 0, 6, 0)
        col.setSpacing(10)
        # AB.3 (06/12/2026): planta esquemática da laje no alto, viva com os campos (antes do Calcular)
        self.croqui = CroquiLaje()
        col.addWidget(cartao(QuadroEsquema(self.croqui, lambda: cenas.laje(self.croqui), "Planta"), "Esquema"))
        for sec in self.secoes.values():
            col.addWidget(sec)
        col.addWidget(self.erro)
        col.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidget(entrada)
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        rolagem.setMinimumWidth(400)

        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        self.tabela = QTableWidget(0, 8)
        self.tabela.setObjectName("tabelaCamadasLaje")
        self.tabela.setHorizontalHeaderLabels(("Camada", "Direção", "Lado", f"Md ({self.u_mom}/m)", "As calc (cm²/m)",
                                               "As mín (cm²/m)", "Adotada", "Situação"))
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        self.avisos = QListWidget()
        self.avisos.setWordWrap(True)
        aba_resultados = QWidget()
        lr = QVBoxLayout(aba_resultados)
        lr.addWidget(self.resumo)
        lr.addWidget(self.tabela, 2)
        lr.addWidget(QLabel("Avisos"))
        lr.addWidget(self.avisos, 1)
        # plantas de armação da laje (mesmo desenho das plantas do pavimento), uma aba por face
        self.documentos: dict = {}
        self.vistas: dict = {}
        self._lugar_planta: dict = {}
        self.abas = QTabWidget()
        self.abas.setObjectName("abasCalculadoraLaje")
        self.abas.addTab(aba_resultados, "Resultados")
        for face, titulo in ((cl.FACE_POSITIVA, "Planta positiva"), (cl.FACE_NEGATIVA, "Planta negativa")):
            aba = QWidget()
            self._lugar_planta[face] = QVBoxLayout(aba)
            self._lugar_planta[face].setContentsMargins(0, 0, 0, 0)
            self.vistas[face] = None
            self.abas.addTab(aba, titulo)
        direita = QWidget()
        coluna_dir = QVBoxLayout(direita)
        coluna_dir.setContentsMargins(0, 0, 0, 0)
        coluna_dir.addWidget(self.estado)
        coluna_dir.addWidget(self.abas, 1)
        self.divisor = QSplitter()
        self.divisor.addWidget(rolagem)
        self.divisor.addWidget(direita)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([460, 1040])

        cabecalho = self._cabecalho = CabecalhoFerramenta("Calculadora de laje maciça")
        cabecalho.adicionar_acao(self.calcular_bt)
        # P.12d6 (07/12/2026): detalhe de armaduras em DXF e memorial de cálculo em PDF
        self.exportador = Exportador(self, "Calculadora de laje maciça", documentos=self._documentos_otimizados,
                                     antes_do_memorial=self.otimizar_textos).no_cabecalho(cabecalho)
        cabecalho.acoes.insertWidget(0, self.otimizar_bt)
        corpo = QWidget()
        cc = QVBoxLayout(corpo)
        cc.setContentsMargins(12, 10, 12, 10)
        self.faixa_info = FaixaInfo("Cálculo isolado · não vinculado ao modelo · grelha do pavimento e o mesmo "
                                    "dimensionamento das lajes maciças do modelo", f"m · {self.u_area}")
        cc.addWidget(self.faixa_info)
        self._corpo, self._entrada = cc, rolagem
        self.painel_verificacao = None                      # R.15: o resultado da laje do modelo que abriu a calculadora
        cc.addWidget(self.divisor, 1)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)
        for w in entrada.findChildren(QDoubleSpinBox):
            w.valueChanged.connect(self._entrada_mudou)
        for cb in self.lados.values():
            cb.currentIndexChanged.connect(self._entrada_mudou)
        self.nome.textChanged.connect(self._atualizar_croqui)
        self._atualizar_croqui()
        if calcular_ao_abrir:                       # JA.6: o programa abre a janela e calcula logo depois
            self.calcular()
        aplicar_estilo(self)

    def _atualizar_croqui(self, *_args) -> None:
        self.croqui.definir(self.nome.text().strip() or "L1", self.vao_x.value(), self.vao_y.value(), self.h.value(),
                            self.b_viga.value(), {lado: cb.currentData() for lado, cb in self.lados.items()},
                            self.h_viga.value())

    def _entrada_mudou(self, *_args) -> None:
        self._atualizar_croqui()
        if self.estado.estado == ATUALIZADO:
            self.estado.definir(DESATUALIZADO, "os dados mudaram depois do último cálculo; clique em Calcular (F5)")

    def dados(self) -> cl.DadosLajeIsolada:
        p = lambda w: un.para_interna(w.value(), "pressao", self.u_area)      # noqa: E731
        return cl.DadosLajeIsolada(self.nome.text().strip() or "L1", self.vao_x.value(), self.vao_y.value(),
                                   self.h.value(), p(self.permanente), p(self.variavel), self.b_viga.value(),
                                   self.h_viga.value(),
                                   continuos=tuple(lado for lado, cb in self.lados.items()
                                                   if cb.currentData() != "simples"),
                                   continuidade={lado: cb.currentData() for lado, cb in self.lados.items()
                                                 if cb.currentData() != "simples"})

    def calcular(self) -> bool:
        # IU.F23 (06/12/2026): a solução da grelha e as plantas (~3 s) rodam fora da linha da interface, com a janela
        # de andamento; a tela só se monta depois, com o mesmo resultado
        from estructo_ui.janelas import em_segundo_plano
        try:
            dados = self.dados()
            res, docs, erro_planta = em_segundo_plano.executar(lambda: _resolver_e_desenhar(dados),
                                                                "Calculando a laje…", self, titulo="Calculadora de laje")
        except ValueError as erro:
            return self._falhar(str(erro))
        lp = res.laje
        self._resolvida = res
        if lp.erro is not None or lp.dimensionamento is None:
            return self._falhar(str(lp.erro))
        self._mostrar(res, docs, erro_planta, self.dados())
        return True

    def _falhar(self, motivo: str) -> bool:
        """Sem cálculo, a tela não mostra o resultado de outros dados (as plantas ficam as do último cálculo)."""
        self.erro.setText(f"⚠ {motivo}")
        self.estado.definir(FALHA, motivo)
        self.resultado = None
        self.resumo.setText("")
        self.tabela.setRowCount(0)
        self.avisos.clear()
        return False

    def mostrar_elemento(self, verificacao, resolvida, dados=None, modelo_mudou: bool = False) -> None:
        """R.15: abre com a laje do modelo (`verificacao_do_elemento.LajeDoEdificio`): as armaduras e as plantas do último
        processamento. `dados`: a entrada equivalente da maciça retangular; sem ela (nervurada, treliçada, recortada…), a
        entrada da calculadora, que só representa a maciça retangular, sai da tela."""
        from estructo_ui.janelas import em_segundo_plano
        from estructo_ui.janelas.painel_verificacao import PainelVerificacao, por_painel
        lp = resolvida.laje
        macica = lp.nervurada is None and lp.trelicada is None
        por_painel(self, self._corpo, PainelVerificacao(
            verificacao, "Os campos trazem a laje isolada equivalente: calcular de novo resolve só ela, com as vizinhas iguais "
            "a ela, e não altera o modelo." if dados is not None else "", modelo_mudou,
            com_tabela=not macica), self.faixa_info, cabecalho=self._cabecalho)     # as camadas da maciça já saem embaixo
        if dados is not None:
            self._preencher(dados)
        else:
            self._entrada.hide()
            self.calcular_bt.hide()
        if not lp.ok or lp.dimensionamento is None:
            self.erro.setText(f"⚠ {lp.erro}")
            self.resumo.setText("Sem armadura: " + sem_codigos(str(lp.erro)))
            self.estado.definir(FALHA, sem_codigos(str(lp.erro)))
            return
        self._resolvida = resolvida
        docs, erro = em_segundo_plano.executar(lambda: _plantas(resolvida, rapidos=True), "Desenhando as plantas da laje…",
                                               self, titulo="Calculadora de laje")
        self._mostrar(resolvida, docs, erro, dados)
        self.estado.definir(ATUALIZADO, "resultado do último processamento do edifício", nao_atende=not verificacao.ok)

    def _preencher(self, d: cl.DadosLajeIsolada) -> None:
        self.nome.setText(d.nome)
        for campo, v in ((self.vao_x, d.vao_x), (self.vao_y, d.vao_y), (self.h, d.h), (self.b_viga, d.b_viga),
                         (self.h_viga, d.h_viga), (self.permanente, un.de_interna(d.permanente, "pressao", self.u_area)),
                         (self.variavel, un.de_interna(d.variavel, "pressao", self.u_area))):
            campo.setValue(v)
        for lado, cb in self.lados.items():
            cb.setCurrentIndex(cb.findData(d.tipo_do_lado(lado)))

    def _mostrar(self, res, docs, erro_planta, d) -> None:
        """O resultado da laje (`res.laje`) no resumo, na tabela, nos avisos e nas plantas; `d`: a entrada (None sem ela)."""
        lp = res.laje
        self.erro.setText("")
        self.resultado = lp
        pa, dim = lp.painel, lp.dimensionamento
        tipo = "armada em uma direção" if pa.uma_direcao else "armada em cruz"
        self.resumo.setText(
            f"<b>{lp.nome}</b>: lx = {un.formatar_numero(pa.lx, 2)} m, ly = {un.formatar_numero(pa.ly, 2)} m, "
            f"λ = {un.formatar_numero(pa.lam, 2)} ({tipo}; barras principais em {pa.direcao_principal}); "
            f"h = {un.formatar_numero(100 * pa.h, 1)} cm; fck {un.formatar_numero(dim.parametros.fck, 0)} MPa.")
        partes = []
        for tipo, rotulo in (("engaste", "engaste perfeito"),
                             ("vizinha", "laje vizinha" if isinstance(res, LajeDoEdificio) else "laje vizinha igual")):
            lados = [lado for lado in pa.apoios
                     if d is not None and d.tipo_do_lado(lado) == tipo and getattr(pa.apoios[lado], "vizinha", None)]
            if lados:
                partes.append(f"{rotulo}: " + ", ".join(lados))
        if partes:
            self.resumo.setText(self.resumo.text() + " Lados contínuos (" + "; ".join(partes) + ").")
        self.tabela.setRowCount(len(dim.camadas))
        for i, c in enumerate(dim.camadas):
            md = un.de_interna(c.md, "momento", self.u_mom)
            valores = (c.papel, c.direcao, c.lado or "—", un.formatar_numero(md, 3),
                       un.formatar_numero(c.as_calc, 2), f"{un.formatar_numero(c.as_min, 2)} ({_regra(c.regra_min)})",
                       f"Ø {un.formatar_numero(c.bitola, 1)} c/ {un.formatar_numero(100 * c.espacamento, 1)} "
                       f"({un.formatar_numero(c.as_efetiva, 2)})", "Atende" if c.ok else "Não atende")
            for j, v in enumerate(valores):
                self.tabela.setItem(i, j, QTableWidgetItem(str(v)))
        self.avisos.clear()
        for a in lp.avisos:
            self.avisos.addItem(sem_codigos(str(a)))
        if self.avisos.count() == 0:
            self.avisos.addItem("Sem avisos.")
        self._desenhar(res, docs, erro_planta)
        self.estado.definir(ATUALIZADO, "todas as camadas atendem" if dim.ok else "há camada que não atende",
                            nao_atende=not dim.ok)

    def otimizar_textos(self) -> bool:
        """As plantas do último Calcular com o arranjo completo dos textos (o desenho de antes do item 11), fora da
        linha da interface. Já otimizadas ou sem resultado: nada. Devolve se há plantas otimizadas na tela."""
        docs = [d for d in self.documentos.values() if d is not None]
        if not docs or self._resolvida is None:
            return False
        if not any(ld.tem_textos_rapidos(d) for d in docs):
            return True
        from estructo_ui.janelas import em_segundo_plano
        res = self._resolvida
        novos, erro = em_segundo_plano.executar(lambda: _plantas(res), "Otimizando os textos das plantas…", self,
                                                titulo="Calculadora de laje")
        self._desenhar(res, novos, erro)
        return erro is None

    def _documentos_otimizados(self) -> list:
        """Os documentos do «Detalhe DXF»: sempre com o arranjo completo dos textos."""
        self.otimizar_textos()
        return [d for d in self.documentos.values() if d is not None]

    def _desenhar(self, res, docs=None, erro=None) -> None:
        """Plantas positiva e negativa na vista de documento; sem armadura numa face, o aviso no lugar da planta."""
        from estructo_ui.desenho2d.documento_vista import VistaDocumento
        if docs is None and erro is None:
            docs, erro = _plantas(res)
        self.documentos = {d.aplicacao["face"]: d for d in docs}
        self.otimizar_bt.setEnabled(any(ld.tem_textos_rapidos(d) for d in docs))
        for face, lugar in self._lugar_planta.items():
            antiga = self.vistas.get(face)
            if antiga is not None:
                antiga.setParent(None)
                antiga.deleteLater()
            doc = self.documentos.get(face)
            if doc is None:
                motivo = "planta indisponível: " + re.sub(r"\s*\(?\bD-\d+\)?", "", str(erro)) if erro else "sem armadura nesta face"
                vista = QLabel(f"⚠ {motivo[0].upper()}{motivo[1:]}.")
                vista.setWordWrap(True)
            else:
                vista = VistaDocumento(doc)
            self.vistas[face] = vista
            lugar.addWidget(vista)
            if doc is not None:
                vista.enquadrar()


def _regra(texto: str) -> str:
    """A origem do As mínimo na tela: sem o código da dúvida e sem citar outro programa, nas unidades da tela."""
    texto = re.sub(r"(\d)\.(\d+ kN)", r"\1,\2", texto)
    return nas_unidades_da_tela(re.sub(r"\s*\(como o TQS\)|como o TQS[:;,]?\s*", "", sem_codigos(texto)))


def _plantas(res, rapidos: bool = False):
    """(documentos, erro) das plantas da laje calculada; a falha no desenho não derruba o cálculo. `rapidos` (item 11):
    sem o arranjo fino dos textos (PG.34)."""
    try:
        with ld.textos_rapidos(rapidos):
            return (res.plantas() if isinstance(res, LajeDoEdificio) else cl.plantas(res)), None      # R.15: a do modelo
    except (ValueError, KeyError, IndexError, ZeroDivisionError) as e:
        return [], e


def _resolver_e_desenhar(dados):
    """Parte de domínio do Calcular (sem Qt), para rodar fora da linha da interface; as plantas com o arranjo rápido
    dos textos (item 11 do 3º ranking de desempenho)."""
    res = cl.resolver(dados)
    lp = res.laje
    if lp.erro is not None or lp.dimensionamento is None:
        return res, None, None
    docs, erro = _plantas(res, rapidos=True)
    return res, docs, erro
