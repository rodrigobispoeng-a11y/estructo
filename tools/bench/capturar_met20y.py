"""Capturas da MET.20y (o pé espelhado no mesmo detalhe da base): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met20y.py <pasta>.

O galpão pequeno dos testes, sem dados de obra: a lista de ligações com os grupos sugeridos."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]


def main(pasta: str) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from capturar_met21b import galpao

    from estructo.modelo import ligacoes_projeto as lgp
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    p, e = galpao()
    j = JanelaPrincipal()
    j.definir_projeto(p)
    lista = j.ligacoes.abrir_lista()
    lista.resize(1500, 620)
    j.ligacoes.sugerir(1.0, lista)
    base = next(x for x in e.ligacoes_projeto if x.no == lgp.BASE and "nos" in x.entrada)
    lista.arvore.collapseAll()
    for k in range(lista.arvore.topLevelItemCount()):
        item = lista.arvore.topLevelItem(k)
        item.setExpanded(item.text(0).startswith(f"{base.nome} "))
    lista.raise_()
    QTest.qWait(900)
    app.primaryScreen().grabWindow(lista.winId()).save(str(saida / "MET.20y-lista.png"))
    j.ligacoes.fechar()


if __name__ == "__main__":
    main(sys.argv[1])
