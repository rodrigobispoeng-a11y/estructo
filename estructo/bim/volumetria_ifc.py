"""N.6: os objetos de volumetria no IFC4 (PLANEJAMENTO 15.4). Sem Qt.

Cada sólido sai com a geometria exata da primitiva, na classe não estrutural escolhida no painel, com a aparência
(cor, transparência e material) e os atributos do usuário num Pset próprio (`PSET_ATRIBUTOS`). Fica fora do concreto:
sem fck, sem classe de agressividade e sem Qto de volume, para não somar no quantitativo da estrutura.

Geometria, no sistema local do objeto (a origem, o ângulo e a cota da base vão no IfcLocalPlacement):
- caixa: IfcRectangleProfileDef extrudado; cilindro: IfcCircleProfileDef extrudado; extrusão: o contorno extrudado;
- cone, tronco e revolução: IfcRevolvedAreaSolid (IFC4 8.8.3.34), com o perfil (r, z) no plano local x–z girando em
  torno do z a partir do x (regra da mão direita, o anti-horário do modelo);
- varredura: todas as faces são planas (juntas em meia-esquadria), então o IfcTriangulatedFaceSet fechado já é exato;
- composto (N.5): a malha fechada do resultado, a mesma do 3D (ADR-0020: a árvore CSG do IFC, IfcBooleanResult, não é
  lida por todos os programas de coordenação).
"""
from __future__ import annotations

import math

from estructo.geometria import poligonos as pg

PSET_ATRIBUTOS = "Estructo_Atributos"
# classes com PredefinedType no IFC4; IfcFurnishingElement e IfcDistributionElement não têm
_COM_TIPO = ("IfcBuildingElementProxy", "IfcCovering", "IfcRailing", "IfcGeographicElement", "IfcTransportElement")


def objetos_por_id(edificio) -> dict:
    return {o.id: o for pav in edificio.pavimentos for o in getattr(pav, "volumetria", ())}


def _ponto(f, *c):
    return f.createIfcCartesianPoint(tuple(float(x) for x in c))


def _direcao(f, *c):
    return f.createIfcDirection(tuple(float(x) for x in c))


def _perfil_livre(f, pontos):
    pts = [(float(x), float(y)) for x, y in pontos]
    if pg.area_assinada(pts) < 0:
        pts = pts[::-1]
    return f.createIfcArbitraryClosedProfileDef("AREA", None, f.createIfcPolyline(
        [_ponto(f, *q) for q in pts + pts[:1]]))


def geometria(f, obj):
    """(sólido IFC no sistema local do objeto, RepresentationType)."""
    if obj.tipo in ("Cone", "Revolução"):
        if obj.tipo == "Cone":
            perfil, giro = [(0.0, 0.0), (obj.raio, 0.0), (obj.raio_topo, obj.altura), (0.0, obj.altura)], 2 * math.pi
            if obj.raio_topo <= pg.TOL:
                perfil = perfil[:2] + perfil[3:]
        else:
            perfil, giro = obj.perfil, min(obj.angulo_revolucao, 2 * math.pi)
        # plano do perfil: x = raio (x local) e y = z local; a normal é x × z = −y
        plano = f.createIfcAxis2Placement3D(_ponto(f, 0, 0, 0), _direcao(f, 0, -1, 0), _direcao(f, 1, 0, 0))
        eixo = f.createIfcAxis1Placement(_ponto(f, 0, 0, 0), _direcao(f, 0, 1, 0))
        return f.createIfcRevolvedAreaSolid(_perfil_livre(f, perfil), plano, eixo, float(giro)), "SweptSolid"
    if obj.tipo in ("Varredura", "Composto"):
        if obj.tipo == "Varredura":
            from estructo.geometria.volumetria import malha_da_varredura
            vert, faces = malha_da_varredura(obj)
        else:
            from estructo.geometria.booleanas import malha_local
            vert, faces = malha_local(obj)
        lista = f.createIfcCartesianPointList3D([tuple(float(c) for c in v) for v in vert])
        return f.createIfcTriangulatedFaceSet(lista, None, True, [tuple(int(k) + 1 for k in t) for t in faces],
                                              None), "Tessellation"
    centro = f.createIfcAxis2Placement2D(_ponto(f, 0, 0), None)
    if obj.tipo == "Caixa":
        perfil = f.createIfcRectangleProfileDef("AREA", None, centro, float(obj.largura), float(obj.profundidade))
    elif obj.tipo == "Cilindro":
        perfil = f.createIfcCircleProfileDef("AREA", None, centro, float(obj.raio))
    elif obj.tipo == "Extrusão":
        perfil = _perfil_livre(f, obj.contorno)
    else:
        raise ValueError(f"tipo de sólido desconhecido: {obj.tipo}")
    lugar = f.createIfcAxis2Placement3D(_ponto(f, 0, 0, 0), None, None)
    return f.createIfcExtrudedAreaSolid(perfil, lugar, _direcao(f, 0, 0, 1), float(obj.altura)), "SweptSolid"


