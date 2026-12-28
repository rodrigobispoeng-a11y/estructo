"""Capturas da MET.20p (a placa de base e os chumbadores no detalhe da viga alavanca): python tools/bench/capturar_met20p.py <pasta>.

Os dois pilares do galpão dos testes, sem dados de obra. O detalhe sai em DXF e em PNG."""
from __future__ import annotations

import sys

import capturar_met20l as base


def detalhes() -> dict:
    from estructo.aplicacoes import alavanca_desenho as avd
    from test_placa_na_viga_alavanca_met20p import dados, obra
    return {"viga-alavanca": avd.novo(*dados(obra()))}


if __name__ == "__main__":
    base.PREFIXO, base.detalhes = "MET.20p", detalhes
    base.main(sys.argv[1])
