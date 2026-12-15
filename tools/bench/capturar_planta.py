"""IU.F119 (15/12/2026): captura de um pedaço da planta do modelador, para comparar dois ramos lado a lado.
Uso (janela real: xvfb-run, QT_QPA_PLATFORM=xcb): capturar_planta.py <raiz> <obra.estr> <pavimento> <x0,y0,x1,y1> <saida.png>
[largura,altura] (m do modelo; 900x700 por padrão)."""
import os
import sys

RAIZ, ARQ, PAV, CAIXA, SAIDA = sys.argv[1:6]
L, A = (int(x) for x in (sys.argv[6] if len(sys.argv) > 6 else "900,700").split(","))
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])
from estructo_ui.tema.qt import aplicar_tema  # noqa: E402

aplicar_tema(app, "claro")
from estructo.modelo import arquivo  # noqa: E402
from estructo_ui.planta import VistaPlanta  # noqa: E402

ed = arquivo.abrir(ARQ).edificios[0]
pav = next(p for p in ed.pavimentos if PAV.upper() in p.nome.upper())
v = VistaPlanta(None)
v.resize(L, A)
v.show()
v.carregar(ed, pav.id)
for _ in range(20):
    app.processEvents()
v.enquadrar(margem=0.02, caixa=tuple(float(x) for x in CAIXA.split(",")))
for _ in range(40):
    app.processEvents()
v.grab().save(SAIDA)
print("gravada", SAIDA)
