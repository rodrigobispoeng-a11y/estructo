"""Capturas da MET.25n (viga com mísula na alma do pilar).

As telas do 3D: QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met25n.py <pasta>
A aba «Soldas» e a prancha: QT_QPA_PLATFORM=offscreen python tools/bench/capturar_met25n.py <pasta> soldas|prancha"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]
VALORES = {"misula_h": 200.0, "misula_l": 700.0, "misula_tf": 12.5, "perna_misula": 10.0, "perna": 8.0, "t_enrijecedor": 16.0, "perna_enrijecedor": 8.0}


def montar(com_misula: bool = True):
    """Um pórtico de 8 m com as almas dos pilares viradas para a viga: P1 com enrijecedores atrás da alma, P2 sem."""
    from test_joelho_e_cumeeira_as4h import portico

    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    g = portico()
    for nome in ("barras_metalicas", "chapas_metalicas", "soldas_metalicas", "parafusos_metalicos", "ligacoes_metalicas"):
        getattr(g.e, nome).clear()
    pilares = [bm.BarraMetalica(n, inicio=(x, 50.0, 0.0), fim=(x, 50.0, 4.2), perfil="HP 250 × 62,0", funcao=bm.PILAR) for n, x in (("P1", 0.0), ("P2", 8.0))]
    for p in pilares:
        p.angulo = bm.giro_para(p.inicio, p.fim, (0.0, 1.0, 0.0))
    viga = bm.BarraMetalica("V1", inicio=(0.0, 50.0, 3.5), fim=(8.0, 50.0, 3.5), perfil="W 310 × 38,7", funcao="Viga", carga_permanente=20.5)
    g.e.barras_metalicas += [*pilares, viga]
    h = cm.Historico(g.projeto)
    for p, atras in zip(pilares, (True, False)):
        v = {**VALORES, "atras": atras, "misula": lgm.MISULA_EMBAIXO if com_misula else lgm.SEM_MISULA}
        h.executar(lgm.lancar(g.e, gl.candidatas(g.e, lgm.VIGA_SOLDADA, [p.id, viga.id], v)))
    return g


def no_3d(pasta: Path) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QScrollArea

    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    j = JanelaPrincipal()
    j.definir_projeto(montar(False).projeto)
    e = j.projeto.edificios[0]
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1740, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    x = e.ligacoes_metalicas[0]

    def perto(ponto, escala: float, giro: float, altura: float) -> None:
        q = vista.quadro_3d
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = ponto, escala

    def foto(nome: str) -> None:
        QTest.qWait(700)
        app.primaryScreen().grabWindow(vista.winId()).save(str(pasta / f"met25n-{nome}.png"))

    perto((0.35, 50.0, 3.45), 800.0, 300.0, 15.0)
    vista.usar(qd.SELECIONAR)
    vista._mostrar_ligacao(x)  # noqa: SLF001
    campo = vista.painel_ligacao.campos["misula"]
    campo.setCurrentText(lgm.MISULA_EMBAIXO)
    campo.textActivated.emit(lgm.MISULA_EMBAIXO)
    campo.activated.emit(campo.currentIndex())
    area = next(w for w in vista.painel_ligacao.findChildren(QScrollArea))
    area.ensureWidgetVisible(campo, 0, 350)
    foto("1-painel")
    assert vista.aplicar_ligacao(), vista.statusBar().currentMessage()
    vista.usar(qd.SELECIONAR)
    vista._peca_clicada_3d("", False)  # noqa: SLF001
    foto("2-no-3d")
    perto((0.35, 50.0, 3.45), 800.0, 270.0, 0.0)
    foto("3-de-lado")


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
        for pilar in ("P1", "P2"):
            if "MM1" in texto and pilar in texto:
                t.selectRow(r)
                for _ in range(8):
                    app.processEvents()
                j.grab().save(str(pasta / f"met25n-soldas-{pilar}.png"))


if __name__ == "__main__":
    Path(sys.argv[1]).mkdir(parents=True, exist_ok=True)
    if sys.argv[2:] == ["prancha"]:
        import capturar_met25m
        capturar_met25m.montar = lambda _bisel: montar()
        capturar_met25m.prancha(Path(sys.argv[1]))
    else:
        (soldas if sys.argv[2:] == ["soldas"] else no_3d)(Path(sys.argv[1]))
