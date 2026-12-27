"""Capturas da MET.31 (Exportar para CNC): python tools/bench/capturar_met31.py <pasta> [projeto.estructo]

Sem projeto, o galpão da MET.25. Com `QT_SCALE_FACTOR=2`, na resolução das capturas para revisão."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(pasta: str, arquivo_projeto: str = "", mostrar=("PL2", "CH2", "VG1")) -> None:
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.janelas.exportar_cnc import JanelaExportarCNC
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    if arquivo_projeto:
        from estructo.modelo import arquivo
        p = arquivo.abrir(arquivo_projeto)
        e = p.edificios[0]
    else:
        from capturar_met25 import montar
        p, e = montar()[:2]
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    j = JanelaExportarCNC(p, e, "C:/Obras/Galpão/CNC")
    j.resize(1320, 860)
    j.show()
    for k, marca in enumerate(mostrar, 1):
        r = next((r for r, x in enumerate(j.linhas) if x.marca == marca), None)
        if r is None:
            continue
        j.tabela.setCurrentCell(r, 0)
        for _ in range(4):
            app.processEvents()
        j.grab().save(str(saida / f"met31-{k}-{marca}.png"))


if __name__ == "__main__":
    main(*sys.argv[1:3], *([tuple(sys.argv[3:])] if len(sys.argv) > 3 else []))
