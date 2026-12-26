"""Etapas de montagem do edifício pré-moldado (PRE.9b, ADR-0022, 4).

Janela não modal: as regiões, a tabela das etapas e o controle que avança a montagem. Enquanto ela está aberta, o 3D mostra a etapa
escolhida e a planta mostra as regiões. Regiões e etapas são configuração do edifício, como nos Dados do edifício; pôr um elemento numa
região é um comando do modelo e se desfaz com Ctrl+Z.
"""
from __future__ import annotations

import copy
from dataclasses import replace

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QUndoCommand
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton,
                               QSlider, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout)

from estructo.cena3d import SEPARADOR_PECA
from estructo.modelo import etapas_montagem as em
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COR = {em.SOLIDARIZADO: "#3E9F52", em.MONTADO: "#E0A12B"}
CORES_REGIAO = ("#2F7FC1", "#D9822B", "#7A5CC9", "#2E9E8F", "#C2487A", "#8A9A2B", "#5B6B7B", "#B0532A")
SEM_ETAPAS = "«Sugerir etapas» monta a tabela com até dois pavimentos ou 12 m por vez."
SO_ACABADA = "O processamento ainda usa só a estrutura acabada."                # PRE.10 processa as etapas
DICA_FRACAO = "Parte da carga que já age nesta etapa, além do peso próprio das peças e da laje, que age sempre."
FRACOES = (("permanente", "Permanente"), ("variavel", "Variável"), ("vento", "Vento"), ("temperatura", "Temp. e\nretração"))


class DefinirEtapas(QUndoCommand):
    def __init__(self, projeto, edificio, regioes, etapas) -> None:
        super().__init__("Etapas de montagem")
        self.projeto, self.edificio = projeto, edificio
        self.antes = edificio.pre_moldado
        self.depois = replace(self.antes, regioes=copy.deepcopy(regioes), etapas=copy.deepcopy(etapas))

    def _por(self, dados) -> None:
        from estructo.modelo.invalidacao import invalidar_edificio
        referencia = copy.copy(self.edificio)
        self.edificio.pre_moldado = dados
        self.projeto.registrar_alteracao()
        invalidar_edificio(self.projeto, self.edificio, referencia)

    def redo(self) -> None:
        self._por(self.depois)

    def undo(self) -> None:
        self._por(self.antes)


def _botao(texto: str, nome: str, ao_clicar, dica: str = "") -> QPushButton:
    b = QPushButton(texto)
    b.setObjectName(nome)
    b.setToolTip(dica)
    b.setAutoDefault(False)
    b.clicked.connect(lambda *_: ao_clicar())
    return b


def _amostra(cor: str) -> QLabel:
    q = QLabel()
    q.setFixedSize(14, 14)
    q.setStyleSheet(f"background:{cor}; border-radius:3px;")
    return q