def _base(obj, z0: float) -> float:
    """Cota da base (z local 0) a partir da cota mais baixa do sólido da cena."""
    if obj.tipo == "Revolução":
        return z0 - min(z for _, z in obj.perfil)
    if obj.tipo == "Varredura":
        from estructo.geometria.volumetria import malha_da_varredura
        return z0 - min(v[2] for v in malha_da_varredura(obj)[0])
    if obj.tipo == "Composto":
        from estructo.geometria.booleanas import malha_local
        return z0 - min(v[2] for v in malha_local(obj)[0])
    return z0


def gravar(f, obj, prisma, *, dono, corpo, lugar_do_andar, cota_andar: float, nome_andar: str, estilo, guid):
    """O elemento IFC de uma ocorrência do sólido, com os Psets. `estilo`: IfcSurfaceStyle da aparência."""
    solido, tipo_rep = geometria(f, obj)
    f.createIfcStyledItem(solido, [estilo], None)
    forma = f.createIfcProductDefinitionShape(None, None, [f.createIfcShapeRepresentation(
        corpo, "Body", tipo_rep, [solido])])
    lugar = f.createIfcLocalPlacement(lugar_do_andar, f.createIfcAxis2Placement3D(
        _ponto(f, *obj.origem, _base(obj, float(prisma.z0)) - cota_andar), _direcao(f, 0, 0, 1),
        _direcao(f, math.cos(obj.angulo), math.sin(obj.angulo), 0)))
    extra = {"PredefinedType": "NOTDEFINED"} if obj.classe_ifc in _COM_TIPO else {}
    el = f.create_entity(obj.classe_ifc, GlobalId=guid("solido:" + prisma.id), OwnerHistory=dono, Name=obj.nome,
                         ObjectType=obj.objeto_parametrico or obj.operacao or obj.tipo, ObjectPlacement=lugar, Representation=forma,
                         Tag=obj.id, **extra)

    def texto(nome, valor, tipo="IfcLabel"):
        return f.createIfcPropertySingleValue(nome, None, f.create_entity(tipo, valor), None)
    props = [texto("ID Estructo", obj.id, "IfcIdentifier"), texto("Tipo", "Volumetria"), texto("Sólido", obj.tipo),
             texto("Pavimento", nome_andar), texto("Volume", float(prisma.volume), "IfcVolumeMeasure")]
    if obj.tipo == "Composto":
        props.append(texto("Operação", f"{obj.operacao}: {', '.join(o.nome for o in obj.operandos)}"))
    if obj.objeto_parametrico:
        props.append(texto("Objeto paramétrico", obj.objeto_parametrico))
    if obj.grupo:
        props.append(texto("Grupo", obj.grupo, "IfcIdentifier"))
    conjuntos = [("pset:", "Estructo", props)]
    if obj.atributos:
        conjuntos.append(("psa:", PSET_ATRIBUTOS, [texto(k, v, "IfcText") for k, v in obj.atributos.items()]))
    for prefixo, nome, lista in conjuntos:
        f.createIfcRelDefinesByProperties(guid("rd" + prefixo + prisma.id), dono, None, None, [el],
                                          f.createIfcPropertySet(guid(prefixo + prisma.id), dono, nome, None, lista))
    return el
