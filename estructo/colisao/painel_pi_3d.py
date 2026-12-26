"""PRE.13m (D-3705): a armadura do painel π em «Ferros em 3D», no IFC, no Viewer e no Tekla. Sem Qt.

Eixos (m) do painel: origem no canto de baixo da ponta inicial, x ao longo dele, y na largura e z do fundo das nervuras para cima. Cada
nervura é montada como a viga pré-moldada (`viga_pre_3d`), com as barras da prancha. As telas da mesa e da capa vão de borda a borda do
painel, recortadas com ele. O fio que cairia num estribo ou numa barra da nervura anda para o lado.

PRE.23d (D-3883): as quatro alças ficam no eixo das nervuras, com o laço ao longo do painel, e andam o preciso para não cair num estribo. As
pernas dos conectores saem das bordas a 45°, logo acima da tela da mesa. As cantoneiras são só de vista. Os lugares são os da prancha."""
from __future__ import annotations

import math
from dataclasses import replace

from shapely.geometry import LineString, Polygon, box

from estructo.colisao import barra3d as b3
from estructo.colisao import hospedeiro as hp
from estructo.colisao import viga_pre_3d as vp3
from estructo.concreto import alca_icamento as ai
from estructo.lajes import junta_pi as jp
from estructo.lajes.nervurada import TELAS_Q
from estructo.lajes.painel_pi import ALCA_ATE_A_PONTA

PASSO = 0.0005                          # m, entre os níveis tentados para a tela
ANDA = 0.03                             # m, o mais que um fio anda de lado
SOBE = 0.004                            # m, o mais que a tela sai do nível do desenho
ENCOSTO = 1e-9                          # m, para o arredondamento não separar o que só se toca
FIO_MINIMO = 0.10                       # m: pedaço menor, num recorte, não se põe
MESA, CAPA = "TELA-MESA", "TELA-CAPA"
ALCA, CONECTOR = "ALÇA", "CONECTOR"
CANTONEIRA = "cantoneira"               # o `uso` da quina da cantoneira, que vai ao IFC e ao Viewer no lugar dela (PRE.23f)
FOLGA_DA_ALCA = 0.002                   # m, às barras que correm ao lado dela
NA_VISTA = 0.0005                       # m
ALCA_ANDA, FOLGA_DO_GANCHO = 0.04, 0.008      # m: o mais que a alça anda e o que o gancho do estribo toma ao lado dele


def dados(prancha, nervuras: int, peca, secao, fora: float) -> dict:
    """Da prancha da nervura já desenhada e da `PecaPi`, em tipos simples. `fora`: m, da ponta da tela à borda do painel."""
    da_nervura, a = vp3.dados(prancha), peca.armado
    for q in da_nervura["quantidades"]:                                 # a prancha conta as duas
        q[1] //= nervuras
    planta = peca.posicao.planta
    telas = [{"nome": MESA, "tela": a.mesa.tela, "z": round(secao.altura - secao.mesa / 2, 6)}]
    if a.mesa.tela_capa:
        phi = TELAS_Q[a.mesa.tela_capa][0] / 1000.0
        telas.append({"nome": CAPA, "tela": a.mesa.tela_capa, "z": round(secao.altura + a.dados.capa - a.dados.cobrimento_capa - phi, 6)})
    x, c = a.alca, a.conector
    alca = {"lugar": a.dados.distancia_da_alca, "phi": x.phi, "desce": x.desce, "perna": x.perna} if x is not None else None
    postos = peca.conectores
    return {"alca": alca, "conector": {"lugares": [list(q) for q in postos.lugares], "perna": c.ancoragem} if postos is not None and postos.lugares else None,
            "nome": peca.nome, "nervura": da_nervura, "eixos": list(secao.nervuras), "comprimento": round(peca.posicao.comprimento, 6),
            "altura": secao.altura, "mesa": secao.mesa, "capa": a.dados.capa, "b_baixo": secao.b_baixo, "b_cima": secao.b_cima,
            "cobrimento": a.dados.cobrimento, "cobrimento_capa": a.dados.cobrimento_capa, "fora": fora, "telas": telas,
            "planta": [list(q) for q in planta.exterior.coords[:-1]], "furos": [[list(q) for q in f.coords[:-1]] for f in planta.interiors]}


