"""Um galpãozinho de aço em IFC2X3 como sai do Tekla Structures: nada aqui vem de obra. Medidas em mm.

Quatro pilares W 310 × 38,7 de 3.000 mm em x = 0 e 6.000 e y = 0 e 4.000, com placa de base e, na face de dentro, uma chapa de 8 mm soldada; duas vigas
W 310 × 38,7 presas nela por dois parafusos 1/2" na alma; uma terça Ue 200 × 75 × 20 × 2 em cima das vigas, com um parafuso em cada; e uma barra de 1/4"
com as duas pontas viradas. O furo é um cilindro do parafuso, e as peças saem sem furo nenhum."""
from __future__ import annotations

import math
from itertools import pairwise

import ifc_metalico_sintetico as si
import numpy as np

ALTURA, VAO, LARGURA = 3000.0, 6000.0, 4000.0
PLACA = (400.0, 300.0, 25.0)
CHAPA = (100.0, 160.0, 8.0)                      # largura, altura e espessura
FOLGA, EIXO_DA_VIGA = 10.0, 2700.0
FURO, PARAFUSO = 14.3, 12.7
NA_CHAPA = ((60.0, 50.0), (60.0, -50.0))         # (da face da mesa, do eixo da viga) de cada parafuso
TERCA = (200.0, 75.0, 20.0, 2.0)
DOBRADA = ((0.0, 0.0, 0.0), (100.0, 0.0, 0.0), (100.0, 1500.0, 0.0), (200.0, 1500.0, 0.0))      # a linha do eixo da barra, com dobras de 90°
PERNA = 5.0


def _ue(h, b, d, t):
    """O contorno do Ue com a alma em x = 0 e as mesas para +x."""
    y = h / 2
    return [(0, -y), (b, -y), (b, d - y), (b - t, d - y), (b - t, t - y), (t, t - y), (t, y - t), (b - t, y - t), (b - t, y - d), (b, y - d), (b, y), (0, y)]


class _Tekla(si._Arquivo):
    def __init__(self) -> None:
        super().__init__()
        a = self.f.by_type("IfcApplication")[0]
        a.ApplicationFullName = a.ApplicationIdentifier = "Tekla Structures"

    def props(self, e, nome: str, dados: dict) -> None:
        f = self.f
        tipo = {str: f.createIfcLabel, float: f.createIfcReal}
        valores = [f.createIfcPropertySingleValue(k, None, tipo[type(v)](v), None) for k, v in dados.items()]
        f.createIfcRelDefinesByProperties(self.novo_id(), self.dono, None, None, [e], f.createIfcPropertySet(self.novo_id(), self.dono, nome, None, valores))

    def peca(self, classe, nome, perfil, marca, contorno, comprimento, origem, z, x, aco="STEEL/A36"):
        e = self.corpo(classe, nome, contorno, comprimento, origem, z, x, {})
        e.Description, e.Tag = perfil, marca
        self.props(e, "Tekla Common", {"Grade": aco})
        return e

    def conjunto(self, marca: str, pecas) -> None:
        f = self.f
        c = f.create_entity("IfcElementAssembly", self.novo_id(), self.dono, "Conjunto")
        c.Tag = marca
        self.props(c, "Tekla Assembly", {"Assembly/Cast unit Mark": marca})
        f.createIfcRelAggregates(self.novo_id(), self.dono, None, None, c, list(pecas))

    def eixos(self, origem=(0, 0, 0), z=(0, 0, 1), x=(1, 0, 0)):
        return self.f.createIfcAxis2Placement3D(self.pt(*origem), *(self.f.createIfcDirection([float(v) for v in d]) for d in (z, x)))

    def extrusao(self, area, desde: float, quanto: float):
        return self.f.createIfcExtrudedAreaSolid(area, self.eixos((0, 0, desde)), self.f.createIfcDirection([0.0, 0.0, 1.0]), quanto)

    def parafuso(self, origem, z, x, paredes, comprimento: float) -> None:
        """A face de baixo da cabeça na `origem`, a ponta para `z`; `paredes`: [(onde começa, espessura)] do que ele atravessa."""
        f = self.f
        no_plano = f.createIfcAxis2Placement2D(f.createIfcCartesianPoint([0.0, 0.0]), None)

        def redondo(d):
            return f.createIfcCircleProfileDef("AREA", None, no_plano, d / 2)

        def sextavado(d):
            p = [f.createIfcCartesianPoint([d / 2 * math.cos(math.pi / 3 * k), d / 2 * math.sin(math.pi / 3 * k)]) for k in range(6)]
            return f.createIfcArbitraryClosedProfileDef("AREA", None, f.createIfcPolyline([*p, p[0]]))
        grosso = sum(t for _a, t in paredes)
        itens = [self.extrusao(redondo(PARAFUSO), 0.0, comprimento), self.extrusao(sextavado(22.0), -8.0, 8.0), self.extrusao(sextavado(22.0), grosso, 10.0),
                 *(self.extrusao(redondo(FURO), a, t) for a, t in paredes)]
        forma = f.createIfcProductDefinitionShape(None, None, [f.createIfcShapeRepresentation(self.contexto, "Body", "SweptSolid", itens)])
        e = f.create_entity("IfcMechanicalFastener", self.novo_id(), self.dono, "Bolt", None, None, f.createIfcLocalPlacement(None, self.eixos(origem, z, x)), forma)
        self.props(e, "Tekla Bolt", {"Bolt size": PARAFUSO, "Bolt hole diameter": FURO, "Bolt standard": "A307"})

    def solda(self, a, b, comprimento: float, dos_dois_lados: bool = True) -> None:
        f = self.f
        w = f.create_entity("IfcFastener", self.novo_id(), self.dono, "Weld")
        self.props(w, "Tekla Weld Above Line", {"Size1": PERNA, "Type1": "10"})
        if dos_dois_lados:
            self.props(w, "Tekla Weld Below Line", {"Size2": PERNA, "Type2": "10"})
        self.props(w, "Tekla Weld Common", {"Length": comprimento})
        f.create_entity("IfcRelConnectsWithRealizingElements", self.novo_id(), self.dono, None, None, None, a, b, [w], None)

    def barra_dobrada(self, nome, marca, linha, d: float, lados: int = 16):
        """A barra de seção redonda ao longo de `linha`, com a junta das dobras na bissetriz."""
        f = self.f
        p = np.array(linha, float)
        r = np.diff(p, axis=0)
        r /= np.linalg.norm(r, axis=1)[:, None]
        v = np.array((0.0, 0.0, 1.0))                        # a linha está no plano xy
        aneis = []
        for k, q in enumerate(p):
            a, b = r[max(k - 1, 0)], r[min(k, len(r) - 1)]
            n = (a + b) / np.linalg.norm(a + b)
            u = np.cross(v, a)
            ponto = [q + d / 2 * (math.cos(t) * u + math.sin(t) * v) for t in np.linspace(0, 2 * math.pi, lados, endpoint=False)]
            aneis.append([self.pt(*(w - a * (float((w - q) @ n) / float(a @ n)))) for w in ponto])
        faces = [aneis[0][::-1], aneis[-1], *([a[i], a[(i + 1) % lados], b[(i + 1) % lados], b[i]] for a, b in pairwise(aneis) for i in range(lados))]
        solido = f.createIfcFacetedBrep(f.createIfcClosedShell([f.createIfcFace([f.createIfcFaceOuterBound(f.createIfcPolyLoop(x), True)]) for x in faces]))
        forma = f.createIfcProductDefinitionShape(None, None, [f.createIfcShapeRepresentation(self.contexto, "Body", "Brep", [solido])])
        e = f.create_entity("IfcBeam", self.novo_id(), self.dono, nome, None, None, f.createIfcLocalPlacement(None, self.eixos((2000.0, 1000.0, 1000.0))), forma)
        e.Description, e.Tag = "BARRA.RED.6.35", marca
        self.props(e, "Tekla Common", {"Grade": "STEEL/A36"})
        return e


