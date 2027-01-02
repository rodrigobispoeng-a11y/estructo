"""Estruturas pequenas em IFC4, em metros, para os testes da IFC.1: nada aqui vem de obra."""
from __future__ import annotations

import itertools


class Arquivo:
    """`escala`: unidades do arquivo por metro (1 num arquivo em metros, 1000 num em milímetros)."""

    def __init__(self, programa: str = "Teste", f=None, contexto=None) -> None:
        import ifcopenshell
        self.novo_id, self.escala, self.andares = ifcopenshell.guid.new, 1.0, {}
        if f is not None:                                                # continua um arquivo que já existe
            self.f, self.contexto, self.escala, self.dono = f, contexto, 1000.0, f.by_type("IfcOwnerHistory")[0]
            return
        self.f = f = ifcopenshell.file(schema="IFC4")
        quem = f.createIfcOrganization(Name="Teste")
        self.dono = f.createIfcOwnerHistory(f.createIfcPersonAndOrganization(f.createIfcPerson(FamilyName="Teste"), quem), f.createIfcApplication(quem, "1", programa, programa),
                                            None, "ADDED", None, None, None, 0)
        self.contexto = f.createIfcGeometricRepresentationContext(None, "Model", 3, 1e-5, f.createIfcAxis2Placement3D(self.pt(0, 0, 0), None, None), None)
        unidades = f.createIfcUnitAssignment([f.createIfcSIUnit(None, "LENGTHUNIT", None, "METRE")])
        projeto = f.createIfcProject(self.novo_id(), self.dono, "Teste", None, None, None, None, [self.contexto], unidades)
        self.predio = f.createIfcBuilding(self.novo_id(), self.dono, "Prédio", None, None, self._lugar((0, 0, 0)), None, None, "ELEMENT")
        f.createIfcRelAggregates(self.novo_id(), self.dono, None, None, projeto, [self.predio])

    def pt(self, *c):
        return self.f.createIfcCartesianPoint([float(x) for x in c])

    def _lugar(self, origem, z=(0, 0, 1), x=(1, 0, 0)):
        f = self.f
        return f.createIfcLocalPlacement(None, f.createIfcAxis2Placement3D(self.pt(*(v * self.escala for v in origem)), f.createIfcDirection([float(v) for v in z]),
                                                                          f.createIfcDirection([float(v) for v in x])))

    def andar(self, nome: str, cota: float) -> None:
        f = self.f
        a = f.createIfcBuildingStorey(self.novo_id(), self.dono, nome, None, None, self._lugar((0, 0, cota)), None, None, "ELEMENT", cota)
        f.createIfcRelAggregates(self.novo_id(), self.dono, None, None, self.predio, [a])
        self.andares[nome] = a

    def corpo(self, classe, nome, contorno, origem, comprimento, z=(0, 0, 1), x=(1, 0, 0), andar="", material="Concreto C30", furos=(), **psets):
        """O contorno levado ao longo de `z`. `psets`: nome do conjunto → {propriedade: valor}."""
        f = self.f
        anel = lambda q: f.createIfcPolyline([self.pt(*(v * self.escala for v in p)) for p in (*q, q[0])])
        perfil = (f.createIfcArbitraryProfileDefWithVoids("AREA", None, anel(contorno), [anel(q) for q in furos]) if furos else
                  f.createIfcArbitraryClosedProfileDef("AREA", None, anel(contorno)))
        solido = f.createIfcExtrudedAreaSolid(perfil, f.createIfcAxis2Placement3D(self.pt(0, 0, 0), None, None), f.createIfcDirection([0.0, 0.0, 1.0]),
                                              float(comprimento * self.escala))
        forma = f.createIfcProductDefinitionShape(None, None, [f.createIfcShapeRepresentation(self.contexto, "Body", "SweptSolid", [solido])])
        e = f.create_entity(classe, GlobalId=self.novo_id(), OwnerHistory=self.dono, Name=nome, ObjectPlacement=self._lugar(origem, z, x), Representation=forma)
        if andar:
            f.createIfcRelContainedInSpatialStructure(self.novo_id(), self.dono, None, None, [e], self.andares[andar])
        if material:
            f.createIfcRelAssociatesMaterial(self.novo_id(), self.dono, None, None, [e], f.createIfcMaterial(material))
        for conjunto, props in psets.items():
            valores = [f.createIfcPropertySingleValue(k, None, f.createIfcLabel(v) if isinstance(v, str) else f.createIfcReal(float(v)), None) for k, v in props.items()]
            f.createIfcRelDefinesByProperties(self.novo_id(), self.dono, None, None, [e], f.createIfcPropertySet(self.novo_id(), self.dono, conjunto, None, valores))
        return e

    def pilar(self, nome, x, y, b, h, z0, z1, **mais):
        return self.corpo("IfcColumn", nome, ret(b, h), (x, y, z0), z1 - z0, **mais)

    def viga(self, nome, a, b, largura, altura, topo, classe="IfcBeam", **mais):
        """De `a` a `b` na planta, com o topo na cota dada."""
        import math
        comp = math.dist(a, b)
        u = ((b[0] - a[0]) / comp, (b[1] - a[1]) / comp, 0.0)
        return self.corpo(classe, nome, [(-largura / 2, -altura), (largura / 2, -altura), (largura / 2, 0.0), (-largura / 2, 0.0)], (*a, topo), comp, u, (-u[1], u[0], 0.0), **mais)

    def placa(self, nome, contorno, topo, espessura, classe="IfcSlab", **mais):
        return self.corpo(classe, nome, contorno, (0, 0, topo - espessura), espessura, **mais)

    def lance(self, nome, pe, u, n, espelho, piso, h, largura, z0, classe="IfcStairFlight", rente=False, perfil=None, **mais):
        """Um lance de n espelhos que parte do ponto `pe` na direção `u`, com a laje de espessura h na perpendicular. `rente`: o arquivo desenha
        também o degrau da cota da chegada. `perfil`: outro contorno (s, z), a partir do pé."""
        q = perfil or perfil_do_lance(n + rente, espelho, piso, h)
        lado = (u[1], -u[0], 0.0)                                       # a largura sai da esquerda para a direita de quem sobe
        origem = (pe[0] - lado[0] * largura / 2, pe[1] - lado[1] * largura / 2, z0)
        return self.corpo(classe, nome, q, origem, largura, lado, (*u, 0.0), **mais)

    def juntar(self, classe, nome, partes):
        """O conjunto de peças, sem desenho próprio."""
        dono = self.f.create_entity(classe, GlobalId=self.novo_id(), OwnerHistory=self.dono, Name=nome, ObjectPlacement=self._lugar((0, 0, 0)))
        self.f.createIfcRelAggregates(self.novo_id(), self.dono, None, None, dono, list(partes))
        return dono

    def gravar(self, caminho) -> str:
        self.f.write(str(caminho))
        return str(caminho)


