"""Captura do caixão e da cantoneira dobrada na calculadora «Perfil metálico» (MET.9d). Uso: PYTHONPATH=. QT_QPA_PLATFORM=offscreen python tools/bench/capturar_met9d.py PASTA"""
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
    casos = (("caixao", "Pilar P1", "2Ue 200 × 75 × 20 × 2,00", 4.0, (("0,00", "3,0"), ("0,15", "4,0")), "Verificações"),
             ("cantoneira", "Diagonal D1", "Ld 60 × 60 × 3,00", 1.5, (("0,00", "0,25"), ("0,00", "0,35")), "Conta aberta"))
    for nome, barra, perfil, vao, acoes, aba in casos:
        c = CalculadoraPerfilMetalico(calcular_ao_abrir=False)
        c.nome.setText(barra)
        c.escolher_perfil(perfil)
        c.aco.setCurrentIndex(c.aco.findData("NBR 6650 CF-30"))
        c.vao.setValue(vao)
        c.travamentos.setValue(0)
        c.por_uma_aba.setChecked(nome == "cantoneira")
        for i, (q, n) in enumerate(acoes):
            c.acoes.setItem(i, 0, QTableWidgetItem(q))
            c.acoes.setItem(i, 3, QTableWidgetItem(n))
        c.calcular()
        c.resize(1600, 1000)
        c.show()
        if aba == "Conta aberta":
            c.abrir_conta([v.nome for v in c.resultado.verificacoes].index("Compressão"))
        app.processEvents()
        c.grab().save(str(Path(pasta) / f"met-9d-{nome}.png"))
        print(nome, c.resultado.critica.nome, round(c.resultado.critica.aproveitamento, 2), bc.massa(c.resultado.secao))


if __name__ == "__main__":
    main(sys.argv[1])
