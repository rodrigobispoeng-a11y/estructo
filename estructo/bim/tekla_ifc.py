"""O que o IFC do Tekla Structures traz fora do lugar em que os outros programas põem (AS.2y, pedido do Eng. Rodrigo de 01/01/2027). Sem Qt.

A marca do conjunto está no `IfcElementAssembly`, a da peça no `Tag` e o perfil na `Description`. Os furos não cortam as peças: cada parafuso é um
`IfcMechanicalFastener` com um cilindro por parede furada, a cabeça, a haste, a arruela e a porca. As soldas são `IfcFastener`, com a perna de cada
lado nas propriedades e as duas peças que elas unem no `IfcRelConnectsWithRealizingElements`.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import pairwise

import numpy as np

PARAFUSO, SOLDA = "Tekla Bolt", ("Tekla Weld Above Line", "Tekla Weld Below Line")
DA_CHAPA = re.compile(r"^\s*(CH|PL|CHAPA|FL)\.?\s*[\d.]+\s*[xX*]\s*[\d.]+\s*$", re.IGNORECASE)
DE_PORCA = re.compile(r"^\s*(PORCA|ARRUELA|NUT|WASHER)", re.IGNORECASE)
DE_ANCORAGEM = re.compile(r"^\s*(ANCORAGEM|CHUMBADOR|ANCHOR)", re.IGNORECASE)
REDONDA = re.compile(r"^(?:BARRA\.?RED\.?|ROD|RB|D)\s*([\d.]+)$", re.IGNORECASE)
POLEGADAS = {6.35: '1/4"', 7.94: '5/16"', 9.52: '3/8"', 12.7: '1/2"', 15.88: '5/8"', 19.05: '3/4"', 22.22: '7/8"', 25.4: '1"', 31.75: '1 1/4"', 38.1: '1 1/2"'}
ACOS = ((r"A\W?572\W*GR\W*50", "ASTM A572 Gr. 50"), (r"A\W?572\W*GR\W*42", "ASTM A572 Gr. 42"), (r"A\W?36", "ASTM A36"), (r"A\W?992", "ASTM A992"), (r"A\W?588", "ASTM A588"))
NA_FACE = 0.6                        # mm: da ponta do cilindro do furo à face da parede; o Tekla o deixa 0,1 mm maior
FOLGA_DO_FURO = 1.35                 # ø do furo sobre o do parafuso, quando o arquivo não o diz
ENTRE_AS_PRESAS = 50.0            # mm: entre duas paredes de um parafuso, com a chapa de nó de outro conjunto no meio ou sem nada
QUASE_A_PRUMO = 0.98             # cosseno: a cantoneira de ligação, um pouco girada em relação às outras (11°)
ENCOSTADA = 3.0                  # mm
DESLOCADA = 6.0                      # mm: a peça que o modelo tem fora do lugar do furo dela
ENTRE_PAREDES = 0.6                  # mm: idem, na espessura


def do_tekla(f) -> bool:
    return any("tekla" in f"{a.ApplicationFullName} {a.ApplicationIdentifier}".lower() for a in f.by_type("IfcApplication"))


def _valor(dados: dict, chave: str, padrao=0.0):
    v = dados.get(chave)
    return padrao if v in (None, "") else v


def conjuntos_de_propriedades(e) -> dict[str, dict]:
    saida = {}
    for r in getattr(e, "IsDefinedBy", ()) or ():
        if r.is_a("IfcRelDefinesByProperties"):
            p = r.RelatingPropertyDefinition
            saida[p.Name] = {x.Name: x.NominalValue.wrappedValue for x in getattr(p, "HasProperties", ()) or () if getattr(x, "NominalValue", None) is not None}
    return saida


def perfil(nome: str) -> str:
    """A designação do Tekla na do programa: «C200X75X20X2» → «Ue 200 × 75 × 20 × 2,00», «L50X1.9» → «L 50 × 50 × 1,90», «BARRA.RED.6.35» → «Ø 1/4"»."""
    from estructo.bim.barras_do_ifc import perfil_do_nome
    texto = nome.strip().upper().replace(",", ".").replace("*", "X").replace(" ", "")
    m = REDONDA.match(texto)
    if m:
        d = float(m[1])
        perto = min(POLEGADAS, key=lambda k: abs(k - d))
        return f"Ø {POLEGADAS[perto]}" if abs(perto - d) < 0.1 else f"Ø {m[1].replace('.', ',')} mm"
    if re.match(r"^C([\d.]+X){3}[\d.]+$", texto):
        nome = "UE" + texto[1:]
    elif m := re.match(r"^L([\d.]+)X([\d.]+)$", texto):
        nome = f"L{m[1]}X{m[1]}X{m[2]}"
    lido = perfil_do_nome(nome)
    return lido.nome if lido is not None else nome


