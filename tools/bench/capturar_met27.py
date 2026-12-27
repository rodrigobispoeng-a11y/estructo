"""Capturas da MET.27 (rótulos dos perfis e propriedades na vista de trabalho): xvfb-run -a -s "-screen 0 1760x1000x24" python
tools/bench/capturar_met27.py <pasta>."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(pasta: str) -> None:
    from capturar_met25 import montar
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    p, _e, _h, _v = montar()
    j = JanelaPrincipal()
    j.definir_projeto(p)
    e = j.projeto.edificios[0]
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1680, 940)
    vista.usar(qd.SELECIONAR)

    def foto(nome: str) -> None:
        QTest.qWait(1200)
        app.primaryScreen().grabWindow(vista.winId()).save(str(saida / f"met27-{nome}.png"))
    vista.acao_rotulos.setChecked(True)
    vista._peca_clicada(e.pilares[0].id, False)  # noqa: SLF001
    foto("com-rotulos")
    vista.acao_rotulos.setChecked(False)
    foto("sem-rotulos")
    vista._peca_clicada(e.chapas_metalicas[0].id, False)  # noqa: SLF001
    foto("chapa")
    vista.abrir_3d()
    viga = next(v for pav in e.pavimentos for v in pav.vigas)
    vista._peca_clicada_3d(viga.id, False)  # noqa: SLF001
    foto("3d-viga")


if __name__ == "__main__":
    main(sys.argv[1])
