"""IU.F142 (20/12/2026, medição no notebook): `parede_curva` guardada pelo valor da planta. A montagem de um lote da vista
3D perguntava a todos os prismas do lote a cada comando (mover pilar no TÉRREO da OBRA-7 importada: «3D montar» 36–50 →
14–18 ms na nuvem). Oráculo: a conta direta pelos anéis (a mesma de antes), em retângulo, círculo de 48 lados, quina
viva de 90°, prisma com furo circular, sentido horário e contorno fechado repetindo o 1º ponto."""
from __future__ import annotations

import math

from estructo.geometria import malha3d as m3
from estructo.geometria.solidos import Prisma


def _prisma(contorno, furos=()):
    return Prisma("p:1:0", "p", "Pilar", "pav", 0, tuple(contorno), tuple(tuple(f) for f in furos), 0.0, 3.0)


def _circulo(cx, cy, r, n=48, horario=False):
    pts = [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
    return pts[::-1] if horario else pts


CASOS = {
    "retangulo": ([(0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5)], (), False),
    "circulo": (_circulo(0, 0, 0.3), (), True),
    "circulo horario": (_circulo(0, 0, 0.3, horario=True), (), True),
    "L": ([(0, 0), (1, 0), (1, 0.2), (0.2, 0.2), (0.2, 1), (0, 1)], (), False),
    "retangulo com furo circular": ([(0, 0), (2, 0), (2, 2), (0, 2)], [_circulo(1, 1, 0.2, horario=True)], True),
    "fechado": ([(0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5), (0, 0)], (), False),
}


def test_igual_a_conta_direta():
    for nome, (contorno, furos, esperado) in CASOS.items():
        p = _prisma(contorno, furos)
        direto = m3._parede_curva_aneis(m3._aneis(p))
        assert direto is esperado, nome
        assert m3.parede_curva(p) is esperado, nome
        assert m3.parede_curva(p) is esperado, nome          # 2ª vez: da memória


def test_planta_repetida_vem_da_memoria():
    m3._parede_curva_da_planta.cache_clear()
    contorno = tuple(_circulo(0, 0, 0.3))
    for k in range(5):                                    # o mesmo pilar em 5 pavimentos (só a cota muda)
        p = Prisma(f"p:{k}:0", "p", "Pilar", f"pav{k}", 0, contorno, (), 3.0 * k, 3.0 * k + 3.0)
        assert m3.parede_curva(p)
    info = m3._parede_curva_da_planta.cache_info()
    assert info.misses == 1 and info.hits == 4


def test_planta_em_listas_faz_a_conta_direta():
    class Solto:
        contorno = [[0, 0], [0.2, 0], [0.2, 0.5], [0, 0.5]]
        furos = []
    assert m3.parede_curva(Solto()) is False
