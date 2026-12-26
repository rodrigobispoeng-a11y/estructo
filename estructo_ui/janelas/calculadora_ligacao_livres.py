"""MET.13d: os enrijecedores e cortes livres na calculadora de ligação metálica: os botões, os formulários e os itens da árvore.

Cada um é uma operação da árvore, como no resto da ligação; o formulário mostra o que está escolhido. O cálculo é de `aco.ligacao_livres`.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import replace

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QWidget

from estructo import unidades as un
from estructo.aco import ligacao_livres as ll
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo_ui.ferramenta_isolada import campo_numero, secao_formulario

LIVRE, CORTE = "livre", "corte"                             # as seções; na árvore, com o número: «livre:0»
ENRIJECEDOR, MORRIS, ABERTURA = "enrijecedor", "morris", "abertura"
NOTA = ("Enrijecedores e cortes livres (D-3351): a análise conta com eles só no trecho modelado. A resistência da barra na seção com a abertura, com os esforços "
        "do vão, é conferida no dimensionamento dela.")


def _lista(itens: dict[str, str]) -> QComboBox:
    c = QComboBox()
    for chave, rotulo in itens.items():
        c.addItem(rotulo, chave)
    return c


def _trocar(c: QComboBox, itens: dict[str, str], atual: str) -> None:
    """O que o item pede fica na lista mesmo quando a ligação de agora não o tem: a mensagem da prévia diz o que trocar."""
    itens = itens if atual in itens or not atual else {**itens, atual: f"{atual} (não existe nesta ligação)"}
    c.blockSignals(True)
    c.clear()
    for chave, rotulo in itens.items():
        c.addItem(rotulo, chave)
    c.setCurrentIndex(max(c.findData(atual), 0))
    c.blockSignals(False)


def _dizer(peca: str, barras) -> str:
    """«Viga alma» como «Alma (viga)»; a chapa fica com o nome dela."""
    barra = next((b for b in sorted(barras, key=len, reverse=True) if peca.startswith(f"{b} ")), "")
    parte = peca.removeprefix(barra).strip()
    return f"{parte[0].upper()}{parte[1:]} ({barra.lower()})" if barra and parte else peca


class LivresDaLigacao:
    """`mudou` é chamado quando um campo muda; `acrescentar` e `tirar`, pelos botões."""

    def __init__(self, mudou: Callable[[], None], acrescentar: Callable[[str], None], tirar: Callable[[], None]) -> None:
        self.enrijecedores: list[ll.Enrijecedor] = []
        self.cortes: list[ll.Corte] = []
        self._mudou, self._qual, self._lendo = mudou, "", False
        self._barras: dict[str, tuple[str, str, bool]] = {}  # barra → (primeira mesa, segunda, se se mede do meio)
        self._pecas: list[str] = []
        mm = lambda lo, hi, v, casas=0: campo_numero(lo, hi, v, casas, "mm")  # noqa: E731
        self.barra, self.lado = QComboBox(), _lista(ll.LADOS)
        self.mesas = QComboBox()
        self.x1, self.x2, self.t, self.reto = mm(-5000, 5000, 0), mm(-5000, 5000, 0), mm(3, 60, 9.5, 1), mm(0, 2000, 0)
        self.altura, self.largura = mm(0, 2000, 100), mm(0, 500, 0)
        self.reto.setSpecialValueText("sem dobra")
        self.reto.setToolTip("Da primeira mesa à dobra: até ela o enrijecedor é perpendicular à mesa, e dali vai inclinado à outra (Morris)")
        self.largura.setSpecialValueText("até a borda da mesa")
        self.nota_barra, self.nota_corte = QLabel(), QLabel()
        for w in (self.nota_barra, self.nota_corte):
            w.setObjectName("textoSecundario")
            w.setWordWrap(True)
        self.peca, self.forma = QComboBox(), _lista(ll.FORMAS)
        self.x, self.y, self.corte_l, self.corte_h = mm(-5000, 5000, 0), mm(-5000, 5000, 0), mm(10, 3000, 100), mm(10, 3000, 100)
        self.secoes = {
            LIVRE: secao_formulario("Enrijecedor livre", "▥", (
                ("Barra", self.barra), ("Encosta", self.mesas), ("Na primeira mesa", self.x1), ("Na segunda mesa", self.x2), ("Dobra a", self.reto), ("Altura", self.altura),
                ("Espessura", self.t), ("Largura", self.largura), ("Lados", self.lado), (None, self.nota_barra))),
            CORTE: secao_formulario("Corte ou abertura", "◫", (
                ("Peça", self.peca), ("Forma", self.forma), ("Centro ao longo dela", self.x), ("Centro na altura dela", self.y), ("Largura", self.corte_l), ("Altura", self.corte_h),
                (None, self.nota_corte)))}
        for w in (self.x1, self.x2, self.t, self.reto, self.altura, self.largura, self.x, self.y, self.corte_l, self.corte_h):
            w.valueChanged.connect(self._campo_mudou)
        for w in (self.barra, self.mesas, self.lado, self.peca, self.forma):
            w.currentIndexChanged.connect(self._campo_mudou)

        self.botoes = QWidget()
        lb = QHBoxLayout(self.botoes)
        lb.setContentsMargins(0, 0, 0, 0)
        self.acrescentar: dict[str, QPushButton] = {}
        for qual, texto, dica in ((ENRIJECEDOR, "+ Enrijecedor", "Acrescenta um enrijecedor na alma de uma das barras, no primeiro lugar livre"),
                                  (MORRIS, "+ Morris", "Acrescenta um enrijecedor Morris: reto junto dos parafusos tracionados e inclinado até a outra mesa"),
                                  (ABERTURA, "+ Corte", "Acrescenta uma abertura na alma; troque a peça, a forma e as medidas no formulário")):
            self.acrescentar[qual] = b = QPushButton(texto)
            b.setToolTip(dica)
            b.clicked.connect(lambda *_, q=qual: acrescentar(q))
            lb.addWidget(b)
        self.tirar_bt = QPushButton("Excluir")
        self.tirar_bt.setToolTip("Tira o enrijecedor ou o corte escolhido na árvore")
        self.tirar_bt.clicked.connect(lambda *_: tirar())
        self.tirar_bt.setEnabled(False)
        lb.addWidget(self.tirar_bt)

    def __bool__(self) -> bool:
        return bool(self.enrijecedores or self.cortes)

    # --- a ligação ---------------------------------------------------------------------------------------------------
    def em(self, p: lt.Parametros) -> lt.Parametros:
        return replace(p, livres=[replace(e) for e in self.enrijecedores], cortes=[replace(c) for c in self.cortes])

    def abrir(self, p: lt.Parametros) -> None:
        """Os da ligação guardada, no lugar dos que estavam."""
        self.enrijecedores, self.cortes, self._qual = [replace(e) for e in p.livres], [replace(c) for c in p.cortes], ""

    def novo(self, qual: str, p: lt.Parametros) -> str:
        """Acrescenta um na ligação `p`, com o que ela já tem, e devolve a chave dele."""
        g = lt.montar(p)
        if qual == ABERTURA:
            self.cortes.append(ll.corte_de_partida(p, g))
            return f"{CORTE}:{len(self.cortes) - 1}"
        self.enrijecedores.append(ll.enrijecedor_de_partida(p, g, morris=qual == MORRIS))
        return f"{LIVRE}:{len(self.enrijecedores) - 1}"

    def tirar(self, chave: str) -> None:
        """Com o enrijecedor saem os cortes feitos nele; os dos outros seguem o número novo."""
        secao, _, k = chave.partition(":")
        k = int(k)
        del (self.enrijecedores if secao == LIVRE else self.cortes)[k]
        if secao == LIVRE:
            ficam = []
            for c in self.cortes:
                dele = re.match(rf"{ll.NOME} (\d+)\b", c.peca)
                n = int(dele[1]) if dele else 0
                if n != k + 1:
                    ficam.append(replace(c, peca=f"{ll.NOME} {n - 1}{c.peca[dele.end():]}") if n > k + 1 else c)
            self.cortes = ficam
        self._qual = ""

    def listar(self, p: lt.Parametros) -> None:
        """As barras e as peças da ligação `p`, para as listas dos formulários."""
        try:
            g = lt.montar(replace(p, livres=[], cortes=[]))
        except lm.LigacaoInvalida:
            return
        self._barras = {}
        for b in ll.barras(g):
            a = ll.alma(p, g, b)
            self._barras[b] = (*(m.nome.removeprefix(b).strip() for m in a.mesas), ll.do_meio(p, b))
        try:
            g = lt.montar(replace(p, cortes=[]))            # com os enrijecedores livres, que também se cortam
        except lm.LigacaoInvalida:
            pass
        self._pecas = ll.pecas_de_corte(g)
        self.mostrar(self._qual)

    # --- a árvore e os campos ----------------------------------------------------------------------------------------
    def itens(self) -> list[tuple[str, str, str]]:
        """(chave, rótulo, resumo) para a árvore."""
        n = un.formatar_numero
        r = [(f"{LIVRE}:{k}", f"{'Enrijecedor Morris' if e.reto and e.mesas == ll.AS_DUAS else 'Enrijecedor livre'} {k + 1}", f"{e.barra}, {n(e.t, 1)} mm")
             for k, e in enumerate(self.enrijecedores)]
        return r + [(f"{CORTE}:{k}", f"Corte {k + 1}", f"{_dizer(c.peca, self._barras)}, " + (f"ø {n(c.largura, 0)}" if c.forma == ll.REDONDA else f"{n(c.largura, 0)} x {n(c.altura, 0)}"))
                    for k, c in enumerate(self.cortes)]

    def mostrar(self, chave: str) -> None:
        """Põe nos campos o item da chave; outra chave só apaga o botão de excluir."""
        secao, _, k = chave.partition(":")
        lista = {LIVRE: self.enrijecedores, CORTE: self.cortes}.get(secao)
        self._qual = chave if lista is not None and int(k) < len(lista) else ""
        self.tirar_bt.setEnabled(bool(self._qual))
        if not self._qual:
            return
        item, self._lendo = lista[int(k)], True
        if secao == LIVRE:
            _trocar(self.barra, {b: b for b in self._barras}, item.barra)
            m1, m2, meio = self._barras.get(item.barra, ("primeira mesa", "segunda mesa", False))
            _trocar(self.mesas, {ll.AS_DUAS: "Nas duas mesas", ll.PRIMEIRA: f"Só na {m1}", ll.SEGUNDA: f"Só na {m2}"}, item.mesas)
            for w, v in ((self.x1, item.x1), (self.x2, item.x2), (self.t, item.t), (self.reto, item.reto), (self.altura, item.altura), (self.largura, item.largura)):
                w.setValue(v)
            self.lado.setCurrentIndex(self.lado.findData(item.lado))
            form = self.secoes[LIVRE].layout_conteudo.itemAt(0).layout()
            for w, sim, rotulo in ((self.x1, item.mesas != ll.SEGUNDA, f"Na {m1}"), (self.x2, item.mesas != ll.PRIMEIRA, f"Na {m2}")):
                form.setRowVisible(w, sim)
                form.labelForField(w).setText(rotulo)
            form.setRowVisible(self.reto, item.mesas == ll.AS_DUAS)
            form.setRowVisible(self.altura, item.mesas != ll.AS_DUAS)
            self.nota_barra.setText("Posições medidas do meio da ligação, para cima positivas." if meio else "Posições medidas da ponta da barra, saindo da ligação.")
        else:
            _trocar(self.peca, {q: _dizer(q, self._barras) for q in self._pecas}, item.peca)
            self.forma.setCurrentIndex(self.forma.findData(item.forma))
            for w, v in ((self.x, item.x), (self.y, item.y), (self.corte_l, item.largura), (self.corte_h, item.altura)):
                w.setValue(v)
            form = self.secoes[CORTE].layout_conteudo.itemAt(0).layout()
            form.setRowVisible(self.corte_h, item.forma != ll.REDONDA)
            form.labelForField(self.corte_l).setText("Diâmetro" if item.forma == ll.REDONDA else "Largura")
            barra = next((b for b in self._barras if item.peca.startswith(f"{b} ")), "")
            da_barra = item.peca.startswith(f"{barra} ") and bool(barra)
            form.labelForField(self.x).setText("Ao longo da barra" if da_barra else "Do meio, na horizontal")
            form.labelForField(self.y).setText("Do meio da alma, para cima" if item.peca.endswith(" alma") else "Do meio da mesa" if da_barra else "Do meio, para cima")
            self.nota_corte.setText(("Ao longo da barra mede-se " + ("do meio da ligação." if self._barras[barra][2] else "da ponta dela.") if da_barra else
                                     "Medidas a partir do meio da chapa.") + " Um corte que passa da borda abre um recorte nela e encurta as soldas.")
        self._lendo = False

    def _campo_mudou(self, *_args) -> None:
        if self._lendo or not self._qual:
            return
        secao, _, k = self._qual.partition(":")
        if secao == LIVRE:
            antes = self.enrijecedores[int(k)]
            e = ll.Enrijecedor(self.barra.currentData(), self.x1.value(), self.x2.value(), self.t.value(), self.lado.currentData(), self.reto.value(), self.mesas.currentData(),
                               self.altura.value(), self.largura.value())
            if e.mesas != ll.AS_DUAS and antes.mesas == ll.AS_DUAS and e.altura <= 0:
                e.altura = 100.0
            self.enrijecedores[int(k)] = e
        else:
            c = ll.Corte(self.peca.currentData(), self.x.value(), self.y.value(), self.forma.currentData(), self.corte_l.value(), self.corte_h.value())
            self.cortes[int(k)] = c
        self.mostrar(self._qual)
        self._mudou()

    def descrever(self) -> str:
        """Para o memorial, todos em texto."""
        n, r = un.formatar_numero, []
        for k, e in enumerate(self.enrijecedores, 1):
            m1, m2, meio = self._barras.get(e.barra, ("primeira mesa", "segunda mesa", False))
            onde = ", ".join(f"{n(x, 0)} mm na {m}" for x, m, sim in ((e.x1, m1, e.mesas != ll.SEGUNDA), (e.x2, m2, e.mesas != ll.PRIMEIRA)) if sim)
            r.append(f"Enrijecedor livre {k}: {e.barra}, chapa de {n(e.t, 1)} mm, a {onde}, {'do meio da ligação' if meio else 'da ponta da barra'}"
                     + (f", com dobra a {n(e.reto, 0)} mm da {m1}" if e.reto and e.mesas == ll.AS_DUAS else "") + (f", {n(e.altura, 0)} mm de altura" if e.mesas != ll.AS_DUAS else "")
                     + f"; {ll.LADOS[e.lado].lower()}.")
        for k, c in enumerate(self.cortes, 1):
            medida = f"redondo, ø {n(c.largura, 0)} mm" if c.forma == ll.REDONDA else f"de {n(c.largura, 0)} x {n(c.altura, 0)} mm"
            r.append(f"Corte {k}: {_dizer(c.peca, self._barras)}, {medida}, com o centro em ({n(c.x, 0)}; {n(c.y, 0)}) mm.")
        return "\n".join(r)
