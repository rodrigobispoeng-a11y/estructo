"""Estrutura metálica de um IFC de fabricação para o modelo do Estructo (MET.22d, pedido do Eng. Rodrigo de 25/12/2026). Sem Qt.

Lê os corpos (perfis, chapas, parafusos, porcas, chumbadores, blocos e grout), junta os que têm a mesma marca de conjunto e se encostam, e
devolve as peças com a geometria exata delas. Os pilares e as vigas viram elementos do modelo, com os perfis do catálogo; as outras peças
ficam só no detalhamento. Serve ao IFC2X3 e ao IFC4 com corpos de faces planas (TecnoMETAL e outros); o corpo de outra forma passa pela
malha do IfcOpenShell, com as faces no mesmo plano juntas.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from itertools import pairwise

import numpy as np

from estructo.aco import biblioteca as bb
from estructo.bim import barras_do_ifc as bi
from estructo.bim import peso_das_chapas as pc
from estructo.bim import tekla_ifc as tk
from estructo.bim.solidos_ifc import Solidos, ligar_aneis, lugar_no_arquivo, nome_da_secao
from estructo.geometria import poligonos as pg
from estructo.modelo import elementos as el
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.apoio_no_lado import topo_da_viga

CLASSES = ("IfcColumn", "IfcBeam", "IfcMember", "IfcPlate", "IfcBuildingElementProxy", "IfcMechanicalFastener", "IfcFastener",
           "IfcDiscreteAccessory", "IfcFooting", "IfcSlab")
DE_PERFIL = ("IfcColumn", "IfcBeam", "IfcMember")
FIXADORES = ("IfcMechanicalFastener", "IfcFastener")
MARCA_DO_CONJUNTO = ("assembly mark", "assembly_pos", "assembly position", "marca do conjunto")
MARCA_DA_PECA = ("part mark", "part_pos", "part position", "marca da peça")
ACO, PERFIL_LIDO = ("grade", "material", "aço"), ("profile", "perfil")
# a designação de um aço (A36, ASTM A572, S275, USI-CIVIL, MR 250): a chapa grossa sem marca que não a tem é concreto ou grout
DE_ACO = re.compile(r"^\s*(ASTM|A\W?\d{2,3}|S\W?\d{3}|USI|COS|SAC|MR\W?\d|AR\W?\d|SAE|AISI|EN\W|Q\W?\d{3}|A[CÇ]O|STEEL)", re.IGNORECASE)
DE_CONCRETO = re.compile(r"^\s*(C\s?\d{2}(/\d{2,3})?\b|FCK|CONCRE)", re.IGNORECASE)
SEM_PERFIL = "o arquivo não tem perfis de aço com marca ou seção reconhecida."
REFERENCIA = 300.0                   # mm: o objeto genérico sem marca nem aço, mais grosso que isto, é o modelo de outra disciplina
ACO_KG_MM3 = 7.85e-6
RETO = math.cos(math.radians(0.5))
NA_SECAO = 1.5                       # mm: entre a medida do corpo e a do nome do perfil
ENCOSTA = 3.0                        # mm: corpos da mesma marca a menos disto são da mesma peça
LIMITE_DO_MODELO = 0.90              # |cosseno| com a vertical: acima, pilar; abaixo de 0,10, viga
ALCANCE_DO_NO = 900.0                # mm: da ponta do perfil ao eixo do apoio em que ela se prende
NO_VERTICE = 25.0                    # mm: a viga que chega a menos disto do vértice da curva termina nele
FORA_DO_NO = 150.0                   # mm: o eixo do apoio fora da reta da viga, no máximo
POLEGADAS = {9.5: '3/8"', 12.7: '1/2"', 15.9: '5/8"', 19.05: '3/4"', 22.2: '7/8"', 25.4: '1"', 31.8: '1 1/4"', 38.1: '1 1/2"', 44.5: '1 3/4"', 50.8: '2"'}


class ErroIFCMetalico(ValueError):
    pass


# --- os corpos --------------------------------------------------------------------------------------------------------
@dataclass
class _Corpo:
    classe: str
    nome: str
    props: dict
    m: np.ndarray                    # 4 × 4, em mm
    faces: list                      # [(n, 3)] em mm, nos eixos do corpo, com o caminho dos furos dentro do contorno
    chave: str = ""                  # o conjunto do arquivo (IfcElementAssembly), se houver
    pontos: np.ndarray = field(default=None, repr=False)
    do_advance: bool = False
    furos: list = field(default_factory=list, repr=False)      # AS.2y: [(ponto na primeira face, direção, ø, espessura)], os que o arquivo dá fora das faces
    guid: str = ""

    def __post_init__(self) -> None:
        self.R, self.T = self.m[:3, :3], self.m[:3, 3]
        self.locais = np.vstack(self.faces)
        self.pontos = self.locais @ self.R.T + self.T
        self.lo, self.hi = self.locais.min(0), self.locais.max(0)
        self.glo, self.ghi = self.pontos.min(0), self.pontos.max(0)

    def prop(self, nomes) -> str:
        return _prop(self.props, nomes)

    @property
    def conjunto(self) -> str:
        return self.prop(MARCA_DO_CONJUNTO)

    @property
    def peca(self) -> str:
        return self.prop(MARCA_DA_PECA)

    @property
    def secao(self) -> str:
        """O perfil dito nas propriedades; sem ele, o nome do corpo."""
        return self.prop(PERFIL_LIDO) or self.nome


@dataclass
class _DoTekla:
    """AS.2y: o que o arquivo do Tekla traz fora dos corpos."""
    ativo: bool = False
    parafusos: list = field(default_factory=list)
    soldas: list = field(default_factory=list)
    sem_parede: int = 0                                  # furos que não caem em parede nenhuma


def _corpos(caminho: str, perdidos: list | None = None, niveis: list | None = None, tekla: _DoTekla | None = None) -> list[_Corpo]:
    import ifcopenshell
    import ifcopenshell.util.unit as uu
    try:
        f = ifcopenshell.open(caminho)
    except (OSError, ifcopenshell.Error) as erro:
        raise ErroIFCMetalico(f"o arquivo não abre como IFC ({erro}).") from erro
    escala = uu.calculate_unit_scale(f) * 1000.0
    advance = any("advance steel" in f"{a.ApplicationFullName} {a.ApplicationIdentifier}".lower() for a in f.by_type("IfcApplication"))
    do_tekla = tk.do_tekla(f)
    if not do_tekla and not _tem_perfil(f, advance):
        raise ErroIFCMetalico(SEM_PERFIL)
    if niveis is not None:
        niveis += _niveis_do_arquivo(f, escala)
    dono, conjuntos = {}, {}
    for r in f.by_type("IfcRelAggregates"):
        if r.RelatingObject.is_a("IfcElementAssembly"):
            for x in r.RelatedObjects:
                dono[x.id()], conjuntos[x.id()] = r.RelatingObject.GlobalId, r.RelatingObject
    saida, solidos, geral = [], Solidos(escala), None
    for classe in CLASSES:
        if do_tekla and classe in FIXADORES:                 # AS.2y: lidos à parte, com os furos e as soldas
            continue
        try:
            lista = f.by_type(classe, include_subtypes=False)
        except RuntimeError:                             # a classe não existe neste esquema
            continue
        for e in lista:
            if e.Representation is None:
                continue
            m = lugar_no_arquivo(e.ObjectPlacement)
            m[:3, 3] *= escala
            faces = None if getattr(e, "HasOpenings", ()) else _faces_planas(e, escala)
            if faces is None:
                faces = solidos.faces(e, m)
            if faces is None:
                geral = geral or _Malhador()
                faces = geral(e, m)
            nome = tk.nome(e) if do_tekla else (e.Name or "").strip()
            if faces:
                props = _propriedades(e, advance)
                if advance and props.get("Reference") and not _prop(props, MARCA_DA_PECA):
                    props["Part Mark"] = props["Reference"]            # a marca da numeração dele (D-3974)
                if do_tekla:
                    tk.propriedades(e, props, conjuntos.get(e.id()))
                saida.append(_Corpo(tk.classe(e) if do_tekla else classe, nome, props, m, faces, dono.get(e.id(), ""), do_advance=advance, guid=e.GlobalId))
            elif perdidos is not None:
                perdidos.append(nome or classe)
    if do_tekla:
        tekla = tekla if tekla is not None else _DoTekla()
        tekla.ativo = True
        tekla.parafusos, furos = tk.parafusos(f, escala, lugar_no_arquivo)
        tekla.sem_parede, tekla.soldas = tk.furar(saida, furos), tk.soldas(f)
    return saida


# as palavras de nome de pavimento em que o Advance Steel troca a letra com acento por «?»
COM_ACENTO = ("TÉRREO", "FUNDAÇÃO", "FUNDAÇÕES", "NÍVEL", "MÁQUINAS", "RESERVATÓRIO", "ÁGUA", "ÁTICO", "TÉCNICO", "GALPÃO", "PRÉDIO", "ELEVAÇÃO", "PÁTIO",
              "PÓRTICO", "SALÃO", "ESCRITÓRIO", "DEPÓSITO", "TERRAÇO", "BALCÃO", "INTERMEDIÁRIO", "ELÉTRICA", "ESTAÇÃO")


def _com_acento(nome: str) -> str:
    """«T?RREO» → «TÉRREO», quando uma só palavra da lista cabe no lugar; «1? PAVIMENTO» → «1º PAVIMENTO». O resto fica como veio."""
    def palavra(m):
        if "?" not in m[0]:
            return m[0]
        achadas = [c for c in COM_ACENTO if re.fullmatch(m[0].upper().replace("?", "[^A-Z]"), c)]
        if len(achadas) != 1:
            return m[0]
        return achadas[0] if m[0].isupper() else achadas[0].lower() if m[0][0].islower() else achadas[0].capitalize()
    return re.sub(r"(?:[^\W\d_]|\?)+", palavra, re.sub(r"(?<=\d)\?(?!\S)", "º", nome))


def _niveis_do_arquivo(f, escala: float) -> list[tuple[str, float]]:
    """[(nome, cota em mm)] dos pavimentos do arquivo, de baixo para cima; o sem nome não entra."""
    saida = []
    for s in f.by_type("IfcBuildingStorey"):
        nome = _com_acento(" ".join((s.Name or "").split()))
        z = lugar_no_arquivo(s.ObjectPlacement)[2, 3] if s.ObjectPlacement else s.Elevation
        if nome and z is not None:
            saida.append((nome, float(z) * escala))
    return sorted(saida, key=lambda x: x[1])


def _tem_perfil(f, advance: bool) -> bool:
    """Se algum corpo pode ser um perfil, só pelas propriedades e pelos nomes: o arquivo sem nenhum não espera a geometria."""
    for classe in DE_PERFIL:
        for e in f.by_type(classe, include_subtypes=False):
            if e.Representation is not None:
                props = _propriedades(e, advance)
                if _nomeado(e.Name or "", props) and not DE_CONCRETO.match(_prop(props, ACO)):
                    return True
    return False


def _propriedades(e, advance: bool = False) -> dict:
    saida = {}
    for r in getattr(e, "IsDefinedBy", ()) or ():
        if r.is_a("IfcRelDefinesByProperties"):
            for p in getattr(r.RelatingPropertyDefinition, "HasProperties", ()) or ():
                valor = getattr(p, "NominalValue", None)
                saida[p.Name] = valor.wrappedValue if valor is not None else None
    if not any(k.strip().lower() in ACO for k in saida):
        for r in getattr(e, "HasAssociations", ()) or ():
            if r.is_a("IfcRelAssociatesMaterial") and hasattr(r.RelatingMaterial, "Name"):
                saida["Material"] = r.RelatingMaterial.Name
    aco = _prop(saida, ACO)
    if e.is_a() in DE_PERFIL and not _prop(saida, PERFIL_LIDO) and not perfil_do_catalogo(e.Name or "") and not DE_CONCRETO.match(aco):
        # o perfil dito só na seção: vale o do catálogo ou, na peça de aço, o nome que estiver ali; a seção «V 20x50» do concreto não conta
        ditos = [x for x in (_prop(saida, ("section",)), nome_da_secao(e)) if x]
        nome = next(filter(perfil_do_catalogo, ditos), ditos[0] if ditos and (advance or DE_ACO.match(aco)) else "")
        if nome:
            saida["Profile"] = nome
    return saida


def _prop(props: dict, nomes) -> str:
    return next((str(v) for k, v in props.items() if k.strip().lower() in nomes and v not in (None, "")), "")


def _nomeado(nome: str, props: dict) -> bool:
    return bool(_prop(props, MARCA_DO_CONJUNTO) or _prop(props, PERFIL_LIDO) or perfil_do_catalogo(nome))


def _faces_planas(e, escala: float):
    """As faces dos corpos de faces planas; None quando há outra forma de sólido."""
    faces = []
    for r in e.Representation.Representations:
        if r.RepresentationIdentifier not in (None, "", "Body", "Facetation"):
            continue
        for i in r.Items:
            if i.is_a("IfcFacetedBrep"):
                for fc in i.Outer.CfsFaces:
                    aneis = [np.array([p.Coordinates for p in b.Bound.Polygon], float) * escala for b in fc.Bounds]
                    faces.append(ligar_aneis(aneis))
            elif i.is_a("IfcPolygonalFaceSet"):
                pts = np.array(i.Coordinates.CoordList, float) * escala
                for fc in i.Faces:
                    dentro = getattr(fc, "InnerCoordIndices", None) or ()
                    faces.append(ligar_aneis([pts[[k - 1 for k in anel]] for anel in (fc.CoordIndex, *dentro)]))
            else:
                return None
    return [x for x in faces if len(x) >= 3] or None


class _Malhador:
    """O corpo de outra forma (extrudado, booleano): a malha do IfcOpenShell com as faces do mesmo plano juntas."""

    def __init__(self) -> None:
        import ifcopenshell.geom
        self.geom, self.op = ifcopenshell.geom, ifcopenshell.geom.settings()

    def __call__(self, e, m) -> list:
        from shapely.geometry import Polygon
        from shapely.geometry.polygon import orient
        from shapely.ops import unary_union
        try:
            g = self.geom.create_shape(self.op, e).geometry
        except RuntimeError:
            return []
        v = np.array(g.verts).reshape(-1, 3) * 1000.0
        t = v[np.array(g.faces).reshape(-1, 3)]
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        tam = np.linalg.norm(n, axis=1)
        t, n = t[tam > 1e-6], n[tam > 1e-6] / tam[tam > 1e-6, None]
        grupos = defaultdict(list)
        for tri, w in zip(t, n):
            grupos[(*np.round(w, 3), round(float(w @ tri[0]), 1))].append((tri, w))
        faces = []
        for itens in grupos.values():
            w = itens[0][1]
            x = np.cross(w, (0.0, 0.0, 1.0) if abs(w[2]) < 0.9 else (1.0, 0.0, 0.0))
            x /= np.linalg.norm(x)
            y = np.cross(w, x)
            o = itens[0][0][0]
            juntos = unary_union([Polygon([((p - o) @ x, (p - o) @ y) for p in tri]).buffer(0.02, join_style="mitre") for tri, _w in itens]).buffer(
                -0.02, join_style="mitre").simplify(0.02)
            for p in getattr(juntos, "geoms", [juntos]):
                if not p.is_empty:
                    p = orient(p)                              # a face para fora do corpo
                    faces.append(ligar_aneis([np.array([o + a * x + b * y for a, b in anel.coords[:-1]]) for anel in (p.exterior, *p.interiors)]))
        return faces


def separar_furos(face: np.ndarray) -> tuple[np.ndarray, list[np.ndarray]]:
    """(contorno, [furos]) da face cujo contorno entra nos furos e volta pelo mesmo caminho."""
    chaves = list(map(tuple, (np.round(face, 2) + 0.0).tolist()))
    if len(set(chaves)) == len(chaves):
        return (_sem_colineares(face) if len(face) > 4 else face), []
    pilha, onde, aneis = [], {}, []
    for k, c in enumerate([*chaves, chaves[0]]):
        if c in onde:
            i = onde[c]
            anel = pilha[i:]
            if len(anel) >= 3:
                aneis.append(face[[j for j, _c in anel]])
            for _j, d in pilha[i:]:
                onde.pop(d, None)
            del pilha[i:]
        onde[c] = len(pilha)
        pilha.append((k % len(chaves), c))
    if not aneis:
        return face, []
    aneis = [a for a in (_sem_colineares(a) for a in aneis) if len(a) >= 3]
    aneis.sort(key=lambda a: -_area(a))
    return (aneis[0], aneis[1:]) if aneis else (face, [])


def _normal(p: np.ndarray) -> np.ndarray:
    q = np.roll(p, -1, 0)
    return np.cross(p, q).sum(0) / 2


def _area(p: np.ndarray) -> float:
    return float(np.linalg.norm(_normal(p - p[0])))


def _sem_colineares(p: np.ndarray) -> np.ndarray:
    while len(p) > 3:
        a, b = p - np.roll(p, 1, 0), np.roll(p, -1, 0) - p
        c = np.linalg.norm(np.cross(a, b), axis=1)
        fica = c > 2e-3 * np.maximum(np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1), 1e-9)
        if fica.all() or fica.sum() < 3:
            break
        p = p[fica]
    return p


# --- as partes --------------------------------------------------------------------------------------------------------
def _circulo(anel: np.ndarray) -> tuple[np.ndarray, float] | None:
    """(centro, raio) do contorno redondo: vértices à mesma distância do centro e nenhum lado com o meio mais
    perto dele que o do hexágono (0,866 do raio), como o lado reto da janela de cantos arredondados."""
    if len(anel) < 6:
        return None
    meio = _centro_da_area(anel)                       # a média dos vértices sai do lugar quando um deles se repete
    if meio is None:
        return None
    r = np.linalg.norm(anel - meio, axis=1)
    lados = np.linalg.norm((anel + np.roll(anel, 1, 0)) / 2 - meio, axis=1)
    return (meio, float(r.max())) if r.min() > 0.93 * r.max() and lados.min() > 0.85 * r.max() else None


def _centro_da_area(anel: np.ndarray) -> np.ndarray | None:
    v = np.cross(anel - anel[0], np.roll(anel, -1, 0) - anel[0])
    n = v.sum(0)
    return anel[0] + ((v @ n)[:, None] * (anel + np.roll(anel, -1, 0) - 2 * anel[0])).sum(0) / (3 * float(n @ n)) if n.any() else None


def _boca_de_tubo(fora: np.ndarray, centro: np.ndarray, raio: float, comprimento: float) -> bool:
    """O vazio redondo no centro de um contorno redondo, num corpo mais comprido que largo ou de parede fina; a arruela e a chapa redonda com um
    furo no meio não são tubos."""
    c = _circulo(fora)
    return c is not None and float(np.linalg.norm(c[0] - centro)) < 1.0 and (comprimento > 2 * c[1] or raio > 0.8 * c[1])


def _parte(c: _Corpo, R: np.ndarray, T: np.ndarray) -> pd.ParteDetalhada:
    """O corpo nos eixos da peça (R, T), sem os furos nas faces."""
    passar = lambda p: (p @ c.R.T + c.T - T) @ R
    contornos, furos, do_furo, aneis = [], [], set(), []
    for face in c.faces:
        fora, dentro = separar_furos(face)
        contornos.append(fora)
        for anel in dentro:
            n = _normal(anel - anel[0])
            n /= np.linalg.norm(n)
            redondo = _circulo(anel)
            if redondo is None or _boca_de_tubo(fora, *redondo, float(np.ptp(np.concatenate(c.faces) @ n))):
                aneis.append((len(contornos) - 1, anel))
                continue
            meio, raio = redondo
            furos.append((meio, n, 2 * raio))
            do_furo |= {tuple(np.round(p, 1) + 0.0) for p in anel}
    ficam = [k for k, f in enumerate(contornos) if not all(tuple(np.round(p, 1) + 0.0) in do_furo for p in f)]
    faces, novo = [contornos[k] for k in ficam], {k: i for i, k in enumerate(ficam)}
    unicos: list = []
    for p, n, d in furos:                             # o mesmo furo aparece nas duas faces da chapa
        igual = next((x for x in unicos if abs(d - x[2]) < 1.0 and np.linalg.norm(np.cross(p - x[0], n)) < 1.0 and abs((p - x[0]) @ n) < 80.0), None)
        if igual is None:
            unicos.append((p, n, d, [0.0]))
        else:
            igual[3].append(round(float((p - igual[0]) @ igual[1]), 1))
    for p, n, d, t in c.furos:
        if not any(abs(d - x[2]) < 1.0 and np.linalg.norm(p - x[0]) < 1.0 for x in unicos):
            unicos.append((p, n, d, [0.0, round(float(t), 1)]))
    grau = re.sub(r"\s+", " ", c.prop(ACO)).strip()
    return pd.ParteDetalhada(pd.CHAPA, c.nome, c.peca, grau, [[tuple(np.round(p, 2).tolist()) for p in passar(f)] for f in faces],
                             [(*np.round(passar(p), 2).tolist(), *np.round(n @ c.R.T @ R, 4).tolist(), round(d, 1), *onde) for p, n, d, onde in unicos],
                             vazios=[(novo[k], [tuple(np.round(p, 2).tolist()) for p in passar(a)]) for k, a in aneis if k in novo])


def perfil_do_catalogo(nome: str) -> str:
    """O nome do catálogo para o do arquivo: «W530X92.00» → «W 530 × 92,0»; "" quando não há."""
    chave = _chave_do_perfil(nome)
    if nome in pf.catalogo():
        return nome
    return _catalogo_por_chave().get(chave, "") if chave else ""


def _chave_do_perfil(nome: str) -> tuple:
    texto = nome.upper().replace(",", ".").replace("×", "X").replace(" ", "")
    texto = re.sub(r"(\(H\)|MM)$", "", texto)                  # «W 200x71.0(H)» e «U 150x50x2,65mm» do Advance Steel
    m = re.match(r"^MET([\d.]+)X([\d.]+)X([\d.]+)$", texto)      # o metalon dele, na ordem altura, largura e parede
    if m:
        texto = f"TQ{m[1]}X{m[3]}" if m[1] == m[2] else f"TR{m[1]}X{m[2]}X{m[3]}"
    m = re.match(r"^([A-Z]+)(.+)$", texto)
    if not m:
        return ()
    numeros = []
    for parte in m.group(2).split("X"):
        try:
            numeros.append(round(float(parte), 1))
        except ValueError:
            return (texto,)
    return m.group(1), *numeros


def _catalogo_por_chave() -> dict:
    if not _POR_CHAVE:
        # os que uma leitura anterior trouxe não contam: a peça da revisão guarda o mesmo nome do arquivo
        trazidos = {n for n, d in bb.definicoes()[0].items() if d.categoria == bi.CATEGORIA}
        _POR_CHAVE.update({_chave_do_perfil(n): n for n in pf.catalogo() if n not in trazidos})
    return _POR_CHAVE


_POR_CHAVE: dict[tuple, str] = {}
pf.ao_mudar(_POR_CHAVE.clear)


def _e_perfil(c: _Corpo) -> bool:
    return c.classe in DE_PERFIL and _nomeado(c.nome, c.props) and not _barra_redonda(c)


def _barra_redonda(c: _Corpo) -> float:
    """O ø (mm) do chumbador ou da barra roscada, pela seção; 0 quando é outra coisa."""
    if not re.match(r"^\s*(FE|Ø|BARRA|CHUMB|ROD|ANCORAGEM|ANCHOR)", c.nome.upper()):
        return 0.0
    lados = sorted(c.hi - c.lo)
    return float(lados[0])


def _eixo_do_chumbador(c: _Corpo) -> tuple[list, float]:
    """(pontos do eixo no edifício, ø): a haste reta, com o gancho de meia volta quando a outra ponta está ao lado dela."""
    d = _barra_redonda(c)
    pontas = sorted((f for f in c.faces if len(f) > 4), key=lambda f: -len(f))[:2]
    z = c.R[:, 2]
    if len(pontas) == 2:
        a, b = (c.R @ separar_furos(f)[0].mean(0) + c.T for f in pontas)
        n = c.R @ _normal(pontas[0] - pontas[0][0])
        z = n / np.linalg.norm(n)
    else:
        longo = int(np.argmax(c.hi - c.lo))
        z = c.R[:, longo]
        meio = c.R @ ((c.lo + c.hi) / 2) + c.T
        a, b = meio + z * (c.hi - c.lo)[longo] / 2, meio - z * (c.hi - c.lo)[longo] / 2
    if a[2] < b[2]:
        a, b = b, a
    if z[2] < 0:
        z = -z
    ao_lado = (b - a) - ((b - a) @ z) * z
    raio = float(np.linalg.norm(ao_lado)) / 2
    if raio < d:                                      # barra reta
        return [a, b], d
    x = ao_lado / (2 * raio)
    fundo = float(((c.pontos - a) @ z).min()) + d / 2 + raio              # onde a curva começa, medido da ponta de cima
    meia = [a + z * fundo + x * raio * (1 - math.cos(t)) - z * raio * math.sin(t) for t in np.linspace(0.0, math.pi, 13)]
    return [a, *meia, *([b] if np.linalg.norm(b - meia[-1]) > 1.0 else [])], d


def _chumbador(c: _Corpo, formas: dict) -> None:
    """O chumbador nos eixos dele: s para baixo na haste, u para o lado do gancho, com a origem na ponta de cima."""
    eixo, d = _eixo_do_chumbador(c)
    a = eixo[0]
    es = eixo[1] - a
    es = es / np.linalg.norm(es)
    lado = eixo[-1] - a - ((eixo[-1] - a) @ es) * es
    if np.linalg.norm(lado) < d:
        lado = np.cross(es, c.R[:, int(np.argmin(np.abs(es @ c.R)))])
    eu = lado / np.linalg.norm(lado)
    R = np.column_stack([es, eu, np.cross(es, eu)])
    pontos = [tuple((np.round((p - a) @ R, 1) + 0.0).tolist()) for p in eixo]
    marca = c.conjunto or c.peca
    parte = pd.ParteDetalhada(pd.CHUMBADOR, re.sub(r"^(FE|CHUMB )", "", c.nome.replace("''", '"')), c.peca, c.prop(ACO), [], [], pontos, round(d, 1))
    chave = ("chumbador", marca, tuple(tuple(round(q) for q in p) for p in (pontos[0], pontos[-1])))
    if formas[chave]:
        formas[chave][0].peca.lugares.append(_lugar(R, a))
    else:
        formas[chave].append(_Forma(pd.PecaDetalhada(marca, pd.AVULSA, [parte], [_lugar(R, a)]), None, ()))


def _encostam(a: _Corpo, b: _Corpo) -> bool:
    """As caixas dos dois, cada uma nos seus eixos, a menos de ENCOSTA (eixos separadores)."""
    if (a.glo > b.ghi + ENCOSTA).any() or (b.glo > a.ghi + ENCOSTA).any():
        return False
    ha, hb = (a.hi - a.lo) / 2 + ENCOSTA / 2, (b.hi - b.lo) / 2 + ENCOSTA / 2
    d = (b.R @ ((b.lo + b.hi) / 2) + b.T) - (a.R @ ((a.lo + a.hi) / 2) + a.T)
    eixos = [*a.R.T, *b.R.T]
    for i in range(3):
        for j in range(3):
            v = np.cross(a.R[:, i], b.R[:, j])
            n = np.linalg.norm(v)
            if n > 1e-6:
                eixos.append(v / n)
    return all(abs(d @ x) <= np.abs(a.R.T @ x) @ ha + np.abs(b.R.T @ x) @ hb for x in eixos)


def _conjuntos(corpos: list[_Corpo]) -> list[list[_Corpo]]:
    """Os corpos de cada peça: pelo conjunto do arquivo ou, sem ele, os da mesma marca que se encostam."""
    por = defaultdict(list)
    for c in corpos:
        por[c.chave or c.conjunto].append(c)
    saida = []
    for marca, cs in por.items():
        if any(c.chave for c in cs):
            saida.append(cs)
            continue
        if not marca:
            saida += [[c] for c in cs]
            continue
        pai = list(range(len(cs)))

        def raiz(i, pai=pai):
            while pai[i] != i:
                i = pai[i]
            return i
        for i in range(len(cs)):
            for j in range(i + 1, len(cs)):
                if raiz(i) != raiz(j) and _encostam(cs[i], cs[j]):
                    pai[raiz(i)] = raiz(j)
        grupos = defaultdict(list)
        for i, c in enumerate(cs):
            grupos[raiz(i)].append(c)
        # a peça de um corpo só que encosta na igual (viga na viga, chumbador no chumbador) não é uma peça só
        for g in grupos.values():
            saida += [[c] for c in g] if len({(c.peca, c.nome) for c in g}) == 1 and any(len(h) == 1 for h in grupos.values()) or \
                len(g) > 1 and len({(c.peca, c.nome) for c in g}) == 1 and all(c.conjunto == c.peca for c in g) else [g]
    return saida


# --- as peças ---------------------------------------------------------------------------------------------------------
def _medidas(c: _Corpo) -> tuple[float, float] | None:
    """(altura, largura) em mm da seção que o nome do perfil diz."""
    p = pf.catalogo().get(perfil_do_catalogo(c.secao)) or bi.perfil_do_nome(c.secao)
    return (p.h or p.b, p.b or p.h) if p is not None else None                 # na barra redonda só há o diâmetro


def _pontas_do_perfil(c: _Corpo) -> tuple | None:
    """AS.2i: ((meio, direção da altura) de cada ponta), no edifício, do corpo reto cujos eixos no arquivo não são os do perfil: o de faces planas dado
    nos eixos do mundo. None no que está nos eixos dele ou sem as duas pontas com a seção do perfil."""
    medidas = _medidas(c)
    if medidas is None:
        return None
    h, b = medidas
    lados = np.sort(c.hi - c.lo)[:2]
    if (np.abs(lados - sorted((h, b))) < NA_SECAO).all():
        return None
    achadas = []
    for f in c.faces:
        f = separar_furos(f)[0]
        if len(f) < 4:
            continue
        n = _normal(f - f[0])
        area = float(np.linalg.norm(n))
        if area < 1.0:
            continue
        n, arestas = n / area, np.roll(f, -1, 0) - f
        x = arestas[int(np.argmax(np.linalg.norm(arestas, axis=1)))]
        x = x / np.linalg.norm(x)
        q = f @ np.column_stack([x, np.cross(n, x)])
        lo, hi = q.min(0), q.max(0)
        for k in (0, 1):                                 # qual dos dois lados da face é a altura
            if abs(hi[k] - lo[k] - h) < NA_SECAO and abs(hi[1 - k] - lo[1 - k] - b) < NA_SECAO:
                y = np.cross(n, x)
                meio = x * (lo[0] + hi[0]) / 2 + y * (lo[1] + hi[1]) / 2 + n * float(f[0] @ n)
                achadas.append((len(f), c.R @ meio + c.T, c.R @ (x if k == 0 else y), c.R @ n))
                break
    if len(achadas) < 2:
        return None
    lados_da_ponta = max(a[0] for a in achadas)              # a ponta tem o contorno da seção; o lado do corpo é um retângulo
    pontas = [a[1:] for a in achadas if a[0] == lados_da_ponta]
    if len(pontas) != 2 or np.linalg.norm(vao := pontas[1][0] - pontas[0][0]) < 1.0:
        return None
    return tuple((meio, alto) for meio, alto, _n in pontas) if all(abs(_unitaria(vao) @ n) > RETO for *_x, n in pontas) else None


@dataclass
class _Arco:
    """O perfil calandrado, no edifício (mm): o centro no meio da largura dele, o raio do meio da seção e os ângulos das pontas a partir de `x`."""
    centro: np.ndarray
    x: np.ndarray
    y: np.ndarray
    raio: float
    pontas: tuple[float, float]
    alto_no_raio: bool                                   # a altura da seção está no plano do arco
    fora: tuple[float, float]                            # do meio da caixa ao centro da seção: no raio e no eixo do arco

    def radial(self, t: float) -> np.ndarray:
        return math.cos(t) * self.x + math.sin(t) * self.y


def _arco(c: _Corpo) -> _Arco | None:
    """O arco do corpo curvo. O eixo dele é um dos do corpo, o da maior face plana ou o do plano que passa pelo meio dos vértices; a mediatriz de cada corda passa pelo centro."""
    medidas = _medidas(c)
    if medidas is None or (np.abs(np.sort(c.hi - c.lo)[:2] - sorted(medidas)) < NA_SECAO).all() or len(c.faces) < 12:
        return None
    a = np.vstack(c.faces)
    d = np.vstack([np.roll(f, -1, 0) for f in c.faces]) - a
    maior = max(c.faces, key=len)
    for n in (*np.eye(3)[np.argsort(c.hi - c.lo)], _unitaria(_normal(maior - maior[0])), np.linalg.svd(a - a.mean(0), full_matrices=False)[2][2]):
        arco = _arco_em_volta(c, medidas, n, a, d)
        if arco is not None:
            return arco
    return None


def _arco_em_volta(c: _Corpo, medidas, n: np.ndarray, a: np.ndarray, d: np.ndarray) -> _Arco | None:
    x = np.cross(n, (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0))
    x = _unitaria(x)
    P = np.column_stack([x, np.cross(n, x), n])
    q, e = a @ P, d @ P
    tam = np.linalg.norm(e[:, :2], axis=1)
    cordas = (np.abs(e[:, 2]) < 0.5) & (tam > 0.5)
    if cordas.sum() < 6:
        return None
    e, tam = e[cordas, :2] / tam[cordas, None], tam[cordas]
    valor = (e * (q[cordas, :2] + e * tam[:, None] / 2)).sum(1)
    ao_longo = np.linalg.svd(q[:, :2] - q[:, :2].mean(0), full_matrices=False)[2][0]
    peso = tam * (e @ ao_longo) ** 4                         # começa pelas que vão com o comprimento
    for _vez in range(12):                                   # as arestas da seção não são cordas e perdem o peso
        centro = np.linalg.lstsq(e * peso[:, None], valor * peso, rcond=None)[0]
        longe = np.abs(e @ centro - valor)
        peso = tam / (1.0 + (longe / 2.0) ** 2)
    todos = np.vstack(c.faces) @ P
    raios = np.linalg.norm(todos[:, :2] - centro, axis=1)
    (r0, r1), (z0, z1) = (raios.min(), raios.max()), (todos[:, 2].min(), todos[:, 2].max())
    h, b = medidas
    folga = 2 * NA_SECAO + min(20.0, float(tam[longe < 2.0].max(initial=0.0)) ** 2 / (8 * max(raios.min(), 1.0)))      # o canto cortado em cima da corda
    no_raio = abs(r1 - r0 - h) < folga and abs(z1 - z0 - b) < folga
    if not no_raio and not (abs(r1 - r0 - b) < folga and abs(z1 - z0 - h) < folga):
        return None
    eixo = _unitaria(todos[:, :2].mean(0) - centro)
    ao_lado = np.array([-eixo[1], eixo[0]])
    t = np.arctan2((todos[:, :2] - centro) @ ao_lado, (todos[:, :2] - centro) @ eixo)
    pesos, soma = 0.0, np.zeros(2)                           # o centro das faces ao longo do perfil: o lado da alma do U
    for g in c.faces:
        g = g @ P
        a = _area(g)
        pesos, soma = pesos + a, soma + a * np.array([np.linalg.norm(g[:, :2] - centro, axis=1).mean(), g[:, 2].mean()])
    fora = soma / pesos - ((r0 + r1) / 2, (z0 + z1) / 2)
    return _Arco(c.R @ (P @ np.array([*centro, (z0 + z1) / 2])) + c.T, c.R @ (P[:, :2] @ eixo), c.R @ (P[:, :2] @ ao_lado), float(r0 + r1) / 2,
                 _abertura(t), no_raio, tuple(fora.tolist()))


def _abertura(t: np.ndarray) -> tuple[float, float]:
    """Os ângulos das pontas do arco, dados os dos vértices: o vão entre as pontas é o maior sem vértice. No anel fechado ele é igual aos outros, e a volta é inteira."""
    t = np.sort(t)
    vaos = np.append(np.diff(t), t[0] + 2 * math.pi - t[-1])
    k = int(vaos.argmax())
    inicio = float(t[(k + 1) % len(t)])
    fechado = vaos[k] < 1.5 * np.partition(vaos, -2)[-2]
    return inicio, inicio + 2 * math.pi - (0.0 if fechado else float(vaos[k]))


def _eixo_do_perfil(c: _Corpo, R: np.ndarray, T: np.ndarray) -> tuple[list, list]:
    """(pontos do eixo pelo meio da seção, [(direção da altura, do meio da caixa ao centro da área) de cada trecho]), no edifício (mm). O reto tem
    um trecho; no arco, a corda de cada um passa a até `FLECHA` dele."""
    arco = _arco(c)
    if arco is None:
        s = (c.pontos - T) @ R[:, 0]
        # a face da ponta, também a cortada em ângulo: ao longo do eixo, o centro da área dela cai no da seção
        faces = [(c.R @ _normal(f - f[0]) @ R[:, 0], f) for f in (separar_furos(f)[0] for f in c.faces)]
        faces = [(abs(a), f) for a, f in faces if abs(a) > 0.3 * _area(f) > 0.0]
        meio = _centro_da_area(max(faces, key=lambda x: x[0])[1]) if faces else None
        fora = np.zeros(3) if meio is None else R @ (((c.R @ meio + c.T - T) @ R) * (0.0, 1.0, 1.0))
        return [T + R[:, 0] * s.min(), T + R[:, 0] * s.max()], [(R[:, 2], fora)]
    angulos, k = _angulos(arco), np.cross(arco.x, arco.y)
    trechos = []
    for t in (angulos[:-1] + angulos[1:]) / 2:
        raio = arco.radial(t)
        trechos.append((raio if arco.alto_no_raio else k, arco.fora[0] * raio + arco.fora[1] * k))
    return _pontos_do_arco(arco), trechos


def _angulos(arco: _Arco) -> np.ndarray:
    """Os das pontas das cordas que passam a até `FLECHA` do arco."""
    t0, t1 = arco.pontas
    return np.linspace(t0, t1, 1 + max(2, math.ceil((t1 - t0) / (2 * math.acos(1 - min(1.0, bi.FLECHA / arco.raio))))))


def _pontos_do_arco(arco: _Arco) -> list[np.ndarray]:
    return [arco.centro + arco.raio * arco.radial(t) for t in _angulos(arco)]


def _unitaria(v: np.ndarray) -> np.ndarray:
    return v / max(float(np.linalg.norm(v)), 1e-12)


def _eixos_da_peca(c: _Corpo) -> tuple[np.ndarray, np.ndarray]:
    """(R com as colunas s, u, v, origem) do perfil principal: s ao longo dele, v na altura da seção, a origem no centro da caixa na ponta."""
    lados = c.hi - c.lo
    longo = int(np.argmax(lados))
    outros = [k for k in range(3) if k != longo]
    medidas = _medidas(c)
    pontas = _pontas_do_perfil(c)
    if pontas is not None:                             # AS.2i: os eixos saem das pontas do perfil, e não da caixa do corpo
        es = pontas[1][0] - pontas[0][0]
        es = es / np.linalg.norm(es)
        return _no_sentido(c, es, _unitaria(pontas[0][1] - (pontas[0][1] @ es) * es))
    if (arco := _arco(c)) is not None:                 # o calandrado: a corda e o plano do arco
        meio = sum(arco.pontas) / 2
        return _no_sentido(c, _unitaria(np.cross(np.cross(arco.x, arco.y), arco.radial(meio))), arco.radial(meio) if arco.alto_no_raio else np.cross(arco.x, arco.y))
    es = c.R[:, longo]
    if medidas is not None and abs(medidas[0] - medidas[1]) > 1.0:
        alto = min(outros, key=lambda k: abs(lados[k] - medidas[0]))
    else:                                              # seção de lados iguais: a altura é a direção que o arquivo dá por segundo
        alto = outros[1]
    ev = c.R[:, alto]
    if abs(es[2]) < 0.7:                               # a peça deitada tem v para cima
        if abs(ev[2]) < 0.5 and medidas is None:
            alto = next(k for k in outros if k != alto)
            ev = c.R[:, alto]
    return _no_sentido(c, es, ev)


def _no_sentido(c: _Corpo, es: np.ndarray, ev: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(R, origem) com o sentido de sempre: a altura para cima e o eixo para +x, ou para cima na peça em pé."""
    if abs(es[2]) < 0.7:
        ev = ev if ev[2] > 0 or abs(ev[2]) < 1e-6 else -ev
        es = es if (es[0], es[1]) > (1e-6, 0.0) or abs(es[0]) <= 1e-6 and es[1] > 0 else -es
    elif es[2] < 0:
        es = -es
    eu = np.cross(ev, es)
    R = np.column_stack([es, eu, ev])
    q = c.pontos @ R
    return R, R @ np.array([q[:, 0].min(), (q[:, 1].min() + q[:, 1].max()) / 2, (q[:, 2].min() + q[:, 2].max()) / 2])


