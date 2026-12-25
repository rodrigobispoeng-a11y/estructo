"""Capturas da barra por elementos finitos (MET.24b). Uso: xvfb-run -a -s "-screen 0 1920x1200x24" python tools/bench/capturar_met24.py PASTA"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from estructo.aco import barra_carregada as bc
from estructo_ui.tema.qt import aplicar_tema

CASOS = {"vs": bc.DadosBarra(nome="V1", perfil="VS 400 × 53", vao=6.0, travamentos=1, permanente=bc.Carga(q=12.0), variavel=bc.Carga(q=14.0)),
         "u": bc.DadosBarra(nome="P1", perfil="Ue 200 × 75 × 25 × 2,65", aco="NBR 6650 CF-30", vao=3.0, permanente=bc.Carga(q=1.2), variavel=bc.Carga(q=2.0))}


def main(pasta: str, caso: str = "vs") -> None:
    app = QApplication(sys.argv)
    aplicar_tema(app)
    from estructo_ui.janelas import perfil_elementos_finitos as pj
    j = pj.JanelaPerfilMEF(CASOS[caso])
    j.show()
    j.resize(1600, 960)
    app.processEvents()

    def foto(nome: str) -> None:
        app.processEvents()
        j.vista.enquadrar()
        for _ in range(5):
            app.processEvents()
        j.screen().grabWindow(0, j.x(), j.y(), j.width(), j.height()).save(str(Path(pasta) / f"MET.24b-{caso}-{nome}.png"))
    foto("modelo")
    if not j.calcular():
        raise SystemExit(j.estado.texto() if hasattr(j.estado, "texto") else "não calculou")
    for _, chave, _ in pj.VISTAS:
        j.ver(chave)
        j.abas.setCurrentIndex({pj.FLAMBAGEM: 1, pj.PLASTICA: 2 if j.soldado else 0}.get(chave, 0))
        foto(chave)
    print(j.exportador.exportar_pdf(str(Path(pasta) / f"MET.24b-{caso}-memorial.pdf")))
    j.close()
    if caso == "vs":
        from estructo_ui.janelas.calculadora_perfil_metalico import (
            CalculadoraPerfilMetalico,
        )
        c = CalculadoraPerfilMetalico()
        c.show()
        for _ in range(5):
            app.processEvents()
        c.grab().save(str(Path(pasta) / "MET.24b-calculadora.png"))


if __name__ == "__main__":
    main(*sys.argv[1:])
