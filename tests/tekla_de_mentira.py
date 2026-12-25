"""Modelos de teste da ponte com o Tekla (TK.1). A leitura sem o Tekla é a de `estructo.tekla.simular`."""
import math

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import barras_metalicas as bm
from estructo.modelo.elementos import LancePilar, Pilar, Viga
from estructo.tekla.simular import leitura  # noqa: F401


def edificio_metalico():
    base, topo = Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Mezanino", 4.0, 4.0, "Mezanino")
    e = Edificio("OBRA-1", pavimentos=[base, topo])
    for k, (x, y, a) in enumerate(((0, 0, 0.0), (6, 0, 0.0), (6, 5, math.pi / 2), (0, 5, math.pi / 2)), start=1):
        e.pilares.append(Pilar(f"P{k}", x=float(x), y=float(y), angulo=a, nasce_pavimento_id=base.id, morre_pavimento_id=topo.id,
                               lances=[LancePilar(topo.id, perfil="W 200 × 35,9")]))
    topo.vigas = [Viga("V1", perfil="W 310 × 38,7", pontos=[(0.0, 0.0), (6.0, 0.0)]),
                  Viga("V2", perfil="U 200 × 50 × 3,00", pontos=[(6.0, 5.0), (0.0, 5.0)], dfs=0.05),
                  Viga("V3", perfil="U 200 × 50 × 3,00", pontos=[(0.0, 0.0), (0.0, 5.0)])]
    e.barras_metalicas = [bm.BarraMetalica(f"B{k}", inicio=a, fim=b, perfil=p, angulo=g, funcao=f) for k, (a, b, p, g, f) in enumerate((
        ((0.0, 0.0, 4.0), (3.0, 0.0, 5.0), "Ue 200 × 75 × 25 × 3,00", 0.0, "Banzo"),
        ((6.0, 0.0, 4.0), (3.0, 0.0, 5.0), 'L 2" × 1/4"', 0.3, "Diagonal"),
        ((3.0, 0.0, 5.0), (3.0, 5.0, 5.0), "U 200 × 50 × 3,00", 1.2, "Terça"),
        ((0.0, 0.0, 0.0), (0.0, 5.0, 4.0), "TC 60,30 × 2,00", 0.0, "Contraventamento"),
        ((6.0, 5.0, 4.0), (6.0, 0.0, 0.0), "TR 100 × 50 × 3,00", -0.5, "Contraventamento")), start=1)]
    return e