def _giros(vertical: bool):
    """As outras leituras da mesma peça: o pilar girado 180° em torno do eixo; a viga lida da outra ponta."""
    return (np.eye(3), np.diag([1.0, -1.0, -1.0])) if vertical else (np.eye(3), np.diag([-1.0, -1.0, 1.0]))


@dataclass
class _Forma:
    peca: pd.PecaDetalhada
    nuvem: np.ndarray
    furos: np.ndarray

    def __post_init__(self) -> None:
        self.lados = np.ptp(self.nuvem, axis=0) if self.nuvem is not None else None


def _nuvem(partes, R=None, T=None) -> np.ndarray:
    pts = np.array([p for x in partes for f in x.faces for p in f], float)
    return pts if R is None else (pts - T) @ R


def _iguais(a: np.ndarray, b: np.ndarray) -> bool:
    if len(a) != len(b):
        return False
    from scipy.spatial import cKDTree
    return bool(cKDTree(a).query(b)[0].max() < 1.0 and cKDTree(b).query(a)[0].max() < 1.0)


def _juntar_iguais(marca: str, elemento: str, partes, R, T, formas: dict, soldas=(), nome: str = "") -> pd.LugarDaPeca:
    """Põe a peça no lugar dela: na forma que já existe com a mesma geometria ou numa nova."""
    from estructo.aco.pecas_exatas import nos_mesmos_eixos
    resumo = (marca, elemento, tuple(sorted(Counter((x.tipo, x.nome, x.marca, x.aco) for x in partes).items())))
    nuvem = _nuvem(partes)
    furos = np.array([f[:7] for x in partes for f in x.furos], float).reshape(-1, 7)
    meio, lados = (nuvem.min(0) + nuvem.max(0)) / 2, np.ptp(nuvem, axis=0)
    for f in formas[resumo]:
        if (np.abs(f.lados - lados) > 2.0).any():            # os giros não mudam a caixa, e cada ponto tem o par a menos de 1 mm
            continue
        for G in _giros(elemento == pd.PILAR):
            for T0 in (np.zeros(3), meio - G @ ((f.nuvem.min(0) + f.nuvem.max(0)) / 2)):
                if _iguais(f.nuvem @ G.T + T0, nuvem) and nos_mesmos_eixos(np.hstack([f.furos[:, :3] @ G.T + T0, f.furos[:, 3:6] @ G.T, f.furos[:, 6:]]), furos):
                    lugar = _lugar(R @ G, R @ T0 + T)
                    f.peca.lugares.append(lugar)
                    return lugar
    lugar = _lugar(R, T)
    formas[resumo].append(_Forma(pd.PecaDetalhada(marca, elemento, partes, [lugar], list(soldas), nome), nuvem, furos))
    return lugar


