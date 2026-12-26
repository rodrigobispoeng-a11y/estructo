"""PRE.14: as barras do cálice calculado no visualizador «Ferros em 3D». Sem Qt.

Eixos (m) do detalhe (`aplicacoes.calice_desenho`): origem no eixo do pilar, z para cima desde o fundo da fundação. As posições N1, N2... são as
dos `itens`. No mesmo nível, os laços das paredes em y passam por baixo dos das paredes em x; os grampos ficam por dentro dos laços e a
suspensão, na face do furo, entre os grampos. Os laços do topo descem uma bitola, o lugar da defasagem do lado que fecha (`realista.da_peca`)."""
from __future__ import annotations

import math

from estructo.aplicacoes import calice_desenho as cd
from estructo.colisao import barra3d as b3
from estructo.colisao import cena as cn
from estructo.colisao import hospedeiro as hp
from estructo.colisao import realista as rl
from estructo.concreto import calice as ca

COR_PILAR = (0.55, 0.60, 0.66)
FOLGA = 1.15                                 # do diâmetro nominal ao das nervuras (`barra3d.FATOR_ENVOLVENTE`)
PILAR_ACIMA = 0.30                           # m
COS, SEN = math.cos(math.pi / 8), math.sin(math.pi / 8)


def _caixa(nome: str, x, y, z, cobrimento: float, papel: str = "") -> hp.Prisma:
    (x0, x1), (y0, y1), (z0, z1) = x, y, z
    return hp.Prisma(nome, ((x0, y0), (x1, y0), (x1, y1), (x0, y1)), z1 - z0, origem=(0.0, 0.0, z0), cobrimento=cobrimento, papel=papel)


def pilar(r) -> list:
    """O pilar dentro do cálice, só de vista."""
    d = r.dados
    base, topo = d.altura + d.colarinho - d.lemb, d.altura + d.colarinho + PILAR_ACIMA
    p = _caixa("pilar", (-d.hx / 2, d.hx / 2), (-d.hy / 2, d.hy / 2), (base, topo), 0.0)
    return [cn._solido("calice:pilar", "pilar", "pilar", cn.malha_hospedeiro(p), COR_PILAR, 0.35)]


def concreto(d) -> list[hp.Prisma]:
    """A fundação sob o furo, em volta dele e o colarinho, em caixas que não se sobrepõem. O cobrimento de cada caixa
    é o menor das suas faces: o de dentro do furo é 1 cm menor (D-2973) e o fundo também leva a suspensão sob o furo."""
    bx, by = (max(lado if lado > 0 else 2 * cd._borda(d, q, 1)[0], d.ext(q)) / 2 for q, lado in ((ca.X, d.lado_x), (ca.Y, d.lado_y)))
    ix, iy, ex, ey = d.furo_x / 2, d.furo_y / 2, d.ext_x / 2, d.ext_y / 2
    h, topo = d.altura, d.altura + d.colarinho
    fundo = min(d.fundo, h)

    def anel(nome: str, x: float, y: float, z, papel: str) -> list[hp.Prisma]:
        return [_caixa(f"{nome}-1", (-x, x), (iy, y), z, min(d.cobrimento, d.cobrimento_int), papel), _caixa(f"{nome}-2", (-x, x), (-y, -iy), z, min(d.cobrimento, d.cobrimento_int), papel),
                _caixa(f"{nome}-3", (ix, x), (-iy, iy), z, min(d.cobrimento, d.cobrimento_int), papel), _caixa(f"{nome}-4", (-x, -ix), (-iy, iy), z, min(d.cobrimento, d.cobrimento_int), papel)]
    pecas = [_caixa(f"{d.nome}-fundo", (-bx, bx), (-by, by), (0.0, fundo), min(d.cobrimento_fundo, d.cobrimento_int), "fundacao")]
    if h > fundo + 1e-6:
        pecas += anel(f"{d.nome}-fundacao", bx, by, (fundo, h), "fundacao")
    return pecas + (anel(f"{d.nome}-colarinho", ex, ey, (max(h, fundo), topo), "") if d.colarinho > 0 else [])