def planta(d: dict) -> Polygon:
    return Polygon(d["planta"], d["furos"])


def colocar(d: dict) -> tuple[list, list, set]:
    """(barras, concreto, contatos esperados)."""
    barras, contatos = [], set()
    da_nervura, _concreto, encostos = vp3.colocar({**d["nervura"], "nome": d["nome"]})
    for k, eixo in enumerate(d["eixos"], 1):
        dy = eixo - d["nervura"]["eixo"]
        barras += [replace(b, id=f"{b.id}.{k}", pontos=tuple((x, y + dy, z) for x, y, z in b.pontos)) for b in da_nervura]
        contatos |= {frozenset(f"{i}.{k}" for i in par) for par in encostos}
    barras += _alcas(d, barras)
    for t in d["telas"]:
        fios, encostam = _tela(d, t, barras)
        barras += fios
        contatos |= encostam
    pernas = _conectores(d, barras)
    contatos |= {frozenset((p.id, b.id)) for p in pernas for b in barras if b.id.startswith(MESA)}     # amarradas na tela
    barras += pernas
    return barras, concreto(d), contatos


# --- o concreto -------------------------------------------------------------------------------------------------------------
def concreto(d: dict) -> list[hp.Prisma]:
    """As nervuras, a mesa e a capa em prismas convexos."""
    t, i, s = d["altura"] - d["mesa"], d["b_baixo"] / 2, d["b_cima"] / 2
    saida = [_ao_longo(f"{d['nome']}:nervura{k}", ((e - i, 0.0), (e + i, 0.0), (e + s, t), (e - s, t)), 0.0, d["comprimento"], d["cobrimento"])
             for k, e in enumerate(d["eixos"], 1)]
    faixas = [("mesa", t, d["altura"], d["cobrimento"])]
    if d["capa"] > 0.0:
        faixas.append(("capa", d["altura"], d["altura"] + d["capa"], d["cobrimento_capa"]))
    pedacos = _retangulos(planta(d))
    for nome, z0, z1, cob in faixas:
        saida += [_ao_longo(f"{d['nome']}:{nome}{k}", ((y0, z0), (y1, z0), (y1, z1), (y0, z1)), x0, x1, cob)
                  for k, (x0, y0, x1, y1) in enumerate(pedacos, 1)]
        if not pedacos:                                                 # ponta enviesada: o contorno inteiro, em pé
            saida.append(hp.Prisma(f"{d['nome']}:{nome}", tuple(map(tuple, d["planta"])), z1 - z0, origem=(0.0, 0.0, z0), cobrimento=cob, papel="laje"))
    return saida


def _ao_longo(ident: str, contorno, x0: float, x1: float, cobrimento: float) -> hp.Prisma:
    return hp.Prisma(ident, tuple(contorno), x1 - x0, origem=(x0, 0.0, 0.0), eixo_u=(0.0, 1.0, 0.0), eixo_v=(0.0, 0.0, 1.0),
                     cobrimento=cobrimento, papel="laje")


def _retangulos(p: Polygon) -> list[tuple]:
    """A planta de lados paralelos aos eixos em retângulos [(x0, y0, x1, y1)]; vazia quando há lado enviesado."""
    aneis = [p.exterior, *p.interiors]
    if any(min(abs(a[0] - b[0]), abs(a[1] - b[1])) > 1e-6 for r in aneis for a, b in zip(r.coords, r.coords[1:])):
        return []
    xs, ys = (sorted({round(q[k], 6) for r in aneis for q in r.coords}) for k in (0, 1))
    saida: list[list] = []
    for y0, y1 in zip(ys, ys[1:]):
        for x0, x1 in zip(xs, xs[1:]):
            if p.intersection(box(x0, y0, x1, y1)).area < 0.5 * (x1 - x0) * (y1 - y0):
                continue
            if saida and saida[-1][1] == y0 and saida[-1][2] == x0:
                saida[-1][2] = x1
            else:
                saida.append([x0, y0, x1, y1])
    return [tuple(r) for r in saida]


