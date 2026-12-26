"""A fundação com cálice na vista 3D, no IFC, nos cortes e nos quantitativos (PRE.14b, D-3620). Sem Qt; m.

O bloco ou a sapata vira um sólido só: o maciço, mais o colarinho, menos o furo do pilar, pelo mesmo kernel da volumetria (`booleanas`). O
enchimento em volta e embaixo do pilar é outro sólido, do tipo «Enchimento do cálice»: é outro concreto, lançado na montagem."""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.geometria import poligonos as pg
from estructo.geometria.solidos import Prisma, SolidoMalha

ENCHIMENTO = "Enchimento do cálice"
QUINA = 0.02                        # rad: a rampa da sapata pode ser quase plana, e a quina dela aparece


@dataclass(frozen=True)
class EmFaixas(SolidoMalha):
    """O enchimento de um cálice. `faixas`: o mesmo concreto em prismas de seção constante, para quem só conhece a planta e duas cotas."""
    faixas: tuple[Prisma, ...] = field(default=(), kw_only=True)


@dataclass(frozen=True)
class FundacaoComCalice(EmFaixas):
    """O bloco ou a sapata; nas `faixas`, a sapata chanfrada sai como reta. `topo`: a cota da fundação sem o colarinho. `forma`: m², as
    duas faces do colarinho e as paredes do furo. `cheios`: o maciço e os colarinhos sem o furo, convexos, que recortam a viga alavanca."""
    topo: float = field(default=0.0, kw_only=True)
    forma: float = field(default=0.0, kw_only=True)
    chanfrada: bool = field(default=False, kw_only=True)
    cheios: tuple[Prisma, ...] = field(default=(), kw_only=True)


def _prisma(contorno, z0: float, z1: float):
    from estructo.geometria.booleanas import _kernel
    m3 = _kernel()
    return m3.Manifold.extrude(m3.CrossSection([list(contorno)]), z1 - z0).translate((0.0, 0.0, z0))


def _malha(solido) -> tuple[tuple, tuple]:
    m = solido.to_mesh64()
    return tuple(tuple(float(c) for c in v[:3]) for v in m.vert_properties), tuple(tuple(int(k) for k in t) for t in m.tri_verts)


def _no_lugar(classe, base: Prisma, solido, cor, **campos) -> SolidoMalha:
    """O sólido do kernel, feito na origem do desenho, de volta ao lugar da `base`."""
    from estructo.geometria.volumetria import arestas_vivas
    x0, y0 = base.contorno[0]
    vertices, triangulos = _malha(solido)
    vertices = tuple((x + x0, y + y0, z) for x, y, z in vertices)
    zs = [v[2] for v in vertices]
    return classe(campos.pop("id", base.id), base.elemento_id, campos.pop("tipo", base.tipo), base.pavimento_id, base.ocorrencia,
                  campos.pop("contorno", base.contorno), (), min(zs), max(zs), True, vertices, triangulos,
                  tuple(arestas_vivas(vertices, triangulos, QUINA)), cor, 1.0, float(solido.volume()), **campos)


