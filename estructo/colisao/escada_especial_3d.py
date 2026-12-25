"""K.9d6 e K.9d7 (D-2803 e D-2804): as barras das escadas especiais em 3D, a partir do detalhe (`aplicacoes.escada_especial_desenho`).
Sem Qt.

As formas, as quantidades e as posições são as gravadas no documento; nada é recalculado. Sistema local, o do motor
(`escadas_especiais.analise`): origem no meio do pé, x na subida do primeiro lance, y para a esquerda, z = 0 no piso do pé. Com o giro para
a direita, y troca de sinal.

- Em L e em U cada barra fica num plano vertical paralelo a um dos lances. O detalhe põe famílias diferentes na mesma linha da
  largura (a de cima e a de baixo do lance, a do patamar que entra nele): no 3D a seguinte encosta ao lado da que já está lá.
- Na helicoidal a barra corre no raio dela, a uma distância constante da face: a rampa é mais em pé na borda de dentro. Nos apoios segue
  reta, na tangente da ponta.
- Com viga (degrau em balanço e viga central), as barras da viga correm no plano da subida e as dos degraus, na largura. A do degrau que
  cairia em cima de uma da viga anda no piso; o U da ligação e o estribo da viga andam ao longo dela.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from types import SimpleNamespace

from estructo.aplicacoes import escada_especial_armacao as ea
from estructo.aplicacoes import escada_especial_desenho as des
from estructo.colisao import barra3d as b3
from estructo.colisao import distancia as dist
from estructo.colisao import hospedeiro as hp
from estructo.escadas_especiais import analise as an
from estructo.escadas_especiais import dimensionamento as di

ENCOSTA = 2e-6                    # m: os pontos do detalhe vêm arredondados a 1 µm, e encostar não é choque
FOLGA = 0.001                    # m entre barras lado a lado, como na escada lisa (D-554)
COBRIMENTO_ACEITO = 0.015        # m, como nas lajes (D-554 item 4)
CURVA = 0.002                    # m
ENCOSTADAS = 0.004               # m livres entre duas barras paralelas: até aqui, uma se apoia na outra
PASSO, DESVIO = 0.002, 0.05      # m: quanto a barra anda por vez, e no máximo, para não cruzar as da outra direção
CORRE = 0.06                     # m: quanto o estribo corre na rampa para não cortar uma barra
PASSO_ARCO, FLECHA = math.radians(3.0), 0.0007    # a barra da helicoidal em planta: 3°, ou menos para a flecha da corda (m) no raio de fora
PERTO = 0.03                     # m, no raio da barra: nó do arco mais perto que isto de uma dobra não deixaria lugar para ela
TRECHOS_DO_ESTRIBO = 8           # na helicoidal, os ramos de cima e de baixo do estribo acompanham a face


@dataclass(frozen=True)
class _Barra:
    """Uma barra no plano vertical dela: pontos (h, z) e a posição `v` na perpendicular do plano, entre `lo` e `hi`."""
    peca: ea.Barra
    pontos: tuple
    v: float
    lo: float
    hi: float
    pino: float | None = None    # mm; None = o da norma


def armacao_do_documento(doc) -> ea.Armacao:
    """A armação gravada no documento, com o que o desenho e o 3D usam dela."""
    ap = doc.aplicacao or {}
    dados = ap.get("dados")
    if not isinstance(dados, dict) or not ap.get("pecas"):
        raise ValueError("documento da escada sem os dados da aplicação (refaça o detalhe)")
    e = an.EscadaEspecial(**dados["escada"])
    return ea.Armacao(e, SimpleNamespace(parametros=di.Parametros(**dados["parametros"])), ea.Apoio(**dados["pe"]),
                      [ea.Barra(**p) for p in ap["pecas"]], apoio_topo=ea.Apoio(**dados["topo"]), direita=dados.get("giro") == "Direita")


def colocar(arm: ea.Armacao, nome: str) -> tuple[list, list, set]:
    """(barras, hospedeiros, contatos) no sistema local da escada."""
    tipo = arm.escada.tipo
    return (_helicoidal if tipo == "Helicoidal" else _com_viga if tipo in an.COM_VIGA else _com_patamar)(arm, nome)


# ------------------------------------------------------------------------------------------------- barras lado a lado
def _distancia(p, q) -> float:
    """m entre duas linhas quebradas no plano (h, z)."""
    a, b = ([(x, z, 0.0) for x, z in pts] for pts in (p, q))
    return min(dist.segmentos(a0, a1, b0, b1)[0] for a0, a1 in zip(a, a[1:]) for b0, b1 in zip(b, b[1:]))


def _lado_a_lado(novas: list[_Barra], postas: list, outras=()) -> None:
    """Põe as `novas` em `postas`, [(_Barra, v)] do mesmo plano: cada uma fica no lugar do detalhe ou, se outra já passa ali, no lugar
    livre mais perto. `outras`: as já postas do plano perpendicular."""
    longe: dict = {}                                       # as formas se repetem na largura: uma conta por par de formas

    def cruzam(a: _Barra, b: _Barra) -> bool:
        soma = (a.peca.bitola + b.peca.bitola) / 2000
        chave = (a.pontos, b.pontos)
        if chave not in longe:
            longe[chave] = longe[chave[::-1]] = _distancia(*chave)
        return longe[chave] < soma + CURVA                 # a dobra corta o canto da linha quebrada
    for b in novas:
        v0 = min(max(b.v, b.lo), b.hi)
        atravessam = _cruzamentos(b, outras)

        def choques(v):
            return [(vj, _passo(b, a)) for a, vj in postas if abs(v - vj) < _passo(b, a) - 1e-7 and cruzam(b, a)]

        def lugar(cruzamentos):                            # do mais perto para o mais longe; cada choque propõe os dois lados dele
            testar, vistos = [v0], set()
            while testar:
                testar.sort(key=lambda x: abs(x - v0))
                x = testar.pop(0)
                lados = [y for vj, passo in choques(x) for y in (vj - passo, vj + passo)]
                if any(_distancia(((x, z), (x, z)), pts) < soma - 1e-5 for z, soma, pts in cruzamentos):
                    lados += [x - PASSO, x + PASSO] if abs(x - v0) < DESVIO else []
                elif not lados:
                    return x
                for y in lados:
                    if b.lo - 1e-9 <= y <= b.hi + 1e-9 and round(y, 7) not in vistos:
                        vistos.add(round(y, 7))
                        testar.append(y)
            return None
        v = lugar(atravessam)
        if v is None and atravessam:                       # as da outra direção tomam toda a volta: ao menos fora das paralelas
            v = lugar(())
        postas.append((b, v0 if v is None else v))         # sem lugar: fica no do detalhe e o choque aparece


def _passo(a: _Barra, b: _Barra) -> float:
    return (a.peca.bitola + b.peca.bitola) / 2000 + FOLGA


def _cruzamentos(b: _Barra, outras) -> list[tuple]:
    """(z de `b` onde passa a outra, soma dos raios, forma da outra) das barras do plano perpendicular, sem repetição."""
    saida = set()
    for a, va in outras:
        for (h0, z0), (h1, z1) in zip(b.pontos, b.pontos[1:]):
            if min(h0, h1) - 1e-9 <= va <= max(h0, h1) + 1e-9 and abs(h1 - h0) > 1e-9:
                saida.add((round(z0 + (z1 - z0) * (va - h0) / (h1 - h0), 6), (a.peca.bitola + b.peca.bitola) / 2000, a.pontos))
    return list(saida)


def _barra(nome: str, peca: ea.Barra, k: int, pontos, estribo: bool = False, **kw) -> b3.Barra3D:
    uso = "estribo" if estribo else "longitudinal"
    return b3.Barra3D(f"N{peca.marca}#{k}", tuple(tuple(map(float, p)) for p in pontos), bitola=float(peca.bitola),
                      aco="50A" if peca.bitola > 5 else "60A", uso=uso, fechada=estribo, papel=uso, marca=peca.marca, elemento=nome,
                      cobrimento_aceito=COBRIMENTO_ACEITO, sem_c2=True, **kw)


def _numerar(nome: str, postas: list, por, contagem: dict, **kw) -> tuple[list, set]:
    """(as barras de um plano, em 3D por `por(barra, v)`; os contatos das que estão lado a lado)."""
    ordem = sorted(range(len(postas)), key=lambda i: (postas[i][0].peca.marca, postas[i][1]))
    saida, contatos = [], set()
    for i in ordem:
        b, v = postas[i]
        contagem[b.peca.marca] = contagem.get(b.peca.marca, 0) + 1
        saida.append((b, v, _barra(nome, b.peca, contagem[b.peca.marca], por(b, v), pino=b.pino, **kw)))
    na_largura = sorted(saida, key=lambda x: x[1])
    maior = max((b.peca.bitola for b, _v, _x in saida), default=0.0) / 1000 + ENCOSTADAS
    for i, (a, va, x) in enumerate(na_largura):
        for b, vb, y in na_largura[i + 1:]:
            if vb - va > maior:
                break
            if vb - va < (a.peca.bitola + b.peca.bitola) / 2000 + ENCOSTADAS:
                contatos.add(frozenset((x.id, y.id)))
    return [x for _b, _v, x in saida], contatos


def _estribos(arm: ea.Armacao, ln: ea.Lance) -> list[tuple]:
    """(peça, k, s, z do pé do estribo k no fundo do lance)."""
    peca = next(b for b in arm.da_vista(ln.nome) if b.familia == "estribo")
    (s0, z0), (s1, z1) = des.linha_dos_estribos(arm, ln)
    n = peca.quantidade
    f = [i / (n - 1) if n > 1 else 0.5 for i in range(n)]
    return [(peca, i + 1, s0 + (s1 - s0) * t, z0 + (z1 - z0) * t) for i, t in enumerate(f)]


def _estribo_livre(s: float, z: float, partes, bitola: float, tg: float, lim=(-math.inf, math.inf),
                   folga: float = -1e-5) -> tuple[float, float]:
    """O pé (s, z) do estribo, corrido na rampa até `CORRE`, com s em `lim`, se um ramo dele corta uma barra. `partes`: [(ramo, formas das
    barras que passam nele)], o ramo em pontos (s, z) a partir do pé. Sem lugar, fica no do detalhe."""
    for i in range(round(CORRE / PASSO) + 1):
        for ds in ((i * PASSO, -i * PASSO) if i else (0.0,)):
            if lim[0] - 1e-9 <= s + ds <= lim[1] + 1e-9 and all(
                    _distancia([(s + ds + a, z + ds * tg + d) for a, d in ramo], pts) >= (bitola + fi) / 2000 + folga
                    for ramo, formas in partes for pts, fi in formas):
                return s + ds, z + ds * tg
    return s, z


# -------------------------------------------------------------------------------------------------------- em L e em U
@dataclass(frozen=True)
class _Lugar:
    """O lance em planta: o pé no eixo, a direção da subida e a esquerda dela, já com o giro da escada."""
    x: float
    y: float
    u: tuple
    esq: tuple
    z: float

    def ponto(self, s: float, v: float, z: float) -> tuple:
        return (self.x + s * self.u[0] + v * self.esq[0], self.y + s * self.u[1] + v * self.esq[1], self.z + z)

    def prismas(self, polis, v0: float, v1: float, c: float) -> list:
        """Os polígonos (s, z) em pedaços convexos, de v0 a v1 na largura: o cobrimento só desconta a face coberta por vizinho convexo."""
        w = (self.u[1], -self.u[0])                        # u × z
        ini = v0 if w[0] * self.esq[0] + w[1] * self.esq[1] > 0 else v1
        return [hp.Prisma("", parte, v1 - v0, origem=self.ponto(0.0, ini, 0.0), eixo_u=(*self.u, 0.0), eixo_v=(0.0, 0.0, 1.0),
                          cobrimento=c, papel="laje") for parte in _convexos(polis)]


def _convexos(polis) -> list[tuple]:
    """A união dos polígonos em fatias verticais, uma por trecho entre vértices: trapézios."""
    from shapely import set_precision
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union
    # numa grade de 0,01 mm: o mesmo vértice calculado por dois caminhos não vira uma fatia
    tudo = set_precision(unary_union([Polygon(p).buffer(0) for p in polis]), 1e-5)
    partes = getattr(tudo, "geoms", [tudo])
    xs = sorted({x for g in partes for x, _z in g.exterior.coords})
    _x0, z0, _x1, z1 = tudo.bounds
    saida = []
    for a, b in zip(xs, xs[1:]):
        corte = tudo.intersection(box(a, z0 - 1, b, z1 + 1))
        saida += [tuple(p for p, ant in zip(g.exterior.coords[1:], g.exterior.coords) if math.dist(p, ant) > 1e-7)
                  for g in getattr(corte, "geoms", [corte]) if g.area > 1e-8]
    return saida


def _com_patamar(arm: ea.Armacao, nome: str) -> tuple[list, list, set]:
    e, c = arm.escada, arm.resultado.parametros.cobrimento
    l1, l2 = ea.lances(e)
    b, b2, h, hp_, L1, em_u = e.largura, e.b2, e.espessura, e.espessura_de("Patamar"), e.planta_1, e.tipo == "Em U"
    g = -1.0 if arm.direita else 1.0
    fundo = e.patamar_x                                    # do patamar, na subida do primeiro lance
    y1 = e.patamar_y - b / 2                               # a borda dele do lado do giro
    eixo2 = b / 2 + e.vao_central + b2 / 2                 # em U, o eixo do segundo lance
    lugar1 = _Lugar(0.0, 0.0, (1.0, 0.0), (0.0, g), 0.0)
    lugar2 = _Lugar(L1, g * eixo2, (-1.0, 0.0), (0.0, -g), l1.H) if em_u else \
        _Lugar(L1 + b2 / 2, g * b / 2, (0.0, g), (-1.0, 0.0), l1.H)
    barras, contatos, contagem = [], set(), {}

    # plano x: o primeiro lance, a direção 1 do patamar e, em U, o segundo lance. Plano y: a direção 2 e, em L, o segundo lance
    planos: dict = {"x": [], "y": []}
    longas = [p for p in arm.barras if p.familia != "estribo"]
    no_patamar = {"x": [p for p in longas if p.vista == "Lance 1" or p.vista == "Lance 2" and em_u or p.vista == "Patamar" and p.direcao == 1],
                  "y": [p for p in longas if p.vista == "Lance 2" and not em_u or p.vista == "Patamar" and p.direcao == 2]}
    phi = {k: max((p.bitola for p in ps), default=0.0) for k, ps in no_patamar.items()}
    # os ganchos do patamar e os estribos abraçam a barra de canto (pino = ø dela, D-550)
    menor = {k: min((p.bitola for p in ps), default=None) for k, ps in no_patamar.items()}
    estribo = {ln.nome: next(p.bitola for p in arm.da_vista(ln.nome) if p.familia == "estribo") for ln in (l1, l2)}
    for eixo, pecas in no_patamar.items():
        for p in pecas:
            lance = p.vista if p.vista != "Patamar" else next((ln.nome for ln in (l1, l2) if p.familia.endswith(ln.nome)), "")
            pts, vs = p.pontos, list(p.posicoes)
            if lance == "Lance 2" and em_u:
                pts = [(L1 - s, z + l1.H) for s, z in pts]
                vs = [eixo2 - v for v in vs] if p.vista != "Patamar" else vs
                centro = eixo2
            elif lance == "Lance 2":
                pts = [(b / 2 + s, z + l1.H) for s, z in pts]
                vs = [L1 + b2 / 2 - v for v in vs] if p.vista != "Patamar" else vs
                centro = L1 + b2 / 2
            elif lance:
                centro = 0.0
            else:                                          # só no patamar, com a origem no meio dele
                meio = L1 + fundo / 2 if eixo == "x" else (y1 - b / 2) / 2
                pts = [(meio + s, z + l1.H) for s, z in pts]
            if lance:                                      # por dentro dos estribos e dos ganchos da outra direção
                folga = c + (max(estribo[lance], phi["y" if eixo == "x" else "x"]) + p.bitola / 2) / 1000
                meia = e.largura_de(lance) / 2
                lo, hi = centro - meia + folga, centro + meia - folga
            else:
                folga = c + (phi["y" if eixo == "x" else "x"] + p.bitola / 2) / 1000
                lo, hi = (-b / 2 + folga, y1 - folga) if eixo == "x" else (L1 + folga, L1 + fundo - folga)
            pts = tuple((round(x, 6), round(z, 6)) for x, z in pts)
            pino = menor["y" if eixo == "x" else "x"] if p.vista == "Patamar" else None
            planos[eixo] += [_Barra(p, pts, v, lo, hi, pino) for v in sorted(vs)]
    por = {"x": lambda q, v: [(x, g * v, z) for x, z in q.pontos], "y": lambda q, v: [(v, g * y, z) for y, z in q.pontos]}
    ids, postas = {}, {"x": [], "y": []}
    for avulsas in (False, True):                          # as avulsas das bordas têm mais folga na largura: por último
        for eixo, outro in (("x", "y"), ("y", "x")):
            _lado_a_lado([q for q in planos[eixo] if (not q.peca.espacamento) == avulsas], postas[eixo], postas[outro])
    for eixo in planos:
        novas, pares = _numerar(nome, postas[eixo], por[eixo], contagem)
        ids[eixo] = [x.id for x in novas]
        barras += novas
        contatos |= pares
    contatos |= {frozenset((i, j)) for i in ids["x"] for j in ids["y"]}                # as duas direções se apoiam uma na outra

    def no_pat(q):                                         # o pedaço da barra que fica no patamar
        return q.pontos if q.peca.vista == "Patamar" else q.pontos[-2:] if q.peca.vista == "Lance 1" else q.pontos[:2]
    for ln, lugar in ((l1, lugar1), (l2, lugar2)):
        n_, largura = (-ln.tg / ln.u, 1 / ln.u), e.largura_de(ln.nome)
        canto = min(p.bitola for p in arm.da_vista(ln.nome) if p.familia != "estribo")
        # as barras do plano do lance que passam na largura dele, no sistema (s, z) do lance
        eixo, sinal, ini, centro, z0 = ("x", 1.0, 0.0, 0.0, 0.0) if ln is l1 else ("x", -1.0, L1, eixo2, l1.H) if em_u else \
            ("y", 1.0, b / 2, L1 + b2 / 2, l1.H)
        formas = {(tuple((sinal * (x - ini), z - z0) for x, z in q.pontos), q.peca.bitola) for q, v in postas[eixo] if abs(v - centro) < largura / 2}
        # e as do outro plano que o estribo atravessaria: as do patamar que começam antes da quina de baixo (VI.10e8)
        atravessam = {(tuple((sinal * (v - ini), f(z for _y, z in no_pat(q)) - z0) for f in (min, max)), q.peca.bitola)
                      for q, v in postas["y" if eixo == "x" else "x"]}
        for p, k, s, z in _estribos(arm, ln):
            fora = c + p.bitola / 2000 - ENCOSTA
            meia, d0, d1 = largura / 2 - fora, fora, h - fora
            s, z = _estribo_livre(s, z, [*(([(d * n_[0], d * n_[1])] * 2, formas) for d in (d0, d1)),
                                         ([(d * n_[0], d * n_[1]) for d in (d0, d1)], atravessam)], p.bitola, ln.tg)
            barras.append(_barra(nome, p, k, [lugar.ponto(s + d * n_[0], v, z + d * n_[1])
                                              for d, v in ((d0, -meia), (d0, meia), (d1, meia), (d1, -meia))], True, pino=canto))

    # concreto: cada lance com os apoios dele; o patamar vai com o primeiro lance
    hosp = []
    for ln, lugar in ((l1, lugar1), (l2, lugar2)):
        _quais, apoios, polis = des.concreto_do_corte(arm, ln)
        if ln is l2:
            from shapely.geometry import Polygon, box
            polis = [list(Polygon(polis[0]).intersection(box(0.0, -10.0, ln.L, ln.H + 10.0)).exterior.coords)[:-1], *polis[1:]]
        hosp += lugar.prismas([*polis, *apoios], -e.largura_de(ln.nome) / 2, e.largura_de(ln.nome) / 2, c)
    if em_u:
        hosp += lugar1.prismas([[(L1, l1.H - hp_), (L1 + fundo, l1.H - hp_), (L1 + fundo, l1.H), (L1, l1.H)]], b / 2, y1, c)
    return barras, _nomear(hosp, nome), contatos


def _nomear(hosp: list, nome: str) -> list:
    return [replace(x, id=nome if k == 0 else f"{nome}-{k + 1}") for k, x in enumerate(hosp)]


# --------------------------------------------------------------------------------------------------------- helicoidal
def _no_raio(peca: ea.Barra, r: float, arm: ea.Armacao, ln: ea.Lance, alem: float) -> list[tuple[float, float]]:
    """A forma da barra (s, z) no raio `r`, com s ainda medido no eixo. A distância à face do lance é a do detalhe, na perpendicular da
    rampa daquele raio: a linha da rampa sobe ou desce e a dobra anda na horizontal, ou na vertical se o trecho vizinho é a perna.
    A face da viga de apoio é reta: no raio de fora fica mais perto da ponta do lance. A barra de baixo só larga a rampa dentro da viga."""
    e = arm.escada
    pts = [tuple(p) for p in peca.pontos]
    k = max((i for i in range(len(pts) - 1) if abs((pts[i + 1][1] - pts[i][1]) - (pts[i + 1][0] - pts[i][0]) * ln.tg) < 1e-5),
            key=lambda i: math.dist(pts[i], pts[i + 1]))
    b0 = pts[k][1] - pts[k][0] * ln.tg
    b1 = b0 / ln.u * math.hypot(1.0, ln.tg * e.raio / r)
    fator = ln.L * ln.u / math.hypot(ln.L * r / e.raio, ln.H)
    for i, viz in ((k, k - 1), (k + 1, k + 2)):
        s, z = pts[i]
        if not 0 <= viz < len(pts):                        # a ponta solta da barra curta: aℓ + ℓb medidos no raio dela
            corte = s - alem / ln.u if i > k else s + alem / ln.u
            s = corte + (s - corte) * fator
            pts[i] = (s, b1 + s * ln.tg)
        elif abs(pts[viz][1] - z) < 1e-9:
            s1, no_topo = (z - b1) / ln.tg, i > k
            apoio, entra = arm.apoios(ln)[no_topo], arm.dentro(ln)[no_topo]
            if peca.face == "inferior" and apoio and not apoio.laje:
                sinal, ponta = (1.0, ln.L) if no_topo else (-1.0, 0.0)
                antes = max(0.0, sinal * (ponta - sinal * entra - s))          # o que o detalhe já dobra antes da face, no eixo
                face = ponta - sinal * (e.raio * math.asin(min(entra / r, 1.0)) + antes)
                s1 = sinal * max(sinal * s1, sinal * face)
            dz = b1 + s1 * ln.tg - z
            pts[i] = (s1, z + dz)
            for j in (range(i + 1, len(pts)) if no_topo else range(i)):        # o trecho dentro da viga e a perna acompanham
                pts[j] = (pts[j][0], pts[j][1] + dz)
        else:
            pts[i] = (s, b1 + s * ln.tg)
    return pts


def _helicoidal(arm: ea.Armacao, nome: str) -> tuple[list, list, set]:
    from estructo.modelo import escadas_giro as eg
    e, par = arm.escada, arm.resultado.parametros
    (ln,) = ea.lances(e)
    c, b, h, R, L = par.cobrimento, e.largura, e.espessura, e.raio, ln.L
    g = -1.0 if arm.direita else 1.0

    passo = min(PASSO_ARCO, math.sqrt(8 * FLECHA / (R + b / 2)))

    def mundo(s, r, z):
        fi = min(max(s, 0.0), L) / R
        fora = s - fi * R
        return (r * math.sin(fi) + fora * math.cos(fi), g * (R - r * math.cos(fi) + fora * math.sin(fi)), z)

    def curva(pts, r):
        """Os pontos da forma e, no lance, os do arco entre eles."""
        dobras = [p[0] for p in pts]
        saida = [pts[0]]
        for (s0, z0), (s1, z1) in zip(pts, pts[1:]):
            a0, a1 = max(min(s0, s1), 0.0), min(max(s0, s1), L)
            if a1 - a0 > 1e-9:
                n = max(1, math.ceil((a1 - a0) / R / passo - 1e-9))
                ss = [a0 + (a1 - a0) * i / n for i in range(n + 1)]
                ss = [s for s in (ss if s1 > s0 else ss[::-1]) if min(abs(s - x) for x in dobras) > PERTO * max(1.0, R / r)]
                saida += [(s, z0 + (z1 - z0) * (s - s0) / (s1 - s0)) for s in ss]
            saida.append((s1, z1))
        return [mundo(s, r, z) for s, z in saida]
    estribo = next(p for p in arm.barras if p.familia == "estribo")
    lista = []
    for p in arm.barras:
        if p is estribo:
            continue
        lim = b / 2 - c - (estribo.bitola + p.bitola / 2) / 1000
        lista += [_Barra(p, tuple(map(tuple, p.pontos)), v, -lim, lim) for v in sorted(p.posicoes)]

    def por(q, v):
        alem = di.comprimento_alem_do_corte(e, par, q.peca.bitola, estribo.bitola)
        return curva(_no_raio(q.peca, R - v, arm, ln, alem), R - v)
    postas: list = []
    _lado_a_lado(lista, postas)
    barras, contatos = _numerar(nome, postas, por, {}, so_choque=True)

    fora = c + estribo.bitola / 2000 - 5e-4                # os ramos em cordas passam a até 0,3 mm da face curva
    d0, d1, m = fora, h - fora, b / 2 - fora
    canto = min(p.bitola for p in arm.barras if p is not estribo)

    def no_estribo(s, d, r):
        """A `d` do fundo; `s` é o do pé do estribo no fundo do lance. O ramo é radial, na perpendicular da rampa do eixo."""
        s -= d * ln.tg / ln.u
        return mundo(s, r, s * ln.tg - (h - d) * math.hypot(1.0, ln.tg * R / r))
    for p, k, s, _z in _estribos(arm, ln):
        ramo = [-m + 2 * m * i / TRECHOS_DO_ESTRIBO for i in range(TRECHOS_DO_ESTRIBO + 1)]
        pts = [no_estribo(s, d0, R - v) for v in ramo] + [no_estribo(s, d1, R - v) for v in reversed(ramo)]
        barras.append(_barra(nome, p, k, pts, True, so_choque=True, pino=canto))

    # concreto: a laje em malha, só de vista; os apoios em prismas, retos na tangente de cada ponta
    r = SimpleNamespace(tipo=e.tipo, giro="Direita" if arm.direita else "Esquerda", largura=b, espelho=e.espelho, piso=e.piso, espessura=h,
                        raio=R, desnivel_inicio=ln.H, desnivel_fim=0.0, degraus_lance1=0, pontos=[(0.0, 0.0), (1.0, 0.0)])
    vert, tris, ares = eg.malha_helicoidal(r, 0.0)
    from estructo.modelo.muros import volume_da_malha
    if volume_da_malha(vert, tris) < 0:
        tris = [t[::-1] for t in tris]
    fi = L / R
    pe = _Lugar(0.0, 0.0, (1.0, 0.0), (0.0, g), 0.0)
    x, y, _z = mundo(L, R, 0.0)
    topo = _Lugar(x, y, (math.cos(fi), g * math.sin(fi)), (-math.sin(fi), g * math.cos(fi)), 0.0)
    _quais, (a0, a1), _polis = des.concreto_do_corte(arm, ln)
    apoios = pe.prismas([a0], -b / 2, b / 2, c) + topo.prismas([[(s - L, z) for s, z in a1]], -b / 2, b / 2, c)
    laje = hp.MalhaDeVista("", tuple(map(tuple, vert)), tuple(map(tuple, tris)), tuple(map(tuple, ares)), cobrimento=c)
    return barras, _nomear([laje, *apoios], nome), contatos


# --------------------------------------------------------------------------------------- degrau em balanço e viga central
def _com_viga(arm: ea.Armacao, nome: str) -> tuple[list, list, set]:
    """x na subida, y para a esquerda com 0 no eixo da viga. O degrau em balanço sai para a direita de quem sobe, como na planta."""
    e, par = arm.escada, arm.resultado.parametros
    c, cv, p, esp, h, bv, hv, nd = par.cobrimento, par.cobrimento_viga, e.piso, e.espelho, e.espessura, e.viga_b, e.viga_h, e.degraus
    tg, L, H, z0 = esp / p, nd * p, nd * esp, ea.topo_da_viga(e, 0.0)
    u, central = math.hypot(1.0, tg), e.tipo == "Viga central"
    da_viga = [b for b in arm.da_vista("Viga") if b.familia != "estribo"]
    do_degrau = [b for b in arm.da_vista("Degrau") if b.familia in ("degrau superior", "degrau inferior")]
    est_v, est_d = (next(b for b in arm.da_vista(v) if b.familia == "estribo") for v in ("Viga", "Degrau"))
    lig = next((b for b in arm.barras if b.familia == "degrau ligação"), None)
    contagem: dict = {}

    # as barras da viga, por dentro dos estribos e dos U
    def na_viga(b, y):
        m = bv / 2 - cv - (max(est_v.bitola, lig.bitola if lig else 0.0) + b.bitola / 2) / 1000
        return _Barra(b, tuple(map(tuple, b.pontos)), y, -m, m)
    longas = [na_viga(b, y) for b in da_viga for y in (b.posicoes if b.familia != "viga lateral" else (-bv, bv))]
    na_subida: list = []
    if not central:                                        # e fora das pernas dos degraus, que descem encostadas nas do canto (sem folga)
        sup = next(d for d in do_degrau if d.face == "superior")
        (y, _z0), (_y, _z1) = sup.pontos[-2:]
        linha = [((k + 0.5) * p + v, (k + 1) * esp + z) for k in range(nd) for v in sorted(sup.posicoes) for z in (_z0, _z1)]
        na_subida.append((_Barra(replace(sup, bitola=sup.bitola - 2000 * FOLGA), tuple(linha), -y, -y, -y), -y))
    n_pernas = len(na_subida)
    _lado_a_lado(longas, na_subida)
    del na_subida[:n_pernas]
    barras, contatos = _numerar(nome, na_subida, lambda q, v: [(s, v, z) for s, z in q.pontos], contagem)
    ids_viga = [x.id for x in barras]

    degraus = []
    for k in range(nd):
        for b in do_degrau:
            lado = c + (est_d.bitola + b.bitola / 2) / 1000
            pts = tuple((-x, (k + 1) * esp + z) for x, z in b.pontos)
            degraus += [_Barra(b, pts, (k + 0.5) * p + v, k * p + lado, (k + 1) * p - lado) for v in sorted(b.posicoes)]
    na_largura: list = []
    _lado_a_lado(degraus, na_largura, na_subida)
    novas, pares = _numerar(nome, na_largura, lambda q, v: [(v, y, z) for y, z in q.pontos], contagem)
    barras += novas
    contatos |= pares
    ids_degrau = [x.id for x in novas]

    # o que corta os ramos na largura (a barra do degrau vista de lado: um ponto, ou a perna dela) e os da face da viga
    n_ = (-tg / u, 1 / u)
    de_lado = [(((v, min(z for _y, z in q.pontos)), (v, max(z for _y, z in q.pontos))), q.peca.bitola) for q, v in na_largura]
    na_face = [(((v, q.pontos[0][1]),) * 2, q.peca.bitola) for q, v in na_largura]

    if lig is not None:                                    # os U, do topo da placa para dentro da viga, na perpendicular dela
        perna, n, r = -lig.pontos[0][1], lig.quantidade // lig.grupos, c + lig.bitola / 2000
        meia = lig.pontos[-1][0]
        desce = [(0.0, 0.0), (-perna * n_[0], -perna * n_[1])]
        for k in range(nd):
            T, perto = (k + 1) * esp, [(q, f) for q, f in de_lado if k * p < q[0][0] < (k + 1) * p]
            for i in range(n):
                s, _z = _estribo_livre(k * p + r + (p - 2 * r) * i / max(1, n - 1), T - r, [(desce, perto)], lig.bitola, 0.0,
                                       (k * p + r, (k + 1) * p - r), ENCOSTA)
                (s0, zt), (s1, zb) = ((s + a, T - r + d) for a, d in desce)
                barras.append(_barra(nome, lig, k * n + i + 1, [(s1, -meia, zb), (s0, -meia, zt), (s0, meia, zt), (s1, meia, zb)]))
                na_face.append((((s0, zt), (s1, zb)), lig.bitola))
        ids_lig = [x.id for x in barras if x.marca == lig.marca]
        contatos |= {frozenset((i, j)) for i in ids_lig for j in (*ids_viga, *ids_degrau)}
    contatos |= {frozenset((i, j)) for i in ids_viga for j in ids_degrau}

    fora = cv + est_v.bitola / 2000 - ENCOSTA
    d0, d1, meia = fora, hv - fora, bv / 2 - fora
    baixo, cima = ((d * n_[0], d * n_[1]) for d in (d0, d1))
    p0, p1 = des.linha_dos_estribos_da_viga(e)
    canto = min(b.bitola for b in da_viga)
    for i in range(est_v.quantidade):
        t = i / max(1, est_v.quantidade - 1)
        s, z = (a + (b - a) * t for a, b in zip(p0, p1))
        s, z = _estribo_livre(s, z, [((baixo, baixo), de_lado), ((cima, cima), de_lado), ((baixo, cima), na_face)], est_v.bitola, tg,
                              folga=ENCOSTA)
        barras.append(_barra(nome, est_v, i + 1, [(s + a, y, z + d) for (a, d), y in ((baixo, -meia), (baixo, meia), (cima, meia), (cima, -meia))],
                             True, pino=canto))
    fora = c + est_d.bitola / 2000 - ENCOSTA
    canto = min(b.bitola for b in do_degrau)
    ys = des.estribos_do_degrau(arm)
    for k in range(nd):
        s0, s1, zb, zt = k * p + fora, (k + 1) * p - fora, (k + 1) * esp - h + fora, (k + 1) * esp - fora
        for i, x in enumerate(ys):
            barras.append(_barra(nome, est_d, k * len(ys) + i + 1, [(s0, -x, zb), (s1, -x, zb), (s1, -x, zt), (s0, -x, zt)], True, pino=canto))

    # concreto: na largura da viga, ela com os degraus em cima; ao lado, as placas. Os apoios na largura toda
    placas = [[(k * p, (k + 1) * esp - h), ((k + 1) * p, (k + 1) * esp - h), ((k + 1) * p, (k + 1) * esp), (k * p, (k + 1) * esp)]
              for k in range(nd)]
    viga = [[(0.0, z0 - hv * u), (L, z0 + L * tg - hv * u), (L, z0 + L * tg), (0.0, z0)]]
    for k in range(nd):                                    # a cunha entre a viga e a placa, onde a viga passa por baixo dela
        fim = min(p, ((k + 1) * esp - h - z0) / tg - k * p)
        if fim > 1e-6:
            viga.append([(k * p, z0 + k * esp), (k * p + fim, z0 + k * esp + fim * tg), (k * p + fim, (k + 1) * esp - h), (k * p, (k + 1) * esp - h)])
    eixo = _Lugar(0.0, 0.0, (1.0, 0.0), (0.0, 1.0), 0.0)
    ya, yb = (-e.largura / 2, e.largura / 2) if central else (-bv / 2 - e.largura, bv / 2)
    hosp = eixo.prismas([*viga, *placas], -bv / 2, bv / 2, cv)
    for y0, y1 in ((ya, -bv / 2), (bv / 2, yb)):
        if y1 - y0 > 1e-6:
            hosp += [x for placa in placas for x in eixo.prismas([placa], y0, y1, c)]
    for ap in (des._apoio(0.0, -1, 0.0, arm.apoio), des._apoio(L, 1, H, arm.apoio)):
        hosp += eixo.prismas([ap], ya, yb, cv)
    return barras, _nomear(hosp, nome), contatos
