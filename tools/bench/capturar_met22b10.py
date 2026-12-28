"""Capturas da MET.22b10 (o rasgo do tubo no 3D), com a chapa de nó e sem ela.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1700x950x24" python tools/bench/capturar_met22b10.py <pasta de saída>"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_rasgos_do_tubo_met22b10 import _lancado

    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.janela import JanelaVista3D
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    for nome, perfil in (("redondo", None), ("quadrado", "TQ 90 × 2,65")):
        for com_chapa in (True, False):
            _p, e, tubo = _lancado(perfil)
            x, = e.ligacoes_metalicas
            _i, a, b, n, _w = x.rasgos[0]
            e.barras_metalicas = [tubo]                      # só o nó, para nada tapar o rasgo
            for pav in e.pavimentos:
                pav.vigas = []
            if not com_chapa:
                e.chapas_metalicas, e.soldas_metalicas, e.pilares = [], [], []
            j = JanelaVista3D(e)
            j.resize(1600, 860)
            j.show()
            QTest.qWait(900)
            ren = j.vista.renderer.ren
            camera, alvo = ren.GetActiveCamera(), [(p + q) / 2 for p, q in zip(a, b)]
            camera.SetFocalPoint(*alvo)
            lado = -1.0 if n[1] > 0 else 1.0
            fora = [p - q for p, q in zip(a, b)]
            camera.SetPosition(*(c + 0.7 * lado * k + 2.0 * f + s for c, k, f, s in zip(alvo, n, fora, (0.0, 0.0, 0.55))))
            camera.SetViewUp(0.0, 0.0, 1.0)
            camera.SetParallelScale(0.28)
            ren.ResetCameraClippingRange()
            j.vista.desenhar_agora()
            QTest.qWait(400)
            app.primaryScreen().grabWindow(0).copy(j.frameGeometry()).copy(310, 60, 1290, 790).save(str(saida / f"met22b10-{nome}-{'com' if com_chapa else 'sem'}-chapa.png"))
            j.close()


if __name__ == "__main__":
    main(sys.argv[1])