def barras_calice(r) -> tuple[list, list, set]:
    """Barras 3D, hospedeiros e contatos esperados do `concreto.calice.ResultadoCalice`."""
    d = r.dados
    c, ci, topo = d.cobrimento, d.cobrimento_int, d.altura + d.colarinho
    barras: list[b3.Barra3D] = []
    grupos: dict[str, list[str]] = {}
    marcas: dict[tuple, int] = {}
    for n, i in enumerate(cd.itens(r), 1):
        marcas.setdefault((i.peca, i.medidas[0]), n)

    def barra(peca: str, medida: int | None, pontos, phi: float, fechada: bool = False) -> None:
        ids = grupos.setdefault(peca, [])
        n = next(n for (p, m), n in marcas.items() if p == peca and medida in (None, m))
        ids.append(f"N{n}#{peca}{len(ids) + 1}")
        uso = "estribo" if peca in ("principal", "secundaria", "grampo") else "longitudinal"
        barras.append(b3.Barra3D(ids[-1], tuple(pontos), bitola=phi, uso=uso, fechada=fechada, papel=uso, marca=n, elemento=d.nome))

    for peca, phi, niveis in (("principal", r.phi_h, r.niveis[0]), ("secundaria", r.phi_h2, r.niveis[1])):
        f = phi / 1000.0
        for k, prof in enumerate(niveis):
            prof += f * FOLGA + rl.FOLGA_DEFASAGEM if peca == "principal" and k == 0 else 0.0
            for direcao in (ca.X, ca.Y):
                outra = ca.Y if direcao == ca.X else ca.X
                z = topo - prof - (0.0 if direcao == ca.X else f * FOLGA + 0.001)
                m = d.ext(direcao) / 2 - c - f / 2
                a, b = d.interno(outra) / 2 + ci + f / 2, d.ext(outra) / 2 - c - f / 2
                for s in (-1, 1):
                    cantos = ((-m, s * a), (m, s * a), (m, s * b), (-m, s * b))
                    barra(peca, cd._cm(d.ext(direcao) - 2 * c), [(u, v, z) if direcao == ca.X else (v, u, z) for u, v in cantos], phi, True)
    # cantos: as dobras giram com o canto e não se cruzam
    pe, z0, z1 = r.pe_canto, d.cobrimento_fundo + r.phi_canto / 2000.0 * FOLGA, topo - c
    (xi, xo), (yi, yo) = cd.centros_do_canto(r, ca.X), cd.centros_do_canto(r, ca.Y)
    dentro = cd.pe_para_dentro(r)
    for sx in (-1, 1):
        for sy in (-1, 1):
            giro = sx * sy > 0                       # a dobra da barra de dentro alterna entre x e y
            pes = ((xo, yo, 1, 0), (xo, yi, 1, 0), (xi, yo, 0, 1), (xi, yi, -1 if giro else 0, 0 if giro else -1))
            if dentro:                               # paralelas e fora da linha das outras três barras do canto
                pes = tuple((x, y, -COS, -SEN) for x, y, _dx, _dy in pes)
            for x, y, dx, dy in pes:
                p = (sx * x, sy * y)
                barra("canto", None, ((p[0] + sx * dx * pe, p[1] + sy * dy * pe, z0), (*p, z0), (*p, z1)), r.phi_canto)
    # grampos por dentro dos laços
    folga = max(r.phi_h, r.phi_h2) / 1000.0 * FOLGA + r.phi_parede / 2000.0 + 0.001
    zg, zp = topo - c - r.phi_parede / 2000.0, topo - c - cd.perna_do_grampo(r)
    for direcao in (ca.X, ca.Y):
        outra = ca.Y if direcao == ca.X else ca.X
        a, b = d.interno(outra) / 2 + ci + folga, d.ext(outra) / 2 - c - folga
        for s in (-1, 1):
            for u in cd.abscissas_dos_grampos(r, direcao):
                perfil = ((s * a, zp), (s * a, zg), (s * b, zg), (s * b, zp))
                barra("grampo", None, [(u, v, z) if direcao == ca.X else (v, u, z) for v, z in perfil], r.phi_parede)
    if r.n_susp:
        f = r.phi_susp / 1000.0
        for direcao in (ca.X, ca.Y):
            base, perna = cd.suspensao(r, direcao)
            z = d.fundo - cd.suspensao_abaixo(r) - 0.001 - (0.0 if direcao == ca.X else f * FOLGA + 0.001)
            m = base / 2 - f / 2
            for v in cd.abscissas_da_suspensao(r, direcao):
                perfil = ((-m, z + perna), (-m, z), (m, z), (m, z + perna))
                barra("suspensao", cd._cm(base), [(u, v, w) if direcao == ca.X else (v, u, w) for u, w in perfil], r.phi_susp)
    pares = [(a, b) for k, a in enumerate(grupos) for b in list(grupos)[k + 1:]] + [("principal", "principal"), ("secundaria", "secundaria"),
                                                                                    ("suspensao", "suspensao")]
    contatos = {frozenset((i, j)) for a, b in pares for i in grupos.get(a, ()) for j in grupos.get(b, ()) if i != j}
    return barras, concreto(d), contatos
