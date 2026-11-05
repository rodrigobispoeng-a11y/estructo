"""O tema continua claro com o Windows em modo escuro (assistente de Novo projeto ilegível)."""
from PySide6.QtGui import QPalette

from estructo_ui.tema import CORES
from estructo_ui.tema.qt import paleta_clara


def test_paleta_vem_dos_tokens():
    p = paleta_clara()
    assert p.color(QPalette.ColorRole.Window).name().upper() == CORES.fundo_janela
    assert p.color(QPalette.ColorRole.Base).name().upper() == CORES.fundo_campo
    assert p.color(QPalette.ColorRole.WindowText).name().upper() == CORES.texto


_ROTEIRO = """
import os, sys
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
escura = QPalette()                       # como o Windows em modo escuro entrega
for papel in (QPalette.ColorRole.Window, QPalette.ColorRole.Base, QPalette.ColorRole.Button):
    escura.setColor(papel, QColor("#2B2B2B"))
for papel in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text):
    escura.setColor(papel, QColor("#FFFFFF"))
app.setPalette(escura)
from estructo_ui.tema.qt import aplicar_tema
aplicar_tema(app)
from estructo_ui.janelas.projeto import AssistenteNovoProjeto
a = AssistenteNovoProjeto()
a.show()
def lum(c):
    return 0.2126 * c.redF() + 0.7152 * c.greenF() + 0.0722 * c.blueF()
for _ in range(3):
    app.processEvents()
    pg = a.currentPage()
    fundo = pg.palette().color(pg.backgroundRole())
    texto = pg.palette().color(QPalette.ColorRole.WindowText)
    img = a.grab().toImage()
    meio = img.pixelColor(img.width() // 2, img.height() // 2)
    print(round(lum(fundo), 3), round(lum(texto), 3), round(lum(meio), 3))
    a.next()
sys.stdout.flush()
os._exit(0)
"""


def test_assistente_claro_mesmo_com_sistema_escuro():
    # processo novo: aplicar o tema de novo na QApplication da suíte derruba widgets de outros testes
    import subprocess
    import sys
    from pathlib import Path
    raiz = Path(__file__).resolve().parents[1]
    saida = subprocess.run([sys.executable, "-c", _ROTEIRO], cwd=raiz, capture_output=True, text=True,
                           timeout=60, env={**__import__("os").environ, "PYTHONPATH": str(raiz)})
    linhas = [l.split() for l in saida.stdout.splitlines() if l.strip()]
    assert len(linhas) == 3, saida.stdout + saida.stderr
    for fundo, texto, meio in linhas:
        assert float(fundo) > 0.8 and float(meio) > 0.8, linhas
        assert float(texto) < 0.3, linhas
