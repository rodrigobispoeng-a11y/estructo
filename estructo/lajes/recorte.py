"""Laje treliçada de contorno não retangular (TR.2, 08/12/2026, D-1392). Sem Qt; m na planta.

Nas obras reais importadas do TQS, 17 treliçadas tinham degraus no contorno (0,5 a 1 m: LEILA L202, REGIANE L109,
OBRA-3 L304/L309...) ou um lado levemente fora do esquadro (OBRA-3 L111 1,6 cm, REGIANE L115 2,2 cm), e o painel
retangular as recusava. O TQS detalha todas: cada vigota tem o comprimento da laje na linha dela (LEILA, TREFER.LST:
VT202 com 6 comprimentos) e o negativo fica sobre cada viga onde as vigotas apoiam.

Como fica aqui (D-1392, hipótese):
- o contorno é ortogonal depois de juntar as coordenadas a até `TOL_ORTO` (o lado fora do esquadro em até 3 cm vira o
  alinhado pela média); lado inclinado de verdade (chanfro, LEILA L205) continua recusado;
- a laje se divide em retângulos ao longo das vigotas (`retangulos`): em cada um a vigota vai de uma viga à outra;
  os dois lados onde ela apoia precisam de viga, os laterais podem ser borda;
- cada vigota pega o vão livre e os apoios do retângulo em que está (`trechos_do_contorno`, no formato dos trechos
  do shaft, S.5);
- o negativo sai por trecho de apoio (`segmentos_de_apoio`): a mesma viga na mesma linha, de um retângulo ao
  vizinho, com o momento na face das barras da grelha desse trecho (D-1390) e o comprimento pelo lx da laje inteira;
- a treliçada recortada não faz continuidade: ela e a vizinha ficam com negativo de borda (como maciça ao lado de
  treliçada, D-448), cada um com o momento da grelha na face da viga.
"""
from __future__ import annotations

import math

from estructo.lajes import painel as pn
from estructo.lajes import trelicada as tl

TOL_ORTO = 0.03          # m: desvio que ainda conta como lado alinhado aos eixos (D-1392)
TOL_VIGA = 0.03          # m: distância do eixo da viga ao lado da laje que ainda conta como apoio
LARGURA_MIN = 0.02       # m: retângulo mais estreito que isso é ruído do contorno e sai


def contorno_ortogonal(contorno, tol: float = TOL_ORTO) -> list | None:
    """O contorno com as coordenadas a até `tol` juntadas (a média do grupo) e sem vértices colineares; None quando
    algum lado continua inclinado."""
    pts = [tuple(map(float, p)) for p in contorno]
    xs, ys = pn._valores((p[0] for p in pts), tol), pn._valores((p[1] for p in pts), tol)

    def perto(v, vs):
        return min(vs, key=lambda w: abs(w - v))

    q = []
    for p in pts:
        s = (perto(p[0], xs), perto(p[1], ys))
        if not q or s != q[-1]:
            q.append(s)
    while len(q) > 1 and q[0] == q[-1]:
        q.pop()
    q = pn._sem_colineares(q, 1e-9)
    if len(q) < 4:
        return None
    for a, b in zip(q, q[1:] + q[:1]):
        if abs(a[0] - b[0]) > 1e-9 and abs(a[1] - b[1]) > 1e-9:
            return None
    return q


def _eixos(direcao: str) -> tuple[int, int]:
    """(índice da coordenada ao longo das vigotas, índice da transversal)."""
    return (0, 1) if direcao == "x" else (1, 0)


def retangulos(pts, direcao: str) -> list:
    """Os retângulos (u0, u1, t0, t1) da laje ortogonal `pts` ao longo das vigotas (`direcao`): u ao longo delas, t
    transversal. Faixas transversais vizinhas com o mesmo vão (u0, u1) viram um retângulo só."""
    ku, kt = _eixos(direcao)
    ts = sorted({p[kt] for p in pts})
    lados = [(a, b) for a, b in zip(pts, pts[1:] + pts[:1]) if abs(a[ku] - b[ku]) < 1e-9]   # lados com u constante
    abertos: dict = {}
    saida = []
    for ta, tb in zip(ts, ts[1:]):
        tm = (ta + tb) / 2
        us = sorted(a[ku] for a, b in lados if min(a[kt], b[kt]) < tm < max(a[kt], b[kt]))
        vaos = list(zip(us[::2], us[1::2]))
        novos = {}
        for vao in vaos:
            if vao in abertos:
                novos[vao] = (abertos.pop(vao)[0], tb)
            else:
                novos[vao] = (ta, tb)
        saida += [(u0, u1, t0, t1) for (u0, u1), (t0, t1) in abertos.items()]
        abertos = novos
    saida += [(u0, u1, t0, t1) for (u0, u1), (t0, t1) in abertos.items()]
    return sorted((r for r in saida if r[3] - r[2] >= LARGURA_MIN), key=lambda r: (r[2], r[0]))