def gravar(caminho, segundo=(), deitado=()) -> None:
    """`segundo`: em cada viga, a quantos mm do primeiro fica outro parafuso da terça; `deitado`: as vigas em que
    ele fica ao longo da viga, e não da terça."""
    a = _Tekla()
    z, x, y = (0, 0, 1), (1, 0, 0), (0, 1, 0)
    w, face, baixo = "W310X38.7", si.H / 2, EIXO_DA_VIGA - si.H / 2
    for n, py in enumerate((0.0, LARGURA)):
        for px, s in ((0.0, 1.0), (VAO, -1.0)):
            pilar = a.peca("IfcColumn", "PILAR", w, "1", si._i(), ALTURA, (px, py, 0), z, (0, -1, 0), "STEEL/A572-GR.50")
            placa = a.peca("IfcPlate", "CHAPA", "CH25X300", "2", si._ret(*PLACA[:2]), PLACA[2], (px, py, -PLACA[2]), z, x)
            # encostada na alma da viga, do lado de +y
            chapa = a.peca("IfcPlate", "CHAPA", "CH8X100", "3", si._ret(CHAPA[0], CHAPA[1]), CHAPA[2], (px + s * (face + CHAPA[0] / 2), py + si.TW / 2 + CHAPA[2], EIXO_DA_VIGA),
                           (0, -1, 0), x)
            a.solda(pilar, placa, 290.0)
            a.solda(pilar, chapa, CHAPA[1])
            a.conjunto("P1" if s > 0 else "P2", (pilar, placa, chapa))
            for u, v in NA_CHAPA:
                a.parafuso((px + s * (face + u), py + si.TW / 2 + CHAPA[2], EIXO_DA_VIGA + v), (0, -1, 0), z, [(0.0, CHAPA[2]), (CHAPA[2], si.TW)], 31.75)
        viga = a.peca("IfcBeam", "VIGA", w, "4", si._i(), VAO - si.H - 2 * FOLGA, (face + FOLGA, py, EIXO_DA_VIGA), x, y, "STEEL/A572-GR.50")
        a.conjunto("V1", (viga,))
        a.parafuso((VAO / 2 + 40.0, py + 40.0, baixo + si.H + TERCA[3]), (0, 0, -1), x, [(0.0, TERCA[3]), (TERCA[3], si.TF)], 31.75)
        for s in segundo[n:n + 1]:
            dx, dy = (s, 0.0) if n in deitado else (0.0, s)
            a.parafuso((VAO / 2 + 40.0 - dx, py + 40.0 - dy, baixo + si.H + TERCA[3]), (0, 0, -1), x, [(0.0, TERCA[3]), (TERCA[3], si.TF)], 31.75)
    # a alma da terça no plano y-z: o x do contorno na direção x, o y dele para cima
    terca = a.peca("IfcBeam", "TERÇA", "C200X75X20X2", "5", _ue(*TERCA), LARGURA + 200.0, (VAO / 2, LARGURA + 100.0, baixo + si.H + TERCA[0] / 2), (0, -1, 0), x)
    a.conjunto("V2", (terca,))
    a.conjunto("V3", (a.barra_dobrada("CONTRA VENTO", "6", DOBRADA, 6.35),))
    a.f.write(str(caminho))
