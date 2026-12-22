"""IU.F129 (16/12/2026): caixa das figuras da planta (`_ItemFigura`) e pixels da planta de cada pavimento.
Em cada pavimento: a caixa de cada figura (a do Qt) × a regra antiga (caixa do caminho unida à da forma do clique),
também com tudo selecionado (outra caneta), e o resumo (sha1) dos pixels da planta enquadrada e de um zoom no meio.
Rodar na main e no ramo e comparar os resumos. Uso: caixas_figuras.py <raiz> <obra.estr> <saida.json>"""
import hashlib
import json
import os
import sys

RAIZ, ARQ, SAIDA = sys.argv[1:4]
sys.path.insert(0, RAIZ)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from estructo.modelo import arquivo  # noqa: E402
from estructo_ui.planta import VistaPlanta  # noqa: E402
from estructo_ui.planta.comum import _ItemFigura  # noqa: E402

projeto = arquivo.abrir(ARQ)
ed = projeto.edificios[0]
vista = VistaPlanta(None)
vista.resize(1600, 900)
vista.show()
saida = {}
diferentes = 0
figuras = 0
MAIOR = [0.0]


def resumo() -> str:
    cv = vista.canvas
    vp = cv.viewport()
    img = QImage(vp.size(), QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.white)
    p = QPainter(img)
    p.setRenderHints(cv.renderHints())
    cv.render(p, QRectF(vp.rect()), vp.rect())
    p.end()
    return hashlib.sha1(bytes(img.constBits())).hexdigest()


def conferir(rotulo: str) -> None:
    global diferentes, figuras
    for it in vista.canvas.scene().items():
        if isinstance(it, _ItemFigura) and it.isVisible():
            figuras += 1
            antiga = it.path().boundingRect().united(it._forma.boundingRect())
            nova = it.boundingRect()
            dif = max(abs(nova.left() - antiga.left()), abs(nova.top() - antiga.top()),
                      abs(nova.right() - antiga.right()), abs(nova.bottom() - antiga.bottom()))
            MAIOR[0] = max(MAIOR[0], dif)
            if dif > 1e-9:          # a caixa do Qt e a do Python diferem no último dígito (arredondamento)
                diferentes += 1
                if diferentes <= 10:
                    print("CAIXA DIFERENTE", rotulo, it.data(2), it.data(0), it.boundingRect(), antiga, flush=True)


for pav in ed.pavimentos:
    vista.carregar(ed, pav.id)
    vista.enquadrar()
    app.processEvents()
    conferir(pav.nome)
    h1 = resumo()
    vista.zoom_em(QPointF(vista.canvas.viewport().rect().center()), 4.0)
    app.processEvents()
    h2 = resumo()
    ids = {it.data(0) for it in vista.canvas.scene().items() if isinstance(it, _ItemFigura) and it.data(1) == "ativo"}
    vista.selecionar(sorted(ids)[:400]) if hasattr(vista, "selecionar") else None
    app.processEvents()
    conferir(pav.nome + " selecionado")
    h3 = resumo()
    saida[pav.nome] = [h1, h2, h3]
    print(pav.nome, h1[:10], h2[:10], h3[:10], flush=True)
print("figuras conferidas", figuras, "caixas diferentes (> 1e-9 m)", diferentes, "maior diferença", MAIOR[0], flush=True)
json.dump(saida, open(SAIDA, "w"), indent=1, ensure_ascii=False)
os._exit(0)
