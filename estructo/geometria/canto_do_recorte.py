"""O canto de dentro do recorte da viga de aço, arredondado (MET.29g): o raio que cabe e o arco em lados, um só para o 3D, a prancha e o CNC. Sem Qt.

O canto vivo concentra tensão e não se fabrica: a sugestão é a do cálculo (D-3234), 20 mm ou o que couber entre a alma cortada e a mesa.
"""
from __future__ import annotations

import math

RAIO = 20.0              # mm: o que o CYPE Connect propõe
LADOS = 8                # do quarto de volta; no CNC eles voltam a ser um arco
SOBRA_RETA = 5.0         # mm, da ponta da viga ao começo do arco


def raio_que_cabe(cortes, comprimento: float = math.inf) -> float:
    """mm, de 5 em 5. `cortes`: [(altura do recorte, espessura da mesa)]; `comprimento`: o do recorte na viga."""
    altura = limite(cortes)
    if math.isinf(altura):
        return 0.0
    return max(0.0, 5.0 * math.floor(min(RAIO, altura, comprimento - SOBRA_RETA) / 5 + 1e-9))


def limite(cortes) -> float:
    """mm da borda cortada da alma à mesa, no menor dos recortes; infinito sem recorte."""
    return min((q - t for q, t in cortes if q > 0), default=math.inf)


def arco(dentro: float, nivel: float, para: float, sobe: float, raio: float) -> list[tuple[float, float]]:
    """[(s, v)] da borda da alma ao fim do recorte. `dentro`: o s em que o recorte acaba; `para`: ±1, o sentido de s da ponta para dentro;
    `sobe`: ±1, para que lado de v fica a mesa."""
    voltas = [math.pi / 2 * i / LADOS for i in range(LADOS + 1)]
    return [(dentro - para * raio * (1 - math.sin(a)), nivel + sobe * raio * (1 - math.cos(a))) for a in voltas]


def fim_do_recorte(ate: float, tan: float, v0: float, v1: float) -> float:
    """A distância da face do apoio, no eixo da viga, em que o recorte entre os níveis `v0` e `v1` acaba. Ele acaba no esquadro da viga, que inclinada (`tan`) põe
    uma quina dele mais perto do apoio que a outra: `ate` é a da mais perto, a que passa rente à mesa dele (D-4371)."""
    sen = tan / math.hypot(1.0, tan)
    return ate + max(sen * v0, sen * v1)