def vigas_do_segmento(pavimento, a, b, tol: float = TOL_VIGA) -> list:
    """[(comprimento coberto, viga)] das vigas do `pavimento` com o eixo sobre o segmento ab (a até `tol` dele), da
    que mais cobre para a que menos cobre."""
    L = math.dist(a, b)
    if L < 1e-9:
        return []
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    saida = []
    for v in pavimento.vigas:
        cobre = 0.0
        for p, q in zip(v.pontos, v.pontos[1:]):
            p, q = tuple(map(float, p[:2])), tuple(map(float, q[:2]))
            if any(abs((r[0] - a[0]) * uy - (r[1] - a[1]) * ux) > tol for r in (p, q)):
                continue
            t = sorted(((r[0] - a[0]) * ux + (r[1] - a[1]) * uy) for r in (p, q))
            cobre += max(0.0, min(L, t[1]) - max(0.0, t[0]))
        if cobre > 1e-6:
            saida.append((cobre, v))
    return sorted(saida, key=lambda cv: (-cv[0], cv[1].nome))


def viga_do_segmento(pavimento, a, b, tol: float = TOL_VIGA):
    """(comprimento coberto, viga) da viga que mais cobre o segmento ab; (0, None) sem nenhuma."""
    vs = vigas_do_segmento(pavimento, a, b, tol)
    return vs[0] if vs else (0.0, None)


def _apoio(pavimento, lado, a, b, cobrimento_viga, exige: bool, nome: str) -> pn.Apoio:
    vs = vigas_do_segmento(pavimento, a, b)
    if vs and sum(c for c, _v in vs) >= math.dist(a, b) - 0.01:
        # duas vigas em seguida no mesmo lado (LEILA L303: V315 b = 14 e V316 b = 19, eixos a 2,5 cm): a de nome é a
        # que mais cobre, a largura é a menor (o vão livre maior, D-1392)
        v = vs[0][1]
        b_min = min(float(w.b) for _c, w in vs)
        return pn.Apoio(lado, v.id, v.nome, b_min, float(cobrimento_viga(v)), "", "", pn._acao_local(v))
    if exige:
        raise pn.ErroPainel(f"{nome}: a vigota que apoia no lado de ({a[0]:.2f}; {a[1]:.2f}) a ({b[0]:.2f}; "
                            f"{b[1]:.2f}) não tem viga embaixo (TR.2)")
    return pn.Apoio(lado, "", "", 0.0, 0.0)


def _segmentos(x0, y0, x1, y1) -> dict:
    return {"y0": ((x0, y0), (x1, y0)), "y1": ((x0, y1), (x1, y1)), "x0": ((x0, y0), (x0, y1)),
            "x1": ((x1, y0), (x1, y1))}


def _caixa(r, direcao):
    u0, u1, t0, t1 = r
    return (u0, t0, u1, t1) if direcao == "x" else (t0, u0, t1, u1)


def painel_do_retangulo(pavimento, laje, r, direcao: str, cobrimento_viga, lambda_lim: float,
                        lx_fixo: float = 0.0, exige: tuple = ()) -> pn.Painel:
    """O painel do retângulo `r` (u0, u1, t0, t1): os `exige` (lados onde as vigotas apoiam) precisam de viga
    cobrindo o lado inteiro; os outros ficam com a viga quando ela cobre, senão borda (b = 0)."""
    x0, y0, x1, y1 = _caixa(r, direcao)
    apoios = {lado: _apoio(pavimento, lado, a, b, cobrimento_viga, lado in exige, laje.nome)
              for lado, (a, b) in _segmentos(x0, y0, x1, y1).items()}
    return pn.Painel(laje.id, laje.nome, x0, y0, x1, y1, float(laje.espessura), apoios, lambda_lim, (), lx_fixo)


def painel_da_caixa(pavimento, laje, pts, cobrimento_viga, lambda_lim: float) -> pn.Painel:
    """O painel do retângulo que envolve a laje: em cada lado a viga que cobre os lados do contorno sobre ele (borda
    quando nenhuma cobre); sem vizinha (D-1392: a recortada não faz continuidade)."""
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    apoios = {}
    for lado, (a, b) in _segmentos(x0, y0, x1, y1).items():
        k = 1 if lado[0] == "y" else 0
        sobre = [(p, q) for p, q in zip(pts, pts[1:] + pts[:1])
                 if abs(p[k] - a[k]) < 1e-9 and abs(q[k] - a[k]) < 1e-9]
        melhor = (0.0, None)
        for p, q in sobre:
            c, v = viga_do_segmento(pavimento, p, q)
            if v is not None and c > melhor[0]:
                melhor = (c, v)
        v = melhor[1]
        apoios[lado] = (pn.Apoio(lado, v.id, v.nome, float(v.b), float(cobrimento_viga(v)), "", "", pn._acao_local(v))
                        if v is not None else pn.Apoio(lado, "", "", 0.0, 0.0))
    return pn.Painel(laje.id, laje.nome, x0, y0, x1, y1, float(laje.espessura), apoios, lambda_lim)


