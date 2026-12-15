"""K.4c: somatório das cargas por caso e por pavimento (TOLERANCIAS item 3), só leitura.

Mostra o que `cargas.somatorios.somar` devolve: totais por caso (peso próprio, permanente, variável) de cada
ocorrência de planta e do edifício, e as parcelas da ocorrência escolhida (elemento, descrição, intensidade, medida,
total). Marcado "não comparado com o TQS" até o K.7 (VAL-02).
"""
from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QWidget,
)

from estructo.cargas import somatorios as som
from estructo.unidades import de_interna, formatar_numero, unidade_de_apresentacao
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

ROTULO_CASO = {"PP": "Peso próprio", "Permanente": "Permanente adicional", "Variável": "Variável"}
AVISO_TQS = "Ainda não validado contra o TQS: use para conferência."
EDIFICIO = "__edificio__"


def _natural(texto: str):
    return [(0, int(t), "") if t.isdigit() else (1, 0, t.lower()) for t in re.split(r"(\d+)", texto) if t]


def rotulo_da_ocorrencia(edificio, inst) -> str:
    pav = next(p for p in edificio.pavimentos if p.id == inst.pavimento_id)
    n = sum(1 for i in edificio.instancias() if i.pavimento_id == pav.id)
    return f"{pav.nome} ({inst.indice}/{n})" if n > 1 else pav.nome


