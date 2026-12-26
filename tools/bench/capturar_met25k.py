"""Captura da MET.25k (solda da mesa da mísula) na aba «Soldas» de «Peças e conjuntos»: QT_QPA_PLATFORM=offscreen python tools/bench/capturar_met25k.py <pasta>."""
from __future__ import annotations

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def capturar(pasta: Path) -> None:
    from capturar_met25i import montar
    from PySide6.QtWidgets import QApplication

    from estructo_ui.janelas.pecas_soldadas import JanelaPecasEConjuntos
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    g = montar()
    j = JanelaPecasEConjuntos(g.projeto, g.e, lambda d: False)
    j.abas.setCurrentIndex(1)
    assert j.verificar(), j.nota.text()
    j.resize(1500, 900)
    j.show()
    t = j.tabela
    for nome, com in (("pilar", "C1"), ("viga", "V1")):
        linha = next(r for r in range(t.rowCount()) if "JO1.MM1" in (texto := " ".join(t.item(r, c).text() for c in range(t.columnCount()) if t.item(r, c))) and com in texto)
        t.selectRow(linha)
        for _ in range(8):
            app.processEvents()
        j.grab().save(str(pasta / f"met25k-{nome}.png"))


if __name__ == "__main__":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    capturar(Path(sys.argv[1]))
