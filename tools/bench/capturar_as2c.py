"""Captura da AS.2c (aviso do detalhe típico cuja chapa mudou): python tools/bench/capturar_as2c.py <pasta>, com QT_SCALE_FACTOR=2 para a mensagem."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]


def main(pasta: str) -> None:
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from capturar_met21b import galpao

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.aplicacoes import numerar_pecas as np_
    from estructo.modelo import Criterio
    from estructo.modelo import comandos as cm
    from estructo_ui.janelas.gerar_detalhamento import JanelaGerarDetalhamento
    from estructo_ui.janelas.gerar_metalica import EscolhaMetalica
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    p, e = galpao()
    cm.Historico(p).executar(np_.numerar(e, p.criterios))
    # só a espessura muda: a chapa de topo de 16 para 19 mm e a de base de 25 para 31,5 mm
    p.criterios += [Criterio("metalicas_detalhe_chapa_topo", 19.0, "edifício", e.id), Criterio("metalicas_detalhe_chapa_base", 31.5, "edifício", e.id)]
    j = JanelaGerarDetalhamento(e, metalica=EscolhaMetalica(e, md.montar(e, p.criterios), p.criterios_pranchas))
    j.marcar({"metalicas"})
    j.show()
    for _ in range(4):
        app.processEvents()
    j.grab().save(str(saida / "as2c-1-chapa-que-mudou.png"))
    j.close()


if __name__ == "__main__":
    main(sys.argv[1])
