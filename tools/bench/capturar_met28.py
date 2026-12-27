"""Capturas da MET.28 (macros de ligação na vista de trabalho): xvfb-run -a -s "-screen 0 1760x1000x24" python
tools/bench/capturar_met28.py <pasta>."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_macros_de_ligacao_met28 import galpao
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    j = JanelaPrincipal()
    j.definir_projeto(galpao().projeto)
    e = j.projeto.edificios[0]
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)

    def foto(nome: str) -> None:
        QTest.qWait(900)
        app.primaryScreen().grabWindow(vista.winId()).save(str(saida / f"met28-{nome}.png"))

    def perto(ponto, escala: float, giro: float = 215.0, altura: float = 22.0) -> None:
        q = vista.quadro_3d
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = tuple(ponto), escala

    mez, cob = e.pavimentos[1], e.pavimentos[2]
    pilares, barra = list(e.pilares), {b.nome: b for b in e.barras_metalicas}
    p1 = pilares[0]
    vista.abrir_3d()

    def criar(tipo, pecas, foto_antes: str = "", olhar=None, **valores) -> None:
        vista.usar(tipo)
        painel = vista.painel_ligacao
        painel._escrever({**painel.valores(), **valores})  # noqa: SLF001
        vista._pecas_da_ligacao({x.id for x in pecas}, True)  # noqa: SLF001
        if olhar:
            perto(*olhar)
        if foto_antes:
            foto(foto_antes)
        assert vista.aplicar_ligacao(), vista.statusBar().currentMessage()

    criar(lgm.BASE, pilares, "base-criando", ((0, 0, 0.35), 420.0), furos_graute="2")
    vista._peca_clicada_3d(e.chapas_metalicas[0].id, False)  # noqa: SLF001
    perto((0, 0, 0.2), 700.0, 215.0, 35.0)
    foto("base-pronta")
    criar(lgm.TOPO, [mez.vigas[0], *pilares[:3]], "topo-varias", ((3.0, 0, 3.6), 110.0))
    criar(lgm.SIMPLES, [mez.vigas[2], mez.vigas[0]])
    perto((3.0, 0.0, 3.85), 700.0, 200.0, 30.0)
    foto("viga-na-viga-com-recorte")
    criar(lgm.TALAS, [mez.vigas[1]], posicao=1500.0)
    perto((1.5, 5.0, 3.85), 700.0, 230.0, 25.0)
    foto("talas")
    criar(lgm.NO, [p1, barra["D1"]])
    perto((0.2, 0.0, 0.45), 800.0, 255.0, 12.0)
    foto("chapa-de-no")
    criar(lgm.EMENDA_TOPO, [cob.vigas[0]])
    vista.abrir_vista(next(v for v in vista.vistas if v.nome == "Pilares P1, P2, P3"))
    vista.usar(qd.SELECIONAR)
    vista._peca_clicada(next(c.id for c in e.chapas_metalicas if c.nome.startswith("CT1.")), False)  # noqa: SLF001
    q = vista.quadro_plano
    q.grab()
    q._ajustar = False  # noqa: SLF001
    foto("vista-plana")


if __name__ == "__main__":
    main(sys.argv[1])
