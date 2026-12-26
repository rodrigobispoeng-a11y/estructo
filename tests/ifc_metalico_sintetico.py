"""Um pórtico de aço pequeno em IFC2X3, de faces planas, como sai de um programa de fabricação: nada aqui vem de obra. Medidas em mm.

Dois pilares W 310 × 38,7 de 3.000 mm em x = 0 e x = 6.000, com placa de base 400 × 300 × 25 (quatro furos ø27), e uma viga W 310 × 38,7 entre
as faces das mesas (5.690 mm, com chapa de 16 mm em cada ponta), presa por quatro parafusos ø3/4" em cada lado."""
from __future__ import annotations

import math

H, B, TW, TF = 310.0, 165.0, 5.8, 9.7
ALTURA, VAO = 3000.0, 6000.0
PLACA, FURO_DA_BASE = (400.0, 300.0, 25.0), 27.0
TOPO, FURO_DE_TOPO = (350.0, 165.0, 16.0), 21.0
FUROS_DA_BASE = tuple((x, y) for x in (-150.0, 150.0) for y in (-100.0, 100.0))
FUROS_DE_TOPO = tuple((x, y) for x in (-100.0, 100.0) for y in (-50.0, 50.0))
LADOS = 24


def _i(h=H, b=B, tw=TW, tf=TF):
    x, y, w, z = b / 2, h / 2, tw / 2, h / 2 - tf
    return [(-x, -y), (x, -y), (x, -z), (w, -z), (w, z), (x, z), (x, y), (-x, y), (-x, z), (-w, z), (-w, -z), (-x, -z)]


def _ret(a, b):
    return [(-a / 2, -b / 2), (a / 2, -b / 2), (a / 2, b / 2), (-a / 2, b / 2)]


class _Arquivo:
    def __init__(self) -> None:
        import ifcopenshell
        self.f = f = ifcopenshell.file(schema="IFC2X3")
        self.novo_id = ifcopenshell.guid.new
        o = f.createIfcOwnerHistory(f.createIfcPersonAndOrganization(f.createIfcPerson(FamilyName="Teste"), f.createIfcOrganization(Name="Teste")),
                                    f.createIfcApplication(f.createIfcOrganization(Name="Teste"), "1", "Teste", "Teste"), None, "ADDED", None, None, None, 0)
        self.dono = o
        eixos = f.createIfcAxis2Placement3D(self.pt(0, 0, 0), None, None)
        self.contexto = f.createIfcGeometricRepresentationContext(None, "Model", 3, 1e-5, eixos, None)
        unidades = f.createIfcUnitAssignment([f.createIfcSIUnit(None, "LENGTHUNIT", "MILLI", "METRE")])
        f.createIfcProject(self.novo_id(), o, "Teste", None, None, None, None, [self.contexto], unidades)

    def pt(self, *c):
        return self.f.createIfcCartesianPoint([float(x) for x in c])

    def corpo(self, classe, nome, contorno, comprimento, origem, z, x, props, furos=(), ø=0.0):
        """O contorno (x, y) levado ao longo do z do corpo, com os furos vazados."""
        f = self.f
        n = len(contorno)
        baixo, cima = [self.pt(*p, 0.0) for p in contorno], [self.pt(*p, comprimento) for p in contorno]
        aneis = [[[self.pt(cx + ø / 2 * math.cos(2 * math.pi * k / LADOS), cy + ø / 2 * math.sin(2 * math.pi * k / LADOS), w) for k in range(LADOS)]
                  for w in (0.0, comprimento)] for cx, cy in furos]

        def face(fora, dentro=()):
            limites = [f.createIfcFaceOuterBound(f.createIfcPolyLoop(fora), True), *(f.createIfcFaceBound(f.createIfcPolyLoop(d), True) for d in dentro)]
            return f.createIfcFace(limites)
        faces = [face(baixo[::-1], [a for a, _b in aneis]), face(cima, [b[::-1] for _a, b in aneis])]
        faces += [face([baixo[k], baixo[(k + 1) % n], cima[(k + 1) % n], cima[k]]) for k in range(n)]
        faces += [face([a[(k + 1) % LADOS], a[k], b[k], b[(k + 1) % LADOS]]) for a, b in aneis for k in range(LADOS)]
        solido = f.createIfcFacetedBrep(f.createIfcClosedShell(faces))
        forma = f.createIfcProductDefinitionShape(None, None, [f.createIfcShapeRepresentation(self.contexto, "Body", "Brep", [solido])])
        lugar = f.createIfcLocalPlacement(None, f.createIfcAxis2Placement3D(self.pt(*origem), f.createIfcDirection([float(v) for v in z]),
                                                                            f.createIfcDirection([float(v) for v in x])))
        e = f.create_entity(classe, self.novo_id(), self.dono, nome, None, None, lugar, forma)
        if props:
            valores = [f.createIfcPropertySingleValue(k, None, f.createIfcLabel(v), None) for k, v in props.items()]
            f.createIfcRelDefinesByProperties(self.novo_id(), self.dono, None, None, [e], f.createIfcPropertySet(self.novo_id(), self.dono, "Aço", None, valores))
        return e


def _marcas(conjunto, peca, perfil, aco):
    return {"Assembly Mark": conjunto, "Part Mark": peca, "Profile": perfil, "Grade": aco}


def gravar(caminho) -> None:
    a = _Arquivo()
    z, x, y = (0, 0, 1), (1, 0, 0), (0, 1, 0)
    for px in (0.0, VAO):
        # a alma do pilar ao longo de x: a altura da seção (o y do contorno) na direção x
        a.corpo("IfcColumn", "W310X38.70", _i(), ALTURA, (px, 0, 0), z, (0, -1, 0), _marcas("OB-PL1", "OB-1", "W310X38.70", "A572-GR50"))
        a.corpo("IfcPlate", "PLATE 400x300x25", _ret(*PLACA[:2]), PLACA[2], (px, 0, -PLACA[2]), z, x, _marcas("OB-PL1", "OB-10", "PLATE 400x300x25", "A36"),
                FUROS_DA_BASE, FURO_DA_BASE)
    esquerda, topo = H / 2, 2900.0
    t = TOPO[2]
    a.corpo("IfcBeam", "W310X38.70", _i(), VAO - H - 2 * t, (esquerda + t, 0, topo - H / 2), x, y, _marcas("OB-VG1", "OB-2", "W310X38.70", "A572-GR50"))
    for px in (esquerda, VAO - H / 2 - t):
        a.corpo("IfcPlate", "PLATE 350x165x16", _ret(*TOPO[:2]), t, (px, 0, topo - H / 2), x, z, _marcas("OB-VG1", "OB-20", "PLATE 350x165x16", "A36"),
                FUROS_DE_TOPO, FURO_DE_TOPO)
    for px, dx in ((esquerda + t, -1), (VAO - H / 2 - t, 1)):
        for fz, fy in FUROS_DE_TOPO:
            a.corpo("IfcBuildingElementProxy", "BOLT (A) 19.05 X 50.8", _ret(30, 30), 12.0, (px, fy, topo - H / 2 + fz), (dx, 0, 0), y, {})
    a.f.write(str(caminho))
