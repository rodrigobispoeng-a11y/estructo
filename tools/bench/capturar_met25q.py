"""Capturas da MET.25q (viga por chapa de topo soldada na alma do pilar), no pórtico da MET.25n: P1 com enrijecedores atrás da alma, P2 sem.

A aba «Soldas»: QT_QPA_PLATFORM=offscreen python tools/bench/capturar_met25q.py <pasta>
O nó no 3D: QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met25q.py <pasta> 3d"""
from __future__ import annotations

import sys
from pathlib import Path

import capturar_met25n as base

CARGA = 13.0                     # kN/m na viga
VALORES = {"uniao": "Soldada", "espessura": 12.5, "perna": 8.0, "perna_apoio": 10.0, "t_enrijecedor": 16.0, "perna_enrijecedor": 8.0}


def montar():
    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    g = base.montar(False)
    for nome in ("chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    *pilares, viga = g.e.barras_metalicas
    viga.carga_permanente = CARGA
    h = cm.Historico(g.projeto)
    for p, atras in zip(pilares, (True, False)):
        h.executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.TOPO, [p.id, viga.id], {**VALORES, "atras": atras})))
    return g


def soldas(pasta: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from estructo_ui.janelas.pecas_soldadas import JanelaPecasEConjuntos
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    g = montar()
    j = JanelaPecasEConjuntos(g.projeto, g.e, lambda d: False)
    j.abas.setCurrentIndex(1)
    assert j.verificar(), j.nota.text()
    j.resize(1500, 900)
    j.show()
    t = j.tabela
    for r in range(t.rowCount()):
        texto = " ".join(t.item(r, c).text() for c in range(t.columnCount()) if t.item(r, c))
        print(texto)
        for k, pilar in ((1, "P1"), (2, "P2")):
            if pilar in texto and f"CT{k}.CH" in texto:
                t.selectRow(r)
                for _ in range(8):
                    app.processEvents()
                j.grab().save(str(pasta / f"met25q-soldas-{pilar}.png"))


def no_3d(pasta: Path) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    j = JanelaPrincipal()
    j.definir_projeto(montar().projeto)
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1740, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    q = vista.quadro_3d
    q.olhar(230.0, 20.0)
    q.grab()
    q._ajustar = False  # noqa: SLF001
    q.camera.alvo, q.camera.escala = (0.1, 50.0, 3.5), 900.0
    q.update()
    QTest.qWait(900)
    app.primaryScreen().grabWindow(vista.winId()).save(str(pasta / "met25q-no-3d.png"))
    vista.usar(lgm.TOPO)
    painel = vista.painel_ligacao
    painel._escrever({**painel.valores(), **VALORES, "atras": True})  # noqa: SLF001
    QTest.qWait(600)
    app.primaryScreen().grabWindow(vista.winId()).save(str(pasta / "met25q-macro.png"))


if __name__ == "__main__":
    Path(sys.argv[1]).mkdir(parents=True, exist_ok=True)
    (no_3d if sys.argv[2:] == ["3d"] else soldas)(Path(sys.argv[1]))
