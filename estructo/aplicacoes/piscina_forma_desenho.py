"""Planta de fôrmas da piscina, cotada e com níveis (pedido do Eng. Rodrigo, 28/11/2026 17h18 Cuiabá: «Gere também as
plantas de fôrmas cotadas», «Com níveis»). Sem Qt.

O que a planta mostra (escala 1:25, como todo o detalhamento da piscina, pedido de 17h11):

- as paredes em planta (a união das projeções, sem linhas internas nos encontros) e o contorno das lajes de fundo;
- o título de cada parede do lado de fora, «PA1.1a 20/145» (espessura/altura, cm), como na planta do fundo;
- as cotas em cadeia embaixo e à direita: as faces das paredes (espessura, vão interno, espessura...) e, mais
  afastada, a cota total;
- os níveis (cota em relação ao +0,00 do edifício, m): o topo de cada fundo («FUNDO +0,60»), o nível d'água de cada
  bacia («N.A. +1,15») e o topo das paredes («TOPO +1,20»), com o triângulo de nível;
- as marcas dos cortes do detalhe (os escolhidos em planta ou os A-A e B-B automáticos), com a letra nas pontas.

Documento «forma_piscina» (tipo próprio, para não se confundir com a planta de fôrmas do pavimento) com `aplicacao["tipo"] == "piscina"` (vai para a pasta Contenções, com o detalhe). Coordenadas
do modelo (m).
"""
from __future__ import annotations

import itertools
import math

import pyclipper

from estructo.aplicacoes import piscina_desenho as pd
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.sapata_desenho import N_COTA, N_SECAO, N_TITULO
from estructo.desenho import documento as dd
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.modelo.piscinas import retangulo_do_trecho
from estructo.piscinas import armacao as ar

ESCALA_PADRAO = 25            # todo o detalhamento da piscina em 1:25 (28/11/2026 17h11)
N_FORMA, N_NIVEL, N_MARCA_CORTE, N_DEGRAU = 230, 231, 232, 233
NIVEIS = ((N_SECAO, "Paredes"), (N_FORMA, "Contorno do fundo"), (N_COTA, "Cotas e títulos"), (N_NIVEL, "Níveis"),
          (N_MARCA_CORTE, "Marcas dos cortes"), (N_DEGRAU, "Parede do degrau (pontilhada)"), (N_TITULO, "Título"))
TRACO_MM, VAO_MM = 1.0, 0.75       # a linha pontilhada da parede do degrau, desenhada em traços (sai igual em todo lugar)
ESCALA_CLIPPER = 10000
COTA_FACES, COTA_TOTAL = 4.5, 7.0   # afastamento das cotas (em t), além dos títulos das paredes
MARCA_LIVRE = (2.2, 3.4)            # marca de corte do lado sem cotas (em t)


def nivel(z: float) -> str:
    """«+1,20», «−0,25», «±0,00» (m, duas casas, vírgula)."""
    v = round(z, 2)
    if abs(v) < 0.005:
        return "±0,00"
    return f"{'+' if v > 0 else '−'}{abs(v):.2f}".replace(".", ",")


def _degrau(ent, p) -> bool:
    """A parede que divide a prainha: o topo dela é o fundo da laje mais alta (fica embaixo da água, D-833)."""
    return any(abs(p.z_topo - lj.z_topo) < 1e-3 for lj in ent.lajes)