def com_calices(base: Prisma, calices) -> list[Prisma]:
    """[a fundação com os cálices, o enchimento de cada um]. `base`: o maciço, prisma do bloco ou malha da sapata, já com a plataforma
    levada ao colarinho (`modelo.calices.plataforma`)."""
    from estructo.estilo3d import CORES_EXTRA
    from estructo.geometria.booleanas import _solido
    if not calices:
        return [base]
    x0, y0 = base.contorno[0]                    # em coordenadas de satélite o kernel perde casas

    def perto(contorno):
        return [(x - x0, y - y0) for x, y in contorno]
    malha = getattr(base, "vertices", ())
    topo = base.z0 + calices[0].dados.altura
    solido = _solido([(x - x0, y - y0, z) for x, y, z in malha], base.triangulos) if malha else _prisma(perto(base.contorno), base.z0, base.z1)
    for c in calices:
        if c.dados.colarinho > 0:                # desce um pouco na fundação, para as duas partes se unirem
            solido += _prisma(perto(c.colarinho), topo - min(0.01, c.dados.altura / 2), topo + c.dados.colarinho)
    enchimentos = []
    for k, c in enumerate(calices, 1):
        nivel = topo + c.dados.colarinho
        furo = _prisma(perto(c.furo), nivel - c.dados.furo, nivel + 0.01)
        solido -= furo
        if c.dados.folga > 0:
            pe, ident = nivel - c.dados.lemb, f"{base.id}:enchimento{k}"
            cheio = _prisma(perto(c.furo), nivel - c.dados.furo, nivel) - _prisma(perto(c.pilar), pe, nivel + 0.01)
            partes = tuple(Prisma(f"{ident}:faixa{n}", base.elemento_id, ENCHIMENTO, base.pavimento_id, base.ocorrencia, c.furo, furos, z0, z1)
                           for n, (furos, z0, z1) in enumerate((((), nivel - c.dados.furo, pe), ((c.pilar,), pe, nivel)), 1))
            enchimentos.append(_no_lugar(EmFaixas, base, cheio, CORES_EXTRA[ENCHIMENTO], id=ident, tipo=ENCHIMENTO, contorno=c.furo, faixas=partes))
    faixas = _faixas(base, calices, topo)
    cheios = (base, *(Prisma(f"{base.id}:colarinho{k}", base.elemento_id, base.tipo, base.pavimento_id, base.ocorrencia, c.colarinho, (),
                             topo - 0.01, topo + c.dados.colarinho) for k, c in enumerate(calices, 1) if c.dados.colarinho > 0))
    paredes = sum(_comprimento(f.furos) * f.altura + (_comprimento([f.contorno]) * f.altura if f.z0 >= topo - 1e-9 else 0.0) for f in faixas)
    plano = not malha or abs(base.volume - pg.area(base.contorno) * (topo - base.z0)) < 1e-9
    return [_no_lugar(FundacaoComCalice, base, solido, (0.72, 0.72, 0.72), faixas=faixas, topo=topo, forma=paredes,
                      chanfrada=not plano, cheios=cheios),
            *enchimentos]


def _comprimento(aneis) -> float:
    return sum(pg.comprimento([*a, a[0]]) for a in aneis)


def _faixas(base: Prisma, calices, topo: float) -> tuple[Prisma, ...]:
    """De baixo para cima, um prisma por parte e por trecho em que a planta não muda. O colarinho que cruza outro conta uma vez."""
    from shapely import get_parts, union_all
    from shapely.geometry import Polygon

    from estructo.geometria.solidos import _anti_horario
    fundos = [topo + c.dados.colarinho - c.dados.furo for c in calices]
    niveis = sorted({round(z, 9) for z in (base.z0, topo, topo + calices[0].dados.colarinho, *fundos)})
    saida = []
    for z0, z1 in zip(niveis, niveis[1:]):
        meio = (z0 + z1) / 2
        cheio = Polygon(base.contorno) if meio < topo else union_all([Polygon(c.colarinho) for c in calices])
        vazio = union_all([Polygon(c.furo) for c, z in zip(calices, fundos) if z < meio])
        for parte in get_parts(cheio.difference(vazio)):
            saida.append(Prisma(f"{base.id}:faixa{len(saida) + 1}", base.elemento_id, base.tipo, base.pavimento_id, base.ocorrencia,
                                _anti_horario(list(parte.exterior.coords)[:-1]),
                                tuple(_anti_horario(list(a.coords)[:-1]) for a in parte.interiors), z0, z1))
    return tuple(saida)


def em_faixas(prismas) -> list[Prisma]:
    """Os prismas com a fundação de cálice e o enchimento trocados pelas faixas deles."""
    return [q for p in prismas for q in (p.faixas if isinstance(p, EmFaixas) else (p,))]