def perfil_do_lance(n, e, p, h):
    """(s, z) de n − 1 degraus: a laje inclinada acompanha a linha das quinas de dentro, com h na perpendicular a ela."""
    import math
    hv = h * math.hypot(1.0, e / p)
    pts = [(0.0, 0.0 - hv), ((n - 1) * p, (n - 1) * e - hv)]
    for k in range(n - 1, 0, -1):
        pts += [(k * p, k * e), ((k - 1) * p, k * e)]
    return pts


def ret(b, h, x=0.0, y=0.0):
    return [(x - b / 2, y - h / 2), (x + b / 2, y - h / 2), (x + b / 2, y + h / 2), (x - b / 2, y + h / 2)]


def caixa(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def armado(caminho) -> str:
    """Um quadro de 5 × 4 m entre eixos, com fundação em −1,00 e dois pisos (3,00 e 6,00). Pilares 20 × 40 e vigas 15 × 40, das faces. No 1º piso,
    laje de 12 cm com um furo de 1,00 × 0,80, viga de baixo rebaixada 10 cm e uma varanda de 1,20 m sem viga na borda; no 2º, só as vigas."""
    a = Arquivo()
    for nome, z in (("Fundação", -1.0), ("1º piso", 3.0), ("Cobertura", 6.0)):
        a.andar(nome, z)
    eixos = ((0, 0), (5, 0), (0, 4), (5, 4))
    for k, (x, y) in enumerate(eixos, 1):
        a.corpo("IfcFooting", f"S{k}", ret(1.2, 1.5), (x, y, -1.4), 0.4, andar="Fundação", material="Concreto C25")
        a.pilar(f"P{k}", x, y, 0.20, 0.40, -1.0, 2.6, andar="Fundação")               # o arquivo para o pilar no fundo da viga
        a.pilar(f"P{k}", x, y, 0.20, 0.40, 3.0, 6.0, andar="1º piso")
    for piso, z in (("1º piso", 3.0), ("Cobertura", 6.0)):
        a.viga("V1", (0.1, 0), (4.9, 0), 0.15, 0.40, z - (0.10 if z == 3.0 else 0.0), andar=piso)
        a.viga("V2", (0.1, 4), (4.9, 4), 0.15, 0.40, z, andar=piso)
        a.viga("V3", (0, 0.2), (0, 3.8), 0.15, 0.40, z, andar=piso)
        a.viga("V4", (5, 0.2), (5, 3.8), 0.15, 0.40, z, andar=piso)
    a.corpo("IfcSlab", "L1", caixa(0.075, 0.075, 4.925, 3.925), (0, 0, 2.88), 0.12, furos=[caixa(2.0, 1.5, 3.0, 2.3)], andar="1º piso")
    a.placa("L2", caixa(0.0, 4.075, 5.0, 5.275), 3.0, 0.12, andar="1º piso")
    a.corpo("IfcStair", "E1", ret(1, 2), (2.5, 2, 0), 3.0, andar="1º piso")
    a.corpo("IfcWall", "Alvenaria", ret(3, 0.14), (2.5, 0, 0), 2.6, andar="1º piso", material="Bloco cerâmico")
    a.corpo("IfcDoor", "Porta", ret(0.8, 0.05), (2.5, 0, 0), 2.1, andar="1º piso", material="")
    return a.gravar(caminho)


def com_escada_rampa_e_contencao(caminho) -> str:
    """Subsolo (−3,00), térreo (0,00) e piso (3,00), de 12 × 8 m entre eixos, com a terra em volta do lado esquerdo e do fundo. A contenção em L
    acompanha esses dois lados por fora, com a base numa sapata corrida. A escada em U sobe do subsolo ao piso num vão de 4,00 × 4,00 no canto
    da direita, e a rampa de 20 % desce do térreo ao subsolo pela frente, com um patamar no meio."""
    import math
    a = Arquivo()
    for nome, z in (("Subsolo", -3.0), ("Térreo", 0.0), ("Piso", 3.0)):
        a.andar(nome, z)
    eixos_x, eixos_y = (0.0, 4.0, 8.0, 12.0), (0.0, 4.0, 8.0)
    for k, (x, y) in enumerate(((x, y) for y in eixos_y for x in eixos_x), 1):
        a.corpo("IfcFooting", f"S{k}", ret(1.0, 1.0), (x, y, -3.4), 0.4, andar="Subsolo", material="Concreto C25")
        for piso, z in (("Térreo", 0.0), ("Piso", 3.0)):
            a.pilar(f"P{k}", x, y, 0.20, 0.20, z - 3.0, z, andar=piso)
    e, p, h = 3.0 / 18, 0.28, 0.12
    for piso, z in (("Térreo", 0.0), ("Piso", 3.0)):
        n = 0
        for y in eixos_y:
            for x0, x1 in itertools.pairwise(eixos_x):
                n += 1
                a.viga(f"V{n}", (x0 + 0.1, y), (x1 - 0.1, y), 0.20, 0.40, z, andar=piso)
        for x in eixos_x:
            for y0, y1 in itertools.pairwise(eixos_y):
                n += 1
                a.viga(f"V{n}", (x, y0 + 0.1), (x, y1 - 0.1), 0.20, 0.40, z, andar=piso)
        n = 0
        for y0 in eixos_y[:-1]:
            for x0 in eixos_x[:-1]:
                if (x0, y0) != (8.0, 4.0):                                                       # o vão da escada
                    n += 1
                    a.placa(f"L{n}", caixa(x0 + 0.1, y0 + 0.1, x0 + 3.9, y0 + 3.9), z, 0.12, andar=piso)
        x0, meio = 8.1, 8.1 + 8 * p
        a.juntar("IfcStair", f"E{1 if z == 0 else 2}", [
            a.lance("Lance 1", (x0, 5.2), (1, 0), 9, e, p, h, 1.5, z - 3.0), a.lance("Lance 2", (meio, 6.8), (-1, 0), 9, e, p, h, 1.5, z - 1.5),
            a.placa("Patamar", caixa(meio, 4.45, 11.9, 7.55), z - 1.5, 0.12)])
        a.viga(f"VE{1 if z == 0 else 2}", (12.0, 4.1), (12.0, 7.9), 0.20, 0.30, z - 1.5, andar=piso)
    canto = [(-0.60, -0.10), (-0.35, -0.10), (-0.35, 8.35), (12.10, 8.35), (12.10, 8.60), (-0.60, 8.60)]
    a.placa("Cortina", canto, 0.0, 3.0, classe="IfcWall", andar="Térreo")
    a.placa("Sapata da cortina", [(-1.90, -0.10), (-0.12, -0.10), (-0.12, 8.12), (12.10, 8.12), (12.10, 9.90), (-1.90, 9.90)], -3.0, 0.35, classe="IfcFooting", andar="Subsolo")
    hv = 0.15 * math.hypot(1.0, 0.2)
    de_cima = [(0.0, -3.0), (7.5, -1.5), (9.5, -1.5), (17.0, 0.0)]
    a.corpo("IfcRamp", "R1", [*[(s, z - hv) for s, z in de_cima], *de_cima[::-1]], (3.5, -17.1, 0.0), 3.0, (1, 0, 0), (0, 1, 0), andar="Térreo")
    return a.gravar(caminho)


def _tqs(titulo, numero, planta, tipo="Pré-moldado", **geometria):
    return {"Pset_TQS_Padrao": {"Titulo": titulo, "Numero": numero, "Planta": planta, "Tipo": tipo}, "Pset_TQS_Geometria": geometria or {"Secao": "R"}}


FUROS_DO_PAINEL = 6


def pre_moldado(caminho) -> str:
    """Um vão de 6 m: dois pórticos em y = 0 e y = 5,20, com pilares 30 × 40 embutidos 60 cm no cálice, consolos 30 × 25 × 40, vigas 30 × 60 com dente de
    25 × 30 nas duas pontas, e quatro painéis de 1,25 × 0,15 m com capa de 5 cm, no nível 4,00. As medidas vão em cm nas propriedades, como no TQS."""
    a = Arquivo("TQS")
    a.andar("FUND", 0.0)
    a.andar("PISO", 4.0)
    n = 0
    for j, y in enumerate((0.0, 5.2)):
        for i, x in enumerate((0.0, 6.0)):
            n += 1
            a.pilar("P", x, y, 0.40, 0.30, -0.60, 4.0, andar="PISO", **_tqs(f"PP1-{'abcd'[n - 1]}", n, "PISO"))
            a.corpo("IfcFooting", "F", ret(1.6, 1.6), (x, y, -1.0), 0.35, andar="FUND", **_tqs(f"F{n}", n, "FUND", "Padrao", Tipo="Sapata"))
            a.corpo("IfcFooting", "C", ret(0.80, 0.70), (x, y, -0.65), 0.65, andar="FUND", furos=[ret(0.50, 0.40)], **_tqs(f"F{n}", n, "FUND", "Padrao", Calice="Ret", Paredes_X=15.0))
            s = 1 if i == 0 else -1
            a.corpo("IfcBeam", "CS", ret(0.25, 0.30), (x + s * (0.20 + 0.125), y, 3.0 - 0.02), 0.40, andar="PISO",
                    **_tqs(f"PP1-{'abcd'[n - 1]}", n, "PISO", Consolo="C1", Largura_na_face=30.0))
        # topo da viga 20 cm abaixo do nível: o painel (15) e a capa (5) ficam em cima
        for (p, q), h in (((0.22, 0.47), 0.30), ((0.47, 5.53), 0.60), ((5.53, 5.78), 0.30)):
            a.viga("V", (p, y), (q, y), 0.30, h, 3.8, andar="PISO", **_tqs(f"VP1-{'ab'[j]}", 10 + j, "PISO", Secao="PREO\\30x60"))
    passo = 1.25 / FUROS_DO_PAINEL
    furos = [caixa(-0.625 + (k + 0.5) * passo - 0.05, 0.04, -0.625 + (k + 0.5) * passo + 0.05, 0.11) for k in range(FUROS_DO_PAINEL)]
    for k in range(4):
        a.corpo("IfcSlab", "PL", ret(1.25, 0.15, 0, 0.075), (0.625 + 1.25 * k + 0.5, 0.05, 3.80), 5.10, (0, 1, 0), (-1, 0, 0), andar="PISO", furos=furos,
                **_tqs(f"PS1-{k}", 1, "PISO", Secao="FAB\\LP15", Carga_distribuida=5000.0, Carga_tipo="COMERC"))
    a.placa("CP", caixa(0.0, 0.0, 6.0, 5.2), 4.0, 0.05, classe="IfcMember", andar="PISO",
            **_tqs("L1", 1, "PISO", "Capa de pré-moldado", Tipo="Pré-fabricada", Secao="FAB\\LP15", Carga_distribuida=5000.0, Carga_tipo="COMERC"))
    for x in (0.0, 6.0):                                                                                  # as vigas do outro sentido
        a.viga("V", (x, 0.15), (x, 5.05), 0.30, 0.60, 3.8, andar="PISO", **_tqs(f"VP2-{'ab'[x > 0]}", 20 + (x > 0), "PISO", Secao="PREO\\30x60"))
    return a.gravar(caminho)
