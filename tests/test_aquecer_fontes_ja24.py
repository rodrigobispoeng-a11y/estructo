"""JA.24 (20/12/2026): a 1ª procura de fonte de reserva do Qt (símbolos dos cartões) numa linha à parte depois da
partida; nenhum widget nasce nela e a medida dá o mesmo que na linha da tela."""
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def test_linha_de_fundo_mede_sem_aviso_do_qt():
    codigo = ("import os; os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')\n"
              "from PySide6.QtWidgets import QApplication; from PySide6.QtGui import QFontMetrics\n"
              "app = QApplication([])\n"
              "from estructo_ui import aquecer_fontes\n"
              "linha = aquecer_fontes.iniciar(); linha.join(60)\n"
              "assert not linha.is_alive() and linha.daemon and linha.name == 'aquecer-fontes'\n"
              "print(QFontMetrics(app.font()).horizontalAdvance(aquecer_fontes.SIMBOLOS) > 0)\n")
    saida = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True, timeout=120, cwd=RAIZ)
    assert saida.returncode == 0 and saida.stdout.strip() == "True", saida.stderr
    assert "QObject" not in saida.stderr and "thread" not in saida.stderr.lower(), saida.stderr


def test_simbolos_dos_cartoes_das_calculadoras_estao_na_lista():
    from estructo_ui import aquecer_fontes
    for s in "⚙≈⫽✓⬡⤓▦⟲⊓":
        assert s in aquecer_fontes.SIMBOLOS


def test_app_aquece_depois_de_mostrar_a_janela():
    texto = (RAIZ / "app.py").read_text(encoding="utf-8")
    assert texto.index("aquecer_fontes.iniciar") > texto.index("janela.show()")
