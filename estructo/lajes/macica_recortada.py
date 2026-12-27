"""Laje maciça de contorno recortado (VI.10e5, 24/12/2026, D-2914). Sem Qt; m na planta, cm nos trechos das barras.

O painel (`lajes.painel`) só aceita o retângulo alinhado aos eixos com cada lado inteiro sobre viga ou inteiro livre. Aqui
entram as outras maciças: contorno em L, com chanfro, triangular, com lado inclinado, com o lado em parte sobre viga e a
rampa ou o patamar que se junta à laje vizinha sem viga (D-2910).

Como fica (D-2914):
- cada lado do contorno é dividido onde muda o apoio (viga, borda livre, laje vizinha) em `Lado`s;
- em cada direção das barras a laje se divide em tiras (`tiras`) nos vértices do contorno: em cada uma, as barras vão de um
  lado ao outro, paralelas aos eixos também junto da viga inclinada. Tira com as pontas paralelas: comprimento único; com
  ponta inclinada: comprimento variável (C=VAR), cada barra com o comprimento do contorno na linha dela;
- os momentos saem da grelha como na retangular (`esforcos.momentos`), lidos no retângulo de cada tira (positivos) e de cada
  lado (negativos); no lado inclinado, em fatias de até uma malha, com a largura da viga medida ao longo da barra;
- uma bitola e um espaçamento por direção, os da tira mais solicitada; a tira larga que economiza aço fica com os dela
  (as mesmas regras de homogeneização das faixas, `faixas.homogeneizar`);
- negativo de borda, continuidade e borda livre lado a lado, com as regras da retangular; a barra que passaria do outro lado
  da laje para nele. O negativo do lado inclinado segue os eixos (nas duas direções quando o lado faz mais de 30° com as
  duas); entre duas lajes com a viga comum inclinada não há continuidade, cada uma fica com o negativo de borda.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from types import SimpleNamespace

from estructo.desenho import distribuicao as ds
from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as dm
from estructo.lajes import esforcos as es
from estructo.lajes import painel as pn
from estructo.lajes import recorte as rc

TOL = 1e-6
TOL_APOIO = 0.05          # m: trecho de lado sem viga mais curto que isso é folga do lançamento, não borda livre
PILAR_COM_TRECHO = 0.30             # m: o pilar com menos que isso no lado fica com o trecho da viga vizinha
SEN_DUAS = 0.5            # lado a mais de 30° das duas direções: negativo nas duas
ENTRE_TRECHOS = "trecho"  # viga_id do lateral de um trecho que continua no mesmo lado (nem viga nem borda livre)


@dataclass(frozen=True)
class Lado:
    """Trecho do contorno (de `a` a `b`, com a laje à esquerda) com um só apoio. `apoio` com as medidas perpendiculares ao
    lado; `lado` dele fica vazio (depende da direção das barras)."""
    a: tuple
    b: tuple
    apoio: pn.Apoio
    antes: tuple = ("", 0.0)       # (o que há no vértice `a`: "viga", "livre" ou "trecho"; largura da viga, m)
    depois: tuple = ("", 0.0)

    @property
    def comprimento(self) -> float:
        return math.dist(self.a, self.b)

    @property
    def normal(self) -> tuple:
        """Para fora da laje."""
        L = self.comprimento
        return ((self.b[1] - self.a[1]) / L, -(self.b[0] - self.a[0]) / L)

    @property
    def reto(self) -> bool:
        return max(abs(c) for c in self.normal) > 1 - 1e-9

    def sen(self, d: str) -> float:
        """Seno do ângulo entre o lado e a barra na direção `d`."""
        return abs(self.normal[0 if d == "x" else 1])

    def nome(self, d: str) -> str:
        return d + ("0" if self.normal[0 if d == "x" else 1] < 0 else "1")

    def ts(self, d: str) -> tuple:
        k = 1 if d == "x" else 0
        return tuple(sorted((self.a[k], self.b[k])))

    def u(self, d: str, t: float) -> float:
        """Onde a linha `t` da direção `d` corta a reta do lado."""
        ku, kt = (0, 1) if d == "x" else (1, 0)
        return self.a[ku] + (t - self.a[kt]) / (self.b[kt] - self.a[kt]) * (self.b[ku] - self.a[ku])

    def apoio_na(self, d: str) -> pn.Apoio:
        """O apoio com as medidas ao longo da barra na direção `d` (b / sen do ângulo entre a viga e a barra). No lado quase
        paralelo à barra a medida cresce sem limite: até o dobro."""
        f = 1.0 / max(self.sen(d), 0.5)
        return replace(self.apoio, lado=self.nome(d), b=self.apoio.b * f, cobrimento=self.apoio.cobrimento * f)


@dataclass(frozen=True)
class Tira:
    """As barras na direção `d` entre as linhas `t0` e `t1` vão do lado `la` ao lado `lb`. `f0`, `f1`: faces das vigas
    paralelas às barras nas bordas da tira (sem viga, a própria borda)."""
    d: str
    t0: float
    t1: float
    la: Lado
    lb: Lado
    f0: float
    f1: float

    @property
    def vao(self) -> float:
        tm = (self.t0 + self.t1) / 2
        return self.lb.u(self.d, tm) - self.la.u(self.d, tm)


@dataclass
class Parte:
    """Um pedaço da laje com painel, momentos e camadas próprios, no formato que as faixas de esforços e a continuidade
    leem de uma laje processada (`processamento.LajeProcessada`)."""
    laje_id: str
    nome: str
    painel: pn.Painel
    momentos: es.MomentosLaje
    dimensionamento: dm.DimensionamentoLaje
    armacao: am.ArmacaoLaje
    avisos: list
    trecho: Lado | None = None                  # negativos: o lado do contorno
    contorno: Contorno | None = None
    erro: str | None = None
    trelicada: object = None
    nervurada: object = None


@dataclass
class Contorno:
    pts: list
    lados: list
    tiras: dict = field(default_factory=dict)            # direção → [Tira]

    def tira_na_linha(self, d: str, t: float, lado: Lado) -> Tira | None:
        """A tira da linha `t` que encosta no `lado`."""
        u = lado.u(d, t)
        perto = [q for q in self.tiras[d] if q.t0 - 1e-4 <= t <= q.t1 + 1e-4
                 and min(abs(q.la.u(d, t) - u), abs(q.lb.u(d, t) - u)) < 1e-3]
        return perto[0] if perto else None

    def oposto(self, d: str, t: float, lado: Lado) -> tuple[Lado, float] | None:
        """(o lado do outro lado da laje na linha `t`, a coordenada dele)."""
        q = self.tira_na_linha(d, t, lado)
        if q is None:
            return None
        o = q.lb if abs(q.la.u(d, t) - lado.u(d, t)) < 1e-3 else q.la
        return o, o.u(d, t)


# ------------------------------------------------------------------------------------------------------- contorno

def _chave(ap: pn.Apoio) -> tuple:
    return (round(ap.b, 4), round(ap.cobrimento, 4), bool(ap.viga_id), ap.vizinha_id, ap.acao_local)


def _intervalo(a, b, p, q, tol: float = rc.TOL_VIGA) -> tuple | None:
    """(s0, s1) do segmento pq sobre o segmento ab (m a partir de a); None se não são colineares."""
    L = math.dist(a, b)
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    if any(abs((r[0] - a[0]) * uy - (r[1] - a[1]) * ux) > tol for r in (p, q)):
        return None
    s = sorted((r[0] - a[0]) * ux + (r[1] - a[1]) * uy for r in (p, q))
    s0, s1 = max(0.0, s[0]), min(L, s[1])
    return (s0, s1) if s1 - s0 > TOL else None


def _do_lado(a, b, vigas, pilares, vizinhos, juntas, cobrimento_viga, cobrimento_borda) -> list:
    """[(s0, s1, Apoio)] dos trechos do lado ab. `vizinhos`: [(p, q, laje)]."""
    L = math.dist(a, b)
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    das_vigas = [(*i, v) for v in vigas for p, q in zip(v.pontos, v.pontos[1:])
                 if math.dist(p[:2], q[:2]) > TOL and (i := _intervalo(a, b, p[:2], q[:2])) is not None]
    das_lajes = [(*i, o) for p, q, o in vizinhos if (i := _intervalo(a, b, p, q)) is not None]
    cortes = pn._valores([0.0, L, *(s for i in (*das_vigas, *das_lajes) for s in i[:2])], 0.01)
    cortes[0], cortes[-1] = 0.0, L
    trechos: list = []                                   # [s0, s1, viga ou None, laje ou None, pilar ou None, laje do outro lado?]
    for s0, s1 in zip(cortes, cortes[1:]):
        sm = (s0 + s1) / 2
        v = min((i[2] for i in das_vigas if i[0] <= sm <= i[1]), key=lambda v: (float(v.b), v.nome), default=None)
        o = min((i[2] for i in das_lajes if i[0] <= sm <= i[1]), key=lambda o: o.nome, default=None)
        tem_laje = o is not None
        if v is None and o is not None and frozenset((o.id, juntas[0])) not in juntas[1]:
            o = None                                     # sem viga, só a rampa com o patamar dela se juntam (D-2910)
        pilar = None
        if v is None and o is None:
            pilar = _pilar_no_ponto(pilares, (a[0] + ux * sm, a[1] + uy * sm))
        trechos.append([s0, s1, v, o, pilar, tem_laje])
    # a folga entre duas vigas, dentro do pilar ou de poucos centímetros, é do trecho vizinho que tem apoio; o pilar-parede mais longo que a viga
    # ou sem laje do outro lado, onde a da viga tem, é um trecho dele: senão ficaria com a continuidade da viga e sem o negativo
    i = 0
    while len(trechos) > 1 and i < len(trechos):
        s0, s1, v, o, pilar, tem_laje = trechos[i]
        lado_viga = next((j for j in (i - 1, i + 1) if 0 <= j < len(trechos) and trechos[j][2] is not None), None)
        alvo = trechos[lado_viga] if lado_viga is not None else None
        do_pilar = alvo is not None and pilar is not None and s1 - s0 > PILAR_COM_TRECHO and (
            s1 - s0 > alvo[1] - alvo[0] or (alvo[3] is not None and not tem_laje))
        if v is None and o is None and alvo is not None and not do_pilar and (pilar is not None or s1 - s0 < TOL_APOIO):
            alvo[0], alvo[1] = min(alvo[0], s0), max(alvo[1], s1)
            del trechos[i]
            i = 0
            continue
        i += 1
    saida: list = []
    for s0, s1, v, o, pilar, _tem in trechos:
        viz = (o.id, o.nome) if o is not None else ("", "")
        if v is not None:
            ap = pn.Apoio("", v.id, v.nome, float(v.b), float(cobrimento_viga(v)), *viz, pn._acao_local(v))
        elif pilar is not None:
            pid, nome, poli = pilar
            meio = (a[0] + ux * (s0 + s1) / 2, a[1] + uy * (s0 + s1) / 2)
            # a face do pilar do lado da laje; com o lado do contorno já na face, a barra entra até 10 cm nele
            dentro, fora = _ate_a_face(poli, meio, (-uy, ux)), _ate_a_face(poli, meio, (uy, -ux))
            meia = dentro if dentro >= 0.07 else min(fora, 0.10)
            ap = pn.Apoio("", pid, nome, 2 * meia, min(cobrimento_borda, meia))
        else:
            ap = pn.Apoio("", "", "", 0.0, float(cobrimento_borda), *viz)
        if saida and _chave(saida[-1][2]) == _chave(ap):
            saida[-1] = (saida[-1][0], s1, saida[-1][2])
        else:
            saida.append((s0, s1, ap))
    return saida


def _pilar_no_ponto(pilares, p):
    from estructo.geometria import poligonos as pg
    for pid, nome, poli in pilares:
        poli = [tuple(map(float, q[:2])) for q in poli]
        if pg.ponto_no_poligono(p, poli) != pg.FORA:
            return pid, nome, poli
    return None


def _ate_a_face(poli, p, n) -> float:
    """Distância (m) do ponto `p` do pilar até sair dele na direção `n`."""
    achadas = []
    for q, r in zip(poli, poli[1:] + poli[:1]):
        w = (r[0] - q[0], r[1] - q[1])
        det = n[0] * -w[1] + n[1] * w[0]
        if abs(det) < 1e-12:
            continue
        k = ((q[0] - p[0]) * -w[1] + (q[1] - p[1]) * w[0]) / det
        j = (n[0] * (q[1] - p[1]) - n[1] * (q[0] - p[0])) / det
        if -1e-9 <= j <= 1 + 1e-9 and k > 1e-3:
            achadas.append(k)
    return min(achadas, default=0.0)


def _anti_horario(pts: list) -> list:
    area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
    return pts if area > 0 else pts[::-1]


def contorno(pavimento, laje, cobrimento_viga, cobrimento_borda: float, pilares=(), vizinhos=(), juntas=frozenset(),
             tratar=lambda apoio: apoio) -> Contorno:
    """O contorno da `laje` (já lida na ocorrência) com o apoio de cada trecho. `vizinhos`: [(a, b, laje)] dos lados comuns
    com as outras maciças (`lados_comuns`). `tratar`: o apoio de cada trecho passa por ela (a vizinha protendida, D-2919)."""
    lido = rc.contorno_com_chanfros(laje.contorno)
    if lido is None:
        raise pn.ErroPainel(f"{laje.nome}: contorno sem área")
    pts = _anti_horario(lido[0])
    for i, a in enumerate(pts):
        for j in range(i + 2, len(pts) - (i == 0)):
            if _cruzam(a, pts[(i + 1) % len(pts)], pts[j], pts[(j + 1) % len(pts)]):
                raise pn.ErroPainel(f"{laje.nome}: o contorno cruza a si mesmo")
    por_lado = [_do_lado(a, b, pavimento.vigas, pilares, vizinhos, (laje.id, juntas), cobrimento_viga, cobrimento_borda)
                for a, b in zip(pts, pts[1:] + pts[:1])]
    por_lado = [[(s0, s1, tratar(ap)) for s0, s1, ap in trechos] for trechos in por_lado]
    lados = []
    n = len(pts)
    for i, trechos in enumerate(por_lado):
        a, b = pts[i], pts[(i + 1) % n]
        L = math.dist(a, b)
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        for k, (s0, s1, ap) in enumerate(trechos):
            antes = (ENTRE_TRECHOS, 0.0) if k else _no_canto(pts, i, por_lado[i - 1][-1][2])
            depois = (ENTRE_TRECHOS, 0.0) if k < len(trechos) - 1 else _no_canto(pts, (i + 1) % n, por_lado[(i + 1) % n][0][2])
            lados.append(Lado((a[0] + u[0] * s0, a[1] + u[1] * s0), (a[0] + u[0] * s1, a[1] + u[1] * s1), ap, antes, depois))
    c = Contorno(pts, lados)
    c.tiras = {d: tiras(lados, d) for d in ("x", "y")}
    if not all(c.tiras.values()):
        raise pn.ErroPainel(f"{laje.nome}: contorno estreito demais para armar")
    return c


def _cruzam(a, b, p, q) -> bool:
    def lado(o, r, s):
        return (r[0] - o[0]) * (s[1] - o[1]) - (r[1] - o[1]) * (s[0] - o[0])
    return lado(a, b, p) * lado(a, b, q) < -1e-12 and lado(p, q, a) * lado(p, q, b) < -1e-12


def _no_canto(pts, i: int, vizinho: pn.Apoio) -> tuple:
    """O que o lado encontra no vértice `i`: no canto saliente em ângulo reto, a viga do outro lado (o vão livre começa na
    face dela) ou a borda livre; nos outros, a laje ou a viga inclinada continuam."""
    p, a, b = pts[i - 1], pts[i], pts[(i + 1) % len(pts)]
    v, w = (a[0] - p[0], a[1] - p[1]), (b[0] - a[0], b[1] - a[1])
    if v[0] * w[1] - v[1] * w[0] <= 0:
        return ENTRE_TRECHOS, 0.0                        # reentrante: a laje segue para o outro lado
    if vizinho.livre:
        return "livre", 0.0
    if not vizinho.viga_id:
        return ENTRE_TRECHOS, 0.0                        # a junta sem viga: a laje segue na vizinha
    reto = abs(v[0] * w[0] + v[1] * w[1]) < 1e-6 * math.hypot(*v) * math.hypot(*w)
    return "viga", vizinho.b if reto else 0.0


def tiras(lados: list, d: str) -> list:
    """As tiras das barras na direção `d`, nos vértices do contorno e nas mudanças de apoio (tiras vizinhas entre os mesmos
    dois lados viram uma)."""
    kt = 1 if d == "x" else 0
    ts = pn._valores([p[kt] for q in lados for p in (q.a, q.b)], 1e-3)
    saida: list = []
    for t0, t1 in zip(ts, ts[1:]):
        tm = (t0 + t1) / 2
        cortados = sorted((q for q in lados if q.ts(d)[0] < tm < q.ts(d)[1]), key=lambda q: q.u(d, tm))
        for la, lb in zip(cortados[::2], cortados[1::2]):
            anterior = next((k for k, q in enumerate(saida) if abs(q.t1 - t0) < TOL and _mesma_reta(q.la, la, d, tm)
                             and _mesma_reta(q.lb, lb, d, tm)), None)
            if anterior is None:
                saida.append(Tira(d, t0, t1, la, lb, t0, t1))
            else:
                saida[anterior] = replace(saida[anterior], t1=t1, f1=t1)
    return [replace(q, f0=_face(lados, q, q.t0, 1), f1=_face(lados, q, q.t1, -1)) for q in saida]


def _mesma_reta(p: Lado, q: Lado, d: str, t: float) -> bool:
    return (math.dist(p.normal, q.normal) < 1e-6 and abs(p.u(d, t) - q.u(d, t)) < 1e-4
            and _chave(p.apoio)[:3] == _chave(q.apoio)[:3] and bool(p.apoio.vizinha_id) == bool(q.apoio.vizinha_id))


def _face(lados, tira: Tira, t: float, para_dentro: int) -> float:
    """A face da viga paralela às barras na borda `t` da tira, quando ela acompanha a borda inteira."""
    d = tira.d
    ku, kt = (0, 1) if d == "x" else (1, 0)
    u0, u1 = tira.la.u(d, t), tira.lb.u(d, t)
    b, coberto = math.inf, 0.0
    for q in lados:
        if not q.reto or abs(q.a[kt] - t) > 1e-3 or abs(q.b[kt] - t) > 1e-3 or (q.normal[kt] < 0) != (para_dentro > 0):
            continue
        s0, s1 = sorted((q.a[ku], q.b[ku]))
        c = min(s1, u1) - max(s0, u0)
        if c > TOL:
            coberto += c
            b = min(b, q.apoio.b)
    return t + para_dentro * b / 2 if u1 - u0 > TOL and coberto >= 0.9 * (u1 - u0) else t


def lados_comuns(pavimento, laje, recortadas: dict) -> list:
    """[(a, b, laje vizinha)] dos trechos do contorno da `laje` comuns com as outras maciças: o lado inteiro da vizinha
    retangular (o que ela mesma conta como continuidade) e o pedaço comum dos lados retos com a vizinha recortada.
    `recortadas`: {id: laje lida} das maciças que passam por aqui."""
    saida = []
    meu = rc.contorno_com_chanfros(laje.contorno)
    for o in pavimento.lajes:
        if o.id == laje.id or pn._tipo(o) != "Maciça":
            continue
        if o.id in recortadas:
            outro = rc.contorno_com_chanfros(recortadas[o.id].contorno)
            if meu is None or outro is None:
                continue
            for a, b in zip(meu[0], meu[0][1:] + meu[0][:1]):
                if abs(a[0] - b[0]) > 1e-9 and abs(a[1] - b[1]) > 1e-9:
                    continue                             # viga comum inclinada: negativo de borda nas duas
                for p, q in zip(outro[0], outro[0][1:] + outro[0][:1]):
                    i = _intervalo(a, b, p, q)
                    if i is not None and i[1] - i[0] >= 0.20:
                        L = math.dist(a, b)
                        saida.append((*(tuple(a[k] + (b[k] - a[k]) * s / L for k in (0, 1)) for s in i), o))
            continue
        pts = pn._sem_colineares([tuple(map(float, p)) for p in o.contorno], pn.TOL_CONTORNO)
        for a, b in zip(pts, pts[1:] + pts[:1]):
            if getattr(pn._vizinha(pavimento, o, a, b), "id", "") == laje.id:
                saida.append((a, b, o))
    return saida


# --------------------------------------------------------------------------------------------------------- momentos

def _livre(lado: str) -> pn.Apoio:
    return pn.Apoio(lado, "", "", 0.0, 0.0)


def _lateral(lado: str, canto: tuple, cobrimento: float, alem: float) -> pn.Apoio:
    """O apoio na ponta de um trecho de lado: a viga do canto, a borda livre ou, onde a laje continua, nenhum (a barra ao
    longo do trecho passa `alem`)."""
    tipo, b = canto
    if tipo == "viga" and b > 0:
        return pn.Apoio(lado, "viga", "", b, cobrimento)
    if tipo == "livre":
        return pn.Apoio(lado, "", "", 0.0, cobrimento)
    return pn.Apoio(lado, ENTRE_TRECHOS, "", 0.0, -alem)


def _painel(p: pn.Painel, d: str, u0, u1, t0, t1, a0, a1, l0=None, l1=None) -> pn.Painel:
    """O painel auxiliar do retângulo (u ao longo das barras `d`, t transversal) com os apoios `a0`, `a1` nas pontas."""
    o = "y" if d == "x" else "x"
    x0, y0, x1, y1 = (u0, t0, u1, t1) if d == "x" else (t0, u0, t1, u1)
    apoios = {d + "0": a0, d + "1": a1, o + "0": l0 or _livre(o + "0"), o + "1": l1 or _livre(o + "1")}
    return pn.Painel(p.laje_id, p.nome, x0, y0, x1, y1, p.h, {k: apoios[k] for k in pn.LADOS}, p.lambda_lim, (), p.lx)


def _painel_da_tira(p: pn.Painel, q: Tira) -> pn.Painel:
    us = [(q.la.u(q.d, t), q.lb.u(q.d, t)) for t in (q.t0, q.t1)]
    sem_viz = {"vizinha_id": "", "vizinha": ""}
    o = "y" if q.d == "x" else "x"
    lat = [pn.Apoio(o + k, "viga" if b else "", "", b, 0.0) for k, b in (("0", 2 * (q.f0 - q.t0)), ("1", 2 * (q.t1 - q.f1)))]
    return _painel(p, q.d, min(u[0] for u in us), max(u[1] for u in us), q.t0, q.t1,
                   replace(q.la.apoio_na(q.d), **sem_viz), replace(q.lb.apoio_na(q.d), **sem_viz), *lat)


def _painel_do_lado(p: pn.Painel, c: Contorno, lado: Lado, d: str, alem: float) -> pn.Painel:
    """O painel do trecho `lado` para as barras na direção `d`, da linha média dele à ponta mais distante da laje."""
    t0, t1 = lado.ts(d)
    u = (lado.u(d, t0) + lado.u(d, t1)) / 2
    nome = lado.nome(d)
    longe = [o[1] for q in c.tiras[d] for t in (max(q.t0, t0) + 1e-4, min(q.t1, t1) - 1e-4) if q.t0 < t < q.t1
             for o in [c.oposto(d, t, lado)] if o is not None]
    ponta = (max(longe) if nome.endswith("0") else min(longe)) if longe else u
    o = "y" if d == "x" else "x"
    k = 1 if d == "x" else 0
    cantos = (lado.antes, lado.depois) if lado.a[k] < lado.b[k] else (lado.depois, lado.antes)
    cob = lado.apoio.cobrimento
    lat = [_lateral(o + s, q, cob, alem) for s, q in zip("01", cantos)]
    ap = lado.apoio_na(d)
    if nome.endswith("0"):
        return _painel(p, d, u, ponta, t0, t1, ap, _livre(d + "1"), *lat)
    return _painel(p, d, ponta, u, t0, t1, _livre(d + "0"), ap, *lat)


def _momentos_do_lado(ler, p: pn.Painel, lado: Lado, d: str, malha: float) -> es.MomentosLaje:
    """Os negativos do trecho: no lado reto, os do painel dele; no inclinado, em fatias de até uma malha ao longo das
    barras e entre elas, cada uma com a linha da viga nela."""
    nome = lado.nome(d)
    t0, t1 = lado.ts(d)
    du = abs(lado.u(d, t1) - lado.u(d, t0))
    n = 1 if lado.reto else max(1, math.ceil(max(t1 - t0, du) / malha))
    res = None
    for k in range(n):
        a, b = t0 + (t1 - t0) * k / n, t0 + (t1 - t0) * (k + 1) / n
        ap = p.apoios[nome]
        o = "y" if d == "x" else "x"
        fatia = replace(p, **{nome: lado.u(d, (a + b) / 2), o + "0": a, o + "1": b},
                        apoios={**p.apoios, nome: replace(ap, b=ap.b + du / n)})
        if fatia.vao_x < 0 or fatia.vao_y < 0:
            continue
        m = ler(fatia)
        if res is None:
            res = m
            continue
        if m.negativo[nome] > res.negativo[nome]:
            res.negativo[nome], res.origem[nome] = m.negativo[nome], m.origem.get(nome, "")
        res.alcance_negativo[nome] = max(res.alcance_negativo.get(nome, 0.0), m.alcance_negativo.get(nome, 0.0))
        ja = {f.coord for f in res.faixas.get(nome, [])}
        res.faixas[nome] = [*res.faixas.get(nome, []), *(f for f in m.faixas.get(nome, []) if f.coord not in ja)]
    return res if res is not None else es.MomentosLaje(positivo={"x": 0.0, "y": 0.0}, negativo={nome: 0.0})


# --------------------------------------------------------------------------------------------------------- armação

def _pt(d: str, u: float, t: float) -> tuple:
    return (u, t) if d == "x" else (t, u)


def _linhas(f0: float, f1: float, s: float) -> list:
    """As coordenadas das barras entre as faces f0 e f1: a 1ª e a última a s/2 delas (a regra da retangular)."""
    c0, c1 = f0 + s / 2, f1 - s / 2
    n = ds.quantidade(max(c1 - c0, 0.0), s)
    return [(f0 + f1) / 2] if n == 1 else [c0 + i * (c1 - c0) / (n - 1) for i in range(n)]


def _na_faixa(d: str, barras: list, frac: float, cruza: float, chave: str, lado: str = "") -> tuple[am.Faixa, int]:
    """(faixa, comprimento reto em cm) das `barras` [(t, a, b)]. A barra desenhada fica na fração `frac` da largura (a do
    comprimento médio quando ele varia) e a linha da faixa a cruza na fração `cruza` do trecho comum a todas."""
    cm = [am._cm(b - a) for _t, a, b in barras]
    varia = max(cm) - min(cm) > 1
    media = math.ceil(sum(cm) / len(cm) - 1e-9)
    i = min(range(len(cm)), key=lambda k: abs(cm[k] - media)) if varia else min(int(frac * len(cm)), len(cm) - 1)
    t, a, b = barras[i]
    lo, hi = max(q[1] for q in barras), min(q[2] for q in barras)
    if hi - lo < 0.10:
        lo, hi = a, b
    u = lo + cruza * (hi - lo)
    f = am.Faixa([_pt(d, a, t), _pt(d, b, t)], _pt(d, u, barras[0][0]), _pt(d, u, barras[-1][0]), len(barras), lado, d,
                 chave, parcial=True, variavel=varia)
    if any(abs(q[1] - a) > 1e-3 or abs(q[2] - b) > 1e-3 for q in barras):
        f.barras = tuple(barras)
    return f, media if varia else max(cm)


def _juntar(arm: am.ArmacaoLaje, novas: list) -> None:
    """As `novas` posições na armação: iguais dividem a marca; a de comprimento variável tem sempre a dela."""
    for p in novas:
        varia = any(f.variavel for f in p.faixas)
        igual = None if varia else next(
            (q for q in arm.posicoes if (q.face, q.bitola, q.espacamento, q.trechos, q.papel, q.retornos)
             == (p.face, p.bitola, p.espacamento, p.trechos, p.papel, p.retornos)
             and not any(f.variavel for f in q.faixas)), None)
        if igual is not None:
            igual.faixas += p.faixas
        else:
            p.marca = len(arm.posicoes) + 1
            arm.posicoes.append(p)


def _alem(ap: pn.Apoio, sen: float, bitola: float, lb: float) -> float:
    """Quanto (m, ao longo da barra) a barra corrida passa da linha do lado: até a face de fora da viga menos o cobrimento;
    com laje vizinha, a ancoragem (D-552) ou, na junta sem viga, ℓb; na borda livre para um cobrimento antes."""
    if ap.vizinha_id:
        v = am.alem_do_eixo_continuidade(ap, bitola, lb)
    else:
        v = ap.b / 2 - ap.cobrimento
    return min(v / max(sen, 1e-3), max(ap.b, v)) if v > 0 else v / max(sen, 0.5)


def _corridas(tira: Tira, cam: dm.Camada, pernas, lb: float, frac: float, cruza: float, chave: str, sozinha: bool) -> am.PosicaoLaje | None:
    """A posição das barras de lado a lado da `tira`. Tira mais estreita que meio espaçamento não ganha barra (a vizinha está
    a menos de um espaçamento)."""
    d, s = tira.d, cam.espacamento
    if tira.f1 - tira.f0 <= s / 2 and not sozinha:
        return None
    barras = [(t, tira.la.u(d, t) - _alem(tira.la.apoio, tira.la.sen(d), cam.bitola, lb),
               tira.lb.u(d, t) + _alem(tira.lb.apoio, tira.lb.sen(d), cam.bitola, lb)) for t in _linhas(tira.f0, tira.f1, s)]
    barras = [q for q in barras if q[2] - q[1] >= 0.10]
    if not barras:
        return None
    faixa, reta = _na_faixa(d, barras, frac, cruza, chave)
    return am.PosicaoLaje(0, cam.papel, cam.face, d, cam.bitola, s, [pernas(tira.la.apoio), reta, pernas(tira.lb.apoio)], [faixa])


def _aparar(pos: am.PosicaoLaje, limites, cruza: float) -> list:
    """`pos` refeita barra a barra: `limites(t)` → (deslocamento da barra, menor a, maior b, trecho) na linha `t`. As barras
    vizinhas do mesmo trecho ficam juntas, numa posição por trecho."""
    saida = []
    for f in pos.faixas:
        d = f.direcao or pos.direcao
        ku, kt = (0, 1) if d == "x" else (1, 0)
        a, b = sorted((f.eixo[0][ku], f.eixo[-1][ku]))
        n, t0, t1 = f.quantidade, f.inicio[kt], f.fim[kt]
        grupos: list = []
        for i in range(n):
            t = (t0 + t1) / 2 if n == 1 else t0 + i * (t1 - t0) / (n - 1)
            desvio, menor, maior, trecho = limites(t)
            q = (t, max(a + desvio, menor), min(b + desvio, maior))
            if q[2] - q[1] < 0.10:
                continue
            if not grupos or grupos[-1][0] != trecho:
                grupos.append((trecho, []))
            grupos[-1][1].append(q)
        inteiros = [all(abs((q[2] - q[1]) - (b - a)) <= 1e-3 for q in barras) for _t, barras in grupos]
        if all(inteiros):                                  # nenhuma barra cortada: a faixa segue uma só
            grupos = [("", [q for _t, barras in grupos for q in barras])] if grupos else []
            inteiros = [True] * len(grupos)
        for (_t, barras), inteira in zip(grupos, inteiros):
            faixa, reta = _na_faixa(d, barras, 0.5, cruza, f.chave, f.lado)
            saida.append(replace(pos, marca=0, faixas=[faixa], trechos=[pos.trechos[0], pos.trechos[1] if inteira else reta, pos.trechos[2]]))
    return saida


def _limites_do_lado(c: Contorno, lado: Lado, d: str, u0: float):
    """Os limites das barras que saem do `lado` para dentro da laje: param no lado oposto (na face de fora da viga menos o
    cobrimento, na borda livre um cobrimento antes; na laje vizinha, na linha do lado)."""
    def limites(t):
        dentro = lado.u(d, t)
        o = c.oposto(d, t, lado)
        menor, maior, trecho = -math.inf, math.inf, None
        if o is not None:
            q, u = o
            trecho = (q.a, q.b)
            passa = 0.0 if q.apoio.vizinha_id else _alem(q.apoio, q.sen(d), 0.0, 0.0)
            if lado.nome(d).endswith("0"):
                maior = u + passa
            else:
                menor = u - passa
        return dentro - u0, menor, maior, trecho
    return limites


def _sem_o_corte(c: Contorno, lado: Lado, d: str):
    """Os limites de `_limites_do_lado` sem parar no corte do contorno: a laje em anel é desenhada com um corte que liga os dois
    contornos (o mesmo segmento percorrido nos dois sentidos), e ali o concreto é contínuo (D-4176). Na linha que não sai de uma viga
    na reta do `lado`, None."""
    def limites(t):
        q = c.tira_na_linha(d, t, lado)
        meu = None if q is None else q.la if lado.nome(d).endswith("0") else q.lb
        if meu is None or abs(meu.u(d, t) - lado.u(d, t)) > 1e-3 or not meu.apoio.viga_id:
            return None
        while True:
            sobe = lado.nome(d).endswith("0")
            fim = q.lb if sobe else q.la
            if not any(math.dist(fim.a, o.b) < 1e-3 and math.dist(fim.b, o.a) < 1e-3 for o in c.lados):
                break
            u = fim.u(d, t)
            outra = next((o for o in c.tiras[d] if o is not q and o.t0 - 1e-4 <= t <= o.t1 + 1e-4
                          and abs((o.la if sobe else o.lb).u(d, t) - u) < 1e-3), None)
            if outra is None:
                break
            q = outra
        return _limites_do_lado(replace(c, tiras={**c.tiras, d: [replace(q, la=lado) if lado.nome(d).endswith("0") else replace(q, lb=lado)]}),
                                lado, d, 0.0)(t)
    return limites


def _canto_reto(p: Lado, q: Lado) -> bool:
    """O lado `q` segue o `p` num canto saliente em ângulo reto, os dois sobre viga e sem laje vizinha."""
    return (math.dist(p.b, q.a) < 1e-6 and p.reto and q.reto and abs(p.normal[0] * q.normal[0] + p.normal[1] * q.normal[1]) < 1e-6
            and p.normal[0] * q.normal[1] - p.normal[1] * q.normal[0] > 0
            and all(s.apoio.viga_id and not s.apoio.vizinha_id for s in (p, q)))


def painel_da_laje(laje, c: Contorno, lambda_lim: float) -> pn.Painel:
    """O painel da laje inteira: a caixa do contorno, o apoio que mais cobre cada lado dela e o menor vão livre de contorno.
    A armadura em uma direção só vale com as barras principais apoiadas nas duas pontas."""
    xs, ys = [p[0] for p in c.pts], [p[1] for p in c.pts]
    apoios = {}
    for nome in pn.LADOS:
        d = nome[0]
        limite = {"x0": min(xs), "x1": max(xs), "y0": min(ys), "y1": max(ys)}[nome]
        sobre = [q for q in c.lados if q.reto and q.sen(d) > 0.5 and q.nome(d) == nome and abs(q.a[0 if d == "x" else 1] - limite) < 1e-6]
        q = max(sobre, key=lambda q: (bool(q.apoio.viga_id), q.comprimento), default=None)
        apoios[nome] = replace(q.apoio, lado=nome, vizinha_id="", vizinha="") if q is not None else _livre(nome)
    vaos = {d: max(q.vao for q in c.tiras[d]) for d in ("x", "y")}
    p = pn.Painel(laje.id, laje.nome, min(xs), min(ys), max(xs), max(ys), float(laje.espessura), apoios, lambda_lim, (),
                  min(vaos.values()))
    dp, sec = p.direcao_principal, p.direcao_secundaria
    solta = any(q.la.apoio.livre or q.lb.apoio.livre for q in c.tiras[dp])
    if solta or vaos[sec] <= lambda_lim * vaos[dp] + 1e-9:
        p = replace(p, lambda_lim=math.inf)
    return p


def armar(lp, laje, c: Contorno, par: dm.ParametrosLaje, ler, media, malha: float, lambda_lim: float, dobra_extremo: bool,
          como_armar: dict, retorno_h: float) -> None:
    """Enche `lp` (painel, momentos, dimensionamento, armação e partes) da maciça recortada, sem a continuidade
    (`processamento._continuidades`, pelas partes dos lados). `ler(painel)`: `esforcos.momentos` da grelha; `media(momentos,
    painel)`: as médias das faixas positivas como na retangular; `como_armar`: os critérios do negativo de borda de
    `armacao.armar`."""
    from estructo.concreto import ancoragem as anc
    lp.contorno_recortado, lp.painel = list(c.pts), painel_da_laje(laje, c, lambda_lim)
    p = lp.painel
    aco = "CA-60" if par.fyk >= 600 else "CA-50"

    def lb(phi):
        return anc.lb(par.fck, phi, aco) / 1000.0

    # 1. positivos: o momento de cada tira
    das_tiras = []
    for d in ("x", "y"):
        for q in c.tiras[d]:
            sub = _painel_da_tira(p, q)
            m = ler(sub)
            media(m, sub)
            g = m.agrupamentos[d]
            g.zona_max, g.demais = list(g.faixas), []
            das_tiras.append((q, sub, m))
    total = es.MomentosLaje(positivo={d: max(m.positivo[d] for q, _s, m in das_tiras if q.d == d) for d in ("x", "y")},
                            negativo=dict.fromkeys(pn.LADOS, 0.0), barras=max(m.barras for _q, _s, m in das_tiras))
    for d in ("x", "y"):
        maior = max((m for q, _s, m in das_tiras if q.d == d), key=lambda m, d=d: m.positivo[d])
        total.agrupamentos[d], total.faixas[d] = maior.agrupamentos[d], maior.faixas.get(d, [])
        total.origem[d] = maior.origem.get(d, "")
    lp.momentos = total
    if p.uma_direcao and total.positivo[p.direcao_secundaria] > total.positivo[p.direcao_principal]:
        p = lp.painel = replace(p, lambda_lim=math.inf)          # o recorte levou o momento maior ao vão maior: duas direções
    dim = lp.dimensionamento = dm.dimensionar(p, total, replace(par, negativo_de_borda=False))
    dim.parametros = par
    arm = lp.armacao = am.ArmacaoLaje(p, dim)
    lp.partes = []
    primeira = dim.camadas[0]
    dobra = am._cm(p.h - 2 * par.cobrimento)
    corridas = [cam for cam in dim.camadas if cam.face == dm.INFERIOR or cam.papel == dm.MALHA_SUPERIOR]
    das_direcoes = {cam.direcao: cam for cam in corridas if cam.face == dm.INFERIOR}
    dim.camadas = [cam for cam in corridas if cam.face != dm.INFERIOR]
    for cam in corridas:
        d, positiva = cam.direcao, cam.face == dm.INFERIOR
        secundaria = d == p.direcao_secundaria
        alto = dobra
        if positiva and cam is not primeira:           # apoiada na de baixo: h − 2c − ø dela, como na retangular
            alto = int(math.floor((p.h - 2 * par.cobrimento) * 100 - primeira.bitola / 10 + 1e-6))

        def pernas(ap, positiva=positiva, alto=alto):
            if ap.vizinha_id:
                return 0
            if positiva:
                return alto if dobra_extremo else 0
            return dobra if ap.livre else max(dobra, int(como_armar["negativo_dobra_viga_cm"]))
        for ap in {q.apoio for t in c.tiras[d] for q in (t.la, t.lb)} if positiva else ():
            if ap.viga_id and ap.b / 2 - ap.cobrimento < 0.04 - 1e-9:
                arm.avisos.append(f"{cam.papel}: a barra passa menos de 4 cm do eixo da viga {ap.viga} (20.1)")
        frac, cruza = ((0.8, 0.75) if secundaria else (0.2, 0.25)) if positiva else ((0.7, 0.7) if secundaria else (0.3, 0.3))
        novas = []
        for q, sub, m in das_tiras:
            if q.d != d:
                continue
            propria = _da_tira(cam, q, m, c.tiras[d], p.h, par) if positiva else cam
            if positiva:
                lp.partes.append(Parte(lp.laje_id, lp.nome, sub, m, dm.DimensionamentoLaje(sub, m, par, [propria]), arm, lp.avisos, None, c))
                if not any(propria is k for k in dim.camadas):
                    dim.camadas.append(propria)
            pos = _corridas(q, propria, pernas, lb(cam.bitola), frac, cruza, d if positiva else f"malha {d}", len(c.tiras[d]) == 1)
            if pos is not None:
                novas.append(pos)
        _juntar(arm, novas)
    dim.camadas.sort(key=lambda k: (k.face != dm.INFERIOR, k.direcao != p.direcao_principal, -k.as_efetiva))
    # 2. lados: negativo de borda, U da borda livre e o que a continuidade vai ler
    for lado in c.lados:
        ap = lado.apoio
        dominante = "x" if lado.sen("x") >= lado.sen("y") else "y"
        duas = min(lado.sen("x"), lado.sen("y")) > SEN_DUAS and not ap.livre
        for d in ("x", "y") if duas else (dominante,):
            sub = _painel_do_lado(p, c, lado, d, lb(das_direcoes["y" if d == "x" else "x"].bitola))
            nome = lado.nome(d)
            u0 = getattr(sub, nome)
            limites = _limites_do_lado(c, lado, d, u0)
            if ap.livre:
                _borda_livre(arm, sub, lado, das_direcoes[d], par, retorno_h, limites)
                continue
            m = _momentos_do_lado(ler, sub, lado, d, malha)
            do_lado = dm.DimensionamentoLaje(sub, m, par, [])
            lp.partes.append(Parte(lp.laje_id, lp.nome, sub, m, do_lado, arm, lp.avisos, lado, c))
            total.negativo[nome] = max(total.negativo[nome], m.negativo.get(nome, 0.0))
            total.alcance_negativo[nome] = max(total.alcance_negativo.get(nome, 0.0), m.alcance_negativo.get(nome, 0.0))
            total.faixas.setdefault(nome, []).extend(m.faixas.get(nome, []))
            if ap.vizinha_id:
                continue
            feito = dm.dimensionar(sub, m, par)
            dim.avisos += [a for a in feito.avisos if a.startswith(dm.NEGATIVA_BORDA) and a not in dim.avisos]
            cam = feito.camada(dm.NEGATIVA_BORDA, nome)
            if cam is None:
                continue
            do_lado.camadas.append(cam)
            dim.camadas.append(cam)
            f0, f1 = sub.faces("y" if d == "x" else "x")
            if f1 - f0 <= cam.espacamento and cam.as_calc <= cam.as_min:
                continue                                   # a sobra mais estreita que um espaçamento, sem momento
            novas = am.armar(do_lado, dobra_extremo=dobra_extremo, **como_armar).posicoes
            _juntar(arm, [q for pos in novas for q in _aparar(pos, limites, 0.85 if nome.endswith("0") else 0.15)])
    arm.avisos += am.avisos_corte_dobra(arm.posicoes)


def _da_tira(cam: dm.Camada, q: Tira, m, tiras_d: list, h: float, par) -> dm.Camada:
    """A camada da tira: a da direção ou, na tira larga que economiza aço, a do momento dela (`faixas.homogeneizar`)."""
    md = m.positivo[cam.direcao]
    as_calc = dm.as_flexao(md, h, cam.d, par.fck_flexao, par.fyk_flexao)
    bitola, s, _av = dm.escolher(max(as_calc, cam.as_min), cam.s_max, h * 1000 / 8, par, cam.face)
    as_ = dm.area_barra(bitola) / s
    area = sum((t.t1 - t.t0) * t.vao for t in tiras_d)
    economia = (q.t1 - q.t0) * q.vao * (cam.as_efetiva - as_) / (area * cam.as_efetiva)
    if q.t1 - q.t0 < par.faixas_largura_minima - 1e-9 or economia < max(par.faixas_economia_minima, 1e-9) - 1e-12:
        return cam
    return replace(cam, md=md, as_calc=as_calc, bitola=bitola, espacamento=s, avisos=[])


def _borda_livre(arm, sub, lado: Lado, cam, par, retorno_h, limites) -> None:
    """O U e as 2 barras de canto do trecho de borda livre (20.2, `armacao.armar_borda_livre`)."""
    d, nome = cam.direcao, lado.nome(cam.direcao)
    local = am.ArmacaoLaje(sub, dm.DimensionamentoLaje(sub, None, par, [cam]))
    avisos = am.armar_borda_livre(local, retorno_h, par.fck, so_o_lado=nome)
    arm.avisos += [a for a in avisos if a not in arm.avisos]
    novas = []
    for pos in local.posicoes:
        if pos.papel == am.PAPEL_BORDA_LIVRE:
            if not lado.reto:                              # ao longo do lado inclinado
                k = 1 if d == "x" else 0
                f = pos.faixas[0]
                recuo = f.eixo[0][1 - k] - getattr(sub, nome)
                f.eixo = [_pt(d, lado.u(d, q[k]) + recuo, q[k]) for q in f.eixo]
                pos.trechos = [0, am._cm(math.dist(*f.eixo)), 0]
            novas.append(pos)
            continue
        for q in _aparar(pos, limites, 0.5):               # laje mais estreita que a aba: as duas abas até o outro lado
            novas.append(replace(q, retornos=tuple(min(r, q.trechos[1]) for r in q.retornos)))
    _juntar(arm, novas)


# ----------------------------------------------------------------------------------------------------- continuidade

def apoios_com_vizinha(lp):
    """[(laje ou parte dela, lado, apoio)] dos lados de `lp` com laje vizinha: na recortada, uma parte por trecho de lado."""
    if not getattr(lp, "partes", None):
        return [(lp, lado, ap) for lado, ap in lp.painel.apoios.items() if ap.vizinha_id]
    saida = []
    for q in lp.partes:
        if q.trecho is not None and q.trecho.apoio.vizinha_id:
            lado = next(k for k, a in q.painel.apoios.items() if a.vizinha_id)
            saida.append((q, lado, q.painel.apoios[lado]))
    return saida


def do_outro_lado(lb, lado_b: str, lp, lado: str):
    """A laje vizinha `lb` vista da viga do `lado` de `lp`: ela mesma ou, na recortada, a parte do trecho comum (None quando
    não há trecho dela nessa viga)."""
    if lb is None or not getattr(lb, "partes", None):
        return lb
    o = "y" if lado[0] == "x" else "x"
    eixo, (t0, t1) = getattr(lp.painel, lado), lp.painel.eixos(o)
    melhor, comum = None, 0.05
    for q in lb.partes:
        ap = q.painel.apoios.get(lado_b)
        if q.trecho is None or ap is None or ap.vizinha_id != lp.laje_id or abs(getattr(q.painel, lado_b) - eixo) > 2 * rc.TOL_VIGA:
            continue
        s0, s1 = q.painel.eixos(o)
        if min(t1, s1) - max(t0, s0) > comum:
            melhor, comum = q, min(t1, s1) - max(t0, s0)
    return melhor


def chave_do_apoio(q, lado: str) -> tuple:
    """Identifica o lado de uma laje ou o trecho de uma parte, para o negativo de continuidade sair uma vez só."""
    return (q.laje_id, lado, id(q) if isinstance(q, Parte) else 0)


def aparar_continuidade(novas: list, pa, lado_a: str, pb, lado_b: str) -> None:
    """O negativo de continuidade não passa do outro lado da laje recortada (`pa` ou `pb`)."""
    if not any(isinstance(q, Parte) for q in (pa, pb)):
        return

    def limites(t):
        menor, maior, trechos = -math.inf, math.inf, []
        for q, lado in ((pa, lado_a), (pb, lado_b)):
            if isinstance(q, Parte):
                _desvio, a, b, trecho = _limites_do_lado(q.contorno, q.trecho, lado[0], getattr(q.painel, lado))(t)
                menor, maior = max(menor, a), min(maior, b)
                trechos.append(trecho)
        return 0.0, menor, maior, tuple(trechos)
    novas[:] = [q for pos in novas for q in _aparar(pos, limites, 0.8)]


def fechar_continuidade(lp) -> None:
    """Depois da continuidade: as camadas das partes entram no dimensionamento da laje."""
    for q in lp.partes:
        lp.dimensionamento.camadas += [cam for cam in q.dimensionamento.camadas
                                       if not any(cam is k for k in lp.dimensionamento.camadas)]


# ------------------------------------------------------------------------------------------------ negativos internos

def _barras_de_cima(lajes) -> dict:
    """{direção: [(t, a, b, espaçamento, As cm²/m, faixa)]} das barras de cima das `lajes`."""
    saida: dict = {"x": [], "y": []}
    for lp in lajes:
        for pos in lp.armacao.posicoes:
            if pos.face != dm.SUPERIOR or pos.papel == am.PAPEL_BORDA_LIVRE:
                continue
            for f in pos.faixas:
                d = f.direcao or pos.direcao
                ku, kt = (0, 1) if d == "x" else (1, 0)
                a, b = sorted((f.eixo[0][ku], f.eixo[-1][ku]))
                t0, t1, n = f.inicio[kt], f.fim[kt], f.quantidade
                s = pos.espacamento or 0.20
                dela = (s, dm.area_barra(pos.bitola) / s, id(f))
                saida[d] += [(*q, *dela) for q in f.barras] or [
                    ((t0 + t1) / 2 if n == 1 else t0 + i * (t1 - t0) / (n - 1), a, b, *dela) for i in range(n)]
    return saida


def _cm2(v: float) -> str:
    return f"{v:.2f}".replace(".", ",")


def _no_apoio(c: Contorno, p) -> bool:
    """O ponto está sobre uma viga ou pilar do contorno (até a face): ali o momento é o da face, lido fora."""
    for q in c.lados:
        if q.apoio.viga_id:
            s = min(max(((p[0] - q.a[0]) * (q.b[0] - q.a[0]) + (p[1] - q.a[1]) * (q.b[1] - q.a[1])) / q.comprimento ** 2, 0.0), 1.0)
            if math.dist(p, (q.a[0] + s * (q.b[0] - q.a[0]), q.a[1] + s * (q.b[1] - q.a[1]))) < q.apoio.b / 2 - 1e-6:
                return True
    return False


def momento_sem_armadura(h: float, fck: float) -> float:
    """kN·m/m que a seção de 1 m resiste sem armadura: W·0,85·fctd, com γc = 1,2 × 1,4 (NBR 6118:2023 24.5.1 e 24.5.2.1). Abaixo
    dele o negativo fora das barras não ganha armadura própria."""
    from estructo.concreto import ancoragem as anc
    return h * h / 6 * 0.85 * anc.fctd(fck, 1.2 * anc.GAMA_C) * 1000.0


def _existente(barras: list, u: float) -> float:
    """cm²/m das barras (já só as da linha) que passam no ponto `u`, cada faixa uma vez."""
    return sum({f: as_ for a, b, as_, f in barras if a - 1e-3 <= u <= b + 1e-3}.values())


def _zonas_descobertas(c: Contorno, d: str, linhas: dict, barras: list, limite: float, malha: float, alcance: float, necessaria) -> list:
    """[[(t, u0, u1, m, largura, falta, sem barra?)]]: em cada linha da grelha na direção `d`, os trechos com negativo acima do `limite`
    em que o As das barras de cima não chega ao de `necessaria(m)`, com a maior falta (cm²/m); os de linhas seguidas a menos de `alcance` um do outro (as barras se encontrariam) ficam na mesma zona."""
    trechos = []
    for (d_, t), pontos in sorted(linhas.items()):
        if d_ != d:
            continue
        perto = [(a, b, as_, f) for tb, a, b, s, as_, f in barras if abs(tb - t) <= s / 2 + 0.01]
        atual: list = []
        for u, m, w in [*pontos, (math.inf, 0.0, 0.0)]:
            if m > limite and (not atual or u - atual[-1][0] <= malha + 1e-3):
                atual.append((u, m, w))
                continue
            soltos = [(*q, necessaria(q[1]) - e, e) for q in atual if not _no_apoio(c, _pt(d, q[0], t))
                      for e in [_existente(perto, q[0])] if necessaria(q[1]) > 1.02 * e]
            if soltos:
                trechos.append((t, soltos[0][0], soltos[-1][0], max(q[1] for q in soltos), soltos[0][2], max(q[3] for q in soltos),
                                any(q[4] <= 0 for q in soltos)))
            atual = [(u, m, w)] if m > limite else []
    zonas: list = []
    for q in trechos:
        juntas = [z for z in zonas if any(0 <= q[0] - r[0] <= 2 * malha and q[1] <= r[2] + alcance and r[1] <= q[2] + alcance for r in z)]
        zonas = [z for z in zonas if not any(z is j for j in juntas)] + [[*(r for z in juntas for r in z), q]]
    return [sorted(z) for z in zonas]


def negativos_internos(lp, linhas: dict, par, malha: float, dobra_viga_cm: int, outras=()) -> list:
    """D-2914: o negativo da grelha que nenhuma barra de cima cobre (além do canto reentrante, junto da borda livre inclinada) ganha
    barras próprias, com o maior momento da zona e o comprimento até ele acabar mais a decalagem al = 1,5·d (17.4.2.2) e
    ℓb (9.4.2.4). `linhas`: `esforcos.negativos_nos_pontos`; `outras`: as lajes vizinhas, cujas barras de continuidade entram na
    laje. Devolve os avisos."""
    from estructo.concreto import ancoragem as anc
    from estructo.vigas.parametros import rho_min_tabela
    c, h, avisos = lp.partes[0].contorno, lp.painel.h, []
    limite, dobra = momento_sem_armadura(h, par.fck), am._cm(h - 2 * par.cobrimento)
    aco = "CA-60" if par.fyk >= 600 else "CA-50"
    for d in ("x", "y"):
        alcance = 2 * (1.5 * h + anc.lb(par.fck, min(par.bitolas), aco) / 1000.0)
        d0 = par.altura_util(h, min(par.bitolas), d) if par.camadas_tqs else h - par.cobrimento - min(par.bitolas) / 2000

        def necessaria(m, d0=d0):
            return dm.as_flexao(m, h, d0, par.fck_flexao, par.fyk_flexao)
        for zona in _zonas_descobertas(c, d, linhas, _barras_de_cima([lp, *outras])[d], limite, malha, alcance, necessaria):
            u0, u1 = min(q[1] for q in zona), max(q[2] for q in zona)          # um comprimento só na zona
            md, phi = max(q[3] for q in zona), min(par.bitolas)
            t0, t1 = zona[0][0] - zona[0][4] / 2, zona[-1][0] + zona[-1][4] / 2
            o = "y" if d == "x" else "x"
            falta, sem_barra = max(q[5] for q in zona), any(q[6] for q in zona)
            for _ in range(2):
                dn = par.altura_util(h, phi, d) if par.camadas_tqs else h - par.cobrimento - phi / 2000
                cam = dm._camada(dm.NEGATIVA_INTERNA, d, dm.SUPERIOR, md, h, dn, rho_min_tabela(par.fck) * h * 1e4, "Tabela 19.1: ρs ≥ ρmín",
                                 min(2 * h, 0.20), h * 1000 / 8, par)
                if not sem_barra:                      # já há barras em toda a zona: as novas completam o As que falta
                    cam.as_calc, cam.as_min, cam.regra_min = falta * d0 / dn, 0.0, f"completa as barras que já passam ({_cm2(cam.as_calc - falta)} cm²/m)"
                    cam.bitola, cam.espacamento, cam.avisos = dm.escolher(cam.as_calc, cam.s_max, h * 1000 / 8, par, cam.face)
                if cam.bitola == phi:
                    break
                phi = cam.bitola
            cam.regra_min += f"; {o} = {t0:.2f} a {t1:.2f} m".replace(".", ",")
            passa = 1.5 * dn + anc.lb(par.fck, cam.bitola, aco) / 1000.0
            grupos: list = []
            for t in _linhas(t0, t1, cam.espacamento):
                na_linha = min(zona, key=lambda q: abs(q[0] - t))
                meio = (na_linha[1] + na_linha[2]) / 2
                tira = next((q for q in c.tiras[d] if q.t0 - 1e-4 <= t <= q.t1 + 1e-4
                             and q.la.u(d, t) - 0.05 <= meio <= q.lb.u(d, t) + 0.05), None)
                if tira is None:
                    continue
                # o comprimento em múltiplos de 5 cm; a ponta que passaria do contorno para nele, dobrada
                a, b = math.floor((u0 - passa) * 20) / 20, math.ceil((u1 + passa) * 20) / 20
                menor = tira.la.u(d, t) - _alem(tira.la.apoio, tira.la.sen(d), cam.bitola, passa)
                maior = tira.lb.u(d, t) + _alem(tira.lb.apoio, tira.lb.sen(d), cam.bitola, passa)
                pernas = tuple(0 if livre or q.apoio.vizinha_id else dobra if q.apoio.livre else max(dobra, dobra_viga_cm)
                               for livre, q in ((a >= menor, tira.la), (b <= maior, tira.lb)))
                chave = (pernas, tira.la.a, tira.lb.a)
                if not grupos or grupos[-1][0] != chave:
                    grupos.append((chave, []))
                grupos[-1][1].append((t, max(a, menor), min(b, maior)))
            novas = []
            for ((antes, depois), *_t), barras in grupos:
                faixa, reta = _na_faixa(d, barras, 0.85, 0.75, f"{d} interno")
                novas.append(am.PosicaoLaje(0, cam.papel, cam.face, d, cam.bitola, cam.espacamento, [antes, reta, depois], [faixa]))
            if not novas:
                continue
            _juntar(lp.armacao, novas)
            lp.dimensionamento.camadas.append(cam)
            avisos += [f"{cam.papel} em {d}: {a}" for a in cam.avisos] + am.avisos_corte_dobra(novas)
    return avisos


def parte_da_camada(lp, cam):
    """O pedaço da laje de onde saiu a camada `cam`, com o painel e os momentos dela (na retangular, a própria laje)."""
    donas = [q for q in getattr(lp, "partes", None) or () if any(k is cam for k in q.dimensionamento.camadas)]
    if not donas:
        return lp
    return max(donas, key=lambda q: q.momentos.positivo.get(cam.direcao, 0.0)) if cam.face == dm.INFERIOR else donas[0]


def apoios_da_laje(lp) -> list:
    """Os apoios de todos os lados da laje: os quatro do painel ou os do contorno recortado."""
    partes = getattr(lp, "partes", None)
    return [q.apoio for q in partes[0].contorno.lados] if partes else list(lp.painel.apoios.values())


def contorno_externo(lp) -> list:
    """O contorno da recortada até a face de fora das vigas (m), para o concreto que hospeda as barras no 3D."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union
    c = lp.partes[0].contorno
    partes = [Polygon(c.pts), *(LineString([q.a, q.b]).buffer(q.apoio.b / 2, cap_style=3) for q in c.lados if q.apoio.b > 0)]
    fora = unary_union(partes)
    return [tuple(p) for p in fora.exterior.coords[:-1]] if fora.geom_type == "Polygon" else list(c.pts)


