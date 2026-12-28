"""Capturas da MET.25f (alma dos pilares nos nós) depois do processamento global: python tools/bench/capturar_met25f.py <pasta>."""
from __future__ import annotations

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def montar():
    """O galpão da MET.25b com vigas mais curtas e carregadas em dois pilares: um nó que passa da alma e outro com chapa de reforço."""
    from capturar_met25b import montar as base
    from test_soldas_do_modelo_met25b import W, _ret, _soldar

    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import pecas_soldadas as ps
    g = base()
    for k, (nome, p) in enumerate((("B1", g.p1), ("B2", g.p2))):
        x, y = p.x, p.y
        lado = -1.0 if x < 3 else 1.0
        g.e.barras_metalicas.append(bm.BarraMetalica(nome, inicio=(x, y, 2.2), fim=(x + 2.0 * lado, y, 2.2), perfil=W, funcao="Viga de cobertura",
                                                     carga_permanente=70.0))
        if k:
            c = _ret("RA1", (x, y + 0.00525, 2.2), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.2246, 0.6, 9.5, ps.ATRAS)
            g.e.chapas_metalicas.append(c)
            _soldar(g, p.id, c.id, perna=6.0)
    return g


def capturar(pasta: Path, item: str = "met25f") -> None:
    from PySide6.QtGui import QTextCursor
    from PySide6.QtWidgets import QApplication, QTextBrowser

    from estructo import avisos as av
    from estructo import execucao_global as eg
    from estructo import relatorio_global as rg
    from estructo import relatorios_resultados as rr
    from estructo_ui.central_avisos import PainelCentral
    from estructo_ui.janelas.relatorio_global import JanelaRelatorioGlobal
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    g = montar()
    r = eg.executar(g.projeto, g.e, ("metalicas",), processos=1)
    j = JanelaRelatorioGlobal(rg.ocorrencias(g.e, r), contexto=rr.Contexto(g.e, r, projeto=g.projeto), inicio="perfis")
    j.resize(1300, 1000)
    central = PainelCentral()
    central.resize(1300, 460)
    central.mostrar(av.montar_central(g.projeto, g.e, {av.PERFIS_DE_ACO: r.metalicas}), {p.id: p.nome for p in g.e.pavimentos})
    for w, nome in ((j, "relatorio"), (central, "central")):
        w.show()
        for _ in range(8):
            app.processEvents()
        for t in w.findChildren(QTextBrowser):
            if t.isVisible() and t.find("Alma dos pilares nos nós"):
                t.moveCursor(QTextCursor.MoveOperation.StartOfBlock)
                t.verticalScrollBar().setValue(t.verticalScrollBar().value() + t.cursorRect().top() - 20)
        app.processEvents()
        w.grab().save(str(pasta / f"{item}-{nome}.png"))


if __name__ == "__main__":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    capturar(Path(sys.argv[1]))
