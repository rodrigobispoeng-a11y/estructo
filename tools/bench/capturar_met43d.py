"""Capturas da MET.43d (rigidez da emenda no pórtico): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met43d.py <pasta>.

O pórtico de barras dos testes, com a viga emendada no meio do vão, sem dados de obra e malha de 80 mm. Imprime a rigidez da emenda e cada repetição.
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
    from test_rigidez_da_emenda_met43d import emendada
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)

    def foto(janela, nome: str) -> None:
        janela.raise_()
        QTest.qWait(900)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"met43d-{nome}.png"))

    j = JanelaPrincipal()
    j.resize(1700, 960)
    j.show()
    g, *_ = emendada()
    e = g.e
    j.definir_projeto(g.projeto)
    lista = j.ligacoes.abrir_lista()
    lista.resize(1500, 620)
    lista.sugerir_bt.click()
    x = next(x for x in e.ligacoes_projeto if x.no == lgp.EMENDA)
    y = copy.deepcopy(x)
    y.entrada["elemento"] = 80.0
    j.ligacoes.guardar(y)
    j.ligacoes.calcular([x.id], pai=lista)
    QTest.qWait(300)
    print(*[(c.onde, c.classe, c.sj, c.modelo, c.motivo, c.diverge) for c in j.ligacoes.rigidezes([x.id])], sep="\n")
    print(lista.aviso.text(), next(q.resultado for q in e.ligacoes_projeto if q.id == x.id))
    for i in range(lista.arvore.topLevelItemCount()):
        lista.arvore.topLevelItem(i).setExpanded(True)
    foto(lista, "1-lista-avisa")
    w = j.ligacoes.repetir_rigidez([x.id], pai=lista)
    print(w.estado.text(), w.detalhes.text(), *w.r.passos, sep="\n  ")
    foto(w, "2-repetir")
    w.close()
    if not any(b.semirrigidas for b in e.barras_metalicas):
        lista.botoes["rigidez"].click()
    foto(lista, "3-lista-levada")
    print(lista.aviso.text(), [(b.nome, b.semirrigidas) for b in e.barras_metalicas], sep="\n")
    j.ligacoes.fechar()


if __name__ == "__main__":
    main(sys.argv[1])
