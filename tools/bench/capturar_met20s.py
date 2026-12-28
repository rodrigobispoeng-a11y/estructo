"""Capturas da MET.20s (a sapata de divisa afastada da face do pilar metálico): python tools/bench/capturar_met20s.py <pasta>.

Os dois pilares do galpão dos testes, sem dados de obra: o detalhe da viga alavanca em DXF e PNG e a janela da sapata em PNG."""
from __future__ import annotations

import sys
from pathlib import Path

import capturar_met20l as base


def detalhes() -> dict:
    from estructo.aplicacoes import alavanca_desenho as avd
    from test_placa_na_viga_alavanca_met20p import dados
    from test_sapata_divisa_afastada_met20s import afastada
    return {"viga-alavanca": avd.novo(*dados(afastada()))}


def janela(pasta: str) -> None:
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import sapatas as sm
    from estructo_ui.sapatas.lancamento import DialogoSapata
    from estructo_ui.tema.qt import aplicar_tema
    from test_sapata_divisa_afastada_met20s import afastada
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    g = afastada()
    pav = g.e.pavimentos[0]
    s = pav.sapatas[0]
    [p], [secao] = sm.secoes_no_sistema_da_sapata(g.e, pav.id, s)
    d = DialogoSapata(sm.parametros_da_sapata(g.e, pav.id, s) | {"afastamento": None}, pilares=[(p.nome, secao)], editar=s.nome, metalico=True,
                      da_placa=lambda lado: sm.afastamento_da_divisa(g.e, pav.id, s, "Divisa", lado, None))
    d.show()
    app.processEvents()
    d.grab().save(str(Path(pasta) / "MET.20s-janela.png"))


if __name__ == "__main__":
    base.PREFIXO, base.detalhes = "MET.20s", detalhes
    base.main(sys.argv[1])
    janela(sys.argv[1])
