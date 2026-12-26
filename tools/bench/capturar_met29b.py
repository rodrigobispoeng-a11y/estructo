"""Capturas da MET.29b (vigas dos dois lados do pilar): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met29b.py <pasta>.

O galpão dos testes, sem dados de obra, com malha de 60 mm para a captura não demorar.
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
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)

    def foto(janela, nome: str) -> None:
        janela.raise_()
        QTest.qWait(900)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"met29b-{nome}.png"))

    j = JanelaPrincipal()
    g = galpao()
    e = g.e
    for v in e.pavimentos[1].vigas:
        v.cargas = [el.CargaAplicada(valor=6.0), el.CargaAplicada(natureza=el.NATUREZAS_CARGA[1], valor=5.0)]
    j.definir_projeto(g.projeto)
    lista = j.ligacoes.abrir_lista()
    lista.resize(1500, 620)
    lista.sugerir_bt.click()
    QTest.qWait(300)
    for x in list(e.ligacoes_projeto):
        y = copy.deepcopy(x)
        for d in (y.entrada, y.entrada.get("outra") or {}):
            d["elemento"] = 60.0
        j.ligacoes.guardar(y)
    x = next(x for x in e.ligacoes_projeto if "outra" in x.entrada)
    calc = j.ligacoes.abrir(x.id).calc
    calc.resize(1700, 960)
    calc.show()
    calc.ajustar()
    calc.resize(1700, 960)
    foto(calc, "1-ajustada")
    calc.trocar_lado(True)
    calc.modos.setCurrentIndex(0)
    foto(calc, "2-outro-lado")
    calc.close()
    lista.arvore.collapseAll()
    foto(lista, "3-lista")
    print(*[(x.nome, "outra" in x.entrada, len(x.lugares), x.entrada["casos"], x.resultado) for x in e.ligacoes_projeto], lista.nota.isHidden(), sep="\n")
    j.ligacoes.fechar()


if __name__ == "__main__":
    main(sys.argv[1])
