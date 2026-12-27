"""Capturas da MET.26 (selecionar conjunto): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met26.py <pasta>."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(pasta: str) -> None:
    from capturar_met25 import montar
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    p, _e, _h, _v = montar()
    j = JanelaPrincipal()
    j.resize(1680, 940)
    j.show()
    j.definir_projeto(p)
    e = j.projeto.edificios[0]
    j.definir_arranjo("Planta e 3D")
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)

    def foto(janela, nome: str) -> None:
        QTest.qWait(1500)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"met26-{nome}.png"))
    QTest.qWait(2500)                       # o 3D monta depois da planta
    chapa = e.chapas_metalicas[0].id
    j._selecionar_do_3d({chapa})  # noqa: SLF001
    j.conjuntos.selecionar()
    foto(j, "principal-selecionado")
    j.conjuntos.isolar()
    foto(j, "principal-isolado")
    j.conjuntos.reexibir()
    j._selecionar_do_3d({chapa})  # noqa: SLF001
    j.conjuntos.ocultar()
    foto(j, "principal-oculto")
    j.conjuntos.reexibir()
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1680, 940)
    vista._peca_clicada(chapa, False)  # noqa: SLF001
    vista.selecionar_conjunto()
    foto(vista, "vista-selecionado")
    vista.abrir_3d()
    foto(vista, "vista-3d")


if __name__ == "__main__":
    main(sys.argv[1])
