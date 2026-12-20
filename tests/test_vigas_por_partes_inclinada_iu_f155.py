"""IU.F155 (20/12/2026): diferenças da conta das vigas por partes (M3) × a conta inteira depois do grip numa viga
inclinada. Esticar uma viga inclinada na mesma reta refaz a direção do trecho com o comprimento novo, e ela muda no
último algarismo: o ângulo do apoio dela numa viga a 6 m da ponta (OBRA-2) e o canto da outra ponta, arredondado a 6
casas (OBRA-1), mudavam sem que a viga que os lê fosse refeita.

Oráculos: os pedaços mexidos conferidos à mão (o lado inclinado inteiro; o horizontal e o vertical só com o pedaço
ganho); os vértices mudados de dois contornos à mão; e a conta inteira (`planta._vigas_da_planta`) depois de cada grip
numa viga inclinada comprida, como no M3."""
from __future__ import annotations

import math
from types import SimpleNamespace

from estructo import planta as pl
from test_planta_por_partes_m3 import _copias_lado_a_lado, obra  # noqa: F401  (fixture)
from test_planta_por_partes_ms2 import _pavimento_cheio


def _caixas(pedacos):
    return sorted(pl._caixa_crescida(p, 0.0) for p in pedacos)


def test_lado_inclinado_esticado_conta_inteiro():
    # (0,0)-(3,4) esticado na mesma reta até (6,8): o lado inteiro (caixa do antigo e do novo), não só o pedaço ganho
    assert _caixas(pl._pedacos_mexidos([(0, 0), (3, 4)], [(0, 0), (6, 8)], False)) == [(0.0, 0.0, 6.0, 8.0)]
    # na horizontal e na vertical a direção é exata: só o pedaço ganho, como no IU.F118
    assert _caixas(pl._pedacos_mexidos([(0, 0), (10, 0)], [(0, 0), (12, 0)], False)) == [(10.0, 0.0, 12.0, 0.0)]
    assert _caixas(pl._pedacos_mexidos([(0, 0), (0, 5)], [(0, -1), (0, 5)], False)) == [(0.0, -1.0, 0.0, 0.0)]
    # trecho inclinado no meio de uma polilinha: ele e os vizinhos inteiros (a esquadria entre eles muda)
    assert _caixas(pl._pedacos_mexidos([(0, 0), (4, 0), (7, 4)], [(0, 0), (4, 0), (10, 8)], False)) == [
        (0.0, 0.0, 4.0, 0.0), (4.0, 0.0, 10.0, 8.0)]


def test_vertices_mudados():
    a = SimpleNamespace(contornos=(((0.0, 0.0), (1.0, 0.0), (1.0, 1.0)),))
    b = SimpleNamespace(contornos=(((0.0, 0.0), (1.0, 0.0), (1.0, 1.000001)),))
    assert sorted(pl._vertices_mudados(a, b)) == [(1.0, 1.0, 1.0, 1.0), (1.0, 1.000001, 1.0, 1.000001)]
    assert pl._vertices_mudados(a, a) == [] and pl._vertices_mudados(None, b) == []


def test_grip_na_viga_inclinada_igual_a_conta_inteira(obra, monkeypatch):  # noqa: F811
    from estructo.modelo import comandos as cm
    from estructo.modelo.contorno_lajes import ajustar_lajes
    from estructo.modelo.elementos import Viga
    monkeypatch.setenv("ESTRUCTO_CONFERIR_PLANTA", "0")
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    h = cm.Historico(obra)
    _copias_lado_a_lado(h, ed, pav)
    xs = [q[0] for v in pav.vigas for q in v.pontos]
    ys = sorted({q[1] for v in pav.vigas for q in v.pontos})
    # uma viga inclinada (1:7) atravessando as 4 cópias, com pontas de 8 casas como as importadas
    a = (round(min(xs) - 0.5, 8) + 0.12345678, ys[0] + 0.71234567)
    b = (round(max(xs) + 0.5, 8) + 0.87654321, a[1] + (max(xs) - min(xs) + 1.0) / 7.0)
    viga = Viga(nome="V900", pontos=[a, b], b=0.14, h=0.4)
    h.executar(cm.criar(ed, viga, pav.id))
    pl._VIGAS_GUARDADAS.clear()
    pl.figuras_da_planta(ed, pav.id)
    for i, passo in ((1, 0.05), (0, 0.3), (1, -0.05), (0, -0.2), (1, 1.0)):
        (x, y), (x1, y1) = viga.pontos[i], viga.pontos[1 - i]
        d = math.hypot(x - x1, y - y1)
        alvo = (x + (x - x1) / d * passo, y + (y - y1) / d * passo)
        h.executar(ajustar_lajes(ed, cm.mover_vertice(ed, viga.id, i, alvo, pav.id)))
        figuras = [f for f in pl.figuras_da_planta(ed, pav.id) if f.camada == "ativo" and f.tipo == "Viga"]
        assert figuras == pl._vigas_da_planta(pav, pl._figuras_pilares(ed, pav)), (i, passo)
