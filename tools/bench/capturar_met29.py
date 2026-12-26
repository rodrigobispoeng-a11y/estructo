"""Capturas da MET.29 (ligações dimensionadas no 3D): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met29.py <pasta>.

Um galpão pequeno, sem dados de obra. As análises por elementos finitos são de verdade, com malha de 80 mm para a captura não demorar.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_ligacoes_do_projeto_met29 import galpao
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import elementos as el
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)

    def foto(janela, nome: str) -> None:
        janela.raise_()
        QTest.qWait(900)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"met29-{nome}.png"))

    j = JanelaPrincipal()
    g = galpao()
    e = g.e
    for v in e.pavimentos[1].vigas:                         # o mezanino carregado; a cobertura leve
        v.cargas = [el.CargaAplicada(valor=9.0), el.CargaAplicada(natureza=el.NATUREZAS_CARGA[1], valor=8.0)]
    for v in e.pavimentos[2].vigas:
        v.cargas = [el.CargaAplicada(valor=1.5)]
    j.definir_projeto(g.projeto)
    vista = j.abrir_nos_e_barras()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    no = next(n for n in vista.quadro_3d.conteudo.nos if abs(n.ponto[0]) < 0.01 and abs(n.ponto[1]) < 0.01 and 3.0 < n.ponto[2] < 5.0)
    vista._nos_escolhidos([no.ponto], False)  # noqa: SLF001
    foto(vista, "1-criar-pelo-no")

    lista = j.ligacoes.abrir_lista()
    lista.sugerir_bt.click()
    QTest.qWait(300)
    lista.arvore.topLevelItem(1).setExpanded(True)
    foto(lista, "2-grupos-sugeridos")
    for x in list(e.ligacoes_projeto):
        y = copy.deepcopy(x)
        y.entrada["elemento"] = 80.0
        j.ligacoes.guardar(y)
    j.ligacoes.calcular(pai=lista)
    QTest.qWait(300)
    foto(lista, "3-calculadas")
    print(*[(x.nome, x.no, len(x.lugares), x.entrada["tipo"], x.resultado) for x in e.ligacoes_projeto], sep="\n")

    x = next(x for x in e.ligacoes_projeto if x.no == lgp.MESA)
    aberta = j.ligacoes.abrir(x.id)
    aberta.calc.resize(1700, 960)
    aberta.calc.perna_mesa.setValue(9)                      # a sugerida não passa na solda: edita, calcula e importa
    aberta.calc.calcular()
    foto(aberta.calc, "4-calculadora-ligada")
    lista.arvore.clearSelection()
    j.ligacoes.importar()
    foto(lista, "5-importadas")
    aberta.calc.close()
    vista._nos_escolhidos([], False)  # noqa: SLF001
    q = vista.quadro_3d
    foto(vista, "6-no-3d")
    q.olhar(300.0, 22.0)
    q.grab()
    q._ajustar = False  # noqa: SLF001
    q.camera.alvo, q.camera.escala = (0.1, 0.0, 3.75), 620.0
    foto(vista, "7-no-3d-de-perto")
    print(j.statusBar().currentMessage(), len(e.ligacoes_metalicas))
    j.ligacoes.fechar()


if __name__ == "__main__":
    main(sys.argv[1])
