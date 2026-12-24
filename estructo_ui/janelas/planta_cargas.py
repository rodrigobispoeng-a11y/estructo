"""Documentação › Tabelas › Planta de cargas (13/12/2026, pedido do Eng. Rodrigo): o diálogo da planta de cargas do
TQS (Pórtico-TQS › Planta de cargas: «Seleção de casos para listagem de reações de apoio»), com a lista de casos
numerada como a do TQS, a coluna «Sel» e as componentes Fx a Mz por caso, e os grupos «Valor das reações»,
«Elementos de desenho» e «Tabela global». OK gera a tabela geral de cargas desenhada e a põe na prancha de locação
(`gerar_folhas.tabela_de_cargas_na_locacao`), numa ação só do desfazer, com as opções guardadas no edifício.

«Modelo» (PC.4) troca a seleção de casos pela planta «ABNT NBR 6122»: a tabela fixa dos máximos e mínimos sem vento, com
o vento não principal e com o vento principal, em valores de cálculo ou característicos, e as plantas ELS pedidas.

As opções que o Estructo ainda não desenha (planta de fundações junto, tabelas por pilar, as opções da tabela global)
ficam visíveis como no TQS, desligadas e com a dica «próxima fatia»."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QRadioButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo.fundacoes import planta_cargas as pc
from estructo_ui.janelas.opcoes_viewer import botao_grande
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COL_NUM, COL_TITULO, COL_SEL = 0, 1, 2
COL_COMP0 = 3
MARCA = "✓"
PROXIMA = "Ainda não desenhado no Estructo: próxima fatia da planta de cargas."


class JanelaPlantaCargas(QDialog):
    """`casos`: a lista de `planta_cargas.casos_da_planta`; `opcoes`: as do edifício."""

    def __init__(self, casos: list[pc.CasoPlanta], opcoes: pc.OpcoesPlantaCargas, pai: QWidget | None = None):
        super().__init__(pai)
        self.setObjectName("janelaPlantaCargas")
        self.setWindowTitle("Planta de cargas — seleção de casos para listagem de reações de apoio")
        self.resize(1040, 720)
        self._casos = list(casos)
        col = QVBoxLayout(self)
        g0 = QGroupBox("Modelo")
        l0 = QHBoxLayout(g0)
        self.modelo_geral = QRadioButton("Seleção de casos")
        self.modelo_geral.setObjectName("modeloGeral")
        self.modelo_geral.setToolTip("A tabela com os casos, as combinações e as envoltórias escolhidos na lista")
        self.modelo_6122 = QRadioButton("ABNT NBR 6122")
        self.modelo_6122.setObjectName("modelo6122")
        self.modelo_6122.setToolTip("A tabela fixa dos máximos e mínimos: combinações sem vento, com o vento não "
                                    "principal e com o vento como ação variável principal")
        self._modelo = QButtonGroup(self)
        for b in (self.modelo_geral, self.modelo_6122):
            self._modelo.addButton(b)
            l0.addWidget(b)
        l0.addStretch(1)
        col.addWidget(g0)
        self.ajuda = ajuda = QLabel("Clique em «Sel» para escolher o caso e nas colunas Fx a Mz para ligar ou desligar a "
                       "componente; o cabeçalho de uma componente a desliga (ou liga) em todos os casos escolhidos. "
                       "Valores característicos das reações nos apoios, em tf e tfm.")
        ajuda.setWordWrap(True)
        pintar(ajuda, lambda: f"color:{CORES.texto_secundario};")
        col.addWidget(ajuda)
        self.tabela = QTableWidget(len(self._casos), COL_COMP0 + len(pc.COMPONENTES))
        self.tabela.setObjectName("tabelaCasosPlantaCargas")
        self.tabela.setHorizontalHeaderLabels(["Nº", "Título", "Sel"] + [c.capitalize() for c in pc.COMPONENTES])
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabela.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        cab = self.tabela.horizontalHeader()
        cab.setSectionResizeMode(COL_TITULO, QHeaderView.ResizeMode.Stretch)
        for k in [COL_NUM, COL_SEL] + list(range(COL_COMP0, COL_COMP0 + len(pc.COMPONENTES))):
            cab.setSectionResizeMode(k, QHeaderView.ResizeMode.Fixed)
            self.tabela.setColumnWidth(k, 44)
        for i, c in enumerate(self._casos):
            for k, t in ((COL_NUM, str(c.numero)), (COL_TITULO, c.titulo)):
                it = QTableWidgetItem(t)
                it.setToolTip(f"{c.curto} ({c.tipo})")
                self.tabela.setItem(i, k, it)
            for k in range(COL_SEL, COL_COMP0 + len(pc.COMPONENTES)):
                it = QTableWidgetItem("")
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tabela.setItem(i, k, it)
        self.tabela.cellClicked.connect(self._clicou)
        cab.sectionClicked.connect(self._cabecalho)
        col.addWidget(self.tabela, 1)
        self.nbr6122 = self._painel_6122()
        col.addWidget(self.nbr6122, 1)

        grupos = QHBoxLayout()
        # «Valor das reações»
        g1 = QGroupBox("Valor das reações")
        l1 = QGridLayout(g1)
        l1.addWidget(QLabel("Majorador"), 0, 0)
        self.majorador = QDoubleSpinBox()
        self.majorador.setDecimals(3)
        self.majorador.setRange(0.001, 100.0)
        self.majorador.setSingleStep(0.05)
        l1.addWidget(self.majorador, 0, 1)
        self.modulo = QCheckBox("Valores em módulo")
        l1.addWidget(self.modulo, 1, 0, 1, 2)
        self.global_ = QRadioButton("Sistema global")
        self.local = QRadioButton("Sistema local (eixos do pilar)")
        self._sistema = QButtonGroup(self)
        self._sistema.addButton(self.global_)
        self._sistema.addButton(self.local)
        l1.addWidget(self.global_, 2, 0, 1, 2)
        l1.addWidget(self.local, 3, 0, 1, 2)
        grupos.addWidget(g1)
        # «Elementos de desenho»
        g2 = QGroupBox("Elementos de desenho")
        l2 = QGridLayout(g2)
        self.planta_fundacoes = QCheckBox("Planta de fundações")
        self.tabela_global = QRadioButton("Tabela global")
        self.tabela_por_pilar = QRadioButton("Tabelas por pilar")
        self._tabela = QButtonGroup(self)
        self._tabela.addButton(self.tabela_global)
        self._tabela.addButton(self.tabela_por_pilar)
        l2.addWidget(self.planta_fundacoes, 0, 0, 1, 2)
        l2.addWidget(self.tabela_global, 1, 0)
        l2.addWidget(self.tabela_por_pilar, 1, 1)
        l2.addWidget(QLabel("Escala 1:"), 2, 0)
        self.escala = QSpinBox()
        self.escala.setRange(1, 1000)
        l2.addWidget(self.escala, 2, 1)
        self.cotas_arrasamento = QCheckBox("Cotas de arrasamento")
        self.altura_fundacao = QCheckBox("Altura da fundação")
        l2.addWidget(self.cotas_arrasamento, 3, 0, 1, 2)
        l2.addWidget(self.altura_fundacao, 4, 0, 1, 2)
        grupos.addWidget(g2)
        # «Tabela global»
        g3 = QGroupBox("Tabela global")
        l3 = QGridLayout(g3)
        self.identificar_pilares = QCheckBox("Identificar pilares por caso")
        self.area_por_pilar = QCheckBox("Área por pilar")
        self.coordenadas_cg = QCheckBox("Coordenadas do CG")
        self.somar_reacoes = QCheckBox("Somar reações")
        self.normal_em_planta = QCheckBox("Reação normal por pilar em planta, caso:")
        self.caso_normal = QComboBox()
        self.caso_normal.addItems([c.curto for c in self._casos if c.tipo != "envoltória"])
        for i, w in enumerate((self.identificar_pilares, self.area_por_pilar, self.coordenadas_cg,
                               self.somar_reacoes)):
            l3.addWidget(w, i, 0, 1, 2)
        l3.addWidget(self.normal_em_planta, 4, 0)
        l3.addWidget(self.caso_normal, 4, 1)
        # 13/12/2026 (Eng. Rodrigo): os casos crescem na horizontal (padrão) ou empilhados em blocos de 3
        self.horizontal = QRadioButton("Casos na horizontal")
        self.horizontal.setObjectName("casosNaHorizontal")
        self.horizontal.setToolTip("Todos os casos lado a lado, numa faixa só")
        self.empilhados = QRadioButton("Casos empilhados")
        self.empilhados.setObjectName("casosEmpilhados")
        self.empilhados.setToolTip("Blocos de 3 casos, um embaixo do outro")
        self._crescimento = QButtonGroup(self)
        self._crescimento.addButton(self.horizontal)
        self._crescimento.addButton(self.empilhados)
        l3.addWidget(self.horizontal, 5, 0)
        l3.addWidget(self.empilhados, 5, 1)
        grupos.addWidget(g3)
        for w in (self.planta_fundacoes, self.tabela_por_pilar, self.cotas_arrasamento, self.altura_fundacao,
                  self.identificar_pilares, self.area_por_pilar, self.coordenadas_cg, self.somar_reacoes,
                  self.normal_em_planta, self.caso_normal):
            w.setEnabled(False)
            w.setToolTip(PROXIMA)
        col.addLayout(grupos)

        botoes = QHBoxLayout()
        self.resumo = QLabel()
        pintar(self.resumo, lambda: f"color:{CORES.texto_secundario};")
        botoes.addWidget(self.resumo, 1)
        self.botao_padrao = botao_grande("Reinicializar", "restaurar",
                                         "Volta à seleção padrão (ELU2: FZ, MX e MY máximos e mínimos, com Fz, Mx e "
                                         "My) e às opções do TQS", self.reinicializar)
        self.botao_cancelar = botao_grande("Cancelar", "fechar", "Fecha sem gerar", self.reject)
        self.botao_ok = botao_grande("Gerar tabela", "planta_cargas",
                                     "Gera a tabela geral de cargas e a põe na prancha de locação", self.accept)
        for b in (self.botao_padrao, self.botao_cancelar, self.botao_ok):
            botoes.addWidget(b)
        col.addLayout(botoes)
        self.modelo_6122.toggled.connect(self._trocou_o_modelo)
        self.definir(opcoes)

    def _painel_6122(self) -> QWidget:
        painel = QWidget()
        painel.setObjectName("painel6122")
        col = QVBoxLayout(painel)
        col.setContentsMargins(0, 0, 0, 0)
        texto = QLabel("Tabela de estrutura fixa, por elemento de fundação, em tf e tfm:\n"
                       "•  Grupo A, combinações sem vento: Fz máximo e mínimo;\n"
                       "•  Grupo B, combinações onde o vento não é a ação variável principal: Fz, Fx, Fy, Mx e My "
                       "máximos e mínimos;\n"
                       "•  Grupo C, combinações onde o vento é a ação variável principal: os mesmos extremos.\n"
                       "Cada extremo traz os cinco esforços da mesma combinação, com o valor extremo em destaque.")
        texto.setWordWrap(True)
        pintar(texto, lambda: f"color:{CORES.texto_secundario};")
        col.addWidget(texto)
        linha = QHBoxLayout()
        g1 = QGroupBox("Valores")
        l1 = QVBoxLayout(g1)
        self.calculo = QRadioButton("Valores de cálculo")
        self.calculo.setObjectName("valoresDeCalculo")
        self.calculo.setToolTip("Os valores característicos multiplicados pelo γf, também nas plantas ELS; a tabela "
                                "diz o γf usado")
        self.caracteristico = QRadioButton("Valores característicos")
        self.caracteristico.setObjectName("valoresCaracteristicos")
        self._valores = QButtonGroup(self)
        for b in (self.calculo, self.caracteristico):
            self._valores.addButton(b)
            l1.addWidget(b)
        l1.addStretch(1)
        linha.addWidget(g1)
        g2 = QGroupBox("Plantas ELS, além da ELU")
        l2 = QVBoxLayout(g2)
        self.els: dict[str, QCheckBox] = {}
        for finalidade, rotulo in (("característica", "Combinações raras"), ("frequente", "Combinações frequentes"),
                                   ("quase permanente", "Combinações quase permanentes")):
            cx = QCheckBox(rotulo)
            cx.setObjectName(f"els_{finalidade.replace(' ', '_')}")
            cx.toggled.connect(lambda _v: self._pintar())
            self.els[finalidade] = cx
            l2.addWidget(cx)
        l2.addStretch(1)
        linha.addWidget(g2)
        linha.addStretch(1)
        col.addLayout(linha)
        col.addStretch(1)
        return painel

    # --- estado ---------------------------------------------------------------------------------------------------
    def definir(self, op: pc.OpcoesPlantaCargas) -> None:
        self._sel = {k: list(v) for k, v in (op.selecao or {}).items()}
        (self.modelo_6122 if op.modelo == "nbr6122" else self.modelo_geral).setChecked(True)
        (self.caracteristico if op.valores == "caracteristico" else self.calculo).setChecked(True)
        for finalidade, cx in self.els.items():
            cx.setChecked(finalidade in (op.els or []))
        self.majorador.setValue(op.majorador)
        self.modulo.setChecked(op.modulo)
        (self.local if op.sistema == "local" else self.global_).setChecked(True)
        self.planta_fundacoes.setChecked(op.planta_fundacoes)
        (self.tabela_por_pilar if op.tabela == "por_pilar" else self.tabela_global).setChecked(True)
        (self.empilhados if op.crescimento == "empilhado" else self.horizontal).setChecked(True)
        self.escala.setValue(int(op.escala))
        self.cotas_arrasamento.setChecked(op.cotas_arrasamento)
        self.altura_fundacao.setChecked(op.altura_fundacao)
        self.identificar_pilares.setChecked(op.identificar_pilares)
        self.area_por_pilar.setChecked(op.area_por_pilar)
        self.coordenadas_cg.setChecked(op.coordenadas_cg)
        self.somar_reacoes.setChecked(op.somar_reacoes)
        self.normal_em_planta.setChecked(op.normal_em_planta)
        i = self.caso_normal.findText(op.caso_normal)
        self.caso_normal.setCurrentIndex(max(0, i))
        self._trocou_o_modelo()

    def reinicializar(self) -> None:
        self.definir(pc.OpcoesPlantaCargas())

    def opcoes(self) -> pc.OpcoesPlantaCargas:
        validos = {c.curto for c in self._casos}
        return pc.OpcoesPlantaCargas(
            selecao={k: [m for m in pc.COMPONENTES if m in v] for k, v in self._sel.items() if k in validos},
            majorador=self.majorador.value(), modulo=self.modulo.isChecked(),
            sistema="local" if self.local.isChecked() else "global",
            planta_fundacoes=self.planta_fundacoes.isChecked(),
            tabela="por_pilar" if self.tabela_por_pilar.isChecked() else "global",
            crescimento="empilhado" if self.empilhados.isChecked() else "horizontal", escala=float(self.escala.value()),
            cotas_arrasamento=self.cotas_arrasamento.isChecked(), altura_fundacao=self.altura_fundacao.isChecked(),
            identificar_pilares=self.identificar_pilares.isChecked(), area_por_pilar=self.area_por_pilar.isChecked(),
            coordenadas_cg=self.coordenadas_cg.isChecked(), somar_reacoes=self.somar_reacoes.isChecked(),
            normal_em_planta=self.normal_em_planta.isChecked(), caso_normal=self.caso_normal.currentText(),
            modelo="nbr6122" if self.modelo_6122.isChecked() else "geral",
            valores="caracteristico" if self.caracteristico.isChecked() else "calculo",
            els=[f for f, cx in reversed(self.els.items()) if cx.isChecked()])

    def _trocou_o_modelo(self, *_a) -> None:
        """A lista de casos dá lugar ao painel da NBR 6122 (e volta); o crescimento passa a falar das séries."""
        n = self.modelo_6122.isChecked()
        self.tabela.setVisible(not n)
        self.ajuda.setVisible(not n)
        self.nbr6122.setVisible(n)
        self.modulo.setEnabled(not n)            # a tabela da NBR 6122 traz sempre o sinal, no sistema global
        self.global_.setEnabled(not n)
        self.local.setEnabled(not n)
        self.horizontal.setText("Séries na horizontal" if n else "Casos na horizontal")
        self.empilhados.setText("Séries empilhadas" if n else "Casos empilhados")
        self.empilhados.setToolTip("Blocos de 4 séries, um embaixo do outro" if n else
                                   "Blocos de 3 casos, um embaixo do outro")
        self._pintar()

    def escolher(self, curto: str, componentes=None) -> None:
        """Marca o caso (com as componentes dadas; sem elas, Fz, Mx e My) ou desmarca com `componentes=[]` (testes e
        MCP)."""
        if componentes is not None and not componentes:
            self._sel.pop(curto, None)
        else:
            self._sel[curto] = list(componentes or ("FZ", "MX", "MY"))
        self._pintar()

    # --- cliques --------------------------------------------------------------------------------------------------
    def _clicou(self, linha: int, coluna: int) -> None:
        c = self._casos[linha]
        if coluna in (COL_NUM, COL_TITULO, COL_SEL):
            if c.curto in self._sel:
                self._sel.pop(c.curto)
            else:
                self._sel[c.curto] = ["FZ", "MX", "MY"]
        elif coluna >= COL_COMP0:
            m = pc.COMPONENTES[coluna - COL_COMP0]
            comps = self._sel.setdefault(c.curto, [])
            if m in comps:
                comps.remove(m)
            else:
                comps.append(m)
        self._pintar()

    def _cabecalho(self, coluna: int) -> None:
        """O «X» do TQS sobre a coluna: desliga a componente em todos os casos escolhidos (ou liga, se já estava
        desligada em todos)."""
        if coluna < COL_COMP0:
            return
        m = pc.COMPONENTES[coluna - COL_COMP0]
        ligar = not any(m in v for v in self._sel.values())
        for v in self._sel.values():
            if ligar and m not in v:
                v.append(m)
            elif not ligar and m in v:
                v.remove(m)
        self._pintar()

    def _pintar(self) -> None:
        self.tabela.blockSignals(True)
        for i, c in enumerate(self._casos):
            comps = self._sel.get(c.curto)
            self.tabela.item(i, COL_SEL).setText(MARCA if comps is not None else "")
            for j, m in enumerate(pc.COMPONENTES):
                self.tabela.item(i, COL_COMP0 + j).setText(MARCA if comps and m in comps else "")
        self.tabela.blockSignals(False)
        n = len(self._sel)
        if self.modelo_6122.isChecked():
            plantas = 1 + sum(cx.isChecked() for cx in self.els.values())
            self.resumo.setText(f"ABNT NBR 6122: {plantas} planta(s), ELU{' e ELS' if plantas > 1 else ''}")
            self.botao_ok.setEnabled(True)
            return
        self.resumo.setText(f"{n} caso(s) escolhido(s), {sum(len(v) for v in self._sel.values())} coluna(s) na "
                            f"tabela; {len(self._casos)} casos no pórtico")
        self.botao_ok.setEnabled(n > 0)


def _aviso_de_fora(e, folha, doc, criterios) -> str:
    """A tabela que não coube no papel fica ao lado dele (`tabela_de_cargas_na_locacao`): a barra diz."""
    from estructo.desenho import folha as fl
    if any(v.documento_id == doc.id for v in fl.fora_do_papel(e, folha, criterios)):
        return ", ao lado do papel, porque não coube (mova a tabela, empilhe as séries ou use uma folha maior)"
    return ""


def abrir(janela) -> None:
    """O comando: monta o pórtico (janela de andamento), abre o diálogo e, no OK, gera a tabela e a põe na prancha de
    locação, com as opções guardadas no edifício, numa ação só do desfazer."""
    from estructo.analitico import combinacoes as cm
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import planta_cargas_desenho as pcd
    from estructo_ui.janelas.andamento_passos import andamento
    e = janela._edificio_selecionado() if janela.projeto else None
    if e is None:
        janela.statusBar().showMessage("Crie ou abra um projeto com um edifício", 4000)
        return
    projeto = janela.projeto
    try:
        with andamento(janela, "Planta de cargas", "Montando o pórtico e os casos…"):
            from estructo.execucao_global import portico_completo    # RR.10: o do global, se nada mudou
            portico = portico_completo(projeto, e, "planta de cargas")
            snap, _res, combs, _av = portico
            coef, psi = cm.coeficientes_do_projeto(projeto, e)
            casos = pc.casos_da_planta(snap, combs, coef.gama_q, psi[2], com_vtn=portico.vtn is not None)
    except Exception as erro:  # noqa: BLE001 (pórtico que não monta: a barra avisa, nada muda)
        janela.statusBar().showMessage(f"Planta de cargas: {erro}", 8000)
        return
    dlg = JanelaPlantaCargas(casos, pc.opcoes_do_edificio(e), janela)
    janela.janela_planta_cargas = dlg
    ok = dlg.exec()
    janela.janela_planta_cargas = None
    if not ok:
        return
    opcoes = dlg.opcoes()
    with andamento(janela, "Planta de cargas", "Calculando as reações e desenhando a tabela…"):
        casos, escolhidos, linhas, _av = pc.processar(projeto, e, portico, opcoes)
        pav = pcd.pavimento_da_fundacao(e)
        doc = pcd.documento(e, pav.id, casos, escolhidos, linhas, opcoes)
        from estructo.desenho import tabela_cargas_folha as tcf
        doc.aplicacao["reacoes"] = tcf.marca(projeto, e, opcoes)          # SF.5: o modelo de onde vieram as reações
        dif, folha = gf.tabela_de_cargas_na_locacao(e, doc, projeto.criterios_pranchas)
    from estructo_ui.desfazer import AlterarValor
    pilha = janela.pilha_desfazer
    pilha.beginMacro("Planta de cargas")

    def escrever(valor, e=e):
        e.planta_cargas = dict(valor)
        if janela.projeto is not None:
            janela.projeto.registrar_alteracao()
    pilha.push(AlterarValor("Opções da planta de cargas", f"planta_cargas:{e.id}",
                            lambda e=e: dict(e.planta_cargas), escrever, opcoes.como_dict()))
    feito = janela._executar_dominio(dif)
    pilha.endMacro()
    if not feito:
        return
    if folha is not None:
        tcf.em_dia(e, folha.id)
    onde = f"na folha {folha.titulo}{_aviso_de_fora(e, folha, doc, projeto.criterios_pranchas)}" if folha is not None else "no projeto (sem prancha de locação; " \
        "o «Gerar detalhamento» a põe na locação)"
    janela.statusBar().showMessage(f"Planta de cargas: tabela com {len(linhas)} elemento(s) e {len(escolhidos)} "
                                   f"{'série(s)' if opcoes.modelo == 'nbr6122' else 'caso(s)'} {onde}", 12000)
