"""Capturas da MET.29f (pôr no grupo, botão direito e a escrava na ligação do projeto): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met29f.py <pasta>."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_ligacoes_do_projeto_met29 import dimensionada, entrada, galpao, importar, na_mesa
    app = QApplication.instance() or QApplication([])
    from estructo.aco import ligacao_tipos as lt
    from estructo.modelo import ligacoes_iguais as lgi
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    g = galpao()
    mezanino = {v.id for v in g.e.pavimentos[1].vigas}
    lugares = [q for q in na_mesa(g) if q[0] in mezanino]
    dimensionada(g, entrada(lt.TOPO), lugares[:1])
    importar(g)
    j = JanelaPrincipal()
    j.definir_projeto(g.projeto)
    e = j.projeto.edificios[0]
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()

    def foto(nome: str, janela=None) -> None:
        QTest.qWait(900)
        app.primaryScreen().grabWindow((janela or vista).winId()).save(str(saida / f"met29f-{nome}.png"))

    def olhar(ponto, escala: float, giro: float = 215.0, altura: float = 25.0) -> None:
        q = vista.quadro_3d
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = tuple(ponto), escala
    def por(peca_a: str, peca_b: str, *, mestre=None, **valores):
        """Uma ligação lançada à parte, ou escrava de `mestre`."""
        from estructo.geometria.ligacoes_metalicas import candidatas
        if mestre is not None:
            assert j._executar_dominio(lgi.copiar(e, mestre, [peca_a, peca_b], seguir=True))  # noqa: SLF001
        else:
            assert j._executar_dominio(lgm.lancar(e, candidatas(e, lgm.TOPO, [peca_a, peca_b], valores)))  # noqa: SLF001
        return e.ligacoes_metalicas[-1]
    m = e.ligacoes_metalicas[0]
    escrava, solta = por(*lugares[1], mestre=m), por(*lugares[2], espessura=12.5)
    vista.recarregar()
    vista.usar("selecionar")
    vista._mostrar_ligacao(solta, escolher=True)  # noqa: SLF001
    c = next(x for x in e.chapas_metalicas if x.id == solta.criadas["CH"])
    olhar(c.origem, 300.0)
    QTest.qWait(300)
    menu = j.menu_da_vista_de_trabalho(vista, solta.criadas["CH"])
    q = vista.quadro_3d
    menu.popup(q.mapToGlobal(q.rect().center()))
    acao = next(a for a in menu.actions() if a.menu() is not None and a.menu().objectName() == "menuLigacao")
    menu.setActiveAction(acao)
    acao.menu().popup(menu.mapToGlobal(menu.actionGeometry(acao).topRight()))
    QTest.qWait(600)
    app.primaryScreen().grabWindow(0, vista.x(), vista.y(), vista.width(), vista.height()).save(str(saida / "met29f-1-botao-direito.png"))
    acao.menu().close()
    menu.close()
    vista.painel_ligacao.do_grupo["por"].click()
    foto("2-por-no-grupo")
    vista._peca_clicada_3d(escrava.criadas["CH"], False)  # noqa: SLF001
    foto("3-entrou-no-grupo")
    lista = j.ligacoes.abrir_lista()
    lista.resize(1300, 620)
    lista.arvore.expandAll()
    alvo = {lugares[1], lugares[2]}
    for i in lista._todos():  # noqa: SLF001
        i.setSelected(i.data(0, 0x100) in alvo)
    foto("4-lista-por-em-lg1", lista)
    lista.botoes["por"].click()
    lista.arvore.expandAll()
    foto("5-lista-depois", lista)


if __name__ == "__main__":
    main(sys.argv[1])
