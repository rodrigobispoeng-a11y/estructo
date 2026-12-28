"""As figuras da biblioteca de ligações (MET.38): cada modelo de `aplicacoes.catalogo_ligacoes`, montado pela macro dele e desenhado em 3D, com a ordem dos cliques.

xvfb-run -a python tools/figuras_das_ligacoes.py [id ...]          grava em estructo_ui/tema/ligacoes/<id>.png

Rodar de novo quando um modelo ou uma macro mudar de desenho.
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from estructo.aplicacoes import catalogo_ligacoes as ct  # noqa: E402
from estructo_ui.vista_trabalho.figura_da_ligacao import ALTURA, LARGURA, VEZES, desenhar  # noqa: E402

PASTA = RAIZ / "estructo_ui" / "tema" / "ligacoes"


def da_calculadora(modelos) -> None:
    """As das ligações que ainda não têm macro no 3D, tiradas da vista da calculadora."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    janela = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    janela.resize(1500, 900)
    janela.show()
    vista = janela.vista
    for m in modelos:
        janela.tipo.setCurrentIndex(janela.tipo.findData(m.calculadora))
        QTest.qWait(500)
        vista.mostrar_cargas([])
        vista.enquadrar()
        for r in vista.janela.GetRenderers():                 # o cubo de navegação
            for ator in r.GetActors2D():
                ator.VisibilityOff()
        vista.ren.GradientBackgroundOff()
        vista.ren.SetBackground(1.0, 1.0, 1.0)
        imagem = vista.imagem_do_memorial(LARGURA * VEZES, ALTURA * VEZES)
        w = imagem.width()
        h = round(w * ALTURA / LARGURA)
        imagem = imagem.copy(0, (imagem.height() - h) // 2, w, h)
        imagem.scaled(LARGURA * VEZES, ALTURA * VEZES, mode=Qt.TransformationMode.SmoothTransformation).save(str(PASTA / f"{m.id}.png"))
    janela.close()


def main(quais) -> None:
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    PASTA.mkdir(parents=True, exist_ok=True)
    for m in ct.MODELOS:
        if m.tipo and (not quais or m.id in quais):
            desenhar(m).convertToFormat(QImage.Format.Format_ARGB32).save(str(PASTA / f"{m.id}.png"))
    if so_calculadora := [m for m in ct.MODELOS if not m.tipo and (not quais or m.id in quais)]:
        da_calculadora(so_calculadora)


if __name__ == "__main__":
    main(sys.argv[1:])
