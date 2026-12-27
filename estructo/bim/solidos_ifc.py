"""O corpo extrudado do IFC, com os recortes por planos e as aberturas, em faces planas (AS.2e). Sem Qt.

O Advance Steel e outros gravam o perfil como a seção extrudada, cortada por semiespaços (`IfcBooleanClippingResult`), com um
`IfcOpeningElement` por furo ou recorte. O IfcOpenShell só faz a malha dos sólidos simples, uma vez para cada forma diferente; os cortes são
do manifold3d, e as peças de mesma forma dividem o resultado. A forma que não couber aqui devolve None, e quem chama usa a malha geral.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np

SIMPLES = ("IfcExtrudedAreaSolid", "IfcRevolvedAreaSolid", "IfcFacetedBrep", "IfcPolygonalFaceSet", "IfcTriangulatedFaceSet")
CORPO = (None, "", "Body", "Facetation")
FOLGA = 0.01                  # mm: o que o corte deixa mais fino que isto é sobra de arredondamento
NO_PLANO = 1.0 - 1e-7         # cosseno entre as normais de dois triângulos da mesma face
VOLUME_MINIMO = 1.0           # mm³


class _NaoCabe(ValueError):
    """A forma é de outro tipo ou não fecha."""


def nome_da_secao(e) -> str:
    """O nome da seção extrudada («W 530x92.0»); "" quando o corpo é de outra forma ou não tem nome."""
    for i in _itens(e):
        while i.is_a("IfcBooleanResult"):
            i = i.FirstOperand
        if i.is_a("IfcSweptAreaSolid"):
            return (i.SweptArea.ProfileName or "").strip()
    return ""


def _itens(e) -> list:
    return [i for r in e.Representation.Representations if r.RepresentationIdentifier in CORPO for i in r.Items]


def lugar_no_arquivo(o) -> np.ndarray:
    """A matriz (4 × 4, na unidade do arquivo) de um `IfcLocalPlacement`. O `RefDirection` só dá o plano do eixo x, que é a projeção dele na
    perpendicular ao `Axis` (IFC4, `IfcBuildAxes`); o `get_local_placement` do IfcOpenShell não projeta, e a seção sai deformada (AS.2h)."""
    import ifcopenshell.util.placement as up
    if o is None or not o.is_a("IfcLocalPlacement") or not o.RelativePlacement.is_a("IfcAxis2Placement3D"):
        return np.array(up.get_local_placement(o), float)
    p = o.RelativePlacement
    z = np.array(p.Axis.DirectionRatios if p.Axis else (0.0, 0.0, 1.0), float)
    x = np.array(p.RefDirection.DirectionRatios if p.RefDirection else (1.0, 0.0, 0.0), float)
    z /= np.linalg.norm(z)
    x /= np.linalg.norm(x)
    if np.linalg.norm(np.cross(z, x)) < 1e-9:                # paralelos: o arquivo não diz para onde vai o x
        x = np.array((0.0, 0.0, 1.0) if abs(z[0]) > 0.9 else (1.0, 0.0, 0.0))
    x -= (x @ z) * z
    x /= np.linalg.norm(x)
    m = np.eye(4)
    m[:3, :3] = np.column_stack([x, np.cross(z, x), z])
    m[:3, 3] = p.Location.Coordinates
    return m if o.PlacementRelTo is None else lugar_no_arquivo(o.PlacementRelTo) @ m


class Solidos:
    """Os corpos de um arquivo; guarda as formas já feitas. `escala`: mm por unidade de comprimento dele."""

    def __init__(self, escala: float) -> None:
        import ifcopenshell.geom
        self.geom, self.op = ifcopenshell.geom, ifcopenshell.geom.settings()
        self.escala = escala
        self.simples: dict = {}
        self.prontos: dict = {}

    def faces(self, e, m: np.ndarray) -> list | None:
        """As faces de `e`, nos eixos dele e em mm; None quando a forma não cabe aqui. `m`: os eixos dele no arquivo, em mm."""
        try:
            pedacos = [self._abrir(i) for i in _itens(e)]
            if not pedacos:
                return None
            vazios = []
            volta = None
            for r in getattr(e, "HasOpenings", ()) or ():
                o = r.RelatedOpeningElement
                if o.Representation is None:
                    continue
                volta = np.linalg.inv(m) if volta is None else volta
                lugar = volta @ self._lugar(o)
                for i in _itens(o):
                    forma, planos, menos = self._abrir(i)
                    if planos or menos:
                        raise _NaoCabe("abertura com recorte")
                    vazios.append((forma, tuple((np.round(lugar[:3], 5) + 0.0).ravel().tolist())))
            chave = (tuple(pedacos), tuple(sorted(vazios)))
            if chave not in self.prontos:
                self.prontos[chave] = self._cortar(pedacos, vazios)
            return self.prontos[chave]
        except (_NaoCabe, RuntimeError, ValueError, KeyError):
            return None

    def _lugar(self, o) -> np.ndarray:
        lugar = lugar_no_arquivo(o.ObjectPlacement)
        lugar[:3, 3] *= self.escala
        return lugar

    def _abrir(self, i) -> tuple:
        """(a forma simples, os planos que a cortam, as formas tiradas dela)."""
        planos, menos = [], []
        while i.is_a("IfcBooleanResult"):
            b = i.SecondOperand
            if i.Operator != "DIFFERENCE":
                raise _NaoCabe(i.Operator)
            if b.is_a() == "IfcHalfSpaceSolid" and b.BaseSurface.is_a("IfcPlane"):
                planos.append(self._plano(b))
            else:
                menos.append(self._forma(b))
            i = i.FirstOperand
        return self._forma(i), tuple(sorted(planos)), tuple(sorted(menos))

    def _plano(self, b) -> tuple:
        """(normal, distância) do lado que fica: o semiespaço tirado está contra a normal quando a concordância é verdadeira."""
        p = b.BaseSurface.Position
        n = np.array(p.Axis.DirectionRatios if p.Axis else (0.0, 0.0, 1.0), float)
        n /= np.linalg.norm(n) * (1.0 if b.AgreementFlag else -1.0)
        return (*(np.round(n, 9) + 0.0).tolist(), round(float(n @ np.array(p.Location.Coordinates, float)) * self.escala, 5) + 0.0)

    def _forma(self, i) -> str:
        """A chave da forma simples: a mesma para sólidos iguais escritos mais de uma vez no arquivo."""
        if i.is_a() not in SIMPLES:
            raise _NaoCabe(i.is_a())
        chave = repr(_conteudo(i))
        if chave not in self.simples:
            self.simples[chave] = self._malha(i)
        if self.simples[chave] is None:
            raise _NaoCabe("o sólido não fecha")
        return chave

    def _malha(self, i):
        from estructo.geometria.booleanas import solido_da_malha
        try:
            g = self.geom.create_shape(self.op, i)
            s = solido_da_malha(np.round(np.array(g.verts).reshape(-1, 3) * 1000.0, 5), np.array(g.faces).reshape(-1, 3))
        except (RuntimeError, ValueError):
            return None
        return s if s.volume() > VOLUME_MINIMO else None

    def _cortar(self, pedacos, vazios) -> list:
        tirar = [self.simples[forma].transform(np.array(lugar).reshape(3, 4)) for forma, lugar in vazios]
        faces = []
        for forma, planos, menos in pedacos:
            s = self.simples[forma]
            for *n, d in planos:
                s = s.trim_by_plane(n, d)
            fora = [*(self.simples[x] for x in menos), *tirar]
            if fora:
                from manifold3d import Manifold, OpType
                s = Manifold.batch_boolean([s, *fora], OpType.Subtract)
            if s.volume() > VOLUME_MINIMO:
                faces += faces_do_solido(s)
        return faces


def _conteudo(x):
    """Os valores da entidade e das que ela usa, sem o número da linha nem o nome da seção."""
    if isinstance(x, tuple):
        return tuple(map(_conteudo, x))
    if not hasattr(x, "is_a"):
        return round(x, 6) + 0.0 if isinstance(x, float) else x
    pula = 1 if x.is_a("IfcProfileDef") else -1
    return (x.is_a(), *(_conteudo(x[k]) for k in range(len(x)) if k != pula))


def faces_do_solido(s) -> list[np.ndarray]:
    """As faces planas do `Manifold`: o contorno de cada uma, com os furos ligados a ele por um caminho de ida e volta."""
    m = s.simplify(FOLGA).to_mesh64()
    v, t = np.array(m.vert_properties)[:, :3], np.array(m.tri_verts, int)
    n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    tamanho = np.linalg.norm(n, axis=1)
    n = n / np.maximum(tamanho, 1e-12)[:, None]
    tris = t.tolist()
    de = {(a, b): k for k, (p, q, r) in enumerate(tris) for a, b in ((p, q), (q, r), (r, p))}
    pai = list(range(len(tris)))

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i
    arestas = [(k, de[b, a]) for (a, b), k in de.items() if a < b]
    if arestas:
        pares = np.array(arestas)
        juntos = np.einsum("ij,ij->i", n[pares[:, 0]], n[pares[:, 1]]) > NO_PLANO
        for a, b in pares[juntos].tolist():
            pai[raiz(a)] = raiz(b)
    borda = defaultdict(lambda: defaultdict(list))
    for (a, b), k in de.items():
        g = raiz(k)
        if raiz(de[b, a]) != g:
            borda[g][a].append(b)
    return [_ligar(v, _aneis(proximo)) for proximo in borda.values()]


def _aneis(proximo) -> list[list[int]]:
    """Os contornos fechados da borda; o que passa duas vezes no mesmo vértice é partido nele."""
    aneis = []
    while proximo:
        a = next(iter(proximo))
        caminho, onde = [a], {a: 0}
        while caminho:
            a = caminho[-1]
            b = proximo[a].pop()
            if not proximo[a]:
                del proximo[a]
            if b in onde:
                aneis.append(caminho[onde[b]:])
                for x in caminho[onde[b] + 1:]:
                    del onde[x]
                del caminho[onde[b] + 1:]
                if b not in proximo:
                    break
            else:
                onde[b] = len(caminho)
                caminho.append(b)
    return aneis


def _ligar(v: np.ndarray, aneis) -> np.ndarray:
    pontos = [v[a] for a in aneis]
    if len(pontos) > 1:
        area = [np.linalg.norm(np.cross(p - p[0], np.roll(p, -1, 0) - p[0]).sum(0)) for p in pontos]
        fora = int(np.argmax(area))
        pontos.insert(0, pontos.pop(fora))
    return ligar_aneis(pontos)


def ligar_aneis(aneis) -> np.ndarray:
    """O contorno com os furos ligados a ele por um caminho de ida e volta."""
    a = aneis[0]
    for b in aneis[1:]:
        a = np.vstack([a, a[:1], b, b[:1], a[:1]]) if len(b) >= 3 else a
    return a
