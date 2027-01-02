"""IFC.1: as peças de um IFC de estrutura, com o papel de cada uma no edifício, antes de virarem elementos do Estructo. Sem Qt.

Vale para qualquer programa de origem: o papel sai da classe do IFC e do material. Quando o arquivo traz os conjuntos de propriedades do
TQS (`Pset_TQS_…` na V22, `TQS_…` nas mais novas), eles dizem o que a classe não diz: o título, a planta, a capa, o consolo e as medidas
da laje com enchimento. As medidas ficam em metros.
"""
from __future__ import annotations

import os
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

import numpy as np

PILAR, VIGA, LAJE, PAREDE, FUNDACAO, ESTACA = "pilar", "viga", "laje", "parede", "fundação", "estaca"
CONSOLO, CAPA_LAJE, CAPA_VIGA, CALICE, FORA = "consolo", "capa da laje", "capa da viga", "cálice", "fora"
ESCADA, PATAMAR, RAMPA, CONTENCAO = "escada", "patamar", "rampa", "contenção"           # IFC.2
CONCRETO, ACO, MADEIRA, ALVENARIA, OUTRO = "concreto", "aço", "madeira", "alvenaria", "outro"

_MATERIAIS = (
    (CONCRETO, re.compile(r"(CONCRET|BETON|HORMIG|\bFCK)")),                 # antes do aço: «concreto armado, aço CA-50»
    (ACO, re.compile(r"(\bACO\b|STEEL|METAL|\bASTM\b|\bA\W?(36|500|501|570|572|588|709|913|992|1011)\b|\bS\W?(235|275|355|460)|\bUSI\b|\bCOS\b|\bMR\W?250|\bAR\W?350)")),
    (CONCRETO, re.compile(r"(\bC\W?\d{2}(/\d{2,3})?\b)")),
    (MADEIRA, re.compile(r"(MADEIRA|WOOD|TIMBER|\bGLULAM|\bGL\d{2})")),
    (ALVENARIA, re.compile(r"(ALVENARIA|TIJOLO|BLOCO CERAM|MASONRY|BRICK|GESSO|GYPSUM|DRYWALL)")),
)
_FCK = re.compile(r"(?:\bFCK\W*|\bC\W?)(\d{2})(?:/(\d{2,3}))?\b")
# o que a estrutura não leva ao modelo: nem aparece no relatório peça por peça
_ACABAMENTO = ("IfcDoor", "IfcWindow", "IfcCovering", "IfcCurtainWall", "IfcFurnishingElement", "IfcFurniture", "IfcFlowSegment", "IfcFlowFitting",
               "IfcFlowTerminal", "IfcSpace", "IfcRailing", "IfcGrid", "IfcAnnotation")
_DE_PILAR, _DE_VIGA = ("IfcColumn", "IfcColumnStandardCase"), ("IfcBeam", "IfcBeamStandardCase")
_DE_LAJE = ("IfcSlab", "IfcSlabStandardCase", "IfcSlabElementedCase")
_DE_PAREDE = ("IfcWall", "IfcWallStandardCase", "IfcWallElementedCase")
_DE_ESCADA, _DE_RAMPA = ("IfcStair", "IfcStairFlight"), ("IfcRamp", "IfcRampFlight")
# D-4593: o que diz que a parede é de contenção. «Muro» sozinho não diz: noutras línguas é qualquer parede; «parede cortina» é a de vidro
_CONTENCAO = re.compile(r"(ARRIMO|CONTENC|RETAINING|CONTENTION|SOUTENEMENT|(?<!MURO )(?<!PAREDE )\bCORTINA\b(?! DE VIDRO| WALL))")
LONGE = 10000.0             # m
# medidas do TQS que vêm em cm; o resto (código, contagem, ângulo e carga) fica como está
_SEM_MEDIDA = ("Angulo", "Carga_distribuida", "Estacas", "Blocos_por_nervura", "Perimetro", "Area", "Area_superficie", "Enchimento", "id")


