"""D-1477 (10/12/2026, OBRA-2 × entrega): a planta de fôrmas que não cabe em 1:50 na A1 vai para a A0 em 1:50, como as
folhas 010 a 012 da entrega (antes caía para 1:100 na A1).

Oráculos (A1 841 × 594, moldura 25–831 × 10–584, afastamento 10 → largura útil 786; A0 1189 × 841, notas a partir de
x = 999 → largura útil de 35 a 989 = 954 mm):
- planta 45 m × 25 m em 1:50 = 900 × 500 mm: não cabe na A1 (900 > 786), cabe na A0 → folha A0, planta em 1:50;
- planta 30 m × 15 m = 600 × 300 mm: cabe na A1 → folha A1;
- planta 80 m × 20 m = 1600 × 400 mm: não cabe nem na A0 → folha A1 e a planta na escala seguinte em que cabe (como
  antes): 1:100 = 800 > 786, 1:150 = 533 cabe.
"""
from __future__ import annotations

import pytest

from estructo.desenho import folha as fl
from estructo.desenho import gerar_folhas as gf
from estructo.modelo.pranchas import CriteriosPranchas
from tests.test_planta_corte_na_folha_27_11 import _edificio, _retangulo


def _gerar(largura_m, altura_m):
    projeto, ed, pav, hist = _edificio()

    def planta(pid, escala=50):
        return _retangulo(largura_m * 1000, altura_m * 1000), escala

    def corte(pid):
        return _retangulo(30000, 40000, "CORTE")
    r = gf.gerar(ed, {"formas"}, [pav.id], CriteriosPranchas(), planta=planta, corte=corte)
    ed.folhas.extend(r.novas)
    if not r.diferenca.vazia:
        hist.executar(r.diferenca)
    folha = r.novas[0]
    docs = {d.id: d for d in ed.documentos}
    vista = next(v for v in fl.vistas_da_folha(ed, folha.id) if docs[v.documento_id].tipo == "planta_formas")
    return folha, vista, r


@pytest.mark.parametrize("largura, altura, formato, escala", [(45, 25, "A0", 50), (30, 15, "A1", 50),
                                                               (80, 20, "A1", 150)])
def test_formato_da_folha_pela_planta_d1477(largura, altura, formato, escala):
    folha, vista, r = _gerar(largura, altura)
    assert folha.formato == formato
    assert vista.escala == escala
    assert any("folha em A0" in linha for linha in r.resumo) == (formato == "A0")