def dentro_da_nervura(d: dict):
    """A função (estribo) → as pontas dos ganchos ficam com o cobrimento das faces da nervura?"""
    alto = d["altura"] - d["mesa"]

    def serve(b: b3.Barra3D) -> bool:
        r = d["cobrimento"] + b.bitola / 2000.0 - 1e-6
        return all(min(abs(y - e) for e in d["eixos"]) <= (d["b_baixo"] + (d["b_cima"] - d["b_baixo"]) * z / alto) / 2 - r
                   for _x, y, z in (b.pontos[0], b.pontos[-1]) if z < alto)
    return serve


# --- a alça e o conector das mesas ------------------------------------------------------------------------------------------
def _alcas(d: dict, barras) -> list[b3.Barra3D]:
    a = d.get("alca")
    if not a:                                                           # sem alça ou desenho de antes da PRE.23d
        return []
    phi, raio = a["phi"] / 1000.0, ai.pino(a["phi"]) / 2000.0
    r, saida = raio + phi / 2, []                                       # no eixo; as duas pernas ficam a 2·r uma da outra
    fundo, alto, ponta = d["altura"] - a["desce"], d["altura"] + ai.FORA, r + a["perna"]
    lado = [(r, alto), (r, fundo), (ponta + r, fundo), (ponta + r, fundo + 2 * r), (ponta - 2 * phi, fundo + 2 * r)]
    for y in d["eixos"]:
        for ponta_do_painel, sentido in ((0.0, 1.0), (d["comprimento"], -1.0)):
            para_fora = max(a["lugar"] - (ponta + r + phi / 2 + ALCA_ATE_A_PONTA), 0.0)
            v = y + _ao_lado_das_barras(phi, ponta_do_painel + sentido * a["lugar"], y, fundo, barras)
            x = ponta_do_painel + sentido * _entre_os_estribos(a["lugar"], r, phi, para_fora, _estribos(barras, y, ponta_do_painel))
            pontos = [(x - u, v, z) for u, z in reversed(lado)] + [(x + u, v, z) for u, z in lado]
            saida.append(b3.Barra3D(f"{ALCA}#{len(saida) + 1}", tuple(pontos), bitola=a["phi"], aco=b3.ACO_LISO, pino=ai.pino(a["phi"]),
                                    envolvente=a["phi"], elemento=d["nome"], sai_por_cima=True))
    return saida


def _ao_lado_das_barras(phi: float, x: float, y: float, fundo: float, barras) -> float:
    """m que a alça sai do eixo da nervura para não atravessar uma barra que corra nele: o menor, dentro dos estribos."""
    ocupado = [(q, b.diametro() / 2000.0) for b in barras for q in
               ((min(p[1] for p in b.pontos), max(p[1] for p in b.pontos)) if b.papel == "estribo" else {p[1] for p in b.pontos})
               if b.papel == "estribo" or (max(p[2] for p in b.pontos[1:-1] or b.pontos) + b.bitola / 1000.0 > fundo and min(p[0] for p in b.pontos) < x < max(p[0] for p in b.pontos))]
    tentativas = sorted((k * 0.001 for k in range(-round(ALCA_ANDA * 1000), round(ALCA_ANDA * 1000) + 1)), key=lambda v: (abs(v), -v))
    return next((v for v in tentativas if all(abs(y + v - q) >= phi / 2 + r + FOLGA_DA_ALCA for q, r in ocupado)), 0.0)


def _estribos(barras, y: float, ponta: float) -> set[tuple[float, float]]:
    """(m até a ponta do painel, raio) dos estribos da nervura de eixo `y`."""
    return {(round(abs(b.pontos[0][0] - ponta), 6), b.bitola / 2000.0) for b in barras
            if b.papel == "estribo" and min(p[1] for p in b.pontos) < y < max(p[1] for p in b.pontos)}