def aco(nome: str) -> str:
    """«STEEL/A572-GR.50» → «ASTM A572 Gr. 50»."""
    texto = nome.split("/")[-1].strip()
    return next((a for r, a in ACOS if re.search(r, texto, re.IGNORECASE)), texto)


def marca(texto) -> str:
    """A da peça ou do conjunto; «» na que o Tekla não numerou (o `Tag` é o identificador dela). O «(?)» é dele: peça mudada depois de numerada."""
    texto = re.sub(r"\(\?\)\s*$", "", str(texto or "")).strip()
    return "" if re.match(r"^ID[0-9a-f]{8}-", texto, re.IGNORECASE) else texto


def propriedades(e, props: dict, conjunto) -> None:
    """Completa as propriedades do corpo `e` com a marca do conjunto e da peça, o perfil e o aço, com os nomes que a leitura conhece."""
    do_conjunto = conjuntos_de_propriedades(conjunto).get("Tekla Assembly", {}) if conjunto is not None else {}
    if m := marca(do_conjunto.get("Assembly/Cast unit Mark") or getattr(conjunto, "Tag", "")):
        props["Assembly Mark"] = m
    if m := marca(e.Tag):
        props["Part Mark"] = m
    if e.Description and not DA_CHAPA.match(e.Description):
        props["Profile"] = perfil(e.Description)
    for k in ("Material", "Grade"):
        if props.get(k):
            props[k] = aco(str(props[k]))


def nome(e) -> str:
    """O do corpo; o do chumbador diz o diâmetro nominal: «ANCORAGEM QUÍMICA M16 L=190» → «CHUMB M16»."""
    texto = (e.Name or "").strip()
    if DE_ANCORAGEM.match(texto):
        m = re.search(r"\bM\s?(\d+)\b", e.Description or "")
        return f"CHUMB M{m[1]}" if m else f"CHUMB {e.Description or texto}"
    return texto


TRADUZIDOS = {"cleat": "Cantoneira", "clip": "Cantoneira", "gusset": "Chapa de nó", "stiffener": "Nervura", "purlin": "Terça", "girt": "Longarina", "column": "Pilar",
             "beam": "Viga", "brace": "Contravento", "truss": "Treliça", "banzos": "Treliça"}          # os do catálogo do Tekla; «Banzos» é a tesoura inteira


def titulo(texto: str) -> str:
    """O nome da peça nas listas: «MÃO FRANCESA» → «Mão francesa»; «CONTRA VENTO» → «Contravento»; «CHAPA CH7.94» → «Chapa»; «CLEAT» → «Cantoneira»."""
    texto = re.sub(r"\s+", " ", texto).strip()
    if texto.lower() in TRADUZIDOS:
        return TRADUZIDOS[texto.lower()]
    if re.match(r"CHAPA\b|PLATE\b|CH\s?\d", texto, re.IGNORECASE):
        return "Chapa"
    return re.sub(r"(?i)^contra vento", "Contravento", texto.capitalize())


def classe(e) -> str:
    """A classe que a leitura entende: a chapa lançada como viga é chapa, e a porca e a arruela do chumbador são porcas."""
    if DE_PORCA.match(e.Name or ""):
        return "Porca"
    return "IfcPlate" if e.Description and DA_CHAPA.match(e.Description) else e.is_a()


