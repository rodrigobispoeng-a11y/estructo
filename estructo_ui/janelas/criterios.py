"""Critérios do projeto (PLANEJAMENTO 7.2), item C.7.

Lista do catálogo com valor efetivo, padrão, faixa, item da norma e de onde vem o valor; abaixo,
as sobrescritas do critério selecionado por escopo (escritório, edifício, pavimento). Ao aplicar,
a janela diz quais resultados e etapas serão invalidados. A norma do projeto também se escolhe aqui.

D.2B.4 (ADR-0003, ACESSO-FERRAMENTAS 3.8): é a Central de critérios. O ⚙ de cada grupo do ribbon a
abre filtrada nos critérios daquele grupo; o filtro "Alterados do padrão" mostra só os critérios
com sobrescrita. Filtrar só esconde linhas: nada fora do filtro é perdido.
"""
from __future__ import annotations

import copy
import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QUndoCommand
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QPushButton,
    QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from estructo import criterios as cr
from estructo.modelo import ERRO, PERFIS_NORMA, Criterio, Projeto, validar
from estructo.unidades import formatar_numero
from estructo_ui.entrada import BarraAplicarCancelar, Coluna, TabelaEditavel
from estructo_ui.janela_principal_util import faixa_aviso
from estructo_ui.ribbon import etapa as etapa_do_fluxo
from estructo_ui.tema import CORES

ESCOPOS_NA_TELA = ("escritório", "edifício", "pavimento")   # elementos ainda não existem no modelo
COLUNAS_LISTA = ("Critério", "Valor efetivo", "Padrão", "Faixa", "Item (NBR 6118)", "Sobrescritas", "De onde vem")
TODOS, ALTERADOS, ASSUNTO = "todos", "alterados", "assunto"
AVISO_2014 = ("Perfil NBR 6118:2014 só para validar contra o TQS (V22/V23/V25 usam 2014). "
              "Projeto novo usa a NBR 6118:2023 + Emenda 2026.")