def _entre_os_estribos(x: float, r: float, phi: float, para_fora: float, estribos) -> float:
    """O lugar mais perto de `x` (m da ponta) em que as duas pernas em pé passam ao lado dos estribos; `para_fora`: o que o gancho deixa ir
    para a ponta."""
    def falta(q: float) -> float:
        return max((phi / 2 + re + FOLGA_DO_GANCHO - abs(q + lado * r - xe) for xe, re in estribos for lado in (-1.0, 1.0)), default=0.0)
    passos = range(-int(min(para_fora, ALCA_ANDA) * 1000 + 1e-6), round(ALCA_ANDA * 1000) + 1)
    tentativas = sorted((k * 0.001 for k in passos), key=lambda dx: (abs(dx), -dx))
    return x + next((dx for dx in tentativas if falta(x + dx) <= 0.0), min(tentativas, key=lambda dx: falta(x + dx)))


def _lugares(d: dict) -> list:
    """(x, y da borda, sentido para dentro) dos conectores, os da prancha."""
    return (d.get("conector") or {}).get("lugares", [])


def _conectores(d: dict, barras) -> list[b3.Barra3D]:
    """As duas pernas de cada um, soldadas na aba em pé logo acima da tela da mesa, que desce o preciso na mesa fina (`_tela`)."""
    r, (_c, aba, espessura) = jp.PHI / 2000.0, jp.CANTONEIRA
    topo_da_tela = max((b.pontos[0][2] + b.diametro() / 2000.0 for b in barras if b.id.startswith(MESA)), default=0.0)
    z = min(max(topo_da_tela + b3.diametro_envolvente(jp.PHI) / 2000.0, d["altura"] - (aba + espessura) / 2), d["altura"] - espessura - r)
    pernas = [tuple((*q, z) for q in perna) for borda in _lugares(d) for perna in jp.pernas(*borda, d["conector"]["perna"])]
    return [b3.Barra3D(f"{CONECTOR}#{k}", pontos, bitola=jp.PHI, elemento=d["nome"], cobrimento_aceito=0.0, sem_c2=True) for k, pontos in enumerate(pernas, 1)]


def cantoneiras(d: dict) -> list[hp.Prisma]:
    """As duas abas de cada uma, para a vista: `NA_VISTA` para fora das faces do concreto, que na tela se misturariam com elas."""
    comprimento, aba, e = jp.CANTONEIRA
    alto, saida = d["altura"] + NA_VISTA, []
    for k, (x, y, s) in enumerate(_lugares(d), 1):
        for nome, larga, z in (("deitada", aba, alto - e), ("em-pe", e, alto - aba)):
            y0, y1 = sorted((y - s * NA_VISTA, y + s * larga))
            z1 = alto if nome == "deitada" else alto - e
            saida.append(_ao_longo(f"cantoneira{k}:{nome}", ((y0, z), (y1, z), (y1, z1), (y0, z1)), x - comprimento / 2, x + comprimento / 2, 0.0))
    return saida


def quinas(d: dict) -> list[b3.Barra3D]:
    """PRE.23f: cada cantoneira pela quina de fora, para o IFC e o Viewer, com três pontos: as duas pontas dela, na borda da mesa e na face de
    cima, e o fim da aba deitada na segunda ponta. A ordem das pontas põe a aba em pé para baixo no terceiro eixo."""
    meia, aba, z = jp.CANTONEIRA[0] / 2, jp.CANTONEIRA[1], d["altura"]
    return [b3.Barra3D(f"{CANTONEIRA.upper()}#{k}", ((x + s * meia, y, z), (x - s * meia, y, z), (x - s * meia, y + s * aba, z)), bitola=aba * 1000.0,
                       aco=b3.ACO_LISO, uso=CANTONEIRA, elemento=d["nome"]) for k, (x, y, s) in enumerate(_lugares(d), 1)]


def secao_da_cantoneira() -> list[tuple[float, float]]:
    """(m da quina ao longo da aba deitada, m para baixo), em volta."""
    _c, a, e = jp.CANTONEIRA
    return [(0.0, 0.0), (a, 0.0), (a, e), (e, e), (e, a), (0.0, a)]


