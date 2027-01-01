"""Uma treliça de duas águas e um meio banzo inclinado em IFC2X3 como saem do Tekla Structures: nada aqui vem de obra. Medidas em mm.

A treliça, no plano y = 2.000, vai de x = 0 a 12.000: o eixo do banzo inferior na cota 5.000 e o do superior em 5.600 nos apoios e 6.200 na cumeeira (10 %), os
dois em U 150 × 60 × 3; montantes a cada 2.000 e uma diagonal por vão em L 50 × 50 × 3. Terças a cada 2.000 sobre o banzo. O meio banzo, um conjunto de
dois perfis W, sobe 800 em 6.000. Quatro parafusos 1/2" × 4" prendem 10 mm de chapas."""
from __future__ import annotations

from itertools import pairwise

import ifc_metalico_sintetico as si
import ifc_tekla_sintetico as tk
import numpy as np

L, EIXO_Y, BAIXO, NO_APOIO, NA_CUMEEIRA, VAO = 12000.0, 2000.0, 5000.0, 600.0, 1200.0, 2000.0
U, CANTONEIRA = (150.0, 60.0, 3.0), (50.0, 3.0)
MEIO_BANZO = (6000.0, 800.0)
LEVE = ""                                        # «inferior» ou «superior»: o banzo que sai em U 150 × 50 × 2
COMPRIDO, CHAPAS = 101.6, (5.0, 5.0)


def altura(x: float) -> float:
    """mm entre os eixos dos banzos em x."""
    return NO_APOIO + (NA_CUMEEIRA - NO_APOIO) * min(x, L - x) / (L / 2)


def _u(h, b, t):
    y = h / 2
    return [(0, -y), (b, -y), (b, t - y), (t, t - y), (t, y - t), (b, y - t), (b, y), (0, y)]


def _l(b, t):
    c = b / 2
    return [(-c, -c), (c, -c), (c, t - c), (t - c, t - c), (t - c, c), (-c, c)]


def gravar(caminho) -> None:
    a = tk._Tekla()
    y = (0.0, 1.0, 0.0)

    def barra(nome, perfil, marca, contorno, p, q, aco="STEEL/A36"):
        p, q = np.array(p, float), np.array(q, float)
        c = float(np.linalg.norm(q - p))
        return a.peca("IfcBeam", nome, perfil, marca, contorno, c, tuple(p), tuple((q - p) / c), y, aco)

    def no(x, v):
        return (x, EIXO_Y, BAIXO + v)
    u, cant = _u(*U), _l(*CANTONEIRA)
    meio, trelica = L / 2, "TRELIÇA"
    de_baixo, de_cima = (("U150X50X2", _u(150.0, 50.0, 2.0)) if LEVE == q else ("U150X60X3", u) for q in ("inferior", "superior"))
    pecas = [barra(trelica, de_baixo[0], "10", de_baixo[1], no(0, 0), no(L, 0)), barra(trelica, de_cima[0], "11", de_cima[1], no(0, NO_APOIO), no(meio, NA_CUMEEIRA)),
             barra(trelica, de_cima[0], "12", de_cima[1], no(meio, NA_CUMEEIRA), no(L, NO_APOIO))]
    xs = np.arange(0.0, L + 1, VAO)
    for k, x in enumerate(xs):
        z = min(max(x, 30.0), L - 30.0)
        pecas.append(barra(trelica, "L50X3", f"2{k}", cant, no(z, 75.0), no(z, altura(x) - 75.0)))
    for k, (x1, x2) in enumerate(pairwise(xs)):
        p, q = (x1, x2) if x2 <= meio else (x2, x1)
        pecas.append(barra(trelica, "L50X3", f"3{k}", cant, no(p + np.sign(q - p) * 120.0, altura(p) - 90.0), no(q - np.sign(q - p) * 120.0, 90.0)))
    a.conjunto("V1", pecas)
    for x in xs:
        v = BAIXO + altura(x) + 75.0 + 100.0
        a.conjunto("V2", (a.peca("IfcBeam", "TERÇA", "C200X75X20X2", "40", tk._ue(*tk.TERCA), 4000.0, (x, 4000.0, v), (0, -1, 0), (1, 0, 0)),))
    (dx, dz), w = MEIO_BANZO, si._i()
    r = np.array([dx, 0.0, dz]) / np.hypot(dx, dz)
    cima = np.array([-r[2], 0.0, r[0]])
    de_cima = np.array([0.0, 8000.0, 5000.0])
    a.conjunto("V3", [a.peca("IfcBeam", "MEIO BANZO", "W310X38.7", m, w, float(np.hypot(dx, dz)), tuple(de_cima + k * cima * si.H), tuple(r), y, "STEEL/A572-GR.50")
                      for k, m in enumerate(("50", "51"))])
    for px in (0.0, L):
        a.conjunto("P1", (a.peca("IfcColumn", "PILAR", "W310X38.7", "1", w, 3000.0, (px, 0.0, 0.0), (0, 0, 1), (0, -1, 0), "STEEL/A572-GR.50"),))
    for k in range(2):
        a.conjunto("V5", (a.peca("IfcPlate", "CHAPA", "CH5X200", "60", si._ret(200.0, 200.0), CHAPAS[k], (3000.0, 9000.0, 1000.0 - 5.0 * (k + 1)), (0, 0, 1), (1, 0, 0)),))
    for x, z in ((-60, -60), (60, -60), (60, 60), (-60, 60)):
        a.parafuso((3000.0 + x, 9000.0 + z, 1000.0), (0, 0, -1), (1, 0, 0), [(0.0, CHAPAS[0]), (CHAPAS[0], CHAPAS[1])], COMPRIDO)
    a.f.write(str(caminho))
