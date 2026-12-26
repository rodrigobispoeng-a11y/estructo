"""Capturas da MET.9f na calculadora «Perfil metálico»: parafusos do transpasse, força axial e terça da cumeeira.
Uso: QT_QPA_PLATFORM=offscreen python tools/bench/capturar_met9f.py PASTA"""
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
    for i, q in enumerate(("0,02", "0,05", "-0,10")):
        c.acoes.setItem(i, 0, QTableWidgetItem(q))
    c.acoes.setItem(2, 3, QTableWidgetItem("0,80"))
    c.corrente_tercas.setValue(6)
    c.espacamento_tercas.setValue(1.5)
    c.carga_cumeeira.setValue(50)
    c.escora.setCurrentIndex(c.escora.findData("TC 42,20 × 2,00"))
    c.calcular()
    c.resize(1600, 1000)
    c.show()

    def foto(nome: str, visiveis: tuple[str, ...]) -> None:
        for s, w in c.secoes.items():
            w.setVisible(s in visiveis)
        app.processEvents()
        c.grab().save(str(Path(pasta) / nome))
    foto("met-9f-parafusos.png", ("Continuidade", "Parafusos"))
    c.secoes["Terça"].botao.setChecked(True)
    nomes = [v.nome for v in c.resultado.verificacoes]
    c.abrir_conta(nomes.index("Parafusos do transpasse"))
    foto("met-9f-conta-parafuso.png", ("Terça", "Ações"))
    c.abrir_conta(nomes.index("Terça da cumeeira"))
    foto("met-9f-conta-cumeeira.png", ("Terça", "Ações"))


if __name__ == "__main__":
    main(sys.argv[1])
