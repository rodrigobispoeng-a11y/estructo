"""Captura da inserção por coordenadas (20/12/2026): pilar preso na coordenada digitada e viga com o ponto final
digitado, com o quadro do texto junto à prévia. Uso: QT_QPA_PLATFORM=offscreen python tools/bench/captura_insercao_coordenadas.py [pasta]"""
import os
import sys
RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, RAIZ)
PASTA = sys.argv[1] if len(sys.argv) > 1 else "."
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
app = QApplication([])
from estructo.modelo import Obra, Projeto
from estructo_ui.janela_principal import JanelaPrincipal
from tools.exemplo_3d import edificio_exemplo
from tests.test_vista_planta import _pav
j = JanelaPrincipal(); j.resize(1920, 1080); j.show()
ed = edificio_exemplo()
j.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
j.definir_arranjo("Só planta")
j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
j.abrir_editor(j.vista_principal.alvo)
pl = j.abas_centrais.currentWidget().plantas["Planta"]
tipo = _pav(ed, "Tipo")
j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(tipo.id))
for _ in range(5): app.processEvents()
pl.enquadrar()
j.iniciar_comando("modelagem.pilar")
pl.canvas.setFocus()
QTest.keyClick(pl.canvas, "7"); QTest.keyClicks(pl.entrada, "00,250")
for _ in range(5): app.processEvents()
j.grab().save(os.path.join(PASTA, "01-pilar-na-coordenada-digitada.png"))
QTest.keyClick(pl.entrada, Qt.Key.Key_Return); pl.ativar_selecionar()
j.iniciar_comando("modelagem.viga"); pl.canvas.setFocus()
QTest.keyClick(pl.canvas, "2"); QTest.keyClicks(pl.entrada, "00,750"); QTest.keyClick(pl.entrada, Qt.Key.Key_Return)
QTest.keyClick(pl.canvas, "@"); QTest.keyClicks(pl.entrada, "500,0")
for _ in range(5): app.processEvents()
j.grab().save(os.path.join(PASTA, "02-viga-ponto-final-digitado.png"))
print("ok", len(ed.pilares))
