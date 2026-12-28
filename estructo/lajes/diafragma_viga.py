"""PRE.23t (D-4211): a ligação da viga que passa por um vazio entre dois pedaços de laje de painéis, ou da laje a um pilar longe dela, para a força do
vento no plano (`diafragma_pre.em_pedacos`). Sem Qt.

A viga pré-moldada é articulada e chega ao pilar com folga: sozinha, só o pino do consolo a segura ao longo do eixo. Barras retas no concreto do local sobre
ela, no meio da altura da capa (ou da cinta, sem capa), vão de um pedaço ao outro e passam pelos pilares em bainhas grauteadas:
- As = N/fyd + V/(µ·fyd), com a força inteira nas barras e µ = 0,6 da face lisa (NBR 9062:2017, 7.3); na compressão, 0,85·fcd na seção da capa;
- no pedaço, traspasse com as barras da borda, mais a distância de través entre umas e outras (EN 1992-1-1:2004, 8.7.2(3)); longe delas, o comprimento em
  que a capa leva a força sem tela a mais, por um lado só da barra;
- no pilar em que a viga acaba, a ancoragem reta no graute.

Unidades: m, kN e MPa; bitola em mm; área em cm².
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

from estructo.concreto import ancoragem as anc
from estructo.lajes import diafragma_armadura as da
from estructo.lajes import diafragma_pre as dg
from estructo.modelo.bainhas_da_capa import CONCRETO_NA_BAINHA, BainhaDaCapa

BORDA_PERTO = 1.50                   # m, de través: até onde as barras da borda recebem a força
MENOR_VAZIO = 0.05                   # m, sem laje ao longo do eixo
NO_FIM = "a viga acaba no {0}, que termina neste piso, sem concreto para a bainha: suba o pilar ou leve a força pelo pino do consolo"
GRUPO = "ligação da viga entre os pedaços da laje"


@dataclass(frozen=True)
class LigacaoDaViga:
    viga_id: str
    nome: str
    n_kn: float = 0.0                # no caso que manda, ao longo da viga
    v_kn: float = 0.0                # e de través
    necessaria: float = 0.0          # cm²
    phi: float = 0.0
    n: int = 0
    a: tuple = ()                    # as pontas da linha do meio do grupo
    b: tuple = ()
    posicoes: tuple = ()             # m, de cada barra, da face esquerda da capa da viga
    largura: float = 0.0             # m, da capa da viga
    pecas: tuple = ()                # ((início, comprimento), …), m, ao longo da linha
    traspasse: float = 0.0
    nos_pedacos: tuple = ()          # m, o que entra em cada pedaço além do pilar; 0 na ponta que acaba num pilar
    bainha: float = 0.0
    bainhas: tuple = ()
    pilares: tuple = ()              # os nomes dos que levam as bainhas
    motivo: str = ""

    @property
    def adotada(self) -> float:
        return self.n * da._area(self.phi)  # noqa: SLF001

    @property
    def maior(self) -> float:
        return max(self.n_kn, self.v_kn)


@dataclass(frozen=True)
class _NoPilar:
    pilar: object
    s0: float                        # m, ao longo da viga
    s1: float
    q0: float = 0.0                  # de través
    q1: float = 0.0
    eixo: str = ""
    sentido: float = 1.0             # do eixo de través da seção, em relação a q
    origem: float = 0.0              # q do canto da peça
    cotas: tuple = ()                # ((da barra, nível), …); vazia: as barras passam por cima dele
    topo: float = 0.0
    motivo: str = ""                 # por que as barras não passam por ele


def do_piso(projeto, edificio, pav, piso, altura: float, lista, bordas, pilares: dict, ocupadas, cinta: bool = False) -> list[LigacaoDaViga]:
    """Uma por trecho de viga sem laje que leva força. `piso.tudo`: a laje, ou a cinta dela; `altura`: da capa ou da cinta."""
    casos: dict = {}
    vigas = {v.id: v for v in pav.vigas}
    for d in lista:
        for ident, (dentro, fora), forcas in d.por_viga:
            if ident not in vigas:
                continue
            vao = _vao(vigas[ident], piso, dentro, fora)
            casos.setdefault((ident, vao), []).extend(forcas)
    saida = []
    for (ident, vao), forcas in casos.items():
        v = vigas[ident]
        saida.append(LigacaoDaViga(ident, v.nome, max(math.hypot(*f) for f in forcas), motivo="a viga dobra ou o vazio não corta o eixo dela") if vao is None else
                     _da_viga(projeto, edificio, pav, v, vao, piso, altura, forcas, bordas, pilares, ocupadas, cinta))
    return saida


def _versor(viga) -> tuple | None:
    """(origem, versor, comprimento); None na que dobra."""
    a, b = viga.pontos[0], viga.pontos[-1]
    comprimento = math.dist(a, b)
    if comprimento < dg.TOL or any(abs((p[0] - a[0]) * (b[1] - a[1]) - (p[1] - a[1]) * (b[0] - a[0])) / comprimento > 1e-3 for p in viga.pontos):
        return None
    return (float(a[0]), float(a[1])), ((b[0] - a[0]) / comprimento, (b[1] - a[1]) / comprimento), comprimento


def _vao(viga, piso, dentro, fora) -> tuple | None:
    """(s0, s1) do trecho da viga sem laje para onde sai a barra que vai de `dentro` a `fora`."""
    reta = _versor(viga)
    if reta is None:
        return None
    (x0, y0), (ux, uy), comprimento = reta
    livre = LineString([viga.pontos[0], viga.pontos[-1]]).difference(piso.tudo.buffer(1e-3))
    vaos = [sorted((round((c[0] - x0) * ux + (c[1] - y0) * uy, 3) for c in (g.coords[0], g.coords[-1]))) for g in getattr(livre, "geoms", [livre])
            if g.geom_type == "LineString" and g.length > MENOR_VAZIO]
    s, para = ((p[0] - x0) * ux + (p[1] - y0) * uy for p in (dentro, fora))
    if para > s:
        return tuple(min((v for v in vaos if v[1] > s + 1e-3), default=())) or None
    return tuple(max((v for v in vaos if v[0] < s - 1e-3), default=())) or None


def _capa_da_viga(viga, altura: float) -> tuple[float, float] | None:
    """(q0, q1), de través ao eixo lançado, do concreto do local na meia altura em que vão as barras; None se ele não chega à `altura`."""
    from estructo.geometria.secoes_pecas import altura_da_capa
    from estructo.geometria.solidos import faixa_viga
    if altura_da_capa(viga) < altura - 0.01:
        return None
    faixa = [q[1] for q in faixa_viga((0.0, 0.0), (1.0, 0.0), float(viga.b), viga.alinhamento, float(viga.excentricidade))]
    meio = (min(faixa) + max(faixa)) / 2.0
    b = viga.capa_b if altura / 2.0 < float(viga.capa_h) - 1e-6 and viga.capa_b is not None else viga.capa_alma_b
    b = min(float(b) if b is not None else float(viga.peca_bs or viga.b), float(viga.b))
    return meio - b / 2.0, meio + b / 2.0


def _da_viga(projeto, edificio, pav, viga, vao, piso, altura: float, forcas, bordas, pilares: dict, ocupadas, cinta: bool) -> LigacaoDaViga:
    (x0, y0), u, comprimento = _versor(viga)
    normal = (-u[1], u[0])
    casos = [(abs(fx * u[0] + fy * u[1]), abs(fx * normal[0] + fy * normal[1])) for fx, fy in forcas]
    nec, n_kn, v_kn = max((da.as_da_ligacao(n, v, 1), n, v) for n, v in casos)
    vazia = LigacaoDaViga(viga.id, viga.nome, n_kn, v_kn, nec)
    if float(viga.dfs) or viga.dfs_fim:
        return replace(vazia, motivo="o topo da viga não está no nível do piso")
    faixa = _capa_da_viga(viga, altura)
    if faixa is None:
        return replace(vazia, motivo=f"o concreto do local sobre a viga tem de ter os {altura * 100:.0f} cm da {'cinta' if cinta else 'capa da laje'}")
    if max(n for n, _v in casos) > 0.85 * piso.fck / 1.4 * 1000.0 * altura * (faixa[1] - faixa[0]):
        return replace(vazia, motivo="a capa da viga não leva a compressão")

    def ponto(s, q):
        return x0 + u[0] * s + normal[0] * q, y0 + u[1] * s + normal[1] * q
    passam = [_no_pilar(edificio, pav, q, pilares[q.id], (x0, y0), u, altura) for q in edificio.pilares
              if q.id in pilares and pilares[q.id].intersects(LineString([ponto(-1.0, 0.0), ponto(comprimento + 1.0, 0.0)]))]
    soltas = vao[0] <= MENOR_VAZIO, vao[1] >= comprimento - MENOR_VAZIO     # a viga acaba sem chegar a outro pedaço
    faces = []
    for solta, s, sg in ((soltas[0], vao[0], -1.0), (soltas[1], vao[1], 1.0)):
        perto = [p for p in passam if p.s0 - dg.ENCOSTA <= s <= p.s1 + dg.ENCOSTA]
        if solta:
            fim = min(perto, key=lambda p: abs((p.s0 + p.s1) / 2.0 - s), default=None)
            if fim is None:
                return replace(vazia, motivo="a viga não acaba num pilar")
            faces.append((fim.s0 if sg < 0.0 else fim.s1, fim))
        else:
            faces.append((min([s, *(p.s0 for p in perto)]) if sg < 0.0 else max([s, *(p.s1 for p in perto)]), None))
    porque, criterio = [], _furo_minimo(projeto, edificio)
    for phi in da.BITOLAS_LIGACAO:
        x = _com_a_bitola(replace(vazia, phi=phi), u, faces, faixa, piso, altura, bordas, passam, pilares, ocupadas, cinta, criterio, ponto, casos,
                          float(edificio.pre_moldado.pilar.fck))
        if not isinstance(x, str):
            return x
        porque.append(x)
    return replace(vazia, motivo=porque[0])


def _furo_minimo(projeto, edificio) -> float:
    from estructo.modelo import pecas_pre_moldadas as pc
    return pc._criterio("pre_moldados_furo_pino", edificio, projeto.criterios)  # noqa: SLF001


def _no_pilar(edificio, pav, pilar, planta, origem, u, altura: float) -> _NoPilar:
    """`planta`: a seção dele, de `diafragma_pre.secoes_dos_pilares`."""
    from estructo.geometria.solidos import PilarDeAco
    from estructo.modelo import pecas_pre_moldadas as pc
    from estructo.modelo import topo_na_capa
    normal, instancias = (-u[1], u[0]), edificio.instancias_de(pav.id)

    def na_viga(contorno):
        ss, qs = zip(*(((x - origem[0]) * u[0] + (y - origem[1]) * u[1], (x - origem[0]) * normal[0] + (y - origem[1]) * normal[1]) for x, y in contorno))
        return min(ss), max(ss), min(qs), max(qs)
    x = _NoPilar(pilar, *na_viga(planta.convex_hull.exterior.coords))
    prismas = topo_na_capa.solidos(edificio, pilar)
    deles = [next((p for p in prismas if p.z0 - 1e-3 <= i.cota - altura - 0.01 < p.z1), None) for i in instancias]
    if None in deles or any(isinstance(p, PilarDeAco) for p in prismas) or not pc._pre_moldada(pilar) or getattr(pilar, "inclinado", False):  # noqa: SLF001
        return replace(x, motivo=f"o {pilar.nome} não é pré-moldado em pé, de concreto, em todas as repetições do piso")
    if any(Polygon(p.contorno).symmetric_difference(Polygon(deles[0].contorno)).area > 1e-4 for p in deles[1:]):
        return replace(x, motivo=f"a seção do {pilar.nome} muda entre as repetições do pavimento")
    x = _NoPilar(pilar, *na_viga(deles[0].contorno), topo=max(p.z1 for p in prismas))
    if all(x.topo <= i.cota - altura + da.JUNTO_DA_JUNTA for i in instancias):
        return x                                              # as barras passam por cima
    if Polygon(deles[0].contorno).area < 0.98 * (x.s1 - x.s0) * (x.q1 - x.q0):
        return replace(x, motivo=f"a viga chega em ângulo ao {pilar.nome}, ou a seção dele não é retangular")
    c, s = math.cos(pilar.angulo), math.sin(pilar.angulo)
    em_u = abs(u[0] * c + u[1] * s) > 0.7
    de_traves = (-s, c) if em_u else (c, s)                   # o eixo da seção em que se mede a posição da bainha
    sentido = 1.0 if de_traves[0] * normal[0] + de_traves[1] * normal[1] > 0.0 else -1.0
    todos = na_viga([q for p in prismas for q in p.contorno])
    return replace(x, eixo="u" if em_u else "v", sentido=sentido, origem=todos[2] if sentido > 0.0 else todos[3],
                   cotas=tuple((round(i.cota - altura / 2.0, 4), i.cota) for i in instancias))


def _com_a_bitola(x: LigacaoDaViga, u, faces, faixa, piso, altura, bordas, passam, pilares, ocupadas, cinta, criterio, ponto, casos, fck_pilar: float):
    """`x` com as barras de `x.phi`, ou por que não cabem."""
    from estructo.modelo import pecas_pre_moldadas as pc
    phi, normal = x.phi, (-u[1], u[0])
    furo, n = pc.diametro_do_furo(phi / 1000.0, criterio), max(math.ceil(x.necessaria / da._area(phi) - 1e-9), da.MINIMA_NA_LIGACAO)  # noqa: SLF001
    r = da.COBRIMENTO + phi / 2000.0
    pontas, entram = [], []
    for (face, fim), sg in zip(faces, (-1.0, 1.0)):
        if fim is not None:
            if fim.motivo:
                return fim.motivo
            if not fim.cotas or fim.topo - max(z for z, _n in fim.cotas) < furo / 2.0 + CONCRETO_NA_BAINHA - 1e-3:
                return NO_FIM.format(fim.pilar.nome)
            if fim.s1 - fim.s0 - da.COBRIMENTO < anc.lb(min(da.FCK_GRAUTE, fck_pilar), phi) / 1000.0 - 1e-9:
                return f"a barra não ancora na largura do {fim.pilar.nome}: alargue-o ou use placa e porca na face de fora"
            entra = 0.0
            pontas.append(face - sg * da.COBRIMENTO)
        else:
            entra = _no_pedaco(face, sg, piso, altura, bordas, faixa, phi, max(c[0] for c in casos), ponto, u, normal, cinta)
            pontas.append(face + sg * entra)
        entram.append(entra)
    s0, s1 = pontas
    dentro = [p for p in passam if p.s1 > s0 and p.s0 < s1]
    if any(p.motivo for p in dentro):
        return next(p.motivo for p in dentro if p.motivo)
    t0, t1 = max([faixa[0], *(p.q0 for p in dentro if p.cotas)]), min([faixa[1], *(p.q1 for p in dentro if p.cotas)])
    outros = unary_union([g for i, g in pilares.items() if all(p.pilar.id != i for p in dentro)]) if len(pilares) > len(dentro) else Polygon()
    laje = piso.tudo.buffer(2e-3).difference(outros)
    deles = unary_union([pilares[p.pilar.id] for p in dentro]) if dentro else Polygon()
    laje = unary_union([laje, deles.buffer(2e-3)])

    def na_laje(q):
        """Se a barra em `q`, com o cobrimento, tem laje nos dois pedaços."""
        trechos = [t for t, (_face, fim) in zip(((s0 - da.COBRIMENTO, faces[0][0]), (faces[1][0], s1 + da.COBRIMENTO)), faces) if fim is None]
        return all(laje.covers(Polygon([ponto(a, q - r), ponto(b, q - r), ponto(b, q + r), ponto(a, q + r)])) for a, b in trechos)
    livre = da._faixa(t0, t1, lambda q: faixa[0] + r <= q + 1e-9 and q <= faixa[1] - r + 1e-9 and na_laje(q))  # noqa: SLF001
    if livre is None:
        return "não há laje nos pedaços, ao longo da viga, para o comprimento das barras"
    # as bainhas que já passam por esses pilares, na largura da viga
    tomadas = [BainhaDaCapa(p.pilar.id, b.cota, p.eixo, p.origem + p.sentido * b.posicao, b.diametro, b.barra)
               for p in dentro for b in ocupadas.get(p.pilar.id, ()) if p.cotas and b.eixo == p.eixo
               and any(abs(b.cota - z) < (b.diametro + furo) / 2.0 + CONCRETO_NA_BAINHA for z, _n in p.cotas)]
    posicoes = da._lugares(n, t0, t1, furo, tomadas, 0.0, livre)  # noqa: SLF001
    if posicoes is None:
        return f"{n} barras ø {phi:g} em bainhas de ø{furo * 1000:.0f} mm não cabem na largura comum à viga e aos pilares".replace(".", ",")
    lt = da.traspasse(piso.fck, phi)
    pecas = _dividir(s0, s1, lt, [(p.s0, p.s1) for p in dentro if p.cotas])
    if pecas is None:
        return "as emendas das barras caem dentro dos pilares"
    bainhas = tuple(BainhaDaCapa(p.pilar.id, z, p.eixo, round((q - p.origem) * p.sentido, 4), furo, phi, GRUPO, min(q - p.q0, p.q1 - q), p.topo - z, nivel)
                    for p in dentro for z, nivel in p.cotas for q in posicoes)
    if any(not b.cabe for b in bainhas):
        curto = next(p.pilar.nome for p in dentro if p.cotas and any(not b.cabe for b in bainhas if b.pilar_id == p.pilar.id))
        return f"o {curto} termina no nível do piso, sem concreto acima da bainha: suba-o ou pare-o no fundo da capa"
    meio = (posicoes[0] + posicoes[-1]) / 2.0
    return replace(x, n=n, a=tuple(round(c, 4) for c in ponto(s0, meio)), b=tuple(round(c, 4) for c in ponto(s1, meio)),
                   posicoes=tuple(round(q - faixa[0], 4) for q in posicoes), largura=round(faixa[1] - faixa[0], 4), pecas=pecas, traspasse=lt, nos_pedacos=tuple(entram),
                   bainha=furo if bainhas else 0.0, bainhas=bainhas, pilares=tuple(p.pilar.nome for p in sorted(dentro, key=lambda p: p.s0) if p.cotas))


def _no_pedaco(face: float, sg: float, piso, altura: float, bordas, faixa, phi: float, n_kn: float, ponto, u, normal, cinta: bool) -> float:
    """m, da barra dentro do pedaço, além de `face`: o traspasse com as barras da borda que correm ao lado dela ou, sem elas, o comprimento em que a
    capa leva a força."""
    perto = []
    o = ponto(0.0, 0.0)
    for b in bordas:
        ub = da._versor(b.a, b.b)  # noqa: SLF001
        if abs(ub[0] * u[1] - ub[1] * u[0]) > 0.02:
            continue
        ss = sorted((p[0] - o[0]) * u[0] + (p[1] - o[1]) * u[1] for p in (b.a, b.b))
        q0 = (b.a[0] - o[0]) * normal[0] + (b.a[1] - o[1]) * normal[1]
        q1 = q0 + (b.dentro[0] * normal[0] + b.dentro[1] * normal[1]) * (b.n - 1) * da.ENTRE_BARRAS
        longe = max(abs(q - f) for q in (q0, q1) for f in faixa)
        # do lado do pedaço, a fila corre pelo menos o traspasse; ela pode começar só depois do pilar
        ao_lado = ss[1] - max(ss[0], face) if sg > 0.0 else min(ss[1], face) - ss[0]
        entra = da._para_cima(da.traspasse(piso.fck, max(phi, b.phi)) + longe)  # noqa: SLF001
        if longe <= BORDA_PERTO and ao_lado >= entra - dg.ENCOSTA:
            perto.append(entra)
    if perto:
        return min(perto)
    dispensa = dg.no_graute(piso.fck, altura) if cinta else dg.resistencias(piso.fck, altura)[0]
    return da._para_cima(max(anc.lb(piso.fck, phi) / 1000.0, n_kn / dispensa))  # noqa: SLF001


def _dividir(s0: float, s1: float, lt: float, pilares) -> tuple | None:
    """((início, comprimento), …), em cm inteiros, das barras de até 12 m com as emendas fora dos pilares."""
    total = s1 - s0
    if total <= da.BARRA + 1e-9:
        return ((0.0, math.floor(total * 100.0 + 1e-6) / 100.0),)
    fora = [(a - s0 - da.COBRIMENTO, b - s0 + da.COBRIMENTO) for a, b in pilares]
    for limite in (da.BARRA - 0.5 * k for k in range(13)):
        saida, inicio = [], 0.0
        while total - inicio > limite + 1e-9:
            fim = inicio + limite
            while fim - lt > inicio + 1.0 and any(a < fim and fim - lt < b for a, b in fora):
                fim -= 0.05
            if fim - lt <= inicio + 1.0:
                break
            saida.append((round(inicio, 4), round(fim - inicio, 2)))
            inicio = fim - lt
        else:
            if total - inicio >= max(2.0 * lt, 2.0) - 1e-6:
                return (*saida, (round(inicio, 4), math.floor((total - inicio) * 100.0 + 1e-6) / 100.0))
    return None
