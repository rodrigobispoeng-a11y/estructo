"""Linhas de tirantes da cortina (P.6h8, D-686): tabela com uma linha por nível de tirantes.

Abre pelo botão "Tirantes…" do grupo "Tirantes" do painel da cortina. Cada linha é um nível de tirantes ao longo da
cortina (a tabela da aba Fases do MuroCalc, item 8.47): profundidade abaixo do topo do terreno contido, inclinação,
espaçamento, trechos livre e ancorado, bulbo, aço e pré-carga. As fases da escavação saem sozinhas no cálculo
(critério da folga). A janela só monta a lista: quem aplica é o painel, pelo comando de domínio `alterar` (uma ação só
no Ctrl+Z). Nenhum cálculo aqui.
"""
from __future__ import annotations

import copy
from dataclasses import replace

from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QListWidget, QPushButton, QTableWidget, QVBoxLayout, QWidget,
)

from estructo.modelo import cortinas as ct
from estructo_ui.entrada import BarraAplicarCancelar, CampoNumerico
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

# (campo, título, grandeza, casas, obrigatório)
NUMERICOS = (("z", "z (do topo)", "comprimento", 2, True), ("alpha", "α", "angulo", 1, True),
             ("s_t", "Espaçamento", "comprimento", 2, True), ("L_l", "Livre", "comprimento", 2, True),
             ("L_b", "Bulbo", "comprimento", 2, True), ("D_b", "Ø do bulbo", "comprimento", 2, False),
             ("q_s", "q_s", "pressao", 1, False), ("A_s", "A do aço", "area_secao", 2, True),
             ("E_s", "E do aço", "resistencia", 0, True), ("f_yk", "f_yk", "resistencia", 0, True),
             ("P0", "P0", "forca", 1, True))
ESCOLHAS = (("carater", "Caráter", ct.CARATERES_TIRANTE), ("fixacao", "Fixação", ct.FIXACOES_TIRANTE))
COLUNAS = tuple(t for _c, t, *_ in NUMERICOS) + tuple(t for _c, t, _o in ESCOLHAS)
NOTA = ("Uma linha por nível de tirantes; P0 é a pré-carga de cada tirante. z é a profundidade do eixo abaixo do topo do terreno contido; α a inclinação "
        "abaixo da horizontal. Sem Ø do bulbo ou q_s, o arrancamento fica não verificado. Até dois anos, provisório "
        "(NBR 5629:2018, B.2.3). As fases da escavação saem no cálculo: escava até a folga abaixo de cada linha "
        "(critério), instala e desce (NBR 11682:2009, 8.3 g). Linha nova: os padrões do MuroCalc, a conferir.")