def _lugar(R, T) -> pd.LugarDaPeca:
    return pd.LugarDaPeca(tuple(np.round(T, 2).tolist()), tuple(np.round(R[:, 0], 7).tolist()), tuple(np.round(R[:, 1], 7).tolist()))


@dataclass
class EstruturaLida:
    detalhamento: pd.DetalhamentoMetalico
    pilares: list                    # [(lugar, perfil, marca)]
    vigas: list                      # [(lugar, perfil, marca, [pontos do eixo no topo, em mm])]
    avisos: list
    avisos_da_leitura: list = field(default_factory=list)      # os que vêm depois dos das marcas
    niveis: list = field(default_factory=list)                 # [(nome, cota em mm)], os pavimentos do arquivo
    barras: list = field(default_factory=list)                 # AS.2i: [`barras_do_ifc.BarraLida`]
    perfis: list = field(default_factory=list)                 # os perfis que o catálogo não tem, como `biblioteca.PerfilProprio`
    do_tekla: bool = False                                     # AS.2y: as marcas saem pela função das peças


def ler(caminho: str) -> EstruturaLida:
    return dar_marcas(ler_sem_marcas(caminho))


def copiar(lida: EstruturaLida) -> EstruturaLida:
    """Outra leitura com as peças, as partes e os lugares próprios; as faces, que ninguém muda, são as mesmas."""
    lugares: dict[int, pd.LugarDaPeca] = {}

    def lugar(x):
        return lugares.setdefault(id(x), replace(x))
    d = replace(lida.detalhamento, pecas=[replace(p, partes=[replace(x) for x in p.partes], lugares=[lugar(x) for x in p.lugares]) for p in lida.detalhamento.pecas],
                parafusos=[replace(b, lugares=list(b.lugares)) for b in lida.detalhamento.parafusos])
    return EstruturaLida(d, [(lugar(a), *x) for a, *x in lida.pilares], [(lugar(a), *x) for a, *x in lida.vigas], list(lida.avisos), list(lida.avisos_da_leitura), list(lida.niveis),
                          [replace(x, lugar=lugar(x.lugar)) for x in lida.barras], list(lida.perfis), lida.do_tekla)


