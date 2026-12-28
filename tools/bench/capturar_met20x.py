"""Capturas da MET.20x (a sapata associada afastada da face do pilar metálico da divisa): python tools/bench/capturar_met20x.py <pasta>.

Os dois pilares do galpão dos testes, sem dados de obra: o detalhe da sapata em DXF e PNG e a janela dela em PNG."""
from __future__ import annotations

import sys
from pathlib import Path

import capturar_met20l as base


def detalhes() -> dict:
    from estructo.aplicacoes import do_modelo as dm
    from estructo.aplicacoes import sapata as sa
    from estructo.aplicacoes import sapata_desenho as sd
    from test_sapata_associada_afastada_met20x import associada
    g = associada()
    f = g.e.pavimentos[0]
    return {"associada": sd.documento(sa.detalhar(dm.dados_da_sapata(g.e, f.id, f.sapatas[0], sa.dados_iniciais())))}


def janela(pasta: str) -> None:
    from PySide6.QtWidgets import QApplication

    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from test_sapata_associada_afastada_met20x import associada
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    g = associada()
    j = JanelaPrincipal()
    j.definir_projeto(g.projeto)

    def capturar(d) -> bool:
        d.pela_placa.setChecked(True)
        d.show()
        app.processEvents()
        d.grab().save(str(Path(pasta) / "MET.20x-janela.png"))
        return False
    j.editar_sapata(g.e.pavimentos[0].sapatas[0].id, capturar)


if __name__ == "__main__":
    base.PREFIXO, base.detalhes = "MET.20x", detalhes
    base.main(sys.argv[1])
    janela(sys.argv[1])
