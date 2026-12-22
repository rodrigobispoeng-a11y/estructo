"""Preços dos materiais direto na janela de Relatórios (pedido do Eng. Rodrigo, 29/11/2026: «na aba de relatórios,
permita de forma fácil cadastrar os preços dos materiais»).

Os preços são os critérios «Custo estimado» (`estructo.criterios`, categoria Custo estimado): este diálogo só mostra os
seus campos juntos e grava pelo mesmo caminho da Central de critérios (`SubstituirCriterios`, com desfazer), no escopo
escolhido: o edifício ou o escritório. Sem Qt no domínio: a lista nova de critérios sai de `criterios_com_precos`.
"""
from __future__ import annotations

import copy
import datetime

from PySide6.QtCore import QLocale
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QLabel,
                               QVBoxLayout, QWidget)

from estructo import criterios as cr
from estructo.modelo import Criterio

# (chave do critério, rótulo curto, unidade), na ordem dos «Preços cadastrados» do TQS
PRECOS = (("custo_concreto", "Concreto", "R$/m³"), ("custo_forma", "Fôrma", "R$/m²"),
          ("custo_aco", "Aço (CA-50/CA-60)", "R$/kg"), ("custo_cordoalha", "Aço de protensão (cordoalha)", "R$/kg"),
          ("custo_ancoragem_ativa", "Ancoragem ativa", "R$/unidade"),
          ("custo_ancoragem_passiva", "Ancoragem passiva", "R$/unidade"),
          ("custo_forma_nervura", "Fôrma ou enchimento de nervura", "R$/unidade"))
# R.6c (05/12/2026): fatores de carbono incorporado (critérios «Carbono incorporado»; padrão = hipótese D-1130), no mesmo
# diálogo, como os preços cadastrados do RESDES do TQS
CARBONO = (("carbono_concreto_ate_c32", "Concreto até C32", "kgCO2e/m³"),
           ("carbono_concreto_acima_c32", "Concreto acima de C32", "kgCO2e/m³"),
           ("carbono_aco", "Aço (CA-50/CA-60)", "kgCO2e/kg"),
           ("carbono_cordoalha", "Aço de protensão (cordoalha)", "kgCO2e/kg"))
ESCOPOS = (("edifício", "Só este edifício"), ("escritório", "Escritório (padrão dos projetos)"))


def valores_efetivos(projeto, edificio) -> dict:
    sob = getattr(projeto, "criterios", ()) or ()
    norma = getattr(edificio, "norma", "")
    return {k: float(cr.valor_efetivo(k, sob, norma, edificio=getattr(edificio, "id", None)).valor)
            for k, _r, _u in PRECOS + CARBONO}


def criterios_com_precos(projeto, edificio, precos: dict, escopo: str, autor: str = "", data: str = "") -> list:
    """Os critérios do projeto com os preços gravados no escopo: substitui a sobrescrita do mesmo critério no mesmo
    escopo e alvo e acrescenta as que faltam. No escopo do edifício, preço igual ao do escritório não vira
    sobrescrita."""
    alvo = getattr(edificio, "id", "") if escopo == "edifício" else ""
    novos = [copy.deepcopy(c) for c in (projeto.criterios or [])
             if not (c.chave in precos and c.escopo == escopo and (c.alvo or "") == alvo)]
    base = {}
    if escopo == "edifício":
        norma = getattr(edificio, "norma", "")
        base = {k: float(cr.valor_efetivo(k, novos, norma).valor) for k in precos}
    for k, v in precos.items():
        if escopo == "edifício" and abs(base[k] - float(v)) < 1e-9:
            continue
        novos.append(Criterio(k, float(v), escopo=escopo, alvo=alvo, autor=autor, data=data))
    return novos


class DialogoPrecos(QDialog):
    def __init__(self, projeto, edificio, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("dialogoPrecos")
        self.setWindowTitle("Preços dos materiais")
        self.projeto, self.edificio = projeto, edificio
        col = QVBoxLayout(self)
        nota = QLabel("Preços para o custo estimado dos relatórios (material e mão de obra). Os de fábrica são "
                      "hipótese de partida: troque pela cotação do escritório.")
        nota.setWordWrap(True)
        col.addWidget(nota)
        form = QFormLayout()
        self.campos: dict[str, QDoubleSpinBox] = {}
        atuais = valores_efetivos(projeto, edificio)
        for k, rot, unid in PRECOS + CARBONO:
            if k == CARBONO[0][0]:
                titulo = QLabel("<b>Carbono incorporado (A1–A3)</b> — fatores de fábrica: hipótese (ICE v3.0); "
                                "troque pelos da base Sidac ou da DAP do fornecedor.")
                titulo.setWordWrap(True)
                form.addRow(titulo)
            s = QDoubleSpinBox()
            s.setObjectName(f"preco_{k}")
            s.setRange(0.0, 100000.0)
            s.setDecimals(2 if unid != "kgCO2e/m³" else 1)
            s.setLocale(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
            s.setGroupSeparatorShown(True)
            s.setValue(atuais[k])
            form.addRow(f"{rot} ({unid})", s)
            self.campos[k] = s
        self.escopo = QComboBox()
        self.escopo.setObjectName("escopoPrecos")
        for chave, rot in ESCOPOS:
            self.escopo.addItem(rot, chave)
        form.addRow("Guardar em", self.escopo)
        col.addLayout(form)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Gravar")
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        col.addWidget(botoes)

    def precos(self) -> dict:
        return {k: s.value() for k, s in self.campos.items()}

    def criterios(self) -> list:
        autores = getattr(getattr(self.projeto, "obra", None), "autores", None) or [""]
        return criterios_com_precos(self.projeto, self.edificio, self.precos(), self.escopo.currentData(),
                                    autores[0], datetime.date.today().strftime("%d/%m/%Y"))