@dataclass
class Peca:
    guid: str
    classe: str
    papel: str
    nome: str
    sistema: str                                     # concreto, aço, madeira…
    vertices: np.ndarray                             # m, mundo
    triangulos: np.ndarray
    planta: str = ""                                 # o pavimento do arquivo
    numero: int = 0
    pre: bool = False                                # peça pré-moldada
    fck: float | None = None
    medidas: dict[str, Any] = field(default_factory=dict)      # as do TQS, em m
    motivo: str = ""                                 # por que ficou de fora
    incompleta: bool = False                         # o desenho lido tem menos volume que o do arquivo
    material_suposto: str = ""                       # o material que o programa não conhece, tratado como concreto

    @property
    def z(self) -> tuple[float, float]:
        return float(self.vertices[:, 2].min()), float(self.vertices[:, 2].max())


@dataclass
class ArquivoLido:
    caminho: str
    pecas: list[Peca]
    plantas: list[tuple[str, float]]                 # (nome, cota em m), de baixo para cima
    eixos: list[tuple[str, tuple, tuple]]
    programa: str = ""
    do_tqs: bool = False
    acabamentos: int = 0
    predios: int = 1                                 # edificações com peças
    origem: tuple[float, float] = (0.0, 0.0)         # o que foi descontado das coordenadas (m)

    @property
    def tem_aco(self) -> bool:
        return any(p.sistema == ACO for p in self.pecas)

    def quantas(self, sistema: str) -> int:
        return sum(p.sistema == sistema and p.papel != FORA for p in self.pecas)


class ErroEdificioIFC(ValueError):
    pass


