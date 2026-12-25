"""Capturas da placa de base na calculadora «Ligação metálica» (MET.14b), com o 3D composto na janela.

Uso: python tools/bench/capturar_placa_de_base.py <pasta de saída>. Sem tela (Linux): xvfb-run -a -s "-screen 0 1920x1200x24".
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from PySide6.QtCore import QPoint  # noqa: E402
from PySide6.QtGui import QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from estructo.aco import base_pilar as bp  # noqa: E402
from estructo.aco import ligacao_tipos as lt  # noqa: E402
from estructo_ui.janelas import calculadora_ligacao_metalica as cj  # noqa: E402
from estructo_ui.janelas import vista_ligacao as vl  # noqa: E402
from estructo_ui.tema import qt as tema  # noqa: E402


def main(saida: Path) -> None:
    app = QApplication([])
    tema.aplicar_tema(app)
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    c.resize(1680, 1000)
    c.show()

    def foto(nome: str) -> None:
        for _ in range(8):
            app.processEvents()
        q, v = c.grab(), c.vista.imagem()          # o grab não lê o quadro do OpenGL: a imagem da vista vai por cima
        p = QPainter(q)
        p.drawImage(c.vista.mapTo(c, QPoint(0, 0)), v)
        p.end()
        q.save(str(saida / f"{nome}.png"))

    def base(cortante: str) -> None:
        c.tipo.setCurrentIndex(c.tipo.findData(lt.BASE))
        c.cortante.setCurrentIndex(c.cortante.findData(cortante))
        c.atualizar_previa()

    base(bp.ATRITO)
    c.escolher_item(cj.CHUMBADORES)
    foto("met-14b-modelagem")
    if not c.calcular():
        raise SystemExit(c.erro.text())
    c.ver_forcas.setChecked(True)
    c.escolher(vl.CHUMBADORES, "B3")
    foto("met-14b-verificacao")
    c.ver(cj.VON_MISES)
    foto("met-14b-tensao")
    c.ver(cj.PRESSAO)
    foto("met-14b-pressao")
    c.exportador.exportar_pdf(str(saida / "met-14b-memorial.pdf"))
    base(bp.CHAVE)
    c.modos.setCurrentIndex(0)
    c.escolher_item(cj.CORTANTE)
    foto("met-14b-chave")
    os._exit(0)          # o OpenGL sem tela trava ao fechar


if __name__ == "__main__":
    main(Path(sys.argv[1]))
