"""Capturas da MET.43d e da MET.43e (rigidez da emenda e da cumeeira no pórtico): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met43d.py <pasta>
[cumeeira].

Os pórticos dos testes, sem dados de obra e com malha de 80 mm. Imprime a rigidez da ligação e cada repetição.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str, no: str = "emenda") -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_joelho_e_cumeeira_as4h import portico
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
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"met43{'d' if no == lgp.EMENDA else 'e'}-{nome}.png"))

    j = JanelaPrincipal()
    j.resize(1700, 960)
    j.show()
    if no == lgp.EMENDA:
        g, *_ = emendada()
    else:
        g = portico()
        g.e.pilares = []
        for p in g.e.pavimentos:
            p.vigas = []
        g.V1.carga_permanente = g.V2.carga_permanente = 2.3
    e = g.e
    j.definir_projeto(g.projeto)
    lista = j.ligacoes.abrir_lista()
    lista.resize(1500, 620)
    lista.sugerir_bt.click()
    x = next(x for x in e.ligacoes_projeto if x.no == no)
    y = copy.deepcopy(x)
    y.entrada["elemento"] = 80.0
    if no != lgp.EMENDA:                               # chapa mais fina que a sugerida, que sai semirrígida e ainda atende
        y.entrada["t_chapa"], y.entrada["solda_mesa"] = 12.5, 1.5 * y.entrada["solda_mesa"]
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
    main(*sys.argv[1:3])