def dar_marcas(crua: EstruturaLida, antes: pd.DetalhamentoMetalico | None = None, reservadas=()) -> EstruturaLida:
    """A leitura com as marcas do arquivo, sem o prefixo comum, e as do programa onde elas faltam ou se repetem. `antes`: o detalhamento da
    revisão anterior, de que saem as marcas que o programa já tinha dado (AS.2d, D-3970); `reservadas`: as das outras peças do edifício.
    A do Tekla sai com os códigos pela função da peça (AS.2y, D-4583); a obra lida antes disso fica com as do arquivo."""
    from estructo.aco import marcas_por_funcao as mpf
    from estructo.aco.pecas_exatas import separar_marcas
    pela_funcao = crua.do_tekla if antes is None else bool(antes.codigos)
    revisada = antes
    if pela_funcao and antes is not None:
        antes = mpf.como_no_arquivo(antes)
    lida = copiar(crua)
    d = lida.detalhamento
    d.prefixo = _prefixo([p.marca for p in d.pecas if p.elemento in (pd.PILAR, pd.VIGA)])
    if antes is not None and (not antes.prefixo or any(p.marca.startswith(antes.prefixo) for p in d.pecas)):
        d.prefixo = antes.prefixo                        # a marca não muda porque chegou uma peça de outro prefixo
    for p in d.pecas:
        p.marca = p.marca.removeprefix(d.prefixo)
        for x in p.partes:
            x.marca = x.marca.removeprefix(d.prefixo)
    d.pecas.sort(key=lambda p: (pd.ELEMENTOS.index(p.elemento), _natural(p.marca)))
    sem, repetidas = separar_marcas(d, antes, reservadas)
    if sem:
        lida.avisos.append(f"{sem} peça(s) sem marca no arquivo receberam uma do programa.")
    if repetidas:
        lida.avisos.append("peças diferentes com a mesma marca no arquivo, agora com uma letra no fim: " + ", ".join(repetidas) + ".")
    lida.avisos += lida.avisos_da_leitura
    lida.pilares = [(a, b, m.removeprefix(d.prefixo)) for a, b, m in lida.pilares]
    lida.vigas = [(a, b, m.removeprefix(d.prefixo), e) for a, b, m, e in lida.vigas]
    lida.barras = [replace(x, marca=x.marca.removeprefix(d.prefixo)) for x in lida.barras]
    if pela_funcao:
        mpf.dar(d, revisada, reservadas)
        do_lugar = {id(x): p.marca for p in d.pecas for x in p.lugares}
        lida.pilares = [(a, b, do_lugar.get(id(a), m)) for a, b, m in lida.pilares]
        lida.vigas = [(a, b, do_lugar.get(id(a), m), e) for a, b, m, e in lida.vigas]
        lida.barras = [replace(x, marca=do_lugar.get(id(x.lugar), x.marca)) for x in lida.barras]
    return lida