# --- parafusos ----------------------------------------------------------------------------------------------------------
@dataclass
class Furo:
    """O furo de uma parede, no arquivo (mm): as pontas do cilindro e o ø."""
    a: np.ndarray
    b: np.ndarray
    d: float
    usado: bool = False


@dataclass
class Parafuso:
    diametro: float
    comprimento: float
    classe: str
    lugar: tuple                     # (face de baixo da cabeça, direção da ponta, um lado dela), de 9 números
    faces: list                      # o corpo, como em `pecas_detalhadas.ParafusoDetalhado`


def _matriz(alvo, escala: float) -> np.ndarray:
    import ifcopenshell.util.placement as up
    m = np.array(up.get_cartesiantransformationoperator3d(alvo), float)
    m[:3, 3] *= escala
    return m


def _eixos(p, escala: float) -> np.ndarray:
    import ifcopenshell.util.placement as up
    m = np.array(up.get_axis2placement(p), float)
    m[:3, 3] *= escala
    return m


def _prisma(contorno: np.ndarray, m: np.ndarray, v: np.ndarray) -> list[np.ndarray]:
    """As faces da extrusão de `contorno` (n, 2) por `v`."""
    a = np.column_stack([contorno, np.zeros(len(contorno)), np.ones(len(contorno))]) @ m.T
    a = a[:, :3]
    b = a + v
    lados = [np.array([a[i], a[j], b[j], b[i]]) for i in range(len(a)) for j in ((i + 1) % len(a),)]
    return [a[::-1], b, *lados]


def parafusos(f, escala: float, lugar_no_arquivo) -> tuple[list[Parafuso], list[Furo]]:
    """Os parafusos e os furos do arquivo. O grupo sem cabeça nem porca (os furos dos chumbadores) só tem furos."""
    saida, furos = [], []
    for e in f.by_type("IfcMechanicalFastener"):
        if e.Representation is None:
            continue
        dados = conjuntos_de_propriedades(e).get(PARAFUSO)
        if dados is None:
            continue
        M = lugar_no_arquivo(e.ObjectPlacement)
        M[:3, 3] *= escala
        d, furo = float(_valor(dados, "Bolt size")), float(_valor(dados, "Bolt hole diameter"))
        for r in e.Representation.Representations:
            grupos = [(i.MappingSource.MappedRepresentation.Items, M @ _matriz(i.MappingTarget, escala) @ _eixos(i.MappingSource.MappingOrigin, escala))
                      for i in r.Items if i.is_a("IfcMappedItem")]                            # um por parafuso do grupo
            for itens, m in [*grupos, ([i for i in r.Items if not i.is_a("IfcMappedItem")], M)]:
                if itens:
                    _do_grupo(itens, m, escala, d, furo, dados, saida, furos)
    return saida, furos


def _do_grupo(itens, m, escala, d, furo, dados, saida, furos) -> None:
    solidos = [x for x in itens if x.is_a("IfcExtrudedAreaSolid")]
    so_furos = all(x.SweptArea.is_a("IfcCircleProfileDef") for x in solidos)
    haste, corpo, lado = None, [], None
    redondos = [x for x in solidos if x.SweptArea.is_a("IfcCircleProfileDef")]
    # a haste é o cilindro mais comprido do ø do parafuso; o furo pode ter o mesmo ø dela, e a arruela é bem mais larga do que ele
    da_haste = max((x for x in redondos if abs(2 * x.SweptArea.Radius * escala - d) < 0.05), key=lambda x: x.Depth, default=None)
    for x in solidos:
        p = m @ _eixos(x.Position, escala)
        v = p[:3, :3] @ np.array(x.ExtrudedDirection.DirectionRatios, float) * x.Depth * escala
        area = x.SweptArea
        if area.is_a("IfcCircleProfileDef"):
            raio = area.Radius * escala
            o = (p @ _dois(area.Position, escala))[:3, 3]
            if so_furos or x is not da_haste and (abs(2 * raio - d) < 0.05 or (abs(2 * raio - furo) < 0.05 if furo > 0 else d < 2 * raio <= FOLGA_DO_FURO * d)):
                furos.append(Furo(o, o + v, round(2 * raio, 1)))
                continue
            contorno = np.array([(raio * math.cos(t), raio * math.sin(t)) for t in np.linspace(0.0, 2 * math.pi, 12, endpoint=False)])
            contorno += _dois(area.Position, escala)[:2, 3]
            if x is da_haste:
                haste = o, v
        elif area.is_a("IfcArbitraryClosedProfileDef") and area.OuterCurve.is_a("IfcPolyline"):
            contorno = np.array([q.Coordinates[:2] for q in area.OuterCurve.Points], float)[:-1] * escala
            if lado is None:
                lado = p[:3, :3] @ np.array([*_unitario(contorno[0]), 0.0])
        else:
            continue
        corpo += _prisma(contorno, p, v)
    if haste is None or lado is None:
        return
    o, v = haste
    z = _unitario(v)
    x = _unitario(lado - (lado @ z) * z)
    R = np.column_stack([x, np.cross(z, x), z])
    saida.append(Parafuso(d, float(np.linalg.norm(v)), str(_valor(dados, "Bolt standard", "")), (*o.tolist(), *z.tolist(), *x.tolist()), [(q - o) @ R for q in corpo]))


