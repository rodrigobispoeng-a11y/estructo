"""Janela «Pórtico não linear» (NLFG.2, VI.12; botão da aba Análise, grupo Estabilidade).

Mostra o resultado do `analitico.nlfg_edificio` (não linearidade física pela armadura detalhada e geométrica pelo
equilíbrio na posição deformada), arrumado pelo `analitico.nlfg_resumo`:
- combinações: rigidez média que sobra nos pilares e nas vigas (EI/EIc), maior deslocamento horizontal, maior
  aproveitamento e quantas barras não passam; a primeira linha é a envoltória;
- elementos da combinação escolhida: um por lance de pilar e por viga, os que não passam primeiro; dois cliques mostram o
  elemento na planta;
- trechos do elemento escolhido: posição, esforços finais, EI/EIc e aproveitamento.
Forças em tf na tela (kN interno), com a troca para kN. O cálculo roda fora da linha da interface, em processos de
trabalho, e pode ser cancelado. Não é modal.
"""
from __future__ import annotations

import math

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo.analitico import nlfg
from estructo.analitico import nlfg_resumo as nr
from estructo_ui.janelas.estabilidade_global import UNIDADES, _num
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

# grupos do Processamento global que a análise lê
GRUPOS = ("formas", "grelhas", "portico", "vigas", "pilares")
TODAS = "Todas (envoltória)"
COLUNAS_COMB = ("Combinação", "EI pilares", "EI vigas", "Desloc. (mm)", "Cota (m)", "Aprov.", "Trechos fora", "Situação")
COLUNAS_ELEM = ("Elemento", "Pavimento", "EI médio", "EI mínimo", "Aprov.", "Combinação", "Trechos fora", "Situação")
COLUNAS_TRECHO = ("De (m)", "A (m)", "Combinação", "N", "My", "Mz", "EIy/EIc", "EIz/EIc", "Aprov.")
FILTROS = (("Pilares e vigas", None), ("Só pilares", nlfg.PILAR), ("Só vigas", nlfg.VIGA))
DADO = Qt.ItemDataRole.UserRole


def _aprov(v: float | None) -> str:
    return "—" if v is None else "> 1 (N)" if math.isinf(v) else _num(v, 2)


def _cor(situacao: str) -> str | None:
    return {nr.NAO_PASSA: CORES.vermelho, nr.INSTAVEL: CORES.vermelho, nr.SEM_VERIFICACAO: CORES.ambar}.get(situacao)


