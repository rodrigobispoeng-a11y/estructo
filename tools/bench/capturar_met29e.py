"""Capturas da MET.29e (copiar ligações com mestre e escravas): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met29e.py <pasta>."""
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
        app.primaryScreen().grabWindow((janela or vista).winId()).save(str(saida / f"met29e-{nome}.png"))

    def olhar(ponto, escala: float, giro: float = 215.0, altura: float = 25.0) -> None:
        q = vista.quadro_3d
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = tuple(ponto), escala
    m = e.ligacoes_metalicas[0]
    vista._mostrar_ligacao(m, escolher=True)  # noqa: SLF001
    vista.copiar_ligacao(True)
    vista._pecas_da_ligacao({i for q in lugares for i in q}, True)  # noqa: SLF001
    olhar((6.0, 2.5, 3.3), 95.0)
    foto("1-copiando-com-vinculo")
    assert vista.aplicar_ligacao(), vista.statusBar().currentMessage()
    vista._esc()  # noqa: SLF001
    vista._mostrar_ligacao(e.ligacoes_metalicas[0], escolher=True)  # noqa: SLF001
    vista.painel_ligacao.campos["espessura"].definir_valor(25.0)
    vista.painel_ligacao._ao_mudar()  # noqa: SLF001
    foto("2-mestre-muda-as-escravas")
    vista.painel_ligacao._escrever(e.ligacoes_metalicas[0].parametros)  # noqa: SLF001
    escrava = e.ligacoes_metalicas[2]
    vista._peca_clicada_3d(escrava.criadas["CH"], False)  # noqa: SLF001
    c = next(x for x in e.chapas_metalicas if x.id == escrava.criadas["CH"])
    olhar(c.origem, 420.0)
    foto("3-escrava")
    lista = j.ligacoes.abrir_lista()
    lista.resize(1300, 620)
    lista.arvore.expandAll()
    foto("4-lista", lista)
    assert lgm.TOPO == escrava.tipo


if __name__ == "__main__":
    main(sys.argv[1])
