"""Exportação IFC4 da estrutura (PLANEJAMENTO 15, frente «IFC e BIM», 28/11/2026). Sem Qt.

Cada sólido da vista 3D (os RECORTADOS na face, `Cena3D.exibidos`: pilar > viga > laje, regra de 27/11/2026, para não
sair com sólidos sobrepostos) vira um elemento IFC com geometria PARAMÉTRICA: IfcExtrudedAreaSolid de um
IfcArbitraryProfileDefWithVoids (o contorno e os furos do prisma, extrudados de z0 a z1). É a forma que Revit, Tekla,
Navisworks, Solibri e o Trimble Connect leem como sólido editável, e o arquivo sai bem menor que a malha triangulada
da ferramenta de comparação (tools/ifc_referencia.py).

Hierarquia IFC4 (buildingSMART, IFC4 ADD2 TC1, 5.4 IfcProductExtension): IfcProject > IfcSite > IfcBuilding >
IfcBuildingStorey (um por pavimento, Elevation = cota) > elementos, por IfcRelContainedInSpatialStructure.
MET.25b: as peças de aço soldadas na fábrica vão dentro de um IfcElementAssembly.
Classes: pilar IfcColumn (.COLUMN.), viga IfcBeam (.BEAM.), laje IfcSlab (.FLOOR.), sapata IfcFooting (.PAD_FOOTING.),
bloco IfcFooting (.PILE_CAP.), estaca IfcPile (.BORED.), escada IfcStair, muro/parede IfcWall; o resto,
IfcBuildingElementProxy. Material «Concreto armado» (IfcMaterial, categoria «concrete»), Pset_*Common com
LoadBearing = verdadeiro e o Pset «Estructo» (ID, tipo, pavimento, volume).

Origem compartilhada (J.19c, decisão do Eng. Rodrigo de 11/11/2026): as coordenadas ficam as internas e o IFC leva a
posição no sistema da arquitetura em IfcMapConversion (IFC4 8.18.3.6: Eastings, Northings, OrthogonalHeight e
XAxisAbscissa/Ordinate = cos/sen da rotação), que é o que os coordenadores de BIM leem para federar. Padrão zero = a
mesma origem da arquitetura, como no TQS.

IfcOpenShell LGPL-3.0, importado em tempo de execução (ligação dinâmica; decisão de 28/11/2026, LICENCAS.md).
"""
from __future__ import annotations

import math
import time
import uuid
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable, Iterable

from estructo.bim.volumetria_ifc import gravar as gravar_volumetria, objetos_por_id
from estructo.estilo3d import CORES_EXTRA
from estructo.bim.dxf_3d import _ordem_prisma
from estructo.colisao.barra3d import ACO_LISO
from estructo.colisao.painel_pi_3d import CANTONEIRA, secao_da_cantoneira
from estructo.colisao.pilar_pre_3d import BAINHA, COR_BAINHA, PAREDE_BAINHA
from estructo.geometria.solidos import ENCHIMENTO, Prancha

PINOS = ("IfcMechanicalFastener", "STUDSHEARCONNECTOR", None)           # AS.9g: os da viga mista
# tipo do Estructo → (classe IFC, PredefinedType, Pset comum)
CLASSES = {
    "Pilar": ("IfcColumn", "COLUMN", "Pset_ColumnCommon"),
    "Viga": ("IfcBeam", "BEAM", "Pset_BeamCommon"),
    "VigaAlavanca": ("IfcBeam", "BEAM", "Pset_BeamCommon"),
    "Laje": ("IfcSlab", "FLOOR", "Pset_SlabCommon"),
    "Capa": ("IfcSlab", "FLOOR", "Pset_SlabCommon"),       # PRE.4c: concreto moldado no local sobre a viga pré-moldada
    "Painel": ("IfcSlab", "FLOOR", "Pset_SlabCommon"),     # PRE.8: painel alveolar
    "Barra metálica": ("IfcMember", "MEMBER", "Pset_MemberCommon"),     # MET.20c
    "Fechamento": ("IfcCovering", "CLADDING", "Pset_CoveringCommon"),   # AS.9a: telhas e painéis
    "Chapa metálica": ("IfcPlate", "SHEET", "Pset_PlateCommon"),        # MET.25
    "Parafusos": ("IfcMechanicalFastener", "BOLT", None),
    "Consolo": ("IfcMember", "MEMBER", "Pset_MemberCommon"),     # P.12e1c
    "Sapata": ("IfcFooting", "PAD_FOOTING", "Pset_FootingCommon"),
    "Tubulão": ("IfcFooting", "CAISSON_FOUNDATION", "Pset_FootingCommon"),
    "Bloco": ("IfcFooting", "PILE_CAP", "Pset_FootingCommon"),
    "Estaca": ("IfcPile", "BORED", "Pset_PileCommon"),
    "Escada": ("IfcStair", "NOTDEFINED", "Pset_StairCommon"),
    "Muro": ("IfcWall", "SOLIDWALL", "Pset_WallCommon"),
    "Parede": ("IfcWall", "SOLIDWALL", "Pset_WallCommon"),
    # CA3D (cortina atirantada): a longarina é viga; o tirante, tendão de barra (IFC4 IfcTendon .BAR.) com a cabeça
    # (IfcTendonAnchor); bulbo, perfuração e bainha do livre ficam como peças genéricas
    "Longarina": ("IfcBeam", "BEAM", "Pset_BeamCommon"),
    "Tirante": ("IfcTendon", "BAR", None),
    "CabecaTirante": ("IfcTendonAnchor", "TENSIONING_END", None),
}
# CA3D: materiais que não são o concreto do elemento
ACO_ESTRUTURAL = ("Aço estrutural", "steel")
MATERIAL_DO_TIPO = {"Chapa metálica": ACO_ESTRUTURAL, "Parafusos": ACO_ESTRUTURAL,
                    "Tirante": ("Aço do tirante", "steel"), "CabecaTirante": ("Aço do tirante", "steel"),
                    "BulboTirante": ("Calda de cimento", "grout"), "PerfuracaoTirante": ("Calda de cimento", "grout"),
                    "BainhaTirante": ("Bainha de PEAD", "plastic")}
PROXY = ("IfcBuildingElementProxy", "NOTDEFINED", None)
_B64 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$"


def _estilo_malha(f, cor: tuple, opacidade: float, cache: dict):
    """Estilo de superfície da cor (e transparência) própria do sólido em malha, um por cor (CA3D)."""
    k = (tuple(round(float(c), 4) for c in cor), round(float(opacidade), 4))
    if k not in cache:
        r, g, b = k[0]
        cache[k] = f.createIfcSurfaceStyle("Estructo", "BOTH", [f.createIfcSurfaceStyleShading(
            f.createIfcColourRgb(None, r, g, b), max(0.0, 1.0 - k[1]))])
    return cache[k]


def classe_ifc(tipo: str) -> tuple[str, str, str | None]:
    return CLASSES.get(tipo, PROXY)


def guid(semente: str) -> str:
    """GlobalId IFC (22 caracteres na base 64 do IFC, IFC4 8.19.3.5) estável pela semente: exportar de novo o mesmo
    modelo dá os mesmos GUIDs, e o coordenador de BIM vê só o que mudou."""
    n = uuid.uuid5(uuid.NAMESPACE_URL, "estructo:" + semente).int
    return _B64[(n >> 126) & 0x3] + "".join(_B64[(n >> (120 - 6 * i)) & 0x3F] for i in range(21))


@dataclass(frozen=True)
class Georreferencia:
    """Posição da origem interna no sistema compartilhado (Projeto.origem_x/origem_y/rotacao_origem/cota_referencia)."""
    origem_x: float = 0.0
    origem_y: float = 0.0
    rotacao: float = 0.0          # rad, anti-horária
    cota: float = 0.0

    @classmethod
    def do_projeto(cls, projeto) -> "Georreferencia":
        if projeto is None:
            return cls()
        return cls(float(getattr(projeto, "origem_x", 0.0) or 0.0), float(getattr(projeto, "origem_y", 0.0) or 0.0),
                   float(getattr(projeto, "rotacao_origem", 0.0) or 0.0),
                   float(getattr(projeto, "cota_referencia", 0.0) or 0.0))

    @property
    def nula(self) -> bool:
        return not (self.origem_x or self.origem_y or self.rotacao or self.cota)


@dataclass(frozen=True)
class BarraIFC:
    """Uma barra de armadura (BIM.2): eixo em coordenadas de MUNDO (m), bitola em mm, posição (N1, N2…) e o elemento
    de concreto que a contém (id do Estructo). Vem do detalhamento de cada tipo (ex.: `blocos.poligonal.barras_3d`)."""
    elemento_id: str
    pavimento_id: str
    posicao: str
    bitola: float                 # mm
    pontos: tuple                 # ((x, y, z), …) m, o eixo da barra
    chave: str = ""               # identifica a barra dentro do elemento (GUID estável)
    aco: str = "50A"              # categoria do aço (NBR 7480): 50A → CA-50, 60A → CA-60
    # G14V.14 (10/12/2026): o que o viewer precisa para a geometria real da vista 3D (`colisao.cena.tubo`: arcos das
    # dobras com o pino da NBR 6118 9.4.2.3 / 9.4.6.1, estribo fechado sem emenda); o IFC segue pelo eixo poligonal
    fechada: bool = False
    uso: str = "longitudinal"
    pino: float | None = None     # mm; None = o mínimo da norma
    # W.8b: a cordoalha da viga protendida (uso «cordoalha») sai como IfcTendon, com as placas das pontas
    cabo: dict | None = None      # `_dados_das_cordoalhas`


def barras_da_colocacao(barras3d, pavimento_id: str, origem=(0.0, 0.0, 0.0), angulo: float = 0.0) -> list[BarraIFC]:
    """As barras da verificação de colocação (`colisao.colocacao`, `Barra3D`: eixo em coordenadas LOCAIS do elemento)
    levadas ao mundo: giro `angulo` (rad, anti-horário, em torno de z) e depois translação `origem` (m)."""
    c, s = math.cos(angulo), math.sin(angulo)
    ox, oy, oz = map(float, origem)
    saida = []
    for b in barras3d:
        pts = tuple((ox + c * x - s * y, oy + s * x + c * y, oz + z) for x, y, z in b.pontos)
        if getattr(b, "fechada", False) and pts and pts[0] != pts[-1]:
            pts = pts + pts[:1]
        marca = getattr(b, "marca", None)
        saida.append(BarraIFC(b.elemento or "", pavimento_id, f"N{marca}" if marca is not None else b.id.partition("#")[0] if b.uso in (BAINHA, CANTONEIRA) else b.id,
                              float(b.bitola), pts, b.id, getattr(b, "aco", "50A") or "50A",
                              bool(getattr(b, "fechada", False)), getattr(b, "uso", "longitudinal") or "longitudinal",
                              getattr(b, "pino", None)))
    return saida


def comprimento(pontos) -> float:
    return sum(math.dist(a, b) for a, b in zip(pontos, pontos[1:]))


ENCOSTADO = 0.001           # m