def ler_sem_marcas(caminho: str) -> EstruturaLida:
    """As peças com as marcas inteiras, como estão no arquivo."""
    perdidos, niveis = [], []
    tekla = _DoTekla()
    corpos = _corpos(caminho, perdidos, niveis, tekla)
    if not any(_e_perfil(c) and not DE_CONCRETO.match(c.prop(ACO)) for c in corpos):
        raise ErroIFCMetalico(SEM_PERFIL)
    formas: dict = defaultdict(list)
    parafusos: dict = defaultdict(list)
    for q in tekla.parafusos:
        forma = tuple(tuple(map(tuple, (np.round(f, 2) + 0.0).tolist())) for f in q.faces)
        parafusos[(_polegada(q.diametro), _polegadas_do_comprimento(q.comprimento), forma, tk.aco(q.classe) if not q.classe.upper().startswith("A") else f"ASTM {q.classe}")].append(
            tuple(np.round(q.lugar, 6).tolist()))
    soldas_de: dict[str, list] = defaultdict(list)            # pela primeira das duas peças, para cada solda entrar uma vez
    for x in tekla.soldas:
        soldas_de[x.a].append(x)
    porcas, blocos, resto, outros, de_fora = [], [], [], [], []
    for c in corpos:
        aco = str(c.prop(ACO) or "")
        if DE_CONCRETO.match(aco) and not c.conjunto:
            blocos.append(c)                                 # a laje de steel deck vem como IfcBeam
            continue
        if c.do_advance and c.classe == "IfcBuildingElementProxy" and not (c.conjunto or c.peca or DE_ACO.match(aco)) and min(c.hi - c.lo) > REFERENCIA:
            de_fora.append(c)
            continue
        m = re.match(r"^\s*BOLT\s*\((\w*)\)\s*([\d.]+)\s*[Xx]\s*([\d.]+)", c.nome)
        if m and float(m.group(2)) > 0:
            forma = tuple(tuple(map(tuple, (np.round(f, 2) + 0.0).tolist())) for f in c.faces)            # a porca muda de lugar com a pega
            parafusos[(_polegada(float(m.group(2))), _polegadas_do_comprimento(float(m.group(3))), forma, "")].append(
                (*np.round(c.T, 2).tolist(), *np.round(c.R[:, 2], 6).tolist(), *np.round(c.R[:, 0], 6).tolist()))
        elif m or c.classe == "Porca":
            porcas.append(c)
        elif _barra_redonda(c):
            _chumbador(c, formas)
        elif c.classe in FIXADORES:
            outros.append(c.nome or c.classe)                # nem parafuso conhecido nem chapa
        elif c.classe in ("IfcPlate", "IfcFooting", "IfcSlab") and not c.conjunto and min(c.hi - c.lo) > 40.0 and not DE_ACO.match(aco):
            blocos.append(c)
        else:
            resto.append(c)
    pilares, vigas, barras, avisos, fora, proprios = [], [], [], [], Counter(), {}
    prontas: dict = {}

    def parte(c, R, T):
        """Os corpos de mesma forma no arquivo, na mesma posição da peça, dividem as faces."""
        chave = (id(c.faces), c.nome, c.peca, c.prop(ACO), tuple((*(np.round(p, 1) + 0.0).tolist(), d) for p, _n, d, _t in c.furos), *(np.round(c.R.T @ R, 6) + 0.0).ravel().tolist(), *(np.round((c.T - T) @ R, 2) + 0.0).tolist())
        if chave not in prontas:
            prontas[chave] = _parte(c, R, T)
        return replace(prontas[chave])
    grupos, soltos = [], 0
    for g in _conjuntos(resto):
        partidos = [g]
        if tekla.ativo and len(g) > 1:
            g.sort(key=lambda c: (not _e_perfil(c), -max(c.hi - c.lo)))
            partidos = tk.separar_parafusadas(g, [x for c in g for x in soldas_de.get(c.guid, ())], resto)
        soltos += len(partidos) > 1
        # o grupo da peça principal é o conjunto do arquivo; se nenhum tem mais de uma peça, não sobra conjunto
        sobra = any(len(q) > 1 for q in partidos)
        grupos += [(q, len(partidos) > 1 and (k > 0 or not sobra)) for k, q in enumerate(partidos)]
    for g, solto in grupos:
        perfis = sorted((c for c in g if _e_perfil(c)), key=lambda c: -max(c.hi - c.lo))
        if perfis:
            principal = perfis[0]
            R, T = _eixos_da_peca(principal)
            deitado = abs(R[2, 0])
            nome = perfil_do_catalogo(principal.secao)
            forma_i = nome and pf.perfil(nome).forma in ("I", "T")
            em_pe = abs(R[2, 2]) > LIMITE_DO_MODELO         # a viga do modelo tem a alma de prumo; a deitada é barra (AS.2i)
            elemento = pd.PILAR if forma_i and deitado > LIMITE_DO_MODELO else pd.VIGA if forma_i and em_pe and deitado < 1 - LIMITE_DO_MODELO else \
                pd.ESCADA if len(perfis) > 6 else pd.AVULSA
        else:
            principal, elemento, nome = g[0], pd.AVULSA, ""
            R, T = principal.R, principal.T
        partes = []
        ordem = sorted(g, key=lambda c: (c is not principal, not _e_perfil(c), c.nome, c.peca))
        for c in ordem:
            x = parte(c, R, T)
            if _e_perfil(c):
                x.tipo, x.nome = pd.PERFIL, perfil_do_catalogo(c.secao) or c.secao
            else:
                lados = sorted(c.hi - c.lo)
                x.espessura = _espessura(c, lados)
                x.nome = f"Ch {_n(lados[2])} × {_n(lados[1])} × {_n(x.espessura)}"
            partes.append(x)
        marca = not solto and principal.conjunto or principal.peca
        cordoes = [x for c in g for x in soldas_de.get(c.guid, ())]
        lugar = _juntar_iguais(marca, elemento, partes, R, T, formas,
                               tk.das_pecas(cordoes, {c.guid: k for k, c in enumerate(ordem)}, lambda k, ordem=ordem: round(_volume(ordem[k]))) if cordoes else (), tk.titulo(principal.nome) if tekla.ativo else "")
        if elemento == pd.PILAR:
            pilares.append((lugar, nome, marca))
        elif elemento == pd.VIGA:
            vigas.append((lugar, nome, marca, _eixo_no_topo(perfis, nome)))
        elif perfis and (novas := _barras(g, perfis, R, T, marca, lugar, proprios)):
            barras += novas
            fora.update(c.secao for c in perfis if not (perfil_do_catalogo(c.secao) or bi.perfil_do_nome(c.secao)))
        elif perfis and not nome:
            fora[principal.secao] += 1
    for tipo, lista in ((pd.PORCA, porcas), (None, blocos)):
        for c in lista:
            R, T = c.R, c.T
            x = _parte(c, R, T)
            lados = sorted(c.hi - c.lo)
            x.tipo = tipo or (pd.GROUT if lados[0] <= 80.0 and lados[2] < 2000.0 else pd.CONCRETO)
            x.nome = f"{_n(lados[2])} × {_n(lados[1])} × {_n(lados[0])}"
            x.aco = ""
            _juntar_iguais("", pd.AVULSA, [x], R, T, formas)
    pecas = [f.peca for fs in formas.values() for f in fs]
    d = pd.DetalhamentoMetalico(pecas=pecas, parafusos=[
        pd.ParafusoDetalhado(a, b, *([classe] if classe else ()), lugares=v, faces=[list(f) for f in forma]) for (a, b, forma, classe), v in sorted(parafusos.items())])
    if fora:
        avisos.append("perfis fora do catálogo, que saem só no detalhamento, sem peça no modelo: " +
                      ", ".join(f"{n} ({k})" for n, k in sorted(fora.items())) + ".")
    depois: list = []
    grossas = sum(1 for c in blocos if not str(c.prop(ACO) or "").strip())
    if grossas:
        depois.append(f"{grossas} chapa(s) com mais de 40 mm, sem marca nem material, foram lidas como concreto ou grout; confira.")
    if tekla.sem_parede:
        depois.append(f"{tekla.sem_parede} furo(s) de parafuso não caem em parede nenhuma; confira as ligações no arquivo.")
    if soltos:
        depois.append(f"{soltos} conjunto(s) do arquivo têm peças parafusadas, como as mãos francesas: cada uma saiu como peça solta, sem a solda que o arquivo punha "
                      "na mesma junta.")
    if outros:
        depois.append(f"{len(outros)} fixador(es) com nome que o programa não reconhece ficaram de fora ({', '.join(list(dict.fromkeys(outros))[:3])}).")
    if de_fora:
        depois.append(f"{len(de_fora)} objeto(s) genérico(s) sem marca nem aço, como o concreto de referência, ficaram de fora.")
    if perdidos:
        depois.append(f"{len(perdidos)} corpo(s) sem geometria legível ficaram de fora ({', '.join(list(dict.fromkeys(perdidos))[:3])}).")
    return EstruturaLida(d, pilares, vigas, avisos, depois, niveis, barras, list(proprios.values()), tekla.ativo)