def _dois(p, escala: float) -> np.ndarray:
    m = np.eye(4)
    if p is not None:
        m[:2, 3] = np.array(p.Location.Coordinates[:2], float) * escala
    return m


def _unitario(v) -> np.ndarray:
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def furar(corpos, furos: list[Furo]) -> int:
    """Põe em cada corpo os furos das paredes dele; devolve quantos ficaram sem parede. A parede é o par de faces planas perpendiculares ao furo que passa
    pelas duas pontas dele."""
    if not furos or not corpos:
        return 0
    lo, hi = np.array([c.glo for c in corpos]) - 1.0, np.array([c.ghi for c in corpos]) + 1.0
    planos: dict[int, list] = {}
    for h in furos:
        meio, eixo, t = (h.a + h.b) / 2, _unitario(h.b - h.a), float(np.linalg.norm(h.b - h.a))
        for k in np.flatnonzero((lo <= meio).all(1) & (meio <= hi).all(1)):
            c = corpos[k]
            if k not in planos:
                planos[k] = [(n / np.linalg.norm(n), q[0], q) for q in c.faces if np.linalg.norm(n := np.cross(q - q[0], np.roll(q, -1, 0) - q[0]).sum(0)) > 1e-6]
            a, z = (h.a - c.T) @ c.R, eixo @ c.R
            na_reta = []
            for n, p, q in planos[k]:
                if abs(float(n @ z)) > 0.9995 and _dentro(a, z, n, q):
                    na_reta.append(float((p - a) @ n) / float(n @ z))
            pares = [(abs(x) + abs(y - t), x, y) for x in na_reta for y in na_reta if 0.3 < y - x and abs(x) < NA_FACE and abs(y - t) < NA_FACE + ENTRE_PAREDES]
            if pares:
                _e, x, y = min(pares)
                c.furos.append((a + z * x, z, h.d, y - x))
                h.usado = True
        if not h.usado:
            h.usado = _deslocado(corpos, np.flatnonzero((lo - DESLOCADA <= meio).all(1) & (meio <= hi + DESLOCADA).all(1)), h, eixo, t)
    return sum(not h.usado for h in furos)


