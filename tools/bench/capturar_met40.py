"""MET.40: a caixa cinza da ligação, na vista de trabalho (3D, plana, joelho e base) e na janela 3D.

xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met40.py <pasta de saída>"""
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(saida: Path) -> None:
    from PySide6.QtCore import QSettings
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_joelho_e_cumeeira_as4h import portico
    from test_macros_de_ligacao_met28 import fazer, galpao

    from estructo.aplicacoes import caixa_da_ligacao as cx
    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho.quadro import SELECIONAR
    aplicar_tema(app)

    def abrir(projeto):
        j = JanelaPrincipal(QSettings(tempfile.mktemp(), QSettings.Format.IniFormat))
        j.definir_projeto(projeto)
        v = j.abrir_vista_de_trabalho()
        v.resize(1700, 960)
        v.acao_rotulos.setChecked(False)
        v.abrir_3d()
        v.caixa_nomes.setChecked(False)
        v.usar(SELECIONAR)
        return j, j.projeto.edificios[0], v

    def foto(w, nome):
        QTest.qWait(600)
        app.primaryScreen().grabWindow(w.winId()).save(str(saida / f"met40-{nome}.png"))

    def olhar(q, caixa, escala, giro, altura):
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        pontos = [p for r in caixa.arestas for p in r]
        q.camera.alvo, q.camera.escala = tuple(sum(c) / len(pontos) for c in zip(*pontos)), escala
        q.update()

    g = galpao()
    topo, base, simples = (fazer(g, *x)[0] for x in ((lgm.TOPO, g.v1, g.p1), (lgm.BASE, g.p1), (lgm.SIMPLES, g.v3, g.v1)))
    j, _e, v = abrir(g.projeto)
    for nome, x, escala in (("1-chapa-de-topo", topo, 900.0), ("2-base", base, 700.0), ("3-viga-na-viga", simples, 1300.0)):
        v._peca_clicada(x.criadas["CH"], False)  # noqa: SLF001
        olhar(v.quadro_3d, v.quadro_3d.editor.caixas[0], escala, 215.0, 22.0)
        foto(v, nome)
    v._escolher_pela_caixa(v.quadro_3d.editor.caixas[0], False)  # noqa: SLF001
    foto(v, "3b-ligacao-inteira")
    v._peca_clicada("", False)  # noqa: SLF001
    foto(v, "4-sem-escolher")
    onde = v.quadro_3d.editor.na_tela([sum(c) / 24 for c in zip(*(p for r in cx.das_pecas(_e, [simples.id])[0].arestas for p in r))]).toPoint()
    QTest.mouseMove(v.quadro_3d, onde)
    foto(v, "7-mouse-na-ligacao")
    v.hide()
    janela = j.abrir_vista3d_em_janela()
    janela.resize(1500, 940)
    janela.show()
    QTest.qWait(1500)
    vista = janela.vista
    j._ao_clicar_elemento(topo.criadas["CH"], False)  # noqa: SLF001
    QTest.qWait(300)
    vista.enquadrar(vista.cena.selecao)
    foto(janela, "5-janela-3d")
    j._ao_clicar_elemento("", False)  # noqa: SLF001
    centro = [sum(c) / 24 for c in zip(*(p for r in cx.das_pecas(_e, [topo.id])[0].arestas for p in r))]
    vista.renderer.definir_camera(replace(vista.renderer.camera(), escala_ortogonal=3 * vista.renderer.camera().escala_ortogonal))
    vista.apontar_caixa(*map(round, vista.renderer.ponto_na_tela(centro)))
    foto(janela, "8-janela-3d-mouse")
    janela.hide()

    _j, e, v = abrir(portico().projeto)
    novas = gl.candidatas(e, lgm.JOELHO, [b.id for b in e.barras_metalicas], {})
    v.executor(lgm.lancar(e, novas[:1]))
    v.recarregar()
    v._mostrar_ligacao(e.ligacoes_metalicas[0], escolher=True)  # noqa: SLF001
    olhar(v.quadro_3d, v.quadro_3d.editor.caixas[0], 420.0, 250.0, 18.0)
    foto(v, "6-joelho")


if __name__ == "__main__":
    destino = Path(sys.argv[1])
    destino.mkdir(parents=True, exist_ok=True)
    main(destino)