def _barras(g: list[_Corpo], perfis: list[_Corpo], R, T, marca: str, lugar, proprios: dict) -> list[bi.BarraLida]:
    """AS.2i e AS.2m: os perfis da peça que não é pilar nem viga, cada um uma barra. Fica de fora o curto, que é ligação, a não ser o que continua outro
    igual a ele (D-4167), e o de perfil que nem o nome dele descreve. `R` e `T`: os eixos de `perfis[0]`."""
    saida, com_eixo = [], []
    P, origem = lugar.R, np.array(lugar.origem, float)       # nos eixos da peça, que são os da igual a ela
    for c in perfis:
        nome = perfil_do_catalogo(c.secao)
        proprio = None if nome else bi.perfil_do_nome(c.secao)
        if not (nome or proprio):
            continue
        eixo, trechos = _eixo_do_perfil(c, *((R, T) if c is perfis[0] else _eixos_da_peca(c)))
        massa = (pf.perfil(nome) if nome else bb.perfil(proprio)).massa
        comprimento, maior = sum(float(np.linalg.norm(b - a)) for a, b in pairwise(eixo)), max(_medidas(c))
        if comprimento < maior or _volume(c) * ACO_KG_MM3 < bi.CHEIA * massa * comprimento / 1000.0:
            continue
        if proprio is not None:
            nome = proprios.setdefault(proprio.nome, replace(proprio)).nome
        com_eixo.append((c, eixo))
        saida.append(bi.BarraLida(lugar, nome, marca, bi.funcao(c.nome), [tuple(np.round((q - origem) @ P, 2).tolist()) for q in eixo],
                                  [tuple(tuple(np.round(v @ P, 4).tolist()) for v in t) for t in trechos], curta=comprimento < bi.CURTA * maior))
    if all(x.curta for x in saida) and len(saida) < 2:
        return []
    chapas = [c for c in g if not _e_perfil(c)]
    if sum(_peso(c)[0] for c in chapas) > bi.SO_LIGACAO * sum(_peso(c)[0] for c in perfis):
        usados = {id(c) for c, _eixo in com_eixo}
        saida[0].chapas = [pc.ChapaLida(x.kn, tuple(((x.centro - origem) @ P).tolist()), [tuple(((q - origem) @ P).tolist()) for q in x.apoios], x.cobre, x.solta)
                           for x in pc.ler(chapas, com_eixo, [c for c in perfis if id(c) not in usados], _encostam, _peso)]
    return saida


def _peso(c: _Corpo) -> tuple[float, np.ndarray]:
    """(kN, centro no edifício). O concreto do degrau em bandeja tem o peso dele; o resto é aço."""
    volume, centro = _solido(c)
    return volume * (pc.CONCRETO if DE_CONCRETO.match(str(c.prop(ACO) or "")) else pc.ACO), c.R @ centro + c.T


def _volume(c: _Corpo) -> float:
    """mm³"""
    return _solido(c)[0]


def _solido(c: _Corpo) -> tuple[float, np.ndarray]:
    """(volume em mm³, centro nos eixos do corpo), pelo teorema da divergência."""
    a = np.vstack(c.faces)
    b = np.vstack([np.roll(f, -1, 0) for f in c.faces])
    quantos = [len(f) for f in c.faces]
    o = np.repeat([f[0] for f in c.faces], quantos, axis=0)
    v = (o * np.cross(a - o, b - o)).sum(1)                  # seis vezes o do tetraedro de cada triângulo com a origem
    total = float(v.sum())
    return abs(total) / 6, (v @ (o + a + b)) / (4 * total) if abs(total) > 1e-9 else (c.lo + c.hi) / 2


def _espessura(c: _Corpo, lados) -> float:
    """A do nome («PLATE 720x600x38») quando fecha com a medida; a chapa dobrada só tem a do nome."""
    m = re.search(r"([\d.]+)\s*[xX×]\s*([\d.]+)\s*[xX×]\s*([\d.]+)\s*$", c.nome)
    dita = min(float(q) for q in m.groups()) if m else 0.0
    if not dita:
        return round(min(lados[0], _entre_faces(c)), 1)
    return round(lados[0], 1) if abs(dita - lados[0]) < 1.0 else dita


def _entre_faces(c: _Corpo) -> float:
    """mm da maior face à maior das que estão de costas para ela: a espessura também da chapa dobrada."""
    normais = [_normal(f - f[0]) for f in c.faces]
    areas = [float(np.linalg.norm(a)) for a in normais]
    maior = max(range(len(areas)), key=areas.__getitem__)
    n = normais[maior] / areas[maior]
    atras = [(area, float((c.faces[maior][0] - f[0]) @ n)) for f, a, area in zip(c.faces, normais, areas) if a @ n < -0.999 * area < 0.0]
    return max((x for x in atras if x[1] > 0.5), default=(0.0, math.inf))[1]


def _n(v: float) -> str:
    v = round(v, 1)
    return f"{v:.0f}" if abs(v - round(v)) < 0.06 else f"{v:.1f}".replace(".", ",")


def _natural(marca: str) -> tuple:
    return tuple(int(x) if x.isdigit() else x for x in re.split(r"(\d+)", marca) if x != "") and tuple(
        (0, int(x), "") if x.isdigit() else (1, 0, x) for x in re.split(r"(\d+)", marca) if x)


def _prefixo(marcas) -> str:
    """O que todas as marcas têm em comum, até o último traço."""
    if len(marcas) < 2:
        return ""
    comum = marcas[0]
    for m in marcas[1:]:
        while not m.startswith(comum):
            comum = comum[:-1]
    return comum[:comum.rfind("-") + 1]


def _polegada(d: float) -> str:
    """O ø comercial mais perto: o arquivo métrico arredonda (24 mm é 1", 30 mm é 1 1/4")."""
    return POLEGADAS[min(POLEGADAS, key=lambda k: (abs(k - d), k))]


def _polegadas_do_comprimento(mm: float) -> str:
    quartos = round(mm / 25.4 * 4)
    a, b = divmod(quartos, 4)
    return " ".join(x for x in (str(a) if a else "", {0: "", 1: "1/4", 2: "1/2", 3: "3/4"}[b]) if x) + '"'


def _eixo_no_topo(perfis, nome: str) -> list:
    """O eixo da viga no topo da mesa: uma reta por trecho do mesmo perfil, na ordem, com os cantos no encontro delas. A viga curva em planta tem um
    ponto por corda, como a barra calandrada (D-4162)."""
    base = perfil_do_catalogo(perfis[0].secao)
    trechos = []
    for c in perfis:
        if perfil_do_catalogo(c.secao) != base or max(c.hi - c.lo) < 0.15 * max(perfis[0].hi - perfis[0].lo):
            continue
        R, T = _eixos_da_peca(c)
        if abs(R[2, 0]) > 0.1:
            continue
        if (arco := _arco(c)) is not None and not arco.alto_no_raio and abs(np.cross(arco.x, arco.y)[2]) > LIMITE_DO_MODELO:
            cima = np.cross(arco.x, arco.y)
            trechos.append([p + cima * math.copysign(_medidas(c)[0] / 2, cima[2]) for p in _pontos_do_arco(arco)])
            continue
        q = (c.pontos - T) @ R
        alto = q[:, 2].max()
        trechos.append([T + R @ np.array([0.0, 0.0, alto]), T + R @ np.array([q[:, 0].max(), 0.0, alto])])
    linha = list(trechos[0])
    faltam = trechos[1:]
    while faltam:
        novo = faltam.pop(min(range(len(faltam)), key=lambda k: min(np.linalg.norm(p - q) for p in faltam[k][::len(faltam[k]) - 1] for q in (linha[0], linha[-1]))))
        # o trecho entra na ponta mais perto dele, se for continuação e não um pedaço ao lado
        op = min(((float(np.linalg.norm(linha[i] - r[0])), i, r) for i in (0, -1) for r in (novo, novo[::-1])), key=lambda x: x[0])
        if op[0] < 120.0:                            # continuação; o pedaço ao lado fica fora
            linha[op[1]] = (linha[op[1]] + op[2][0]) / 2
            linha = op[2][:0:-1] + linha if op[1] == 0 else linha + op[2][1:]
    return linha


# --- o edifício -------------------------------------------------------------------------------------------------------
def edificio(caminho: str, nome: str = "", nivel: float = 0.0, nomes_dos_niveis: dict | None = None, eixos=()):
    """(Edifício, avisos): os pilares, as vigas, os níveis e o detalhamento da estrutura do arquivo. `nivel`: a cota (m) do zero do arquivo.

    `nomes_dos_niveis`: {cota em m: nome}, que vale antes do nome do arquivo; `eixos`: [(nome, ponto, ponto)] em m."""
    return montar(ler(caminho), nome, nivel, nomes_dos_niveis, eixos)


