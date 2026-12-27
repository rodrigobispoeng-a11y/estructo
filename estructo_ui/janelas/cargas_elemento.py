"""K.4c: cargas lançadas numa laje (por área) ou numa viga (linear). Sem cálculo aqui: a tela edita a lista de
`CargaAplicada` e a janela principal grava pelo comando de domínio `alterar` (desfaz com Ctrl+Z).

Uma linha por carga: natureza (permanente ou variável), valor na unidade do perfil, descrição. A carga escolhida na
biblioteca NBR 6120 (D.2C) entra com a origem gravada e fica travada (valor e natureza são os da tabela); para outro
valor, remova e digite.

K.4d: na laje, uma segunda tabela traz as cargas lineares sobre ela (paredes): natureza, valor em kN/m (na unidade do
perfil), a polilinha em planta em metros ("x; y | x; y | ...", coordenadas da planta) e a descrição.

D-463 (22/11/2026): a carga linear (na viga e nas paredes sobre a laje) pode vir de uma parede pré-definida («Parede…»:
bloco cerâmico ou de concreto 14/19 cm, parapeito, drywall, caixilhos), informando só a altura; a linha fica travada
com a origem gravada e dois cliques nela reabrem a escolha.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from estructo.cargas import alvenarias as alv
from estructo.cargas import somatorios as som
from estructo.modelo import elementos as el
from estructo.tqs.catalogos import AREA, CONCENTRADA, LINEAR, PAREDE, TABELA_CODIGO
from estructo.unidades import de_interna, formatar_numero, ler_numero, para_interna, unidade_de_apresentacao
from estructo_ui.entrada import BarraAplicarCancelar
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COLUNAS = ("Natureza", "Valor", "Unidade", "Descrição", "Caso")
COLUNAS_LINEARES = ("Natureza", "Valor", "Unidade", "Pontos (m): x; y | x; y", "Descrição", "Caso")
GRANDEZA = {"Laje": "pressao", "Viga": "forca_por_comprimento"}
DICA_PAREDE = "Parede pré-definida (peso × altura): dois cliques para trocar o tipo ou a altura"
AVISO_TQS = "Ainda não validado: os somatórios se conferem no K.7."


class JanelaCargasElemento(QDialog):
    def __init__(self, elemento, tipo: str, perfil: str = "TQS", biblioteca=None, pai: QWidget | None = None, *,
                 pasta: str = "", casos=None, catalogo=None) -> None:
        super().__init__(pai)
        # D-460: os casos de carga do edifício (padrões e do usuário); sem edifício, só os padrões
        from estructo.modelo.casos_carga import padrao
        self.casos = list(casos) if casos else [padrao(n) for n in el.NATUREZAS_CARGA]
        self.setObjectName("janelaCargasElemento")
        self.setWindowTitle(f"Cargas: {elemento.nome}")
        self.resize(760, 420)
        self.tipo = tipo
        self.grandeza = GRANDEZA[tipo]
        self.perfil = perfil
        self.unidade = unidade_de_apresentacao(self.grandeza, perfil)
        # D-1017: na viga, a linha pode ser por área (kN/m² sobre a largura da viga, viga faixa)
        self.unidade_area = unidade_de_apresentacao("pressao", perfil) if tipo == "Viga" else None
        self.biblioteca = biblioteca
        self.pasta = pasta
        self.catalogo = catalogo                          # CT.1: tabelas de norma e cargas por código da instalação
        self._origens: list[dict | None] = []
        self._trechos: list = []                          # D-467: trecho da carga na viga (None = inteira)
        self._regioes: list = []                          # D-468: polígono da carga na laje (None = inteira)
        self._exibidos: list[tuple[str, float, bool]] = []      # (texto mostrado, valor interno, por área): sem edição, vale o exato
        coluna = QVBoxLayout(self)
        onde = ("Carga por área na laje (contorno até o eixo das vigas, menos furos e aberturas)" if tipo == "Laje"
                else "Carga linear ao longo do eixo da viga, ou por área sobre a largura dela (escolha a unidade na "
                "linha; a carga por área vale valor × b, para a viga faixa)")
        explica = QLabel(f"{onde}. O peso próprio sai da geometria e não entra aqui.")
        explica.setWordWrap(True)
        coluna.addWidget(explica)
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setObjectName("tabelaCargasElemento")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.verticalHeader().hide()
        self.tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        coluna.addWidget(self.tabela, 1)
        botoes = QHBoxLayout()
        self.botao_adicionar = QPushButton("Adicionar")
        self.botao_biblioteca = QPushButton("Da biblioteca…")
        self.botao_remover = QPushButton("Remover")
        self.botao_parede = QPushButton("Parede…")
        self.botao_parede.setToolTip("Parede pré-definida: escolha o tipo e informe só a altura")
        self.botao_parede.setVisible(tipo == "Viga")
        for b in (self.botao_adicionar, self.botao_parede, self.botao_biblioteca, self.botao_remover):
            botoes.addWidget(b)
        botoes.addStretch(1)
        coluna.addLayout(botoes)
        todas = getattr(elemento, "excecoes", None)
        excecoes = sum(1 for campos in (todas.values() if isinstance(todas, dict) else ())
                       if isinstance(campos, dict) and "cargas" in campos)
        if excecoes:                  # D-60: a janela edita o elemento base; a exceção da ocorrência continua valendo
            aviso = QLabel(f"{excecoes} ocorrência(s) desta planta têm cargas próprias (exceção) e não mudam aqui.")
            aviso.setObjectName("avisoExcecao")
            aviso.setWordWrap(True)
            coluna.addWidget(aviso)
        self.tabela_lineares = None
        if tipo == "Laje":
            self._montar_lineares(coluna, elemento)
        self.nota = QLabel(AVISO_TQS)
        self.nota.setObjectName("avisoTqs")
        pintar(self.nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.nota)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.botao_adicionar.clicked.connect(lambda: self.adicionar())
        self.botao_biblioteca.clicked.connect(lambda: self.escolher_da_biblioteca())
        self.botao_parede.clicked.connect(lambda: self.adicionar_parede())
        self.tabela.cellDoubleClicked.connect(lambda r, _c: self.editar_parede(r))
        self.botao_remover.clicked.connect(self.remover)
        self.tabela.itemChanged.connect(lambda *_: self._conferir())
        self.barra.aplicar.connect(self._aceitar)
        self.barra.cancelar.connect(self.reject)
        for c in elemento.cargas:
            self._linha(c)
        for c in getattr(elemento, "cargas_lineares", []) if tipo == "Laje" else ():
            self._linha_linear(c)
        self._conferir()

    # --- cargas lineares na laje (K.4d) --------------------------------------------------------------
    def _montar_lineares(self, coluna, elemento) -> None:
        self.unidade_linear = unidade_de_apresentacao("forca_por_comprimento", self.perfil)
        self._exibidos_lineares: list[tuple[str, float, str, list]] = []
        self._origens_lineares: list[dict | None] = []
        titulo = QLabel("Cargas lineares sobre a laje (paredes): a polilinha fica dentro da laje ou na borda; na borda, "
                        "sobre a viga, a carga vai à viga no modelo.")
        titulo.setWordWrap(True)
        coluna.addWidget(titulo)
        self.tabela_lineares = QTableWidget(0, len(COLUNAS_LINEARES))
        self.tabela_lineares.setObjectName("tabelaCargasLineares")
        self.tabela_lineares.setHorizontalHeaderLabels(COLUNAS_LINEARES)
        self.tabela_lineares.verticalHeader().hide()
        self.tabela_lineares.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabela_lineares.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        coluna.addWidget(self.tabela_lineares, 1)
        botoes = QHBoxLayout()
        self.botao_adicionar_linear = QPushButton("Adicionar parede")
        self.botao_remover_linear = QPushButton("Remover parede")
        self.botao_parede_linear = QPushButton("Parede pré-definida…")
        self.botao_parede_linear.setToolTip("Escolha o tipo e informe só a altura; depois digite os pontos")
        for b in (self.botao_adicionar_linear, self.botao_parede_linear, self.botao_remover_linear):
            botoes.addWidget(b)
        botoes.addStretch(1)
        coluna.addLayout(botoes)
        self.botao_adicionar_linear.clicked.connect(lambda: self.adicionar_linear())
        self.botao_remover_linear.clicked.connect(self.remover_linear)
        self.botao_parede_linear.clicked.connect(lambda: self.adicionar_parede(linear=True))
        self.tabela_lineares.cellDoubleClicked.connect(lambda r, _c: self.editar_parede(r, linear=True))
        self.tabela_lineares.itemChanged.connect(lambda *_: self._conferir())
        todas = getattr(elemento, "excecoes", None)
        if any(isinstance(c, dict) and "cargas_lineares" in c for c in (todas.values() if isinstance(todas, dict)
                                                                        else ())):
            aviso = QLabel("Há ocorrências desta planta com paredes próprias (exceção); elas não mudam aqui.")
            aviso.setObjectName("avisoExcecaoLinear")
            coluna.addWidget(aviso)

    def _linha_linear(self, carga: el.CargaLinearLaje) -> None:
        t = self.tabela_lineares
        r = t.rowCount()
        t.blockSignals(True)
        t.insertRow(r)
        natureza = QComboBox()
        natureza.addItems(el.NATUREZAS_CARGA)
        natureza.setCurrentText(carga.natureza)
        natureza.currentTextChanged.connect(lambda *_: self._conferir())
        t.setCellWidget(r, 0, natureza)
        valor = QTableWidgetItem(formatar_numero(de_interna(carga.valor, "forca_por_comprimento",
                                                            self.unidade_linear), 3))
        valor.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        unidade = QTableWidgetItem(self.unidade_linear)
        unidade.setFlags(unidade.flags() & ~Qt.ItemFlag.ItemIsEditable)
        pontos = QTableWidgetItem(texto_dos_pontos(carga.pontos))
        descricao = QTableWidgetItem(carga.descricao)
        if alv.da_origem(carga.origem):                 # D-463: parede pré-definida, valor = peso × altura
            natureza.setEnabled(False)
            for item in (valor, descricao):
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                item.setToolTip(DICA_PAREDE)
        elif carga.origem is not None and carga.origem.get("tabela") == TABELA_CODIGO:     # CT.1: carga por código
            natureza.setEnabled(False)
            for item in (valor, descricao):
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                item.setToolTip("Da biblioteca: " + som.descricao_da_carga(carga))
        for k, item in ((1, valor), (2, unidade), (3, pontos), (4, descricao)):
            t.setItem(r, k, item)
        t.setCellWidget(r, 5, self._combo_caso(natureza, carga.caso))
        self._exibidos_lineares.append((valor.text(), carga.valor, pontos.text(), list(carga.pontos)))
        self._origens_lineares.append(carga.origem)
        t.blockSignals(False)

    def adicionar_linear(self, natureza: str = "Permanente", valor: float = 0.0, pontos=None,
                         descricao: str = "parede") -> None:
        self._linha_linear(el.CargaLinearLaje(list(pontos or []), natureza, valor, descricao))
        self.tabela_lineares.selectRow(self.tabela_lineares.rowCount() - 1)
        self._conferir()

    def remover_linear(self) -> None:
        t = self.tabela_lineares
        for r in sorted({i.row() for i in t.selectionModel().selectedRows()}, reverse=True):
            t.removeRow(r)
            del self._exibidos_lineares[r]
            del self._origens_lineares[r]
        self._conferir()

    def cargas_lineares(self) -> list[el.CargaLinearLaje]:
        """As paredes na unidade interna (kN/m, m); ValueError com a linha se o valor ou os pontos não se leem."""
        if self.tabela_lineares is None:
            return []
        t = self.tabela_lineares
        saida = []
        for r in range(t.rowCount()):
            mostrado, exato, pontos_mostrados, pontos_exatos = self._exibidos_lineares[r]
            texto, texto_pontos = t.item(r, 1).text(), t.item(r, 3).text()
            try:
                valor = exato if texto == mostrado else para_interna(ler_numero(texto), "forca_por_comprimento",
                                                                     self.unidade_linear)
                pontos = pontos_exatos if texto_pontos == pontos_mostrados else pontos_do_texto(texto_pontos)
            except ValueError as erro:
                raise ValueError(f"parede {r + 1}: {erro}") from None
            if len(pontos) < 2:
                raise ValueError(f"parede {r + 1}: a polilinha precisa de pelo menos 2 pontos")
            saida.append(el.CargaLinearLaje(pontos, t.cellWidget(r, 0).currentText(), valor,
                                            t.item(r, 4).text().strip(), self._origens_lineares[r],
                                            t.cellWidget(r, 5).currentData() or ""))
        return saida

    # --- paredes pré-definidas (D-463) -----------------------------------------------------------------
    def perguntar_parede(self, codigo: str = "", altura: float | None = None) -> tuple[str, float] | None:
        """(código, altura) escolhidos na janela «Parede»; None se cancelou. Gancho dos testes."""
        from estructo_ui.janelas.parede import JanelaParede
        j = JanelaParede(codigo or self._ultima_parede[0], altura, self.perfil, self)
        if j.exec() != QDialog.DialogCode.Accepted:
            return None
        return j.escolha()

    _ultima_parede: tuple[str, float | None] = ("", None)

    def _carga_da_parede(self, codigo: str, altura: float) -> tuple[float, str, dict]:
        self._ultima_parede = (codigo, None)
        return alv.carga_linear(codigo, altura), alv.descricao(codigo, altura), alv.origem(codigo, altura)

    def adicionar_parede(self, linear: bool = False, codigo: str = "") -> bool:
        """Na viga: uma carga linear a mais. Na laje (`linear`): uma parede sobre a laje, sem pontos (digite-os).
        `codigo`: a parede já escolhida na biblioteca (a janela pede só a altura)."""
        escolha = self.perguntar_parede(codigo)
        if escolha is None:
            return False
        q, texto, origem = self._carga_da_parede(*escolha)
        if linear:
            self._linha_linear(el.CargaLinearLaje([], "Permanente", q, texto, origem))
            self.tabela_lineares.selectRow(self.tabela_lineares.rowCount() - 1)
        else:
            self._linha(el.CargaAplicada("Permanente", q, texto, origem))
            self.tabela.selectRow(self.tabela.rowCount() - 1)
        self._conferir()
        return True

    def editar_parede(self, r: int, linear: bool = False) -> bool:
        """Dois cliques numa linha de parede pré-definida: troca o tipo ou a altura (natureza e caso ficam)."""
        origens = self._origens_lineares if linear else self._origens
        atual = alv.da_origem(origens[r]) if 0 <= r < len(origens) else None
        if atual is None:
            return False
        escolha = self.perguntar_parede(*atual)
        if escolha is None:
            return False
        q, texto, origem = self._carga_da_parede(*escolha)
        t = self.tabela_lineares if linear else self.tabela
        col_descricao = 4 if linear else 3
        t.blockSignals(True)
        t.item(r, 1).setText(formatar_numero(de_interna(q, "forca_por_comprimento", self.unidade_linear if linear
                                                        else self.unidade), 3))
        t.item(r, col_descricao).setText(texto)
        t.blockSignals(False)
        origens[r] = origem
        if linear:
            m, _v, tp, pe = self._exibidos_lineares[r]
            self._exibidos_lineares[r] = (t.item(r, 1).text(), q, tp, pe)
        else:
            self._exibidos[r] = (t.item(r, 1).text(), q, False)
        self._conferir()
        return True

    # --- caso de carga (D-460) ------------------------------------------------------------------------
    def _combo_caso(self, natureza: QComboBox, atual: str, travada: bool = False) -> QComboBox:
        """Os casos da natureza escolhida; trocar a natureza volta ao caso padrão dela."""
        from estructo_ui.janelas.carga_pontual import rotulo_do_caso
        combo = QComboBox()

        def encher(manter: str = "") -> None:
            combo.blockSignals(True)
            combo.clear()
            for c in self.casos:
                if c.natureza == natureza.currentText():
                    combo.addItem(rotulo_do_caso(c), c.id)
            combo.setCurrentIndex(max(combo.findData(manter), 0))
            combo.blockSignals(False)
        encher(atual)
        natureza.currentTextChanged.connect(lambda *_: encher())
        combo.setEnabled(len(self.casos) > len(el.NATUREZAS_CARGA))
        return combo

    # --- linhas ------------------------------------------------------------------------------------
    def _linha(self, carga: el.CargaAplicada) -> None:
        r = self.tabela.rowCount()
        self.tabela.blockSignals(True)
        self.tabela.insertRow(r)
        travada = carga.origem is not None
        natureza = QComboBox()
        natureza.addItems(el.NATUREZAS_CARGA)
        natureza.setCurrentText(carga.natureza)
        natureza.setEnabled(not travada)
        natureza.currentTextChanged.connect(lambda *_: self._conferir())
        self.tabela.setCellWidget(r, 0, natureza)
        area = bool(getattr(carga, "por_area", False)) and self.unidade_area is not None
        valor = QTableWidgetItem(formatar_numero(de_interna(carga.valor, *self._grandeza_da_linha(area)), 3))
        valor.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        unidade = QTableWidgetItem(self.unidade_area if area else self.unidade)
        unidade.setFlags(unidade.flags() & ~Qt.ItemFlag.ItemIsEditable)
        descricao = QTableWidgetItem(som.descricao_da_carga(carga) if travada else carga.descricao)
        if travada:
            dica = DICA_PAREDE if alv.da_origem(carga.origem) else "Da biblioteca: " + som.descricao_da_carga(carga)
            for item in (valor, descricao):
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                item.setToolTip(dica)
        for k, item in ((1, valor), (2, unidade), (3, descricao)):
            self.tabela.setItem(r, k, item)
        if self.unidade_area is not None:          # D-1017: kN/m ou kN/m² (por área sobre a largura da viga)
            combo = QComboBox()
            combo.addItems([self.unidade, self.unidade_area])
            combo.setCurrentIndex(1 if area else 0)
            combo.setEnabled(not travada)
            combo.setToolTip("Linear ao longo do eixo, ou por área sobre a largura da viga (valor × b)")
            combo.currentIndexChanged.connect(lambda *_: self._conferir())
            self.tabela.setCellWidget(r, 2, combo)
        self.tabela.setCellWidget(r, 4, self._combo_caso(natureza, carga.caso, travada))
        t = getattr(carga, "trecho", None)
        if t is not None:
            descricao.setToolTip(f"Só no trecho de {formatar_numero(t[0], 2)} a {formatar_numero(t[1], 2)} m do eixo "
                                 "(lançado na planta)")
        regiao = getattr(carga, "regiao", None)
        if regiao:
            descricao.setToolTip("Só na região lançada na planta")
        self._trechos.append(t)
        self._regioes.append(regiao)
        self._origens.append(carga.origem)
        self._exibidos.append((valor.text(), carga.valor, area))
        self.tabela.blockSignals(False)

    def _grandeza_da_linha(self, area: bool) -> tuple[str, str]:
        return ("pressao", self.unidade_area) if area else (self.grandeza, self.unidade)

    def por_area(self, r: int) -> bool:
        """D-1017: a linha r da viga está por área (kN/m² sobre a largura)."""
        combo = self.tabela.cellWidget(r, 2) if self.unidade_area is not None else None
        return isinstance(combo, QComboBox) and combo.currentIndex() == 1

    def adicionar(self, natureza: str = "Permanente", valor: float = 0.0, descricao: str = "",
                  por_area: bool = False) -> None:
        self._linha(el.CargaAplicada(natureza, valor, descricao, por_area=por_area))
        self.tabela.selectRow(self.tabela.rowCount() - 1)
        self._conferir()

    def adicionar_da_biblioteca(self, item, arquivo: str) -> bool:
        area = self.unidade_area is not None and item.grandeza == "pressao"     # D-1017: por área na viga
        if item.grandeza != self.grandeza and not area:
            recebe = "a laje recebe carga por área" if self.tipo == "Laje" else "a viga recebe carga linear"
            QMessageBox.warning(self, "Carga da biblioteca", f"{item.descricao}: é carga {item.aplicacao.lower()}; "
                                f"{recebe}.")
            return False
        try:
            carga = som.carga_da_biblioteca(item, arquivo)
        except ValueError as erro:
            QMessageBox.warning(self, "Carga da biblioteca", str(erro))
            return False
        if area:
            from dataclasses import replace
            carga = replace(carga, por_area=True)
        self._linha(carga)
        self._conferir()
        return True

    def adicionar_por_codigo(self, item) -> bool:
        """CT.1: uma carga por código (`catalogos.CargaCodigo`). Por área: uma linha por parcela, permanente e variável
        (na viga, sobre a largura dela). Parede: a janela pede a altura. Linear: na viga, uma linha por parcela; na
        laje, uma carga linear por parcela, com os pontos a digitar. A concentrada tem comando próprio na planta."""
        if item.tipo == PAREDE and not item.variavel:
            return self.adicionar_parede(self.tipo == "Laje", alv.PREFIXO_CATALOGO + item.codigo)
        if item.tipo in (PAREDE, CONCENTRADA):
            motivo = ("é carga concentrada; lance-a na planta com «Carga pontual»" if item.tipo == CONCENTRADA else
                      "a parede tem parcela variável; digite as duas parcelas")
            QMessageBox.warning(self, "Carga da biblioteca", f"{item.codigo}: {motivo}.")
            return False
        parcelas = item.parcelas()
        if not parcelas:
            QMessageBox.warning(self, "Carga da biblioteca", f"{item.codigo}: carga nula.")
            return False
        na_lista_linear = item.tipo == LINEAR and self.tipo == "Laje"
        for natureza, valor, origem in parcelas:
            if na_lista_linear:
                self._linha_linear(el.CargaLinearLaje([], natureza, valor, item.descricao, origem))
            else:
                self._linha(el.CargaAplicada(natureza, valor, item.descricao, origem,
                                             por_area=item.tipo == AREA and self.tipo == "Viga"))
        self._conferir()
        return True

    def escolher_da_biblioteca(self) -> bool:
        from estructo_ui.janelas.tabela_cargas import JanelaTabelaCargas
        janela = JanelaTabelaCargas(self.biblioteca, self.perfil, self, escolher=True, pasta=self.pasta,
                                    catalogo=self.catalogo)
        if janela.exec() != QDialog.DialogCode.Accepted:
            return False
        if janela.codigo_escolhido() is not None:
            return self.adicionar_por_codigo(janela.codigo_escolhido())
        if janela.carga_escolhida() is None:
            return False
        b = janela.atual
        return self.adicionar_da_biblioteca(janela.carga_escolhida(), b.arquivo if b else "")

    def remover(self) -> None:
        linhas = sorted({i.row() for i in self.tabela.selectionModel().selectedRows()}, reverse=True)
        for r in linhas:
            self.tabela.removeRow(r)
            del self._origens[r]
            del self._exibidos[r]
            del self._trechos[r]
            del self._regioes[r]
        self._conferir()

    # --- leitura -----------------------------------------------------------------------------------
    def cargas(self) -> list[el.CargaAplicada]:
        """A lista na unidade interna (kN/m² ou kN/m); ValueError com a linha se algum valor não é número."""
        saida = []
        for r in range(self.tabela.rowCount()):
            natureza = self.tabela.cellWidget(r, 0).currentText()
            texto = self.tabela.item(r, 1).text()
            mostrado, exato, area_antes = self._exibidos[r]
            area = self.por_area(r)
            try:
                # o texto arredonda na unidade do perfil: sem edição, a carga guarda o valor exato que tinha
                valor = (exato if texto == mostrado and area == area_antes
                         else para_interna(ler_numero(texto), *self._grandeza_da_linha(area)))
            except ValueError as erro:
                raise ValueError(f"linha {r + 1}: {erro}") from None
            origem = self._origens[r]
            descricao = self.tabela.item(r, 3).text().strip()
            if origem is not None:
                descricao = origem.get("descricao", descricao)
            saida.append(el.CargaAplicada(natureza, valor, descricao, origem,
                                          self.tabela.cellWidget(r, 4).currentData() or "", self._trechos[r],
                                          self._regioes[r], area))
        return saida

    def _conferir(self) -> None:
        try:
            cargas = self.cargas() + self.cargas_lineares()
        except ValueError as erro:
            self.barra.botao_aplicar.setEnabled(False)
            self.barra.motivo.setText(f"Valor inválido na {erro}")
            return
        negativas = [c for c in cargas if c.valor < 0]
        self.barra.botao_aplicar.setEnabled(True)
        self.barra.motivo.setText("Carga negativa (para cima) aceita com aviso na validação" if negativas else "")
        self.botao_remover.setEnabled(self.tabela.rowCount() > 0)

    def _aceitar(self) -> None:
        try:
            self.cargas()
            self.cargas_lineares()
        except ValueError:
            return
        self.accept()


def texto_dos_pontos(pontos) -> str:
    """K.4d: "x; y | x; y" em metros, com vírgula decimal (como os campos da tela)."""
    return " | ".join(f"{formatar_numero(x, 3)}; {formatar_numero(y, 3)}" for x, y in pontos)


def pontos_do_texto(texto: str) -> list[tuple[float, float]]:
    """Inverso de `texto_dos_pontos`; ValueError se um par não tem dois números."""
    saida = []
    for par in (p for p in texto.split("|") if p.strip()):
        partes = [q for q in par.split(";")]
        if len(partes) != 2:
            raise ValueError(f"ponto \"{par.strip()}\" precisa de x; y")
        saida.append((ler_numero(partes[0].strip()), ler_numero(partes[1].strip())))
    return saida