class JanelaSomatorioCargas(QDialog):
    def __init__(self, projeto, edificio, perfil: str = "TQS", pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaSomatorioCargas")
        self.setWindowTitle(f"Somatório de cargas: {edificio.nome}")
        self.resize(980, 640)
        self.projeto, self.edificio, self.perfil = projeto, edificio, perfil
        self.u_forca = unidade_de_apresentacao("forca", perfil)
        self.somatorios: dict[tuple[str, int], som.Somatorio] = {}
        self.erros: dict[tuple[str, int], str] = {}
        memo: dict = {}                                 # JA.8: sólidos dos pilares uma vez para todas as plantas
        for inst in edificio.instancias():
            chave = (inst.pavimento_id, inst.indice)
            try:
                self.somatorios[chave] = som.somar(projeto, edificio, *chave, memo=memo)
            except ValueError as erro:                 # carga inválida: a validação já acusa; aqui só o motivo
                self.erros[chave] = str(erro)
        coluna = QVBoxLayout(self)
        self.aviso = QLabel(AVISO_TQS)
        self.aviso.setObjectName("avisoTqs")
        self.aviso.setWordWrap(True)
        pintar(self.aviso, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.aviso)
        coluna.addWidget(QLabel(f"Totais por caso ({self.u_forca})"))
        self.resumo = QTableWidget(0, 5)
        self.resumo.setObjectName("resumoSomatorio")
        self.resumo.setHorizontalHeaderLabels(["Planta", *(ROTULO_CASO[c] for c in som.CASOS), "Total"])
        self.resumo.verticalHeader().hide()
        self.resumo.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.resumo.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.resumo.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.resumo.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        coluna.addWidget(self.resumo, 2)
        linha = QHBoxLayout()
        linha.addWidget(QLabel("Parcelas de"))
        self.planta = QComboBox()
        self.planta.setObjectName("plantaSomatorio")
        for inst in edificio.instancias():
            self.planta.addItem(rotulo_da_ocorrencia(edificio, inst), (inst.pavimento_id, inst.indice))
        linha.addWidget(self.planta, 1)
        coluna.addLayout(linha)
        self.parcelas = QTableWidget(0, 6)
        self.parcelas.setObjectName("parcelasSomatorio")
        self.parcelas.setHorizontalHeaderLabels(["Caso", "Elemento", "Descrição", "Intensidade", "Medida",
                                                 f"Total ({self.u_forca})"])
        self.parcelas.verticalHeader().hide()
        self.parcelas.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.parcelas.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.parcelas.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        coluna.addWidget(self.parcelas, 3)
        self.avisos = QLabel()
        self.avisos.setObjectName("avisosSomatorio")
        self.avisos.setWordWrap(True)
        coluna.addWidget(self.avisos)
        botoes = QHBoxLayout()
        botoes.addStretch(1)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.accept)
        botoes.addWidget(fechar)
        coluna.addLayout(botoes)
        self.planta.currentIndexChanged.connect(lambda *_: self._mostrar_parcelas())
        self.resumo.currentCellChanged.connect(self._linha_do_resumo)
        self._montar_resumo()
        inicial = next((k for k in range(self.planta.count())     # a primeira planta com cargas
                        if self.somatorios.get(self.planta.itemData(k)) and
                        self.somatorios[self.planta.itemData(k)].parcelas), 0)
        self.resumo.setCurrentCell(inicial, 0)
        self.planta.setCurrentIndex(inicial)
        self._mostrar_parcelas()

    # --- números --------------------------------------------------------------------------------------
    def forca(self, valor_kn: float) -> float:
        return de_interna(valor_kn, "forca", self.u_forca)

    def totais_do_edificio(self) -> dict[str, float] | None:
        """Soma das ocorrências; None se alguma não tem somatório (carga inválida), para não mostrar total parcial."""
        if self.erros:
            return None
        return {c: sum(s.total(c) for s in self.somatorios.values()) for c in som.CASOS}

    # --- tela -----------------------------------------------------------------------------------------
    def _montar_resumo(self) -> None:
        linhas = [(rotulo_da_ocorrencia(self.edificio, i), self.somatorios.get((i.pavimento_id, i.indice)),
                   self.erros.get((i.pavimento_id, i.indice))) for i in self.edificio.instancias()]
        self.resumo.setRowCount(len(linhas) + 1)
        for r, (rotulo, s, erro) in enumerate(linhas):
            valores = [s.total(c) for c in som.CASOS] if s is not None else None
            self._preencher(r, rotulo, valores, erro)
        # com alguma planta sem somatório (carga inválida), o total do edifício seria parcial: não aparece
        falhas = "; ".join(self.erros.values()) or None
        tot = None if falhas else self.totais_do_edificio()
        self._preencher(len(linhas), "Edifício", [tot[c] for c in som.CASOS] if tot else None,
                        f"incompleto: {falhas}" if falhas else None, negrito=True)

    def _preencher(self, r, rotulo, valores, erro, negrito=False) -> None:
        textos = [rotulo] + ([formatar_numero(self.forca(v), 2) for v in valores]
                             + [formatar_numero(self.forca(sum(valores)), 2)] if valores is not None
                             else ["—"] * 4)
        for k, texto in enumerate(textos):
            item = QTableWidgetItem(texto)
            if k:
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if erro:
                item.setToolTip(erro)
            if negrito:
                fonte = item.font()
                fonte.setBold(True)
                item.setFont(fonte)
            self.resumo.setItem(r, k, item)

    def _linha_do_resumo(self, linha, *_):
        if 0 <= linha < self.planta.count():
            self.planta.setCurrentIndex(linha)

    def _mostrar_parcelas(self) -> None:
        chave = self.planta.currentData()
        s = self.somatorios.get(chave) if chave else None
        parcelas = sorted(s.parcelas if s is not None else [],     # por caso e pelo nome (P2 antes de P10)
                          key=lambda p: (som.CASOS.index(p.caso), _natural(p.nome)))
        self.parcelas.setRowCount(len(parcelas))
        for r, p in enumerate(parcelas):
            intensidade, medida = self._intensidade(p)
            textos = (ROTULO_CASO[p.caso], p.nome, p.descricao, intensidade, medida,
                      formatar_numero(self.forca(p.total), 3))
            for k, texto in enumerate(textos):
                item = QTableWidgetItem(texto)
                if k >= 3:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.parcelas.setItem(r, k, item)
        avisos = list(s.avisos) if s is not None else []
        if chave in self.erros:
            avisos.insert(0, self.erros[chave])
        elif self.erros:
            avisos.insert(0, f"{len(self.erros)} planta(s) sem somatório por carga inválida; o total do edifício "
                             "fica incompleto")
        self.avisos.setText("Avisos: " + " • ".join(avisos) if avisos else "")

    def _intensidade(self, p) -> tuple[str, str]:
        """Peso próprio: γ e o volume; carga de laje: kN/m² e a área; de viga ou linear na laje (K.4d): kN/m e o
        comprimento (no perfil)."""
        if p.caso == "PP":
            u = unidade_de_apresentacao("peso_especifico", self.perfil)
            return (f"{formatar_numero(de_interna(p.intensidade, 'peso_especifico', u), 2)} {u}",
                    f"{formatar_numero(p.medida, 4)} m³")
        laje = any(p.elemento_id == x.id for pav in self.edificio.pavimentos for x in pav.lajes)
        laje = laje and not getattr(p, "parte", "")       # K.4d: carga linear na laje é kN/m × m
        grandeza, medida = ("pressao", "m²") if laje else ("forca_por_comprimento", "m")
        u = unidade_de_apresentacao(grandeza, self.perfil)
        return (f"{formatar_numero(de_interna(p.intensidade, grandeza, u), 3)} {u}",
                f"{formatar_numero(p.medida, 3)} {medida}")
