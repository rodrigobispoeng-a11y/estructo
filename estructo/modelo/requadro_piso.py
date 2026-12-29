"""O requadro da abertura larga do piso metálico (AS.6c, D-3740 a D-3742): barras ao longo do vão, de viga a viga, e travessas nas bordas que a
abertura cortou, com a chapa da ligação em cada ponta. Sem Qt.

Tudo se resolve no plano do painel (s ao longo do vão da peça, t atravessado), como em `macros_piso`. As barras são do pórtico como qualquer outra;
a conta daqui só escolhe o perfil. A ligação se verifica em `aco.requadros`.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field, replace

import numpy as np

from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import macros_piso as mp

DEITADA = 0.30                   # m do eixo de uma barra por cima da outra para já não ser só a ponta que chega
NA_FACE = 0.010                  # m, entre as mesas da travessa e da viga vizinha
DA_LIGACAO = 0.020               # m além da mesa do apoio em que a da barra pode estar recortada: ali não vai parafuso do piso
LONGE_DA_BORDA = 35.0            # mm, do chumbador à borda da placa
AO_LADO_DA_MESA = 70.0           # mm de placa de cada lado da barra, para os chumbadores


@dataclass(eq=False)
class BarraDoRequadro:
    chave: str                   # «A1L1» (ao longo) ou «A1T1» (travessa)
    perfil: str
    a: tuple[float, float]       # (s, t) das pontas
    b: tuple[float, float]
    apoios: tuple                # as duas `macros_piso.Viga`
    cargas: list = field(default_factory=list)               # [(posição em m, travessa)]
    faixa: float = 0.0           # m de piso em cima da travessa

    @property
    def comprimento(self) -> float:
        return math.dist(self.a, self.b)


class _NaoCabe(Exception):
    pass


# --- onde ele entra ----------------------------------------------------------------------------------------------------------------
def _da_borda(p, lado: int, q, y0: float, y1: float) -> list:
    """As faixas da peça que a abertura `q` corta, entre as laterais dela."""
    from shapely.geometry import Point
    return [f for f in p.faixas if f.t1 > y0 + 1e-6 and f.t0 < y1 - 1e-6 and q.exterior.distance(Point(f.a if lado else f.b, (f.t0 + f.t1) / 2)) < 1e-4]


def _pede(pecas, v: dict, lado: int, q, y0: float, y1: float) -> bool:
    """Se alguma peça fica solta nesta borda, ou em balanço além do que resiste."""
    from estructo.aco import pisos
    from estructo.aco.escadas import CRITERIOS
    proprio, ponta = pisos.peso_do_piso(v), 1 - lado                  # a peça de antes da abertura acaba nela; a de depois começa
    for p in pecas:
        for f in _da_borda(p, lado, q, y0, y1):
            if f.pende[ponta]:
                continue
            if not f.firme:
                return True
            so_esta = replace(f, pende=[ponta != 0, ponta != 1])
            casos = pisos.da_peca([so_esta], v, v["permanente"], proprio, CRITERIOS)[1]
            if any(x.aproveitamento > 1.0 + 1e-6 for x in casos if x.combinacao.startswith("Balanço")):
                return True
    return False


def cercada(s, q) -> tuple[float, float, float, float] | None:
    """O retângulo do requadro, em volta do que a abertura `q` toma do piso entre as bordas ao longo do vão (AS.6e, D-3746)."""
    from shapely.geometry import box
    x0, y0, x1, y1 = q.bounds
    if y0 < 0.0 or y1 > s.T:
        q = q.intersection(box(x0 - 1.0, 0.0, x1 + 1.0, s.T))
    return None if q.is_empty else q.bounds


def _alem_da_travessa(q, lado: int, borda: float, eixo: float, vao: float, y0: float, y1: float) -> float:
    """m a mais na faixa da travessa pelo piso que passa da borda do retângulo até a da abertura, em média ao longo dela. A tira com o balanço c além
    do eixo, num vão L, pesa nela L/2 + c + c²/(2L)."""
    from shapely.geometry import LineString
    x0, _y0, x1, _y1 = q.bounds
    n, soma, c0 = max(20, math.ceil((y1 - y0) / 0.02)), 0.0, abs(borda - eixo)
    for k in range(n):
        t = y0 + (k + 0.5) * (y1 - y0) / n
        corte = q.intersection(LineString([(x0 - 1.0, t), (x1 + 1.0, t)]))
        if not corte.is_empty:
            c = abs((corte.bounds[2] if lado else corte.bounds[0]) - eixo)
            soma += c - c0 + (c * c - c0 * c0) / (2 * vao)
    return soma / n


def por(s, v: dict, todas: list, pecas: list, obstaculos) -> None:
    """Põe o requadro em `s` (barras, apoios e as faixas refeitas) e o aviso do que não coube. `pecas`: as do piso
    sem os recortes dos montantes, que é por onde o «Automático» se decide (D-3745). `obstaculos(altura)`: o que `no_caminho` acha."""
    from estructo.modelo.perfis_metalicos import perfil
    if v["requadro"] == cj.SEM_REQUADRO or not s.aberturas:
        return
    bordas = []
    for k, q in enumerate(s.aberturas, 1):
        if (caixa := cercada(s, q)) is None:
            continue
        x0, y0, x1, y1 = caixa
        if y1 - y0 < mp.RETALHO:
            continue
        for lado, borda in ((0, x0), (1, x1)):
            if not 1e-3 < borda < s.S - 1e-3 or not any(_da_borda(p, lado, q, y0, y1) for p in s.pecas):
                continue
            if any(x.s - x.viga.meia - 1e-6 <= borda <= x.s + x.viga.meia + 1e-6 and x.cobre(y0) and x.cobre(y1) for x in s.apoios):
                continue                                             # a borda já está em cima de uma viga
            if v["requadro"] == cj.SEMPRE or _pede(pecas, v, lado, q, y0, y1):
                bordas.append((k, lado, borda, y0, y1))
    if not bordas:
        return
    if v["perfil_requadro"] == cj.AUTOMATICO:
        # a barra mais alta que a viga em que chega perderia a alma no recorte
        alturas = [perfil(x.viga.perfil).h for x in s.apoios if x.viga.perfil]
        nomes = [n for n in cj.REQUADROS if not alturas or perfil(n).h <= min(alturas) + 5.0] or [cj.REQUADROS[0]]
    else:
        nomes = [v["perfil_requadro"]]
    melhor = None
    for nome in nomes:
        barras, recusas = _montar(s, bordas, nome, todas, obstaculos, v)
        pior = max((x for b in barras for x in _aproveitamentos(b, barras, v)), default=0.0)
        nota = (len(recusas), max(pior, 1.0 + 1e-6))                 # menos bordas sem requadro primeiro; entre os que passam, o mais leve
        if melhor is None or nota < melhor[0]:
            melhor = (nota, pior, nome, barras, recusas)
        if not recusas and pior <= 1.0 + 1e-6:
            break
    _nota, pior, nome, barras, recusas = melhor
    s.avisos += recusas
    if pior > 1.0 + 1e-6:
        s.avisos.append(f"com {nome} o requadro fica a {100 * pior:.0f} % do que resiste ou do limite de flecha. "
                        + ("Escolha um perfil mais pesado." if len(nomes) == 1 else "Ponha uma viga junto da abertura."))
    if not barras:
        return
    s.requadro = barras
    minhas = [viga(s, b) for b in barras]
    s.apoios = sorted([*s.apoios, *mp.apoios(minhas, s.O, s.d, s.w, float(s.O[2]), outras=[*todas, *minhas])], key=lambda x: (x.s, x.t0, x.viga.id))
    deitam = mp.ao_longo([*todas, *minhas], s.O, s.d, s.w, float(s.O[2]))
    for p in s.pecas:
        p.faixas = mp.faixas(p.lisa, _embaixo(p.lisa, s.apoios), deitam, p.recortes)


def no_caminho(s, edificio, minhas: set, altura: float) -> list[tuple[str, object, tuple, bool]]:
    """[(nome, contorno em (s, t), pontas do eixo, se a ponta também se liga na mesa)] do que ocupa os `altura` metros embaixo da face de cima das vigas. As
    pontas nessa altura, da barra solta e da viga de aço do pavimento: a que termina no eixo de uma barra do requadro se liga nela, e a viga, também na mesa
    (D-4510). A barra conta inteira, sem os cortes das ligações, que mudam com a macro."""
    from shapely.geometry import LineString, Point, Polygon

    from estructo.geometria.solidos import solidos_da_viga, solidos_do_pilar
    from estructo.modelo.guarda_corpo_no_piso import montantes_do_edificio
    from estructo.modelo.perfis_metalicos import catalogo
    z1 = float(s.O[2])
    z0, cat, saida = z1 - altura, catalogo(), []
    solidos = [(p.nome, solidos_do_pilar(edificio, p), ()) for p in edificio.pilares]
    solidos += [(v.nome, solidos_da_viga(edificio, v, pav.id), tuple(s.local(v.pontos[k]) for k in (0, -1)) if v.perfil in cat else ())
                for pav in edificio.pavimentos for v in pav.vigas]
    for nome, partes, pontas in solidos:
        saida += [(nome, Polygon([s.local(p) for p in q.contorno]).convex_hull, pontas, True) for q in partes
                  if len(q.contorno) > 2 and q.z0 < z1 - 0.001 and q.z1 > z0 + 0.001]
    minhas = minhas | montantes_do_edificio(edificio)                # AS.6d: em cima das vigas, e refeitos quando o requadro muda
    for b in edificio.barras_metalicas:
        if b.id in minhas or b.perfil not in cat:
            continue
        p, a, f = cat[b.perfil], np.array(b.inicio, float), np.array(b.fim, float)
        larg, alt = ((abs(m * math.cos(b.angulo)) + abs(n * math.sin(b.angulo))) / 1000 for m, n in ((p.b, p.h), (p.h, p.b)))
        deitada = math.dist(a[:2], f[:2]) / math.dist(a, f)
        k = mp._na_espessura(a, f, z0 - alt / 2 * deitada + 0.001, z1 + alt / 2 * deitada - 0.001)  # noqa: SLF001
        if len(k) == 2:
            q = [s.local(x) for x in k]
            if deitada > 0.02 and deitada < 0.9998:                  # a inclinada ocupa mais, em planta, que o trecho do eixo dela
                rumo, a_mais = np.subtract(q[1], q[0]) / math.dist(*q), alt / 2 * math.sqrt(1 - deitada ** 2)
                q = [tuple(q[0] - a_mais * rumo), tuple(q[1] + a_mais * rumo)]
            forma = LineString(q).buffer(larg / 2, cap_style=2) if math.dist(*q) > 0.01 else Point(q[0]).buffer(max(larg, alt) / 2, cap_style=3)
            saida.append((b.nome, forma, tuple(s.local(x) for x in (a, f) if z0 - 0.02 <= x[2] <= z1 + 0.02), False))
    return saida


def livre_do_chumbador(v: dict) -> float:
    """m, da face da viga de concreto à barra que corre na frente dos chumbadores da placa: a chapa, a ponta deles e a chave (D-3480)."""
    from estructo.aco.fabricacao import PARAFUSOS
    from estructo.geometria.pecas_de_aco import rosca_do_chumbador
    from estructo.modelo import pecas_soldadas as ps
    grupo = ps.ParafusosMetalicos(diametro=v["parafuso_requadro"], tipo=ps.PARABOLT)
    d, t = PARAFUSOS[v["parafuso_requadro"]][0], v["t_requadro"]
    return (max(rosca_do_chumbador(grupo, t), t + d) + d) / 1000.0


def _embaixo(forma, apoios) -> list:
    from shapely.geometry import box
    return [x for x in apoios if forma.intersection(box(x.s - x.viga.meia, x.t0, x.s + x.viga.meia, x.t1)).area > 1e-6]


def viga(s, b: BarraDoRequadro):
    from estructo.modelo.perfis_metalicos import perfil
    return mp.Viga(b.chave, 1, tuple(s.ponto(*b.a)[:2]), tuple(s.ponto(*b.b)[:2]), float(s.O[2]), perfil(b.perfil).b / 2000, b.perfil, True)


# --- as barras ---------------------------------------------------------------------------------------------------------------------
def _montar(s, bordas, nome: str, todas, obstaculos, v: dict) -> tuple[list[BarraDoRequadro], list[str]]:
    from shapely.geometry import LineString, Point, box

    from estructo.modelo.perfis_metalicos import perfil
    from estructo.modelo.trelicas_cobertura import TOL
    larg, alt = perfil(nome).b / 1000, perfil(nome).h
    painel, embaixo = box(0.0, 0.0, s.S, s.T), obstaculos(alt / 1000)
    ocupado: list[tuple[int, object]] = []                           # (abertura, contorno) das barras já postas
    ao_longo = []                                                    # [(t, s0, s1, meia, Viga ou BarraDoRequadro)]
    for x in todas:
        (s0, t0), (s1, t1) = s.local(x.a), s.local(x.b)
        if abs(x.topo - float(s.O[2])) <= mp.NIVEL and abs(t1 - t0) <= mp.PARALELA * math.dist(x.a, x.b):
            ao_longo.append(((t0 + t1) / 2, min(s0, s1), max(s0, s1), x.meia, x))
    barras: list[BarraDoRequadro] = []
    recusas: list[str] = []
    conta: dict[tuple, int] = {}

    def chave(k: int, letra: str) -> str:
        conta[(k, letra)] = conta.get((k, letra), 0) + 1
        return f"A{k}{letra}{conta[(k, letra)]}"

    def chega(q, pontas, na_mesa, eixo) -> bool:
        """A barra que termina no eixo desta (a viga, até na mesa), e não a que está deitada nele."""
        return any(eixo.distance(Point(x)) < 0.02 + na_mesa * larg / 2 for x in pontas) and q.intersection(eixo).length < DEITADA

    def vaga(k: int, s0, s1, t0, t1, a, b) -> None:
        """Recusa a barra de eixo `a` a `b` cuja mesa, entre as dos apoios, não tem lugar."""
        caixa = box(s0, t0, s1, t1).buffer(-0.001)
        if any(q.intersection(painel).intersects(caixa) for q in s.aberturas):
            raise _NaoCabe("ele passaria por dentro de uma abertura")
        outra = next((n for n, q in ocupado if q.intersects(caixa)), None)
        if outra:
            raise _NaoCabe(f"ele esbarra no da abertura {outra}; junte as duas ou afaste-as")
        choque = next((n for n, q, *pontas in embaixo if q.intersects(caixa) and not chega(q, *pontas, LineString([a, b]))), None)
        if choque:
            raise _NaoCabe(f"ele esbarra em {choque}")
    for k, lado, borda, y0, y1 in bordas:
        eixo = borda + (larg / 2 if lado else -larg / 2)
        novas, lados = [], []
        try:
            for sinal, lateral in ((-1, y0), (1, y1)):
                t = lateral + sinal * larg / 2
                antes = [x for x in s.apoios if x.s < eixo and x.t0 - TOL <= t <= x.t1 + TOL]
                depois = [x for x in s.apoios if x.s > eixo and x.t0 - TOL <= t <= x.t1 + TOL]
                if not antes or not depois:
                    raise _NaoCabe("falta uma viga de um dos lados dela")
                m, n = max(antes, key=lambda x: x.s), min(depois, key=lambda x: x.s)
                if eixo - larg / 2 < m.s + m.viga.meia + NA_FACE or eixo + larg / 2 > n.s - n.viga.meia - NA_FACE:
                    raise _NaoCabe("a borda está perto demais de uma viga; leve-a até o eixo da viga ou afaste-a")
                perto = []
                for tb, s0, s1, meia, quem in ao_longo:              # a viga que já corre rente à abertura serve
                    fora = sinal * (tb - lateral)
                    minimo = meia - 0.001 if isinstance(quem, BarraDoRequadro) else -meia
                    if minimo - 1e-6 <= fora <= mp.RECORTE + meia and s0 <= eixo - larg / 2 and s1 >= eixo + larg / 2:
                        perto.append((fora, tb, quem))
                if perto:
                    _fora, tb, quem = min(perto, key=lambda x: x[0])
                    if isinstance(quem, mp.Viga) and quem.perfil and alt > perfil(quem.perfil).h + 5.0:
                        raise _NaoCabe("a viga ao lado dela é mais baixa que as barras; escolha um perfil mais baixo")
                    lados.append((tb, quem))
                    continue
                baixa = next((x.viga for x in (m, n) if x.viga.perfil and alt > perfil(x.viga.perfil).h + 5.0), None)
                if baixa:
                    raise _NaoCabe("a viga em que ele chega é mais baixa que as barras; escolha um perfil mais baixo")
                vaga(k, m.s + m.viga.meia, n.s - n.viga.meia, t - larg / 2, t + larg / 2, (m.s, t), (n.s, t))
                nova = BarraDoRequadro("", nome, (m.s, t), (n.s, t), (m.viga, n.viga))
                novas.append((t, m.s, n.s, larg / 2, nova))
                lados.append((t, nova))
            # AS.6i (D-4430): a travessa corre na frente dos chumbadores das barras do requadro que chegam à viga de concreto
            chumbadas = [(ponta[0], apoio) for _t, quem in lados if isinstance(quem, BarraDoRequadro)
                         for ponta, apoio in zip((quem.a, quem.b), quem.apoios) if isinstance(apoio, mp.Viga) and not apoio.perfil]
            if any(abs(s0 - eixo) - larg / 2 - apoio.meia < livre_do_chumbador(v) for s0, apoio in chumbadas):
                raise _NaoCabe("a borda está perto demais da viga de concreto; leve-a até o eixo da viga ou afaste-a "
                               f"{1000 * (larg + livre_do_chumbador(v)):.0f} mm da face dela, para os chumbadores")
            meias = [larg / 2 if isinstance(quem, BarraDoRequadro) else quem.meia for _t, quem in lados]
            vaga(k, eixo - larg / 2, eixo + larg / 2, lados[0][0] + meias[0], lados[1][0] - meias[1], (eixo, lados[0][0]), (eixo, lados[1][0]))
        except _NaoCabe as erro:
            recusas.append(f"o requadro não coube na borda da abertura {k}: {erro}.")
            continue
        for x in novas:
            x[-1].chave = chave(k, "L")
            ao_longo.append(x)
            barras.append(x[-1])
            ocupado.append((k, box(x[1], x[0] - x[3], x[2], x[0] + x[3])))
        travessa = BarraDoRequadro(chave(k, "T"), nome, (eixo, lados[0][0]), (eixo, lados[1][0]), tuple(quem for _t, quem in lados))
        vizinhos = [x.s for x in s.apoios if (x.s > eixo if lado else x.s < eixo) and x.cobre((y0 + y1) / 2)]
        vizinho = (min if lado else max)(vizinhos, default=eixo)
        travessa.faixa = abs(borda - (vizinho + eixo) / 2) + _alem_da_travessa(s.aberturas[k - 1], lado, borda, eixo, max(abs(vizinho - eixo), 0.05), y0, y1)
        barras.append(travessa)
        ocupado.append((k, box(eixo - larg / 2, lados[0][0] + meias[0], eixo + larg / 2, lados[1][0] - meias[1])))
        for _t, quem in lados:
            if isinstance(quem, BarraDoRequadro):
                quem.cargas.append((eixo - quem.a[0], travessa))
    return barras, recusas


def _aproveitamentos(b: BarraDoRequadro, _barras, v: dict) -> list[float]:
    """Flexão, cortante e flecha da barra biapoiada, sem travamento entre as pontas, com as cargas do piso e os coeficientes de partida."""
    from estructo.aco import barras as ba
    from estructo.aco import pisos
    from estructo.aco.escadas import CRITERIOS as C
    from estructo.aco.materiais import E, PESO_ESPECIFICO
    from estructo.aco.materiais import aco as buscar_aco
    from estructo.aco.secoes import secao
    from estructo.criterios import POR_CHAVE
    p, L = secao(b.perfil), b.comprimento
    aco = buscar_aco(POR_CHAVE["metalicas_perfil_w"].padrao)
    proprio, peso = pisos.peso_do_piso(v), p.area * PESO_ESPECIFICO
    calculo = C["gama_peso_proprio"] * proprio + C["gama_permanente"] * v["permanente"] + C["gama_variavel"] * v["variavel"]
    servico = proprio + v["permanente"] + v["variavel"]
    reacao = lambda q, x: (q * x.faixa) * x.comprimento / 2
    qd, qs = calculo * b.faixa + C["gama_peso_proprio"] * peso, servico * b.faixa + peso
    xs = [L * k / 40 for k in range(41)]
    M, w, V0, V1, ei = [qd * x * (L - x) / 2 for x in xs], [qs * x * (L ** 3 - 2 * L * x ** 2 + x ** 3) / 24 for x in xs], qd * L / 2, qd * L / 2, E * 1000 * p.ix
    for a, travessa in b.cargas:
        P, Ps = reacao(calculo, travessa), reacao(servico, travessa)
        c = L - a
        V0, V1 = V0 + P * c / L, V1 + P * a / L
        for k, x in enumerate(xs):
            y, z = (x, c) if x <= a else (L - x, a)                  # da ponta do lado de x, e a distância da carga à outra ponta
            M[k] += P * z * y / L
            w[k] += Ps * z * y * (L ** 2 - z ** 2 - y ** 2) / 6 / L
    try:
        return [max(M) / ba.flexao_x(p, aco, L).rd, max(V0, V1) / ba.cortante_y(p, aco).rd, max(w) / ei / (L / C["flecha_viga"])]
    except ba.NaoPrevisto:
        return [math.inf]


# --- na macro ----------------------------------------------------------------------------------------------------------------------
def criar(s, v: dict, f, saida, edificio, c) -> str:
    """As barras com as ligações das pontas, em `saida` e em `f`; devolve a conta para o painel."""
    if not s.requadro:
        return ""
    from estructo.geometria import ligacoes_metalicas as gl
    from estructo.modelo import ligacoes_modelo as lm
    from estructo.modelo.perfis_metalicos import perfil
    for b in s.requadro:
        eixo = -perfil(b.perfil).h / 2000                            # a face de cima fica na das vigas
        saida.por(b.chave, s.ponto(*b.a, eixo), s.ponto(*b.b, eixo), b.perfil, bm.REQUADRO, (True, True), mp.Z)
    minhas, meus = set(c.barras.values()), set(c.criadas.values())
    obra = copy.copy(edificio)
    obra.barras_metalicas = [b for b in edificio.barras_metalicas if b.id not in minhas]
    for b in s.requadro:
        x = copy.copy(saida[b.chave])
        x.id = x.nome = b.chave
        obra.barras_metalicas.append(x)
    for campo in lm.ps.CAMPOS:
        setattr(obra, campo, [o for o in getattr(edificio, campo) if o.id not in meus])
    pede = {"espessura": v["t_requadro"], "diametro": v["parafuso_requadro"], "aco": v["aco"]}
    parafusos, concreto = 0, False
    # os perfis das ligações são lidos uma vez só: aqui as barras estão com os nomes daqui, que a leitura de quem chamou não tem
    ids = {i for b in s.requadro for i in (b.chave, *(x.chave if isinstance(x, BarraDoRequadro) else x.id for x in b.apoios))}
    with gl.muitas(obra, 0, de_novo=True), gl.lidas(obra, ids=ids):
        for b in s.requadro:
            feitos = set()
            for ponta, apoio in enumerate(b.apoios):
                dela = isinstance(apoio, BarraDoRequadro)
                ident = apoio.chave if dela else apoio.id
                if not dela and not apoio.perfil:
                    _na_de_concreto(s, v, f, b, ponta, apoio)
                    concreto = True
                    continue
                if ident in feitos:                                      # a viga dobrada em U recebe as duas pontas de uma vez
                    continue
                feitos.add(ident)
                if not dela:
                    f.de_fora.add(ident)
                try:
                    feito = gl.gerar(obra, lm.LigacaoMetalica(tipo=lm.SIMPLES, pecas=[b.chave, ident], parametros=pede))
                except lm.LigacaoInvalida as erro:
                    s.avisos.append(f"a ligação da barra {b.chave} do requadro não foi criada: {erro}.")
                    continue
                parafusos += _juntar(f, feito, b.chave, [saida[b.chave].inicio, saida[b.chave].fim])
                s.avisos += [f"requadro {b.chave}: {t}" for t in feito.avisos]
    if concreto:
        s.avisos.append("a placa chumbada do requadro na viga de concreto não é verificada.")
    return f"Requadro com {len(s.requadro)} barras {s.requadro[0].perfil}" + (f" e {parafusos} parafusos. " if parafusos else ". ")


def _juntar(f, feito, chave: str, pontas) -> int:
    """O que a ligação criou, com as chaves da barra e da ponta: «A1L1i» no começo e «A1L1f» no fim."""
    nomes = {}
    for k, x in feito.chapas.items():                                # «CH» e «CH-2»: a numeração é a do encontro
        nomes[k.removeprefix("CH")] = chave + ("i" if math.dist(x.origem, pontas[0]) < math.dist(x.origem, pontas[1]) else "f")
    parafusos = 0
    for origem, destino in ((feito.chapas, f.chapas), (feito.parafusos, f.parafusos), (feito.soldas, f.soldas)):
        for k, o in origem.items():
            tipo = k.partition("-")[0]
            destino[f"{nomes[k.removeprefix(tipo)]}{tipo}"] = o
            if origem is feito.parafusos:
                parafusos += len(o.lugares)
            elif origem is feito.soldas:
                o.secundarias = [f"{nomes[i.removeprefix('CH')]}CH" for i in o.secundarias]
    f.cortes += feito.cortes
    f.recortes += feito.recortes
    return parafusos


def _na_de_concreto(s, v: dict, f, b: BarraDoRequadro, ponta: int, apoio) -> None:
    """A placa de topo soldada na barra e chumbada na face da viga."""
    from estructo.modelo import pecas_soldadas as ps
    from estructo.modelo.macros_escada import ALEM, _chumbar
    from estructo.modelo.perfis_metalicos import perfil
    p, t = perfil(b.perfil), v["t_requadro"]
    a, z = (np.array(x) for x in ((b.a, b.b) if ponta == 0 else (b.b, b.a)))
    dentro = (z - a) / np.linalg.norm(z - a)                         # do apoio para o meio da barra, em (s, t)
    rumo = dentro[0] * s.d + dentro[1] * s.w
    face = a + apoio.meia * dentro
    corte = face + t / 1000 * dentro
    f.cortar(b.chave, s.ponto(*corte, -p.h / 2000), s.ponto(*corte, -p.h / 2000) - (apoio.meia + ALEM) * rumo, -rumo)
    larg, nome = p.b + 2 * AO_LADO_DA_MESA, f"{b.chave}{'if'[ponta]}"
    lado = np.cross(mp.Z, rumo)
    f.chapa(f"{nome}CH", s.ponto(*(face + t / 2000 * dentro), -p.h / 1000), lado, mp.Z,
            [(-larg / 2, 0.0), (larg / 2, 0.0), (larg / 2, p.h), (-larg / 2, p.h)], t, v["aco"])
    f.soldar(f"{nome}S", b.chave, [f"{nome}CH"], {"perna": 0.0, "lados": ps.CONTORNO})
    fora = s.ponto(*corte)
    _chumbar(f, f"{nome}CB", [fora + j * (larg / 2 - LONGE_DA_BORDA) / 1000 * lado - k / 1000 * mp.Z for k in (45.0, p.h - 45.0) for j in (-1, 1)],
             -rumo, {"chumbador": v["parafuso_requadro"]})