def montar(lida: EstruturaLida, nome: str = "", nivel: float = 0.0, nomes_dos_niveis: dict | None = None, eixos=(), niveis=()):
    """O edifício da estrutura lida, que passa a ser dele. `niveis`: os pavimentos da revisão anterior, que ficam com o id e o nome."""
    from estructo.modelo import Edificio
    from estructo.modelo import pre_moldado as pm
    d, nomes = lida.detalhamento, {round(k, 2): v for k, v in (nomes_dos_niveis or {}).items()}
    subir, d.subiu = np.array([0.0, 0.0, nivel * 1000.0]), nivel
    for p in d.pecas:
        for x in p.lugares:
            x.origem = tuple(np.round(np.array(x.origem) + subir, 2).tolist())
    for q in d.parafusos:
        q.lugares = [(*np.round(np.array(x[:3]) + subir, 2).tolist(), *x[3:]) for x in q.lugares]
    vigas = [(a, b, m, [p + subir for p in e]) for a, b, m, e in lida.vigas]
    pes_dos_pilares = np.array([x.origem for x, _p, _m in lida.pilares], float).reshape(-1, 3)
    altos = np.array([_topo_do_pilar(d, x) for x, _p, _m in lida.pilares], float)
    do_nivel, chegadas = _alturas_dos_niveis([ev for *_x, ev in vigas], pes_dos_pilares, altos)
    # os níveis: o topo das vigas, e o pé dos pilares
    pes = _agrupar(_pes_da_base(pes_dos_pilares, altos, [ev for *_x, ev in vigas]), 200.0)
    topos = _agrupar([round(z) for z in do_nivel], 60.0)
    topos.update({z: n for z, n in _agrupar([round(z) for z in chegadas], 60.0).items() if all(abs(z - t) > PE_NO_NIVEL for t in topos)})
    if not topos:                                            # só pilares: o nível é o topo deles
        topos = _agrupar([round(z) for z in altos], 200.0)
    e = Edificio(nome or "Estrutura metálica", tipo_estrutura=pm.METALICA)
    # a base é o pé mais baixo de vários dos que não estão em cima de outra peça: um poço com poucos não a leva para baixo (D-3977)
    base = _pe_do_bloco(d, min((z for z, n in pes.items() if 4 * n >= max(pes.values())), default=0.0))
    cotas = sorted({base / 1000.0, *(t / 1000.0 for t in topos if t / 1000.0 > base / 1000.0 + 0.3)})
    cotas = [round(z, 3) for z in cotas]
    e.pavimentos, do_arquivo = _pavimentos(cotas, {**_nomes_do_arquivo(cotas, [(n, z / 1000.0 + nivel) for n, z in lida.niveis if n not in nomes.values()]), **nomes}, niveis)
    from estructo.modelo.elementos import Eixo
    e.eixos = [Eixo(n, pontos=[tuple(a), tuple(b)]) for n, a, b in eixos]
    por_cota = [(p.cota * 1000.0, p) for p in do_arquivo]
    n = 0
    for lugar, perfil, marca in sorted(lida.pilares, key=lambda x: (_natural(x[2]), x[0].origem)):
        n += 1
        morre = _nivel_do_topo([z for z, _p in por_cota], _topo_do_pilar(d, lugar))
        if len(do_arquivo) < 2:
            break
        # vai até o nível do topo dele, passando pelos do meio, e sai do nível em que o pé está (D-3977)
        if _emendado(lugar.origem, pes_dos_pilares, altos):              # nasce onde o de baixo morre
            nasce = _nivel_do_topo([z for z, _p in por_cota], lugar.origem[2])
        else:
            nasce = max((k for k, (z, _p) in enumerate(por_cota) if k == 0 or z < lugar.origem[2] + PE_NO_NIVEL), default=0)
        nasce = min(nasce, morre - 1)
        p = el.Pilar(nome=f"P{n}", x=round(lugar.origem[0] / 1000, 4), y=round(lugar.origem[1] / 1000, 4),
                     angulo=round(math.atan2(lugar.eu[1], lugar.eu[0]), 6), nasce_pavimento_id=do_arquivo[nasce].id, morre_pavimento_id=do_arquivo[morre].id)
        p.lances = _lances(e, p, perfil)
        e.pilares.append(p)
        lugar.elemento_id = p.id
    eixos_dos_pilares = np.array([[p.x * 1000, p.y * 1000] for p in e.pilares]).reshape(-1, 2)
    retas = [[np.array(p[:2]) for p in ev] for *_x, ev in vigas]
    conta: Counter = Counter()
    for k, (lugar, perfil, marca, eixo) in sorted(enumerate(vigas), key=lambda x: (_natural(x[1][2]), x[0])):
        z, topo = do_nivel[k], float(eixo[0][2])
        pav = min(do_arquivo[1:] or do_arquivo, key=lambda p: abs(p.cota * 1000 - z))
        pontos = _ate_o_no(retas[k], eixos_dos_pilares, [r for j, r in enumerate(retas) if j != k and abs(do_nivel[j] - z) < 700.0])
        conta[pav.id] += 1
        v = el.Viga(nome=f"V{conta[pav.id]}", perfil=perfil, pontos=[(round(float(a) / 1000, 4), round(float(b) / 1000, 4)) for a, b in pontos],
                    dfs=round(pav.cota - topo / 1000, 4) + 0.0)
        if abs(float(eixo[-1][2] - eixo[0][2])) > INCLINADA:
            v.dfs, v.dfs_fim = (round(pav.cota - q / 1000, 4) + 0.0 for q in _alturas(eixo, pontos))
        pav.vigas.append(v)
        lugar.elemento_id = v.id
    for pav in e.pavimentos:
        _juntar_nos(pav.vigas)
    no_ar = _apoiar(e, do_arquivo, {x.elemento_id: x.origem[2] / 1000.0 for x, _p, _m in lida.pilares})
    bb.acrescentar(lida.perfis)
    avisos = [*lida.avisos, *([no_ar] if no_ar else []), *bi.criar(e, lida.barras)]
    d.peso_das_chapas, d.leitura_do_peso = pc.registro(e.barras_metalicas), pc.SOLTA_DIVIDIDA
    if peso := pc.aviso(d, d.peso_das_chapas):
        avisos.append(peso)
    d.assinaturas = {i: pd.assinatura(e, x) for i, x in pd.elementos(e).items()}
    e.detalhamentos_metalicos = [d]
    return e, avisos


INCLINADA, PE_NO_NIVEL = 5.0, 300.0      # mm: o desnível de uma ponta à outra; do pé do pilar ao nível de que ele nasce
TOPO_NO_NIVEL = 700.0                    # mm: do topo do pilar ao nível a que ele chega
PE_ACIMA = 0.50                          # m: do pé do pilar, com o calço e a chapa de base, ao nível de baixo em que está o apoio dele
PE_ABAIXO = 0.30                         # m: do fundo da viga ao pé do pilar preso no lado dela
NOME_DO_NIVEL = 0.10                     # m: do pavimento do arquivo ao topo das vigas ou dos blocos que levam o nome dele
MESMO_NIVEL, NIVEL_QUE_ANDOU = 0.06, 0.30          # m: até o primeiro a cota fica; até o segundo o pavimento é o mesmo, com a cota nova


def _lances(e, p, perfil: str) -> list:
    ids = [x.id for x in e.pavimentos]
    return [el.LancePilar(i, perfil=perfil) for i in ids[ids.index(p.nasce_pavimento_id) + 1:ids.index(p.morre_pavimento_id) + 1]]


def _apoiar(e, do_arquivo, pes: dict[str, float]) -> str:
    """D-3977: o que segura cada pilar que nasce acima da base, outro pilar ou uma viga, no nível do pé, no de baixo ou, preso no lado da viga, num de
    cima (D-4165). O que não tem nenhum dos dois no arquivo continua no solo, e a consistência pede a fundação dele (C-05). Na base a fundação já existe, e por isso o que tem o pé bem acima dela sai no aviso devolvido."""
    from estructo.modelo import consistencia_planta as cp
    solo, viga, _laje, pilar = el.APOIOS_PILAR
    lugar = {p.id: k for k, p in enumerate(do_arquivo)}
    for p in sorted(e.pilares, key=lambda p: lugar[p.nasce_pavimento_id]):
        k = lugar[p.nasce_pavimento_id]
        era = p.nasce_pavimento_id, p.lances
        # no nível do pé, no de baixo se o pé está logo acima dele, ou num de cima, preso no lado da viga (D-4165)
        embaixo = [] if k == 0 else [k, k - 1] if pes[p.id] - do_arquivo[k - 1].cota <= PE_ACIMA else [k]
        # o pé na base é do solo; bem acima dela, só a viga de cima o segura
        acima = range(k + 1, lugar[p.morre_pavimento_id]) if k or pes[p.id] - do_arquivo[0].cota > PE_ACIMA else ()
        for j in (*embaixo, *acima):
            if j != k:
                p.nasce_pavimento_id = do_arquivo[j].id
                p.lances = _lances(e, p, p.lances[0].perfil)
            p.nasce_em = pilar
            if j == 0:
                p.nasce_em = solo
            elif j > k or not cp.apoio_do_pilar(e, p):
                p.nasce_em = viga if _na_viga(cp, e, p, do_arquivo[j], pes[p.id], j > k) else ""
            if p.nasce_em:
                break
        if not p.nasce_em:
            (p.nasce_pavimento_id, p.lances), p.nasce_em = era, solo
    no_ar = [f"{p.nome} ({pes[p.id] - do_arquivo[0].cota:.2f} m)".replace(".", ",") for p in e.pilares
             if p.nasce_em == solo and p.nasce_pavimento_id == do_arquivo[0].id and pes[p.id] - do_arquivo[0].cota > PE_ACIMA]
    return f"Pilares com o pé bem acima da base e nada embaixo no arquivo, postos na fundação: {', '.join(no_ar[:12])}" \
           f"{f' e mais {len(no_ar) - 12}' if len(no_ar) > 12 else ''}. Confira a cota da fundação ou o apoio deles." if no_ar else ""


def _na_viga(cp, e, p, pav, pe: float, acima: bool) -> bool:
    """Uma viga do nível recebe o pilar de pé na cota `pe` (m): embaixo dele ou, a única que vale no nível `acima` do pé, ao lado, com o pé à altura
    dela ou pouco abaixo (D-4165)."""
    p.nasce_em, c = el.APOIOS_PILAR[1], (p.x, p.y)
    for v in cp.base_do_pilar(e, p, pav):
        embaixo = min(pg.distancia_ponto_segmento(c, a, b) for a, b in pairwise(v.pontos)) <= v.b / 2 + cp.TOL_CONTATO
        if embaixo and not acima or not embaixo and -PE_ABAIXO <= pe - (topo_da_viga(v, pav.cota, c) - v.h) <= v.h + cp.TOL_CONTATO:
            return True
    return False


def _emendado(pe, pes: np.ndarray, altos: np.ndarray) -> bool:
    """O pé está no topo de outro pilar."""
    return bool(((np.abs(altos - pe[2]) < 100.0) & (np.hypot(*(pes[:, :2] - pe[:2]).T) < 300.0)).any())


