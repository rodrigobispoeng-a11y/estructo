"""Capturas da MET.30h (o trecho horizontal do símbolo de solda em qualquer lugar): python tools/bench/capturar_met30h.py <pasta> [prefixo].

Com a main de antes noutra pasta e um prefixo, a mesma captura serve de «antes» para a folha da base e a da fixação do pino."""
from __future__ import annotations

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def capturar(pasta: str, prefixo: str = "met30h") -> None:
    from capturar_met25 import montar
    from PySide6.QtCore import QPointF
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.aplicacoes import metalica_editor as me
    from estructo.desenho import ferramentas_metalica as fm
    from estructo_ui.folha.editor_documento import janela_do_documento
    from estructo_ui.ribbon import Ribbon
    from estructo_ui.tema.qt import aplicar_tema
    from tests.test_viga_mista_as9g import _em_areas
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    p, e, *_ = montar()
    docs = {d.nome: d for d in md.documentos(e, p.criterios)[0]}

    def abrir(doc, projeto, edificio, caixa):
        w = janela_do_documento(doc, projeto=projeto, edificio=edificio)
        w.showNormal()
        w.resize(1500, 900)
        w.findChild(Ribbon).setCurrentIndex(1)
        w.vista.snaps_ligados = set()
        for _ in range(8):
            app.processEvents()
        w.vista.enquadrar(caixa=caixa)
        return w

    def gravar(w, nome: str) -> None:
        for _ in range(8):
            app.processEvents()
        w.grab().save(os.path.join(pasta, f"{prefixo}-{nome}.png"))

    def da_solda(doc) -> list:
        return [o for o in doc.objetos if o.nivel == fm.N_SOLDA and o.anotacao is not None]

    def em_volta(doc, folga: float) -> tuple:
        pts = [q for o in da_solda(doc) for q in o.anotacao.pontos]
        return min(q[0] for q in pts) - folga, min(q[1] for q in pts) - folga, max(q[0] for q in pts) + folga, max(q[1] for q in pts) + folga
    base = docs["Base 01"]
    gravar(abrir(base, p, e, em_volta(base, 0.25)), "base")
    pp, ee = _em_areas((0.0, 12.0, {}))
    pino = next((d for d in md.documentos(ee, pp.criterios)[0] if any(o.anotacao is not None and "FIXAÇÃO DO PINO" in str(o.anotacao.texto) for o in d.objetos)), None)
    if pino is not None:
        t = next(o.anotacao.pontos[0] for o in pino.objetos if o.anotacao is not None and "FIXAÇÃO DO PINO" in str(o.anotacao.texto))
        gravar(abrir(pino, pp, ee, (t[0] - 0.05, t[1] - 0.05, t[0] + 0.55, t[1] + 0.3)), "pino")
    if not hasattr(fm, "mover_o_trecho"):
        return
    # o arrasto pelo trecho, quadro a quadro, por cima da ponta e para o outro lado
    doc = docs["PL3"]
    o = da_solda(doc)[0]
    x, y = o.anotacao.pontos[0]
    w = abrir(doc, p, e, (x - 0.32, y - 0.22, x + 0.32, y + 0.16))
    v = w.vista

    def pixel(q) -> QPointF:
        return QPointF(v.canvas.mapFromScene(QPointF(*q)))
    from estructo.desenho import simbolos_metalica as sm
    mm = doc.escala / 1000.0
    x0, y0, x1, y1 = me.caixa_da_marca(o.anotacao, mm)
    meio = sm.meio_do_trecho(o.anotacao, mm)
    gravar(w, "0-antes-do-arrasto")
    v.clique_esquerdo(pixel(meio))
    caminho = [(x + 0.18 - 0.02 * k, y - 0.12) for k in range(19)]
    for k, q in enumerate(caminho):
        v.mover_cursor(pixel(q))
        gravar(w, f"quadro{k:02d}")
    v.soltar_esquerdo(pixel(caminho[-1]))
    gravar(w, "1-solto-a-esquerda")
    d = next(a for a in v.doc.objetos if a.id == o.id).anotacao
    meio = sm.meio_do_trecho(d, mm)
    v.clique_esquerdo(pixel(meio))
    v.mover_cursor(pixel((x + 0.01, y - 0.12)))
    v.soltar_esquerdo(pixel((x + 0.01, y - 0.12)))
    gravar(w, "2-em-cima-da-ponta")


if __name__ == "__main__":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    capturar(*sys.argv[1:])
