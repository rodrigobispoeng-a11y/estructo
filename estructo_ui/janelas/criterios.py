"""Critérios do projeto (PLANEJAMENTO 7.2), item C.7.

Lista do catálogo com valor efetivo, padrão, faixa, item da norma e de onde vem o valor; abaixo,
as sobrescritas do critério selecionado por escopo (escritório, edifício, pavimento). Ao aplicar,
a janela diz quais resultados e etapas serão invalidados. A norma do projeto também se escolhe aqui.

D.2B.4 (ADR-0003, ACESSO-FERRAMENTAS 3.8): é a Central de critérios. O ⚙ de cada grupo do ribbon a
abre filtrada nos critérios daquele grupo; o filtro "Alterados do padrão" mostra só os critérios
com sobrescrita. Filtrar só esconde linhas: nada fora do filtro é perdido.

Pedidos do Eng. Rodrigo de 08/11/2026 (referência: editor de critérios do TQS): à esquerda, a árvore separa os
critérios por elemento (Gerais, Análise, Vigas, Pilares, Lajes, Fundações, Formas, Armações, Desenho, Plotagem);
P.8a (regra geral de 13/11/2026): as categorias ficam dentro de grupos, e o critério tem tipo (número, escolha, sim/não,
lista, texto, cor, fonte), cada um com o seu editor de valor;
"+ Edifício" põe um edifício do projeto numa coluna ao lado do Padrão, com o valor efetivo nele e as diferenças
em destaque.
"""
from __future__ import annotations

import copy
import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor, QUndoCommand
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMenu, QPushButton, QSplitter,
    QStackedWidget, QTableWidget, QTableWidgetItem, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from estructo import criterios as cr
from estructo.modelo import (ERRO, PERFIS_NORMA, Criterio, Projeto, problemas_dos_criterios,
                             problemas_dos_criterios_pranchas)
from estructo.unidades import formatar_numero
from estructo_ui.entrada import BarraAplicarCancelar, Coluna, TabelaEditavel
from estructo_ui.janelas.criterios_cartoes import PainelCartoes, Seletor
from estructo_ui.janela_principal_util import faixa_aviso
from estructo_ui.ribbon import etapa as etapa_do_fluxo
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone, pintar
from estructo_ui.textos_tela import rotulo_na_unidade, sem_codigos

ESCOPOS_NA_TELA = ("escritório", "edifício", "pavimento")   # elementos ainda não existem no modelo
LARGURA_MAX_CRITERIO = 380   # px: nome do critério (o inteiro vai na dica)
LARGURA_MAX_COLUNA = 140     # px: valor, padrão, faixa, item, sobrescritas
ALTURA_MAX_SOBRESCRITAS = 150  # px: tabela de sobrescritas do critério escolhido
COLUNAS_LISTA = ("Critério", "Valor efetivo", "Padrão", "Faixa", "Item (NBR 6118)", "Sobrescritas", "De onde vem")
TODOS, ALTERADOS, ASSUNTO = "todos", "alterados", "assunto"
CARTOES, TABELA = "Cartões", "Tabela"     # AB.2: as duas vistas da Central (cartões é a de abrir)
TODAS_CATEGORIAS = "Todos os critérios"
PREFIXO_GRUPO = "grupo:"
AVISO_2014 = ("Perfil NBR 6118:2014 só para validar contra programas de referência que usam a edição 2014. "
              "Projeto novo usa a NBR 6118:2023 + Emenda 2026.")


def _num(v: float) -> str:
    if v and abs(v) < 1e-3:                       # S.3g: J do pilar poligonal (1·10⁻⁵ m⁴) não pode aparecer como 0,000
        return f"{v:.3e}".replace(".", ",")
    return formatar_numero(v, 3 if v < 10 else 0)


def _coluna_valor(d: cr.DefinicaoCriterio) -> Coluna:
    """P.8a: coluna do valor conforme o tipo do critério (número com faixa; escolha e sim/não em lista; os demais em
    texto, conferido ao montar as sobrescritas)."""
    if d.tipo == "número":
        return Coluna("valor", f"Valor ({_num(d.minimo)} a {_num(d.maximo)})", grandeza=d.grandeza,
                      casas=3, minimo=d.minimo, maximo=d.maximo, obrigatorio=True)
    if d.tipo == "escolha":
        return Coluna("valor", "Valor", opcoes=tuple(d.opcoes))
    if d.tipo == "sim/não":
        return Coluna("valor", "Valor", opcoes=("sim", "não"))
    dica = {"lista": "separe com ;", "cor": "#RRGGBB", "fonte": "nome", "texto": "texto"}[d.tipo]
    return Coluna("valor", f"Valor ({dica})")