# --- as telas ---------------------------------------------------------------------------------------------------------------
class _Obstaculos:
    """As barras das nervuras vistas ao longo de um fio: na projeção em que ele é um ponto, cada uma é uma linha com espessura."""

    def __init__(self, barras, eixo: int, z0: float, z1: float):
        """`eixo`: a coordenada que muda de um fio para o outro (0: fios transversais; 1: longitudinais)."""
        self.linhas = list({((round(c.a[eixo], 6), round(c.a[2], 6)), (round(c.b[eixo], 6), round(c.b[2], 6)), c.raio)
                            for b in barras for c in b3.capsulas(b, envolvente=False)
                            if max(c.a[2], c.b[2]) + 0.02 >= z0 and min(c.a[2], c.b[2]) - 0.02 <= z1})

    def ocupado(self, z: float, folga: float) -> list[tuple[float, float]]:
        """Os trechos em que um fio na altura `z` fica a menos de `folga` da face de uma barra, juntos onde se cobrem."""
        juntos: list[list[float]] = []
        for a, b in sorted(q for x in self.linhas if (q := _corte(*x[:2], x[2] + folga, z)) is not None):
            if juntos and a <= juntos[-1][1]:
                juntos[-1][1] = max(juntos[-1][1], b)
            else:
                juntos.append([a, b])
        return [tuple(q) for q in juntos]


def _corte(a, b, r: float, z: float) -> tuple[float, float] | None:
    """Onde a horizontal na altura `z` corta a linha a–b com `r` de cada lado."""
    xs = [q[0] + lado * math.sqrt(r * r - (z - q[1]) ** 2) for q in (a, b) if abs(z - q[1]) < r for lado in (1.0, -1.0)]
    dx, dz = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dz)
    if abs(dz) > 1e-9:
        for lado in (r, -r):
            t = (z - a[1] - lado * dx / n) / dz
            if 0.0 <= t <= 1.0:
                xs.append(a[0] + t * dx - lado * dz / n)
    return (min(xs), max(xs)) if xs else None