def separar_parafusadas(corpos, cordoes, outros=()) -> list[list]:
    """As peças de um conjunto do arquivo que vão soltas para a obra (pedido do Eng. Rodrigo, 01/01/2027; D-4585): a que se parafusa nas outras e não tem
    solda com mais nenhuma. Entre duas peças com parafuso e solda vale o parafuso, a não ser que ele prenda as duas numa peça de `outros` conjuntos: é reforço
    soldado de oficina. A que não tem nem um nem outro fica com a principal, a primeira, e o grupo dela é o primeiro."""
    n = len(corpos)
    if n < 2:
        return [corpos]
    furos = [_no_arquivo(c) for c in corpos]
    if not any(furos):
        return [corpos]
    indice = {c.guid: k for k, c in enumerate(corpos)}
    soldas = {(min(i, j), max(i, j)) for x in cordoes if (i := indice.get(x.a)) is not None and (j := indice.get(x.b)) is not None and i != j}
    de_fora = _Perto([c for c in outros if c.furos and c.guid not in indice])
    presas = {(i, j) for i in range(n) for j in range(i + 1, n)
              if any(_mesmo_parafuso(a, b) and not ((i, j) in soldas and (de_fora.no_parafuso(a) or de_fora.no_parafuso(b))) for a in furos[i] for b in furos[j])}
    presas |= {(i, j) for i, j in soldas if _sem_o_furo(corpos[i], corpos[j]) or _sem_o_furo(corpos[j], corpos[i])}
    if not presas:
        return [corpos]
    ligadas = {k for par in soldas | presas for k in par}
    de = list(range(n))

    def raiz(i: int) -> int:
        while de[i] != i:
            i = de[i]
        return i
    for i, j in [*sorted(soldas - presas), *((0, k) for k in range(1, n) if k not in ligadas)]:
        de[raiz(j)] = raiz(i)
    grupos: dict[int, list] = defaultdict(list)
    for k, c in enumerate(corpos):
        grupos[raiz(k)].append(c)
    return list(grupos.values())


def _no_arquivo(c) -> list[tuple]:
    """[(ponto na primeira face, direção, espessura da parede)] dos furos do corpo."""
    return [(c.R @ p + c.T, c.R @ v, t) for p, v, _d, t in c.furos]


class _Perto:
    """Os furos dos outros conjuntos."""

    def __init__(self, corpos) -> None:
        self.corpos = corpos
        self.lo, self.hi = (np.array([getattr(c, k) for c in corpos]).reshape(-1, 3) for k in ("glo", "ghi"))

    def no_parafuso(self, furo) -> bool:
        p, folga = furo[0], ENTRE_AS_PRESAS + furo[2]
        return any(_mesmo_parafuso(furo, b) for k in np.flatnonzero((self.lo - folga <= p).all(1) & (p <= self.hi + folga).all(1)) for b in _no_arquivo(self.corpos[k]))


def _sem_o_furo(a, b) -> bool:
    """`b`, sem furo nenhum no arquivo, encosta na parede de `a` onde o furo dela está: falta o furo, e não o parafuso."""
    if b.furos:
        return False
    for p, v, d, t in a.furos:
        q, z = (a.R @ p + a.T - b.T) @ b.R, (a.R @ v) @ b.R
        for f in b.faces:
            m = np.cross(f - f[0], np.roll(f, -1, 0) - f[0]).sum(0)
            if (k := np.linalg.norm(m)) > 1e-6 and abs(float(m @ z)) > QUASE_A_PRUMO * k:
                s = float((f[0] - q) @ m) / float(z @ m)
                if min(abs(s), abs(s - t)) < ENCOSTADA and _dentro(q, z, m / k, f, d / 2):
                    return True
    return False


def _mesmo_parafuso(a, b) -> bool:
    """Os dois furos na mesma reta, com as paredes encostadas ou com outra peça entre elas."""
    d = b[0] - a[0]
    s = float(d @ a[1])
    if abs(c := float(a[1] @ b[1])) < QUASE_A_PRUMO or float(np.linalg.norm(d - s * a[1])) > 2.0:
        return False
    z = s + math.copysign(b[2], c)
    return min(s, z) < a[2] + ENTRE_AS_PRESAS and max(s, z) > -ENTRE_AS_PRESAS


