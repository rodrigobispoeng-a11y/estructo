"""Capturas da AS.2o (nome da peça soldada do IFC): python tools/bench/capturar_as2o.py <pasta>, com QT_SCALE_FACTOR=2 para a mensagem. A treliça e a escada são
as dos testes da AS.2m."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str) -> None:
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_barras_do_ifc_as2i import _ler
    from test_ifc_advance_as2e import _Advance
    from test_ifc_pecas_soldadas_as2m import escada, trelica

    from estructo.modelo import Obra, Projeto
    from estructo_ui.janelas import listas_aco
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    a = _Advance()
    trelica(a)
    escada(a)
    with tempfile.TemporaryDirectory() as onde:
        e, _avisos = _ler(a, Path(onde))
    j = listas_aco.abrir(Projeto(obra=Obra("Exemplo"), edificios=[e]), e, lambda _d: True, None, (), None)
    j.resize(1180, 480)
    j.show()
    for _ in range(6):
        app.processEvents()
    j.grab().save(str(saida / "as2o-lista.png"))
    j.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
