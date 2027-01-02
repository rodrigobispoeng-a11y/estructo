"""AS.2z5: a janela «Gerar detalhamento» com as caixas dos tipos de detalhe, no galpão da AS.9a com calha no beiral e um piso de steel deck.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1400x1200x24" python tools/bench/capturar_as2z5.py <saida.png>
As folhas dele: python tools/bench/capturar_as2z.py <saida.pdf> as2z5"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]


def galpao():
    from estructo.modelo import conjuntos_metalicos as cj
    from tests.test_macros_metalicas_met20d import _por
    from tools.bench.capturar_as9a import galpao as sem_calha
    p, e = sem_calha()
    telha = next(c for c in e.conjuntos_metalicos if c.tipo == cj.COBRIR)
    base = list(telha.base)
    e.conjuntos_metalicos.remove(telha)
    _por(e, cj.COBRIR, base=base, calha=cj.RETANGULAR)
    return p, e


def main(saida: str) -> None:
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import metalica_desenho as md
    from estructo_ui.janelas.gerar_detalhamento import JanelaGerarDetalhamento
    from estructo_ui.janelas.gerar_metalica import EscolhaMetalica
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    p, e = galpao()
    w = JanelaGerarDetalhamento(e, None, EscolhaMetalica(e, md.montar(e, p.criterios), p.criterios_pranchas))
    w.marcar({"metalicas"})
    w.metalica.tipos[md.DE_CALHAS].click()
    w.metalica.tipos[md.DE_PAREDES].click()
    w.show()
    for _ in range(30):
        app.processEvents()
    w.grab().save(saida)
    print(w.size(), list(w.metalica.tipos))


if __name__ == "__main__":
    main(*sys.argv[1:])