def _num(v: float) -> str:
    return formatar_numero(v, 3 if v < 10 else 0)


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
    def __init__(self, projeto: Projeto, pai: QWidget | None = None, *, assunto: str = "",
                 chaves: tuple[str, ...] = (), so_alterados: bool = False) -> None:
        super().__init__(pai)
        self.setObjectName("janelaCriterios")
        self.setWindowTitle("Central de critérios" + (f" — {assunto}" if assunto else ""))
        self._chaves_assunto = tuple(k for k in chaves if k in cr.POR_CHAVE)
        self.resize(1040, 680)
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

        coluna = QVBoxLayout(self)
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
        coluna.addLayout(topo)
        self.aviso_norma = faixa_aviso(AVISO_2014)
        coluna.addWidget(self.aviso_norma)

        self.lista = QTableWidget(len(cr.CATALOGO), len(COLUNAS_LISTA))
        self.lista.setObjectName("listaCriterios")
        self.lista.setHorizontalHeaderLabels(COLUNAS_LISTA)
        self.lista.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.lista.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.lista.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.lista.verticalHeader().hide()
        self.lista.horizontalHeader().setSectionResizeMode(len(COLUNAS_LISTA) - 1, QHeaderView.ResizeMode.Stretch)
        coluna.addWidget(self.lista, 3)

        self.grupo_sobrescritas = QGroupBox()
        caixa = QVBoxLayout(self.grupo_sobrescritas)
        self.pilha = QStackedWidget()
        self.tabelas: dict[str, TabelaEditavel] = {}
        # Sobrescritas que esta tela não mostra (chave fora do catálogo, escopo elemento) ficam
        # intactas e voltam no resultado (revisão C.6–C.8).
        self._ocultos = [copy.deepcopy(c) for c in projeto.criterios
                         if c.chave not in cr.POR_CHAVE or c.escopo not in ESCOPOS_NA_TELA]
        originais: dict[str, list[Criterio]] = {}
        for c in projeto.criterios:
            if c.chave in cr.POR_CHAVE and c.escopo in ESCOPOS_NA_TELA:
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
        if self._ocultos:
            nota.setText(nota.text() + f" {len(self._ocultos)} sobrescrita(s) fora desta tela (elemento ou "
                         "critério desconhecido) ficam como estão.")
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
        self.norma.activated.connect(lambda *_: self._atualizar())
        self.filtro.currentIndexChanged.connect(lambda *_: self._aplicar_filtro())
        self.botao_adicionar.clicked.connect(self.adicionar)
        self.botao_remover.clicked.connect(self.remover)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self.lista.selectRow(0)
        self._mostrar_sobrescritas(0)
        self._atualizar()
        self._aplicar_filtro()

    # --- conversão ---------------------------------------------------------------------
    def _linha(self, c: Criterio) -> dict:
        alvo = "—" if c.escopo == "escritório" else self.alvos.get(c.escopo, {}).get(c.alvo, c.alvo)
        quem = " em ".join(x for x in (c.autor, c.data) if x)
        return {"escopo": c.escopo, "alvo": alvo, "valor": float(c.valor), "quem": quem, "id": c.id}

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
            for linha in self.tabelas[d.chave].modelo.linhas:
                escopo = str(linha.get("escopo") or "escritório")
                valor = linha.get("valor")
                original = self._originais.get(linha.get("id"))
                c = Criterio(d.chave, valor if isinstance(valor, float) else float("nan"), escopo,
                             self._id_do_alvo(escopo, str(linha.get("alvo") or "—"), original))
                if original is not None:
                    c.id = original.id
                    mudou = (original.valor, original.escopo, original.alvo) != (c.valor, c.escopo, c.alvo)
                    c.autor, c.data = (self.autor, self.hoje) if mudou else (original.autor, original.data)
                else:
                    c.autor, c.data = self.autor, self.hoje
                resultado.append(c)
        return resultado + copy.deepcopy(self._ocultos)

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
    def visiveis(self) -> list[str]:
        return [d.chave for r, d in enumerate(cr.CATALOGO) if not self.lista.isRowHidden(r)]

    def _aplicar_filtro(self) -> None:
        modo = self.filtro.currentData()
        criterios = self.criterios()
        for r, d in enumerate(cr.CATALOGO):
            if modo == ASSUNTO:
                mostrar = d.chave in self._chaves_assunto
            elif modo == ALTERADOS:
                mostrar = any(c.chave == d.chave for c in criterios)
            else:
                mostrar = True
            self.lista.setRowHidden(r, not mostrar)
        visiveis = [r for r in range(len(cr.CATALOGO)) if not self.lista.isRowHidden(r)]
        self.grupo_sobrescritas.setEnabled(bool(visiveis))
        if visiveis:
            atual = self.lista.currentRow()
            if self.lista.isRowHidden(atual) or atual not in visiveis:
                atual = visiveis[0]
                self.lista.selectRow(atual)
            self._mostrar_sobrescritas(atual)
        else:
            self.grupo_sobrescritas.setTitle("Nenhum critério alterado do padrão neste projeto")

    def chave_atual(self) -> str:
        r = self.lista.currentRow()
        return cr.CATALOGO[r if 0 <= r < len(cr.CATALOGO) else 0].chave

    def adicionar(self) -> None:
        d = cr.POR_CHAVE[self.chave_atual()]
        tabela = self.tabelas[d.chave]
        tabela.modelo.adicionar_linha({"escopo": "escritório", "alvo": "—", "valor": d.padrao, "quem": "", "id": ""})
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
        self.grupo_sobrescritas.setTitle(f"Sobrescritas de {d.rotulo} — muda: {', '.join(d.afeta)} "
                                         f"(etapas: {etapas})")

    def _preencher_lista(self, criterios: list[Criterio], norma: str) -> None:
        for r, d in enumerate(cr.CATALOGO):
            efetivo = cr.valor_efetivo(d.chave, criterios, norma, nomes=self.nomes)
            n = sum(1 for c in criterios if c.chave == d.chave)
            textos = (d.rotulo, _num(efetivo.valor), _num(d.padrao), f"{_num(d.minimo)} a {_num(d.maximo)}",
                      d.item, str(n) if n else "—",
                      efetivo.origem + (" (há valores por edifício/pavimento)" if
                                        any(c.chave == d.chave and c.escopo != "escritório" for c in criterios) else ""))
            for k, texto in enumerate(textos):
                item = QTableWidgetItem(texto)
                item.setToolTip(texto)
                if k in (1, 2, 5):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if k == 1 and efetivo.escopo != "padrão":
                    fonte = item.font()
                    fonte.setBold(True)
                    item.setFont(fonte)
                self.lista.setItem(r, k, item)
        self.lista.resizeColumnsToContents()
        self.lista.horizontalHeader().setSectionResizeMode(len(COLUNAS_LISTA) - 1, QHeaderView.ResizeMode.Stretch)

    def _atualizar(self) -> None:
        criterios, norma = self.criterios(), self.norma.currentText()
        self.aviso_norma.setVisible(norma.startswith("NBR 6118:2014"))
        self._preencher_lista(criterios, norma)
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
        etapas = ", ".join(etapa_do_fluxo(n).nome for n in cr.etapas_invalidadas(alteradas))
        self.invalidados.setText((f"Ao aplicar, serão invalidados: {'; '.join(afetados)} (etapas: {etapas}).")
                                 if afetados else "Nenhum resultado será invalidado.")
        self.pendencias.setText(("Pendências: " + " • ".join(erros)) if erros else "Sem pendências nos critérios.")
        if hasattr(self, "filtro") and self.filtro.currentData() == ALTERADOS:
            self._aplicar_filtro()   # sobrescrita nova ou removida entra ou sai do filtro