class JanelaEtapasMontagem(QDialog):
    def __init__(self, principal, edificio) -> None:
        super().__init__(principal)
        self.principal, self.edificio = principal, edificio
        self.setObjectName("janelaEtapasMontagem")
        self.setWindowTitle(f"Etapas de montagem - {edificio.nome}")
        self.setModal(False)
        self.setWindowFlag(Qt.WindowType.Tool, True)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.resize(1120, 500)
        self._montando = False
        self._em_seguida = QTimer(self)
        self._em_seguida.setSingleShot(True)
        self._em_seguida.setInterval(60)
        self._em_seguida.timeout.connect(self.atualizar)
        self._mostrado = None                             # (dados, pisos, contagem) da última montagem das tabelas
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(12, 12, 12, 12)
        coluna.setSpacing(8)

        coluna.addWidget(self._titulo("Regiões"))
        self.regioes = QTableWidget(0, 3)
        self.regioes.setObjectName("tabelaRegioes")
        self.regioes.setHorizontalHeaderLabels(["", "Região", "Elementos"])
        self.regioes.setColumnWidth(0, 28)
        self.regioes.setColumnWidth(2, 90)
        self.regioes.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.regioes.verticalHeader().setVisible(False)
        self.regioes.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.regioes.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.regioes.setFixedHeight(128)
        self.regioes.itemChanged.connect(self._renomear_regiao)
        self.regioes.itemSelectionChanged.connect(self._botoes)
        linha = QHBoxLayout()
        linha.addWidget(self.regioes, 1)
        lado = QVBoxLayout()
        self.nova_regiao = _botao("Nova região", "novaRegiao", self._nova_regiao)
        self.remover_regiao = _botao("Remover região", "removerRegiao", self._remover_regiao, "Os elementos dela ficam sem região.")
        self.atribuir = _botao("Pôr a seleção na região", "atribuirRegiao", self._atribuir,
                               "Os pilares, vigas e lajes escolhidos na planta ou no 3D passam à região marcada. Ctrl+Z desfaz.")
        self.selecionar = _botao("Selecionar no modelo", "selecionarRegiao", self._selecionar, "Escolhe no modelo os elementos da região marcada.")
        for b in (self.nova_regiao, self.remover_regiao, self.atribuir, self.selecionar):
            lado.addWidget(b)
        lado.addStretch(1)
        linha.addLayout(lado)
        coluna.addLayout(linha)

        coluna.addWidget(self._titulo("Etapas"))
        self.tabela = QTableWidget()
        self.tabela.setObjectName("tabelaEtapas")
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabela.itemChanged.connect(self._renomear_etapa)
        self.tabela.itemSelectionChanged.connect(self._linha_escolhida)
        coluna.addWidget(self.tabela, 1)
        linha = QHBoxLayout()
        self.sugerir = _botao("Sugerir etapas", "sugerirEtapas", self._sugerir,
                              "Até dois pavimentos ou 12 m montados sem solidarizar, com o que está abaixo já solidarizado (NBR 9062, 11.2.2).")
        self.adicionar = _botao("Nova etapa", "novaEtapa", self._nova_etapa)
        self.remover = _botao("Remover etapa", "removerEtapa", self._remover_etapa)
        for b in (self.sugerir, self.adicionar, self.remover):
            linha.addWidget(b)
        linha.addStretch(1)
        coluna.addLayout(linha)

        linha = QHBoxLayout()
        linha.addWidget(self._titulo("Montagem no 3D"))
        self.passo = QSlider(Qt.Orientation.Horizontal)
        self.passo.setObjectName("passoMontagem")
        self.passo.setPageStep(1)
        self.passo.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.passo.setTickInterval(1)
        self.passo.valueChanged.connect(self._passo_mudou)
        linha.addWidget(self.passo, 1)
        self.etapa_a_vista = QLabel()
        self.etapa_a_vista.setObjectName("etapaAVista")
        self.etapa_a_vista.setMinimumWidth(150)
        linha.addWidget(self.etapa_a_vista)
        for chave, texto in ((em.SOLIDARIZADO, "Solidarizado"), (em.MONTADO, "Montado, sem solidarizar")):
            linha.addWidget(_amostra(COR[chave]))
            linha.addWidget(QLabel(texto))
        coluna.addLayout(linha)

        self.recado = QLabel()
        self.recado.setObjectName("avisosEtapas")
        self.recado.setWordWrap(True)
        self.recado.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        coluna.addWidget(self.recado)
        self.atualizar(pintar_agora=False)

    @staticmethod
    def _titulo(texto: str) -> QLabel:
        q = QLabel(texto)
        pintar(q, lambda: f"color:{CORES.texto}; font-weight:600;")
        return q

    # --- o modelo na janela ------------------------------------------------------------------------------------------------------------
    @property
    def dados(self):
        return self.edificio.pre_moldado

    def atualizar(self, pintar_agora: bool = True) -> None:
        """Depois de qualquer mudança do modelo, daqui ou de fora."""
        contagem = [em.regiao_de(self.edificio, x) for x, _t, _p in em.elementos(self.edificio)]
        mostrado = (repr(self.dados.regioes), repr(self.dados.etapas), em.pisos(self.edificio), contagem)
        if mostrado != self._mostrado:
            self._mostrado = mostrado
            self._montar(contagem)
        if pintar_agora:
            self.pintar()

    def atualizar_em_seguida(self) -> None:
        """Depois de um comando do modelo, sem segurar o quadro dele; vários seguidos atualizam uma vez."""
        self._em_seguida.start()

    def _montar(self, contagem) -> None:
        self._montando = True
        regioes, etapas = self.dados.regioes, self.dados.etapas
        linha = max(self.regioes.currentRow(), 0)
        self.regioes.setRowCount(len(regioes) + 1)
        for k, r in enumerate(regioes):
            cor = QTableWidgetItem()
            cor.setBackground(QColor(CORES_REGIAO[k % len(CORES_REGIAO)]))
            cor.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.regioes.setItem(k, 0, cor)
            self.regioes.setItem(k, 1, QTableWidgetItem(r.nome))
            self.regioes.setItem(k, 2, self._fixo(str(contagem.count(r.id))))
        ultima = len(regioes)
        self.regioes.setItem(ultima, 0, self._fixo(""))
        self.regioes.setItem(ultima, 1, self._fixo("Sem região (em todas as etapas)", centro=False))
        self.regioes.setItem(ultima, 2, self._fixo(str(contagem.count(""))))
        self.regioes.selectRow(min(linha, ultima))

        escolhida = self.tabela.currentRow()
        varias = len(regioes) > 1
        titulos = ["Etapa"] + [f"{r.nome}\n{t}" if varias else t.capitalize() for r in regioes for t in ("montada até", "solidarizada até")]
        titulos += [t for _c, t in FRACOES] + ["Desaprumo"]
        self.tabela.clear()
        self.tabela.setColumnCount(len(titulos))
        self.tabela.setHorizontalHeaderLabels(titulos)
        self.tabela.setRowCount(len(etapas) + 1 if etapas else 0)
        pisos = em.pisos(self.edificio)
        for k, e in enumerate(etapas):
            self.tabela.setItem(k, 0, QTableWidgetItem(e.nome))
            for c, (r, solidarizada) in enumerate(((r, s) for r in regioes for s in (False, True)), 1):
                combo = QComboBox()
                combo.setObjectName(f"piso_{k}_{c}")
                combo.addItem("nenhum", em.NENHUM)
                for p in pisos:
                    combo.addItem(p.nome, p.numero)
                atual = e.solidarizada_ate(r.id) if solidarizada else e.montada_ate(r.id)
                combo.setCurrentIndex(combo.findData(atual))
                combo.activated.connect(lambda _i, x=combo, k=k, r=r.id, s=solidarizada: self._piso_mudou(k, r, x.currentData(), s))
                self.tabela.setCellWidget(k, c, combo)
            c = 1 + 2 * len(regioes)
            for j, (campo, _t) in enumerate(FRACOES):
                caixa = QSpinBox()
                caixa.setObjectName(f"fracao_{k}_{campo}")
                caixa.setRange(0, 200)
                caixa.setSingleStep(10)
                caixa.setSuffix(" %")
                caixa.setToolTip(DICA_FRACAO)
                caixa.setValue(round(100 * getattr(e, campo)))
                caixa.setKeyboardTracking(False)
                caixa.valueChanged.connect(lambda v, k=k, campo=campo: self._mudar_etapa(k, **{campo: v / 100}))
                self.tabela.setCellWidget(k, c + j, caixa)
            marca = QCheckBox()
            marca.setObjectName(f"desaprumo_{k}")
            marca.setChecked(e.desaprumo)
            marca.setStyleSheet("margin-left:28px;")
            marca.toggled.connect(lambda v, k=k: self._mudar_etapa(k, desaprumo=bool(v)))
            self.tabela.setCellWidget(k, len(titulos) - 1, marca)
        if etapas:
            fim = len(etapas)
            self.tabela.setItem(fim, 0, self._fixo("Estrutura acabada", centro=False))
            topo = pisos[-1].nome if pisos else ""
            for c in range(1, len(titulos)):
                self.tabela.setItem(fim, c, self._fixo(topo if c <= 2 * len(regioes) else "100 %" if c < len(titulos) - 1 else "critérios"))
        self.tabela.resizeColumnsToContents()
        for c in range(len(titulos)):
            self.tabela.setColumnWidth(c, max(self.tabela.columnWidth(c), 150 if c == 0 else 124 if c <= 2 * len(regioes) else 92))
        antes = self.passo.value() if self.passo.maximum() else None
        self.passo.setRange(0, len(etapas))
        self.passo.setEnabled(bool(etapas))
        self.passo.setValue(min(len(etapas) if antes is None else antes, len(etapas)))
        if etapas:
            self.tabela.selectRow(min(self.passo.value() if escolhida < 0 else escolhida, len(etapas)))
        self._montando = False
        self._mostrar_recado()
        self._passo_escrito()
        self._botoes()

    @staticmethod
    def _fixo(texto: str, centro: bool = True) -> QTableWidgetItem:
        item = QTableWidgetItem(texto)
        item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        if centro:
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        return item

    def _mostrar_recado(self) -> None:
        erros = [t for _c, t in em.validar(self.edificio)]
        linhas = erros or [t for _c, t in em.avisos(self.edificio, self.principal.projeto.criterios)]
        self.recado.setText("\n".join([SO_ACABADA, *(f"{t[0].upper()}{t[1:]}" for t in linhas)] if self.dados.etapas else [SO_ACABADA, SEM_ETAPAS]))
        pintar(self.recado, lambda: f"color:{CORES.vermelho if erros else CORES.ambar if linhas and self.dados.etapas else CORES.texto_secundario};")

    def _botoes(self) -> None:
        k = self.regioes.currentRow()
        self.remover_regiao.setEnabled(0 <= k < len(self.dados.regioes))
        self.adicionar.setEnabled(bool(self.dados.regioes))
        self.remover.setEnabled(0 <= self.tabela.currentRow() < len(self.dados.etapas))

    # --- mudar -----------------------------------------------------------------------------------------------------------------------------
    def _aplicar(self, regioes=None, etapas=None) -> None:
        self.principal._configurar(DefinirEtapas(self.principal.projeto, self.edificio,               # noqa: SLF001
                                                 self.dados.regioes if regioes is None else regioes, self.dados.etapas if etapas is None else etapas))
        self.principal.atualizar_estado_do_projeto()
        self._mostrado = None                             # recusado (projeto só para leitura), a tabela volta ao que era
        self.atualizar()

    def _nova_regiao(self) -> None:
        usados = {r.nome.strip().casefold() for r in self.dados.regioes}
        nome = next(f"Região {k}" for k in range(1, len(usados) + 2) if f"região {k}" not in usados)
        nova = em.RegiaoMontagem(nome)
        etapas = copy.deepcopy(self.dados.etapas)
        for e in etapas:                                  # a região nova acompanha a primeira
            if self.dados.regioes:
                a = self.dados.regioes[0].id
                e.montada[nova.id], e.solidarizada[nova.id] = e.montada_ate(a), e.solidarizada_ate(a)
        self._aplicar([*self.dados.regioes, nova], etapas)
        self.regioes.selectRow(len(self.dados.regioes) - 1)

    def _remover_regiao(self) -> None:
        k = self.regioes.currentRow()
        if not 0 <= k < len(self.dados.regioes):
            return
        sai, etapas = self.dados.regioes[k].id, copy.deepcopy(self.dados.etapas)
        for e in etapas:
            e.montada.pop(sai, None)
            e.solidarizada.pop(sai, None)
        self._aplicar([r for r in self.dados.regioes if r.id != sai], etapas if len(self.dados.regioes) > 1 else [])

    def _renomear_regiao(self, item) -> None:
        if self._montando or item.column() != 1 or item.row() >= len(self.dados.regioes):
            return
        nome = item.text().strip()
        outros = {r.nome.strip().casefold() for k, r in enumerate(self.dados.regioes) if k != item.row()}
        if not nome or nome.casefold() in outros:
            self._mostrado = None
            self.atualizar()
            self.recado.setText("Dê à região um nome que as outras não tenham.")
            return
        self._aplicar([replace(r, nome=nome) if k == item.row() else r for k, r in enumerate(self.dados.regioes)])

    def _regiao_marcada(self) -> str:
        k = self.regioes.currentRow()
        return self.dados.regioes[k].id if 0 <= k < len(self.dados.regioes) else ""

    def _comando(self, ids, regiao: str) -> None:
        from estructo.modelo.comandos import ComandoRecusado
        try:
            dif = em.atribuir_regiao(self.edificio, ids, regiao)
        except ComandoRecusado as recusa:
            self.recado.setText(f"{str(recusa)[0].upper()}{str(recusa)[1:]}.")
            return
        self.principal._executar_dominio(dif)                                                         # noqa: SLF001
        self.atualizar()

    def _atribuir(self) -> None:
        self._comando(self.principal._selecao_3d, self._regiao_marcada())                             # noqa: SLF001

    def _selecionar(self) -> None:
        r = self._regiao_marcada()
        self.principal._selecionar_do_3d([x.id for x, _t, _p in em.elementos(self.edificio)            # noqa: SLF001
                                          if em.regiao_de(self.edificio, x) == r])

    def _sugerir(self) -> None:
        if self.dados.etapas and QMessageBox.question(
                self, "Etapas de montagem", "Trocar a tabela pela sugestão? As etapas de agora saem.") != QMessageBox.StandardButton.Yes:
            return
        regioes, etapas = em.sugerir(self.edificio)
        self._aplicar(regioes, etapas)
        soltos = [x.id for x, _t, _p in em.elementos(self.edificio) if not em.regiao_de(self.edificio, x)]
        if soltos and len(self.dados.regioes) == 1:       # com uma região só, ela é o edifício todo
            self._comando(soltos, self.dados.regioes[0].id)
        self.passo.setValue(0)

    def _nova_etapa(self) -> None:
        self._aplicar(etapas=[*self.dados.etapas, em.nova_etapa(self.edificio, self.dados.etapas)])
        self.passo.setValue(len(self.dados.etapas) - 1)

    def _remover_etapa(self) -> None:
        k = self.tabela.currentRow()
        if 0 <= k < len(self.dados.etapas):
            self._aplicar(etapas=[e for j, e in enumerate(self.dados.etapas) if j != k])

    def _renomear_etapa(self, item) -> None:
        if self._montando or item.column() != 0 or item.row() >= len(self.dados.etapas):
            return
        nome = item.text().strip()
        if not nome or nome.casefold() in {e.nome.strip().casefold() for k, e in enumerate(self.dados.etapas) if k != item.row()}:
            self._mostrado = None
            self.atualizar()
            self.recado.setText("Dê à etapa um nome que as outras não tenham.")
            return
        self._mudar_etapa(item.row(), nome=nome)

    def _mudar_etapa(self, k: int, **campos) -> None:
        if not self._montando:
            self._aplicar(etapas=[replace(e, **campos) if j == k else e for j, e in enumerate(self.dados.etapas)])

    def _piso_mudou(self, k: int, regiao: str, piso: int, solidarizada: bool) -> None:
        etapas = copy.deepcopy(self.dados.etapas)
        em.mudar_piso(etapas, k, regiao, piso, solidarizada=solidarizada)
        self._aplicar(etapas=etapas)
        self.passo.setValue(k)

    # --- a montagem nas vistas --------------------------------------------------------------------------------------------------------------
    def _linha_escolhida(self) -> None:
        self._botoes()
        if not self._montando and self.tabela.currentRow() >= 0:
            self.passo.setValue(self.tabela.currentRow())

    def _passo_escrito(self) -> None:
        k, etapas = self.passo.value(), self.dados.etapas
        self.etapa_a_vista.setText(etapas[k].nome if k < len(etapas) else "Estrutura acabada")

    def _passo_mudou(self, k: int) -> None:
        self._passo_escrito()
        if self._montando:
            return
        if self.tabela.currentRow() != k:
            self.tabela.selectRow(k)
        self.pintar()

    def cores_do_3d(self, cena) -> dict[str, tuple[float, float, float]]:
        k = self.passo.value()
        etapa = self.dados.etapas[k] if k < len(self.dados.etapas) else None
        cor = {c: QColor(v).getRgbF()[:3] for c, v in COR.items()}
        cores = {peca: cor[s] for peca, s in em.situacoes(self.principal.projeto, self.edificio, etapa).items()}
        for elemento in cena.por_elemento:                 # os enchimentos («laje#cubeta:k») vão com a laje
            for peca in cena.pecas_de(elemento):
                parte, _, onde = peca.rpartition(SEPARADOR_PECA)
                if "#" in parte and (c := cores.get(f"{parte.partition('#')[0]}{SEPARADOR_PECA}{onde}")) is not None:
                    cores[peca] = c
        return cores

    def cores_da_planta(self) -> dict[str, str]:
        cor = {r.id: CORES_REGIAO[k % len(CORES_REGIAO)] for k, r in enumerate(self.dados.regioes)}
        return {x.id: cor[r] for x, _t, _p in em.elementos(self.edificio) if (r := em.regiao_de(self.edificio, x))}

    def pintar(self) -> None:
        """A etapa escolhida nas vistas 3D e as regiões nas plantas deste edifício."""
        self._em_seguida.stop()
        na_planta = self.cores_da_planta()
        for v in self.principal._vistas_3d_do_mapa():                                                 # noqa: SLF001
            v.definir_mapa(self.cores_do_3d(v.cena) if v.cena.edificio is self.edificio else None)
        def da_planta(_pavimento_id: str) -> dict[str, str]:
            return na_planta
        for planta in self.principal._plantas():                                                      # noqa: SLF001
            planta._chave_do_mapa = None                                                              # noqa: SLF001
            planta.definir_mapa(da_planta if planta.edificio is self.edificio and na_planta else None)
