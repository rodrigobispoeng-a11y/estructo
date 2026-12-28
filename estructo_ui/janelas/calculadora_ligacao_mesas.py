"""MET.14i: os campos das chapas de mesa, da tampa do pilar e do reforço da alma na calculadora «Ligação metálica»."""
from __future__ import annotations

import math

from PySide6.QtWidgets import QCheckBox, QComboBox, QLineEdit

from estructo.aco import ligacao_mesas as ms
from estructo.aco import ligacao_tipos as lt
from estructo_ui.ferramenta_isolada import campo_numero, secao_formulario

MESAS, TAMPA, REFORCO = "mesas", "tampa", "reforco"
RAIZ2 = math.sqrt(2)


class MesasDaLigacao:
    """`numeros` e `lista` são o leitor e o escritor de listas da calculadora."""

    def __init__(self, numeros, lista) -> None:
        self._numeros, self._lista = numeros, lista
        mm = lambda lo, hi, v, casas=1: campo_numero(lo, hi, v, casas, "mm")  # noqa: E731
        self.como, self.lados = QComboBox(), QComboBox()
        for chave, rotulo in ms.COMO.items():
            self.como.addItem(rotulo, chave)
        self.como.setToolTip("Como a força de cada mesa da viga chega ao pilar; a alma vai sempre na chapa simples parafusada")
        self.espessura, self.largura_sup, self.largura_inf = mm(3, 100, 12.5), mm(40, 1000, 150, 0), mm(40, 1000, 150, 0)
        self.largura_sup.setToolTip("Soldada na viga: mais estreita que a mesa, com o cordão nas bordas da chapa, ou mais larga, com o cordão nas bordas da mesa")
        self.largura_inf.setToolTip(self.largura_sup.toolTip())
        self.comprimento, self.perna = mm(50, 2000, 250, 0), mm(3, 40, 6)
        self.comprimento.setToolTip("Da face do pilar ao fim da chapa soldada na viga; a parafusada acaba depois da última fila")
        self.com_tampa = QCheckBox("O pilar acaba numa tampa, com a chapa de cima por cima dela")
        self.com_tampa.setToolTip("Fit haunch, do Tekla: a chapa de cima é soldada na viga e parafusada na tampa do pilar")
        self.tampa, self.balanco, self.nervura = mm(5, 100, 12.5), mm(0, 500, 100, 0), mm(0, 50, 8)
        self.balanco.setToolTip("Quanto a tampa passa da mesa de trás do pilar")
        self.nervura.setSpecialValueText("sem nervura")
        self.nervura.setToolTip("Espessura do triângulo embaixo do balanço")
        self.filas, self.gabarito = QLineEdit(), mm(20, 1000, 90, 0)
        self.filas.setToolTip("Distância de cada fila à face do pilar em que a viga chega, para dentro dele, separadas por ponto e vírgula")
        self.reforco = mm(0, 50, 0)
        self.reforco.setSpecialValueText("sem reforço")
        self.reforco.setToolTip("Espessura da chapa deitada na alma do pilar, soldada em todo o contorno, no painel entre as mesas da viga")
        self.lados.addItem("De um lado da alma", 1)
        self.lados.addItem("Dos dois lados da alma", 2)
        self.secoes = {
            MESAS: secao_formulario("Chapas de mesa", "═", (
                ("Mesas da viga", self.como), ("Espessura", self.espessura), ("Largura da de cima", self.largura_sup), ("Largura da de baixo", self.largura_inf),
                ("Comprimento soldado", self.comprimento), ("Perna da solda na viga", self.perna))),
            TAMPA: secao_formulario("Tampa do pilar", "┬", (
                (None, self.com_tampa), ("Espessura", self.tampa), ("Balanço atrás", self.balanco), ("Nervura do balanço", self.nervura), ("Filas de parafusos (mm)", self.filas),
                ("Entre colunas", self.gabarito))),
            REFORCO: secao_formulario("Reforço da alma do pilar", "▨", (("Espessura", self.reforco), ("Posição", self.lados)))}

    # --- o que se vê ------------------------------------------------------------------------------------------------
    def itens(self, tipo: str, apoio: str, dois: bool) -> list[tuple[str, str]]:
        """As linhas da árvore da ligação de `tipo`."""
        r = [(MESAS, "Chapas de mesa"), *([(TAMPA, "Tampa do pilar")] if not dois else [])] if tipo == lt.CHAPAS_DE_MESA else []
        return r + ([(REFORCO, "Reforço da alma do pilar")] if tipo in ms.COM_REFORCO and apoio == lt.MESA else [])

    def resumos(self) -> dict[str, str]:
        curto = {ms.PARAFUSADAS: "parafusadas", ms.SOLDADAS: "soldadas", ms.DIRETAS: "sem chapas, mesas soldadas"}
        return {MESAS: curto[self.como.currentData()], TAMPA: self.tampa.text() if self.com_tampa.isChecked() else "sem tampa", REFORCO: self.reforco.text()}

    def mostrar_campos(self) -> None:
        como, tampa = self.como.currentData(), self.com_tampa.isChecked()
        direta, soldada = como == ms.DIRETAS, como == ms.SOLDADAS
        visiveis = {MESAS: {self.espessura: not direta or tampa, self.largura_sup: not direta or tampa, self.largura_inf: not direta, self.comprimento: soldada or tampa,
                            self.perna: soldada or tampa},
                    TAMPA: dict.fromkeys((self.tampa, self.balanco, self.nervura, self.filas, self.gabarito), tampa)}
        for nome, campos in visiveis.items():
            form = self.secoes[nome].layout_conteudo.itemAt(0).layout()
            for w, sim in campos.items():
                form.setRowVisible(w, sim)

    def parafusos_na_mesa(self) -> bool:
        return self.como.currentData() == ms.PARAFUSADAS

    # --- campos e parâmetros ------------------------------------------------------------------------------------------
    def modelo(self, dois: bool) -> ms.Mesas:
        """Só as escolhas: as medidas usuais saem delas em `lt.sugerir`."""
        return ms.Mesas(self.como.currentData(), tampa=1.0 if self.com_tampa.isChecked() and not dois else 0.0)

    def mesas(self, dois: bool, furacao) -> ms.Mesas:
        q = ms.Mesas(self.como.currentData(), self.largura_sup.value(), self.largura_inf.value(), self.comprimento.value(), self.perna.value() / RAIZ2)
        if self.com_tampa.isChecked() and not dois:
            meio = self.gabarito.value() / 2
            q.tampa, q.balanco, q.nervura = self.tampa.value(), self.balanco.value(), self.nervura.value()
            q.furos_tampa = furacao([(x, k * meio) for x in self._numeros(self.filas.text(), "Filas na tampa") for k in (-1, 1)])
        return q

    def escrever(self, p: lt.Parametros) -> None:
        self.reforco.setValue(p.reforco_pilar)
        self._escolher(self.lados, p.reforco_pilar_lados)
        if (q := p.mesas) is None:
            return
        self._escolher(self.como, q.como)
        for w, v in ((self.espessura, p.t_tala), (self.largura_sup, q.largura_sup), (self.largura_inf, q.largura_inf), (self.comprimento, q.comprimento), (self.perna, q.solda * RAIZ2)):
            w.setValue(v)
        self.com_tampa.blockSignals(True)
        self.com_tampa.setChecked(q.tampa > 0)
        self.com_tampa.blockSignals(False)
        if q.tampa > 0:
            for w, v in ((self.tampa, q.tampa), (self.balanco, q.balanco), (self.nervura, q.nervura), (self.gabarito, 2 * max(abs(y) for _, y in q.furos_tampa.posicoes))):
                w.setValue(v)
            self.filas.setText(self._lista(sorted({x for x, _ in q.furos_tampa.posicoes})))

    @staticmethod
    def _escolher(w: QComboBox, dado) -> None:
        w.blockSignals(True)
        w.setCurrentIndex(max(w.findData(dado), 0))
        w.blockSignals(False)

    def ligar(self, mudou, sugerir) -> None:
        """`mudou`: a entrada; `sugerir`: a escolha que pede outras medidas. Os números já avisam pela calculadora."""
        self.lados.currentIndexChanged.connect(lambda *_: mudou())
        self.filas.textChanged.connect(lambda *_: mudou())
        self.como.currentIndexChanged.connect(lambda *_: sugerir())
        self.com_tampa.toggled.connect(lambda *_: sugerir())

    @staticmethod
    def da_peca(nome: str) -> str:
        """O item da árvore dono da peça ou da solda clicada."""
        return (REFORCO if nome.startswith(ms.REFORCO) else TAMPA if nome.startswith((ms.TAMPA, ms.NERVURA)) else MESAS if nome.startswith(tuple(ms.CHAPA_DE.values()))
                else "")

    def descrever(self, p: lt.Parametros) -> str:
        """As chapas de mesa de `p` em texto, para o memorial."""
        t, mm = "", lambda v: f"{self._lista([v])} mm"  # noqa: E731
        if q := p.mesas:
            t = ms.COMO[q.como] + ("." if q.como == ms.DIRETAS else f", de {mm(p.t_tala)}.")
            if q.tampa > 0:
                t += f" O pilar acaba numa tampa de {mm(q.tampa)}; a chapa de cima, de {mm(p.t_tala)}, é soldada na viga e parafusada na tampa."
        return t + (f" Reforço da alma do pilar de {mm(p.reforco_pilar)}, {'dos dois lados' if p.reforco_pilar_lados == 2 else 'de um lado'}." if p.reforco_pilar else "")