def _contornos_simples(contorno: list, furos: list) -> list[tuple[list, list]]:
    """(contorno, furos) de cada pedaço. A viga cortada por um pilar da largura dela vem num contorno só, que se toca no pilar: quem abre o arquivo
    mostra um vão e perde os outros (IFC.1). Ela sai com um sólido por vão."""
    from shapely import set_precision
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    from shapely.validation import make_valid
    fora = Polygon(contorno)
    juntos = any(math.dist(a, b) < ENCOSTADO / 10 for a, b in zip(contorno, [*contorno[1:], contorno[0]], strict=True))
    if not juntos and Polygon(contorno, furos).is_valid and all(Polygon(h).distance(fora.exterior) > ENCOSTADO for h in furos):
        return [(contorno, furos)]
    # o vazio a menos de um milímetro da borda e os pontos quase iguais não fecham nos leitores de IFC: o vazio abre para fora e os pontos se juntam
    vazios = [make_valid(Polygon(h)) for h in furos]
    vazios = unary_union([v.buffer(ENCOSTADO, join_style="mitre") if v.distance(fora.exterior) <= ENCOSTADO else v for v in vazios])
    area = make_valid(fora).difference(vazios.buffer(ENCOSTADO, join_style="mitre").buffer(-ENCOSTADO, join_style="mitre"))
    area = set_precision(area, ENCOSTADO / 10)
    partes = [q for g in getattr(area, "geoms", [area]) for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon" and q.area > 1e-6]
    return [(_anel(q.exterior.coords), [_anel(h.coords) for h in q.interiors]) for q in partes] or [(contorno, furos)]


def _anel(pontos) -> list[tuple[float, float]]:
    pts = [(float(x), float(y)) for x, y in pontos]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts.pop()
    return pts


@dataclass(frozen=True)
class ConjuntoIFC:
    """As peças de aço soldadas na fábrica: a marca e os ids do modelo, a principal primeiro."""
    marca: str
    ids: tuple[str, ...]


def exportar_ifc(prismas: Iterable, caminho: str | Path, *, nome_projeto: str = "Estructo", edificio_id: str = "ed",
                 nome_edificio: str = "Edifício", pavimentos: Iterable = (), nomes: dict[str, str] | None = None,
                 georreferencia: Georreferencia | None = None, fck: Callable | None = None, caa: str = "",
                 barras: Iterable[BarraIFC] = (), cabos=None, volumetria: dict | None = None,
                 perfil: Callable | None = None, conjuntos: Iterable[ConjuntoIFC] = ()) -> int:
    """Grava os prismas em IFC4. `cabos`: os cabos das lajes protendidas (`lajes.cabos_3d.Cabos3D`, LP.8), com
    `mu` e `acomodacao` (m) opcionais como atributos, em IfcTendon e IfcTendonAnchor. `pavimentos`: objetos com id, nome e cota; `nomes`: id do elemento → nome (P1, V3…);
    `fck(prisma)` → MPa (BIM.3: material «Concreto C<fck>» e Pset); `caa`: classe de agressividade (NBR 6118, 6.4).
    `volumetria`: id → ObjetoVolumetria (N.6), para o sólido sair com a primitiva exata, a classe e os atributos dele.
    `perfil(prisma)` → nome do perfil de aço, "" no concreto (MET.20b: material com a seção do catálogo).
    `conjuntos`: as peças de aço que saem soldadas da fábrica (MET.25b), em IfcElementAssembly.
    Devolve o nº de elementos gravados."""
    import ifcopenshell
    import ifcopenshell.guid  # noqa: F401  (garante o módulo carregado)

    nomes = nomes or {}
    geo = georreferencia or Georreferencia()
    f = ifcopenshell.file(schema="IFC4")
    org = f.createIfcOrganization(None, "Estructo")
    app = f.createIfcApplication(org, "0.1", "Estructo", "Estructo")
    pessoa = f.createIfcPerson(None, None, "Estructo")
    dono = f.createIfcOwnerHistory(f.createIfcPersonAndOrganization(pessoa, org), app, None, "NOCHANGE", None, None,
                                   None, int(time.time()))

    def ponto(x, y, z=None):
        return f.createIfcCartesianPoint((float(x), float(y)) if z is None else (float(x), float(y), float(z)))

    eixo_z, eixo_x = f.createIfcDirection((0.0, 0.0, 1.0)), f.createIfcDirection((1.0, 0.0, 0.0))
    lugar0 = f.createIfcAxis2Placement3D(ponto(0, 0, 0), eixo_z, eixo_x)
    ctx = f.createIfcGeometricRepresentationContext(None, "Model", 3, 1.0e-5, lugar0, None)
    corpo = f.createIfcGeometricRepresentationSubContext("Body", "Model", None, None, None, None, ctx, None,
                                                         "MODEL_VIEW", None)
    unidades = f.createIfcUnitAssignment([f.createIfcSIUnit(None, t, None, u) for t, u in
                                          (("LENGTHUNIT", "METRE"), ("AREAUNIT", "SQUARE_METRE"),
                                           ("VOLUMEUNIT", "CUBIC_METRE"), ("PLANEANGLEUNIT", "RADIAN"))])
    projeto = f.createIfcProject(guid("projeto:" + edificio_id), dono, nome_projeto, None, None, None, None, [ctx],
                                 unidades)
    if not geo.nula:
        crs = f.createIfcProjectedCRS("Sistema compartilhado", "Origem da arquitetura/obra (J.19c)")
        f.createIfcMapConversion(ctx, crs, geo.origem_x, geo.origem_y, geo.cota, math.cos(geo.rotacao),
                                 math.sin(geo.rotacao), 1.0)

    lp_site = f.createIfcLocalPlacement(None, lugar0)
    site = f.createIfcSite(guid("site:" + edificio_id), dono, "Terreno", None, None, lp_site, None, None, "ELEMENT")
    lp_edif = f.createIfcLocalPlacement(lp_site, lugar0)
    edif = f.createIfcBuilding(guid("edificio:" + edificio_id), dono, nome_edificio, None, None, lp_edif, None, None,
                               "ELEMENT")
    f.createIfcRelAggregates(guid("agr1:" + edificio_id), dono, None, None, projeto, [site])
    f.createIfcRelAggregates(guid("agr2:" + edificio_id), dono, None, None, site, [edif])

    andares, filhos = {}, {}
    for pav in sorted(pavimentos, key=lambda p: float(getattr(p, "cota", 0.0) or 0.0)):
        cota = float(getattr(pav, "cota", 0.0) or 0.0)
        lp = f.createIfcLocalPlacement(lp_edif, f.createIfcAxis2Placement3D(ponto(0, 0, cota), None, None))
        st = f.createIfcBuildingStorey(guid("pav:" + pav.id), dono, pav.nome, None, None, lp, None, None, "ELEMENT",
                                       cota)
        andares[pav.id] = (st, cota, pav.nome)
        filhos[st] = []
    if andares:
        f.createIfcRelAggregates(guid("agr3:" + edificio_id), dono, None, None, edif, [s for s, _c, _n in
                                                                                     andares.values()])

    # cinza de concreto (sem estilo o Trimble e o Navisworks pintam cada classe de uma cor)
    estilo = f.createIfcSurfaceStyle("Concreto", "BOTH", [f.createIfcSurfaceStyleShading(
        f.createIfcColourRgb(None, 0.75, 0.75, 0.73), 0.0)])
    materiais: dict[float | None, object] = {}
    por_material: dict[object, list] = {}

    def material_de(valor):
        # BIM.3: um material por classe de concreto (NBR 8953: C<fck em MPa>), que o Revit e o Navisworks agrupam
        if valor not in materiais:
            nome = f"Concreto armado C{valor:g}" if valor else "Concreto armado"
            materiais[valor] = f.createIfcMaterial(nome, None, "concrete")
            por_material[materiais[valor]] = []
        return materiais[valor]

    sem_andar, elementos, perfil_de_aco = [], [], perfil
    estilos_malha: dict = {}
    for p in sorted(prismas, key=_ordem_prisma):
        contorno = _anel(p.contorno)
        altura = float(p.z1) - float(p.z0)
        if len(contorno) < 3 or altura <= 0 or p.tipo == "Furos":        # AS.7d: o anel que marca o furo na tela não é peça
            continue
        st, cota, nome_pav = andares.get(p.pavimento_id, (None, 0.0, ""))
        obj = (volumetria or {}).get(p.elemento_id)
        if obj is not None:                       # N.6: nem concreto nem quantitativo estrutural
            el = gravar_volumetria(f, obj, p, dono=dono, corpo=corpo, cota_andar=cota, nome_andar=nome_pav, guid=guid,
                                   lugar_do_andar=st.ObjectPlacement if st else lp_edif,
                                   estilo=_estilo_malha(f, tuple(p.cor), p.opacidade, estilos_malha))
            chave_mat = "volumetria:" + obj.material
            if chave_mat not in materiais:
                materiais[chave_mat] = f.createIfcMaterial(f"{obj.material} (volumetria)", None, None)
                por_material[materiais[chave_mat]] = []
            por_material[materiais[chave_mat]].append(el)
            elementos.append(el)
            (filhos[st] if st else sem_andar).append(el)
            continue
        if getattr(p, "vertices", ()) and getattr(p, "triangulos", ()):
            # CA3D (11/12/2026): o sólido em malha (tirante inclinado, cabeça, sapata chanfrada, muro, escada, pilar
            # inclinado) vai como é, em IfcTriangulatedFaceSet (IFC4 8.8.3.43), não como a extrusão da silhueta
            lista = f.createIfcCartesianPointList3D([(float(x), float(y), float(z) - cota) for x, y, z in p.vertices])
            solido = f.createIfcTriangulatedFaceSet(lista, None, True,
                                                    [tuple(int(k) + 1 for k in t3) for t3 in p.triangulos], None)
            cor = getattr(p, "cor", None)
            opac = float(getattr(p, "opacidade", 1.0))
            f.createIfcStyledItem(solido, [estilo if cor is None or (tuple(cor) == (0.72, 0.72, 0.72) and opac >= 1.0)
                                           else _estilo_malha(f, tuple(cor), opac, estilos_malha)], None)
            forma = f.createIfcProductDefinitionShape(None, None, [f.createIfcShapeRepresentation(
                corpo, "Body", "Tessellation", [solido])])
        else:
            pedacos = []
            for anel, vazios in _contornos_simples(contorno, [a for a in (_anel(h) for h in (p.furos or ())) if len(a) >= 3]):
                externo = f.createIfcPolyline([ponto(x, y) for x, y in anel + anel[:1]])
                furos = [f.createIfcPolyline([ponto(x, y) for x, y in a + a[:1]]) for a in vazios]
                perfil = (f.createIfcArbitraryProfileDefWithVoids("AREA", None, externo, furos) if furos else
                          f.createIfcArbitraryClosedProfileDef("AREA", None, externo))
                # extrusão a partir do fundo do sólido, em coordenadas do andar (z relativo à cota do pavimento)
                base = f.createIfcAxis2Placement3D(ponto(0, 0, float(p.z0) - cota), None, None)
                pedacos.append(f.createIfcExtrudedAreaSolid(perfil, base, eixo_z, altura))
                f.createIfcStyledItem(pedacos[-1], [_estilo_malha(f, CORES_EXTRA["Capa"], 1.0, estilos_malha) if p.tipo == "Capa"
                                                    else _estilo_malha(f, tuple(p.cor), 1.0, estilos_malha) if getattr(p, "cor", None)
                                                    else estilo], None)
            forma = f.createIfcProductDefinitionShape(None, None, [f.createIfcShapeRepresentation(
                corpo, "Body", "SweptSolid", pedacos)])
        nome_perfil = perfil_de_aco(p) if perfil_de_aco else ""       # MET.20b
        lp = f.createIfcLocalPlacement(st.ObjectPlacement if st else lp_edif, lugar0)
        classe, predef, pset_comum = PINOS if getattr(p, "pinos", 0) else classe_ifc("Barra metálica" if nome_perfil and p.tipo == "Chapa metálica" else p.tipo)       # MET.28d: a cantoneira de ligação
        nome = nomes.get(p.elemento_id) or p.tipo
        if MATERIAL_DO_TIPO.get(p.tipo, ACO_ESTRUTURAL) != ACO_ESTRUTURAL:            # CA3D: «CE1 T1.2 bulbo» (trecho, linha.tirante e peça)
            nome = f"{nome} {' '.join(p.id.split(':')[-2:])}"
        elif isinstance(p, Prancha) and p.material == ENCHIMENTO:                    # AS.11g
            nome = f"{nome} concreto"
        elif p.tipo == "Capa":
            nome = f"{nome} capa"
        elif p.tipo == "Enchimento do cálice":    # PRE.14b
            nome = f"{nome} enchimento do cálice"
        elif p.tipo in ("Painel", "Fechamento"):
            nome = f"{nome} {'painel' if p.tipo == 'Painel' else 'arremate' if p.arremate else 'pinos' if p.pinos else 'chapa'} {p.id.split(':')[-1]}"
        elif p.tipo == "Longarina":               # «CE1 L1»
            nome = f"{nome} {p.id.split(':')[-1]}"
        g = guid("solido:" + p.id)
        if classe == "IfcTendon":
            el = f.create_entity(classe, GlobalId=g, OwnerHistory=dono, Name=nome, ObjectType=p.tipo,
                                 ObjectPlacement=lp, Representation=forma, Tag=p.elemento_id, PredefinedType=predef)
        elif classe == "IfcTendonAnchor":
            el = f.create_entity(classe, GlobalId=g, OwnerHistory=dono, Name=nome, ObjectType=p.tipo,
                                 ObjectPlacement=lp, Representation=forma, Tag=p.elemento_id, PredefinedType=predef)
        elif classe == "IfcMechanicalFastener":
            el = f.create_entity(classe, GlobalId=g, OwnerHistory=dono, Name=nome, ObjectType=p.tipo,
                                 ObjectPlacement=lp, Representation=forma, Tag=p.elemento_id, PredefinedType=predef)
        elif classe == "IfcBuildingElementProxy":
            el = f.create_entity(classe, g, dono, nome, p.tipo, None, lp, forma, p.elemento_id)
        elif classe == "IfcStair":
            el = f.create_entity(classe, g, dono, nome, p.tipo, None, lp, forma, p.elemento_id, predef)
        else:
            el = f.create_entity(classe, g, dono, nome, p.tipo, nome_perfil or None, lp, forma, p.elemento_id, predef)
        elementos.append(el)
        if nome_perfil:
            valor_fck = None
            por_material[_perfil_do_catalogo(f, nome_perfil, materiais, por_material)].append(el)
        elif p.tipo in MATERIAL_DO_TIPO or p.tipo == "Fechamento":
            valor_fck = None
            # AS.11c: a prancha de madeira; AS.9a: o produto da telha ou do painel
            nome_mat, cat = (p.material, "concrete" if p.material == ENCHIMENTO else "wood") if isinstance(p, Prancha) else MATERIAL_DO_TIPO.get(p.tipo) or (p.produto, None)
            chave_mat = "aço" if (nome_mat, cat) == ACO_ESTRUTURAL else nome_mat
            if chave_mat not in materiais:
                materiais[chave_mat] = f.createIfcMaterial(nome_mat, None, cat)
            por_material.setdefault(materiais[chave_mat], []).append(el)
        else:
            valor_fck = float(fck(p)) if fck else None
            por_material[material_de(valor_fck)].append(el)
        (filhos[st] if st else sem_andar).append(el)
        props = [f.createIfcPropertySingleValue("ID Estructo", None, f.createIfcIdentifier(p.elemento_id), None),
                 f.createIfcPropertySingleValue("Tipo", None, f.createIfcLabel(p.tipo), None),
                 f.createIfcPropertySingleValue("Pavimento", None, f.createIfcLabel(nome_pav), None),
                 f.createIfcPropertySingleValue("Volume", None, f.createIfcVolumeMeasure(float(p.volume)), None)]
        if nome_perfil:
            props.append(f.createIfcPropertySingleValue("Perfil", None, f.createIfcLabel(nome_perfil), None))
        if valor_fck:
            props.append(f.createIfcPropertySingleValue("fck (MPa)", None, f.createIfcReal(valor_fck), None))
        if p.tipo == "Fechamento":
            props += [f.createIfcPropertySingleValue("Produto", None, f.createIfcLabel(p.produto), None),
                      f.createIfcPropertySingleValue("Área", None, f.createIfcAreaMeasure(p.area), None),
                      f.createIfcPropertySingleValue("Massa (kg)", None, f.createIfcReal(p.massa), None)]
        if caa and not nome_perfil and p.tipo != "Fechamento":
            props.append(f.createIfcPropertySingleValue("Classe de agressividade", None, f.createIfcLabel(caa), None))
        # quantidades (IFC4 Qto_*BaseQuantities): volume de concreto, para o quantitativo na coordenação
        f.createIfcRelDefinesByProperties(guid("rdq:" + p.id), dono, None, None, [el], f.createIfcElementQuantity(
            guid("qto:" + p.id), dono, "Qto_" + classe[3:] + "BaseQuantities", None, None,
            [f.createIfcQuantityVolume("NetVolume", None, None, float(p.volume), None)]))
        f.createIfcRelDefinesByProperties(guid("rdp:" + p.id), dono, None, None, [el], f.createIfcPropertySet(
            guid("pset:" + p.id), dono, "Estructo", None, props))
        if pset_comum:
            comuns = [*([] if p.tipo == "Fechamento" else [f.createIfcPropertySingleValue("LoadBearing", None, f.createIfcBoolean(True), None)]),
                      f.createIfcPropertySingleValue("Reference", None, f.createIfcIdentifier(nome), None)]
            f.createIfcRelDefinesByProperties(guid("rdc:" + p.id), dono, None, None, [el], f.createIfcPropertySet(
                guid("psc:" + p.id), dono, pset_comum, None, comuns))
    # BIM.2 armaduras: IfcReinforcingBar com IfcSweptDiskSolid (IFC4 8.8.3.37: o círculo da bitola varrido ao longo do
    # eixo), PredefinedType .MAIN., NominalDiameter e BarLength (IFC4 6.1.3.9); no andar do elemento que a contém
    acos: dict[str, object] = {}
    estilos_bitola: dict[float, object] = {}
    tipos_barra: dict[tuple, tuple] = {}
    psets_barra: dict[tuple, list] = {}

    def estilo_bitola(phi: float):
        from estructo.colisao.cena import CORES_BITOLA, cor_da_bitola
        k = min(CORES_BITOLA, key=lambda q: abs(q - float(phi)))
        if k not in estilos_bitola:
            r, g, bl = cor_da_bitola(k)
            estilos_bitola[k] = f.createIfcSurfaceStyle(f"Aço ø{k:g}", "BOTH", [f.createIfcSurfaceStyleShading(
                f.createIfcColourRgb(None, float(r), float(g), float(bl)), 0.0)])
        return estilos_bitola[k]
    forma_l = None                                # a cantoneira dos conectores, uma vez só
    repetidas: dict[str, int] = {}                # barras de mesma chave no elemento: o GlobalId leva a ordem entre elas
    por_elemento: dict[str, list] = {}
    for el in elementos:
        por_elemento.setdefault(el.Tag, []).append(el)
    barras = list(barras)
    das_vigas = cabos_das_vigas([b for b in barras if b.uso == "cordoalha"], nomes)      # W.8b
    for b in barras:
        pts = [tuple(map(float, q)) for q in b.pontos]
        if b.uso == "cordoalha" or len(pts) < 2 or b.bitola <= 0:
            continue
        if b.uso == BAINHA:                              # PRE.13d
            _bainha_ifc(f, b, pts, dono, corpo, lugar0, ponto, andares, filhos, sem_andar, elementos, nomes, lp_edif)
            continue
        nome_aco = "Aço CA-" + b.aco.rstrip("AB") if b.aco[:2].isdigit() else "Aço " + b.aco
        if nome_aco not in acos:
            acos[nome_aco] = f.createIfcMaterial(nome_aco, None, "steel")
            por_material[acos[nome_aco]] = []
        aco = acos[nome_aco]
        if b.uso == CANTONEIRA:                          # PRE.23f
            peca, forma_l = _cantoneira_ifc(f, b, pts, dono, corpo, lugar0, ponto, andares, filhos, sem_andar, elementos, nomes, lp_edif, forma_l)
            por_material[aco].append(peca)
            psets_barra.setdefault((nomes.get(b.elemento_id) or b.elemento_id, b.posicao), []).append(peca)
            continue
        st, cota, _n = andares.get(b.pavimento_id, (None, 0.0, ""))
        raio = b.bitola / 2000.0
        if len(pts) > 3 and math.dist(pts[0], pts[-1]) < 1e-9:
            # barra fechada (estribo, anel): o IfcSweptDiskSolid não fecha sobre si (o IfcOpenShell recusa a forma);
            # o último trecho para 1 ø antes do ponto inicial, como a emenda do anel
            ux, uy, uz = (pts[-2][k] - pts[-1][k] for k in range(3))
            n = math.sqrt(ux * ux + uy * uy + uz * uz) or 1.0
            d = min(b.bitola / 1000.0, n / 2)
            pts[-1] = (pts[-1][0] + ux / n * d, pts[-1][1] + uy / n * d, pts[-1][2] + uz / n * d)
        # otimização (regra 14, 28/11/2026): barras de mesma forma (eixo igual a menos de 0,1 mm, mesma bitola e aço)
        # são um IfcReinforcingBarType com a geometria uma vez só (IfcRepresentationMap), e cada barra é um
        # IfcMappedItem transladado ao seu 1º ponto (IFC4 8.18.3.6 IfcCartesianTransformationOperator3D). Estribos e
        # barras repetidas ao longo das vigas e pilares deixam de repetir o sólido.
        x0, y0, z0 = pts[0]
        rel = tuple((round(x - x0, 4), round(y - y0, 4), round(z - z0, 4)) for x, y, z in pts)
        chave_tipo = (rel, round(float(b.bitola), 2), b.aco)
        if chave_tipo not in tipos_barra:
            eixo = f.createIfcPolyline([ponto(*q) for q in rel])
            solido = f.createIfcSweptDiskSolid(eixo, raio, None, None, None)
            # cor por bitola (pedido do Eng. Rodrigo, 28/11/2026): a MESMA paleta da vista 3D de armaduras
            # (`colisao.cena.CORES_BITOLA`), um estilo de superfície por bitola
            f.createIfcStyledItem(solido, [estilo_bitola(b.bitola)], None)
            mapa = f.createIfcRepresentationMap(lugar0, f.createIfcShapeRepresentation(
                corpo, "Body", "AdvancedSweptSolid", [solido]))
            tipo = f.createIfcReinforcingBarType(
                guid(f"tipo-barra:{len(tipos_barra)}:{chave_tipo}"), dono, f"{b.posicao} ø{b.bitola:g}", None, None,
                None, [mapa], None, None, "MAIN", b.bitola / 1000.0, math.pi * raio ** 2, comprimento(pts),
                "PLAIN" if b.aco == ACO_LISO else "TEXTURED", None, None)
            tipos_barra[chave_tipo] = (tipo, mapa, [])
        tipo, mapa, instancias = tipos_barra[chave_tipo]
        operador = f.createIfcCartesianTransformationOperator3D(None, None, ponto(x0, y0, z0 - cota), None, None)
        forma = f.createIfcProductDefinitionShape(None, None, [f.createIfcShapeRepresentation(
            corpo, "Body", "MappedRepresentation", [f.createIfcMappedItem(mapa, operador)])])
        lp = f.createIfcLocalPlacement(st.ObjectPlacement if st else lp_edif, lugar0)
        nome_host = nomes.get(b.elemento_id) or b.elemento_id
        semente = f"barra:{b.elemento_id}:{b.pavimento_id}:{b.chave or b.posicao}"
        repetidas[semente] = repetidas.get(semente, 0) + 1
        barra = f.createIfcReinforcingBar(guid(f"{semente}:{repetidas[semente]}"),
                                          dono, f"{nome_host} {b.posicao} ø{b.bitola:g}", "Armadura", None, lp,
                                          forma, b.elemento_id, None, b.bitola / 1000.0, math.pi * raio ** 2,
                                          comprimento(pts), "MAIN", "TEXTURED")
        elementos.append(barra)
        instancias.append(barra)
        por_material[aco].append(barra)
        (filhos[st] if st else sem_andar).append(barra)
        # um Pset por posição do elemento, ligado a todas as barras dela (otimização: não repete o Pset por barra)
        psets_barra.setdefault((nome_host, b.posicao), []).append(barra)
    for (nome_host, posicao), grupo in psets_barra.items():
        props = [f.createIfcPropertySingleValue("Posição", None, f.createIfcLabel(posicao), None),
                 f.createIfcPropertySingleValue("Elemento", None, f.createIfcLabel(nome_host), None)]
        semente = f"{nome_host}:{posicao}:{grupo[0].GlobalId}"
        f.createIfcRelDefinesByProperties(guid("rdb:" + semente), dono, None, None, grupo, f.createIfcPropertySet(
            guid("psb:" + semente), dono, "Estructo", None, props))
    for tipo, _mapa, instancias in tipos_barra.values():
        f.createIfcRelDefinesByType(guid("rdt:" + tipo.GlobalId), dono, None, None, instancias, tipo)
    if das_vigas.cordoalhas:
        if cabos is None:
            cabos = das_vigas
        else:
            cabos = replace(cabos, cordoalhas=[*cabos.cordoalhas, *das_vigas.cordoalhas],
                            ancoragens=[*cabos.ancoragens, *das_vigas.ancoragens])
    if cabos is not None:
        _cabos_ifc(f, cabos, dono, corpo, lugar0, ponto, andares, filhos, sem_andar, elementos, nomes, lp_edif)
    _conjuntos_ifc(f, conjuntos, dono, ponto, andares, filhos, sem_andar, elementos, lp_edif)
    for st, els in filhos.items():
        if els:
            f.createIfcRelContainedInSpatialStructure(guid("cont:" + st.GlobalId), dono, None, None, els, st)
    if sem_andar:
        f.createIfcRelContainedInSpatialStructure(guid("cont:edif:" + edificio_id), dono, None, None, sem_andar, edif)
    for mat, els in por_material.items():
        if els:
            f.createIfcRelAssociatesMaterial(guid(f"mat:{edificio_id}:{_nome_do_material(mat)}"), dono, None, None, els, mat)
    f.write(str(caminho))
    return len(elementos)


def _nome_do_material(mat) -> str:
    return mat.ForProfileSet.Name if mat.is_a("IfcMaterialProfileSetUsage") else mat.Name


def _conjuntos_ifc(f, conjuntos, dono, ponto, andares, filhos, sem_andar, elementos, lp_edif) -> None:
    """MET.25b: um IfcElementAssembly (IFC4 6.1.3.13) por conjunto de fábrica, com as peças dele por IfcRelAggregates. A peça agregada sai da
    lista do andar, que passa a ter o conjunto, e o lugar dela fica relativo ao do conjunto."""
    lista = list(conjuntos)
    if not lista:
        return
    por_id: dict[str, list] = {}
    for el in elementos:
        if el.is_a("IfcBuildingElement") or el.is_a("IfcElementComponent"):
            por_id.setdefault(el.Tag, []).append(el)
    lugar_de = {el.id(): (st, cota) for st, cota, _nome in andares.values() for el in filhos[st]}
    for c in lista:
        pecas = [(i, el) for i in c.ids for el in por_id.get(i, ())]
        if len({i for i, _el in pecas}) < 2:                 # o filtro da exportação deixou só uma: vai como peça
            continue
        st, cota = min((lugar_de.get(el.id(), (None, 0.0)) for i, el in pecas if i == pecas[0][0]), key=lambda x: x[1])
        lp = f.createIfcLocalPlacement(st.ObjectPlacement if st else lp_edif, f.createIfcAxis2Placement3D(ponto(0, 0, 0), None, None))
        conjunto = f.create_entity("IfcElementAssembly", GlobalId=guid("conjunto:" + c.ids[0]), OwnerHistory=dono, Name=c.marca, ObjectType="Conjunto soldado",
                                   ObjectPlacement=lp, Tag=c.marca, AssemblyPlace="FACTORY", PredefinedType="USERDEFINED")
        for _i, el in pecas:
            dele, z = lugar_de.get(el.id(), (None, 0.0))
            el.ObjectPlacement = f.createIfcLocalPlacement(lp, f.createIfcAxis2Placement3D(ponto(0, 0, z - cota), None, None))
            (filhos[dele] if dele else sem_andar).remove(el)
        f.createIfcRelAggregates(guid("agrc:" + c.ids[0]), dono, None, None, conjunto, [el for _i, el in pecas])
        (filhos[st] if st else sem_andar).append(conjunto)


def conjuntos_do_edificio(edificio, criterios=()) -> list[ConjuntoIFC]:
    """Os conjuntos soldados do modelo, com a marca da fabricação (a mesma das pranchas); sem ela, o nome da peça principal."""
    from estructo.modelo import pecas_soldadas as ps
    achados = ps.conjuntos(edificio)
    if not achados:
        return []
    from estructo.aco import fabricacao as fb
    try:
        marcas = {i: marca for marca, js in fb.fabricacao(edificio, criterios).conjuntos.items() for ids in js for i in ids}
    except ValueError:                                       # modelo que a fabricação recusa: a marca não impede o arquivo de sair
        marcas = {}
    nomes = {i: o.nome for i, (_t, o) in ps.pecas(edificio).items()}
    return [ConjuntoIFC(marcas.get(c.ids[0]) or nomes[c.ids[0]], c.ids) for c in achados]


def _perfil_do_catalogo(f, nome: str, materiais: dict, por_material: dict):
    """MET.20b: o IfcMaterialProfileSet (IFC4 8.10.3.11) do perfil de aço. O I vai como IfcIShapeProfileDef, o de mesas
    diferentes como IfcAsymmetricIShapeProfileDef, o T como IfcTShapeProfileDef e o U como IfcUShapeProfileDef, com o nome do catálogo, que
    os programas de estrutura metálica leem como a seção da barra. O de altura variável (AS.4b) leva a seção do início e a do fim
    (IfcMaterialProfileSetUsageTapering, 8.10.3.13)."""
    chave = "perfil:" + nome
    if chave not in materiais:
        from estructo.modelo.perfis_metalicos import U_LAMINADO, catalogo, contornos, inclinacao_da_mesa, na_altura, raios
        if "aço" not in materiais:
            materiais["aço"] = f.createIfcMaterial("Aço estrutural", None, "steel")
        p = catalogo().get(nome)
        if p is not None and p.alturas:
            pontas = [f.createIfcMaterialProfileSet(nome, None, [f.createIfcMaterialProfile(
                nome, None, materiais["aço"], f.create_entity(
                    "IfcIShapeProfileDef", ProfileType="AREA", ProfileName=nome, OverallWidth=q.b / 1000.0, OverallDepth=q.h / 1000.0,
                    WebThickness=q.tw / 1000.0, FlangeThickness=q.tf / 1000.0), None, None)], None) for q in (na_altura(p, 0.0), na_altura(p, 1.0))]
            materiais[chave] = f.createIfcMaterialProfileSetUsageTapering(pontas[0], None, None, pontas[1], None)
            por_material[materiais[chave]] = []
            return materiais[chave]
        medidas = [x / 1000.0 for x in (p.h, p.b, p.tw, p.tf)] if p is not None else []
        r, r2 = raios(p) if p is not None else (0.0, 0.0)                    # MET.33
        if p is not None and p.mesas:
            (bs, ts), (bi, ti) = ((b / 1000.0, t / 1000.0) for b, t in p.mesas)
            secao = f.create_entity("IfcAsymmetricIShapeProfileDef", ProfileType="AREA", ProfileName=nome, BottomFlangeWidth=bi, OverallDepth=medidas[0],
                                    WebThickness=medidas[2], BottomFlangeThickness=ti, TopFlangeWidth=bs, TopFlangeThickness=ts)
        elif p is not None and p.forma == "T":
            secao = f.create_entity("IfcTShapeProfileDef", ProfileType="AREA", ProfileName=nome, Depth=medidas[0], FlangeWidth=medidas[1],
                                    WebThickness=medidas[2], FlangeThickness=medidas[3], FilletRadius=r or None)
        elif p is not None and p.forma == "I":
            secao = f.create_entity("IfcIShapeProfileDef", ProfileType="AREA", ProfileName=nome, OverallWidth=medidas[1],
                                    OverallDepth=medidas[0], WebThickness=medidas[2], FlangeThickness=medidas[3], FilletRadius=r or None)
        elif p is not None and p.familia == U_LAMINADO:
            secao = f.create_entity("IfcUShapeProfileDef", ProfileType="AREA", ProfileName=nome, Depth=medidas[0],
                                    FlangeWidth=medidas[1], WebThickness=medidas[2], FlangeThickness=medidas[3], FilletRadius=r,
                                    EdgeRadius=r2, FlangeSlope=math.atan(inclinacao_da_mesa(p)))
        elif p is not None:
            def anel(xy):
                pts = [f.createIfcCartesianPoint((float(u), float(v))) for u, v in xy]
                return f.createIfcPolyline([*pts, pts[0]])
            corpos = [f.createIfcArbitraryProfileDefWithVoids("AREA", nome, anel(c.contorno), [anel(c.vazio)]) if c.vazio else
                      f.createIfcArbitraryClosedProfileDef("AREA", nome, anel(c.contorno)) for c in contornos(p)]
            secao = corpos[0] if len(corpos) == 1 else f.createIfcCompositeProfileDef("AREA", nome, corpos, None)
        else:
            secao = f.create_entity("IfcProfileDef", ProfileType="AREA", ProfileName=nome)
        materiais[chave] = f.createIfcMaterialProfileSet(nome, None, [f.createIfcMaterialProfile(
            nome, None, materiais["aço"], secao, None, None)], None)
        por_material[materiais[chave]] = []
    return materiais[chave]


def _bainha_ifc(f, b, pts, dono, corpo, lugar0, ponto, andares, filhos, sem_andar, elementos, nomes, lp_edif) -> None:
    """PRE.13d: a bainha corrugada por onde passa a armadura da capa, um tubo de face a face do pilar (IfcDiscreteAccessory), fora das barras."""
    st, cota, _n = andares.get(b.pavimento_id, (None, 0.0, ""))
    raio = b.bitola / 2000.0
    solido = f.createIfcSweptDiskSolid(f.createIfcPolyline([ponto(x, y, z - cota) for x, y, z in pts]), raio + PAREDE_BAINHA, raio, None, None)
    f.createIfcStyledItem(solido, [f.createIfcSurfaceStyle("Bainha corrugada", "BOTH", [f.createIfcSurfaceStyleShading(
        f.createIfcColourRgb(None, *COR_BAINHA), 0.0)])], None)
    forma = f.createIfcProductDefinitionShape(None, None, [f.createIfcShapeRepresentation(corpo, "Body", "AdvancedSweptSolid", [solido])])
    peca = f.createIfcDiscreteAccessory(guid(f"bainha:{b.elemento_id}:{b.chave}"), dono, f"{nomes.get(b.elemento_id) or b.elemento_id} {b.posicao}",
                                        None, "Bainha corrugada", f.createIfcLocalPlacement(st.ObjectPlacement if st else lp_edif, lugar0), forma,
                                        b.elemento_id, "USERDEFINED")
    elementos.append(peca)
    (filhos[st] if st else sem_andar).append(peca)


def _cantoneira_ifc(f, b, pts, dono, corpo, lugar0, ponto, andares, filhos, sem_andar, elementos, nomes, lp_edif, mapa) -> tuple:
    """PRE.23f: a cantoneira do conector das mesas do painel π (IfcDiscreteAccessory). Devolve (a peça, o mapa da forma, igual em todas):
    x ao longo da aba deitada, y para baixo e z ao longo da cantoneira."""
    from estructo.colisao.cena import COR_ACO
    a, fim, dentro = pts
    st, cota, _n = andares.get(b.pavimento_id, (None, 0.0, ""))
    if mapa is None:
        secao = [f.createIfcCartesianPoint(q) for q in secao_da_cantoneira()]
        solido = f.createIfcExtrudedAreaSolid(f.createIfcArbitraryClosedProfileDef("AREA", "L", f.createIfcPolyline([*secao, secao[0]])), lugar0,
                                              f.createIfcDirection((0.0, 0.0, 1.0)), math.dist(a, fim))
        f.createIfcStyledItem(solido, [f.createIfcSurfaceStyle("Cantoneira", "BOTH", [f.createIfcSurfaceStyleShading(
            f.createIfcColourRgb(None, *COR_ACO), 0.0)])], None)
        mapa = f.createIfcRepresentationMap(lugar0, f.createIfcShapeRepresentation(corpo, "Body", "SweptSolid", [solido]))
    igual = f.createIfcCartesianTransformationOperator3D(None, None, ponto(0.0, 0.0, 0.0), None, None)
    forma = f.createIfcProductDefinitionShape(None, None, [f.createIfcShapeRepresentation(
        corpo, "Body", "MappedRepresentation", [f.createIfcMappedItem(mapa, igual)])])
    eixo, aba = (f.createIfcDirection(tuple((q - p) / math.dist(de, ate) for p, q in zip(de, ate))) for de, ate in ((a, fim), (fim, dentro)))
    lugar = f.createIfcLocalPlacement(st.ObjectPlacement if st else lp_edif, f.createIfcAxis2Placement3D(ponto(a[0], a[1], a[2] - cota), eixo, aba))
    peca = f.createIfcDiscreteAccessory(guid(f"cantoneira:{b.elemento_id}:{b.pavimento_id}:{b.chave}"), dono,
                                        f"{nomes.get(b.elemento_id) or b.elemento_id} {b.posicao}", None, "Cantoneira do conector", lugar, forma,
                                        b.elemento_id, "USERDEFINED")
    elementos.append(peca)
    (filhos[st] if st else sem_andar).append(peca)
    return peca, mapa


def _cabos_ifc(f, cabos, dono, corpo, lugar0, ponto, andares, filhos, sem_andar, elementos, nomes, lp_edif) -> None:
    """LP.8 (lajes) e W.8b (vigas): cada cordoalha dos cabos protendidos é um IfcTendon (IFC4 8.8.3.40, tipo STRAND: monocordoalha
    engraxada) com IfcSweptDiskSolid ao longo do eixo (o círculo da capa de PEAD, a envolvente da colisão), diâmetro e
    área nominais da NBR 7483, a força P0 da cordoalha (TensionForce, N) e a tensão P0/Ap (PreStress, Pa), μ e a
    acomodação da ancoragem quando vierem; cada placa é um IfcTendonAnchor (8.8.3.41: TENSIONING_END na ativa,
    FIXED_END na passiva) com o bloco realista do VigaCalc (`protensao.ancoragem_3d`) num IfcRepresentationMap por tipo,
    em IfcTriangulatedFaceSet por material, com as cores do app, girado por IfcCartesianTransformationOperator3D
    (a = vertical, b = horizontal, u = para dentro). No andar do pavimento do cabo, z relativo à cota dele."""
    import numpy as np

    from estructo.lajes import cabos_3d as c3
    from estructo.protensao import ancoragem_3d as a3
    from estructo.protensao.vigacalc import protensao_3d as p3
    aco = f.createIfcMaterial("Aço CP-190 RB", None, "steel")
    capa = f.createIfcSurfaceStyle("Cordoalha engraxada (PEAD)", "BOTH", [f.createIfcSurfaceStyleShading(
        f.createIfcColourRgb(None, *map(float, a3.COR_CAPA)), 0.0)])
    raio = p3.D_CAPA / 200.0                                   # m, a capa de PEAD
    novos = []
    for c in cabos.cordoalhas:
        pts = [tuple(map(float, q)) for q in c.pontos]
        if len(pts) < 2:
            continue
        st, cota, _n = andares.get(c.pavimento_id, (None, 0.0, ""))
        x0, y0, z0 = pts[0]
        eixo = f.createIfcPolyline([ponto(x - x0, y - y0, z - z0) for x, y, z in pts])
        solido = f.createIfcSweptDiskSolid(eixo, raio, None, None, None)
        f.createIfcStyledItem(solido, [capa], None)
        forma = f.createIfcProductDefinitionShape(None, None, [f.createIfcShapeRepresentation(
            corpo, "Body", "AdvancedSweptSolid", [solido])])
        lp = f.createIfcLocalPlacement(st.ObjectPlacement if st else lp_edif,
                                       f.createIfcAxis2Placement3D(ponto(x0, y0, z0 - cota), None, None))
        area = c3.area_da_cordoalha(c.bitola) * 1e-6           # m²
        forca = float(c.forca_p0) * 1000.0                     # N
        mu = c.mu if c.mu is not None else getattr(cabos, "mu", None)
        slip = c.acomodacao if c.acomodacao is not None else getattr(cabos, "acomodacao", None)
        t = f.createIfcTendon(guid(f"cordoalha:{c.pavimento_id}:{c.id}"), dono, f"{c.feixe} cabo {c.indice} "
                              f"cordoalha {c.cordoalha}", c.descricao, None, lp, forma,
                              c.id, "CP 190 RB", "STRAND", float(c.bitola) / 1000.0, area,
                              forca if forca > 0 else None, forca / area if forca > 0 else None,
                              float(mu) if mu is not None else None, float(slip) if slip is not None else None,
                              None)
        (filhos[st] if st else sem_andar).append(t)
        elementos.append(t)
        novos.append(t)
        props = [f.createIfcPropertySingleValue("Feixe", None, f.createIfcLabel(c.feixe), None),
                 f.createIfcPropertySingleValue("Cabo", None, f.createIfcInteger(int(c.indice)), None),
                 f.createIfcPropertySingleValue("Cordoalha", None, f.createIfcInteger(int(c.cordoalha)), None),
                 f.createIfcPropertySingleValue("Comprimento", None, f.createIfcLengthMeasure(comprimento(pts)),
                                                None)]
        if c.laje_id:
            props.append(f.createIfcPropertySingleValue("Elemento", None,
                                                        f.createIfcLabel(nomes.get(c.laje_id) or c.laje_id), None))
        f.createIfcRelDefinesByProperties(guid(f"rdt-cabo:{c.pavimento_id}:{c.id}"), dono, None, None, [t],
                                          f.createIfcPropertySet(guid(f"pst-cabo:{c.pavimento_id}:{c.id}"), dono,
                                                                 "Estructo", None, props))
    # ancoragens: o bloco uma vez por tipo, em cm → m pela escala do operador
    mapas = {}

    def mapa(tipo: str):
        if tipo not in mapas:
            itens = []
            for mat, v, tri in a3.pecas_locais(tipo):
                lista = f.createIfcCartesianPointList3D([tuple(map(float, q)) for q in np.asarray(v) / 100.0])
                faces = f.createIfcTriangulatedFaceSet(lista, None, None,
                                                       [tuple(int(k) + 1 for k in t3) for t3 in np.asarray(tri)], None)
                r, g, b = a3.CORES[mat]
                transp = 1.0 - a3.OPACIDADE.get(mat, 1.0)
                f.createIfcStyledItem(faces, [f.createIfcSurfaceStyle(mat, "BOTH", [f.createIfcSurfaceStyleRendering(
                    f.createIfcColourRgb(None, float(r), float(g), float(b)), transp, None, None, None, None, None,
                    None, "NOTDEFINED")])], None)
                itens.append(faces)
            mapas[tipo] = f.createIfcRepresentationMap(lugar0, f.createIfcShapeRepresentation(
                corpo, "Body", "Tessellation", itens))
        return mapas[tipo]
    for an in cabos.ancoragens:
        st, cota, _n = andares.get(an.pavimento_id, (None, 0.0, ""))
        A, B, U = c3.base_da_placa(an)
        x, y, z = map(float, an.origem)
        op = f.createIfcCartesianTransformationOperator3D(
            f.createIfcDirection(tuple(map(float, A))), f.createIfcDirection(tuple(map(float, B))),
            ponto(x, y, z - cota), None, f.createIfcDirection(tuple(map(float, U))))
        forma = f.createIfcProductDefinitionShape(None, None, [f.createIfcShapeRepresentation(
            corpo, "Body", "MappedRepresentation", [f.createIfcMappedItem(mapa(an.tipo), op)])])
        lp = f.createIfcLocalPlacement(st.ObjectPlacement if st else lp_edif, lugar0)
        nome = "Ancoragem ativa" if an.tipo == "A" else "Ancoragem passiva"
        a = f.createIfcTendonAnchor(guid(f"ancoragem:{an.pavimento_id}:{an.id}"), dono, nome, None, None, lp, forma,
                                    an.id, None, "TENSIONING_END" if an.tipo == "A" else "FIXED_END")
        (filhos[st] if st else sem_andar).append(a)
        elementos.append(a)
        novos.append(a)
    if novos:
        f.createIfcRelAssociatesMaterial(guid("mat-cabos:" + str(len(novos))), dono, None, None, novos, aco)


def exportar_edificio(edificio, caminho: str | Path, projeto=None, armaduras: bool = False,
                      avisos: list | None = None, pavimentos=None, elementos=None, barras_prontas=None) -> int:
    """O edifício inteiro (os sólidos recortados da `Cena3D`), com a origem compartilhada do projeto; `armaduras`:
    também as barras dos documentos de detalhamento (BIM.2b), com os avisos das peças que ficaram sem elas.
    BIM.7: `pavimentos` (ids das plantas) e/ou `elementos` (ids) limitam a exportação; os andares exportados são só
    os que têm peça, e as barras só as das peças exportadas. `barras_prontas`: as barras já posicionadas por quem
    chama (o viewer, 04/12/2026, que as monta uma vez para o 3D e para o IFC embutido)."""
    from estructo.bim.dxf_3d import nomes_dos_elementos
    from estructo.cena3d import Cena3D
    from estructo.modelo.pre_moldado import fck_final_da_peca
    cena = Cena3D()
    cena.carregar(edificio)
    plantas = {pav.id: pav for pav in edificio.pavimentos}

    objetos = {x.id: x for x in (*edificio.pilares, *(v for pav in edificio.pavimentos for v in pav.vigas),
                                *edificio.barras_metalicas, *(c for c in edificio.chapas_metalicas if c.perfil))}

    def fck(p) -> float:
        # fck do elemento: fundação, pilar ou viga/laje da planta (Edificio.fck_do_pavimento)
        if p.tipo in ("Sapata", "Bloco", "Estaca", "Tubulão", "VigaAlavanca", "Enchimento do cálice"):
            return float(getattr(edificio, "fck_fundacoes", 0.0) or 0.0)
        da_peca = fck_final_da_peca(edificio, objetos.get(p.elemento_id), p.tipo)        # PRE.4c
        if da_peca is not None:
            return da_peca
        pav = plantas.get(p.pavimento_id)
        try:
            return float(edificio.fck_do_pavimento(pav, pilares=p.tipo == "Pilar"))
        except Exception:     # planta sem fck próprio ou prisma fora de pavimento: o do edifício
            return float(getattr(edificio, "fck_pilares" if p.tipo == "Pilar" else "fck", 0.0) or 0.0)

    def perfil(p) -> str:                     # MET.20b
        o = objetos.get(p.elemento_id)
        lance = o.lance(p.pavimento_id) if p.tipo == "Pilar" and o is not None else o if p.tipo in ("Viga", "Barra metálica", "Chapa metálica") else None
        return p.tipo == "Barra metálica" and getattr(p, "perfil", "") or getattr(lance, "perfil", "")      # MET.9k: na terça, o do vão

    solidos = [p for p in cena.exibidos.values()
               if (pavimentos is None or p.pavimento_id in set(pavimentos))
               and (elementos is None or p.elemento_id in set(elementos))]
    filtrado = pavimentos is not None or elementos is not None
    andares = [pav for pav in edificio.pavimentos if pav.id in {p.pavimento_id for p in solidos}] if filtrado \
        else edificio.pavimentos
    barras = ()
    if armaduras:
        if barras_prontas is not None:
            barras, av = list(barras_prontas), []
        else:
            barras, av = barras_do_edificio(edificio, cena.exibidos.values(), nomes_dos_elementos(edificio))
        if filtrado:
            ids = {p.elemento_id for p in solidos}
            barras = [b for b in barras if b.elemento_id in ids and
                      (pavimentos is None or b.pavimento_id in set(pavimentos))]
        if avisos is not None:
            avisos.extend(av)
    cabos = cabos_do_edificio(edificio, projeto, pavimentos, elementos) if armaduras else None
    nome_obra = getattr(getattr(projeto, "obra", None), "nome", "") or getattr(projeto, "nome", "") or "Estructo"
    return exportar_ifc(solidos, caminho, nome_projeto=nome_obra, edificio_id=edificio.id,
                        nome_edificio=edificio.nome, pavimentos=andares,
                        nomes=nomes_dos_elementos(edificio), georreferencia=Georreferencia.do_projeto(projeto),
                        fck=fck, perfil=perfil, caa=str(getattr(edificio, "caa_projeto", "") or getattr(edificio, "caa", "")),
                        barras=barras, cabos=cabos, volumetria=objetos_por_id(edificio),
                        conjuntos=conjuntos_do_edificio(edificio, getattr(projeto, "criterios", ()) or ()))


def cabos_do_edificio(edificio, projeto=None, pavimentos=None, elementos=None):
    """LP.8: os cabos das lajes protendidas de todos os pavimentos (todas as ocorrências), sem o concreto, com a ponta
    de 90 cm (critério protensao_ponta_protensao), μ e a acomodação (lajes_prot_mu e lajes_prot_acomodacao) para o
    IFC; `pavimentos`/`elementos` limitam como as barras (o cabo vai com a laje sob o meio dele). None sem cabos."""
    from estructo import criterios as cr
    from estructo.lajes import cabos_3d as c3
    crit = getattr(projeto, "criterios", ()) or ()

    def valor(chave, padrao):
        try:
            return float(cr.valor_efetivo(chave, crit, getattr(edificio, "norma", ""),
                                          edificio=getattr(edificio, "id", None)).valor)
        except Exception:                             # noqa: BLE001 — sem critério: o padrão
            return padrao
    total = c3.Cabos3D()
    for pav in edificio.pavimentos:
        if not getattr(pav, "cabos_laje", None) or (pavimentos is not None and pav.id not in set(pavimentos)):
            continue
        r = c3.cabos_3d(edificio, pav, ocorrencia=None, ponta=valor("protensao_ponta_protensao", c3.PONTA_ATIVA),
                        concreto=False)
        if elementos is not None:
            ids = set(elementos)
            r.cordoalhas = [c for c in r.cordoalhas if c.laje_id in ids]
            r.ancoragens = [a for a in r.ancoragens if a.laje_id in ids]
            vivas = {c.id for c in r.cordoalhas}
            r.pontas = [(i, pts) for i, pts in r.pontas if i.rsplit(":", 1)[0] in vivas]
        total.cordoalhas += r.cordoalhas
        total.pontas += r.pontas
        total.ancoragens += r.ancoragens
        total.avisos += r.avisos
    if not total.cordoalhas:
        return None
    total.mu = valor("lajes_prot_mu", 0.08)
    total.acomodacao = valor("lajes_prot_acomodacao", 10.0) / 1000.0       # mm → m
    return total


# ------------------------------------------------------------------ BIM.2b: barras de cada documento no edifício
def _caixa_hospedeiros(hospedeiros) -> tuple | None:
    """Caixa (mín, máx) em coordenadas locais dos sólidos hospedeiros da colocação (`colisao.hospedeiro.Prisma`:
    contorno (u, v) nos eixos u e v a partir de `origem`, extrudado `comprimento` ao longo de w = u × v)."""
    import numpy as np
    from estructo.colisao.hospedeiro import prismas
    pts = []
    for h in prismas(hospedeiros):
        o, u, v = (np.asarray(getattr(h, k), float) for k in ("origem", "eixo_u", "eixo_v"))
        w = np.cross(u, v)
        for a, b in h.contorno:
            base = o + a * u + b * v
            pts += [base, base + h.comprimento * w]
    if not pts:
        return None
    m = np.asarray(pts)
    return m.min(axis=0), m.max(axis=0)


def transformacao_por_caixas(local, mundo, tolerancia: float = 0.02, folga_comprimento: float = 0.0,
                             sentido: tuple | None = None) -> tuple | None:
    """(ângulo, origem) que leva a caixa `local` à `mundo` (mín, máx): o giro de 0°/90°/180°/270° em z cujas larguras em
    planta batem (± `tolerancia` m) e a translação que encosta os mínimos. Hipótese conservadora D-930: sem giro
    arbitrário; se nada bate, None (a peça sai sem barras e vai para o aviso). `sentido` (W.8b, viga): o vetor em planta
    do começo ao fim do lançamento; a caixa não distingue 0° de 180°, e o x do detalhe anda nesse sentido."""
    import numpy as np
    (lmin, lmax), (wmin, wmax) = (tuple(np.asarray(x, float) for x in c) for c in (local, mundo))
    if abs((lmax[2] - lmin[2]) - (wmax[2] - wmin[2])) > tolerancia:
        return None
    cantos = [(x, y) for x in (lmin[0], lmax[0]) for y in (lmin[1], lmax[1])]
    for k in range(4):
        ang = k * math.pi / 2
        c, s = round(math.cos(ang)), round(math.sin(ang))
        if sentido is not None and c * sentido[0] + s * sentido[1] <= 0:
            continue
        gir = [(c * x - s * y, s * x + c * y) for x, y in cantos]
        gx0, gy0 = min(p[0] for p in gir), min(p[1] for p in gir)
        gx1, gy1 = max(p[0] for p in gir), max(p[1] for p in gir)
        dx, dy = (gx1 - gx0) - (wmax[0] - wmin[0]), (gy1 - gy0) - (wmax[1] - wmin[1])
        if abs(dx) <= tolerancia and abs(dy) <= tolerancia:
            return ang, (wmin[0] - gx0, wmin[1] - gy0, wmin[2] - lmin[2])
        # BIM.2c (vigas, D-930): o detalhe vai de face externa a face externa dos apoios e o sólido do 3D para na face
        # interna (recortado nos pilares). Seção igual (± tolerância) e comprimento maior no detalhe até
        # `folga_comprimento`: centros alinhados ao longo do eixo (hipótese de apoios extremos iguais nas duas pontas)
        if folga_comprimento > 0:
            for longo, curto in ((dx, dy), (dy, dx)):
                if abs(curto) <= tolerancia and -tolerancia <= longo <= folga_comprimento:
                    cx, cy = (wmin[0] + wmax[0]) / 2 - (gx0 + gx1) / 2, (wmin[1] + wmax[1]) / 2 - (gy0 + gy1) / 2
                    return ang, (cx, cy, wmin[2] - lmin[2])
    return None


def barras_do_edificio(edificio, prismas, nomes: dict[str, str], donos: list | None = None) -> tuple[list[BarraIFC], list[str]]:
    """As barras dos documentos de detalhamento do edifício (`Edificio.documentos`), cada documento ligado ao elemento
    de mesmo nome (P1, V3, S2…) e posicionado pela caixa dos hospedeiros contra a dos sólidos do elemento na vista 3D.
    Devolve (barras, avisos). `donos` (TK.4c): recebe, por documento, (id dele, índice da primeira barra)."""
    import numpy as np

    from estructo.colisao import colocacao as co
    por_nome: dict[str, str] = {}

    def do_elemento(b, eid, pav, cabos):
        return replace(b, elemento_id=eid, chave=f"{pav}:{b.chave}", cabo=cabos.get(b.chave))
    for eid, n in nomes.items():
        por_nome.setdefault(n.strip().upper(), eid)
    solidos: dict[str, list] = {}
    for p in prismas:
        solidos.setdefault(p.elemento_id, []).append(p)
    barras, avisos, feitos = [], [], set()
    for doc in getattr(edificio, "documentos", ()) or ():
        if donos is not None:
            donos.append((doc.id, len(barras)))
        nome = str(getattr(doc, "nome", "") or "")
        if (getattr(doc, "aplicacao", None) or {}).get("tipo") == "estaca":
            b_est, av_est = _barras_das_estacas(doc, prismas)
            barras += b_est
            avisos += av_est
            continue
        if (getattr(doc, "aplicacao", None) or {}).get("tipo") == "consolo":           # vão com a armadura do pilar (PRE.13f)
            avisos += _consolos_de_pilar_moldado(doc, edificio)
            continue
        if (getattr(doc, "aplicacao", None) or {}).get("tipo") == "laje":
            b_laj, av_laj = _barras_das_lajes(doc, solidos)
            barras += b_laj
            avisos += av_laj
            continue
        # BIM.8: o detalhe que sabe onde fica no modelo (gravado ao gerar, ou o sistema local do elemento hoje) não
        # precisa do encaixe pela caixa
        if _pela_posicao(doc, edificio, solidos, barras, avisos, feitos):
            continue
        # G14V.8 (05/12/2026): a viga leva o id dela no documento; pelo nome só a 1ª «V1» do edifício recebia barras (o
        # nome se repete de um pavimento para o outro)
        eid = (getattr(doc, "aplicacao", None) or {}).get("viga_id")
        if eid not in solidos:
            eid = por_nome.get(nome.strip().upper()) or next(
                (por_nome[t] for t in nome.upper().replace("-", " ").split() if t in por_nome), None)
        if eid is None or eid in feitos or eid not in solidos:
            continue
        try:
            c = co.do_documento(doc)
        except Exception as erro:              # documento sem os dados da armação: segue sem as barras dele
            avisos.append(f"{nome}: sem armadura 3D ({erro})")
            continue
        if not c.barras:
            continue
        cabos = _dados_das_cordoalhas(doc)
        # o hospedeiro do próprio elemento (a alavanca leva também as sapatas: «VA1», «VA1-P1», «S2»…)
        proprios = [h for h in c.hospedeiros if str(h.id).strip().upper() == nome.strip().upper()] \
            if (getattr(doc, "aplicacao", None) or {}).get("tipo") == "alavanca" else []
        local = _caixa_hospedeiros(proprios or c.hospedeiros)
        tipo_doc = (getattr(doc, "aplicacao", None) or {}).get("tipo")
        # escada (29/11/2026): o detalhe passou a levar o apoio de cima na viga (4,43 a 4,61 além do lance de 4,20) e
        # o de baixo (0,40 antes do pé), até 1,0 m além do lance; a posição exata vem com a posição gravada (BIM.8)
        folga = {"viga": 0.8, "escada": 1.0}.get(tipo_doc, 0.0)
        tol = 0.02
        if tipo_doc == "escada" and local is not None:
            # BIM.2e (D-930): o detalhe da escada leva o apoio abaixo do piso (z < 0) e as ancoragens nas vigas das
            # pontas; encaixa pelo piso (z = 0 local no fundo do lance) e pelo centro em planta, com a altura do
            # lance acima do piso igual à do 3D ± 10 cm (lances de altura diferente ficam sem barras, com aviso)
            local = (np.array([*local[0][:2], 0.0]), local[1])
            tol = 0.10
        # BIM.2e: uma colocação por ocorrência (planta repetida em vários pavimentos: as barras em cada uma); o bloco
        # no 3D leva as estacas com o mesmo elemento, então a caixa é só a do próprio elemento
        grupos: dict = {}
        for p in solidos[eid]:
            if p.tipo not in ("Estaca", "Capa", "Enchimento do cálice"):
                grupos.setdefault((p.pavimento_id, p.ocorrencia), []).append(p)
        colocadas = 0
        for (pav, _oc), ps in sorted(grupos.items(), key=lambda kv: min(q.z0 for q in kv[1])):
            pts = np.array([(x, y, z) for p in ps for x, y in p.contorno for z in (p.z0, getattr(p, "topo", p.z1))], float)      # sem o colarinho
            caixa = (pts.min(axis=0), pts.max(axis=0))
            if tipo_doc == "escada" and local is not None:
                pe = _pe_da_escada(edificio, pav, _oc, eid, float(local[1][2] - local[0][2]))
                if pe is None:
                    continue
                # BIM.2f (D-930): a altura vem do modelo, não da caixa do 3D (o fundo liso desce abaixo do pé e o
                # último degrau fica um espelho abaixo da chegada, então a caixa muda de lance para lance)
                caixa = (np.array([caixa[0][0], caixa[0][1], pe]),
                         np.array([caixa[1][0], caixa[1][1], pe + float(local[1][2] - local[0][2])]))
            eixo = _eixo_da_viga(edificio, pav, eid) if tipo_doc == "viga" else None
            sentido = (eixo[-1][0] - eixo[0][0], eixo[-1][1] - eixo[0][1]) if eixo is not None and len(eixo) >= 2 else None
            if sentido is not None and math.hypot(*sentido) < 1e-6:      # anel fechado em planta: sem sentido
                sentido = None
            t = transformacao_por_caixas(local, caixa, tolerancia=tol, folga_comprimento=folga,
                                         sentido=sentido) if local else None
            if t is None and proprios and len(c.hospedeiros) > 1:
                t = _por_ancora(c.hospedeiros, proprios[0], caixa, solidos, por_nome)
            if t is None and tipo_doc == "viga" and local is not None:
                # G14V.8: também a viga reta cujo detalhe passa do sólido mais que a folga (pilares largos nas pontas)
                if eixo is not None and len(eixo) >= 2:
                    dobradas = _barras_no_eixo(c.barras, local, eixo, float(caixa[0][2]), pav)
                    if dobradas:
                        barras += [do_elemento(b, eid, f"{pav}:{_oc}", cabos)
                                   for b in dobradas]
                        colocadas += 1
                        continue
            if t is None:
                continue
            barras += [do_elemento(b, eid, f"{pav}:{_oc}", cabos)
                       for b in barras_da_colocacao(c.barras, pav, t[1], t[0])]
            colocadas += 1
        if not colocadas:
            avisos.append(f"{nome}: não foi possível posicionar as barras (caixa do detalhe ≠ sólido do 3D)")
            continue
        if colocadas < len(grupos):
            avisos.append(f"{nome}: barras em {colocadas} de {len(grupos)} ocorrências (as outras têm geometria "
                          "diferente da do detalhe)")
        feitos.add(eid)
    return barras, avisos


def _dados_das_cordoalhas(doc) -> dict[str, dict]:
    """W.8b: por barra da colocação («cordoalha3», a ordem do `modelo_3d` do documento), o tipo de cada ponta («A»
    ativa, «P» passiva, «» sem placa), se a placa é deitada, e P0 (kN), μ e o encunhamento (mm) do cálculo; estes três
    faltam no detalhe gerado antes de 23/12/2026 (o IFC sai sem eles)."""
    prot = (getattr(doc, "aplicacao", None) or {}).get("protensao") or {}
    m = prot.get("modelo_3d") or {}
    deitada = {"ini": False, "fim": False}
    for a in m.get("ancoragens", ()):
        deitada["ini" if a["s"] > 0 else "fim"] = bool(a.get("deitada"))
    return {f"cordoalha{k}": {"numero": k, "tipos": (c.get("tipo_ini") or "", c.get("tipo_fim") or ""),
                              "deitadas": (deitada["ini"], deitada["fim"]), **(prot.get("cordoalha") or {})}
            for k, c in enumerate(m.get("cordoalhas", ()), start=1)}


TRECHO_MINIMO_CABO = 0.05     # m: trecho menor que uns raios da capa (7,5 mm) faz o IfcSweptDiskSolid falhar no OpenCascade


def _sem_trechos_curtos(pts: list) -> list:
    """O eixo sem os pontos internos a menos de `TRECHO_MINIMO_CABO` do anterior ou do fim; as pontas ficam."""
    saida = [pts[0]]
    for q in pts[1:-1]:
        if math.dist(q, saida[-1]) >= TRECHO_MINIMO_CABO and math.dist(q, pts[-1]) >= TRECHO_MINIMO_CABO:
            saida.append(q)
    return saida + [pts[-1]]


def cabos_das_vigas(barras, nomes: dict[str, str]):
    """W.8b: as cordoalhas das vigas protendidas, já no lugar, como `lajes.cabos_3d.Cabos3D` (o mesmo caminho dos cabos
    das lajes no IFC). A placa fica na face da viga: na ativa a cordoalha termina nela; na passiva, na cunha,
    `CUNHA_PASSIVA` para dentro (`protensao_3d.cordoalhas`), com o trecho da ponta horizontal. A direção é a do cabo."""
    from estructo.lajes import cabos_3d as c3
    saida = c3.Cabos3D()
    for b in barras:
        dados = b.cabo or {}
        pts = [tuple(map(float, q)) for q in b.pontos]
        if len(pts) < 2:
            continue
        nome, k = nomes.get(b.elemento_id) or b.elemento_id, int(dados.get("numero", 0))
        cid = f"{b.elemento_id}:{b.chave}"
        enc = dados.get("encunhamento")
        saida.cordoalhas.append(c3.Cordoalha3D(
            cid, b.elemento_id, nome, 1, k, tuple(_sem_trechos_curtos(pts)), float(b.bitola), float(dados.get("p0") or 0.0), b.pavimento_id, 1,
            b.elemento_id, "Cabo de protensão de viga", dados.get("mu"), None if enc is None else float(enc) / 1000.0))
        for i, (ponta, a, viz) in enumerate((("inicio", pts[0], pts[1]), ("fim", pts[-1], pts[-2]))):
            tipo = dados.get("tipos", ("", ""))[i]
            d = math.dist(a[:2], viz[:2])
            if tipo not in ("A", "P") or d <= 1e-9:
                continue
            ux, uy = (viz[0] - a[0]) / d, (viz[1] - a[1]) / d
            recuo = c3.CUNHA_PASSIVA if tipo == "P" else 0.0
            saida.ancoragens.append(c3.Ancoragem3D(
                f"{cid}:{ponta}", b.elemento_id, k, ponta, tipo, (a[0] - ux * recuo, a[1] - uy * recuo, a[2]), (ux, uy),
                b.pavimento_id, 1, b.elemento_id, bool(dados.get("deitadas", (False, False))[i])))
    return saida


POR_PECA = ("painel_pi", "viga_capa")            # PRE.13m e PRE.13n: as posições levam o nome do desenho, que divide o elemento com outro


def _consolos_de_pilar_moldado(doc, edificio) -> list[str]:
    """PRE.13q (D-3707): o detalhe do pilar moldado no local não leva os ferros do consolo, que ficam fora do modelo."""
    from estructo.modelo.pre_moldado import fck_final_da_peca
    moldados = {p.id: p.nome for p in edificio.pilares if fck_final_da_peca(edificio, p, "Pilar") is None}
    pav = next((p for p in edificio.pavimentos if p.id == doc.pavimento_id), None)
    fora = [c for c in (pav.consolos if pav is not None else ()) if c.nome in (doc.aplicacao.get("consolos") or ()) and c.hospedeiro_id in moldados]
    if not fora:
        return []
    pilares = ", ".join(dict.fromkeys(moldados[c.hospedeiro_id] for c in fora))
    return [f"{pav.nome} {'='.join(c.nome for c in fora)}: armadura do consolo fora do modelo ({pilares}: moldado no local; ela está só no detalhe)"]


def _pela_posicao(doc, edificio, solidos: dict, barras: list, avisos: list, feitos: set) -> bool:
    """BIM.8: as barras do documento pela posição dele no modelo (`posicao_detalhe`), em cada ocorrência de cada
    elemento do detalhe. A gravada no documento vale; se o elemento saiu do lugar depois do detalhe, aviso (as barras
    ficam onde o detalhe as pôs: refazer o detalhe). Sem posição (tipo sem sistema local): False, segue pela caixa."""
    from estructo.bim import posicao_detalhe as pd
    from estructo.colisao import colocacao as co
    atual = pd.posicao_analitica(edificio, doc)
    gravada = getattr(doc, "posicao_modelo", None) or atual
    nome = str(getattr(doc, "nome", "") or "")
    tipo = (getattr(doc, "aplicacao", None) or {}).get("tipo")
    if not gravada.get("elementos"):
        if tipo in POR_PECA and str(doc.tipo).startswith("armadura"):         # a caixa da laje ou da viga não diz onde a peça fica
            avisos.append(f"{nome}: sem lugar no modelo para a armadura (refaça o detalhe; a viga inclinada ou que dobra em planta fica de fora)")
            return True
        return False
    if atual and pd.mudou(gravada, atual):
        avisos.append(f"{nome}: o elemento mudou de lugar depois do detalhe (refaça o detalhe)")
    try:
        c = co.do_documento(doc)
    except Exception as erro:              # documento sem os dados da armação: segue sem as barras dele
        avisos.append(f"{nome}: sem armadura 3D ({erro})")
        return True
    if not c.barras:
        return True
    altura = None
    if tipo == "escada":
        local = _caixa_hospedeiros(c.hospedeiros)
        altura = float(local[1][2]) if local is not None else None
        lado = _direita_da_subida(doc)
        if lado:                               # K.9d7: as barras com y = 0 no eixo da subida; a posição é a do lado direito dela
            c = replace(c, barras=[replace(b, pontos=tuple((x, y + lado, z) for x, y, z in b.pontos)) for b in c.barras])
    for p in gravada["elementos"]:
        eid = p["id"]
        if p.get("chave", eid) in feitos or eid not in solidos:
            continue
        if p.get("chave"):                     # PRE.13e: cada peça da viga pré-moldada ou painel π, em cada repetição
            for b in barras_da_colocacao([*c.barras, *c.cantoneiras], p["pavimento"], (p["x"], p["y"], p["z"]), p["angulo"]):
                # a N1 da LP1 não é a da LP2, na mesma laje, nem a da capa a da peça; os fios de uma tela são uma posição só
                posicao = f"{b.elemento_id} {b.posicao.partition('#')[0]}" if tipo in POR_PECA else b.posicao
                barras.append(replace(b, elemento_id=eid, chave=f"{p['chave']}:{b.chave}", posicao=posicao))
            feitos |= {p["chave"], eid}
            continue
        if p.get("cota") == "edificio":
            # BIM.8b (pilar): o detalhe já está na cota do edifício e cobre todos os lances; vai uma vez, e cada
            # barra vai para o andar do lance onde fica o seu pé (o sólido do 3D cujo z0 ≤ z do pé < z1)
            if p.get("excentrico"):
                avisos.append(f"{nome}: lances de {eid[:8]} com eixos diferentes no modelo; barras pelo eixo do lance "
                              "de baixo (o detalhe centra os lances, D-388)")
            lances = sorted((q for q in solidos[eid] if q.tipo != "Estaca"), key=lambda q: q.z0)
            dele, consolos = c, set()
            por_pilar = ((getattr(doc, "aplicacao", None) or {}).get("modelo_3d") or {}).get("consolos")
            if por_pilar:                      # PRE.13f: os consolos mudam de um pilar para outro do mesmo desenho
                dele, consolos = co.do_documento(doc, pilar=eid), {x["nome"] for x in por_pilar.get(eid, ())}
            for b in barras_da_colocacao([*dele.barras, *dele.bainhas], "", (p["x"], p["y"], p["z"]), p["angulo"]):
                pe = min(q[2] for q in b.pontos)
                dono = next((q for q in lances if q.z0 - 1e-6 <= pe < q.z1 - 1e-6), None) or \
                    min(lances, key=lambda q: min(abs(pe - q.z0), abs(pe - q.z1)))
                do_consolo = b.elemento_id.partition(" (")[0]                       # «C1 (2)», na segunda planta igual
                posicao = f"{do_consolo} {b.posicao}" if do_consolo in consolos else b.posicao      # a N1 do consolo não é a do pilar
                barras.append(replace(b, elemento_id=eid, pavimento_id=dono.pavimento_id, chave=f"{eid}:{b.chave}", posicao=posicao))
            feitos.add(eid)
            continue
        ocorrencias = sorted({(q.pavimento_id, q.ocorrencia) for q in solidos[eid] if q.tipo != "Estaca"},
                             key=lambda k: min(q.z0 for q in solidos[eid] if (q.pavimento_id, q.ocorrencia) == k))
        colocadas = 0
        for pav, oc in ocorrencias:
            inst = next((i for i in edificio.instancias_de(pav) if i.indice == oc), None)
            if inst is None:
                continue
            if tipo == "escada" and (altura is None or _pe_da_escada(edificio, pav, oc, eid, altura) is None):
                continue                   # lance de outra altura: o detalhe não serve (não inventar)
            if tipo == "escada_especial" and not _forma_do_detalhe(edificio, pav, oc, eid, doc):
                continue
            origem = (p["x"], p["y"], float(inst.cota) + p["z"])
            for b in barras_da_colocacao(c.barras, pav, origem, p["angulo"]):
                barras.append(replace(b, elemento_id=eid, chave=f"{pav}#{oc}:{b.chave}"))
            colocadas += 1
        if not colocadas:
            avisos.append(f"{nome}: nenhuma ocorrência de {eid[:8]} com a geometria do detalhe")
        elif colocadas < len(ocorrencias):
            avisos.append(f"{nome}: barras em {colocadas} de {len(ocorrencias)} ocorrências (as outras têm geometria "
                          "diferente da do detalhe)")
        feitos.add(eid)
    return True


def _direita_da_subida(doc) -> float:
    """m do eixo da subida ao lado direito, nas escadas com viga (espinha de peixe e balanço): o 3D delas tem y = 0 no eixo, e o das outras,
    no lado direito (`posicao_detalhe`)."""
    from estructo.aplicacoes import escada_aplicacao as ea
    from estructo.modelo import escadas as esc
    escada = ea.dados(doc).escada
    return float(escada.largura) / 2 if esc.faixa_da_viga(escada) else 0.0


def _forma_do_detalhe(edificio, pavimento_id: str, ocorrencia: int, escada_id: str, doc) -> bool:
    """K.9d6: a escada em L, em U ou helicoidal tem, nessa ocorrência, a forma do detalhe `doc`?"""
    from estructo.aplicacoes import escada_especial_modelo as em
    from estructo.modelo import pavimento_tipo as pt
    if doc.aplicacao.get("conjunto"):                      # VI.10e8: lances e patamar; as repetições do pavimento são iguais
        from estructo.aplicacoes import escada_com_patamar as ecp
        c = ecp.da_escada(edificio, escada_id)
        return c is not None and ecp.mesma_geometria(doc.aplicacao["dados"], c)
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    escada = next((e for e in getattr(pav, "escadas", ()) or () if e.id == escada_id), None)
    return escada is not None and em.mesma_geometria(doc.aplicacao["dados"], pt.ler(escada, pavimento_id, ocorrencia))


def _pe_da_escada(edificio, pavimento_id: str, ocorrencia: int, escada_id: str, altura_detalhe: float,
                  tolerancia: float = 0.10) -> float | None:
    """BIM.2f (D-930): a cota do pé do lance na ocorrência (a mesma de `geometria.solidos.solidos_da_escada`: cota da
    ocorrência − desnível + deslocamento do concreto), ou None quando o desnível do lance nessa ocorrência difere do
    detalhe (± `tolerancia`): o detalhe de um lance não serve a outro de altura diferente (não inventar)."""
    from estructo.modelo import escadas as esc
    from estructo.modelo import pavimento_tipo as pt
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    escada = next((e for e in getattr(pav, "escadas", ()) or () if e.id == escada_id), None) if pav else None
    inst = next((i for i in edificio.instancias_de(pavimento_id) if i.indice == ocorrencia), None)
    if escada is None or inst is None:
        return None
    r = pt.ler(escada, pavimento_id, inst.indice)
    try:
        desnivel = float(r.desnivel_inicio) - float(r.desnivel_fim or 0.0)
        if abs(desnivel - altura_detalhe) > tolerancia:
            return None
        return float(inst.cota) - float(r.desnivel_inicio) + esc.deslocamento_do_concreto(r)
    except (TypeError, ValueError):
        return None


def _barras_das_lajes(doc, solidos: dict) -> tuple[list[BarraIFC], list[str]]:
    """G14V.8 (05/12/2026): as barras da planta de armação de lajes (`aplicacoes.laje_desenho`, positiva ou negativa;
    as mesmas do 3D do editor, `colocacao.barras_laje`) no edifício. A planta já está em x e y do modelo, com o topo
    das lajes em z = 0 (D-552); cada barra vai para a laje dela (`Barra3D.elemento` = nome da laje no `lajes_3d` do
    documento) e sobe, em cada ocorrência do pavimento, até o topo do sólido dessa laje no 3D (o maior z1 dos sólidos
    «Laje» dela na ocorrência: na nervurada, o topo da capa). Laje sem sólido no 3D: as barras dela ficam de fora,
    com aviso. O detalhe sem planta de armação (mesa da nervurada, tabela) não tem barras próprias: sem aviso."""
    from estructo.colisao import colocacao as co
    nome = str(getattr(doc, "nome", "") or "")
    app = getattr(doc, "aplicacao", None) or {}
    if not app.get("lajes_3d"):
        return [], []
    try:
        c = co.do_documento(doc)
    except ValueError:                  # detalhe sem planta de armação: os ferros estão na positiva/negativa
        return [], []
    except Exception as erro:           # documento sem os dados da armação: segue sem as barras dele
        return [], [f"{nome}: sem armadura 3D ({erro})"]
    ids = {str(l.get("nome", "")).strip().upper(): l.get("id") for l in app["lajes_3d"]}
    # a positiva e a negativa numeram as posições cada uma a partir de N1: a face vai junto, para não somar N1 com N1
    face = "negativa" if app.get("face") == "superior" else "positiva"
    por_laje: dict[str, list] = {}
    for b in c.barras:
        por_laje.setdefault(str(b.elemento or "").strip().upper(), []).append(b)
    saida, avisos = [], []
    for laje_nome, bs in sorted(por_laje.items()):
        eid = ids.get(laje_nome)
        topos: dict = {}
        for p in solidos.get(eid, ()) if eid else ():
            if p.tipo == "Laje" and (not doc.pavimento_id or p.pavimento_id == doc.pavimento_id):
                k = (p.pavimento_id, p.ocorrencia)
                topos[k] = max(topos.get(k, float("-inf")), float(p.z1))
        if not topos:
            avisos.append(f"{nome}: {laje_nome} sem sólido no 3D, barras de fora")
            continue
        for (pav, oc), topo in sorted(topos.items(), key=lambda kv: kv[1]):
            for b in barras_da_colocacao(bs, pav, (0.0, 0.0, topo)):
                saida.append(replace(b, elemento_id=eid, pavimento_id=pav, posicao=f"{b.posicao} {face}", chave=f"{pav}#{oc}:{nome}:{laje_nome}:{b.chave}"))
    return saida, avisos


def _barras_das_estacas(doc, prismas) -> tuple[list[BarraIFC], list[str]]:
    """BIM.2d: o detalhe de estacas é por TIPO (FundaCalc: «Estacas Ø40»), com o topo da estaca em z = 0 local e o
    eixo em (0, 0). Instanciado em cada estaca do 3D de mesmo diâmetro (± 1 cm): eixo no centro da estaca em planta
    e o topo na face de baixo do bloco (z1 do sólido da estaca, recortado na face do bloco)."""
    import numpy as np

    from estructo.colisao import colocacao as co
    try:
        c = co.do_documento(doc)
    except Exception as erro:
        return [], [f"{doc.nome}: sem armadura 3D ({erro})"]
    est = next((h for h in c.hospedeiros if h.id == "estaca"), None)
    if est is None or not c.barras:
        return [], []
    a = np.asarray(est.contorno, float)
    diametro = float((a.max(axis=0) - a.min(axis=0)).max())
    cx_l, cy_l = (a.max(axis=0) + a.min(axis=0)) / 2
    saida = []
    for p in sorted((q for q in prismas if q.tipo == "Estaca"), key=_ordem_prisma):
        b = np.asarray(p.contorno, float)
        if abs(float((b.max(axis=0) - b.min(axis=0)).max()) - diametro) > 0.01:
            continue
        cx, cy = (b.max(axis=0) + b.min(axis=0)) / 2
        rotulo = p.id.rsplit(":", 1)[-1]
        for r in barras_da_colocacao(c.barras, p.pavimento_id, (cx - cx_l, cy - cy_l, float(p.z1))):
            saida.append(replace(r, elemento_id=p.elemento_id, posicao=f"{rotulo} {r.posicao}", chave=f"{p.id}:{r.chave}"))
    return saida, []


def _por_ancora(hospedeiros, proprio, caixa_mundo, solidos, por_nome, tolerancia: float = 0.05) -> tuple | None:
    """BIM.2e (viga de alavanca, D-930): o detalhe leva a viga e as sapatas («S2») com nome de elemento do modelo. A
    seção da viga (largura e altura) tem de bater; o giro (0/90/180/270°) e a translação saem de encaixar o centro em
    planta da sapata do detalhe no da sapata do 3D, com o fundo da viga no fundo do sólido. Conferência: a viga do
    detalhe, levada ao mundo, cobre o sólido da viga do 3D (± `tolerancia`); senão None."""
    import numpy as np
    lmin, lmax = (np.asarray(v, float) for v in _caixa_hospedeiros([proprio]))
    wmin, wmax = (np.asarray(v, float) for v in caixa_mundo)
    for h in hospedeiros:
        eid = por_nome.get(str(h.id).strip().upper())
        if h is proprio or eid is None or eid not in solidos:
            continue
        hmin, hmax = (np.asarray(v, float) for v in _caixa_hospedeiros([h]))
        q = np.array([(x, y) for p in solidos[eid] for x, y in p.contorno], float)
        alvo = (q.min(axis=0) + q.max(axis=0)) / 2
        centro = (hmin[:2] + hmax[:2]) / 2
        for k in range(4):
            ang = k * math.pi / 2
            c, s = round(math.cos(ang)), round(math.sin(ang))
            gx, gy = c * centro[0] - s * centro[1], s * centro[0] + c * centro[1]
            o = (alvo[0] - gx, alvo[1] - gy, wmin[2] - lmin[2])
            cantos = [(o[0] + c * x - s * y, o[1] + s * x + c * y) for x in (lmin[0], lmax[0]) for y in (lmin[1], lmax[1])]
            a = np.array(cantos)
            if ((a.min(axis=0) <= wmin[:2] + tolerancia).all() and (a.max(axis=0) >= wmax[:2] - tolerancia).all()
                    and abs((a.max(axis=0) - a.min(axis=0)).min() - (wmax[:2] - wmin[:2]).min()) <= tolerancia):
                return ang, o
    return None


def _eixo_da_viga(edificio, pavimento_id, elemento_id):
    """Os pontos do eixo da viga no modelo (Viga.pontos), para a viga de vários trechos em planta."""
    for pav in getattr(edificio, "pavimentos", ()) or ():
        if pav.id != pavimento_id:
            continue
        for v in getattr(pav, "vigas", ()) or ():
            if v.id == elemento_id:
                return [tuple(map(float, q)) for q in v.pontos]
    return None


def _barras_no_eixo(barras3d, local, eixo, z_base: float, pavimento_id: str, folga: float = 0.8) -> list[BarraIFC]:
    """BIM.2e (D-930): viga de vários trechos em planta (ex.: V8 em U). O detalhe é a viga DESENVOLVIDA (x ao longo do
    eixo, y na largura, z na altura). Cada ponto vai ao eixo do modelo pelo comprimento ao longo dele: s = x − Ld/2 +
    Le/2 (centros alinhados, apoios iguais nas pontas; Ld e Le os comprimentos do detalhe e do eixo, Ld − Le ≤ folga),
    afastado da linha do eixo pela distância ao meio da largura (normal à esquerda; nos vértices, a bissetriz com o
    fator 1/cos(α/2) da quina em esquadria). Os trechos das barras que passam por um vértice ganham o ponto da quina."""
    import numpy as np
    lmin, lmax = (np.asarray(v, float) for v in local)
    ld = lmax[0] - lmin[0]
    e = np.asarray(eixo, float)
    seg = np.diff(e, axis=0)
    comp = np.linalg.norm(seg, axis=1)
    if (comp <= 1e-9).any():
        return []
    acum = np.concatenate([[0.0], np.cumsum(comp)])
    le = float(acum[-1])
    if not (-0.02 <= ld - le <= folga):
        return []
    dirs = seg / comp[:, None]
    normais = np.stack([-dirs[:, 1], dirs[:, 0]], axis=1)
    meio = (lmin[1] + lmax[1]) / 2

    def para_mundo(x, y, z):
        sv = x - lmin[0] - ld / 2 + le / 2
        t = y - meio
        i = int(np.clip(np.searchsorted(acum, sv, side="right") - 1, 0, len(seg) - 1))
        for k in range(1, len(acum) - 1):            # na quina (± 0,1 mm): esquadria pela bissetriz
            if abs(sv - acum[k]) <= 1e-4:
                bis = normais[k - 1] + normais[k]
                bis /= np.linalg.norm(bis)
                fator = 1.0 / max(float(np.dot(bis, normais[k])), 0.2)
                q = e[k] + t * fator * bis
                return (float(q[0]), float(q[1]), z_base + z - lmin[2])
        q = e[i] + dirs[i] * (sv - acum[i]) + t * normais[i]
        return (float(q[0]), float(q[1]), z_base + z - lmin[2])

    def x_da_quina(k):
        return acum[k] - le / 2 + ld / 2 + lmin[0]

    saida = []
    for b in barras3d:
        pts = [tuple(map(float, q)) for q in b.pontos]
        if getattr(b, "fechada", False) and pts and pts[0] != pts[-1]:
            pts.append(pts[0])
        novos = [pts[0]]
        for p0, p1 in zip(pts, pts[1:]):
            if abs(p1[0] - p0[0]) > 1e-9:
                quinas = []
                for k in range(1, len(acum) - 1):
                    u = (x_da_quina(k) - p0[0]) / (p1[0] - p0[0])
                    if 1e-9 < u < 1 - 1e-9:
                        quinas.append((u, (x_da_quina(k), p0[1] + u * (p1[1] - p0[1]), p0[2] + u * (p1[2] - p0[2]))))
                novos += [q for _u, q in sorted(quinas)]
            novos.append(p1)
        marca = getattr(b, "marca", None)
        saida.append(BarraIFC(b.elemento or "", pavimento_id, f"N{marca}" if marca is not None else b.id,
                              float(b.bitola), tuple(para_mundo(*q) for q in novos), b.id,
                              getattr(b, "aco", "50A") or "50A", bool(getattr(b, "fechada", False)),
                              getattr(b, "uso", "longitudinal") or "longitudinal", getattr(b, "pino", None)))
    return saida
