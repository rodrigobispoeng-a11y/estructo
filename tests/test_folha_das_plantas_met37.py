"""MET.37: a planta da cobertura cota a distância entre as terças, como a planta de vigas do projeto de exemplo.

Oráculo, na mão: tesouras de 12 m com terças de 1,5 em 1,5 m: 12000 / 1500 = 8 vãos entre 9 terças."""
import math
from collections import Counter

import pytest

from estructo.aplicacoes import metalica_desenho as md
from tests.test_macros_metalicas_met20d import _completo


def test_cobertura_cota_entre_as_tercas():
    p, e, *_ = _completo()
    docs = md.documentos(e, p.criterios)[0]
    [doc] = [d for d in docs if d.nome == "Planta da cobertura"]
    textos = [o.anotacao for o in doc.objetos if o.anotacao is not None]
    entre = [a for a in textos if a.texto == "1500"]
    assert len(entre) == 8
    [y] = {round(a.pontos[0][1], 3) for a in entre}                                  # uma fila só, em cima
    assert y > max(a.pontos[0][1] for a in textos if a.texto.startswith("TÇ.1"))
    assert Counter(a.texto for a in textos)["12000"] == 2                            # entre os eixos segue em cima e embaixo


def test_contraventamento_so_com_o_eixo_tracejado():
    """Pedido do Rodrigo de 26/12/2026: 8 diagonais de 6 × 5 m em planta, de nó a nó. √(6² + 5²) = 7,810 m, a 1:50 são 156,2 mm de papel; com traço de
    3,6 e vão de 1,6 mm são 31 traços cada (30 inteiros em 156,0 mm e a sobra). Uma linha só, e não as duas bordas do perfil."""
    p, e, *_ = _completo()
    [doc] = [d for d in md.documentos(e, p.criterios)[0] if d.nome == "Planta da cobertura"]
    retas = [o.primitiva.pontos for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Linha"]
    tracos = [(a, b) for a, b in retas if abs(abs(a[1] - b[1]) / max(abs(a[0] - b[0]), 1e-9) - 5 / 6) < 0.001]
    assert doc.escala == 50 and len(tracos) == pytest.approx(8 * 31, abs=8)
    x0, x1 = min(q[0] for t in tracos for q in t), max(q[0] for t in tracos for q in t)
    assert x1 - x0 == pytest.approx(12.0, abs=0.06)                                  # chega aos nós, e não às chapas
    assert max(math.dist(a, b) for a, b in tracos) * 1000 / 50 <= 3.61


def test_a_diagonal_interrompida_no_x_sai_inteira_na_elevacao():
    """Pedido do Eng. Rodrigo de 01/01/2027: «Ficou faltando um lado do contraventamento». No galpão do MET.21b o eixo B tem um X embaixo e outro em cima,
    no vão de 6 m: quatro diagonais, duas para cada lado, e cada uma de eixo a eixo dos pilares, 6 m."""
    from tools.bench.capturar_met21b import galpao
    p, e = galpao()
    [doc] = [d for d in md.documentos(e, p.criterios)[0] if d.nome == "Elevação do eixo B"]
    tracos = [sorted(o.primitiva.pontos) for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Linha"]
    inteiros = [(a, b) for a, b in tracos if 0.2 < abs(a[1] - b[1]) / max(abs(a[0] - b[0]), 1e-9) < 0.8
                and math.dist(a, b) * 1000 / doc.escala == pytest.approx(3.6, abs=0.01)]
    diagonais: list[list] = []
    for a, b in inteiros:                                                            # os traços da mesma reta
        for reta in diagonais:
            (x0, y0), (x1, y1) = reta[0]
            if all(abs((x1 - x0) * (q[1] - y0) - (y1 - y0) * (q[0] - x0)) / math.dist((x0, y0), (x1, y1)) < 0.02 for q in (a, b)):
                reta.append((a, b))
                break
        else:
            diagonais.append([(a, b)])
    assert len(diagonais) == 4
    assert sorted(r[0][1][1] > r[0][0][1] for r in diagonais) == [False, False, True, True]
    for r in diagonais:
        xs = [q[0] for t in r for q in t]
        assert max(xs) - min(xs) == pytest.approx(6.0, abs=0.27)                     # menos o último traço, que sai cortado (5,2 mm em 1:50)
