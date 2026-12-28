"""Capturas da MET.25j (macro da chapa de reforço da alma do pilar) e o GIF do uso. O relatório dos nós: python tools/bench/capturar_met25j.py <pasta>.

A macro no 3D: QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met25j.py <pasta> 3d"""
from __future__ import annotations

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def montar(reforcados=("P2", "P4")):
    """Dois pilares de alma fina com vigas dos dois lados e dois laminados com chapa de topo e enrijecedores; `reforcados`: os que já têm a chapa na alma."""
    from test_alma_do_pilar_met25f import _limpo, _pilar, _viga
    from test_macro_reforco_da_alma_met25j import VS, _fazer

    from estructo.modelo import ligacoes_modelo as lgm
    g = _limpo()
    for k in range(4):
        x = 5.0 * k
        p = _pilar(g, f"P{k + 1}", x, 0.0, 6.0, *((VS,) if k < 2 else ()))
        if k < 2:
            for nome, s in (("E", -1), ("D", 1)):
                _viga(g, f"V{k + 1}{nome}", (x, 0.0, 3.5), (x + 2.0 * s, 0.0, 3.5), 15.0)
        else:
            v = _viga(g, f"V{k + 1}", (x, 0.0, 3.5), (x + 1.5, 0.0, 3.5), 50.0)
            _fazer(g, lgm.TOPO, v, p)
        if p.nome in reforcados:
            _fazer(g, lgm.REFORCO, p)
    return g


def no_3d(pasta: Path) -> None:
    from PIL import Image
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    pasta.mkdir(parents=True, exist_ok=True)
    j = JanelaPrincipal()
    j.definir_projeto(montar(()).projeto)
    e = j.projeto.edificios[0]
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1740, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    pilar = {b.nome: b for b in e.barras_metalicas}
    quadros: list[tuple[Image.Image, int]] = []

    def perto(x: float, escala: float, giro: float, altura: float) -> None:
        q = vista.quadro_3d
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = (x, 0.0, 3.5), escala

    def foto(nome: str = "", ms: int = 1500) -> None:
        QTest.qWait(700)
        arquivo = pasta / (f"met25j-{nome}.png" if nome else "quadro.png")
        app.primaryScreen().grabWindow(vista.winId()).save(str(arquivo))
        quadros.append((Image.open(arquivo).convert("RGB").resize((1218, 672), Image.Resampling.LANCZOS), ms))
        if not nome:
            arquivo.unlink()

    def reforcar(p) -> None:
        vista.usar(lgm.REFORCO)
        foto()
        vista._peca_clicada_3d(p.id, False)  # noqa: SLF001

    perto(15.0, 620.0, 250.0, 28.0)
    foto("1-antes")
    reforcar(pilar["P4"])
    foto("2-painel", 2500)
    assert vista.aplicar_ligacao(), vista.statusBar().currentMessage()
    vista.usar(qd.SELECIONAR)
    vista._peca_clicada_3d("", False)  # noqa: SLF001
    foto("3-enrijecedores-na-chapa", 2500)
    for giro in (235.0, 220.0, 205.0, 190.0):
        perto(15.0, 620.0, giro, 28.0)
        foto(ms=350)
    perto(5.0, 480.0, 250.0, 22.0)
    foto()
    reforcar(pilar["P2"])
    foto(ms=2000)
    assert vista.aplicar_ligacao(), vista.statusBar().currentMessage()
    foto("4-alma-fina", 2500)
    paleta = [q.quantize(128, dither=Image.Dither.NONE) for q, _ in quadros]
    paleta[0].save(pasta / "met25j-uso.gif", save_all=True, append_images=paleta[1:], duration=[ms for _, ms in quadros], loop=0)


if __name__ == "__main__":
    if sys.argv[2:] == ["3d"]:
        no_3d(Path(sys.argv[1]))
        sys.exit()
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import capturar_met25f
    capturar_met25f.montar = montar
    capturar_met25f.capturar(Path(sys.argv[1]), "met25j")
