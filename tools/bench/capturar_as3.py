"""Capturas da AS.3 (biblioteca de ligações do escritório): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_as3.py <pasta>.

A biblioteca é um arquivo temporário; a do escritório não se lê nem se grava."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str) -> None:
    os.environ["ESTRUCTO_BIBLIOTECA_LIGACOES"] = str(Path(tempfile.mkdtemp()) / "exemplo.estructo-ligacoes.json")
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QPushButton
    from test_ligacoes_do_projeto_met29 import carregar, dimensionada, entrada, galpao, na_mesa
    from test_macros_de_ligacao_met28 import fazer
    from test_macros_de_ligacao_met28 import galpao as simples
    app = QApplication.instance() or QApplication([])
    from estructo.aco import ligacao_tipos as lt
    from estructo.aplicacoes import ligacoes_da_biblioteca as lb
    from estructo.modelo import biblioteca_ligacoes as bl
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.biblioteca_ligacoes import DialogoDetalhe
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)

    def foto(nome: str, janela) -> None:
        QTest.qWait(900)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"as3-{nome}.png"))

    # a obra de onde vêm os detalhes
    a, detalhes = simples(), []
    for nome, nota, tipo, pecas, valores in (
            ("Base HP 250 chapa 31,5", "Quatro chumbadores", lgm.BASE, (a.p1,), {"espessura": 31.5, "largura": 420.0, "comprimento": 430.0}),
            ("Chapa simples 9,5 na alma", "", lgm.SIMPLES, (a.v1, a.p1), {"espessura": 9.5}),
            ("Emenda W 310", "Longe do meio do vão", lgm.TALAS, (a.v1,), {}),
            ("Enrijecedor 12,5", "", lgm.ENRIJECEDORES, (a.v1,), {"espessura": 12.5})):
        d = lb.da_macro(a.e, fazer(a, tipo, *pecas, **valores)[0], "Galpão de exemplo")
        d.nome, d.nota = nome, nota
        detalhes.append(d)
    detalhes[-1].perfis = [bl.QUALQUER]
    g = galpao()
    topo = lb.da_ligacao(g.e, dimensionada(g, entrada(lt.TOPO, t_chapa=22.4), na_mesa(g)[:1]), "Galpão de exemplo")
    topo.nome, topo.nota = "Chapa de topo 22,4", "Mezanino"

    # a obra nova
    n = galpao()
    carregar(n)
    j = JanelaPrincipal()
    j.definir_projeto(n.projeto)
    e, bib = j.projeto.edificios[0], j.ligacoes.biblioteca
    for d in (*detalhes, topo):
        assert bib.mudar(lambda b, d=d: bl.guardar(b, d))
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    vista.usar(lgm.BASE)
    for p in e.pilares[:2]:
        vista._peca_clicada(p.id, False)  # noqa: SLF001
    q = vista.quadro_3d
    q.olhar(215.0, 25.0)
    q.grab()
    q._ajustar = False  # noqa: SLF001
    q.camera.alvo, q.camera.escala = (3.0, 0.0, 0.8), 130.0
    foto("1-criar-com-o-detalhe-guardado", vista)
    assert vista.aplicar_ligacao(), vista.statusBar().currentMessage()
    vista._esc()  # noqa: SLF001
    vista._mostrar_ligacao(e.ligacoes_metalicas[0], escolher=True)  # noqa: SLF001
    c = e.chapas_metalicas[0]
    q.camera.alvo, q.camera.escala = c.origem, 520.0
    foto("2-ligacao-existente", vista)
    jan = bib.abrir()
    jan.arvore.setCurrentItem(jan.arvore.topLevelItem(0))
    foto("3-biblioteca", jan)
    jan.arvore.setCurrentItem(jan.arvore.topLevelItem(4))
    foto("4-biblioteca-calculada", jan)
    dialogo = DialogoDetalhe(bib.ler(), lb.da_macro(e, e.ligacoes_metalicas[0], "Obra nova"), vista)
    dialogo.show()
    foto("5-guardar", dialogo)
    dialogo.close()
    jan.close()
    assert j.ligacoes.sugerir(0.3)
    lista = j.ligacoes.abrir_lista()
    lista.resize(1300, 620)
    lista.arvore.expandAll()
    lista.arvore.clearSelection()
    lista.arvore.topLevelItem(1).setSelected(True)
    lista._montar_menu_da_biblioteca()  # noqa: SLF001
    b = next(x for x in lista.findChildren(QPushButton) if x.menu() is lista.menu_biblioteca)
    lista.menu_biblioteca.popup(b.mapToGlobal(QPoint(0, -120)))
    foto("6-ligacoes-do-projeto", lista)


if __name__ == "__main__":
    main(sys.argv[1])