def ajuda_criterio(d: cr.DefinicaoCriterio) -> str:
    """Explicação do critério no ícone ⓘ da Central (pedido do Eng. Rodrigo, 27/11/2026, lote 3 da D-640): o que é,
    o padrão e a faixa, onde está na norma (só o número do item, nunca o texto), onde pode ser definido e o que muda
    quando ele muda. Tudo vem do catálogo, nada escrito à parte."""
    from html import escape
    cinza = CORES.texto_secundario
    linhas = [f"<b>{escape(rotulo_na_unidade(d.rotulo, d.grandeza))}</b> <span style='color:{cinza}'>({escape(d.grupo)})</span>",
              f"Padrão: {escape(_texto_valor(d, d.padrao))} · aceita: {escape(cr.faixa_texto(d))}"]
    if d.item:
        linhas.append(f"Origem (item da norma ou decisão): {escape(sem_codigos(d.item))}")
    if d.escopos:
        linhas.append(f"Pode ser definido por: {escape(', '.join(d.escopos))}")
    if d.afeta:
        linhas.append(f"Ao mudar, refaz: {escape(', '.join(d.afeta))}")
    return "<p style='white-space:pre-wrap'>" + "<br>".join(linhas) + "</p>"


def _texto_valor(d: cr.DefinicaoCriterio, v) -> str:
    return _num(v) if d.tipo == "número" and isinstance(v, (int, float)) else cr.formatar_valor(d, v)


class SubstituirCriterios(QUndoCommand):
    def __init__(self, projeto: Projeto, criterios: list[Criterio], norma: str) -> None:
        super().__init__("Alterar critérios")
        self.projeto = projeto
        self.antes = (copy.deepcopy(projeto.criterios), projeto.norma)
        self.depois = (copy.deepcopy(criterios), norma)

    def _aplicar(self, par) -> None:
        self.projeto.criterios, self.projeto.norma = copy.deepcopy(par[0]), par[1]
        self.projeto.registrar_alteracao()

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


class _Tabelas(dict):
    """IU.F19: dicionário das tabelas de sobrescritas que cria a tabela do critério no primeiro acesso por chave."""

    def __init__(self, criar) -> None:
        super().__init__()
        self._criar = criar

    def __missing__(self, chave: str):
        tabela = self[chave] = self._criar(chave)
        return tabela


