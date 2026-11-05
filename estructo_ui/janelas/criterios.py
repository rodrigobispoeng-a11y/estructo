"""Critérios do projeto (PLANEJAMENTO 7.2), itens C.7 e C.10.2.

À esquerda, os tipos de elemento (C.10: Gerais, Estabilidade global, Vigas, ...), com pesquisa por
código ou nome; à direita, a seção do tipo escolhido: código (CR1, CR2, ...), valor efetivo, padrão,
faixa, unidade, item da norma e de onde vem o valor; abaixo, as sobrescritas do critério selecionado
por escopo (escritório, edifício, pavimento). Ao aplicar, a janela diz quais resultados serão
invalidados. A norma do projeto também se escolhe aqui. Tipo sem critério no catálogo aparece com
"nenhum critério ainda".
"""
from __future__ import annotations

import copy
import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QUndoCommand
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QPushButton, QSplitter, QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget,
)

from estructo import criterios as cr
from estructo.modelo import ERRO, PERFIS_NORMA, Criterio, Projeto, validar
from estructo.unidades import de_interna, formatar_numero, unidade_de_apresentacao
from estructo_ui.comandos import normalizar
from estructo_ui.entrada import BarraAplicarCancelar, Coluna, TabelaEditavel
from estructo_ui.janela_principal_util import faixa_aviso
from estructo_ui.ribbon import ICONE_TIPO_CRITERIO
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone

ESCOPOS_NA_TELA = ("escritório", "edifício", "pavimento")   # elementos ainda não existem no modelo
COLUNAS_LISTA = ("Código", "Critério", "Valor efetivo", "Padrão", "Faixa", "Unidade", "Item (NBR 6118)", "Sobrescritas",
                 "De onde vem")
COL_CODIGO, COL_EFETIVO, COL_PADRAO = (COLUNAS_LISTA.index(n) for n in ("Código", "Valor efetivo", "Padrão"))
COL_SOBRESCRITAS, COL_ORIGEM = COLUNAS_LISTA.index("Sobrescritas"), COLUNAS_LISTA.index("De onde vem")
NENHUM_CRITERIO = "nenhum critério ainda"
LARGURA_MAX_CRITERIO = 250   # px; acima disso o nome quebra em duas linhas e sobra espaço para "De onde vem"
SEM_UNIDADE = "adim."
AVISO_2014 = ("Perfil NBR 6118:2014 só para validar contra o TQS (V22/V23/V25 usam 2014). "
              "Projeto novo usa a NBR 6118:2026.")


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def corresponde(definicao: cr.DefinicaoCriterio, texto: str) -> bool:
    """Pesquisa da janela: código exato ("cr5", "CR5") ou parte do nome, sem acento nem caixa."""
    alvo = normalizar(texto.strip())
    return not alvo or normalizar(definicao.codigo) == alvo or alvo in normalizar(definicao.rotulo)


def _num(v: float) -> str:
    return formatar_numero(v, 3 if v < 10 else 0)


def unidade(grandeza: str, perfil: str) -> str:
    """Unidade de apresentação do critério; adimensional aparece como "adim."."""
    return unidade_de_apresentacao(grandeza, perfil) or SEM_UNIDADE


def _apresentar(valor: float, grandeza: str, perfil: str) -> str:
    """Valor canônico (ADR-0001) convertido para a unidade de apresentação (conversão de borda)."""
    un = unidade_de_apresentacao(grandeza, perfil)
    return _num(de_interna(valor, grandeza, un) if un else valor)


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




