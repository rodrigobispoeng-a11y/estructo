"""IU.RM2: a ribbon da vista de trabalho, uma foto por aba e por largura de janela.

xvfb-run -a -s "-screen 0 2000x1100x24" python tools/bench/capturar_iu_rm2.py <pasta de saída> [largura ...]"""
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(saida: Path, larguras) -> None:
    from PySide6.QtCore import QSettings
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_macros_de_ligacao_met28 import galpao

    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    saida.mkdir(parents=True, exist_ok=True)
    for tema in ("escuro", "claro"):
        aplicar_tema(app, tema)
        j = JanelaPrincipal(QSettings(tempfile.mktemp(), QSettings.Format.IniFormat))
        j.definir_projeto(galpao().projeto)
        v = j.abrir_vista_de_trabalho()
        v.abrir_3d()
        for largura in larguras if tema == "escuro" else larguras[-1:]:
            v.resize(largura, 900)
            fita = getattr(v, "fita", None)                        # sem ela: a janela de antes
            for k in range(fita.count() if fita is not None else 1):
                if fita is not None:
                    fita.setCurrentIndex(k)
                QTest.qWait(250)
                v.grab().save(str(saida / f"{tema}-{largura}-{k + 1}.png"))
        v.close()
        j.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]), [int(x) for x in sys.argv[2:]] or [1280, 1536, 1920])
