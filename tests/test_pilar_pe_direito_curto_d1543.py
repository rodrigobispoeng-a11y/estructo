"""D-1543 (OBRA-2, 10/12/2026): no lance curto onde o valor do pé-direito não cabe acima do nome do nível de baixo,
o valor vai à direita do fim do nome, sem sobrepor («50» sobre «FUNDAÇÃO» nos pilares da OBRA-2)."""
from __future__ import annotations

import math

import pytest

from estructo.aplicacoes import pilar_detalhe as pd


def _caixas(d):
    """(texto, x0, x1, y0, y1) em cm de papel dos textos do detalhe."""
    out = []
    for o in d.objetos:
        a = o.anotacao
        if a is None or not getattr(a, "texto", None):
            continue
        (x, y), h = a.pontos[0], a.altura_texto / 10.0
        x, y = x / d.m, y / d.m
        w = pd.largura(a.texto, h)
        if abs(getattr(a, "angulo", 0.0) - math.pi / 2) < 1e-6:
            out.append((a.texto, x - h, x, y, y + w))
        else:
            out.append((a.texto, x, x + w, y, y + h))
    return out


@pytest.mark.parametrize("modelo", [pd.MODELO_LANCE, pd.MODELO_PRUMADA])
def test_lance_curto_valor_fora_do_nome_do_nivel(modelo):
    d = pd._Det(50, 25, pd.ESTILOS[modelo])
    x_a = 5.0
    x_n = x_a - d.estilo.nivel_a_seta
    y0, y1 = 0.0, 0.92                      # 46 cm a 1:50
    pd._nivel(d, "FUNDACAO", y0, x_n, x_a + 3)
    pd._nivel(d, "TERREO", y1, x_n, x_a + 3)
    pd._pe_direito(d, y0, y1, x_a, 46)
    caixas = {t: c for t, *c in _caixas(d)}
    nome = next(c for t, c in caixas.items() if t.upper().startswith("FUNDA"))
    valor = caixas["46"]
    assert valor[0] >= nome[1] + pd.FOLGA_PE_DIREITO_CURTO - 1e-9         # à direita do fim do nome
    assert y0 < (valor[2] + valor[3]) / 2 < y1                              # no meio do lance


def test_lance_alto_continua_na_seta():
    d = pd._Det(50, 25, pd.ESTILOS[pd.MODELO_LANCE])
    pd._pe_direito(d, 0.0, 6.8, 5.0, 340)
    (_t, x0, x1, _y0, _y1), = [c for c in _caixas(d) if c[0] == "340"]
    assert x0 < 5.0 < x1