class JanelaCriterios(QDialog):
    """`tipo` abre a janela na seção desse tipo de elemento; `codigo` (ex.: "CR5") seleciona o critério
    (e o seu tipo). Sem nada, abre em "Gerais" com o primeiro critério selecionado."""

    def __init__(self, projeto: Projeto, pai: QWidget | None = None, tipo: str | None = None,
                 codigo: str | None = None) -> None:
        super().__init__(pai)
        if tipo is not None and tipo not in cr.TIPOS_ELEMENTO_CRITERIO:
            raise ValueError(f"tipo de elemento desconhecido: {tipo!r}")
        self.setObjectName("janelaCriterios")
        self.setWindowTitle("Critérios do projeto")
        self.resize(1280, 720)
        self.projeto = projeto
        self.autor = projeto.obra.autores[0] if projeto.obra.autores else ""
        self.hoje = datetime.date.today().strftime("%d/%m/%Y")
        self.linhas_visiveis: list[cr.DefinicaoCriterio] = []   # critérios na tabela, na ordem das linhas
        self._tipo = ""

        # alvos: id ↔ nome mostrado
        self.alvos: dict[str, dict[str, str]] = {"escritório": {"": "—"}, "edifício": {}, "pavimento": {}}
        for e in projeto.edificios:
            self.alvos["edifício"][e.id] = e.nome
            for p in e.pavimentos:
                self.alvos["pavimento"][p.id] = f"{e.nome} › {p.nome}"
        self.nomes = {k: v for d in self.alvos.values() for k, v in d.items() if k}
        opcoes_alvo = ("—", *self.alvos["edifício"].values(), *self.alvos["pavimento"].values())

        coluna = QVBoxLayout(self)
        topo = QFormLayout()
        self.norma = QComboBox()
        self.norma.setObjectName("normaProjeto")
        self.norma.addItems(PERFIS_NORMA)
        self.norma.setCurrentText(projeto.norma)
        topo.addRow("Norma de concreto do projeto", self.norma)
        coluna.addLayout(topo)
        self.aviso_norma = faixa_aviso(AVISO_2014)
        coluna.addWidget(self.aviso_norma)

        # --- esquerda: pesquisa e tipos de elemento ---------------------------------------
        lateral = QWidget()
        coluna_lateral = QVBoxLayout(lateral)
        coluna_lateral.setContentsMargins(0, 0, 0, 0)
        self.pesquisa = QLineEdit()
        self.pesquisa.setObjectName("pesquisaCriterios")
        self.pesquisa.setPlaceholderText("Código ou nome (ex.: CR5)")
        self.pesquisa.setToolTip("Pesquisar critério por código (CR5) ou parte do nome (flecha)")
        self.pesquisa.setClearButtonEnabled(True)
        self.pesquisa.addAction(icone("pesquisar"), QLineEdit.ActionPosition.LeadingPosition)
        coluna_lateral.addWidget(self.pesquisa)
        rotulo_tipos = QLabel("Tipo de elemento")
        rotulo_tipos.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna_lateral.addWidget(rotulo_tipos)
        self.tipos = QListWidget()
        self.tipos.setObjectName("tiposCriterio")
        self.tipos.setSpacing(2)
        for t in cr.TIPOS_ELEMENTO_CRITERIO:
            item = QListWidgetItem(icone(ICONE_TIPO_CRITERIO[t]), t)
            item.setData(Qt.ItemDataRole.UserRole, t)
            self.tipos.addItem(item)
        coluna_lateral.addWidget(self.tipos, 1)

        # --- direita: seção do tipo ------------------------------------------------------
        secao = QWidget()
        coluna_secao = QVBoxLayout(secao)
        coluna_secao.setContentsMargins(0, 0, 0, 0)
        self.titulo_secao = QLabel()
        self.titulo_secao.setObjectName("tituloSecaoCriterios")
        fonte = self.titulo_secao.font()
        fonte.setBold(True)
        fonte.setPointSizeF(fonte.pointSizeF() * 1.15)
        self.titulo_secao.setFont(fonte)
        coluna_secao.addWidget(self.titulo_secao)
        self.paginas_secao = QStackedWidget()
        self.lista = QTableWidget(0, len(COLUNAS_LISTA))
        self.lista.setObjectName("listaCriterios")
        self.lista.setHorizontalHeaderLabels(COLUNAS_LISTA)
        self.lista.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.lista.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.lista.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.lista.verticalHeader().hide()
        # textos longos (nome e origem) quebram linha em vez de sair cortados com "..."
        self.lista.setWordWrap(True)
        self.lista.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.lista.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.lista.horizontalHeader().setSectionResizeMode(len(COLUNAS_LISTA) - 1, QHeaderView.ResizeMode.Stretch)
        self.paginas_secao.addWidget(self.lista)
        self.vazio = QWidget()
        self.vazio.setObjectName("secaoVazia")
        linha_vazio = QHBoxLayout(self.vazio)
        simbolo = QLabel()
        simbolo.setPixmap(icone("info").pixmap(16, 16))
        linha_vazio.addWidget(simbolo, 0, Qt.AlignmentFlag.AlignTop)
        self.texto_vazio = QLabel()
        self.texto_vazio.setObjectName("textoSecaoVazia")
        self.texto_vazio.setWordWrap(True)
        linha_vazio.addWidget(self.texto_vazio, 1, Qt.AlignmentFlag.AlignTop)
        self.paginas_secao.addWidget(self.vazio)
        coluna_secao.addWidget(self.paginas_secao, 1)

        divisor = QSplitter(Qt.Orientation.Horizontal)
        divisor.setObjectName("divisorCriterios")
        divisor.setChildrenCollapsible(False)
        divisor.addWidget(lateral)
        divisor.addWidget(secao)
        divisor.setStretchFactor(1, 1)
        divisor.setSizes([210, 1000])
        coluna.addWidget(divisor, 3)

        self.grupo_sobrescritas = QGroupBox()
        caixa = QVBoxLayout(self.grupo_sobrescritas)
        self.pilha = QStackedWidget()
        self.sem_selecao = QLabel("Nenhum critério selecionado: escolha um critério na tabela acima.")
        self.sem_selecao.setObjectName("semCriterioSelecionado")
        self.sem_selecao.setStyleSheet(f"color:{CORES.texto_secundario};")
        self.sem_selecao.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.pilha.addWidget(self.sem_selecao)
        self.tabelas: dict[str, TabelaEditavel] = {}
        originais: dict[str, list[Criterio]] = {}
        for c in projeto.criterios:
            originais.setdefault(c.chave, []).append(c)
        self._originais = {c.id: c for c in projeto.criterios}
        for d in cr.CATALOGO:
            escopos = tuple(e for e in d.escopos if e in ESCOPOS_NA_TELA)
            colunas = [Coluna("escopo", "Escopo", opcoes=escopos),
                       Coluna("alvo", "Edifício ou pavimento", opcoes=opcoes_alvo),
                       Coluna("valor", f"Valor ({_num(d.minimo)} a {_num(d.maximo)})", grandeza=d.grandeza,
                              casas=3, minimo=d.minimo, maximo=d.maximo, obrigatorio=True),
                       Coluna("quem", "Alterado por / em", editavel=False)]
            tabela = TabelaEditavel(colunas, [self._linha(c) for c in originais.get(d.chave, [])])
            tabela.setObjectName(f"sobrescritas_{d.chave}")
            tabela.dadosAlterados.connect(self._atualizar)
            self.tabelas[d.chave] = tabela
            self.pilha.addWidget(tabela)
        caixa.addWidget(self.pilha)
        botoes = QHBoxLayout()
        self.botao_adicionar = QPushButton("Adicionar sobrescrita")
        self.botao_remover = QPushButton("Remover sobrescrita")
        botoes.addWidget(self.botao_adicionar)
        botoes.addWidget(self.botao_remover)
        botoes.addStretch(1)
        caixa.addLayout(botoes)
        nota = QLabel("Precedência: padrão → escritório → edifício → pavimento → elemento (o mais específico "
                      "vence). Sobrescrita por elemento chega quando houver elementos no modelo.")
        nota.setWordWrap(True)
        nota.setStyleSheet(f"color:{CORES.texto_secundario};")
        caixa.addWidget(nota)
        coluna.addWidget(self.grupo_sobrescritas, 2)

        self.invalidados = QLabel()
        self.invalidados.setObjectName("invalidados")
        self.invalidados.setWordWrap(True)
        coluna.addWidget(self.invalidados)
        self.pendencias = QLabel()
        self.pendencias.setWordWrap(True)
        self.pendencias.setStyleSheet(f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.pendencias)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)

        self.lista.currentCellChanged.connect(lambda r, *_: self._mostrar_sobrescritas(r))
        self.tipos.currentRowChanged.connect(self._ao_trocar_tipo)
        self.pesquisa.textChanged.connect(lambda *_: self._ao_pesquisar())
        self.norma.activated.connect(lambda *_: self._atualizar())
        self.botao_adicionar.clicked.connect(self.adicionar)
        self.botao_remover.clicked.connect(self.remover)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        if codigo is not None:
            self.selecionar_criterio(codigo)
        else:
            self.mostrar_tipo(tipo or cr.TIPOS_ELEMENTO_CRITERIO[0])
        self._atualizar()

    # --- navegação por tipo de elemento --------------------------------------------------
    def tipo_atual(self) -> str:
        return self._tipo

    def mostrar_tipo(self, tipo: str) -> None:
        """Mostra a seção do tipo de elemento `tipo` e seleciona o primeiro critério dela."""
        if tipo not in cr.TIPOS_ELEMENTO_CRITERIO:
            raise ValueError(f"tipo de elemento desconhecido: {tipo!r}")
        linha = cr.TIPOS_ELEMENTO_CRITERIO.index(tipo)
        if self.tipos.currentRow() != linha:
            self.tipos.setCurrentRow(linha)   # chama _ao_trocar_tipo
        else:
            self._ao_trocar_tipo(linha)

    def selecionar_criterio(self, codigo_ou_chave: str) -> None:
        """Abre a seção do tipo do critério (código "CR5" ou chave) e o seleciona."""
        d = cr.POR_CODIGO.get(codigo_ou_chave) or cr.POR_CHAVE[codigo_ou_chave]
        if not corresponde(d, self.pesquisa.text()):
            self.pesquisa.clear()
        self.mostrar_tipo(d.tipo_elemento)
        self.lista.selectRow(self.linhas_visiveis.index(d))

    def _ao_trocar_tipo(self, linha: int) -> None:
        if not 0 <= linha < len(cr.TIPOS_ELEMENTO_CRITERIO):
            return
        self._tipo = cr.TIPOS_ELEMENTO_CRITERIO[linha]
        self._montar_secao()

    def _ao_pesquisar(self) -> None:
        texto = self.pesquisa.text()
        if texto.strip() and not any(corresponde(d, texto) for d in cr.criterios_por_tipo(self._tipo)):
            # o tipo atual não tem resultado: vai para o primeiro tipo que tem
            for t in cr.TIPOS_ELEMENTO_CRITERIO:
                if any(corresponde(d, texto) for d in cr.criterios_por_tipo(t)):
                    self.mostrar_tipo(t)
                    break
        self._montar_secao()
        self._atualizar_tipos()

    def _montar_secao(self) -> None:
        """Refaz as linhas da tabela para o tipo atual e a pesquisa; seleciona a primeira linha."""
        texto = self.pesquisa.text()
        do_tipo = cr.criterios_por_tipo(self._tipo)
        self.linhas_visiveis = [d for d in do_tipo if corresponde(d, texto)]
        self.lista.clearSelection()
        self.lista.setRowCount(len(self.linhas_visiveis))
        n = len(do_tipo)
        if not do_tipo:
            titulo = f"{self._tipo} — {NENHUM_CRITERIO}"
            self.texto_vazio.setText(f"{self._tipo}: {NENHUM_CRITERIO}. Os critérios deste tipo de elemento "
                                     "entram no catálogo junto com o seu dimensionamento.")
        elif not self.linhas_visiveis:
            titulo = f"{self._tipo} — {_plural(n, 'critério', 'critérios')}"
            self.texto_vazio.setText(f"Nada encontrado para “{texto.strip()}” em {self._tipo}.")
        elif len(self.linhas_visiveis) < n:
            titulo = f"{self._tipo} — {len(self.linhas_visiveis)} de {_plural(n, 'critério', 'critérios')}"
        else:
            titulo = f"{self._tipo} — {_plural(n, 'critério', 'critérios')}"
        self.titulo_secao.setText(titulo)
        self.paginas_secao.setCurrentWidget(self.lista if self.linhas_visiveis else self.vazio)
        self._preencher_lista(self.criterios(), self.norma.currentText())
        if self.linhas_visiveis:
            self.lista.selectRow(0)
            self._mostrar_sobrescritas(0)
        else:
            self._mostrar_sobrescritas(-1)

    def _atualizar_tipos(self, criterios: list[Criterio] | None = None) -> None:
        """Texto de cada tipo na lista lateral: quantos critérios, sobrescritas e resultado da pesquisa."""
        criterios = self.criterios() if criterios is None else criterios
        texto = self.pesquisa.text().strip()
        for r, t in enumerate(cr.TIPOS_ELEMENTO_CRITERIO):
            defs = cr.criterios_por_tipo(t)
            if not defs:
                detalhe = NENHUM_CRITERIO
            elif texto:
                achados = sum(1 for d in defs if corresponde(d, texto))
                detalhe = f"{achados} de {len(defs)} encontrados" if achados else "nada encontrado"
            else:
                chaves = {d.chave for d in defs}
                n_sob = sum(1 for c in criterios if c.chave in chaves)
                detalhe = _plural(len(defs), "critério", "critérios")
                if n_sob:
                    detalhe += " · " + _plural(n_sob, "sobrescrita", "sobrescritas")
            invalido = any(not self.tabelas[d.chave].valido() for d in defs)
            if invalido:   # o erro de uma seção escondida aparece na lista (texto e ícone)
                detalhe += " · campo inválido"
            item = self.tipos.item(r)
            item.setIcon(icone("erro" if invalido else ICONE_TIPO_CRITERIO[t]))
            item.setText(f"{t}\n{detalhe}")
            item.setToolTip(f"{t}: {detalhe}")

    # --- conversão ---------------------------------------------------------------------
    def _linha(self, c: Criterio) -> dict:
        alvo = "—" if c.escopo == "escritório" else self.alvos.get(c.escopo, {}).get(c.alvo, c.alvo)
        quem = " em ".join(x for x in (c.autor, c.data) if x)
        return {"escopo": c.escopo, "alvo": alvo, "valor": float(c.valor), "quem": quem, "id": c.id}

    def _id_do_alvo(self, escopo: str, nome: str) -> str:
        if escopo == "escritório":
            return ""
        for ident, texto in self.alvos.get(escopo, {}).items():
            if texto == nome:
                return ident
        return nome if nome != "—" else ""

    def criterios(self) -> list[Criterio]:
        resultado = []
        for d in cr.CATALOGO:
            for linha in self.tabelas[d.chave].modelo.linhas:
                escopo = str(linha.get("escopo") or "escritório")
                valor = linha.get("valor")
                c = Criterio(d.chave, valor if isinstance(valor, float) else float("nan"), escopo,
                             self._id_do_alvo(escopo, str(linha.get("alvo") or "—")))
                original = self._originais.get(linha.get("id"))
                if original is not None:
                    c.id = original.id
                    mudou = (original.valor, original.escopo, original.alvo) != (c.valor, c.escopo, c.alvo)
                    c.autor, c.data = (self.autor, self.hoje) if mudou else (original.autor, original.data)
                else:
                    c.autor, c.data = self.autor, self.hoje
                resultado.append(c)
        return resultado

    def chaves_alteradas(self) -> set[str]:
        def assinatura(lista):
            return sorted((c.chave, c.escopo, c.alvo, c.valor) for c in lista)
        novos = self.criterios()
        chaves = {c.chave for c in novos} | {c.chave for c in self.projeto.criterios}
        alteradas = {k for k in chaves
                     if assinatura([c for c in novos if c.chave == k])
                     != assinatura([c for c in self.projeto.criterios if c.chave == k])}
        if self.norma.currentText() != self.projeto.norma:
            alteradas |= {d.chave for d in cr.CATALOGO}   # a origem dos padrões muda com a norma
        return alteradas

    # --- ações -------------------------------------------------------------------------
    def chave_atual(self) -> str | None:
        """Chave do critério selecionado na seção atual; None se a seção não tem critério."""
        r = self.lista.currentRow()
        if 0 <= r < len(self.linhas_visiveis):
            return self.linhas_visiveis[r].chave
        return None

    def adicionar(self) -> None:
        chave = self.chave_atual()
        if chave is None:
            return
        d = cr.POR_CHAVE[chave]
        tabela = self.tabelas[d.chave]
        tabela.modelo.adicionar_linha({"escopo": "escritório", "alvo": "—", "valor": d.padrao, "quem": "", "id": ""})
        tabela.selectRow(tabela.modelo.rowCount() - 1)

    def remover(self) -> None:
        chave = self.chave_atual()
        if chave is None:
            return
        tabela = self.tabelas[chave]
        linha = tabela.currentIndex().row()
        if linha >= 0:
            tabela.modelo.remover_linha(linha)

    # --- estado ------------------------------------------------------------------------
    def _mostrar_sobrescritas(self, linha: int) -> None:
        tem = 0 <= linha < len(self.linhas_visiveis)
        self.botao_adicionar.setEnabled(tem)
        self.botao_remover.setEnabled(tem)
        if not tem:
            self.pilha.setCurrentWidget(self.sem_selecao)
            self.grupo_sobrescritas.setTitle("Sobrescritas")
            return
        d = self.linhas_visiveis[linha]
        self.pilha.setCurrentWidget(self.tabelas[d.chave])
        self.grupo_sobrescritas.setTitle(f"Sobrescritas de {d.codigo} {d.rotulo} — muda: {', '.join(d.afeta)}")

    def _preencher_lista(self, criterios: list[Criterio], norma: str) -> None:
        perfil = self.projeto.perfil_unidades
        for r, d in enumerate(self.linhas_visiveis):
            efetivo = cr.valor_efetivo(d.chave, criterios, norma, nomes=self.nomes)
            n = sum(1 for c in criterios if c.chave == d.chave)
            locais = sum(1 for c in criterios if c.chave == d.chave and c.escopo != "escritório")
            # o aviso de valores locais vai na coluna Sobrescritas (curta, ajustada ao conteúdo),
            # e não no fim da origem, onde era cortado
            sobrescritas = (f"{n} (há valores por edifício/pavimento)" if locais else str(n)) if n else "—"
            textos = (d.codigo, d.rotulo, _apresentar(efetivo.valor, d.grandeza, perfil),
                      _apresentar(d.padrao, d.grandeza, perfil),
                      f"{_apresentar(d.minimo, d.grandeza, perfil)} a {_apresentar(d.maximo, d.grandeza, perfil)}",
                      unidade(d.grandeza, perfil), d.item, sobrescritas, efetivo.origem)
            for k, texto in enumerate(textos):
                item = QTableWidgetItem(texto)
                item.setToolTip(texto)
                item.setData(Qt.ItemDataRole.UserRole, d.chave)
                if k in (COL_EFETIVO, COL_PADRAO, COL_SOBRESCRITAS):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if k == COL_EFETIVO and efetivo.escopo != "padrão":
                    fonte = item.font()
                    fonte.setBold(True)
                    item.setFont(fonte)
                self.lista.setItem(r, k, item)
        self.lista.resizeColumnsToContents()
        coluna_nome = COLUNAS_LISTA.index("Critério")
        if self.lista.columnWidth(coluna_nome) > LARGURA_MAX_CRITERIO:
            self.lista.setColumnWidth(coluna_nome, LARGURA_MAX_CRITERIO)
        self.lista.horizontalHeader().setSectionResizeMode(len(COLUNAS_LISTA) - 1, QHeaderView.ResizeMode.Stretch)

    def _atualizar(self) -> None:
        criterios, norma = self.criterios(), self.norma.currentText()
        self.aviso_norma.setVisible(norma.startswith("NBR 6118:2014"))
        self._preencher_lista(criterios, norma)
        self._atualizar_tipos(criterios)
        teste = Projeto(edificios=self.projeto.edificios, criterios=criterios)
        erros = [p.mensagem for p in validar(teste) if p.severidade == ERRO and p.caminho.startswith("criterios")]
        alteradas = self.chaves_alteradas()
        tabelas_validas = all(t.valido() for t in self.tabelas.values())
        self.barra.botao_aplicar.setEnabled(bool(alteradas) and tabelas_validas and not erros)
        if not tabelas_validas:
            self.barra.motivo.setText("Há campo inválido")
        elif erros:
            self.barra.motivo.setText("Há pendências")
        else:
            self.barra.motivo.setText("" if alteradas else "Nada alterado")
        afetados = cr.afetados(alteradas)
        self.invalidados.setText(("Ao aplicar, serão invalidados: " + "; ".join(afetados) + ".") if afetados
                                 else "Nenhum resultado será invalidado.")
        self.pendencias.setText(("Pendências: " + " • ".join(erros)) if erros else "Sem pendências nos critérios.")
