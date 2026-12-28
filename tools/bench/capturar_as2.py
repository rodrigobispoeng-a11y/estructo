"""Capturas da AS.2 (marcas fixas das peças de aço): python tools/bench/capturar_as2.py <pasta>, com QT_SCALE_FACTOR=2 para a mensagem."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(pasta: str) -> None:
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from capturar_met25 import montar

    from estructo.modelo import comandos as cm
    from estructo_ui.janelas.pecas_soldadas import JanelaPecasEConjuntos
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    p, e, h, _v = montar()

    def gravar(w, nome: str) -> None:
        for _ in range(4):
            app.processEvents()
        w.grab().save(str(saida / f"{nome}.png"))
    j = JanelaPecasEConjuntos(p, e, lambda d: (h.executar(d), True)[1], marcas=True)
    j.resize(1180, 600)
    j.show()
    gravar(j, "as2-1-provisorias")
    j.marcas.numerar()
    # a revisão depois de numerar: uma chapa mais grossa no P1 e o perfil da viga V1 do mezanino
    h.executar(cm.alterar(e, e.chapas_metalicas[0].id, espessura=16.0))
    h.executar(cm.alterar(e, e.pavimentos[1].vigas[0].id, perfil="W 310 × 52,0"))
    j.recarregar()
    gravar(j, "as2-2-a-rever")
    vigas = [k for k, x in enumerate(j.marcas.linhas) if x.funcao == "Viga"]
    j.marcas.escolher([i for k in vigas[:2] for i in j.marcas.linhas[k].ids])
    c = j.marcas.comparar()
    gravar(c, "as2-3-comparar")
    c.close()
    j.marcas.numerar()
    j.marcas.escolher([e.pilares[0].id])
    gravar(j, "as2-4-em-dia")
    menu = j.marcas.menu_principal()
    menu.show()
    gravar(menu, "as2-5-principal")


if __name__ == "__main__":
    main(sys.argv[1])
