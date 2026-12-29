"""MET.14i2: os campos da chapa de topo na alma de outra viga que leva momento, na calculadora «Ligação metálica»: chapas no lugar das mesas recortadas ou chapa
frontal com nervura."""
from __future__ import annotations

import math

from PySide6.QtWidgets import QCheckBox, QComboBox

from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacao_topo_viga as tv
from estructo_ui.ferramenta_isolada import campo_numero, secao_formulario

NA_VIGA = "na_viga"
RAIZ2 = math.sqrt(2)
DIRETA = "Direto na alma, sem reforço"
CURTO = {None: "direto na alma", tv.COMPENSADA: "chapas no lugar das mesas", tv.FRONTAL: "chapa frontal"}
NOTAS = {tv.COMPENSADA: "Chapas de compensação (D-4034): o momento entra na alma da viga de apoio pela chapa de topo. Com viga de um lado só, a alma dobra e a viga de apoio torce: a torção dela "
                        "é conferida no dimensionamento da barra.",
         tv.FRONTAL: "Chapa frontal (D-4034): os esforços valem na face da alma da viga de apoio, e o que há daí à chapa frontal entra como momento nos parafusos e na nervura. A "
                     "viga de apoio fica presa nas duas pontas do trecho; a torção e a flexão que ela leva no vão são conferidas no dimensionamento da barra."}