def _pes_da_base(pes: np.ndarray, altos: np.ndarray, eixos) -> list[int]:
    """mm: os pés que não estão em cima de outro pilar nem do meio de uma viga; se todos estiverem, todos."""
    trechos = np.array([q for e in eixos for q in pairwise(e)], float).reshape(-1, 2, 3)
    a, v = trechos[:, 0], trechos[:, 1] - trechos[:, 0]
    n = np.maximum(np.hypot(v[:, 0], v[:, 1]), 1e-9)

    def na_viga(pe) -> bool:
        q = pe - a
        s = (q[:, 0] * v[:, 0] + q[:, 1] * v[:, 1]) / n
        fora = np.abs(q[:, 0] * v[:, 1] - q[:, 1] * v[:, 0]) / n
        acima = q[:, 2] - v[:, 2] * s / n
        return bool(((s > 50.0) & (s < n - 50.0) & (fora < FORA_DO_NO) & (acima > -50.0) & (acima < 1000.0 * PE_ACIMA)).any())
    return [round(p[2]) for p in pes if not _emendado(p, pes, altos) and not na_viga(p)] or [round(p[2]) for p in pes]


def _nivel_do_topo(cotas, alto: float) -> int:
    """O índice do nível a que chega o pilar com o topo em `alto` (mm): o mais alto junto do topo ou, sem nível ali, o mais alto que ele alcança."""
    return max((k for k, z in enumerate(cotas) if abs(z - alto) <= PE_NO_NIVEL), default=None) or \
        max((k for k, z in enumerate(cotas) if z < alto + TOPO_NO_NIVEL), default=0) or len(cotas) - 1


def _alturas_dos_niveis(eixos, pes: np.ndarray, altos: np.ndarray) -> tuple[list[float], list[float]]:
    """mm: a altura que põe cada viga num nível, e as das pontas de cima das inclinadas que chegam a um pilar (o lado alto da água, que tem nível
    próprio). A inclinada fica no nível da ponta de baixo, e a horizontal que trava as pontas de cima fora dos pilares (a cumeeira) vai com ela."""
    def no_pilar(p) -> bool:
        return bool(((np.hypot(*(pes[:, :2] - p[:2]).T) < ALCANCE_DO_NO / 2) & (pes[:, 2] < p[2] - TOPO_NO_NIVEL) & (altos > p[2] - TOPO_NO_NIVEL)).any())
    saida = [float(min(e[0][2], e[-1][2])) for e in eixos]
    altas = [(max(e[0], e[-1], key=lambda p: p[2]), z) for e, z in zip(eixos, saida) if abs(e[-1][2] - e[0][2]) > INCLINADA]
    if altas:
        pontas = np.array([p for p, _z in altas])
        for k, e in enumerate(eixos):
            perto = [np.linalg.norm(pontas - p, axis=1) for p in (e[0], e[-1])]
            if abs(e[-1][2] - e[0][2]) <= INCLINADA and all(d.min() < ALCANCE_DO_NO / 2 for d in perto) and not (no_pilar(e[0]) and no_pilar(e[-1])):
                saida[k] = altas[int(np.argmin(perto[0]))][1]
    return saida, [float(p[2]) for p, _z in altas if no_pilar(p)]


def _alturas(eixo, pontos) -> tuple[float, float]:
    """mm: o topo da viga inclinada nas duas pontas de `pontos`, que podem estar além das do perfil, na mesma reta."""
    a, b = eixo[0], eixo[-1]
    d = (b - a)[:2]
    return tuple(float(a[2] + (b[2] - a[2]) * ((p - a[:2]) @ d) / (d @ d)) for p in (pontos[0], pontos[-1]))


def _nomes_do_arquivo(cotas, niveis) -> dict[float, str]:
    """{cota: nome} dos pavimentos do arquivo, cada um no nível mais perto dele; o nome repetido fica só no primeiro."""
    saida: dict[float, str] = {}
    for _d, z, nome in sorted((abs(z - q), z, nome) for z in cotas for nome, q in niveis if abs(z - q) <= NOME_DO_NIVEL):
        if round(z, 2) not in saida and nome not in saida.values():
            saida[round(z, 2)] = nome
    return saida


TOPO_DOS_BLOCOS = "Topo dos blocos"


def _nivel_livre(k: int, usados: set[str]) -> str:
    """«Nível k», ou o número seguinte que nenhum pavimento tem."""
    while f"Nível {max(k, 1)}" in usados:
        k = max(k, 1) + 1
    usados.add(f"Nível {max(k, 1)}")
    return f"Nível {max(k, 1)}"


def _pavimentos(cotas, nomes: dict, antes=()):
    """(todos os pavimentos, os do arquivo): um por cota ou, na revisão, o que já existia perto dela. Os outros de antes ficam."""
    from estructo.modelo import Pavimento
    if not antes:
        usados = set(nomes.values())
        lista = [Pavimento(nomes.get(round(z, 2)) or (TOPO_DOS_BLOCOS if k == 0 and TOPO_DOS_BLOCOS not in usados else _nivel_livre(k, usados)), z, round(z - cotas[k - 1], 3) if k else 1.0,
                           "Fundação" if k == 0 else "Cobertura" if k == len(cotas) - 1 else "Tipo") for k, z in enumerate(cotas)]
        return lista, lista
    todos = [Pavimento(p.nome, p.cota, p.pe_direito, p.tipo, p.repeticoes, p.id) for p in antes]
    era = {p.id: (p.cota, embaixo.id if embaixo else "") for embaixo, p in zip([None, *antes], antes)}
    par: dict[int, object] = {}
    for d, k, i in sorted((abs(p.cota - z), k, i) for k, z in enumerate(cotas) for i, p in enumerate(todos)):
        if d <= NIVEL_QUE_ANDOU and k not in par and not any(p is todos[i] for p in par.values()):
            par[k] = todos[i]
            if d > MESMO_NIVEL:
                todos[i].cota = cotas[k]
    usados = {p.nome for p in todos}
    for k, z in enumerate(cotas):
        if k not in par:
            nome = nomes.get(round(z, 2), "")
            par[k] = Pavimento(nome if nome and nome not in usados else _nivel_livre(k, usados), z, 3.0, "Tipo")
            usados.add(par[k].nome)
            todos.append(par[k])
    todos.sort(key=lambda p: p.cota)
    if (velha := next((p for p in todos if p.id == antes[0].id), todos[0])) is not todos[0] and velha.tipo == "Fundação":      # a base desceu
        todos[0].tipo, velha.tipo = velha.tipo, "Tipo"
        if velha.nome == TOPO_DOS_BLOCOS:
            if not nomes.get(round(todos[0].cota, 2)):
                usados.discard(todos[0].nome)
                todos[0].nome = TOPO_DOS_BLOCOS
            novo = nomes.get(round(velha.cota, 2), "")
            velha.nome = novo if novo and novo not in usados else _nivel_livre(1, usados)
    for embaixo, p in pairwise(todos):
        if era.get(p.id) != (p.cota, embaixo.id) or era.get(embaixo.id, (None,))[0] != embaixo.cota:
            p.pe_direito = round(p.cota - embaixo.cota, 3)
    return todos, [par[k] for k in range(len(cotas))]


def _topo_do_pilar(d, lugar) -> float:
    """mm, o topo do perfil dele."""
    peca = next(p for p in d.pecas if any(x is lugar for x in p.lugares))
    return lugar.origem[2] + max(f[0] for q in peca.partes[:1] for face in q.faces for f in face)


def _agrupar(valores, folga: float) -> dict[float, int]:
    """{valor mais comum do grupo: quantos}, juntando os que estão a menos da folga."""
    grupos: list[list[float]] = []
    for v in sorted(valores):
        if grupos and v - grupos[-1][-1] <= folga:
            grupos[-1].append(v)
        else:
            grupos.append([v])
    return {Counter(g).most_common(1)[0][0]: len(g) for g in grupos}


def _pe_do_bloco(d, pe: float) -> float:
    """O topo dos blocos perto do pé dos pilares; sem blocos, o próprio pé."""
    topos = [x.origem[2] + max(p[0] * x.es[2] + p[1] * x.eu[2] + p[2] * x.ev[2] for f in q.faces for p in f)
             for m in d.pecas for q in m.partes if q.tipo == pd.CONCRETO for x in m.lugares]
    perto = Counter(round(t) for t in topos if abs(t - pe) < 400.0)
    return float(perto.most_common(1)[0][0]) if perto else pe


def _juntar_nos(vigas) -> None:
    """As pontas que chegam ao mesmo encontro, de um lado e do outro da viga que as recebe, ficam no mesmo ponto."""
    nos: list[tuple[float, float]] = []
    for v in vigas:
        for i in (0, -1):
            perto = next((q for q in nos if math.dist(q, v.pontos[i]) < 0.10), None)
            if perto is None:
                nos.append(v.pontos[i])
            else:
                v.pontos[i] = perto


def _continua(p, d, outras) -> bool:
    """A peça curva segue na vizinha: a ponta de outra está ali, na mesma direção."""
    pontas = ((q, a) for r in outras for q, a in ((r[0], r[1]), (r[-1], r[-2])))
    return any(np.linalg.norm(q - p) < 120.0 and (a - q) @ d > 0.95 * np.linalg.norm(a - q) for q, a in pontas)


def _ate_o_no(linha, pilares: np.ndarray, outras) -> list:
    """As pontas do eixo levadas ao eixo do pilar em que a viga se prende ou ao da viga que a recebe."""
    linha = [p.copy() for p in linha]
    if len(linha) > 2 and np.linalg.norm(linha[0] - linha[-1]) < 1.0:            # o anel não tem ponta
        return linha
    for i, j in ((0, 1), (-1, -2)):
        p, d = linha[i], linha[i] - linha[j]
        d = d / np.linalg.norm(d)
        n = np.array([-d[1], d[0]])
        if len(pilares):
            r = pilares - p
            s, fora = r @ d, np.abs(r @ n)
            bons = np.where((s > -250.0) & (s < ALCANCE_DO_NO) & (fora < FORA_DO_NO))[0]
            if len(bons):
                linha[i] = pilares[bons[np.argmin(np.abs(s[bons]))]].copy()
                continue
        melhor = None
        for outra in outras if len(linha) == 2 or not _continua(p, d, outras) else ():
            for a, b in pairwise(outra):
                w = b - a
                det = d[0] * w[1] - d[1] * w[0]
                if abs(det) < 0.2 * np.linalg.norm(w):                 # quase paralela: a continuação dela, não o apoio
                    continue
                q = a - p
                s, t = (q[0] * w[1] - q[1] * w[0]) / det, (q[0] * d[1] - q[1] * d[0]) / det
                if -150.0 < s < ALCANCE_DO_NO / 2 and -0.05 < t < 1.05 and (melhor is None or abs(s) < abs(melhor)):
                    melhor = s
        if melhor is not None:
            linha[i] = p + melhor * d
            linha[i] = min((v.copy() for r in outras for v in r[1:-1] if np.linalg.norm(v - linha[i]) < NO_VERTICE), key=lambda v: np.linalg.norm(v - linha[i]), default=linha[i])
        else:                                                     # emenda: no encontro com a ponta da vizinha
            pontas = [q for r in outras for q in (r[0], r[-1]) if np.linalg.norm(q - p) < 200.0]
            if pontas:
                linha[i] = (p + min(pontas, key=lambda q: np.linalg.norm(q - p))) / 2
    return linha