def cantos(lp) -> list:
    """Uma vista de `lp` por canto saliente em ângulo reto entre duas vigas sem continuidade, para a armadura de canto
    (`lajes.cantos`)."""
    saida = []
    lados = [q.trecho for q in lp.partes if q.trecho is not None]
    p = lp.painel
    for a in lados:
        for b in lados:
            if a is b or not _canto_reto(a, b):
                continue
            em_x, em_y = (a, b) if a.sen("x") > 0.5 else (b, a)
            nx, ny = em_x.nome("x"), em_y.nome("y")
            caixa = {nx: em_x.a[0], ny: em_y.a[1]}
            xs, ys = [q[0] for q in (a.a, a.b, b.a, b.b)], [q[1] for q in (a.a, a.b, b.a, b.b)]
            caixa = {"x0": min(xs), "x1": max(xs), "y0": min(ys), "y1": max(ys), **caixa}
            apoios = {k: _livre(k) for k in pn.LADOS}
            apoios[nx], apoios[ny] = em_x.apoio_na("x"), em_y.apoio_na("y")
            saida.append(SimpleNamespace(painel=replace(p, apoios=apoios, **caixa), armacao=lp.armacao,
                                         dimensionamento=lp.dimensionamento, nome=lp.nome, laje_id=lp.laje_id,
                                         limites={d: _sem_o_corte(lp.partes[0].contorno, lado, d)
                                                  for d, lado in (("x", em_x), ("y", em_y))}))
    return saida