def normal(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", str(texto or "")) if not unicodedata.combining(c)).upper().strip()


def material(nomes) -> tuple[str, float | None]:
    """(sistema, fck) pelos nomes dos materiais; «» quando nenhum é conhecido."""
    texto = normal(" | ".join(n for n in nomes if n))
    sistema = next((s for s, regra in _MATERIAIS if regra.search(texto)), "")
    fck = None
    if sistema == CONCRETO and (m := _FCK.search(texto)):
        fck = float(m[1]) if 20 <= float(m[1]) <= 90 else None
    return sistema, fck


def _tqs(psets: dict) -> tuple[dict, dict]:
    padrao = next((v for k, v in psets.items() if k.endswith("TQS_Padrao")), {})
    geometria = next((v for k, v in psets.items() if k.endswith("TQS_Geometria")), {})
    return padrao, {k: v / 100.0 if isinstance(v, (int, float)) and not isinstance(v, bool) and k not in _SEM_MEDIDA else v
                    for k, v in geometria.items() if k != "id"}


def _papel(classe: str, tipo: str, g: dict, sistema: str, predefinido: str) -> tuple[str, str]:
    """(papel, motivo de ficar fora)."""
    if "Consolo" in g:
        return CONSOLO, ""
    if normal(tipo) == "MATERIAL NAO PADRAO":
        return FORA, "objeto 3D sem função estrutural"
    if normal(tipo).startswith("CAPA DE PRE"):
        return (CAPA_LAJE if normal(g.get("Tipo", "")).startswith("PRE") else CAPA_VIGA), ""
    if classe in _DE_PILAR:
        return PILAR, ""
    if classe in _DE_VIGA:
        return VIGA, ""
    if classe in _DE_LAJE:
        return LAJE, ""
    if classe == "IfcFooting":
        return (CALICE if "Calice" in g and "Tipo" not in g else FUNDACAO), ""
    if classe == "IfcPile":
        return ESTACA, ""
    if classe in _DE_PAREDE:
        if sistema == CONCRETO:
            return PAREDE, ""
        return FORA, "parede de alvenaria ou sem material: não é elemento da estrutura" if sistema in (ALVENARIA, "") else f"parede de {sistema}"
    if classe in (*_DE_ESCADA, *_DE_RAMPA):
        if sistema != CONCRETO:
            return FORA, f"{'escada' if classe in _DE_ESCADA else 'rampa'} de {sistema or 'material desconhecido'}"
        return (ESCADA if classe in _DE_ESCADA else RAMPA), ""
    return FORA, "sem elemento correspondente no Estructo"


def ler(caminho: str) -> ArquivoLido:
    """As peças do arquivo. Levanta `ErroEdificioIFC` quando ele não abre."""
    import ifcopenshell.util.element as ue
    import ifcopenshell.util.unit as uu

    from estructo.bim import leitura_ifc as li
    try:
        malhas = li.ler_ifc(caminho)
    except (li.ErroLeituraIFC, OSError) as erro:
        raise ErroEdificioIFC(str(erro)) from erro
    f = next(a for (c, _t, _s), a in li._arquivos.items() if c == os.path.abspath(caminho))
    escala = uu.calculate_unit_scale(f)
    pecas, acabamentos, do_tqs, com_forma, predios = [], 0, False, set(), set()
    malha_de = {m.guid: m for m in malhas if len(m.triangulos) and m.classe not in _ACABAMENTO}
    for m in malhas:
        if m.classe in _ACABAMENTO or m.classe.startswith("IfcReinforc") or not len(m.triangulos):
            acabamentos += m.classe in _ACABAMENTO
            continue
        com_forma.add(m.guid)
        e = f.by_guid(m.guid)
        psets = ue.get_psets(e)
        padrao, g = _tqs(psets)
        do_tqs |= bool(padrao)
        sistema, fck = _sistema(e, m, padrao, psets, ue)
        papel, motivo = _papel(m.classe, str(padrao.get("Tipo", "")), g, sistema, str(getattr(e, "PredefinedType", "") or ""))
        andar = ue.get_container(e)
        predios.add(_predio(andar, ue))
        planta = str(padrao.get("Planta") or (andar.Name if andar is not None and andar.is_a("IfcBuildingStorey") else "") or "")
        papel = _pelo_conjunto(e, papel, psets, ue)
        if papel in (ESCADA, RAMPA) and _repetido_nas_partes(m, [malha_de[x.GlobalId] for x in ue.get_parts(e) if x.GlobalId in malha_de]):
            papel, motivo = FORA, "desenho do conjunto, repetido nas partes dele"
        if sistema not in (CONCRETO, ACO) and papel != FORA:
            papel, motivo = FORA, f"peça de {sistema}"
        vertices = np.asarray(m.vertices, float)
        if papel == VIGA and not padrao and (lados := np.ptp(vertices, axis=0))[2] > max(1.5, 2.5 * lados[:2].max()):
            papel = PILAR                                              # o pontalete que o programa de origem lançou como viga
        numero = padrao.get("Numero")
        conhecido = not (nome_dele := _material_desconhecido(e, sistema, ue))
        pecas.append(Peca(m.guid, m.classe, papel, str(padrao.get("Titulo") or m.nome or "").strip(), sistema, vertices,
                          np.asarray(m.triangulos, int), planta, int(numero) if isinstance(numero, (int, float)) else 0,
                          "pre" in normal(padrao.get("Tipo", "")).lower() or _pre_moldada(psets), fck, g, motivo, material_suposto="" if conhecido else nome_dele))
        pecas[-1].incompleta = _perdeu_pedaco(e, pecas[-1], escala)
    pecas += _sem_forma(f, com_forma)
    lido = ArquivoLido(caminho, pecas, _plantas(f, escala), _eixos(f, escala), _programa(f), do_tqs, acabamentos, max(1, len(predios - {None})))
    _para_perto(lido)
    return lido


def _repetido_nas_partes(corpo, partes: list) -> bool:
    """O corpo do conjunto é o mesmo concreto das partes, pelo volume. O guarda-corpo não conta, e só o patamar à parte não repete os lances."""
    from estructo.bim.edificio_ifc_geometria import volume
    v = lambda q: volume(np.asarray(q.vertices, float), np.asarray(q.triangulos, int))
    return bool(partes) and sum(map(v, partes)) > 0.7 * v(corpo)


def _pelo_conjunto(e, papel: str, psets: dict, ue) -> str:
    """A laje que é patamar ou parte de uma rampa e a parede que é de contenção: a classe não diz, mas o conjunto, o tipo ou o nome dizem."""
    if papel == LAJE:
        dono = ue.get_aggregate(e)
        classe = dono.is_a() if dono is not None else ""
        if classe in _DE_RAMPA:
            return RAMPA
        return PATAMAR if classe in _DE_ESCADA or str(getattr(e, "PredefinedType", "") or "") == "LANDING" else LAJE
    if papel == PAREDE:
        tipo = ue.get_type(e)
        textos = [e.Name, e.ObjectType, e.Description, getattr(e, "PredefinedType", ""), *((tipo.Name, getattr(tipo, "ElementType", "")) if tipo is not None else ())]
        if _CONTENCAO.search(normal(" | ".join(str(t) for t in textos if t))) or psets.get("Estructo", {}).get("Tipo") == "Muro":
            return CONTENCAO
    return papel


def _perdeu_pedaco(e, p: Peca, escala: float) -> bool:
    """O perfil cujo contorno se toca (a viga cortada por pilares da largura dela) é lido só num dos pedaços."""
    from shapely.geometry import Polygon

    from estructo.bim.edificio_ifc_geometria import volume
    corpo = next((r for r in (e.Representation.Representations if e.Representation else ()) if r.RepresentationIdentifier == "Body"), None)
    if corpo is None or getattr(e, "HasOpenings", None) or not all(s.is_a("IfcExtrudedAreaSolid") and s.SweptArea.is_a("IfcArbitraryClosedProfileDef")
                                and s.SweptArea.OuterCurve.is_a("IfcPolyline") for s in corpo.Items):
        return False
    areas = [Polygon([q.Coordinates[:2] for q in s.SweptArea.OuterCurve.Points]) for s in corpo.Items]
    if all(a.is_valid for a in areas):
        return False
    vazios = [sum(Polygon([q.Coordinates[:2] for q in c.Points]).area for c in getattr(s.SweptArea, "InnerCurves", None) or () if c.is_a("IfcPolyline"))
              for s in corpo.Items]
    desenho = [(a.area - v) * s.Depth for a, v, s in zip(areas, vazios, corpo.Items)]
    return volume(p.vertices, p.triangulos) < 0.98 * sum(desenho) * escala**3


def _predio(andar, ue) -> str | None:
    while andar is not None and not andar.is_a("IfcBuilding"):
        andar = ue.get_aggregate(andar)
    return andar.GlobalId if andar is not None else None


def _sem_forma(f, com_forma: set) -> list[Peca]:
    """As peças da estrutura que o arquivo traz sem desenho, e as armaduras: ficam de fora, mas contadas. O conjunto de peças não tem desenho
    próprio, e conta pelas partes."""
    vazio = np.zeros((0, 3))
    saida = []
    for classe in (*_DE_PILAR[:1], *_DE_VIGA[:1], *_DE_LAJE[:1], *_DE_PAREDE[:1], "IfcFooting", "IfcPile"):
        for e in f.by_type(classe):
            if e.GlobalId not in com_forma and not e.IsDecomposedBy:
                saida.append(Peca(e.GlobalId, e.is_a(), FORA, str(e.Name or "").strip(), OUTRO, vazio, vazio.astype(int), motivo="sem desenho no arquivo"))
    for classe in ("IfcReinforcingBar", "IfcReinforcingMesh"):
        saida += [Peca(e.GlobalId, e.is_a(), FORA, "", OUTRO, vazio, vazio.astype(int), motivo="armadura: dimensione e detalhe no programa") for e in f.by_type(classe)]
    return saida


def _para_perto(lido: ArquivoLido) -> None:
    """O arquivo em coordenadas de topografia (centenas de quilômetros) perde milímetros nas contas: as peças vão para perto da origem. Com aço, não:
    a leitura da estrutura metálica usa as coordenadas do arquivo."""
    cantos = [p.vertices[:, :2].min(0) for p in lido.pecas if len(p.vertices)]
    if lido.tem_aco or not cantos or np.abs(menor := np.min(cantos, axis=0)).max() < LONGE:
        return
    d = np.floor(menor)
    for p in lido.pecas:
        p.vertices = p.vertices - np.array([d[0], d[1], 0.0])
    lido.eixos = [(n, (round(a[0] - d[0], 4), round(a[1] - d[1], 4)), (round(b[0] - d[0], 4), round(b[1] - d[1], 4))) for n, a, b in lido.eixos]
    lido.origem = float(d[0]), float(d[1])


def _material_desconhecido(e, sistema: str, ue) -> str:
    """O nome do material que não é de nenhum sistema conhecido, na peça que ficou como concreto."""
    nomes = [n for x in ue.get_materials(e) if (n := str(getattr(x, "Name", "") or "").strip())]
    return nomes[0] if sistema == CONCRETO and nomes and not material(nomes)[0] else ""


def _sistema(e, m, padrao: dict, psets: dict, ue) -> tuple[str, float | None]:
    nomes = [str(getattr(x, "Name", "") or "") for x in ue.get_materials(e)]
    sistema, fck = material([*nomes, str(padrao.get("Material", ""))])
    if not sistema:
        for p in psets.values():
            for k, v in p.items():
                if isinstance(v, str) and normal(k) in ("MATERIAL", "GRADE", "STRUCTURAL MATERIAL", "MATERIAL ESTRUTURAL", "STRENGTHCLASS", "STEELGRADE"):
                    sistema, fck = material([v])
                    if sistema:
                        break
    if not sistema and m.classe in (*_DE_PILAR, *_DE_VIGA, "IfcMember", "IfcPlate"):
        sistema = ACO if _perfil_de_aco(e) else ""
    if not sistema and (dono := ue.get_aggregate(e)) is not None and dono.is_a() in (*_DE_ESCADA, *_DE_RAMPA):
        sistema, fck = material([str(getattr(x, "Name", "") or "") for x in ue.get_materials(dono)])        # o material dito na escada inteira
    # viga, pilar, laje, fundação, escada e rampa sem material dito: a estrutura de aço sai da seção, e o resto é concreto
    if not sistema and m.classe in (*_DE_PILAR, *_DE_VIGA, *_DE_LAJE, *_DE_ESCADA, *_DE_RAMPA, "IfcFooting", "IfcPile"):
        sistema = CONCRETO
    return sistema, fck


def _perfil_de_aco(e) -> bool:
    from estructo.bim.leitura_aco_ifc import perfil_do_catalogo
    if any(perfil_do_catalogo(t) for t in (e.Name, e.ObjectType, e.Description) if t):
        return True
    for r in getattr(e.Representation, "Representations", ()) if e.Representation else ():
        for i in r.Items:
            i = i.MappingSource.MappedRepresentation.Items[0] if i.is_a("IfcMappedItem") and i.MappingSource.MappedRepresentation.Items else i
            perfil = getattr(i, "SweptArea", None)
            if perfil is not None and perfil.is_a() in ("IfcIShapeProfileDef", "IfcUShapeProfileDef", "IfcCShapeProfileDef", "IfcLShapeProfileDef",
                                                       "IfcZShapeProfileDef") and max(getattr(perfil, "WebThickness", 0) or getattr(perfil, "Thickness", 0) or 0, 0):
                espessura = getattr(perfil, "WebThickness", None) or getattr(perfil, "Thickness", None)
                return espessura < 0.15 * (getattr(perfil, "OverallDepth", None) or getattr(perfil, "Depth", 0) or 0)
    return False


def _pre_moldada(psets: dict) -> bool:
    """O conjunto de peça pré-moldada do IFC (`Pset_PrecastConcreteElementGeneral`) ou a fabricação dita no de concreto."""
    if any(k.startswith("Pset_PrecastConcrete") for k in psets):
        return True
    return any(normal(p.get("CastingMethod", "")) in ("PRECAST", "PRINTED") for p in psets.values())


def _plantas(f, escala: float) -> list[tuple[str, float]]:
    from ifcopenshell.util.placement import get_local_placement
    saida = []
    for s in f.by_type("IfcBuildingStorey"):
        z = float(get_local_placement(s.ObjectPlacement)[2][3]) if s.ObjectPlacement is not None else None
        if s.Elevation is not None and (z is None or abs(z) < 1e-9):
            z = float(s.Elevation)
        saida.append((str(s.Name or "").strip(), round((z or 0.0) * escala, 4)))
    return sorted(saida, key=lambda x: x[1])


def _eixos(f, escala: float) -> list[tuple[str, tuple, tuple]]:
    """As retas da malha de eixos (IfcGrid), na planta."""
    from ifcopenshell.util.placement import get_local_placement
    saida = {}
    for g in f.by_type("IfcGrid"):
        m = get_local_placement(g.ObjectPlacement) if g.ObjectPlacement is not None else np.eye(4)
        for eixo in [*(g.UAxes or ()), *(g.VAxes or ()), *(g.WAxes or ())]:
            pts = getattr(eixo.AxisCurve, "Points", None)
            if not eixo.AxisTag or not isinstance(pts, tuple) or len(pts) != 2:
                continue
            a, b = (m @ np.array([*q.Coordinates[:2], 0.0, 1.0]) for q in pts)
            saida.setdefault(str(eixo.AxisTag), (tuple((a[:2] * escala).round(4).tolist()), tuple((b[:2] * escala).round(4).tolist())))
    return [(n, a, b) for n, (a, b) in saida.items() if a != b]


def _programa(f) -> str:
    nomes = [str(a.ApplicationFullName or "") for a in f.by_type("IfcApplication")]
    return nomes[0] if nomes else ""
