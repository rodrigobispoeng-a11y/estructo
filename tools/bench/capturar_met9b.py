"""Captura da terça contínua na calculadora «Perfil metálico» (MET.9b) e com a corrente inclinada (MET.9c). Uso: QT_QPA_PLATFORM=offscreen python tools/bench/capturar_met9b.py PASTA"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication, QTableWidgetItem

from estructo.aco import barra_carregada as bc
from estructo_ui.tema.qt import aplicar_tema


def main(pasta: str) -> None:
    app = QApplication(sys.argv)
    aplicar_tema(app)
    from estructo_ui.janelas.calculadora_perfil_metalico import (
        CalculadoraPerfilMetalico,
    )
    c = CalculadoraPerfilMetalico(calcular_ao_abrir=False)
    c.nome.setText("Terça T1")
    c.familia.setCurrentText(bc.SOB_MEDIDA)
    c.esquema.setCurrentText(bc.CONTINUA)
    c.numero_vaos.setValue(5)
    c.espessura_extremo.setValue(2.25)
    c.mesa_contida.setChecked(True)
    c.inclinacao.setValue(6.0)
    c.succao_na_telha.setChecked(True)
    c.uso.setCurrentIndex(1)
    for i, q in enumerate(("0,02", "0,05", "-0,15")):
        c.acoes.setItem(i, 0, QTableWidgetItem(q))
    c.calcular()
    c.resize(1600, 1000)
    c.show()
    c.secoes["Perfil"].setVisible(False)                                       # a continuidade inteira na foto
    app.processEvents()
    c.grab().save(str(Path(pasta) / "met-9b-terca-continua.png"))
    c.abas.setCurrentWidget(c.reacoes)
    app.processEvents()
    c.abas.grab().save(str(Path(pasta) / "met-9b-reacoes.png"))
    c.abas.setCurrentWidget(c.verificacoes)
    c.corrente_tercas.setValue(6)
    c.espacamento_tercas.setValue(1.5)
    c.escora.setCurrentIndex(c.escora.findData("TC 42,20 × 2,00"))
    c.calcular()
    for nome in ("Barra", "Continuidade"):
        c.secoes[nome].setVisible(False)
    c.secoes["Terça"].botao.setChecked(True)
    app.processEvents()
    c.grab().save(str(Path(pasta) / "met-9c-corrente-inclinada.png"))


if __name__ == "__main__":
    main(sys.argv[1])