def _deslocado(corpos, perto, h: Furo, eixo, t: float) -> bool:
    """O furo cujo cilindro não fecha com a parede: a peça foi movida ou girada um pouco depois de o parafuso ser posto, ou o cilindro é mais comprido que a
    parede (a aba do Ue inteira) e fura as que estão dentro dele. Entra a prumo na parede."""
    achadas = []
    for k in perto:
        c, paredes = corpos[k], []
        a, z = (h.a - c.T) @ c.R, eixo @ c.R
        for q in c.faces:
            n = np.cross(q - q[0], np.roll(q, -1, 0) - q[0]).sum(0)
            if (m := np.linalg.norm(n)) > 1e-6 and abs(float(n @ z)) > 0.99 * m and _dentro(a, z, n / m, q):
                paredes.append((float((q[0] - a) @ n) / float(n @ z), n / m * math.copysign(1.0, float(n @ z))))
        paredes.sort(key=lambda p: p[0])
        achadas += [(x, y, n, c, a + z * x) for (x, n), (y, _n) in pairwise(paredes) if 0.3 < y - x]
    iguais = [p for p in achadas if abs(p[1] - p[0] - t) < ENTRE_PAREDES and abs(p[0]) < DESLOCADA]
    dentro = [p for p in achadas if p[0] > -NA_FACE and p[1] < t + NA_FACE]
    for x, y, n, c, ponto in [min(iguais, key=lambda p: abs(p[0]))] if iguais else dentro:
        c.furos.append((ponto, n, h.d, y - x))
    return bool(iguais or dentro)


def _dentro(a, z, n, face, raio: float = 0.0) -> bool:
    """A reta do furo cruza a face dentro do contorno dela; com `raio`, o furo inteiro."""
    from shapely.geometry import Point, Polygon
    q = a + z * (float((face[0] - a) @ n) / float(z @ n))
    x = _unitario(np.cross(n, (0.0, 0.0, 1.0) if abs(n[2]) < 0.9 else (1.0, 0.0, 0.0)))
    y = np.cross(n, x)
    p = Polygon([((v - q) @ x, (v - q) @ y) for v in face])
    return p.buffer(0).buffer(-raio).distance(Point(0.0, 0.0)) < 0.5


# --- soldas -------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Cordao:
    """Uma solda do arquivo: as duas peças (o identificador delas), a perna de cada lado da linha de referência e o comprimento, em mm."""
    a: str
    b: str
    pernas: tuple[float, float]
    comprimento: float
    filete: bool
    de_obra: bool
    em_volta: bool


def soldas(f) -> list[Cordao]:
    saida = []
    for r in f.by_type("IfcRelConnectsWithRealizingElements"):
        a, b = r.RelatingElement, r.RelatedElement
        for w in r.RealizingElements:
            if not w.is_a("IfcFastener") or w.is_a("IfcMechanicalFastener") or a is None or b is None:
                continue
            p = conjuntos_de_propriedades(w)
            cima, baixo, comum = p.get(SOLDA[0], {}), p.get(SOLDA[1], {}), p.get("Tekla Weld Common", {})
            pernas = float(_valor(cima, "Size1")), float(_valor(baixo, "Size2"))
            tipos = {str(t) for t, v in ((cima.get("Type1"), pernas[0]), (baixo.get("Type2"), pernas[1])) if v}
            saida.append(Cordao(a.GlobalId, b.GlobalId, pernas, float(_valor(comum, "Length")), tipos <= {"W10", "10"},
                                str(comum.get("Assembly type", "")).lower() in ("obra", "site", "field"), str(comum.get("Edge/Around", "")).lower() in ("contorno", "around", "ao redor")))
    return saida


def das_pecas(cordoes, indice: dict[str, int], tamanho) -> list[tuple]:
    """[(parte soldada, parte que a segura, perna, lados, quantos cordões iguais, comprimento de cada um, filete)] da peça cujas partes são `indice`
    ({identificador: posição}). `tamanho(posição)`: a principal é a primeira, e das outras a de menor tamanho é a soldada na maior."""
    por: dict[tuple, Counter] = defaultdict(Counter)
    for c in cordoes:
        i, j = indice.get(c.a), indice.get(c.b)
        if i is None or j is None or not any(c.pernas):          # a sem medida une as peças, mas não há o que escrever dela
            continue
        if i == 0 or j != 0 and (tamanho(i), -i) > (tamanho(j), -j):
            i, j = j, i
        por[i, j][max(c.pernas), 2 if all(c.pernas) else 1, round(c.comprimento), c.filete] += 1
    return [(i, j, perna, lados, n, comprimento, filete) for (i, j), x in sorted(por.items()) for (perna, lados, comprimento, filete), n in sorted(x.items())]
