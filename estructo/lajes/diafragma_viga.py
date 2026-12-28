"""PRE.23t (D-4211): a ligação da viga que passa por um vazio entre dois pedaços de laje de painéis, ou da laje a um pilar longe dela, para a força do
vento no plano (`diafragma_pre.em_pedacos`). Sem Qt.

A viga pré-moldada é articulada e chega ao pilar com folga: sozinha, só o pino do consolo a segura ao longo do eixo. Barras retas no concreto do local sobre
ela, no meio da altura da capa (ou da cinta, sem capa), vão de um pedaço ao outro e passam pelos pilares em bainhas grauteadas:
- As = N/fyd + V/(µ·fyd), com a força inteira nas barras e µ = 0,6 da face lisa (NBR 9062:2017, 7.3); na compressão, 0,85·fcd na seção da capa;
- no pedaço, traspasse com as barras da borda, mais a distância de través entre umas e outras (EN 1992-1-1:2004, 8.7.2(3)); o que passa da força delas, e
  tudo longe delas, no comprimento em que a capa a leva sem tela a mais, por um lado só da barra;
- no pilar em que a viga acaba, a ancoragem reta no graute.
As vigas em linha contam como uma só: o vazio pode ter mais de um vão, e vale a maior força entre os trechos dele.

Unidades: m, kN e MPa; bitola em mm; área em cm².
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from estructo.concreto import ancoragem as anc
from estructo.lajes import diafragma_armadura as da
from estructo.lajes import diafragma_pre as dg
from estructo.modelo.bainhas_da_capa import CONCRETO_NA_BAINHA, BainhaDaCapa

FYD = da.FYD
BORDA_PERTO = 1.50                   # m, de través: até onde as barras da borda recebem a força
MENOR_VAZIO = 0.05                   # m, sem laje ao longo do eixo
EM_LINHA = 0.02                      # m, entre os eixos de duas vigas seguidas
NA_LARGURA = 0.5                     # da largura da capa: daí para cima o pilar está no caminho das barras; abaixo, elas passam ao lado
ADIANTE = 3.0                        # m, do fim da linha até onde se procura a laje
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
    cruza: tuple = ()                # os nomes dos em que uma bainha cruza a de outra viga na mesma altura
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


@dataclass(frozen=True)
class _Linha:
    """Vigas retas em linha, de ponta a ponta. O eixo é o do meio da largura da primeira, onde quer que ela tenha sido lançada."""
    origem: tuple
    u: tuple
    comprimento: float
    vigas: tuple                     # ((viga, s0, s1), …)

    def ponto(self, s: float, q: float) -> tuple:
        return self.origem[0] + self.u[0] * s - self.u[1] * q, self.origem[1] + self.u[1] * s + self.u[0] * q

    def local(self, p) -> tuple[float, float]:
        x, y = p[0] - self.origem[0], p[1] - self.origem[1]
        return x * self.u[0] + y * self.u[1], y * self.u[0] - x * self.u[1]


def do_piso(projeto, edificio, pav, piso, altura: float, lista, bordas, pilares: dict, ocupadas, cinta: bool = False) -> list[LigacaoDaViga]:
    """Uma por trecho sem laje da linha de vigas que leva força a um pedaço. `piso.tudo`: a laje, ou a cinta dela; `altura`: da capa ou da cinta."""
    casos: dict = {}
    vigas, linhas = {v.id: v for v in pav.vigas}, _linhas(pav.vigas, pilares)
    saida, ocupadas = [], {k: list(v) for k, v in ocupadas.items()}
    soltas: dict = {}
    for d in lista:
        for ident, barra, forcas in d.por_viga:
            k = next((i for i, x in enumerate(linhas) if any(v.id == ident for v, _a, _b in x.vigas)), None)
            vaos = _vaos(linhas[k], piso, barra) if k is not None else []
            if not vaos:
                soltas.setdefault(ident, []).extend(forcas)
            for vao in vaos:
                casos.setdefault((k, vao), []).extend(forcas)
    for ident, forcas in soltas.items():
        saida.append(LigacaoDaViga(ident, vigas[ident].nome if ident in vigas else "viga", max(math.hypot(*f) for f in forcas),
                                   motivo="a viga dobra, ou o vazio não corta o eixo dela"))
    for (k, vao), forcas in casos.items():
        x = _da_linha(projeto, edificio, pav, linhas[k], vao, piso, altura, forcas, bordas, pilares, ocupadas, cinta)
        saida.append(x)
        for b in x.bainhas:
            ocupadas.setdefault(b.pilar_id, []).append(b)
    return saida


def _linhas(vigas, pilares: dict) -> list[_Linha]:
    """As vigas retas, juntas quando uma segue a outra: as pontas se encontram, ou chegam ao mesmo pilar, com pelo menos meia largura em comum."""
    from estructo.geometria.solidos import faixa_viga
    restam = []
    for v in vigas:
        a, b = (tuple(float(c) for c in p[:2]) for p in (v.pontos[0], v.pontos[-1]))
        n = math.dist(a, b)
        if n > dg.TOL and all(abs((p[0] - a[0]) * (b[1] - a[1]) - (p[1] - a[1]) * (b[0] - a[0])) / n <= 1e-3 for p in v.pontos):
            f = faixa_viga(a, b, float(v.b), v.alinhamento, float(v.excentricidade))
            nx, ny = (a[1] - b[1]) / n, (b[0] - a[0]) / n
            qs = [(p[0] - a[0]) * nx + (p[1] - a[1]) * ny for p in f]
            q = (min(qs) + max(qs)) / 2.0
            restam.append((v, (a[0] + q * nx, a[1] + q * ny), (b[0] + q * nx, b[1] + q * ny)))

    def juntas(p, q, largura: float) -> bool:
        return math.dist(p, q) <= EM_LINHA or any(max(x.distance(Point(p)), x.distance(Point(q))) <= largura / 2.0 for x in pilares.values())
    saida = []
    while restam:
        v, a, b = restam.pop(0)
        n = math.dist(a, b)
        linha = _Linha(a, ((b[0] - a[0]) / n, (b[1] - a[1]) / n), n, ((v, 0.0, n),))
        achou = True
        while achou:
            achou = False
            for k, (w, c, e) in enumerate(restam):
                (sc, qc), (se, qe) = linha.local(c), linha.local(e)
                menor = min(float(w.b), float(v.b))
                if abs(qc - qe) > EM_LINHA or (float(w.b) + float(v.b)) / 2.0 - abs(qc) < NA_LARGURA * menor:
                    continue
                s0, s1 = sorted((sc, se))
                de, ate = linha.ponto(0.0, 0.0), linha.ponto(linha.comprimento, 0.0)
                p, q = (c, e) if sc < se else (e, c)
                if s0 >= linha.comprimento - EM_LINHA and juntas(ate, p, menor):
                    linha = replace(linha, comprimento=s1, vigas=(*linha.vigas, (w, s0, s1)))
                elif s1 <= EM_LINHA and juntas(de, q, menor):
                    linha = _Linha(linha.ponto(s0, 0.0), linha.u, linha.comprimento - s0, ((w, 0.0, s1 - s0), *((x, i - s0, j - s0) for x, i, j in linha.vigas)))
                else:
                    continue
                restam.pop(k)
                achou = True
                break
        saida.append(linha)
    return saida


def _vaos(linha: _Linha, piso, barra) -> list[tuple]:
    """[(s0, s1)] dos trechos sem laje na largura da viga por que a barra passa: mais de um com uma faixa de laje no meio do vazio. Passa do fim da linha quando não há laje depois dela."""
    fim, meia = linha.comprimento + ADIANTE, max(float(v.b) for v, _a, _b in linha.vigas) / 2.0
    tira = Polygon([linha.ponto(-ADIANTE, -meia), linha.ponto(fim, -meia), linha.ponto(fim, meia), linha.ponto(-ADIANTE, meia)])
    livre = LineString([(-ADIANTE, 0.0), (fim, 0.0)])
    com_laje = piso.tudo.buffer(1e-3).intersection(tira)
    for g in getattr(com_laje, "geoms", [com_laje]):
        if g.geom_type == "Polygon" and not g.is_empty:
            ss = [linha.local(c)[0] for c in g.exterior.coords]
            s0, s1 = min(ss) + 1e-3, max(ss) - 1e-3           # sem a tolerância
            if s1 > s0:
                livre = livre.difference(Polygon([(s0, -1.0), (s1, -1.0), (s1, 1.0), (s0, 1.0)]))
    p, q = sorted(linha.local(x)[0] for x in barra)
    saida = []
    for g in getattr(livre, "geoms", [livre]):
        if g.geom_type != "LineString" or g.length <= MENOR_VAZIO:
            continue
        a, b = sorted(round(c[0], 3) for c in (g.coords[0], g.coords[-1]))
        if min(b, q) - max(a, p) > MENOR_VAZIO:
            saida.append((a, b))
    return saida


def _capa_da_viga(viga, altura: float, linha: _Linha) -> tuple[float, float] | None:
    """(q0, q1), de través à linha, do concreto do local na meia altura em que vão as barras; None se ele não chega à `altura`."""
    from estructo.geometria.secoes_pecas import altura_da_capa
    from estructo.geometria.solidos import faixa_viga
    if altura_da_capa(viga) < altura - 0.01:
        return None
    a, b = (tuple(float(c) for c in p[:2]) for p in (viga.pontos[0], viga.pontos[-1]))
    faixa = [linha.local(q)[1] for q in faixa_viga(a, b, float(viga.b), viga.alinhamento, float(viga.excentricidade))]
    meio = (min(faixa) + max(faixa)) / 2.0
    b = viga.capa_b if altura / 2.0 < float(viga.capa_h) - 1e-6 and viga.capa_b is not None else viga.capa_alma_b
    b = min(float(b) if b is not None else float(viga.peca_bs or viga.b), float(viga.b))
    return meio - b / 2.0, meio + b / 2.0


def _da_linha(projeto, edificio, pav, linha: _Linha, vao, piso, altura: float, forcas, bordas, pilares: dict, ocupadas, cinta: bool) -> LigacaoDaViga:
    u, normal, ponto = linha.u, (-linha.u[1], linha.u[0]), linha.ponto
    casos = [(abs(fx * u[0] + fy * u[1]), abs(fx * normal[0] + fy * normal[1])) for fx, fy in forcas]
    nec, n_kn, v_kn = max((da.as_da_ligacao(n, v, 1), n, v) for n, v in casos)
    dele = [v for v, s0, s1 in linha.vigas if min(s1, vao[1]) - max(s0, vao[0]) > MENOR_VAZIO]
    vazia = LigacaoDaViga(dele[0].id, ", ".join(dict.fromkeys(v.nome for v in dele)), n_kn, v_kn, nec)
    if any(float(v.dfs) or v.dfs_fim for v in dele):
        return replace(vazia, motivo="o topo da viga não está no nível do piso")
    capas = [_capa_da_viga(v, altura, linha) for v in dele]
    if None in capas:
        return replace(vazia, motivo=f"o concreto do local sobre a viga tem de ter os {altura * 100:.0f} cm da {'cinta' if cinta else 'capa da laje'}")
    faixa = max(c[0] for c in capas), min(c[1] for c in capas)
    if faixa[1] - faixa[0] < 2.0 * da.COBRIMENTO:
        return replace(vazia, motivo="as vigas em linha não têm largura em comum")
    if max(n for n, _v in casos) > 0.85 * piso.fck / 1.4 * 1000.0 * altura * (faixa[1] - faixa[0]):
        return replace(vazia, motivo="a capa da viga não leva a compressão")
    longe = linha.comprimento + 1.0
    tira = Polygon([ponto(-1.0, faixa[0]), ponto(longe, faixa[0]), ponto(longe, faixa[1]), ponto(-1.0, faixa[1])])
    passam = [_no_pilar(edificio, pav, q, pilares[q.id], linha, altura) for q in edificio.pilares if q.id in pilares and pilares[q.id].intersection(tira).area > 1e-6]
    no_caminho = [p for p in passam if min(p.q1, faixa[1]) - max(p.q0, faixa[0]) >= NA_LARGURA * (faixa[1] - faixa[0])]
    faces, soltas = [], 0
    for solta, s, sg in ((vao[0] < -dg.ENCOSTA, vao[0], -1.0), (vao[1] > linha.comprimento + dg.ENCOSTA, vao[1], 1.0)):
        ponta = 0.0 if sg < 0.0 else linha.comprimento
        if solta and any(p.s0 - dg.ENCOSTA <= min(s, ponta) and max(s, ponta) <= p.s1 + dg.ENCOSTA for p in no_caminho):
            solta = False                                     # a laje encosta no pilar em que a viga acaba
        if solta:                                             # a linha acaba sem chegar a outro pedaço
            s, soltas = ponta, soltas + 1
        perto = [p for p in no_caminho if p.s0 - dg.ENCOSTA <= s <= p.s1 + dg.ENCOSTA]
        if solta:
            fim = min(perto, key=lambda p: abs((p.s0 + p.s1) / 2.0 - s), default=None)
            if fim is None:
                return replace(vazia, motivo="a viga não acaba num pilar")
            faces.append((fim.s0 if sg < 0.0 else fim.s1, fim))
        else:
            faces.append((min([s, *(p.s0 for p in perto)]) if sg < 0.0 else max([s, *(p.s1 for p in perto)]), None))
    if soltas == 2:
        return replace(vazia, motivo="a viga vai de um pilar a outro, os dois longe da laje: confira o pino do consolo")
    porque, criterio = [], _furo_minimo(projeto, edificio)
    for phi in da.BITOLAS_LIGACAO:
        x = _com_a_bitola(replace(vazia, phi=phi), linha, faces, faixa, piso, altura, bordas, (no_caminho, [p for p in passam if p not in no_caminho]), pilares,
                          ocupadas, cinta, criterio, max(n for n, _v in casos), float(edificio.pre_moldado.pilar.fck))
        if not isinstance(x, str):
            return x
        porque.append(x)
    return replace(vazia, motivo=porque[0])


def _furo_minimo(projeto, edificio) -> float:
    from estructo.modelo import pecas_pre_moldadas as pc
    return pc._criterio("pre_moldados_furo_pino", edificio, projeto.criterios)  # noqa: SLF001


def _no_pilar(edificio, pav, pilar, planta, linha: _Linha, altura: float) -> _NoPilar:
    """`planta`: a seção dele, de `diafragma_pre.secoes_dos_pilares`."""
    from estructo.geometria.solidos import PilarDeAco
    from estructo.modelo import pecas_pre_moldadas as pc
    from estructo.modelo import topo_na_capa
    u, normal, instancias = linha.u, (-linha.u[1], linha.u[0]), edificio.instancias_de(pav.id)

    def na_viga(contorno):
        ss, qs = zip(*(linha.local(p) for p in contorno))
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


def _com_a_bitola(x: LigacaoDaViga, linha: _Linha, faces, faixa, piso, altura, bordas, passam, pilares, ocupadas, cinta, criterio, n_kn: float, fck_pilar: float):
    """`x` com as barras de `x.phi`, ou por que não cabem."""
    from estructo.modelo import pecas_pre_moldadas as pc
    phi, ponto, (no_caminho, ao_lado) = x.phi, linha.ponto, passam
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
            entra = _no_pedaco(face, sg, piso, altura, bordas, faixa, phi, n_kn, linha, cinta)
            pontas.append(face + sg * entra)
        entram.append(entra)
    s0, s1 = pontas
    dentro, ao_lado = ([p for p in lista if p.s1 > s0 and p.s0 < s1] for lista in (no_caminho, ao_lado))
    if any(p.motivo for p in dentro):
        return next(p.motivo for p in dentro if p.motivo)
    t0, t1 = max([faixa[0], *(p.q0 for p in dentro if p.cotas)]), min([faixa[1], *(p.q1 for p in dentro if p.cotas)])
    outros = unary_union([g for i, g in pilares.items() if all(p.pilar.id != i for p in dentro)]) if len(pilares) > len(dentro) else Polygon()
    laje = piso.tudo.buffer(2e-3).difference(outros)
    deles = unary_union([pilares[p.pilar.id] for p in dentro]) if dentro else Polygon()
    laje = unary_union([laje, deles.buffer(2e-3)])            # a barra pode acabar dentro de um pilar que atravessa

    def na_laje(q):
        """Se a barra em `q`, com o cobrimento, tem laje nos dois pedaços."""
        trechos = [t for t, (_face, fim) in zip(((s0 - da.COBRIMENTO, faces[0][0]), (faces[1][0], s1 + da.COBRIMENTO)), faces) if fim is None]
        return all(laje.covers(Polygon([ponto(a, q - r), ponto(b, q - r), ponto(b, q + r), ponto(a, q + r)])) for a, b in trechos)

    def na_viga(q):
        return faixa[0] + r <= q + 1e-9 and q <= faixa[1] - r + 1e-9 and all(q + r <= p.q0 or q - r >= p.q1 for p in ao_lado)
    if da._faixa(t0, t1, na_viga) is None:  # noqa: SLF001
        return "a viga e os pilares não têm largura em comum para as barras"
    livre = da._faixa(t0, t1, lambda q: na_viga(q) and na_laje(q))  # noqa: SLF001
    if livre is None:
        return "a laje do pedaço é curta para as barras entregarem a força a ela, ao longo da viga"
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
    cruza = tuple(p.pilar.nome for p in dentro if p.cotas and any(b.eixo != p.eixo and any(abs(b.cota - z) < (b.diametro + furo) / 2.0 for z, _n in p.cotas)
                                                                  for b in ocupadas.get(p.pilar.id, ())))
    return replace(x, cruza=cruza, n=n, a=tuple(round(c, 4) for c in ponto(s0, meio)), b=tuple(round(c, 4) for c in ponto(s1, meio)),
                   posicoes=tuple(round(q - faixa[0], 4) for q in posicoes), largura=round(faixa[1] - faixa[0], 4), pecas=pecas, traspasse=lt, nos_pedacos=tuple(entram),
                   bainha=furo if bainhas else 0.0, bainhas=bainhas, pilares=tuple(p.pilar.nome for p in sorted(dentro, key=lambda p: p.s0) if p.cotas))


def _no_pedaco(face: float, sg: float, piso, altura: float, bordas, faixa, phi: float, n_kn: float, linha: _Linha, cinta: bool) -> float:
    """m, da barra dentro do pedaço, além de `face`: o traspasse com as barras da borda que correm ao lado dela. O que passa da força delas, e tudo sem elas,
    vai à capa, no comprimento em que ela o leva."""
    dispensa = dg.no_graute(piso.fck, altura) if cinta else dg.resistencias(piso.fck, altura)[0]
    opcoes = [max(anc.lb(piso.fck, phi) / 1000.0, n_kn / dispensa)]
    for b in bordas:
        (sa, qa), (sb, qb) = linha.local(b.a), linha.local(b.b)
        if abs(qa - qb) > 0.02 * abs(sa - sb):
            continue
        s0, s1 = sorted((sa, sb))
        para = b.dentro[1] * linha.u[0] - b.dentro[0] * linha.u[1]
        longe = max(abs(q - f) for q in (qa, qa + para * (b.n - 1) * da.ENTRE_BARRAS) for f in faixa)
        # o traspasse corre ao lado da fila: a que começa depois da face soma a distância até ela
        ate = max(s0 - face, 0.0) if sg > 0.0 else max(face - s1, 0.0)
        entra = ate + da.traspasse(piso.fck, max(phi, b.phi)) + longe
        if longe <= BORDA_PERTO and (s1 - face if sg > 0.0 else face - s0) >= entra - dg.ENCOSTA:
            opcoes.append(max(entra, (n_kn - b.adotada * FYD / 10.0) / dispensa))
    return da._para_cima(min(opcoes))  # noqa: SLF001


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
