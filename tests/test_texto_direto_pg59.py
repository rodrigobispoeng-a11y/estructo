"""PG.59 (24/12/2026): o texto canônico dos itens escrito direto, sem os dicionários e o `json`. Oráculo: a conta de
antes (`_canonico_direto` + `_ajustar` + `json.dumps`), item a item, com os campos que saem do texto quando vazios."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from estructo.analitico import contrato as ct


def _antes(nome, item):
    dados = ct._canonico_direto(item)
    if isinstance(dados, dict):
        ct._ajustar(nome, dados)
    return ct._json(dados)


ORIGEM = (ct.OrigemAnalitica("P1 \"ç\" \\ \n\x07 é", 3, "barra", (0.1 + 0.2, -0.0), 1, -1, "trecho\tviga"),)
MOLA = ct.MolaLigacao("P1", 1 / 3, 4.0, redmol_z=None, coeficientes=(("RX", "RY", 1e-17),), fator_torcao=0.0,
                      medidas_g11=((1.0, 2.0),))
BARRA = ct.BarraAnalitica("B1", "portico", "N1", "N2", (0.0, 1e-12, 1e22), "S1", "M1", "eb", (True, False) * 3,
                          (False,) * 6, None, MOLA, None, "O1", (("ELU", (1.0, 0.4, 1 / 7, 0.01)),), "viga", ORIGEM)


@pytest.mark.parametrize("nome, item", [
    ("barras", BARRA),
    ("barras", replace(BARRA, mola_i=replace(MOLA, fator_torcao=0.35), largura_tributaria=0.5, fixidez_i=(0.5, 4.0),
                       articulacao_j=(0.0, 1.0, 1.0, 1.0, 5.0), momento_imposto_i=(0.25,),
                       inercia_faixas=(0.1, 0.2, 0.3, 0.4))),
    ("barras", replace(BARRA, mola_j=replace(MOLA, fator_torcao=1e-15), inercia_faixas=())),
    ("casos", ct.CasoAnalise("PP", "ELU")),
    ("casos", ct.CasoAnalise("Água", "ELU", tipo="variável", psi=(0.5, 0.4, 0.3))),
    ("cargas", ct.CargaBarra("Q1", "PP", "B1", (0.0, -1e-10, -7.123456789049), ORIGEM, (0.25, 1))),
    ("cargas", ct.CargaBarra("Q1", "PP", "B1", (np.float64(1 / 3), 0, -3), ORIGEM)),
    ("nos", ct.NoAnalitico("N1", 1e15, 123456789.123456789, -1e-9, (True,) * 6, "c", "t", 0, ORIGEM * 2)),
    ("parametros", ct.Parametro("x", {"b": (1, 2.5), "a": None, "elemento_revisao": 3}, "f")),
])
def test_texto_direto_igual_ao_do_json(nome, item):
    assert ct._texto_novo(nome, item) == _antes(nome, item)


@pytest.mark.parametrize("ruim", [float("nan"), float("inf")])
def test_numero_que_o_json_recusa(ruim):
    with pytest.raises(ValueError):
        ct._texto_novo("cargas", ct.CargaBarra("Q1", "PP", "B1", (0.0, 0.0, ruim), ORIGEM))
