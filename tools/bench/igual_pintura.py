"""Pintura da planta igual entre dois códigos (IU.F133): cada pavimento da obra em 3 zooms e um pan, pintado do zero
(sem imagem guardada) e gravado em PNG na pasta de saída; `--comparar A B` conta os pixels diferentes entre duas
pastas. Rodar uma vez com a main (worktree) e outra com o ramo, na janela real:
  QT_QPA_PLATFORM=xcb xvfb-run -a python tools/bench/igual_pintura.py <raiz> <obra.estr> <saida/> [pav,pav]
  python tools/bench/igual_pintura.py --comparar <saidaA/> <saidaB/>
DUAS=1: cada passo pintado duas vezes (a 2ª depois do que a 1ª deixou na cena, como os textos no C++ do IU.F138)."""
import sys, os
if sys.argv[1] == "--comparar":
    import numpy as np
    from PySide6.QtGui import QImage
    a, b = sys.argv[2:4]; ruins = 0; n = 0
    for nome in sorted(os.listdir(a)):
        ia, ib = QImage(os.path.join(a, nome)), QImage(os.path.join(b, nome))
        x = np.frombuffer(ia.constBits(), np.uint8).copy(); y = np.frombuffer(ib.constBits(), np.uint8).copy()
        d = int((x != y).sum()) if x.shape == y.shape else -1; n += 1
        if d:
            ruins += 1; print(nome, "bytes diferentes:", d)
    print(f"{n} imagens;", "IGUAL" if ruins == 0 else f"DIFERENTE em {ruins}")
    sys.exit(0)
RAIZ, ARQ, SAIDA = sys.argv[1:4]
nomes = sys.argv[4].split(",") if len(sys.argv) > 4 else None
sys.path.insert(0, RAIZ); os.chdir(RAIZ); os.makedirs(SAIDA, exist_ok=True)
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPointF
app = QApplication.instance() or QApplication([])
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app, "claro")
from estructo.modelo import arquivo
from estructo_ui.planta import VistaPlanta
obra = arquivo.abrir(ARQ); ed = obra.edificios[0]
def esperar(n=30):
    for _ in range(n):
        app.processEvents()
v = VistaPlanta(None); v.resize(1600, 900); v.show(); esperar()
for k, pav in enumerate(ed.pavimentos):
    if nomes and pav.nome not in nomes or not (pav.vigas or pav.lajes):
        continue
    v.carregar(ed, pav.id); v.enquadrar(); esperar()
    vp = v.canvas.viewport(); c = QPointF(vp.rect().center())
    for passo, acao in (("enquadrado", lambda: None), ("zoom2", lambda: v.zoom_em(c, 2.0)), ("zoom6", lambda: v.zoom_em(c, 3.0)),
                        ("pan", lambda: v.arrastar(137, -71)), ("longe", lambda: (v.enquadrar(), v.zoom_em(c, 0.4)))):
        acao(); esperar(5)
        v.canvas.imagem_ligada = False
        img = vp.grab().toImage()
        v.canvas.imagem_ligada = True
        img.save(os.path.join(SAIDA, f"{k:02d}-{passo}.png"))
        if os.environ.get("DUAS") == "1":       # IU.F138: de novo, depois do que a 1ª pintura deixou (textos no C++)
            esperar(5)
            v.canvas.imagem_ligada = False
            img = vp.grab().toImage()
            v.canvas.imagem_ligada = True
            img.save(os.path.join(SAIDA, f"{k:02d}-{passo}-b.png"))
    print(pav.nome, flush=True)
