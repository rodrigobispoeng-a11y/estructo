"""Capturas da MET.22h (o corte da ponta típica e o nome dos suportes de terça no 3D da tela):
QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met22h.py <pasta>."""
from __future__ import annotations

import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(pasta: str) -> None:
    from capturar_met9m import montar
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_macros_de_ligacao_met28 import galpao
    from test_macros_de_ligacao_met28c import inclinar
    from test_suporte_da_longarina_met9q import _lancar
    from test_suporte_da_longarina_met9q import galpao as galpao_das_longarinas

    from estructo.cena3d import Camera
    app = QApplication.instance() or QApplication([])
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)

    def esperar(condicao, limite: float = 60.0) -> None:
        t = time.perf_counter()
        while not condicao() and time.perf_counter() - t < limite:
            laco = QEventLoop()
            QTimer.singleShot(10, laco.quit)
            laco.exec()

    g = galpao()
    inclinar(g, g.v1, 0.5)
    p2, e2 = galpao_das_longarinas()
    _lancar(p2, e2)
    # (nome, projeto, os nomes dos nós, alvo e de onde se olha, meia altura da vista em m)
    for nome, p, nomes, alvo, de, meia in (
            ("corte", g.projeto, False, (6.0, 0.0, None), (0.5, -1.6, 0.9), 0.12),
            ("tercas", montar(True)[0], True, None, (0.9, -1.4, 0.7), None),
            ("longarinas", p2, True, (0.0, 0.0, 2.8), (-1.6, -2.0, 0.7), 1.3)):
        j = JanelaPrincipal()
        j.resize(1680, 940)
        j.show()
        j.definir_projeto(p)
        j.definir_arranjo("Planta e 3D")
        j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
        v = j.vista_principal.vista3d
        esperar(lambda v=v: not v.cena.carga_pendente() and v.cena.por_elemento)
        j.pecas_exatas.alternar("pecas", True)
        esperar(lambda v=v: v.cena.detalhe is not None)
        j.pecas_exatas.alternar("nomes", nomes)
        if nome == "corte":
            s = v.cena.por_elemento[g.v1.id][0]
            alvo = (*alvo[:2], (s.z0 + s.z1) / 2)
            v.selecionar([g.p2.id])                      # sem o pilar, para ver as pontas
            v.ocultar_selecao()
        if alvo is None:
            r = min(v.cena.detalhe.rotulos, key=lambda r: abs(r.ponto[1] - 6.0), default=None)
            alvo, meia = ((r.ponto[0], r.ponto[1], 4.75), 0.55) if r is not None else ((0.0, 0.0, 6.0), 3.0)
        v.renderer.definir_camera(Camera(alvo=alvo, posicao=tuple(a + 3 * meia * d for a, d in zip(alvo, de)), escala_ortogonal=meia))
        v.desenhar()
        QTest.qWait(1200)
        v.desenhar_agora()
        QTest.qWait(300)
        app.primaryScreen().grabWindow(v.winId()).save(str(saida / f"met22h-{nome}.png"))
        j.hide()


if __name__ == "__main__":
    main(*sys.argv[1:])