class JanelaPorticoNaoLinear(QDialog):
    def __init__(self, resumo: nr.Resumo, edificio_nome: str = "", pai: QWidget | None = None, ir_para=None) -> None:
        """`ir_para(planta_id, elemento_id)`: mostra o elemento na planta (dois cliques)."""
        super().__init__(pai)
        self.setObjectName("janelaPorticoNaoLinear")
        self.setWindowTitle("Pórtico não linear" + (f" — {edificio_nome}" if edificio_nome else ""))
        self.setModal(False)
        self.resize(1380, 760)
        self.resumo_nlfg, self.ir_para = resumo, ir_para
        coluna = QVBoxLayout(self)
        self.texto = QLabel(self._texto_resumo())
        self.texto.setObjectName("resumoNlfg")
        self.texto.setWordWrap(True)
        self.texto.setTextFormat(Qt.TextFormat.RichText)
        coluna.addWidget(self.texto)

        linha = QHBoxLayout()
        linha.addWidget(QLabel("Unidades"))
        self.unidades = QComboBox()
        self.unidades.setObjectName("unidadesNlfg")
        self.unidades.addItems([u[0] for u in UNIDADES])
        linha.addWidget(self.unidades)
        linha.addSpacing(16)
        linha.addWidget(QLabel("Mostrar"))
        self.filtro = QComboBox()
        self.filtro.setObjectName("filtroNlfg")
        self.filtro.addItems([f[0] for f in FILTROS])
        linha.addWidget(self.filtro)
        self.so_fora = QCheckBox("Só os que não passam ou ficaram sem verificação")
        self.so_fora.setObjectName("soForaNlfg")
        linha.addWidget(self.so_fora)
        linha.addStretch(1)
        coluna.addLayout(linha)

        divisor = QSplitter(Qt.Orientation.Horizontal)
        self.combinacoes = self._tabela("combinacoesNlfg", COLUNAS_COMB, (0, len(COLUNAS_COMB) - 1))
        divisor.addWidget(self._bloco("Combinações de ELU", self.combinacoes))
        direita = QSplitter(Qt.Orientation.Vertical)
        self.titulo_elementos = self._titulo("")
        self.elementos = self._tabela("elementosNlfg", COLUNAS_ELEM, (0, 1, 5, len(COLUNAS_ELEM) - 1))
        direita.addWidget(self._bloco(self.titulo_elementos, self.elementos))
        self.titulo_trechos = self._titulo("")
        self.trechos = self._tabela("trechosNlfg", COLUNAS_TRECHO, (2,))
        self.trechos.header().setStretchLastSection(False)
        for c, dica in ((3, "Força normal, compressão positiva"),
                        (4, "Vigas: flexão vertical. Pilares: flexão em torno do eixo local y da seção"),
                        (5, "Vigas: flexão lateral. Pilares: flexão em torno do eixo local z da seção"),
                        (7, "Nas vigas a rigidez lateral é a do modelo")):
            self.trechos.headerItem().setToolTip(c, dica)
        direita.addWidget(self._bloco(self.titulo_trechos, self.trechos))
        direita.setSizes([420, 240])
        divisor.addWidget(direita)
        divisor.setSizes([660, 700])
        coluna.addWidget(divisor, 1)

        self.avisos = QLabel(("Avisos: " + " • ".join(resumo.avisos[:8])
                              + (f" • e outros {len(resumo.avisos) - 8}" if len(resumo.avisos) > 8 else ""))
                             if resumo.avisos else "")
        self.avisos.setObjectName("avisosNlfg")
        self.avisos.setWordWrap(True)
        self.avisos.setToolTip("\n".join(resumo.avisos))
        self.avisos.setVisible(bool(resumo.avisos))
        pintar(self.avisos, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.avisos)
        rodape = QHBoxLayout()
        rodape.addStretch(1)
        self.botao_fechar = QPushButton("Fechar")
        self.botao_fechar.clicked.connect(self.accept)
        rodape.addWidget(self.botao_fechar)
        coluna.addLayout(rodape)

        self._preencher_combinacoes()
        self.combinacoes.currentItemChanged.connect(self._preencher_elementos)
        self.filtro.currentIndexChanged.connect(self._preencher_elementos)
        self.so_fora.toggled.connect(self._preencher_elementos)
        self.elementos.currentItemChanged.connect(self._preencher_trechos)
        self.elementos.itemDoubleClicked.connect(self._mostrar_na_planta)
        self.unidades.currentIndexChanged.connect(self._preencher_trechos)
        self.combinacoes.setCurrentItem(self.combinacoes.topLevelItem(0))

    # --- montagem -------------------------------------------------------------------------------------------------
    @staticmethod
    def _titulo(texto: str) -> QLabel:
        r = QLabel(texto)
        r.setStyleSheet("font-weight:600;")
        return r

    def _bloco(self, titulo, tabela) -> QWidget:
        w = QWidget()
        c = QVBoxLayout(w)
        c.setContentsMargins(0, 0, 0, 0)
        c.addWidget(titulo if isinstance(titulo, QLabel) else self._titulo(titulo))
        c.addWidget(tabela, 1)
        return w

    @staticmethod
    def _tabela(nome: str, colunas, esquerda) -> QTreeWidget:
        t = QTreeWidget()
        t.setObjectName(nome)
        t.setHeaderLabels(colunas)
        for c in range(len(colunas)):
            if c not in esquerda:
                t.headerItem().setTextAlignment(c, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        t.setRootIsDecorated(False)
        t.setAlternatingRowColors(True)
        t.setUniformRowHeights(True)
        t.header().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        t.header().setStretchLastSection(True)
        return t

    @staticmethod
    def _linha(tabela: QTreeWidget, textos, dado=None, situacao: str = "", esquerda=(0,)) -> QTreeWidgetItem:
        item = QTreeWidgetItem(textos)
        item.setData(0, DADO, dado)
        for c in range(len(textos)):
            if c not in esquerda:
                item.setTextAlignment(c, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        cor = _cor(situacao)
        if cor:
            item.setForeground(len(textos) - 1, QBrush(QColor(cor)))
        tabela.addTopLevelItem(item)
        return item

    def _texto_resumo(self) -> str:
        r, n = self.resumo_nlfg, self.resumo_nlfg.contagem()
        instaveis = [c.nome for c in r.combinacoes if c.situacao == nr.INSTAVEL]
        if instaveis:
            cor, frase = CORES.vermelho, ("sem posição de equilíbrio em " + ", ".join(instaveis[:4])
                                          + (" e outras" if len(instaveis) > 4 else ""))
        elif n[nr.NAO_PASSA]:
            cor, frase = CORES.vermelho, (
                f"{n[nr.NAO_PASSA]} de {len(r.elementos)} elementos não " + ("passa" if n[nr.NAO_PASSA] == 1 else "passam")
                + (f"; {n[nr.SEM_VERIFICACAO]} sem verificação" if n[nr.SEM_VERIFICACAO] else ""))
        elif not r.ok:
            cor, frase = CORES.ambar, f"{n[nr.SEM_VERIFICACAO]} de {len(r.elementos)} elementos sem verificação"
        else:
            cor, frase = CORES.verde_ok, f"os {len(r.elementos)} elementos passam em todas as combinações"
        return (f"<b style='color:{cor}'>{frase[0].upper() + frase[1:]}</b>. Cada combinação de ELU é resolvida com a "
                "rigidez secante da armadura detalhada (relação N-M-1/r, 15.3.1) e o equilíbrio na posição deformada. "
                "EI é a fração da rigidez bruta do concreto que sobra; aproveitamento acima de 1,00 é ruptura da seção.")

    def _preencher_combinacoes(self) -> None:
        r = self.resumo_nlfg
        n = r.contagem()
        pior = max((e.aproveitamento for e in r.elementos if e.aproveitamento is not None), default=None)
        maior = max((c for c in r.combinacoes if c.deslocamento is not None), key=lambda c: c.deslocamento, default=None)
        situacao = (nr.INSTAVEL if any(c.situacao == nr.INSTAVEL for c in r.combinacoes) else
                    nr.NAO_PASSA if n[nr.NAO_PASSA] else nr.PASSA if r.ok else nr.SEM_VERIFICACAO)
        self._linha(self.combinacoes, (
            TODAS, "", "", _num(maior.deslocamento, 1) if maior else "—", _num(maior.cota, 2) if maior else "—",
            _aprov(pior), str(sum(e.rompidas for e in r.elementos)), situacao), None, situacao,
            (0, len(COLUNAS_COMB) - 1))
        for c in r.combinacoes:
            item = self._linha(self.combinacoes, (
                c.nome, _num(c.rigidez_pilares, 2), _num(c.rigidez_vigas, 2), _num(c.deslocamento, 1), _num(c.cota, 2),
                _aprov(c.aproveitamento), str(c.rompidas) if not c.erro else "—", c.situacao), c.nome, c.situacao,
                (0, len(COLUNAS_COMB) - 1))
            item.setToolTip(len(COLUNAS_COMB) - 1, c.erro)

    def _combinacao(self) -> str | None:
        item = self.combinacoes.currentItem()
        return item.data(0, DADO) if item is not None else None

    def _preencher_elementos(self, *_a) -> None:
        comb = self._combinacao()
        r = self.resumo_nlfg
        linhas = r.elementos if comb is None else r.por_combinacao.get(comb, ())
        tipo = FILTROS[self.filtro.currentIndex()][1]
        atual = self.elementos.currentItem()
        antes = atual.data(0, DADO) if atual is not None else None
        self.titulo_elementos.setText(f"{FILTROS[self.filtro.currentIndex()][0]} — {comb or 'pior de todas as combinações'}")
        self.elementos.blockSignals(True)
        self.elementos.clear()
        escolhido = None
        for e in linhas:
            if (tipo is not None and e.tipo != tipo) or (self.so_fora.isChecked() and e.situacao == nr.PASSA):
                continue
            item = self._linha(self.elementos, (
                e.nome, e.local, _num(e.rigidez_media, 2), _num(e.rigidez_minima, 2), _aprov(e.aproveitamento),
                e.combinacao or "—", f"{e.rompidas} de {e.barras}", e.situacao), e, e.situacao,
                (0, 1, 5, len(COLUNAS_ELEM) - 1))
            item.setToolTip(0, "Dois cliques mostram o elemento na planta")
            if antes is not None and (e.tipo, e.elemento_id, e.local_id) == (
                    antes.tipo, antes.elemento_id, antes.local_id):
                escolhido = item
        self.elementos.blockSignals(False)
        self.elementos.setCurrentItem(escolhido or self.elementos.topLevelItem(0))
        self._preencher_trechos()

    def _preencher_trechos(self, *_a) -> None:
        _r, k, uf, um = UNIDADES[self.unidades.currentIndex()]
        self.trechos.setHeaderLabels([f"{n} ({uf})" if n == "N" else f"{n} ({um})" if n in ("My", "Mz") else n
                                      for n in COLUNAS_TRECHO])
        self.trechos.clear()
        item = self.elementos.currentItem()
        if item is None:
            self.titulo_trechos.setText("Trechos")
            return
        e = item.data(0, DADO)
        onde = "da base para o topo do lance" if e.tipo == nlfg.PILAR else "do início da viga"
        self.titulo_trechos.setText(f"Trechos de {e.nome}, {e.local} ({onde}; esforços finais de cálculo)")
        for t in self.resumo_nlfg.trechos(e, self._combinacao()):
            fora = t.aproveitamento is not None and t.aproveitamento > 1.0 + 1e-6
            self._linha(self.trechos, (
                _num(t.inicio, 2), _num(t.fim, 2), t.combinacao, _num(t.normal * k, 2), _num(t.my * k, 2),
                _num(t.mz * k, 2), _num(t.rigidez_y, 2), _num(t.rigidez_z, 2), _aprov(t.aproveitamento)), t,
                nr.NAO_PASSA if fora else "", (2,))

    def _mostrar_na_planta(self, item, *_a) -> None:
        if self.ir_para is not None:
            e = item.data(0, DADO)
            self.ir_para(e.planta_id, e.elemento_id)


def calculo(principal, edificio, pilares, vigas):
    """`calcular(aviso)` com os pilares e as vigas do último global completo (`base_do_nlfg`)."""
    from estructo import execucao_global as eg
    from estructo.analitico import nlfg_edificio as ne
    n = eg.processos_disponiveis(int(getattr(principal.preferencias, "processos_global", 0) or 0))

    def calcular(aviso):
        return nr.montar(edificio, ne.analisar(
            principal.projeto, edificio, pilares.resultados, vigas, pilares.portico,
            lambda k, total: aviso(k, total, f"Combinações resolvidas: {k} de {total}"), n, aviso.cancelar))
    return calcular


def abrir(principal, edificio, calcular) -> JanelaPorticoNaoLinear:
    """Roda `calcular(aviso)` fora da linha da interface e abre a janela."""
    from estructo_ui.janelas import em_segundo_plano
    resumo = em_segundo_plano.executar(calcular, "Preparando o pórtico não linear…", principal, "Pórtico não linear",
                                       com_aviso=True, cancelavel=True)
    janela = JanelaPorticoNaoLinear(resumo, edificio.nome, principal, getattr(principal, "ir_para_aviso", None))
    janela.show()
    return janela


__all__ = ["GRUPOS", "JanelaPorticoNaoLinear", "abrir", "calculo"]
