"""Capturas da barra por elementos finitos (MET.24b e MET.24c). Uso: xvfb-run -a -s "-screen 0 1920x1200x24" python tools/bench/capturar_met24.py PASTA [CASO]"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from estructo.aco import barra_carregada as bc
from estructo_ui.tema.qt import aplicar_tema

CASOS = {"vs": bc.DadosBarra(nome="V1", perfil="VS 400 × 53", vao=6.0, travamentos=1, permanente=bc.Carga(q=12.0), variavel=bc.Carga(q=14.0)),
         "u": bc.DadosBarra(nome="P1", perfil="Ue 200 × 75 × 25 × 2,65", aco="NBR 6650 CF-30", vao=3.0, permanente=bc.Carga(q=1.2), variavel=bc.Carga(q=2.0)),
         "2l": bc.DadosBarra(nome="D1", perfil='2L 3" × 1/4"', aco="ASTM A36", vao=2.5, travamentos=0, ligacoes=2, permanente=bc.Carga(n=60.0),
                             variavel=bc.Carga(n=80.0)),
         "caixao": bc.DadosBarra(nome="P2", perfil="2Ue 150 × 60 × 20 × 2,65", aco="NBR 6650 CF-30", vao=3.0, travamentos=0, permanente=bc.Carga(n=60.0),
                                 variavel=bc.Carga(q=3.0, qx=3.0, n=40.0)),
         "continua": bc.DadosBarra(nome="T1", perfil="Ze 200 × 75 × 20 × 2,00", aco="NBR 6650 CF-30", esquema=bc.CONTINUA, vao=6.0, travamentos=1,
                                   transpasses=(0.35, 0.35, 0.35), espessura_extremo=0.00265, permanente=bc.Carga(q=0.4), variavel=bc.Carga(q=1.5)),
         "enrugamento": bc.DadosBarra(nome="V2", perfil="Ue 200 × 75 × 20 × 2,00", aco="NBR 6650 CF-30", vao=1.5, travamentos=1, posicao_p=0.75, apoio=0.05,
                                      apoio_p=0.05, permanente=bc.Carga(p=3.0), variavel=bc.Carga(p=4.0))}


def main(pasta: str, caso: str = "vs") -> None:
    app = QApplication(sys.argv)
    aplicar_tema(app)
    from estructo_ui.janelas import perfil_elementos_finitos as pj
    j = pj.JanelaPerfilMEF(CASOS[caso])
    j.show()
    j.resize(1600, 960)
    app.processEvents()
    etapa = "MET.24b" if caso in ("vs", "u") else "MET.24c"

    def foto(nome: str) -> None:
        app.processEvents()
        j.vista.enquadrar()
        for _ in range(5):
            app.processEvents()
        j.screen().grabWindow(0, j.x(), j.y(), j.width(), j.height()).save(str(Path(pasta) / f"{etapa}-{caso}-{nome}.png"))
    foto("modelo")
    if not j.calcular():
        raise SystemExit(j.estado.texto() if hasattr(j.estado, "texto") else "não calculou")
    for _, chave, _ in pj.VISTAS:
        j.ver(chave)
        j.abas.setCurrentIndex({pj.FLAMBAGEM: 1, pj.PLASTICA: 2 if j.tem_solda else 0}.get(chave, 0))
        foto(chave)
    print(j.exportador.exportar_pdf(str(Path(pasta) / f"{etapa}-{caso}-memorial.pdf")))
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
