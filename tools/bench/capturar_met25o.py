"""Capturas da MET.25o (viga sem mísula na alma do pilar), no pórtico da MET.25n: P1 com enrijecedores atrás da alma, P2 sem.

A aba «Soldas»: QT_QPA_PLATFORM=offscreen python tools/bench/capturar_met25o.py <pasta>"""
from __future__ import annotations

import sys
from pathlib import Path

import capturar_met25n as base

CARGA = 12.0                     # kN/m na viga


def main(pasta: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from estructo_ui.janelas.pecas_soldadas import JanelaPecasEConjuntos
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    g = base.montar(False)
    next(b for b in g.e.barras_metalicas if b.nome == "V1").carga_permanente = CARGA
    j = JanelaPecasEConjuntos(g.projeto, g.e, lambda d: False)
    j.abas.setCurrentIndex(1)
    assert j.verificar(), j.nota.text()
    j.resize(1500, 900)
    j.show()
    t = j.tabela
    for r in range(t.rowCount()):
        texto = " ".join(t.item(r, c).text() for c in range(t.columnCount()) if t.item(r, c))
        print(texto)
        for pilar in ("P1", "P2"):
            if "V1" in texto and pilar in texto and "EN" not in texto:
                t.selectRow(r)
                for _ in range(8):
                    app.processEvents()
                j.grab().save(str(pasta / f"met25o-soldas-{pilar}.png"))


if __name__ == "__main__":
    Path(sys.argv[1]).mkdir(parents=True, exist_ok=True)
    main(Path(sys.argv[1]))