class TopoNaViga:
    def __init__(self) -> None:
        mm = lambda lo, hi, v, casas=1: campo_numero(lo, hi, v, casas, "mm")  # noqa: E731
        self.como = QComboBox()
        for chave, rotulo in ((None, DIRETA), *tv.COMO.items()):
            self.como.addItem(rotulo, chave)
        self.como.setToolTip("Como o momento da viga passa ao apoio. Direto na alma, a ligação é flexível e serve ao cortante")
        self.t, self.perna = mm(3, 100, 9.5), mm(3, 40, 6)
        self.largura, self.comprimento, self.recuo = mm(20, 500, 70, 0), mm(50, 2000, 250, 0), mm(3, 200, 15, 0)
        self.largura.setToolTip("De cada chapa, da face da alma da viga para fora")
        self.comprimento.setToolTip("Da chapa de topo para dentro da viga; passa do recorte até onde a viga ainda tem mesa")
        self.recuo.setToolTip("Da borda do recorte à face da chapa")
        self.fora, self.nervura, self.chanfro = mm(3, 500, 35, 0), mm(3, 100, 9.5), mm(0, 200, 25, 0)
        self.fora.setToolTip("Da ponta da mesa da viga de apoio à chapa frontal")
        self.nervura.setToolTip("Espessura da chapa em pé que liga a chapa frontal à alma e às mesas da viga de apoio")
        self.chanfro.setToolTip("Dos cantos junto da alma, que livra a solda e o raio do perfil")
        self.atras = QCheckBox("Outra nervura do outro lado da alma do apoio")
        self.secoes = {NA_VIGA: secao_formulario("Passagem do momento", "╪", (
            ("Chapa de topo", self.como), ("Espessura", self.t), ("Largura de cada chapa", self.largura), ("Comprimento", self.comprimento), ("Recuo do recorte", self.recuo),
            ("Afastada da mesa", self.fora), ("Espessura da nervura", self.nervura), (None, self.atras), ("Chanfro dos cantos", self.chanfro), ("Perna da solda", self.perna)))}

    # --- o que se vê ------------------------------------------------------------------------------------------------
    @staticmethod
    def vale(tipo: str, apoio: str) -> bool:
        return tipo == lt.TOPO and apoio == lt.VIGA

    def itens(self, tipo: str, apoio: str) -> list[tuple[str, str]]:
        """As linhas da árvore da ligação de `tipo`."""
        return [(NA_VIGA, "Passagem do momento")] if self.vale(tipo, apoio) else []

    def frontal(self, tipo: str, apoio: str) -> bool:
        return self.vale(tipo, apoio) and self.como.currentData() == tv.FRONTAL

    def resumos(self) -> dict[str, str]:
        return {NA_VIGA: CURTO[self.como.currentData()]}

    def mostrar_campos(self, dois: bool) -> None:
        como, form = self.como.currentData(), self.secoes[NA_VIGA].layout_conteudo.itemAt(0).layout()
        comp, frontal = como == tv.COMPENSADA, como == tv.FRONTAL
        for w, sim in ((self.t, como), (self.perna, como), (self.chanfro, como), (self.largura, comp), (self.comprimento, comp), (self.recuo, comp), (self.fora, frontal),
                       (self.nervura, frontal), (self.atras, frontal and not dois)):
            form.setRowVisible(w, bool(sim))
        form.labelForField(self.t).setText("Espessura das chapas" if comp else "Espessura da chapa frontal")

    # --- campos e parâmetros ------------------------------------------------------------------------------------------
    def modelo(self, tipo: str, apoio: str, dois: bool) -> tv.NaViga | None:
        """Só as escolhas, de onde saem as medidas usuais."""
        como = self.como.currentData()
        return tv.NaViga(como, atras=como == tv.FRONTAL and self.atras.isChecked() and not dois) if como and self.vale(tipo, apoio) else None

    def na_viga(self, tipo: str, apoio: str, dois: bool) -> tv.NaViga | None:
        if (q := self.modelo(tipo, apoio, dois)) is None:
            return None
        for w, campo in self._numeros():
            setattr(q, campo, w.value())
        q.solda = self.perna.value() / RAIZ2
        return q

    def _numeros(self):
        return ((self.t, "t"), (self.largura, "largura"), (self.comprimento, "comprimento"), (self.recuo, "recuo"), (self.fora, "fora"), (self.nervura, "nervura"))

    def escrever(self, p: lt.Parametros) -> None:
        if not self.vale(p.tipo, p.apoio):
            return
        q = p.na_viga
        self.como.blockSignals(True)
        self.como.setCurrentIndex(self.como.findData(q and q.como))
        self.como.blockSignals(False)
        if q is None:
            return
        for w, campo in self._numeros():
            w.setValue(getattr(q, campo))
        self.perna.setValue(q.solda * RAIZ2)
        self.chanfro.setValue(p.chanfro)
        self.atras.blockSignals(True)
        self.atras.setChecked(q.atras)
        self.atras.blockSignals(False)

    def ligar(self, mudou, sugerir) -> None:
        """`mudou`: a entrada; `sugerir`: a escolha que pede outras medidas. Os números já avisam pela calculadora."""
        self.atras.toggled.connect(lambda *_: mudou())
        self.como.currentIndexChanged.connect(lambda *_: sugerir())

    @staticmethod
    def da_peca(nome: str) -> str:
        """O item da árvore dono da peça clicada."""
        return NA_VIGA if nome.startswith((*tv.CHAPA_DE.values(), tv.CHAPA_FRONTAL, tv.NERVURA, tv.NERVURA_DE_TRAS)) else ""

    def notas(self, p: lt.Parametros) -> list[str]:
        return [NOTAS[p.na_viga.como]] if p.na_viga is not None else []

    @staticmethod
    def descrever(p: lt.Parametros) -> str:
        """As chapas de `p` em texto, para o memorial."""
        if (q := p.na_viga) is None:
            return ""
        mm = lambda v: f"{v:.1f}".replace(".", ",").removesuffix(",0") + " mm"  # noqa: E731
        if q.como == tv.COMPENSADA:
            return f"Chapas de compensação de {mm(q.t)}, com {mm(q.largura)} × {mm(q.comprimento)}, dos dois lados da alma onde a mesa sai no recorte."
        return f"Chapa frontal de {mm(q.t)}, a {mm(q.fora)} da mesa da viga de apoio, com nervura de {mm(q.nervura)}."
