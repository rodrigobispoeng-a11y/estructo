"""Capturas e GIF da T.7i: o corte do pilar se redesenha quando a quantidade de ferros muda no editor.

Uso: xvfb-run -a -s "-screen 0 1800x1100x24" python tools/bench/capturar_t7i.py <pasta de saída>
Pilar sintético, 50 × 20 cm em dois lances (`tests/test_corte_acompanha_quantidade_t7g.py`), e um 60 × 40 cm.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def _janela(doc):
    from estructo.modelo import Edificio, Obra, Projeto
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    ed = Edificio("E", "Residencial")
    ed.documentos.append(doc)
    dlg = JanelaDocumentoProjeto(doc, None, Projeto(edificios=[ed], obra=Obra("Obra de exemplo", autores=["Autor"])), ed)
    dlg.resize(1500, 950)
    return dlg


def _foto(app, dlg):
    from PIL import Image
    from PySide6.QtCore import QBuffer
    dlg._conferir()
    for _ in range(6):
        app.processEvents()
    b = QBuffer()
    b.open(QBuffer.OpenModeFlag.WriteOnly)
    dlg.grab().save(b, "PNG")
    return Image.open(io.BytesIO(bytes(b.data()))).convert("RGB")


def main(saida: Path) -> None:
    from PySide6.QtWidgets import QApplication
    from test_corte_acompanha_quantidade_t7g import _doc
    from test_corte_redesenhado_t7i import _gerado

    from estructo.desenho import comandos_documento as cd
    app = QApplication.instance() or QApplication([])
    saida.mkdir(parents=True, exist_ok=True)
    for nome, doc, lance, qs in (("50x20", _doc(), "L1", (8, 10, 12, 11)),
                                 ("60x40", _gerado(0.60, 0.40, [10], [(4, 3)])[0], "N1", (10, 14, 16))):
        dlg = _janela(doc)
        dlg.show()
        app.processEvents()
        ident = next(iter(dlg.vista.doc.aplicacao["barras_do_corte"][lance]))
        dlg.vista.enquadrar(margem=0.0, caixa=(-0.6, 0.6, 3.4, 2.6))
        quadros = []
        for q in qs:
            if q != qs[0]:
                dlg.vista.comando_documento(cd.editar_ferro, ident, quantidade=q)
            dlg.vista.selecionar([ident])
            quadros.append(_foto(app, dlg))
            quadros[-1].save(saida / f"T7i-{nome}-{q}.png")
        menores = [f.resize((1200, 760)) for f in quadros]
        menores[0].save(saida / f"T7i-{nome}.gif", save_all=True, append_images=menores[1:], duration=1800, loop=0)
        dlg.hide()
        dlg.deleteLater()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
