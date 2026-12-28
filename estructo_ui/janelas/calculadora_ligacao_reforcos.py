"""MET.38e: os campos das nervuras da placa de base e das chapas entre as mesas do apoio, na chapa simples, na calculadora «Ligação metálica»."""
from __future__ import annotations

import math

from PySide6.QtWidgets import QCheckBox, QComboBox

from estructo.aco import ligacao_reforcos as rf
from estructo.aco import ligacao_tipos as lt
from estructo_ui.ferramenta_isolada import campo_numero, secao_formulario

NERVURAS, NO_APOIO = "nervuras", "no_apoio"
RAIZ2 = math.sqrt(2)


class ReforcosDaLigacao:
    """`lista` é o escritor de números da calculadora."""

    def __init__(self, lista) -> None:
        self._lista = lista
        mm = lambda lo, hi, v, casas=1: campo_numero(lo, hi, v, casas, "mm")  # noqa: E731
        self.como = QComboBox()
        for chave, rotulo in rf.NERVURAS.items():
            self.como.addItem(rotulo, chave)
        self.como.setToolTip("Chapas em pé soldadas no pilar e na placa. Travessas: duas chapas ao longo da placa, encostadas nas pontas das mesas")
        self.altura, self.espessura, self.perna = mm(50, 1500, 200, 0), mm(3, 100, 9.5), mm(3, 40, 5)
        self.de_mesa_a_mesa = QCheckBox("A chapa vai de uma mesa à outra do apoio")
        self.de_mesa_a_mesa.setToolTip("Soldada na alma e nas duas mesas da viga de apoio; a viga que chega para antes das mesas, sem recorte")
        self.atras, self.travas, self.perna_no_apoio = mm(0, 50, 0), mm(0, 50, 0), mm(3, 40, 5)
        for w, texto, dica in ((self.atras, "sem enrijecedor", "Chapa do outro lado da alma da viga de apoio, na linha da chapa simples, soldada na alma e nas duas mesas"),
                               (self.travas, "sem travas", "Duas chapas deitadas entre as mesas do pilar, em cima e embaixo da chapa simples, soldadas nele e nela")):
            w.setSpecialValueText(texto)
            w.setToolTip(dica)
        self.secoes = {
            NERVURAS: secao_formulario("Nervuras da base", "◣", (("Nervuras", self.como), ("Altura", self.altura), ("Espessura", self.espessura), ("Perna da solda delas", self.perna))),
            NO_APOIO: secao_formulario("Reforços no apoio", "▥", (
                (None, self.de_mesa_a_mesa), ("Atrás da alma", self.atras), ("Travas no pilar", self.travas), ("Perna da solda deles", self.perna_no_apoio)))}

    # --- o que se vê ------------------------------------------------------------------------------------------------
    @staticmethod
    def itens(tipo: str, apoio: str, dentro: bool) -> list[tuple[str, str]]:
        """As linhas da árvore da ligação de `tipo`."""
        no_apoio = tipo == lt.CHAPA_SIMPLES and (apoio == lt.VIGA or apoio == lt.ALMA and not dentro)
        return [(NERVURAS, "Nervuras da base")] if tipo == lt.BASE else [(NO_APOIO, "Reforços no apoio")] if no_apoio else []

    def resumos(self) -> dict[str, str]:
        q = [nome for nome, sim in (("mesa a mesa", self.de_mesa_a_mesa.isChecked()), ("atrás da alma", self.atras.value() > 0), ("travas", self.travas.value() > 0)) if sim]
        return {NERVURAS: self.espessura.text() if self.como.currentData() else "sem nervuras", NO_APOIO: " + ".join(q) or "sem reforços"}

    def mostrar_campos(self, apoio: str, dois: bool) -> None:
        com = bool(self.como.currentData())
        na_viga = apoio == lt.VIGA
        visiveis = {NERVURAS: dict.fromkeys((self.altura, self.espessura, self.perna), com),
                    NO_APOIO: {self.de_mesa_a_mesa: na_viga, self.atras: na_viga and not dois, self.travas: not na_viga,
                               self.perna_no_apoio: (self.atras if na_viga else self.travas).value() > 0}}
        for nome, campos in visiveis.items():
            form = self.secoes[nome].layout_conteudo.itemAt(0).layout()
            for w, sim in campos.items():
                form.setRowVisible(w, sim)

    # --- campos e parâmetros ------------------------------------------------------------------------------------------
    def modelo(self, tipo: str, dois: bool) -> rf.Reforcos | None:
        """Só as escolhas: as medidas usuais saem delas em `lt.sugerir`."""
        if tipo == lt.BASE:
            return rf.Reforcos(self.como.currentData())
        return rf.Reforcos(mesa_a_mesa=self.de_mesa_a_mesa.isChecked(), atras=0.0 if dois else self.atras.value(), travas=self.travas.value()) if tipo == lt.CHAPA_SIMPLES else None

    def reforcos(self, tipo: str, apoio: str, dentro: bool, dois: bool) -> rf.Reforcos | None:
        if tipo == lt.BASE:
            q = rf.Reforcos(self.como.currentData(), self.altura.value(), self.espessura.value(), solda=self.perna.value() / RAIZ2)
        elif self.itens(tipo, apoio, dentro):
            na_viga = apoio == lt.VIGA
            q = rf.Reforcos(mesa_a_mesa=na_viga and self.de_mesa_a_mesa.isChecked(), atras=self.atras.value() if na_viga and not dois else 0.0,
                            travas=0.0 if na_viga else self.travas.value(), solda=self.perna_no_apoio.value() / RAIZ2)
        else:
            return None
        return q or None

    def escrever(self, p: lt.Parametros) -> None:
        q = rf.de(p)
        for w in (self.como, self.de_mesa_a_mesa):
            w.blockSignals(True)
        self.como.setCurrentIndex(max(self.como.findData(q.nervuras), 0))
        self.de_mesa_a_mesa.setChecked(q.mesa_a_mesa)
        for w in (self.como, self.de_mesa_a_mesa):
            w.blockSignals(False)
        for w, v in ((self.atras, q.atras), (self.travas, q.travas), *(((self.altura, q.h_nervura), (self.espessura, q.t_nervura), (self.perna, q.solda * RAIZ2)) if q.nervuras else ()),
                     *(((self.perna_no_apoio, q.solda * RAIZ2),) if q.atras > 0 or q.travas > 0 else ())):
            w.setValue(v)

    def ligar(self, sugerir, mostrar) -> None:
        """`sugerir`: a escolha que pede outras medidas. Os números já avisam pela calculadora; `mostrar` refaz as linhas que dependem deles."""
        self.como.currentIndexChanged.connect(lambda *_: sugerir())
        self.de_mesa_a_mesa.toggled.connect(lambda *_: sugerir())
        for w in (self.atras, self.travas):
            w.valueChanged.connect(lambda *_: mostrar())

    @staticmethod
    def da_peca(nome: str) -> str:
        """O item da árvore dono da peça clicada."""
        return NERVURAS if nome.startswith((rf.NERVURA, rf.TRAVESSA)) else NO_APOIO if nome.startswith((rf.ATRAS, rf.TRAVA)) else ""

    def descrever(self, p: lt.Parametros) -> str:
        """Os reforços da viga que não está nos campos, em texto, para o memorial."""
        q, mm = rf.de(p), lambda v: f"{self._lista([v])} mm"
        return " ".join(t for t, sim in (("Chapa simples de uma mesa à outra do apoio.", q.mesa_a_mesa), (f"Enrijecedor de {mm(q.atras)} atrás da alma.", q.atras > 0),
                                         (f"Travas de {mm(q.travas)} entre as mesas do pilar.", q.travas > 0)) if sim)