def retangulo_da_vigota(subs, direcao: str, c: float):
    """O painel do retângulo em que a vigota da coordenada transversal `c` está (o primeiro, na divisa); None fora."""
    for p in subs:
        t0, t1 = (p.y0, p.y1) if direcao == "x" else (p.x0, p.x1)
        if t0 - 1e-6 <= c <= t1 + 1e-6:
            return p
    return None


def trechos_do_contorno(subs, direcao: str, coords, apoio: float = 0.0, intereixo: float = 0.0) -> dict:
    """{c arredondada: [(início, fim, apoio_e, apoio_d)]} de cada vigota pelo retângulo em que ela está: vão livre de
    face a face das vigas dele e o apoio (cm, `trelicada.apoio_na_viga`) em cada uma. Vigota fora da laje (entre retângulos ou fora) não entra."""
    la, lb = ("x0", "x1") if direcao == "x" else ("y0", "y1")
    saida = {}
    for c in coords:
        p = retangulo_da_vigota(subs, direcao, c)
        if p is not None:
            f0, f1 = p.faces(direcao)
            # D-1393: a vigota sozinha na faixa mais estreita que o intereixo (o degrau do contorno) o TQS mede de eixo a
            # eixo das vigas (OBRA-3 L304, faixa de 32,5 cm: VT304A de 178 cm = 7 + 164 + 7)
            t0, t1 = (p.y0, p.y1) if direcao == "x" else (p.x0, p.x1)
            ap = 0.0 if intereixo > 0 and t1 - t0 < intereixo - 1e-6 else apoio
            saida[round(c, 4)] = [(round(f0, 4), round(f1, 4), tl.apoio_na_viga(p.apoios[la].b, ap),
                                   tl.apoio_na_viga(p.apoios[lb].b, ap))]
    return saida


def cruzar_trechos(do_contorno: dict, do_shaft: dict) -> dict:
    """Os trechos do contorno cortados pelos do shaft (S.5): em cada vigota, o pedaço comum; a ponta fica com o apoio
    de quem a limita."""
    saida = {}
    for c, base in do_contorno.items():
        cortes = do_shaft.get(c)
        if not cortes:
            saida[c] = base
            continue
        lista = []
        for u0, u1, e, d in base:
            for s0, s1, se, sd in cortes:
                a, ea = (u0, e) if u0 >= s0 else (s0, se)
                b, db = (u1, d) if u1 <= s1 else (s1, sd)
                if b - a >= 0.05:
                    lista.append((round(a, 4), round(b, 4), ea, db))
        saida[c] = lista
    return saida


def segmentos_de_apoio(pavimento, laje, subs, direcao: str, cobrimento_viga, lambda_lim: float,
                       lx: float) -> list:
    """[(painel, lado)] de cada trecho de apoio das vigotas: os lados de apoio dos retângulos na mesma linha, sobre a
    mesma viga e encostados viram um trecho. O painel do trecho vai da linha do apoio até a ponta mais distante dos
    retângulos dele (o momento na face só lê as linhas da grelha do trecho) e tem o lx da laje inteira."""
    ku, kt = _eixos(direcao)
    la, lb = ("x0", "x1") if direcao == "x" else ("y0", "y1")
    grupos: list = []                 # [lado, linha, viga_id, t0, t1, ponta]
    itens = []
    for p in subs:
        u0, u1 = (p.x0, p.x1) if direcao == "x" else (p.y0, p.y1)
        t0, t1 = (p.y0, p.y1) if direcao == "x" else (p.x0, p.x1)
        itens += [(la, u0, p.apoios[la].viga_id, t0, t1, u1), (lb, u1, p.apoios[lb].viga_id, t0, t1, u0)]
    for lado, u, vid, t0, t1, ponta in sorted(itens, key=lambda i: (i[0], round(i[1], 6), i[2], i[3])):
        g = grupos[-1] if grupos else None
        if g and g[0] == lado and abs(g[1] - u) < 1e-6 and g[2] == vid and t0 <= g[4] + 1e-6:
            g[4] = max(g[4], t1)
            g[5] = max(g[5], ponta) if lado == la else min(g[5], ponta)
        else:
            grupos.append([lado, u, vid, t0, t1, ponta])
    saida = []
    for lado, u, _vid, t0, t1, ponta in grupos:
        r = (u, ponta, t0, t1) if lado == la else (ponta, u, t0, t1)
        saida.append((painel_do_retangulo(pavimento, laje, r, direcao, cobrimento_viga, lambda_lim, lx,
                                          exige=(lado,)), lado))
    return saida