class JanelaTirantesCortina(QDialog):
    """`linhas()` devolve a lista editada (nova; a cortina não muda aqui)."""

    def __init__(self, cortina: ct.CortinaEstacas, pai: QWidget | None = None, edificio=None, projeto=None) -> None:
        super().__init__(pai)
        self.edificio, self.projeto = edificio, projeto
        self.setObjectName("janelaTirantesCortina")
        self.setWindowTitle(f"Linhas de tirantes — {cortina.nome}")
        self.resize(1600, 560)
        self.cortina = cortina
        self._inicial = copy.deepcopy(list(cortina.linhas_tirante))
        self.campos: list[dict[str, QWidget]] = []
        coluna = QVBoxLayout(self)
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setObjectName("tabelaTirantesCortina")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.verticalHeader().setDefaultSectionSize(34)
        self.tabela.horizontalHeader().setMinimumSectionSize(118)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        coluna.addWidget(self.tabela, 1)
        botoes = QHBoxLayout()
        self.botao_adicionar = QPushButton("Adicionar linha")
        self.botao_adicionar.setObjectName("adicionarLinhaTirante")
        self.botao_remover = QPushButton("Remover linha")
        self.botao_remover.setObjectName("removerLinhaTirante")
        self.botao_adicionar.clicked.connect(lambda *_: self.adicionar())
        self.botao_remover.clicked.connect(lambda *_: self.remover())
        botoes.addWidget(self.botao_adicionar)
        botoes.addWidget(self.botao_remover)
        botoes.addStretch(1)
        coluna.addLayout(botoes)
        # prévia das fases que o cálculo vai gerar (decisão do Eng. Rodrigo de 28/11/2026), só leitura
        self.titulo_fases = QLabel("Fases que o cálculo vai gerar")
        self.titulo_fases.setStyleSheet("font-weight: 600;")
        coluna.addWidget(self.titulo_fases)
        self.fases = QListWidget()
        self.fases.setObjectName("fasesTirantesCortina")
        self.fases.setMaximumHeight(150)
        coluna.addWidget(self.fases)
        nota = QLabel(NOTA)
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        self.erros = QLabel()
        self.erros.setObjectName("errosTirantesCortina")
        pintar(self.erros, lambda: f"color:{CORES.vermelho};")
        self.erros.setWordWrap(True)
        coluna.addWidget(self.erros)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        for l in self._inicial:
            self._nova_linha(l)
        self._atualizar()

    # --- API ---------------------------------------------------------------------------
    def adicionar(self) -> None:
        """Linha nova com os padrões do app, 2,50 m abaixo da última (ou a 2,00 m do topo), dentro da escavação."""
        z = 2.0
        if self.campos and self.campos[-1]["z"].valido() and self.campos[-1]["z"].valor() is not None:
            z = self.campos[-1]["z"].valor() + 2.5
        H = float(self.cortina.altura_escavacao)
        self._nova_linha(ct.LinhaTirante(z=round(min(z, H), 2)))
        self._atualizar()

    def remover(self, linha: int | None = None) -> None:
        if linha is None:
            linha = self.tabela.currentRow() if self.tabela.currentRow() >= 0 else len(self.campos) - 1
        if 0 <= linha < len(self.campos):
            self.tabela.removeRow(linha)
            del self.campos[linha]
            self._atualizar()

    def linhas(self) -> list[ct.LinhaTirante]:
        return [ct.LinhaTirante(**{c: f[c].valor() for c, *_ in NUMERICOS},
                                **{c: f[c].currentText() for c, _t, _o in ESCOLHAS}) for f in self.campos]

    def alterado(self) -> bool:
        return self.linhas() != self._inicial

    # --- interno -----------------------------------------------------------------------
    def _previa_das_fases(self, com_erro) -> None:
        from estructo.fundacoes.cortinas import dimensionamento as dc
        self.fases.clear()
        if com_erro:
            self.fases.addItem("Corrija os campos para ver as fases.")
            return
        try:
            fases = dc.fases_previstas(self.edificio, self.cortina, self.projeto, self.linhas())
        except (ValueError, KeyError) as erro:
            self.fases.addItem(f"Sem prévia: {erro}")
            return
        self.fases.addItems(fases or ["Sem linhas: cortina em balanço (uma fase só)."])

    def _nova_linha(self, l: ct.LinhaTirante) -> None:
        i = self.tabela.rowCount()
        self.tabela.insertRow(i)
        campos: dict[str, QWidget] = {}
        for col, (chave, _t, grandeza, casas, obrigatorio) in enumerate(NUMERICOS):
            w = CampoNumerico(grandeza, getattr(l, chave), minimo=0.0, casas=casas, obrigatorio=obrigatorio)
            if not obrigatorio:
                w.editor.setPlaceholderText("—")
            w.valorAlterado.connect(lambda *_: self._atualizar())
            w.validadeAlterada.connect(lambda *_: self._atualizar())
            w.setObjectName(f"{chave}_{i}")
            self.tabela.setCellWidget(i, col, w)
            campos[chave] = w
        for k, (chave, _t, opcoes) in enumerate(ESCOLHAS):
            w = QComboBox()
            w.addItems(list(opcoes))
            w.setCurrentText(getattr(l, chave))
            w.currentTextChanged.connect(lambda *_: self._atualizar())
            w.setObjectName(f"{chave}_{i}")
            self.tabela.setCellWidget(i, len(NUMERICOS) + k, w)
            campos[chave] = w
        self.campos.append(campos)

    def _atualizar(self) -> None:
        invalidos = [c for f in self.campos for c, *_ in NUMERICOS if not f[c].valido()]
        erros = []
        if not invalidos:
            erros = [p.mensagem for p in ct.validar_linhas_tirante(replace(self.cortina, linhas_tirante=self.linhas()),
                                                                   "cortina")]
        self.erros.setText("\n".join(erros))
        self._previa_das_fases(invalidos or erros)
        alterado = self.alterado()
        self.barra.botao_aplicar.setEnabled(alterado and not erros and not invalidos)
        self.barra.motivo.setText(f"Corrija {len(erros) + len(invalidos)} campo(s)" if erros or invalidos
                                  else ("" if alterado else "Nada alterado"))
        self.botao_remover.setEnabled(bool(self.campos))