class JanelaCriterios(QDialog):
    redefinirPadraoApp = Signal()
    def __init__(self, projeto: Projeto, pai: QWidget | None = None, *, assunto: str = "",
                 chaves: tuple[str, ...] = (), so_alterados: bool = False) -> None:
        super().__init__(pai)
        self.setObjectName("janelaCriterios")
        self.setWindowTitle("Central de critérios" + (f" — {assunto}" if assunto else ""))
        self._chaves_assunto = tuple(k for k in chaves if k in cr.POR_CHAVE)
        self.resize(1280, 760)
        self.projeto = projeto
        self.autor = projeto.obra.autores[0] if projeto.obra.autores else ""
        self.hoje = datetime.date.today().strftime("%d/%m/%Y")

        # alvos: id ↔ nome mostrado
        self.alvos: dict[str, dict[str, str]] = {"escritório": {"": "—"}, "edifício": {}, "pavimento": {}}
        for e in projeto.edificios:
            self.alvos["edifício"][e.id] = e.nome
            for p in e.pavimentos:
                self.alvos["pavimento"][p.id] = f"{e.nome} › {p.nome}"
        self.nomes = {k: v for d in self.alvos.values() for k, v in d.items() if k}
        opcoes_alvo = ("—", *self.alvos["edifício"].values(), *self.alvos["pavimento"].values())

        externo = QVBoxLayout(self)
        divisor = QSplitter(Qt.Orientation.Horizontal)
        divisor.setChildrenCollapsible(False)
        externo.addWidget(divisor, 1)
        # árvore por elemento (pedido de 08/11/2026)
        self.arvore = QTreeWidget()
        self.arvore.setObjectName("arvoreCriterios")
        self.arvore.setHeaderHidden(True)
        raiz = QTreeWidgetItem([f"{TODAS_CATEGORIAS} ({len(cr.CATALOGO)})"])
        raiz.setData(0, Qt.ItemDataRole.UserRole, TODAS_CATEGORIAS)
        self.arvore.addTopLevelItem(raiz)
        self.itens_categoria: dict[str, QTreeWidgetItem] = {TODAS_CATEGORIAS: raiz}
        # P.8a: categorias dentro de grupos (regra geral de 13/11/2026)
        self.itens_grupo: dict[str, QTreeWidgetItem] = {}
        for grupo, categorias in cr.GRUPOS:
            n_grupo = len(cr.do_grupo(grupo))
            item_grupo = QTreeWidgetItem([f"{grupo} ({n_grupo})" if n_grupo else f"{grupo} (vazio)"])
            item_grupo.setData(0, Qt.ItemDataRole.UserRole, PREFIXO_GRUPO + grupo)
            raiz.addChild(item_grupo)
            self.itens_grupo[grupo] = item_grupo
            for categoria in categorias:
                n = len(cr.da_categoria(categoria))
                item = QTreeWidgetItem([f"{categoria} ({n})" if n else f"{categoria} (vazio)"])
                item.setData(0, Qt.ItemDataRole.UserRole, categoria)
                if not n:
                    item.setForeground(0, QBrush(QColor(CORES.texto_desabilitado)))
                    item.setToolTip(0, "Os critérios desta categoria entram com o item correspondente.")
                item_grupo.addChild(item)
                self.itens_categoria[categoria] = item
            item_grupo.setExpanded(True)
        raiz.setExpanded(True)
        self.arvore.setCurrentItem(raiz)
        # A árvore abre na largura dos nomes (IU.4): nada de «Modelagem e análise (…».
        self.arvore.resizeColumnToContents(0)
        largura_arvore = min(max(self.arvore.sizeHintForColumn(0) + 36, 220), 360)
        self.arvore.setMinimumWidth(largura_arvore)
        # AB.2: busca por nome acima do menu de assuntos
        esquerda = QWidget()
        coluna_esq = QVBoxLayout(esquerda)
        coluna_esq.setContentsMargins(0, 0, 0, 0)
        coluna_esq.setSpacing(6)
        self.busca = QLineEdit()
        self.busca.setObjectName("buscaCriterios")
        self.busca.setPlaceholderText("Buscar critério…")
        self.busca.setClearButtonEnabled(True)
        self.busca.addAction(icone("pesquisar"), QLineEdit.ActionPosition.LeadingPosition)
        coluna_esq.addWidget(self.busca)
        coluna_esq.addWidget(self.arvore, 1)
        divisor.addWidget(esquerda)
        corpo = QWidget()
        divisor.addWidget(corpo)
        divisor.setStretchFactor(1, 1)
        divisor.setSizes([largura_arvore, 1280 - largura_arvore])
        coluna = QVBoxLayout(corpo)
        coluna.setContentsMargins(0, 0, 0, 0)
        topo = QFormLayout()
        self.norma = QComboBox()
        self.norma.setObjectName("normaProjeto")
        self.norma.addItems(PERFIS_NORMA)
        self.norma.setCurrentText(projeto.norma)
        topo.addRow("Norma de concreto do projeto", self.norma)
        self.filtro = QComboBox()
        self.filtro.setObjectName("filtroCriterios")
        self.filtro.addItem("Todos os critérios", TODOS)
        self.filtro.addItem("Alterados do padrão", ALTERADOS)
        if self._chaves_assunto:
            self.filtro.addItem(f"Só os critérios de {assunto or 'este grupo'}", ASSUNTO)
        self.filtro.setCurrentIndex(self.filtro.findData(
            ASSUNTO if self._chaves_assunto else ALTERADOS if so_alterados else TODOS))
        topo.addRow("Mostrar", self.filtro)
        # AB.2: cartões (chaves e seletores) ou a tabela completa, com sobrescritas e comparação
        self.seletor_vista = Seletor((CARTOES, TABELA), CARTOES)
        self.seletor_vista.setObjectName("seletorSegmentado")
        self.seletor_vista.escolhido.connect(self.mostrar_vista)
        topo.addRow("Ver como", self.seletor_vista)
        coluna.addLayout(topo)
        self.aviso_norma = faixa_aviso(AVISO_2014)
        coluna.addWidget(self.aviso_norma)
        self.vistas = QStackedWidget()
        self.vistas.setObjectName("vistasCriterios")
        coluna.addWidget(self.vistas, 1)
        self.cartoes = PainelCartoes()
        self.vistas.addWidget(self.cartoes)
        pagina_tabela = QWidget()
        self.vistas.addWidget(pagina_tabela)
        coluna_cartoes = coluna
        coluna = QVBoxLayout(pagina_tabela)
        coluna.setContentsMargins(0, 0, 0, 0)
        # comparação lado a lado com o padrão (pedido de 08/11/2026, como o "+ Edifício" do TQS)
        self.comparados: list[str] = []
        comparar = QHBoxLayout()
        rotulo_comparar = QLabel("Comparar com o padrão:")
        comparar.addWidget(rotulo_comparar)
        self.botao_mais_edificio = QToolButton()
        self.botao_mais_edificio.setObjectName("maisEdificio")
        self.botao_mais_edificio.setText("+ Edifício")
        self.botao_mais_edificio.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.menu_mais_edificio = QMenu(self.botao_mais_edificio)
        self.menu_mais_edificio.aboutToShow.connect(self._montar_menu_comparar)
        self.botao_mais_edificio.setMenu(self.menu_mais_edificio)
        comparar.addWidget(self.botao_mais_edificio)
        self.botao_menos_edificio = QToolButton()
        self.botao_menos_edificio.setObjectName("menosEdificio")
        self.botao_menos_edificio.setText("− Edifício")
        self.botao_menos_edificio.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.menu_menos_edificio = QMenu(self.botao_menos_edificio)
        self.menu_menos_edificio.aboutToShow.connect(self._montar_menu_tirar)
        self.botao_menos_edificio.setMenu(self.menu_menos_edificio)
        comparar.addWidget(self.botao_menos_edificio)
        self.resumo_comparacao = QLabel()
        self.resumo_comparacao.setObjectName("resumoComparacao")
        pintar(self.resumo_comparacao, lambda: f"color:{CORES.texto_secundario};")
        comparar.addWidget(self.resumo_comparacao, 1)
        coluna.addLayout(comparar)

        self._lista = QTableWidget(len(cr.CATALOGO), len(COLUNAS_LISTA))
        self._lista.setObjectName("listaCriterios")
        self._lista.setHorizontalHeaderLabels(COLUNAS_LISTA)
        self._lista.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._lista.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._lista.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._lista.verticalHeader().hide()
        self._lista.horizontalHeader().setSectionResizeMode(len(COLUNAS_LISTA) - 1, QHeaderView.ResizeMode.Stretch)
        coluna.addWidget(self._lista, 1)

        self.grupo_sobrescritas = QGroupBox()
        caixa = QVBoxLayout(self.grupo_sobrescritas)
        self.pilha = QStackedWidget()
        # IU.F19 (06/12/2026): a tabela de sobrescritas de cada critério nasce quando é mostrada ou editada (vigia de
        # 05/12: 8,2 s para abrir a janela no notebook, quase tudo nas 353 tabelas criadas e estilizadas de uma vez);
        # as que não nasceram contam com as linhas de origem, iguais às que a tabela teria
        self.tabelas: dict[str, TabelaEditavel] = _Tabelas(self._criar_tabela)
        # Sobrescritas que esta tela não mostra (chave fora do catálogo, escopo elemento) ficam
        # intactas e voltam no resultado (revisão C.6–C.8).
        self._ocultos = [copy.deepcopy(c) for c in projeto.criterios
                         if c.chave not in cr.POR_CHAVE or c.escopo not in ESCOPOS_NA_TELA]
        originais: dict[str, list[Criterio]] = {}
        for c in projeto.criterios:
            if c.chave in cr.POR_CHAVE and c.escopo in ESCOPOS_NA_TELA:
                originais.setdefault(c.chave, []).append(c)
        self._originais = {c.id: c for c in projeto.criterios}
        self._opcoes_alvo = opcoes_alvo
        self._linhas_iniciais = {k: [self._linha(c) for c in lista] for k, lista in originais.items()}
        # IU.4: quase sempre vazia; a lista dos critérios fica com o espaço.
        self.pilha.setMaximumHeight(ALTURA_MAX_SOBRESCRITAS)
        caixa.addWidget(self.pilha)
        botoes = QHBoxLayout()
        self.botao_adicionar = QPushButton("Adicionar sobrescrita")
        self.botao_remover = QPushButton("Remover sobrescrita")
        botoes.addWidget(self.botao_adicionar)
        botoes.addWidget(self.botao_remover)
        botoes.addStretch(1)
        # D-72 (Eng. Rodrigo, 11/11/2026 19h00): volta todos os padrões de instalação do programa
        self.botao_redefinir_app = QPushButton("Redefinir padrão do aplicativo")
        self.botao_redefinir_app.setObjectName("botaoRedefinirPadraoApp")
        self.botao_redefinir_app.setToolTip("Apaga as preferências gravadas no programa e volta às de instalação "
                                            "(os projetos não mudam)")
        self.botao_redefinir_app.clicked.connect(self.redefinirPadraoApp.emit)
        botoes.addWidget(self.botao_redefinir_app)
        caixa.addLayout(botoes)
        nota = QLabel("Precedência: padrão → escritório → edifício → pavimento → elemento (o mais específico "
                      "vence). Sobrescrita por elemento chega quando houver elementos no modelo.")
        if self._ocultos:
            nota.setText(nota.text() + f" {len(self._ocultos)} sobrescrita(s) fora desta tela (elemento ou "
                         "critério desconhecido) ficam como estão.")
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        caixa.addWidget(nota)
        coluna.addWidget(self.grupo_sobrescritas, 0)
        coluna = coluna_cartoes

        self.invalidados = QLabel()
        self.invalidados.setObjectName("invalidados")
        self.invalidados.setWordWrap(True)
        coluna.addWidget(self.invalidados)
        self.pendencias = QLabel()
        self.pendencias.setWordWrap(True)
        pintar(self.pendencias, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.pendencias)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        externo.addWidget(self.barra)

        self._lista.currentCellChanged.connect(lambda r, *_: self._mostrar_sobrescritas(r))
        self.arvore.currentItemChanged.connect(lambda *_: self._aplicar_filtro())
        self.norma.activated.connect(lambda *_: self._atualizar())
        self.filtro.currentIndexChanged.connect(lambda *_: self._aplicar_filtro())
        self.busca.textChanged.connect(lambda *_: self._aplicar_filtro())
        self.botao_adicionar.clicked.connect(self.adicionar)
        self.botao_remover.clicked.connect(self.remover)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self._editando_cartao = False
        self._lista.selectRow(0)
        self._mostrar_sobrescritas(0)
        self._atualizar()
        # JA.18 (20/12/2026, notebook): no filtro «Alterados do padrão» o `_atualizar` já aplicou o filtro e montou os
        # cartões; aplicar de novo montava tudo duas vezes (Critérios com alterações 1,3 s no notebook)
        if self.filtro.currentData() != ALTERADOS:
            self._aplicar_filtro()

    # --- AB.2: vista em cartões ----------------------------------------------------------
    def mostrar_vista(self, nome: str) -> None:
        if nome == TABELA:
            self._preencher_lista_se_preciso()
        self.vistas.setCurrentIndex(1 if nome == TABELA else 0)
        self.seletor_vista.botoes[nome].setChecked(True)
        if nome == CARTOES:
            self._montar_cartoes()

    def vista_atual(self) -> str:
        return TABELA if self.vistas.currentIndex() == 1 else CARTOES

    def padrao_de(self, chave: str):
        return cr.valor_efetivo(chave, [], self.norma.currentText()).valor

    def _linha_projeto(self, chave: str) -> int:
        return next((r for r, linha in enumerate(self._linhas_de(chave))
                     if str(linha.get("escopo") or "escritório") == "escritório"), -1)

    def valor_projeto(self, chave: str):
        """Valor do projeto (sobrescrita de escopo escritório) ou o padrão da norma escolhida."""
        d = cr.POR_CHAVE[chave]
        r = self._linha_projeto(chave)
        if r < 0:
            return self.padrao_de(chave)
        valor = self._linhas_de(chave)[r].get("valor")
        if d.tipo == "número":
            return valor if isinstance(valor, float) else self.padrao_de(chave)
        try:
            return cr.ler_valor(d, str(valor or ""))
        except ValueError:
            return self.padrao_de(chave)

    def outros_escopos(self, chave: str) -> int:
        return sum(1 for linha in self._linhas_de(chave) if str(linha.get("escopo") or "escritório") != "escritório")

    def definir_valor_projeto(self, chave: str, valor) -> None:
        """Grava o valor do projeto na tabela do critério; `None` ou o próprio padrão apagam a sobrescrita."""
        d = cr.POR_CHAVE[chave]
        tabela = self.tabelas[chave]
        r = self._linha_projeto(chave)
        self._editando_cartao = True
        try:
            if valor is None or valor == self.padrao_de(chave):
                if r >= 0:
                    tabela.modelo.remover_linha(r)
            else:
                texto = valor if d.tipo == "número" else cr.formatar_valor(d, valor)
                if r < 0:
                    tabela.modelo.adicionar_linha({"escopo": "escritório", "alvo": "—", "valor": texto, "quem": "",
                                                   "id": ""})
                else:
                    tabela.modelo.linhas[r]["valor"] = texto
                    k = next(i for i, c in enumerate(tabela.modelo.colunas) if c.chave == "valor")
                    tabela.modelo.erros.pop((r, k), None)
                    indice = tabela.modelo.index(r, k)
                    tabela.modelo.dataChanged.emit(indice, indice)
                    tabela.modelo.dadosAlterados.emit()
        finally:
            self._editando_cartao = False
        linha = self.cartoes.linha_montada(chave)    # JA.11: sem montar os cartões que faltam
        if linha is not None and valor is None:      # «voltar ao padrão» pela marca: o controle volta junto
            self._montar_cartoes()

    def abrir_na_tabela(self, chave: str) -> None:
        self.mostrar_vista(TABELA)
        r = [d.chave for d in cr.CATALOGO].index(chave)
        if not self._lista.isRowHidden(r):
            self._lista.selectRow(r)

    def _montar_cartoes(self) -> None:
        if self._editando_cartao or not hasattr(self, "cartoes"):
            return
        visiveis = [cr.POR_CHAVE[k] for k in self.visiveis()]
        self.cartoes.montar(visiveis, self.valor_projeto, self.padrao_de, self.outros_escopos,
                            self.definir_valor_projeto, self.abrir_na_tabela, ajuda_criterio,
                            vazio=self.grupo_sobrescritas.title() if not visiveis else "")

    # --- conversão ---------------------------------------------------------------------
    def _linha(self, c: Criterio) -> dict:
        alvo = "—" if c.escopo == "escritório" else self.alvos.get(c.escopo, {}).get(c.alvo, c.alvo)
        quem = " em ".join(x for x in (c.autor, c.data) if x)
        d = cr.POR_CHAVE.get(c.chave)
        valor = float(c.valor) if d is None or d.tipo == "número" else cr.formatar_valor(d, c.valor)
        return {"escopo": c.escopo, "alvo": alvo, "valor": valor, "quem": quem, "id": c.id}

    def _criar_tabela(self, chave: str) -> TabelaEditavel:
        d = cr.POR_CHAVE[chave]
        escopos = tuple(e for e in d.escopos if e in ESCOPOS_NA_TELA)
        colunas = [Coluna("escopo", "Escopo", opcoes=escopos),
                   Coluna("alvo", "Edifício ou pavimento", opcoes=self._opcoes_alvo),
                   _coluna_valor(d),
                   Coluna("quem", "Alterado por / em", editavel=False)]
        tabela = TabelaEditavel(colunas, self._linhas_iniciais.get(chave, ()))
        tabela.setObjectName(f"sobrescritas_{chave}")
        tabela.dadosAlterados.connect(self._atualizar)
        self.pilha.addWidget(tabela)
        return tabela

    def _linhas_de(self, chave: str):
        """As linhas da tabela do critério; sem tabela criada, as de origem (a tabela as copiaria iguais)."""
        tabela = dict.get(self.tabelas, chave)
        return tabela.modelo.linhas if tabela is not None else self._linhas_iniciais.get(chave, ())

    def _id_do_alvo(self, escopo: str, nome: str, original: Criterio | None = None) -> str:
        if escopo == "escritório":
            return ""
        # linha que não mudou de alvo mantém o id original, mesmo com nomes repetidos (revisão C.6–C.8)
        if original is not None and original.escopo == escopo and self._linha(original)["alvo"] == nome:
            return original.alvo
        for ident, texto in self.alvos.get(escopo, {}).items():
            if texto == nome:
                return ident
        return nome if nome != "—" else ""

    def criterios(self) -> list[Criterio]:
        resultado = []
        for d in cr.CATALOGO:
            for linha in self._linhas_de(d.chave):
                escopo = str(linha.get("escopo") or "escritório")
                valor = linha.get("valor")
                original = self._originais.get(linha.get("id"))
                if d.tipo == "número":
                    valor = valor if isinstance(valor, float) else float("nan")
                else:
                    try:
                        valor = cr.ler_valor(d, str(valor or ""))
                    except ValueError:
                        valor = str(valor or "")   # inválido: a validação do projeto acusa e o OK fica desligado
                alvo = self._id_do_alvo(escopo, str(linha.get("alvo") or "—"), original)
                # JA.28: com original, o id vem dele (sem sortear um uuid novo para jogar fora a cada chamada)
                c = Criterio(d.chave, valor, escopo, alvo) if original is None else \
                    Criterio(d.chave, valor, escopo, alvo, id=original.id)
                if original is not None:
                    mudou = (original.valor, original.escopo, original.alvo) != (c.valor, c.escopo, c.alvo)
                    c.autor, c.data = (self.autor, self.hoje) if mudou else (original.autor, original.data)
                else:
                    c.autor, c.data = self.autor, self.hoje
                resultado.append(c)
        return resultado + copy.deepcopy(self._ocultos)

    def chaves_alteradas(self, novos: list[Criterio] | None = None) -> set[str]:
        # JA.28 (20/12/2026): assinaturas agrupadas por chave numa passada (antes, cada chave varria as duas listas
        # inteiras: quadrático no nº de sobrescritas da obra importada); `novos` evita refazer `criterios()`
        def assinaturas(lista) -> dict[str, list]:
            grupos: dict[str, list] = {}
            for c in lista:
                grupos.setdefault(c.chave, []).append((c.chave, c.escopo, c.alvo, repr(c.valor)))
            return {k: sorted(v) for k, v in grupos.items()}
        novas = assinaturas(self.criterios() if novos is None else novos)
        antigas = assinaturas(self.projeto.criterios)
        alteradas = {k for k in novas.keys() | antigas.keys() if novas.get(k) != antigas.get(k)}
        if self.norma.currentText() != self.projeto.norma:
            alteradas |= {d.chave for d in cr.CATALOGO}   # a origem dos padrões muda com a norma
        return alteradas

    # --- ações -------------------------------------------------------------------------
    def visiveis(self) -> list[str]:
        return [d.chave for r, d in enumerate(cr.CATALOGO) if not self._lista.isRowHidden(r)]

    def _aplicar_filtro(self) -> None:
        modo = self.filtro.currentData()
        termo = self.busca.text().strip().lower() if hasattr(self, "busca") else ""
        # JA.28: as chaves com sobrescrita (as linhas das tabelas e as que esta tela não mostra), sem montar a lista
        # de critérios nem procurar cada chave nela (685 × nº de sobrescritas)
        com_sobrescrita = ({k for k in cr.POR_CHAVE if self._linhas_de(k)} | {c.chave for c in self._ocultos}
                           if modo == ALTERADOS else set())
        categoria = self.categoria_atual()
        if categoria == TODAS_CATEGORIAS:
            da_categoria = None
        elif categoria.startswith(PREFIXO_GRUPO):
            da_categoria = set(cr.do_grupo(categoria[len(PREFIXO_GRUPO):]))
        else:
            da_categoria = set(cr.da_categoria(categoria))
        for r, d in enumerate(cr.CATALOGO):
            if modo == ASSUNTO:
                mostrar = d.chave in self._chaves_assunto
            elif modo == ALTERADOS:
                mostrar = d.chave in com_sobrescrita
            else:
                mostrar = True
            if da_categoria is not None:
                mostrar = mostrar and d.chave in da_categoria
            if termo:
                mostrar = mostrar and termo in f"{d.rotulo} {d.grupo} {d.chave}".lower()
            self._lista.setRowHidden(r, not mostrar)
        visiveis = [r for r in range(len(cr.CATALOGO)) if not self._lista.isRowHidden(r)]
        self.grupo_sobrescritas.setEnabled(bool(visiveis))
        if visiveis:
            atual = self._lista.currentRow()
            if self._lista.isRowHidden(atual) or atual not in visiveis:
                atual = visiveis[0]
                self._lista.selectRow(atual)
            self._mostrar_sobrescritas(atual)
        elif da_categoria is not None and not da_categoria:
            self.grupo_sobrescritas.setTitle(f"{categoria.removeprefix(PREFIXO_GRUPO)}: ainda sem critérios no catálogo")
        elif modo == ALTERADOS:
            self.grupo_sobrescritas.setTitle("Nenhum critério alterado do padrão neste projeto")
        else:
            self.grupo_sobrescritas.setTitle("Nenhum critério neste filtro")
        if self.vista_atual() == CARTOES:
            self._montar_cartoes()

    def categoria_atual(self) -> str:
        item = self.arvore.currentItem() if hasattr(self, "arvore") else None
        return item.data(0, Qt.ItemDataRole.UserRole) if item is not None else TODAS_CATEGORIAS

    def mostrar_categoria(self, categoria: str) -> None:
        self.arvore.setCurrentItem(self.itens_categoria[categoria])

    def mostrar_grupo(self, grupo: str) -> None:
        self.arvore.setCurrentItem(self.itens_grupo[grupo])

    # --- comparação com o padrão -------------------------------------------------------
    def _montar_menu_comparar(self) -> None:
        self.menu_mais_edificio.clear()
        livres = [(i, n) for i, n in self.alvos["edifício"].items() if i not in self.comparados]
        if not livres:
            self.menu_mais_edificio.addAction("Todos os edifícios já estão na comparação").setEnabled(False)
        for ident, nome in livres:
            self.menu_mais_edificio.addAction(nome, lambda i=ident: self.comparar_edificio(i))

    def _montar_menu_tirar(self) -> None:
        self.menu_menos_edificio.clear()
        for ident in self.comparados:
            self.menu_menos_edificio.addAction(self.alvos["edifício"][ident],
                                               lambda i=ident: self.tirar_da_comparacao(i))

    def comparar_edificio(self, ident: str) -> None:
        if ident in self.alvos["edifício"] and ident not in self.comparados:
            self.comparados.append(ident)
            self._atualizar()

    def tirar_da_comparacao(self, ident: str) -> None:
        if ident in self.comparados:
            self.comparados.remove(ident)
            self._atualizar()

    def colunas(self) -> list[str]:
        """Títulos da lista: as colunas dos edifícios comparados ficam logo depois do Padrão."""
        nomes = [f"Edifício: {self.alvos['edifício'][i]}" for i in self.comparados]
        return [*COLUNAS_LISTA[:3], *nomes, *COLUNAS_LISTA[3:]]

    def chave_atual(self) -> str:
        r = self._lista.currentRow()
        return cr.CATALOGO[r if 0 <= r < len(cr.CATALOGO) else 0].chave

    def adicionar(self) -> None:
        d = cr.POR_CHAVE[self.chave_atual()]
        tabela = self.tabelas[d.chave]
        valor = d.padrao if d.tipo == "número" else cr.formatar_valor(d, d.padrao)
        tabela.modelo.adicionar_linha({"escopo": "escritório", "alvo": "—", "valor": valor, "quem": "", "id": ""})
        tabela.selectRow(tabela.modelo.rowCount() - 1)

    def remover(self) -> None:
        tabela = self.tabelas[self.chave_atual()]
        linha = tabela.currentIndex().row()
        if linha >= 0:
            tabela.modelo.remover_linha(linha)

    # --- estado ------------------------------------------------------------------------
    def _mostrar_sobrescritas(self, linha: int) -> None:
        if not 0 <= linha < len(cr.CATALOGO):
            return
        d = cr.CATALOGO[linha]
        self.pilha.setCurrentWidget(self.tabelas[d.chave])
        etapas = ", ".join(etapa_do_fluxo(n).nome for n in cr.etapas_invalidadas({d.chave}))
        # IU.4: título curto (o QGroupBox não quebra linha); o que muda inteiro fica na dica.
        self.grupo_sobrescritas.setTitle(f"Sobrescritas de {rotulo_na_unidade(d.rotulo, d.grandeza)} — etapas: {etapas}")
        self.grupo_sobrescritas.setToolTip(f"Muda: {', '.join(d.afeta)}")

    def _preencher_lista(self, criterios: list[Criterio], norma: str) -> None:
        titulos = self.colunas()
        if self._lista.columnCount() != len(titulos):
            self._lista.setColumnCount(len(titulos))
        self._lista.setHorizontalHeaderLabels(titulos)
        n_comp = len(self.comparados)
        destaque = QBrush(QColor(CORES.ambar_fundo))
        diferencas = {i: cr.comparar_com_padrao(criterios, norma, i) for i in self.comparados}
        for r, d in enumerate(cr.CATALOGO):
            for k, ident in enumerate(self.comparados):
                valor = cr.valor_efetivo(d.chave, criterios, norma, edificio=ident).valor
                item = QTableWidgetItem(_texto_valor(d, valor))
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if d.chave in diferencas[ident]:
                    item.setBackground(destaque)
                    fonte = item.font()
                    fonte.setBold(True)
                    item.setFont(fonte)
                    item.setToolTip(f"Difere do padrão ({_texto_valor(d, d.padrao)})")
                else:
                    item.setToolTip("Igual ao padrão")
                self._lista.setItem(r, 3 + k, item)
            efetivo = cr.valor_efetivo(d.chave, criterios, norma, nomes=self.nomes)
            n = sum(1 for c in criterios if c.chave == d.chave)
            textos = (rotulo_na_unidade(d.rotulo, d.grandeza), _texto_valor(d, efetivo.valor), _texto_valor(d, d.padrao), cr.faixa_texto(d),
                      sem_codigos(d.item), str(n) if n else "—",
                      sem_codigos(efetivo.origem) + (" (há valores por edifício/pavimento)" if
                                        any(c.chave == d.chave and c.escopo != "escritório" for c in criterios) else ""))
            for k, texto in enumerate(textos):
                item = QTableWidgetItem(texto)
                item.setToolTip(texto)
                if k == 0:                               # ⓘ: a explicação do critério ao parar o mouse no nome
                    item.setIcon(icone("info"))
                    item.setToolTip(ajuda_criterio(d))
                coluna_tela = k if k < 3 else k + n_comp
                if k in (1, 2, 5):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if k == 1 and efetivo.escopo != "padrão":
                    fonte = item.font()
                    fonte.setBold(True)
                    item.setFont(fonte)
                self._lista.setItem(r, coluna_tela, item)
        self._lista.resizeColumnsToContents()
        cabecalho = self._lista.horizontalHeader()
        for k in range(len(titulos)):
            cabecalho.setSectionResizeMode(k, QHeaderView.ResizeMode.Interactive)
        cabecalho.setSectionResizeMode(len(titulos) - 1, QHeaderView.ResizeMode.Stretch)
        # IU.4: o nome do critério não empurra o valor para fora da tela; o nome inteiro fica na dica.
        self._lista.setTextElideMode(Qt.TextElideMode.ElideRight)
        if self._lista.columnWidth(0) > LARGURA_MAX_CRITERIO:
            self._lista.setColumnWidth(0, LARGURA_MAX_CRITERIO)
        for k in range(1, len(titulos) - 1):
            if self._lista.columnWidth(k) > LARGURA_MAX_COLUNA:
                self._lista.setColumnWidth(k, LARGURA_MAX_COLUNA)
        if self.comparados:
            partes = [f"{self.alvos['edifício'][i]}: "
                      + (f"{len(diferencas[i])} critério(s) diferente(s) do padrão" if diferencas[i] else "igual ao padrão")
                      for i in self.comparados]
            self.resumo_comparacao.setText(" • ".join(partes))
        else:
            self.resumo_comparacao.setText("nenhum edifício na comparação")
        self.botao_menos_edificio.setEnabled(bool(self.comparados))

    @property
    def lista(self) -> QTableWidget:
        """A tabela de todos os critérios (vista Tabela), preenchida quando aparece ou quando alguém a lê (JA.8e)."""
        self._preencher_lista_se_preciso()
        return self._lista

    def _preencher_lista_se_preciso(self) -> None:
        if getattr(self, "_lista_suja", False):
            self._lista_suja = False
            self._preencher_lista(self.criterios(), self.norma.currentText())

    def _atualizar(self) -> None:
        criterios, norma = self.criterios(), self.norma.currentText()
        self.aviso_norma.setVisible(norma.startswith("NBR 6118:2014"))
        # JA.8e (19/12/2026): a tabela (~300 linhas com dicas, ~0,2 s na OBRA-7) só é refeita com a vista Tabela à
        # mostra; na de cartões (a de abrir) ela fica para quando aparecer ou for lida (`lista`)
        self._lista_suja = True
        if self.vistas.currentIndex() == 1 and self.isVisible():
            self._preencher_lista_se_preciso()
        teste = Projeto(edificios=self.projeto.edificios, criterios=criterios)
        # IU.F19: só os erros dos critérios contam aqui. JA.3 (15/12/2026): só eles são conferidos (os de caminho
        # «criterios…» do `validar`, na mesma ordem: critérios de pranchas e sobrescritas), sem validar o edifício
        # inteiro a cada edição (~0,1–0,2 s na OBRA-7)
        erros = [p.mensagem for p in (*problemas_dos_criterios_pranchas(teste), *problemas_dos_criterios(teste))
                 if p.severidade == ERRO]
        alteradas = self.chaves_alteradas(criterios)
        tabelas_validas = all(t.valido() for t in self.tabelas.values())
        self.barra.botao_aplicar.setEnabled(bool(alteradas) and tabelas_validas and not erros)
        if not tabelas_validas:
            self.barra.motivo.setText("Há campo inválido")
        elif erros:
            self.barra.motivo.setText("Há pendências")
        else:
            self.barra.motivo.setText("" if alteradas else "Nada alterado")
        afetados = cr.afetados(alteradas)
        etapas = ", ".join(etapa_do_fluxo(n).nome for n in cr.etapas_invalidadas(alteradas))
        self.invalidados.setText((f"Ao aplicar, serão invalidados: {'; '.join(afetados)} (etapas: {etapas}).")
                                 if afetados else "Nenhum resultado será invalidado.")
        self.pendencias.setText(("Pendências: " + " • ".join(erros)) if erros else "Sem pendências nos critérios.")
        if hasattr(self, "filtro") and self.filtro.currentData() == ALTERADOS:
            self._aplicar_filtro()   # sobrescrita nova ou removida entra ou sai do filtro
