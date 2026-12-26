"""MF.3: o que se vê no modelo e nos resultados da calculadora de elementos finitos, como geometria do VTK. Sem Qt.

Cada camada (barras, áreas, sólidos, vínculos, cargas, malha, campo, diagramas…) é um `vtkPolyData` só, montado com numpy: a cena
inteira sai em poucas chamadas de desenho, e as duas vistas (a do plano e a 3D) usam as mesmas geometrias. Mudar de caso,
de combinação ou de grandeza só troca os valores e os pontos; a topologia fica.
"""
from __future__ import annotations

import numpy as np
from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
from vtkmodules.vtkCommonCore import vtkPoints, vtkStringArray
from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData

from estructo.mef import analise as an
from estructo.mef import modelo as mo

SETA = 0.16                                 # ponta da seta, fração do comprimento


def _celulas(grupos) -> vtkCellArray:
    c = vtkCellArray()
    tam = np.array([len(g) for g in grupos], np.int64)
    if len(tam):
        c.SetData(numpy_to_vtkIdTypeArray(np.concatenate([[0], np.cumsum(tam)]).astype(np.int64), deep=True),
                  numpy_to_vtkIdTypeArray(np.concatenate([np.asarray(g, np.int64) for g in grupos]), deep=True))
    return c


def _celulas_iguais(m: np.ndarray) -> vtkCellArray:
    c = vtkCellArray()
    m = np.asarray(m, np.int64)
    if len(m):
        c.SetData(numpy_to_vtkIdTypeArray(np.arange(0, m.size + 1, m.shape[1], dtype=np.int64), deep=True),
                  numpy_to_vtkIdTypeArray(np.ascontiguousarray(m).ravel(), deep=True))
    return c


def _pontos(p) -> vtkPoints:
    pts = vtkPoints()
    pts.SetData(numpy_to_vtk(np.ascontiguousarray(np.asarray(p, float).reshape(-1, 3)), deep=True))
    return pts


def poli(p, linhas=None, faces=None, vertices: bool = False) -> vtkPolyData:
    """`linhas` e `faces`: matriz (n, k) de índices ou lista de listas."""
    pd = vtkPolyData()
    p = np.asarray(p, float).reshape(-1, 3)
    pd.SetPoints(_pontos(p))
    for v, por in ((linhas, pd.SetLines), (faces, pd.SetPolys)):
        if v is not None and len(v):
            por(_celulas_iguais(v) if isinstance(v, np.ndarray) else _celulas(v))
    if vertices and len(p):
        pd.SetVerts(_celulas_iguais(np.arange(len(p))[:, None]))
    return pd


Textos = tuple[np.ndarray, list[str]]


def com_textos(p, textos) -> Textos:
    return np.asarray(p, float).reshape(-1, 3), list(textos)


def poli_textos(p, textos) -> vtkPolyData:
    pd = poli(p, vertices=True)
    s = vtkStringArray()
    s.SetName("texto")
    for t in textos:
        s.InsertNextValue(t)
    pd.GetPointData().AddArray(s)
    return pd


def triangular(p: np.ndarray, contornos) -> vtkPolyData:
    """Faces dos contornos (convexos ou não) em triângulos."""
    from vtkmodules.vtkFiltersCore import vtkTriangleFilter
    f = vtkTriangleFilter()
    f.SetInputData(poli(p, faces=list(contornos)))
    f.PassLinesOff()
    f.PassVertsOff()
    f.Update()
    return f.GetOutput()