def _uniao_paredes(calc, paredes=None) -> list:
    pc = pyclipper.Pyclipper()
    for p in calc.entrada.paredes if paredes is None else paredes:
        r = retangulo_do_trecho(p.p0, p.p1, p.espessura)
        pc.AddPath([(round(x * ESCALA_CLIPPER), round(y * ESCALA_CLIPPER)) for x, y in r], pyclipper.PT_SUBJECT, True)
    uniao = pc.Execute(pyclipper.CT_UNION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    return [[(x / ESCALA_CLIPPER, y / ESCALA_CLIPPER) for x, y in q] for q in uniao]


def _fora_de(linhas: list, poligonos: list, folga: float = 0.002) -> list:
    """Os trechos das linhas (abertas) fora dos polígonos alargados de `folga` (m): a linha que corre sobre a face
    de uma parede, ou dentro dela, some."""
    if not poligonos:
        return linhas
    # os polígonos chegam no sentido certo (externo anti-horário, furo horário): o offset alarga a parede
    co = pyclipper.PyclipperOffset()
    for q in poligonos:
        co.AddPath([(round(x * ESCALA_CLIPPER), round(y * ESCALA_CLIPPER)) for x, y in q], pyclipper.JT_MITER,
                   pyclipper.ET_CLOSEDPOLYGON)
    alargados = co.Execute(folga * ESCALA_CLIPPER)
    pc = pyclipper.Pyclipper()
    for ln in linhas:
        pc.AddPath([(round(x * ESCALA_CLIPPER), round(y * ESCALA_CLIPPER)) for x, y in ln], pyclipper.PT_SUBJECT, False)
    pc.AddPaths(alargados, pyclipper.PT_CLIP, True)
    arvore = pc.Execute2(pyclipper.CT_DIFFERENCE, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
    return [[(x / ESCALA_CLIPPER, y / ESCALA_CLIPPER) for x, y in q] for q in pyclipper.OpenPathsFromPolyTree(arvore)]


def _anti_horario(poligono) -> list:
    pts = [tuple(p) for p in poligono]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    return pts if area > 0 else pts[::-1]


def _sobre(a, b, c, d, tol: float = 1e-4) -> bool:
    """O segmento ab corre sobre cd (mesma reta e trechos que se sobrepõem)."""
    def dist(p):
        dx, dy = d[0] - c[0], d[1] - c[1]
        L = math.hypot(dx, dy)
        return abs((p[0] - c[0]) * dy - (p[1] - c[1]) * dx) / L if L > 1e-12 else math.dist(p, c)
    if dist(a) > tol or dist(b) > tol:
        return False
    dx, dy = d[0] - c[0], d[1] - c[1]
    ta, tb = sorted(((a[0] - c[0]) * dx + (a[1] - c[1]) * dy, (b[0] - c[0]) * dx + (b[1] - c[1]) * dy))
    return min(tb, dx * dx + dy * dy) - max(ta, 0.0) > tol


def _bordas(poligono) -> list:
    pts = list(poligono)
    return [[pts[i], pts[(i + 1) % len(pts)]] for i in range(len(pts))]


def _pontilhada(f: sd._Folha, nivel: int, a, b) -> None:
    """A linha de a a b em traços de TRACO_MM com vãos de VAO_MM no papel (projeção da parede do degrau)."""
    L = math.dist(a, b)
    if L < 1e-9:
        return
    passo, traco = (TRACO_MM + VAO_MM) * f.mm, TRACO_MM * f.mm
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    s = 0.0
    while s < L - 1e-9:
        e = min(s + traco, L)
        f.prim(nivel, "Polilinha", [(a[0] + ux * s, a[1] + uy * s), (a[0] + ux * e, a[1] + uy * e)])
        s += passo


def _nome_lancado(nome: str) -> str:
    """«PA1.1a» → «PA1.1»: as partes de uma parede lançada que acompanha o degrau do fundo (a parede é contínua)."""
    return nome[:-1] if nome and nome[-1].isalpha() and nome[-2:-1].isdigit() else nome


def _marca_nivel(f: sd._Folha, ponto, texto: str) -> None:
    """O triângulo de nível (vértice para baixo, no ponto) e o texto à direita."""
    t = f.t
    x, y = ponto
    f.prim(N_NIVEL, "Polilinha", [(x, y), (x - 0.5 * t, y + 0.8 * t), (x + 0.5 * t, y + 0.8 * t)], fechada=True)
    f.texto(N_NIVEL, texto, (x + 0.8 * t, y + 0.4 * t), alinhar="esquerda")


def _faces(calc, eixo: str) -> list[float]:
    """As coordenadas das faces das paredes transversais ao eixo (x das paredes paralelas a y, para a cadeia em x)."""
    saida = set()
    for p in calc.entrada.paredes:
        (xa, ya), (xb, yb) = p.p0, p.p1
        if eixo == "x" and abs(xa - xb) < 1e-6:
            saida |= {round(xa - p.espessura / 2, 6), round(xa + p.espessura / 2, 6)}
        if eixo == "y" and abs(ya - yb) < 1e-6:
            saida |= {round(ya - p.espessura / 2, 6), round(ya + p.espessura / 2, 6)}
    return sorted(saida)


def documento(calc, escala: int = ESCALA_PADRAO) -> dd.DocumentoDesenho:
    """A planta de fôrmas da piscina calculada (`processamento.CalculoPiscina`)."""
    f = sd._Folha(escala)
    t = f.t
    ent = calc.entrada
    # paredes: a união das que sobem até o topo, contínuas no degrau do fundo (pedido do Eng. Rodrigo, 28/11/2026
    # 17h45: «a parede externa é contínua»); a parede que divide a prainha, pontilhada (17h46), entre as outras; o
    # contorno de cada laje de fundo só onde não corre sobre uma parede
    cheias = [p for p in ent.paredes if not _degrau(ent, p)]
    degraus = [p for p in ent.paredes if _degrau(ent, p)]
    contornos = _uniao_paredes(calc, cheias)
    for c in contornos:
        f.prim(N_SECAO, "Polilinha", c, fechada=True)
    # a borda das lajes do fundo (a da prainha, que corre sobre a face da parede do degrau) é linha cheia (17h50:
    # «essa linha é contínua»); da parede do degrau, só a face que não é borda de laje sai pontilhada
    bordas_lajes = []
    for lj in ent.lajes:
        for ln in _fora_de([[*map(tuple, lj.contorno), tuple(lj.contorno[0])]], contornos):
            f.prim(N_FORMA, "Polilinha", ln)
            bordas_lajes += list(itertools.pairwise(ln))
    for p in degraus:
        for a, b in _fora_de(_bordas(retangulo_do_trecho(p.p0, p.p1, p.espessura)), contornos):
            if not any(_sobre(a, b, c, d) for c, d in bordas_lajes):
                _pontilhada(f, N_DEGRAU, a, b)
    xs = [p[0] for c in contornos for p in c] + [p[0] for lj in ent.lajes for p in lj.contorno]
    ys = [p[1] for c in contornos for p in c] + [p[1] for lj in ent.lajes for p in lj.contorno]
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    # títulos das paredes, do lado de fora (o da parede interna, do degrau, ao lado dela)
    # as partes da mesma parede lançada (PA1.1a, PA1.1b) levam um título só, «PA1.1», com a maior altura (a do trecho
    # mais fundo; o corte mostra o degrau), no meio desse trecho, longe das linhas de chamada das cotas
    juntas: dict[str, list] = {}
    for p in ent.paredes:
        juntas.setdefault(_nome_lancado(p.nome), []).append(p)
    for nome, partes in juntas.items():
        def altura(q):
            lq = ar._laje_da_parede(ent, q)
            return q.z_topo - (lq.z_topo - lq.espessura)
        p = max(partes, key=altura)
        (xa, ya), (xb, yb) = p.p0, p.p1
        alt = altura(p)
        rot = f"{nome} {round(p.espessura * 100):d}/{round(alt * 100):d}"
        mx, my = (xa + xb) / 2, (ya + yb) / 2
        e = p.espessura / 2
        if abs(ya - yb) < 1e-6:                          # horizontal
            fora = my >= cy
            d = (1.4 if _degrau(ent, p) else 0.9) * t
            y = (my + e + d) if fora else (my - e - d)
            f.texto(N_COTA, rot, (mx, y))
        else:
            fora = mx >= cx
            d = (1.4 if _degrau(ent, p) else 0.9) * t       # a pontilhada do degrau não encosta no texto
            x = (mx + e + d) if fora else (mx - e - d)
            f.texto(N_COTA, rot, (x, my), angulo=math.pi / 2)
    # cotas em cadeia: faces das paredes; a total mais afastada (embaixo e à direita)
    fx, fy = _faces(calc, "x"), _faces(calc, "y")
    for a, b in itertools.pairwise(fx):
        if b - a > 1e-3:
            f.cota((a, y0), (b, y0), (0.0, -1.0), COTA_FACES * t, b - a)
    f.cota((x0, y0), (x1, y0), (0.0, -1.0), COTA_TOTAL * t, x1 - x0)
    for a, b in itertools.pairwise(fy):
        if b - a > 1e-3:
            f.cota((x1, a), (x1, b), (1.0, 0.0), COTA_FACES * t, b - a)
    f.cota((x1, y0), (x1, y1), (1.0, 0.0), COTA_TOTAL * t, y1 - y0)
    # níveis: topo de cada fundo e o N.A. da bacia dele, no meio da laje; o topo das paredes
    for lj in ent.lajes:
        a0, b0, a1, b1 = ar._caixa(lj.contorno)
        meio = ((a0 + a1) / 2 - 2.0 * t, (b0 + b1) / 2)
        _marca_nivel(f, meio, f"FUNDO {nivel(lj.z_topo)}")
        zw = ent.nivel_em(((a0 + a1) / 2, (b0 + b1) / 2))
        if zw is not None:
            _marca_nivel(f, (meio[0], meio[1] - 2.2 * t), f"N.A. {nivel(zw)}")
    # o topo da parede do degrau fica sob a laje mais alta (é o FUNDO dela): não entra no «TOPO DAS PAREDES»
    fundos = {round(lj.z_topo, 3) for lj in ent.lajes}
    topos = sorted({round(p.z_topo, 3) for p in ent.paredes} - fundos) or sorted({round(p.z_topo, 3) for p in ent.paredes})
    canto = (x0 + 0.5 * t, y1 + (MARCA_LIVRE[1] + 1.8) * t)
    _marca_nivel(f, canto, "TOPO DAS PAREDES " + " / ".join(nivel(z) for z in topos))
    # marcas dos cortes do detalhe, nas pontas, fora da piscina: à esquerda e em cima além dos títulos das paredes;
    # embaixo e à direita além das cotas; a letra ao lado do traço, para não cair sobre um título ou um número
    ea, eb = MARCA_LIVRE                       # afastamentos (em t) do lado livre
    da, db = COTA_TOTAL + 1.5, COTA_TOTAL + 2.7   # do lado das cotas
    lista = list(getattr(calc, "cortes", None) or []) or [("A", "x", None), ("B", "y", None)]
    for nome_c, eixo_c, plano in lista:
        plano = pd._plano(calc, eixo_c) if plano is None else plano
        if eixo_c == "x":
            pontas = (((x0 - eb * t, plano), (x0 - ea * t, plano)), ((x1 + da * t, plano), (x1 + db * t, plano)))
            letras = ((x0 - (ea + eb) / 2 * t, plano + 0.9 * t), (x1 + (da + db) / 2 * t, plano + 0.9 * t))
        else:
            pontas = (((plano, y0 - db * t), (plano, y0 - da * t)), ((plano, y1 + ea * t), (plano, y1 + eb * t)))
            letras = ((plano + 0.9 * t, y0 - (da + db) / 2 * t), (plano + 0.9 * t, y1 + (ea + eb) / 2 * t))
        for a, b in pontas:
            f.prim(N_MARCA_CORTE, "Polilinha", [a, b])
        for p in letras:
            f.texto(N_MARCA_CORTE, nome_c, p, altura_mm=3.0)
    # título e escala em cima, à esquerda
    c = f.caixa()
    f.texto(N_COTA, f"(ESCALA 1:{escala})", (c[0], c[3] + 1.5 * t), alinhar="esquerda")
    f.texto(N_TITULO, f"PISCINA {calc.nome} - FÔRMA", (c[0], c[3] + 3.3 * t), altura_mm=TITULO_DETALHE_MM,
            alinhar="esquerda")
    doc = dd.DocumentoDesenho(tipo="forma_piscina", nome=f"{calc.nome} - Fôrma", escala=escala,
                              niveis=[dd.NivelDesenho(n, nome) for n, nome in NIVEIS], objetos=list(f.objetos))
    doc.pasta = "contencoes"
    doc.aplicacao = {"tipo": "piscina", "piscina": calc.nome, "forma": True, "escala": escala,
                     "objetos": [o.id for o in doc.objetos]}
    return doc