def _tela(d: dict, t: dict, barras) -> tuple[list, set]:
    """Os fios da tela, nas duas direções, e os pares que se tocam."""
    phi_mm, s_cm, _as = TELAS_Q[t["tela"]]
    phi, s, nervuras = phi_mm / 1000.0, s_cm / 100.0, (b3.diametro_envolvente(phi_mm) - phi_mm) / 1000.0        # a folga para as saliências
    dentro = planta(d).buffer(-d["fora"], join_style=2)
    x0, y0, x1, y1 = dentro.bounds
    z, da_capa = t["z"], t["nome"] == CAPA
    transversais, ao_longo = (_Obstaculos(barras, k, z - 0.03, z + 0.03) for k in (0, 1))
    sem_estribos = _Obstaculos([b for b in barras if b.papel != "estribo"], 1, z - 0.03, z + 0.03)
    postos = [_igualmente(x0, x1, s, phi), _igualmente(y0, y1, s, phi)]
    # os transversais, que vencem o vão entre as nervuras, em cima na capa; na mesa, a ordem e o nível com menos encontros
    ordens = (1.0,) if da_capa else (1.0, -1.0)
    niveis = [0.0] if da_capa else [k * PASSO * lado for k in range(int(SOBE / PASSO) + 1) for lado in ((1.0, -1.0) if k else (1.0,))]
    if t["nome"] == MESA and d.get("conector"):                         # as pernas do conector ainda passam entre ela e a aba deitada
        teto = d["altura"] - jp.CANTONEIRA[2] - (jp.PHI + b3.diametro_envolvente(jp.PHI)) / 2000.0 - nervuras / 2 - phi
        niveis = [dz for dz in niveis if z + dz <= teto + 1e-9] or [-SOBE]
    melhor = None
    for dz in niveis:
        for em_cima in ordens:
            zs = z + dz + em_cima * phi / 2, z + dz - em_cima * phi / 2
            lugares, encostados = [], 0
            for p, o, q, faixa in zip(postos, (transversais, ao_longo), zs, ((x0, x1), (y0, y1))):
                com_folga = _desviados(p, o.ocupado(q, phi / 2 + nervuras), phi / 2, faixa)
                if com_folga[1]:                                        # não cabe com as saliências: vale o que só encosta
                    justo = _desviados(p, o.ocupado(q, phi / 2 - ENCOSTO), phi / 2, faixa)
                    if justo[1] < com_folga[1]:
                        com_folga, encostados = justo, encostados + 1
                lugares.append(com_folga)
            nota = sum(n for _l, n, _a in lugares), encostados, abs(dz), sum(a for _l, _n, a in lugares)
            if melhor is None or nota < melhor[0]:
                melhor = nota, zs, [x[0] for x in lugares]
    nota, (zt, zl), (xs, ys) = melhor
    # o fio longitudinal que só cabe encostado no ramo de cima dos estribos ainda desvia das outras barras
    ocupado, firmes = (o.ocupado(zl, phi / 2 + nervuras) for o in (ao_longo, sem_estribos))
    ys = [_desviados([v], firmes, phi / 2, (y0, y1))[0][0] if any(a + 1e-9 < v < b - 1e-9 for a, b in ocupado) else v for v in ys]
    # no meio da mesa o cobrimento é o que ela dá dos dois lados
    aceito = None if da_capa else min(d["cobrimento"], d["fora"], d["mesa"] / 2 - phi - nota[2]) - 1e-6
    fios: list[b3.Barra3D] = []
    for sigla, lugares, corta in (("T", xs, lambda v: ((v, y0 - 1.0), (v, y1 + 1.0))), ("L", ys, lambda v: ((x0 - 1.0, v), (x1 + 1.0, v)))):
        n, zz = 0, zt if sigla == "T" else zl
        for v in lugares:
            corte = dentro.intersection(LineString(corta(v)))
            for g in getattr(corte, "geoms", [corte]):
                if g.geom_type == "LineString" and g.length >= FIO_MINIMO:
                    n += 1
                    fios.append(b3.Barra3D(f"{t['nome']}-{sigla}#{n}", tuple((x, y, zz) for x, y in (g.coords[0], g.coords[-1])), bitola=phi_mm,
                                           aco="60A", elemento=d["nome"], cobrimento_aceito=aceito, sem_c2=True))
    por_direcao = [[b.id for b in fios if f"-{sigla}#" in b.id] for sigla in "TL"]
    contatos = {frozenset((a, b)) for a in por_direcao[0] for b in por_direcao[1]}      # soldados
    # os fios ao lado das barras de cima da nervura são amarrados nelas
    das_nervuras = [b for b in barras if b.papel == "longitudinal"]
    contatos |= {frozenset((a.id, b.id)) for a in fios for b in das_nervuras}
    return fios, contatos


def _igualmente(a: float, b: float, s: float, phi: float) -> list[float]:
    """Os lugares dos fios de `a` a `b`, a `s` um do outro, com a mesma sobra nas duas pontas."""
    n = int(math.floor((b - a - phi) / s + 1e-9))
    inicio = (a + b - n * s) / 2
    return [inicio + k * s for k in range(n + 1)]


def _desviados(lugares, ocupado, raio: float, faixa) -> tuple[list[float], int, float]:
    """(lugares, quantos fios ficaram sem lugar livre, m andados): cada fio no livre mais perto do dele, dentro da `faixa`."""
    saida, presos, andou = [], 0, 0.0
    for v in lugares:
        livres = [q for q in (v, *(x for trecho in ocupado for x in trecho)) if abs(q - v) <= ANDA and faixa[0] + raio - 1e-9 <= q <= faixa[1] - raio + 1e-9
                  and not any(a + 1e-9 < q < b - 1e-9 for a, b in ocupado)]
        q = min(livres, key=lambda q: abs(q - v), default=v)
        saida.append(q)
        presos += not livres
        andou += abs(q - v)
    return saida, presos, andou