class Juntas:
    """Acumula pontos, linhas e faces de símbolos e entrega um polydata só."""

    def __init__(self) -> None:
        self.p: list[np.ndarray] = []
        self.linhas: list[list[int]] = []
        self.faces: list[list[int]] = []
        self.n = 0

    def pontos(self, p) -> int:
        p = np.asarray(p, float).reshape(-1, 3)
        self.p.append(p)
        self.n += len(p)
        return self.n - len(p)

    def linha(self, *p) -> None:
        k = self.pontos(p)
        self.linhas.append(list(range(k, k + len(p))))

    def seta(self, de, para, ponta: float | None = None) -> None:
        """Haste e ponta (dois triângulos cruzados, cheia de qualquer lado)."""
        de, para = np.asarray(de, float), np.asarray(para, float)
        d = para - de
        L = np.linalg.norm(d)
        if L < 1e-12:
            return
        d /= L
        t = ponta if ponta is not None else SETA * L
        self.linha(de, para - d * t * 0.8)
        a = np.cross(d, (0.0, 0.0, 1.0) if abs(d[2]) < 0.9 else (1.0, 0.0, 0.0))
        a /= np.linalg.norm(a)
        for v in (a, np.cross(d, a)):
            k = self.pontos([para, para - d * t + v * t * 0.35, para - d * t - v * t * 0.35])
            self.faces.append([k, k + 1, k + 2])

    def piramide(self, topo, eixo, s: float) -> None:
        """Pirâmide com a ponta em `topo` e a base recuada de `s` contra `eixo`."""
        topo, e = np.asarray(topo, float), np.asarray(eixo, float)
        a = np.cross(e, (0.0, 0.0, 1.0) if abs(e[2]) < 0.9 else (0.0, 1.0, 0.0))
        b = np.cross(e, a)
        c = topo - e * s
        k = self.pontos([topo, c + (a + b) * s / 2, c + (a - b) * s / 2, c - (a + b) * s / 2, c - (a - b) * s / 2])
        self.faces += [[k, k + 1, k + 2], [k, k + 2, k + 3], [k, k + 3, k + 4], [k, k + 4, k + 1],
                       [k + 1, k + 2, k + 3, k + 4]]

    def caixa(self, centro, s) -> None:
        c, h = np.asarray(centro, float), np.asarray(s, float) / 2 * np.ones(3)
        k = self.pontos([c + h * v for v in ((-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
                                             (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1))])
        self.faces += [[k + i for i in f] for f in ((0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5),
                                                    (2, 3, 7, 6), (3, 0, 4, 7))]

    def mola(self, p, eixo, s: float) -> None:
        p, e = np.asarray(p, float), np.asarray(eixo, float)
        a = np.cross(e, (0.0, 0.0, 1.0) if abs(e[2]) < 0.9 else (0.0, 1.0, 0.0))
        if abs(e[2]) > 0.9:
            a = np.array([1.0, 0.0, 0.0])
        passo = [p, p - e * 0.2 * s] + [p - e * s * (0.2 + 0.1 * (i + 1)) + a * s * 0.18 * (-1) ** i for i in range(6)]
        self.linha(*passo, p - e * s * 0.9, p - e * s * 1.1)
        self.linha(p - e * s * 1.1 - a * 0.3 * s, p - e * s * 1.1 + a * 0.3 * s)

    def arco(self, centro, eixo, s: float) -> None:
        """Seta curva de momento em torno de `eixo` (regra da mão direita)."""
        c, e = np.asarray(centro, float), np.asarray(eixo, float)
        a = np.cross(e, (0.0, 0.0, 1.0) if abs(e[2]) < 0.9 else (1.0, 0.0, 0.0))
        a /= np.linalg.norm(a)
        b = np.cross(e, a)
        t = np.linspace(-0.2, 1.35 * np.pi, 18)
        p = c + s * (np.cos(t)[:, None] * a + np.sin(t)[:, None] * b)
        self.linha(*p)
        self.seta(p[-2], p[-1] + (p[-1] - p[-2]) * 1.5, ponta=0.45 * s)

    def polydata(self) -> vtkPolyData:
        return poli(np.concatenate(self.p) if self.p else np.zeros((0, 3)), self.linhas, self.faces)


# ------------------------------------------------------------------------------------------------ modelo

def tamanho(m: mo.Modelo) -> float:
    """Maior dimensão do modelo, m (5 quando ainda não há nada)."""
    if len(m.pontos) < 2:
        return 5.0
    return max(float(np.ptp([p.xyz for p in m.pontos], axis=0).max()), 0.1)


def pontos(m: mo.Modelo) -> vtkPolyData:
    return poli([p.xyz for p in m.pontos] or np.zeros((0, 3)), vertices=True)


def barras(m: mo.Modelo, ids=None) -> vtkPolyData:
    pos = {p.id: k for k, p in enumerate(m.pontos)}
    return poli([p.xyz for p in m.pontos] or np.zeros((0, 3)),
                np.array([(pos[b.i], pos[b.j]) for b in m.barras if ids is None or b.id in ids], int).reshape(-1, 2))


def armaduras(m: mo.Modelo, ids=None) -> vtkPolyData:
    """As barras de aço do modelo 2D, com as repetições."""
    p = []
    for a in m.armaduras:
        if ids is None or a.id in ids:
            ab, d = np.array([a.p, a.q], float), np.array(a.passo, float)
            p += [ab + k * d for k in range(a.vezes + 1)]
    return poli(np.concatenate(p) if p else np.zeros((0, 3)), np.arange(2 * len(p)).reshape(-1, 2))


def no_ponto(g, u: np.ndarray, p: np.ndarray) -> np.ndarray:
    """O valor nodal `u` nos pontos `p` (n, 3) do modelo 2D: média dos quatro nós mais próximos pelo inverso da distância."""
    from scipy.spatial import cKDTree
    k = np.unique(g.quads)
    d, i = cKDTree(g.nos[k]).query(p, k=min(4, len(k)))
    w = 1.0 / np.maximum(d, 1e-9)
    return np.einsum("ij,ijk->ik", w / w.sum(axis=1, keepdims=True), u[k][i])


def rotulas(m: mo.Modelo, s: float) -> vtkPolyData:
    p = []
    for b in m.barras:
        a, c = np.array(m.ponto(b.i).xyz), np.array(m.ponto(b.j).xyz)
        d = (c - a) / max(np.linalg.norm(c - a), 1e-9)
        p += [a + d * s] * b.rotula_i + [c - d * s] * b.rotula_j
    return poli(p or np.zeros((0, 3)), vertices=True)


def _contornos(m: mo.Modelo, areas):
    pos = {p.id: k for k, p in enumerate(m.pontos)}
    return np.array([p.xyz for p in m.pontos] or np.zeros((0, 3)), float), [[pos[k] for k in a.pontos] for a in areas]


def areas(m: mo.Modelo, ids=None) -> vtkPolyData:
    """Faces das áreas; as aberturas coplanares aparecem recortadas."""
    p, faces = [], []
    n = 0
    buracos = [np.array([m.ponto(k).xyz for k in a.pontos]) for a in m.areas if a.abertura]
    for a in m.areas:
        if (ids is None and a.abertura) or (ids is not None and a.id not in ids):
            continue
        c = np.array([m.ponto(k).xyz for k in a.pontos])
        q = _recortada(c, buracos) if buracos and not a.abertura else None
        if q is None:
            p.append(c)
            faces.append(list(range(n, n + len(c))))
            n += len(c)
        else:
            p.append(q[0])
            faces += [[n + int(k) for k in t] for t in q[1]]
            n += len(q[0])
    return triangular(np.concatenate(p) if p else np.zeros((0, 3)), faces)


def _recortada(c: np.ndarray, buracos):
    """(pontos, triângulos) da área com os buracos coplanares que ficam dentro dela, ou None se não há nenhum."""
    from estructo.mef.malha import eixos_da_area
    try:
        r = eixos_da_area(c)
    except mo.ModeloInvalido:
        return None
    dentro = [b for b in buracos if np.abs((b - c[0]) @ r[2]).max() < 1e-4]
    if not dentro:
        return None
    from shapely import Polygon, constrained_delaunay_triangles, union_all
    pol = Polygon((c - c[0]) @ r[:2].T).buffer(0) - union_all([Polygon((b - c[0]) @ r[:2].T).buffer(0) for b in dentro])
    tri = [np.array(t.exterior.coords)[:3] for t in constrained_delaunay_triangles(pol).geoms]
    if not tri:
        return np.zeros((0, 3)), []
    uv = np.concatenate(tri)
    return c[0] + uv @ r[:2], np.arange(len(uv)).reshape(-1, 3).tolist()


def bordas(m: mo.Modelo, abertura: bool = False) -> vtkPolyData:
    p, cs = _contornos(m, [a for a in m.areas if a.abertura == abertura])
    return poli(p, [[*c, c[0]] for c in cs])


def faces_dos_solidos(m: mo.Modelo) -> list[tuple[int, int, np.ndarray, list[np.ndarray]]]:
    """(sólido, face, contorno (n, 3), vazios) de cada face; o sólido que ainda não tem forma fica de fora."""
    saida = []
    for s in m.solidos:
        try:
            base, furos, d = m.prisma(s)
        except mo.ModeloInvalido:
            continue
        saida += [(s.id, mo.BASE, base, furos), (s.id, mo.TOPO, base + d, [f + d for f in furos])]
        lados = [(a, b) for c in (base, *furos) for a, b in zip(c, np.roll(c, -1, axis=0))]
        saida += [(s.id, mo.LADO + k, np.array([a, b, b + d, a + d]), []) for k, (a, b) in enumerate(lados)]
    return saida


def triangulos(faces) -> tuple[np.ndarray, np.ndarray]:
    """((n, 3, 3) triângulos das faces de `faces_dos_solidos`, (n,) índice da face de cada um)."""
    tri, dono = [], []
    for k, (_s, _f, c, furos) in enumerate(faces):
        if len(c) == 4 and not furos and _f >= mo.LADO:
            t = c[[[0, 1, 2], [0, 2, 3]]]
        else:
            t = _triangulos_da_face(c, furos)
        tri.append(t)
        dono += [k] * len(t)
    return np.concatenate(tri) if tri else np.zeros((0, 3, 3)), np.array(dono, int)


def _triangulos_da_face(c: np.ndarray, furos) -> np.ndarray:
    from shapely import Polygon, constrained_delaunay_triangles

    from estructo.mef.malha import eixos_da_area
    r = eixos_da_area(c)
    uv = [(x - c[0]) @ r[:2].T for x in (c, *furos)]
    tri = [np.array(t.exterior.coords)[:3] for t in constrained_delaunay_triangles(Polygon(uv[0], uv[1:])).geoms]
    return c[0] + np.array(tri).reshape(-1, 3, 2) @ r[:2]


def raio_nos_triangulos(o, d, tri: np.ndarray) -> np.ndarray:
    """Distância do raio (origem `o`, direção `d`) a cada triângulo (n, 3, 3); infinita onde não o fura (Möller e Trumbore,
    1997)."""
    if not len(tri):
        return np.zeros(0)
    e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    h = np.cross(d, e2)
    with np.errstate(divide="ignore", invalid="ignore"):
        f = 1.0 / np.einsum("ij,ij->i", e1, h)
        s = o - tri[:, 0]
        u = f * np.einsum("ij,ij->i", s, h)
        q = np.cross(s, e1)
        v = f * (q @ d)
        t = f * np.einsum("ij,ij->i", e2, q)
        fura = (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9) & np.isfinite(t)
    return np.where(fura, t, np.inf)


def faces_cheias(tri: np.ndarray) -> vtkPolyData:
    return poli(tri.reshape(-1, 3), faces=np.arange(3 * len(tri)).reshape(-1, 3))


def bordas_dos_solidos(faces) -> vtkPolyData:
    return poli(np.concatenate([c for *_x, c, _v in faces]) if faces else np.zeros((0, 3)),
                _aneis([len(c) for *_x, c, _v in faces]))


def _aneis(tamanhos) -> list[list[int]]:
    saida, n = [], 0
    for t in tamanhos:
        saida.append([*range(n, n + t), n])
        n += t
    return saida


def _amostra_da_face(c: np.ndarray, furos, n: int) -> tuple[np.ndarray, np.ndarray]:
    """(pontos de uma grade n × n dentro da face, normal dela pela ordem do contorno)."""
    from estructo.mef.malha import _dentro, eixos_da_area
    r = eixos_da_area(c)
    uv = (c - c[0]) @ r[:2].T
    q = _grade(uv, n)
    dentro = _dentro(q, uv)
    for f in furos:
        dentro &= ~_dentro(q, (f - c[0]) @ r[:2].T)
    return c[0] + q[dentro] @ r[:2], r[2]


def _grade(uv: np.ndarray, n: int) -> np.ndarray:
    lo, hi = uv.min(axis=0), uv.max(axis=0)
    g = (np.arange(n) + 0.5) / n
    return np.array([(x, y) for x in lo[0] + g * (hi - lo)[0] for y in lo[1] + g * (hi - lo)[1]])


def _face(m: mo.Modelo, solido: int, face: int, n: int) -> tuple[np.ndarray, np.ndarray]:
    """(amostra de pontos, normal para fora do sólido) da face; vazia se a face não existe mais."""
    faces = [x for x in faces_dos_solidos(m) if x[0] == solido]
    achada = [x for x in faces if x[1] == face]
    if not achada:
        return np.zeros((0, 3)), np.zeros(3)
    p, normal = _amostra_da_face(*achada[0][2:], n)
    if not len(p):
        return p, normal
    tri, _d = triangulos(faces)                                 # do lado de fora, um raio fura a pele um número par de vezes
    o = p[len(p) // 2] + 1e-4 * normal
    fora = np.count_nonzero(np.isfinite(t := raio_nos_triangulos(o, normal + 1e-5, tri)) & (t > 0)) % 2 == 0
    return p, normal if fora else -normal


def rotulos(m: mo.Modelo, quais) -> Textos:
    """Numeração: `quais` contém "pontos", "barras" e "areas" (com os sólidos)."""
    p, t = [], []
    if "pontos" in quais:
        p += [q.xyz for q in m.pontos]
        t += [f"  {q.id}" for q in m.pontos]
    if "barras" in quais:
        p += [np.mean([m.ponto(b.i).xyz, m.ponto(b.j).xyz], axis=0) for b in m.barras]
        t += [f"B{b.id}" for b in m.barras]
    if "areas" in quais:
        p += [np.mean([m.ponto(k).xyz for k in a.pontos], axis=0) for a in m.areas if not a.abertura]
        t += [f"A{a.id}" for a in m.areas if not a.abertura]
        por: dict = {}
        for s, _f, c, _v in faces_dos_solidos(m):
            por.setdefault(s, []).append(c.mean(axis=0))
        p += [np.mean(c[:2], axis=0) for c in por.values()]             # o meio entre a base e o topo
        t += [f"S{s}" for s in por]
    return com_textos(p or np.zeros((0, 3)), t)


def _direcoes(tipo: str):
    ativo = mo.ATIVOS[tipo]
    return [k for k in range(3) if ativo[k]], [k for k in range(3, 6) if ativo[k]]


def _simbolo(j: Juntas, p, gl, tipo: str, s: float) -> None:
    trans, rots = _direcoes(tipo)
    if tipo == mo.PLACA:
        rots = [3, 4]
    p = np.asarray(p, float)
    presos = [k for k in trans if gl[k]]
    girando = [k for k in rots if gl[k]]
    eixo = np.eye(3)
    if len(presos) == len(trans) and len(girando) == len(rots):
        j.caixa(p - eixo[2] * 0.3 * s, (1.1 * s, 0.8 * s, 0.6 * s))
        return
    if len(presos) == len(trans):
        j.piramide(p, eixo[2], 0.9 * s)
    else:
        for k in presos:
            j.piramide(p, eixo[k], 0.7 * s)
            c = p - eixo[k] * 0.85 * s                       # traço do apoio móvel
            a = eixo[0] if k == 2 else eixo[2]
            j.linha(c - a * 0.5 * s, c + a * 0.5 * s)
    for k in girando:
        j.caixa(p, 0.3 * s)


def vinculos(m: mo.Modelo, s: float) -> tuple[vtkPolyData, vtkPolyData]:
    """(apoios, molas)."""
    j, molas = Juntas(), Juntas()
    ativo = mo.ATIVOS[m.tipo]
    for p in m.pontos:
        gl = [a and b for a, b in zip(p.vinculo, ativo)]
        if any(gl):
            _simbolo(j, p.xyz, gl, m.tipo, s)
        for k in range(6):
            if p.molas[k] and ativo[k] and not p.vinculo[k]:
                e = np.eye(3)[k % 3]
                molas.mola(p.xyz, e, 1.3 * s) if k < 3 else molas.arco(p.xyz, e, 0.5 * s)
    for v in m.vinculos_linha:
        a, b = np.array(m.ponto(v.a).xyz), np.array(m.ponto(v.b).xyz)
        n = max(2, min(60, int(np.linalg.norm(b - a) / (1.6 * s)) + 1))
        for t in np.linspace(0, 1, n):
            _simbolo(j, a + (b - a) * t, [x and y for x, y in zip(v.gl, ativo)], m.tipo, s)
    for a in m.areas:
        if a.mola > 0 and not a.abertura:
            for p in _amostra(m, a, 5):
                molas.mola(p, (0, 0, 1.0), 0.9 * s)
    for v in m.vinculos_face:
        pts, fora = _face(m, v.solido, v.face, 4)
        for p in pts:
            if any(v.gl):
                _simbolo(j, p, (*v.gl, False, False, False), m.tipo, 0.7 * s)
            if v.mola > 0:
                molas.mola(p, -fora, 0.9 * s)
    return j.polydata(), molas.polydata()


def _amostra(m: mo.Modelo, a: mo.Area, n: int) -> np.ndarray:
    """Pontos de uma grade n × n dentro da área."""
    from estructo.mef.malha import _dentro, eixos_da_area
    c = np.array([m.ponto(k).xyz for k in a.pontos])
    r = eixos_da_area(c)
    uv = (c - c[0]) @ r[:2].T
    q = _grade(uv, n)
    q = q[_dentro(q, uv)]
    return c[0] + q @ r[:2]


def cargas(m: mo.Modelo, caso: str, s: float, texto) -> tuple[vtkPolyData, Textos]:
    """Cargas de um caso, com os valores (`texto(valor, grandeza)`); `s` é o comprimento da maior seta."""
    j, p, t = Juntas(), [], []

    def maior(lista):
        return max((np.linalg.norm(v) for v in lista), default=0.0) or 1.0

    e = np.eye(3)
    pont = [c for c in m.cargas_ponto if c.caso == caso]
    mf = maior(c.f[:3] for c in pont)
    for c in pont:
        x = np.array(m.ponto(c.ponto).xyz)
        for k in range(3):
            if c.f[k]:
                d = e[k] * np.sign(c.f[k]) * s * (0.5 + 0.5 * abs(c.f[k]) / mf)
                j.seta(x - d, x, ponta=0.16 * s)
                p.append(x - d * 1.05)
                t.append(texto(abs(c.f[k]), "forca"))
        for k in range(3, 6):
            if c.f[k]:
                j.arco(x, e[k - 3] * np.sign(c.f[k]), 0.35 * s)
                p.append(x + np.array([0.4, 0.4, 0.4]) * s)
                t.append(texto(abs(c.f[k]), "momento"))

    lin = [(np.array(m.ponto(m.barra(c.barra).i).xyz), np.array(m.ponto(m.barra(c.barra).j).xyz), np.array(c.q, float),
            np.array(c.q, float)) for c in m.cargas_barra if c.caso == caso]
    lin += [(np.array(m.ponto(c.a).xyz), np.array(m.ponto(c.b).xyz), np.array(c.qa, float), np.array(c.qb, float))
            for c in m.cargas_linha if c.caso == caso]
    mq = maior([v for x in lin for v in x[2:]])
    for a, b, qa, qb in lin:
        n = max(2, min(24, int(np.linalg.norm(b - a) / (0.45 * s)) + 1))
        topo = []
        paralela = np.linalg.norm(np.cross(b - a, qa + qb)) < 1e-9 * max(np.linalg.norm(qa + qb), 1e-12)
        for f in np.linspace(0, 1, n):
            q = (qa + (qb - qa) * f) / mq * 0.75 * s
            x = a + (b - a) * f
            if np.linalg.norm(q) > 1e-9:
                j.seta(x - q, x, ponta=0.12 * s) if not paralela else j.seta(x, x + q * 0.5, ponta=0.12 * s)
            topo.append(x - q)
        if not paralela:
            j.linha(*topo)
        iguais = np.allclose(qa, qb)
        for q, x in ((qa, topo[n // 2] if iguais else topo[0]),) + (() if iguais else ((qb, topo[-1]),)):
            p.append(x)
            t.append(texto(float(np.linalg.norm(q)), "forca_por_comprimento"))

    ar = [(np.array(c.q, float), _amostra(m, m.area(c.area), 5)) for c in m.cargas_area if c.caso == caso]
    ar += [(np.array(c.q, float), _face(m, c.solido, c.face, 5)[0]) for c in m.cargas_face if c.caso == caso]
    agua = [_agua(m, c) for c in m.hidrostaticas if c.caso == caso]
    ma = maior([q for q, _p in ar] + [q for v, *_ in agua for q in v])
    for v, am, fundo in agua:
        for q, x in zip(v / ma * s, am):
            if np.linalg.norm(q) > 0.02 * s:
                j.seta(x - q, x, ponta=min(0.16 * s, 0.6 * float(np.linalg.norm(q))))
        if len(am) and v.any():
            k = int(np.linalg.norm(v, axis=1).argmax())
            p.append(am[k] - v[k] / ma * 1.05 * s)
            t.append(texto(fundo, "pressao"))
    for q, am in ar:
        c, q = q, q / ma * 0.5 * s
        for x in am:
            j.seta(x - q, x, ponta=0.10 * s)
        if len(am):
            p.append(am[len(am) // 2] - q * 1.1)
            t.append(texto(float(np.linalg.norm(c)), "pressao"))
    return j.polydata(), com_textos(p or np.zeros((0, 3)), t)


def _agua(m: mo.Modelo, c: mo.Hidrostatica) -> tuple[np.ndarray, np.ndarray, float]:
    """(pressão com direção, kN/m² (n, 3); pontos (n, 3); pressão no ponto mais fundo) de uma pressão hidrostática."""
    if c.a:
        a, b = (np.array(m.ponto(k).xyz, float) for k in (c.a, c.b))
        d = (b - a) / max(np.linalg.norm(b - a), 1e-9)
        pts, normal = a + np.linspace(0, 1, 11)[:, None] * (b - a), np.array([d[2], 0.0, -d[0]])
        contorno = pts
    elif c.solido:
        pts, fora = _face(m, c.solido, c.face, 7)
        normal = -fora
        contorno = np.concatenate([x[2] for x in faces_dos_solidos(m) if x[:2] == (c.solido, c.face)] or [np.zeros((0, 3))])
    else:
        from estructo.mef.malha import eixos_da_area
        contorno = np.array([m.ponto(k).xyz for k in m.area(c.area).pontos], float)
        pts, normal = _amostra(m, m.area(c.area), 7), eixos_da_area(contorno)[2]
    p = np.atleast_1d(c.pressao(pts[:, 2] if len(pts) else np.zeros(0)))
    return p[:, None] * normal * (-1.0 if c.inverter else 1.0), pts, float(np.max(c.pressao(contorno[:, 2]), initial=0.0))


# ------------------------------------------------------------------------------------------------ resultados

def quads_a_vista(g) -> np.ndarray:
    """As faces de elemento que se veem, nos nós da malha: as das áreas, ou a pele dos sólidos."""
    return g.pele_quads if len(g.hexas) else g.quads


def dono_a_vista(g) -> np.ndarray:
    """O id da área ou do sólido de cada uma."""
    return g.pele_dono if len(g.hexas) else g.area


def deslocar(r: an.Resultado, nome: str, fator: float) -> np.ndarray:
    """Pontos da malha na posição deformada; na envoltória, os da malha sem deformação."""
    if fator == 0.0 or len(r.envoltoria(nome)) > 1:
        return r.malha.nos
    return r.malha.nos + fator * r.deslocamentos(nome)[:, :3]


def fator_deformada(r: an.Resultado, nome: str) -> float:
    """O que leva o maior deslocamento a 5 % do tamanho do modelo."""
    if len(r.envoltoria(nome)) > 1:
        return 0.0
    u = float(np.linalg.norm(r.deslocamentos(nome)[:, :3], axis=1).max())
    return 0.05 * float(np.ptp(r.malha.nos, axis=0).max()) / u if u > 1e-15 else 0.0


def superficie(r: an.Resultado, xyz: np.ndarray) -> vtkPolyData:
    return poli(xyz[r.no] if len(r.no) else np.zeros((0, 3)), faces=r.quads if len(r.quads) else None)


def arestas(r: an.Resultado, xyz: np.ndarray) -> vtkPolyData:
    return poli(xyz if len(quads_a_vista(r.malha)) else np.zeros((0, 3)), r.malha.arestas)


def barras_malha(r: an.Resultado, xyz: np.ndarray) -> vtkPolyData:
    return poli(xyz, np.array([(t.i, t.j) for t in r.malha.trechos], int).reshape(-1, 2))


def trocar_pontos(pd: vtkPolyData, xyz: np.ndarray) -> None:
    pd.GetPoints().SetData(numpy_to_vtk(np.ascontiguousarray(xyz), deep=True))
    pd.GetPoints().Modified()
    pd.Modified()


def por_valores(pd: vtkPolyData, v: np.ndarray) -> None:
    a = numpy_to_vtk(np.ascontiguousarray(v, float), deep=True)
    a.SetName("campo")
    pd.GetPointData().SetScalars(a)
    pd.Modified()


def diagrama(r: an.Resultado, nome: str, esforco: str, escala: float, texto) -> tuple[vtkPolyData, Textos]:
    """Diagrama do esforço em todas as barras, com cor por sinal e os valores extremos; o momento do lado tracionado."""
    x, v = r.secoes(nome)
    v = v[esforco]
    nt, ns = x.shape
    if not nt:
        return poli(np.zeros((0, 3))), com_textos(np.zeros((0, 3)), [])
    vmax = float(np.abs(v).max())
    k = 0.10 * float(np.ptp(r.malha.nos, axis=0).max()) / vmax * escala if vmax > 1e-9 else 0.0
    ini = r.malha.nos[[t.i for t in r.malha.trechos]]
    eixo = r.eixos_barra[:, 1 if esforco in ("Vy", "Mz") else 2] * (-1.0 if esforco in ("My", "Mz") else 1.0)
    base = ini[:, None] + x[:, :, None] * r.eixos_barra[:, 0][:, None]
    p, faces, linhas, sinais, tp, tt = [], [], [], [], [], []
    n = 0
    curvas = v if not np.allclose(v[0], v[1], atol=1e-9 * max(vmax, 1.0)) else v[:1]
    dono = np.array([t.barra for t in r.malha.trechos])
    for c in curvas:
        alto = base + (k * c)[:, :, None] * eixo[:, None]
        p.append(np.concatenate([base, alto], axis=1).reshape(-1, 3))
        a = (n + np.arange(nt)[:, None] * 2 * ns + np.arange(ns - 1)).ravel()
        faces.append(np.column_stack([a, a + 1, a + 1 + ns, a + ns]))
        meio = (c[:, :-1] + c[:, 1:]).ravel()
        sinais.append(np.where(meio >= 0, 1.0, -1.0))
        linhas.append(np.column_stack([a + ns, a + 1 + ns]))
        n += nt * 2 * ns
        for b in np.unique(dono):
            ks = np.flatnonzero(dono == b)
            cc, pp = c[ks].ravel(), alto[ks].reshape(-1, 3)
            for i in dict.fromkeys((0, int(cc.argmax()), int(cc.argmin()), len(cc) - 1)):
                if abs(cc[i]) > 0.02 * vmax:
                    tp.append(pp[i])
                    tt.append(texto(cc[i], esforco))
    pd = poli(np.concatenate(p), np.concatenate(linhas), np.concatenate(faces))
    s = np.concatenate(sinais)
    cor = numpy_to_vtk(np.concatenate([s[:len(s)], s]), deep=True)          # as linhas vêm antes das faces
    cor.SetName("sinal")
    pd.GetCellData().SetScalars(cor)
    return pd, com_textos(tp or np.zeros((0, 3)), tt)


def reacoes(r: an.Resultado, nome: str, s: float, texto, limite: int = 16) -> tuple[vtkPolyData, Textos]:
    j, p, t = Juntas(), [], []
    if len(r.envoltoria(nome)) > 1:
        return j.polydata(), com_textos(np.zeros((0, 3)), [])
    f = r.reacao(nome)[r.apoiados]
    if not len(f):
        return j.polydata(), com_textos(np.zeros((0, 3)), [])
    mf, mm = max(np.abs(f[:, :3]).max(), 1e-9), max(np.abs(f[:, 3:]).max(), 1e-9)
    e = np.eye(3)
    escrever = len(f) <= limite
    for x, v in zip(r.malha.nos[r.apoiados], f):
        for k in range(3):
            if abs(v[k]) > 0.005 * mf:
                d = e[k] * np.sign(v[k]) * s * (0.35 + 0.65 * abs(v[k]) / mf)
                j.seta(x - d, x, ponta=0.16 * s)
                if escrever:
                    p.append(x - d * 1.05)
                    t.append(texto(abs(v[k]), "forca"))
        for k in range(3, 6):
            if escrever and abs(v[k]) > 0.005 * mm and mm > 1e-6 * mf:
                j.arco(x, e[k - 3] * np.sign(v[k]), 0.35 * s)
                p.append(x + 0.4 * s)
                t.append(texto(abs(v[k]), "momento"))
    return j.polydata(), com_textos(p or np.zeros((0, 3)), t)


def principais(r: an.Resultado, nome: str, face: str, xyz: np.ndarray) -> vtkPolyData:
    """Traços das tensões principais no centro de cada elemento: tração (+1) e compressão (−1)."""
    if not len(r.quads) or len(r.envoltoria(nome)) > 1:
        return poli(np.zeros((0, 3)))
    s1, s2, d1, d2 = r.principais(nome, face)
    x = xyz[quads_a_vista(r.malha)]
    c = x.mean(axis=1)
    lado = np.sqrt(np.linalg.norm(np.cross(x[:, 2] - x[:, 0], x[:, 3] - x[:, 1]), axis=1) / 2)
    top = max(float(np.percentile(np.abs(np.concatenate([s1, s2])), 98)), 1e-9)
    p, sinal = [], []
    for s, d in ((s1, d1), (s2, d2)):
        L = (np.clip(np.abs(s) / top, 0, 1) * lado * 0.62)[:, None] * d
        ok = np.abs(s) > 0.03 * top
        p.append(np.stack([c[ok] - L[ok], c[ok] + L[ok]], axis=1).reshape(-1, 3))
        sinal.append(np.sign(s[ok]))
    p = np.concatenate(p)
    pd = poli(p, np.arange(len(p)).reshape(-1, 2))
    a = numpy_to_vtk(np.concatenate(sinal), deep=True)
    a.SetName("sinal")
    pd.GetCellData().SetScalars(a)
    return pd
