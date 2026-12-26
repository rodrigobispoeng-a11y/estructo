"""I10 (fluidez, 11/12/2026): a janela principal nasce sem importar o VTK (5–13 s na partida do notebook); a vista 3D
o importa quando é criada. O estilo 3D de um projeto anterior continua zerado quando a vista 3D já foi importada."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

_SCRIPT = """
import sys
from PySide6.QtWidgets import QApplication
app = QApplication([])
from estructo_ui.janela_principal import JanelaPrincipal
j = JanelaPrincipal()
print("VTK" if any(m.startswith("vtkmodules.vtkRendering") for m in sys.modules) else "SEM")
print("WIDGET" if "estructo_ui.vista3d.widget" in sys.modules else "SEM")
"""


def test_janela_principal_nasce_sem_vtk():
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONPATH=str(RAIZ))
    r = subprocess.run([sys.executable, "-c", _SCRIPT], cwd=RAIZ, env=env, capture_output=True, text=True,
                       timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    assert r.stdout.split()[-2:] == ["SEM", "SEM"]


def test_estilo_3d_zerado_quando_a_vista_ja_foi_importada(qtbot):
    from estructo.estilo3d import EstiloVisualizacao
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.vista3d.widget import Vista3D
    antes = Vista3D.__dict__["estilo_projeto"]
    try:
        Vista3D.estilo_projeto = "estilo de outro projeto"
        j = JanelaPrincipal()
        qtbot.addWidget(j)
        assert Vista3D.estilo_projeto == EstiloVisualizacao()
    finally:
        Vista3D.estilo_projeto = antes
