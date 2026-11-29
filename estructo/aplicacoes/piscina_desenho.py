"""PS.5b: documento de desenho da armação da piscina, das posições de `piscinas.armacao` (D-830). Sem Qt.

Arranjo (como o detalhe do muro e o da sapata, sobre o documento do editor, `sapata_desenho._Folha`):

- título e escala em cima, à esquerda;
- CORTE A-A (ao longo de x, pelo meio da piscina) e, abaixo, CORTE B-B (ao longo de y): o concreto cortado (laje de
  fundo e as paredes que o plano corta), as barras desenhadas pelo eixo (as do plano do corte) e as cortadas em
  pontos e as cotas, sem texto de ferro: a descrição do ferro só aparece no croqui (pedido do Eng. Rodrigo,
  28/11/2026 16h09);
- à direita dos cortes, o croqui de cada N das paredes com as pernas cotadas e a chamada «q N ø C/s C=» (o ferro do croqui é o que
  conta na tabela: a quantidade é a da piscina inteira);
- tabela de ferros, resumo de aço e notas à direita, embaixo.

O fundo é detalhado como laje (PS.5d, `piscina_fundo_desenho`): as barras dele aparecem aqui só nos cortes.

Coordenadas em m: nos cortes, u ao longo do plano (x ou y do modelo) e z a cota; os croquis em qualquer lugar da folha.
"""
from __future__ import annotations

import copy
import itertools
import math

from estructo.aplicacoes import muro_desenho as md
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.sapata_desenho import (
    N_BARRA,
    N_BARRA_CORTE,
    N_COTA,
    N_FERRO,
    N_NOTAS,
    N_SECAO,
    N_TABELA,
    N_TITULO,
    TEXTO_MM,
    VAO,
    quebrar,
)
from estructo.desenho import documento as dd
from estructo.desenho import relacao_ferros as rf
from estructo.desenho.ferro_desenho import Ferro
from estructo.desenho.titulos import TITULO_DETALHE_MM
from estructo.piscinas import armacao as ar

N_CORTE = sd.N_CORTE
NIVEIS = ((N_SECAO, "Concreto no corte"), (N_BARRA, "Barras no corte"), (N_BARRA_CORTE, "Barras cortadas"),
          (N_FERRO, "Ferros"), (N_COTA, "Cotas e rótulos"), (N_CORTE, "Títulos dos cortes"), (N_TITULO, "Título"),
          (N_TABELA, "Tabela de ferros"), (N_NOTAS, "Notas"))
ESCALAS_ACEITAS = (None, 20, 25, 50)
ESCALA_PADRAO = 25
FORMATO = "familia"
ACOS = {"CA-50": "50A", "CA-60": "60A"}


def escala_padrao(_calc=None) -> int:
    return ESCALA_PADRAO


# ------------------------------------------------------------------------------------------------- geometria do corte


def _base(calc):
    """A primeira laje de fundo apoiada e a caixa de TODO o fundo (com prainha, as lajes de fundo juntas)."""
    lajes = [lj for lj in calc.entrada.lajes if lj.apoiada_no_solo]
    cx = [ar._caixa(lj.contorno) for lj in lajes]
    return lajes[0], (min(c[0] for c in cx), min(c[1] for c in cx), max(c[2] for c in cx), max(c[3] for c in cx))


def _plano(calc, eixo: str) -> float:
    """O plano do corte: o meio da maior laje de fundo na direção transversal (com prainha, o corte que passa pelo
    meio do tanque, fora da linha da parede do degrau)."""
    lj = max((lj for lj in calc.entrada.lajes if lj.apoiada_no_solo), key=lambda q: an_area(q.contorno))
    x0, y0, x1, y1 = ar._caixa(lj.contorno)
    return (y0 + y1) / 2 if eixo == "x" else (x0 + x1) / 2


def an_area(contorno) -> float:
    x0, y0, x1, y1 = ar._caixa(contorno)
    return (x1 - x0) * (y1 - y0)


def _lajes_cortadas(calc, eixo: str, plano: float) -> list:
    """As lajes de fundo que o plano do corte atravessa, com o trecho (u0, u1) de cada uma, na ordem de u."""
    saida = []
    for lj in calc.entrada.lajes:
        if not lj.apoiada_no_solo:
            continue
        x0, y0, x1, y1 = ar._caixa(lj.contorno)
        a, b, v0, v1 = (x0, x1, y0, y1) if eixo == "x" else (y0, y1, x0, x1)
        if v0 - 1e-6 <= plano <= v1 + 1e-6:
            saida.append((lj, a, b))
    return sorted(saida, key=lambda q: q[1])


def _vigas_de_apoio(f: sd._Folha, calc, eixo: str, plano: float, lajes: list) -> float | None:
    """Piscina elevada (D-834): a seção das vigas de apoio que o corte atravessa, embaixo do fundo (topo da viga no
    topo da laje, como a viga com a laje em cima), com o título «V1 20/50» embaixo; devolve a cota mais baixa do
    desenho delas, para a cota do fundo passar por baixo."""
    t = f.t
    menor = None
    for a in calc.entrada.apoios:
        if a.tipo != "viga" or a.largura <= 0 or a.altura <= 0:
            continue
        (xa, ya), (xb, yb) = a.pontos
        if eixo == "x" and abs(xa - xb) < 1e-6 and min(ya, yb) - 1e-6 <= plano <= max(ya, yb) + 1e-6:
            u = xa
        elif eixo == "y" and abs(ya - yb) < 1e-6 and min(xa, xb) - 1e-6 <= plano <= max(xa, xb) + 1e-6:
            u = ya
        else:
            continue
        lj = next((lj for lj, u0, u1 in lajes if u0 - 1e-6 <= u <= u1 + 1e-6), None)
        if lj is None:
            continue
        zb, zv = lj.z_topo - lj.espessura, lj.z_topo - a.altura
        if zv >= zb - 1e-6:
            continue
        e = a.largura / 2
        f.prim(N_SECAO, "Polilinha", [(u - e, zb), (u - e, zv), (u + e, zv), (u + e, zb)])
        # o título ao lado da viga, do lado de dentro, à meia altura (longe das linhas de chamada da cota do fundo)
        dentro = (u - min(u0 for _lj, u0, _u1 in lajes)) < (max(u1 for _lj, _u0, u1 in lajes) - u)
        f.texto(N_COTA, f"{a.nome} {round(a.largura * 100):d}/{round(a.altura * 100):d}",
                (u + e + 0.4 * t if dentro else u - e - 0.4 * t, (zb + zv) / 2),
                alinhar="esquerda" if dentro else "direita")
        menor = zv if menor is None else min(menor, zv)
    return menor


def _paredes_cortadas(calc, eixo: str, plano: float) -> list:
    """As paredes que o plano do corte atravessa: no corte ao longo de x (eixo "x", plano y = cte), as paredes
    paralelas a y que passam por y; a coordenada u da parede no corte (o x do eixo dela)."""
    saida = []
    for p in calc.entrada.paredes:
        (x0, y0), (x1, y1) = p.p0, p.p1
        if eixo == "x" and abs(x1 - x0) < 1e-6 and min(y0, y1) - 1e-6 <= plano <= max(y0, y1) + 1e-6:
            saida.append((p, x0))
        if eixo == "y" and abs(y1 - y0) < 1e-6 and min(x0, x1) - 1e-6 <= plano <= max(x0, x1) + 1e-6:
            saida.append((p, y0))
    return sorted(saida, key=lambda q: q[1])


def _reforco_fundo(arm: ar.ArmacaoPiscina, lj, p, u: float, dentro: float):
    """O L de reforço do canto parede–fundo da parede `p` cortada em `u` (D-831), no corte: a perna de pé por dentro
    das horizontais internas (do lado do miolo da parede), a deitada por baixo da malha superior do fundo, para dentro
    da piscina. None se a parede não tem o reforço."""
    try:
        r = arm.posicao(p.nome, "fundo", "interna")
        v = arm.posicao(p.nome, "b", "interna")
        h = arm.posicao(p.nome, "a", "interna")
    except StopIteration:
        return None, None
    c = arm.cobrimento
    e = p.espessura / 2
    pv, ph, pr = v.diametro / 1000.0, h.diametro / 1000.0, r.diametro / 1000.0
    ub = u + dentro * (e - c) - dentro * pv / 2                   # eixo da vertical interna
    ur = ub - dentro * (pv / 2 + ph + pr / 2)                     # por dentro das horizontais
    sup = sum(arm.posicao(lj.nome, d_, "superior").diametro for d_ in ("a", "b")
              if any(t.superficie == lj.nome and t.direcao == d_ and t.rotulo == "superior"
                     for q in arm.posicoes for t in q.trechos)) / 1000.0
    zr = lj.z_topo - arm.cobrimento_sup(lj.nome) - sup - pr / 2
    a, b = r.pernas[0] / 100.0, r.pernas[1] / 100.0
    # as pernas pelo eixo, a partir do vértice (o mesmo comprimento da tabela)
    return r, [(ur, zr + a), (ur, zr), (ur + dentro * b, zr)]


def _rotulo(f: sd._Folha, texto: str, ponto: tuple, angulo: float = 0.0) -> None:
    f.texto(N_COTA, texto, ponto, angulo=angulo)


def _nome(pos: ar.PosicaoPiscina, sup: str, direcao: str, rot: str) -> str:
    """«N1 ø16 C/17.5»: a posição com a bitola e o espaçamento daquela face."""
    tr = next(t for t in pos.trechos if (t.superficie, t.direcao, t.rotulo) == (sup, direcao, rot))
    return f"{pos.nome} {tr.barra.replace('c/', 'C/')}"


def _corte(f: sd._Folha, calc, arm: ar.ArmacaoPiscina, eixo: str, plano: float | None = None) -> list:
    """O corte na origem do modelo (u, z); devolve os objetos criados. Com prainha (fundo em mais de uma laje, D-833),
    cada laje cortada entra com as suas barras e cada parede nasce na laje dela."""
    n0 = len(f.objetos)
    t = f.t
    _lj, (x0, y0, x1, y1) = _base(calc)
    u0, u1 = (x0, x1) if eixo == "x" else (y0, y1)
    plano = _plano(calc, eixo) if plano is None else plano
    c, cs = arm.cobrimento, arm.cobrimento_solo
    lajes = _lajes_cortadas(calc, eixo, plano)
    for lj, a, b in lajes:
        zt, zb = lj.z_topo, lj.z_topo - lj.espessura
        f.prim(N_SECAO, "Polilinha", [(a, zb), (b, zb), (b, zt), (a, zt)], fechada=True)
    fundo_vigas = _vigas_de_apoio(f, calc, eixo, plano, lajes)
    cortadas = _paredes_cortadas(calc, eixo, plano)
    base = {p.nome: ar._laje_da_parede(calc.entrada, p) for p, _u in cortadas}
    for p, u in cortadas:
        e = p.espessura / 2
        zt = base[p.nome].z_topo
        f.prim(N_SECAO, "Polilinha", [(u - e, zt), (u - e, p.z_topo), (u + e, p.z_topo), (u + e, zt)])
    dir_ao_longo = "a" if eixo == "x" else "b"
    dir_cortada = "b" if eixo == "x" else "a"

    def tem(sup, d, rot):
        return any((tr.superficie, tr.direcao, tr.rotulo) == (sup, d, rot) for q in arm.posicoes for tr in q.trechos)

    def malha(lj, rot):
        return sum(arm.posicao(lj.nome, d_, rot).diametro for d_ in ("a", "b") if tem(lj.nome, d_, rot)) / 1000.0

    # fundo: as barras do plano (U) pelo eixo; as da outra direção em pontos, na segunda camada
    for lj, a, b in lajes:
        zt, zb = lj.z_topo, lj.z_topo - lj.espessura
        cf = arm.cobrimento_sup(lj.nome)              # face superior do fundo (com abas sob aterro, a do solo)
        for rot, z_face, sinal in (("inferior", zb + cs, 1.0), ("superior", zt - cf, -1.0)):
            if not (tem(lj.nome, dir_ao_longo, rot) and tem(lj.nome, dir_cortada, rot)):
                continue
            pos = arm.posicao(lj.nome, dir_ao_longo, rot)
            outra = arm.posicao(lj.nome, dir_cortada, rot)
            pa, pb = pos.diametro / 1000.0, outra.diametro / 1000.0
            z1 = z_face + sinal * pa / 2
            z2 = (zt - cf) if sinal > 0 else (zb + cs)
            # a barra vai até a face de lá da parede de apoio (o degrau da prainha fica fora do contorno da laje)
            e0, f0, e1, f1 = ar.caixa_de_armacao(calc.entrada, lj)
            ba, bb = (e0, e1) if eixo == "x" else (f0, f1)
            with f.no_conjunto(pos.nome):
                f.prim(N_BARRA, "Polilinha", [(ba + cs, z2), (ba + cs, z1), (bb - cs, z1), (bb - cs, z2)])
            zp = z_face + sinal * (pa + pb / 2)
            tr = next(tr for tr in outra.trechos if (tr.superficie, tr.direcao, tr.rotulo) == (lj.nome, dir_cortada,
                                                                                                 rot))
            esp = float(tr.barra.split("c/")[1]) / 100.0
            n = math.floor((b - a - 2 * cs) / esp + 1e-6) + 1
            folga = (b - a - 2 * cs - (n - 1) * esp) / 2
            r = max(pb / 2, 0.13 * t)
            with f.no_conjunto(outra.nome):
                for k in range(n):
                    f.prim(N_BARRA_CORTE, "Círculo", [(a + cs + folga + k * esp, zp)], raio=r)
    # paredes cortadas: as verticais pelo eixo (perna na laje para dentro da piscina, gancho no topo) e as horizontais
    # em pontos
    meio = (u0 + u1) / 2
    # o lado +n da parede no corte (analise.montar_malha: n à esquerda de a0→a1, a0 a ponta de menor x + y)
    mais = -1.0 if eixo == "x" else 1.0
    for p, u in cortadas:
        dentro = 1.0 if u < meio else -1.0              # o lado de dentro da piscina
        e = p.espessura / 2
        lw = base[p.nome]
        # a perna deitada vai para o lado da laje em que a parede nasce (na prainha, a parede do degrau nasce na
        # laje mais baixa)
        trecho = next(((a, b) for lj, a, b in lajes if lj is lw), None)
        para_laje = dentro if trecho is None else (1.0 if (trecho[0] + trecho[1]) / 2 > u else -1.0)
        zt, zb = lw.z_topo, lw.z_topo - lw.espessura
        rots = [rot for rot in ("interna", "externa", "+", "−") if tem(p.nome, "b", rot)]
        for rot in rots:
            if rot == "interna":
                lado, cob = dentro, c
            elif rot == "externa":
                lado, cob = -dentro, cs
            else:
                lado, cob = (mais if rot == "+" else -mais), c
            uf = u + lado * (e - cob)
            if not tem(p.nome, "a", rot):
                continue
            v = arm.posicao(p.nome, "b", rot)
            h = arm.posicao(p.nome, "a", rot)
            pv, ph = v.diametro / 1000.0, h.diametro / 1000.0
            ub = uf - lado * pv / 2
            lb, _reto, gancho = (x / 100.0 for x in v.pernas)
            # a perna deitada por cima da malha inferior do fundo (as duas camadas)
            z_baixo, z_cima = zb + cs + malha(lw, "inferior") + pv / 2, p.z_topo - c - pv / 2
            outro_lado = ub - lado * gancho
            with f.no_conjunto(v.nome):
                # sem rótulo na seção: o croqui ao lado, no alinhamento da barra, leva a chamada (igual ao muro de
                # arrimo, pedido do Eng. Rodrigo de 28/11/2026 15h56)
                f.prim(N_BARRA, "Polilinha", [(ub + para_laje * lb, z_baixo), (ub, z_baixo), (ub, z_cima),
                                              (outro_lado, z_cima)])
            esp = float(next(tr.barra for tr in h.trechos if tr.superficie == p.nome and tr.rotulo == rot)
                        .split("c/")[1]) / 100.0
            # as horizontais por dentro das verticais (do lado do miolo da parede), de cima para baixo a partir do
            # gancho do topo
            uh = ub + math.copysign(pv / 2 + ph / 2, u - ub)
            n = math.floor((p.z_topo - zt - c) / esp + 1e-6) + 1
            z_cima_h = z_cima - pv / 2 - ph / 2
            r = max(ph / 2, 0.13 * t)
            # as faixas da face (degrau do fundo: as fileiras com traspasse são outro N, D-833), de cima para baixo
            faixas = sorted(((tr.primeira, tr.desenhadas, q) for q in arm.posicoes for tr in q.trechos
                             if (tr.superficie, tr.direcao, tr.rotulo) == (p.nome, "a", rot)), key=lambda x: x[0])
            for k0, nk, hq in faixas:
                ks = [k for k in range(k0, k0 + nk) if k < n]
                if not ks:
                    continue
                with f.no_conjunto(hq.nome):
                    for k in ks:
                        f.prim(N_BARRA_CORTE, "Círculo", [(uh, z_cima_h - k * esp)], raio=r)
                    # a faixa de distribuição das horizontais por fora da face, como os corridos do muro de arrimo
                    # (pedido do Eng. Rodrigo, 28/11/2026 16h09); na faixa só a quantidade e o N, a descrição fica no
                    # croqui
                    if len(ks) > 1:
                        face_u = u + lado * e
                        md._linha_de_faixa(f, (uh, z_cima_h - ks[-1] * esp), (uh, z_cima_h - ks[0] * esp),
                                           (lado, 0.0), abs(face_u - uh) + 2.5 * t, f"{len(ks)} {hq.nome}")
    # reforço do canto parede–fundo (D-831): o L no canto reentrante, do lado da água
    for p, u in cortadas:
        r, pts = _reforco_fundo(arm, base[p.nome], p, u, 1.0 if u < meio else -1.0)
        if r is not None:
            with f.no_conjunto(r.nome):
                f.prim(N_BARRA, "Polilinha", pts)
    # cotas: comprimento do fundo e espessura da laje, altura e espessura de uma parede
    lj0 = lajes[-1][0]
    zb_min = min(lj.z_topo - lj.espessura for lj, _a, _b in lajes)
    # com as vigas de apoio embaixo (piscina elevada), a cota do fundo passa abaixo delas e dos títulos
    afast = 4.0 * t if fundo_vigas is None else max(4.0 * t, zb_min - fundo_vigas + 2.0 * t)
    f.cota((u0, zb_min), (u1, zb_min), (0.0, -1.0), afast, u1 - u0)
    f.cota((u1, lj0.z_topo - lj0.espessura), (u1, lj0.z_topo), (1.0, 0.0), 3.0 * t, lj0.espessura)
    if cortadas:
        p, u = cortadas[-1]
        zt = base[p.nome].z_topo
        f.cota((u + p.espessura / 2, zt), (u + p.espessura / 2, p.z_topo), (1.0, 0.0), 6.0 * t, p.z_topo - zt)
        p, u = cortadas[0]
        f.cota((u - p.espessura / 2, p.z_topo), (u + p.espessura / 2, p.z_topo), (0.0, 1.0), 2.0 * t, p.espessura)
    return f.objetos[n0:]


# ------------------------------------------------------------------------------------------------- croquis


def _pontos(pos: ar.PosicaoPiscina, espelhado: bool = False) -> list[tuple[float, float]]:
    """O eixo do croqui (m) a partir das pernas: U com as pontas para cima; gancho: perna deitada, vertical, gancho
    (para a direita; `espelhado`, para a esquerda: a barra da parede da direita, como ela está no corte)."""
    p = [x / 100.0 for x in pos.pernas]
    if pos.forma == "U":
        return [(0.0, p[0]), (0.0, 0.0), (p[1], 0.0), (p[1], p[2])]
    if pos.forma == "gancho":
        s = -1.0 if espelhado else 1.0
        return [(s * p[0], 0.0), (0.0, 0.0), (0.0, p[1]), (s * p[2], p[1])]
    if pos.forma == "L":                       # reforço de canto (D-831): perna de pé e perna deitada
        s = -1.0 if espelhado else 1.0
        return [(0.0, p[0]), (0.0, 0.0), (s * p[1], 0.0)]
    return [(0.0, 0.0), (sum(p), 0.0)]


def _espacamento(pos: ar.PosicaoPiscina) -> float | None:
    """O espaçamento da chamada: o de todos os trechos, se for um só; vários, sem «C/»."""
    esp = {tr.barra.split("c/")[1] for tr in pos.trechos}
    return float(esp.pop()) / 100.0 if len(esp) == 1 else None


def _croqui(f: sd._Folha, arm: ar.ArmacaoPiscina, pos: ar.PosicaoPiscina, espelhado: bool = False) -> list:
    n0 = len(f.objetos)
    t = f.t
    pts = _pontos(pos, espelhado)
    if arm.aco not in ACOS:
        raise ValueError(f"o desenho da piscina não tem o aço {arm.aco}: use CA-50 ou CA-60")
    with f.no_conjunto(pos.nome):
        f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=Ferro(
            pontos=pts, bitola=pos.diametro, aco=ACOS[arm.aco], marca=int(pos.nome[1:]), quantidade=pos.quantidade,
            tipo="generico", comprimento_cm=pos.comprimento, espacamento_chamada=_espacamento(pos))))
        xs, ys = zip(*pts)
        cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
        # a chamada do ferro fica fora da perna mais longa (`ferro_desenho`): a cota dessa perna vai por dentro
        pernas = list(itertools.pairwise(pts))
        longa = max(range(len(pernas)), key=lambda k: math.dist(*pernas[k]))
        # a perna em que o desenho do ferro põe a chamada de fato (no L de pernas quase iguais não é a mais longa)
        from estructo.desenho import ferro_desenho as fdz
        rep = fdz.representacao(f.objetos[-1].ferro, f.escala, formato=FORMATO)
        if rep.textos:
            q = rep.textos[0].pontos[0]

            def dist_seg(k):
                (ax, ay), (bx, by) = pernas[k]
                L2 = (bx - ax) ** 2 + (by - ay) ** 2 or 1e-12
                tt = max(0.0, min(1.0, ((q[0] - ax) * (bx - ax) + (q[1] - ay) * (by - ay)) / L2))
                return math.dist(q, (ax + tt * (bx - ax), ay + tt * (by - ay)))
            longa = min(range(len(pernas)), key=dist_seg)
        for k, (dim, (a, b)) in enumerate(zip(pos.pernas, pernas)):
            fora = -1.0 if k == longa else 1.0
            mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            if abs(a[0] - b[0]) < 1e-9:
                lado = (-1.0 if mx <= cx else 1.0) * fora
                f.texto(N_COTA, str(dim), (mx + lado * 1.2 * t, my), angulo=math.pi / 2)
            else:
                lado = (1.0 if my > cy + 1e-9 else -1.0) * fora
                f.texto(N_COTA, str(dim), (mx, my + lado * 1.2 * t))
    return f.objetos[n0:]


def _caixa_toda(f: sd._Folha, objs: list) -> tuple:
    """A caixa dos objetos com os textos que o ferro desenha (a chamada «q N ø C/s C=»), que `_Folha.caixa` não vê."""
    from estructo.desenho import ferro_desenho as fdz
    extras = [dd.ObjetoDesenho(nivel=N_COTA, anotacao=tx) for o in objs if o.ferro is not None
              for tx in fdz.representacao(o.ferro, f.escala, formato=FORMATO).textos]
    return f.caixa(list(objs) + extras)


def _croquis_alinhados(f: sd._Folha, calc, arm: ar.ArmacaoPiscina, eixo: str, corte: list, feitos: set,
                       plano: float | None = None) -> list:
    """Os croquis das paredes fora da seção, no alinhamento de onde a barra está, como no muro de arrimo (pedido do Eng.
    Rodrigo, 28/11/2026 15h56, «igual muro de arrimo»; `muro_desenho._secao_armacao`):

    - as verticais de cada parede cortada ao lado dela, por fora (a da esquerda à esquerda, a da direita à direita,
      espelhada como está no corte), na altura da barra: a perna deitada na cota dela;
    - as horizontais das paredes paralelas ao plano do corte (as que o corte mostra de frente, por trás do plano)
      embaixo da seção, no x da barra: o reto de canto externo a canto externo.

    Cada N entra uma vez só (`feitos`), no primeiro corte em que aparece. Devolve os objetos criados."""
    n0 = len(f.objetos)
    t = f.t
    lj, (x0, y0, x1, y1) = _base(calc)
    u0, u1 = (x0, x1) if eixo == "x" else (y0, y1)
    plano = _plano(calc, eixo) if plano is None else plano
    zb = lj.z_topo - lj.espessura
    cs = arm.cobrimento_solo
    meio = (u0 + u1) / 2
    sec = _caixa_toda(f, corte)
    x_esq, x_dir = sec[0] - 3.0 * t, sec[2] + 3.0 * t
    def malha_de(lj):
        return sum(arm.posicao(lj.nome, d_, "inferior").diametro for d_ in ("a", "b")
                   if any(tr.superficie == lj.nome and tr.direcao == d_ and tr.rotulo == "inferior"
                          for q in arm.posicoes for tr in q.trechos)) / 1000.0
    for p, u in _paredes_cortadas(calc, eixo, plano):
        lj = ar._laje_da_parede(calc.entrada, p)                # a laje em que a parede nasce (prainha, D-833)
        zb = lj.z_topo - lj.espessura
        malha = malha_de(lj)
        direita = u >= meio
        for rot in (("externa", "interna", "−", "+") if direita else ("interna", "externa", "+", "−")):
            try:
                pos = arm.posicao(p.nome, "b", rot)
            except StopIteration:
                continue
            if pos.nome in feitos:
                continue
            feitos.add(pos.nome)
            objs = _croqui(f, arm, pos, espelhado=direita)
            fy = [y for o in objs if o.ferro is not None for _x, y in o.ferro.pontos]
            z_barra = zb + cs + malha + pos.diametro / 2000.0           # a perna deitada, como no corte
            c = _caixa_toda(f, objs)
            if direita:
                sd._mover_croqui(objs, x_dir - c[0], z_barra - min(fy))
                x_dir = _caixa_toda(f, objs)[2] + 3.0 * t
            else:
                sd._mover_croqui(objs, x_esq - c[2], z_barra - min(fy))
                x_esq = _caixa_toda(f, objs)[0] - 3.0 * t
        # o L do canto com o fundo (D-831), na cota da perna deitada, depois das verticais
        r, pts = _reforco_fundo(arm, lj, p, u, -1.0 if direita else 1.0)
        if r is not None and r.nome not in feitos:
            feitos.add(r.nome)
            objs = _croqui(f, arm, r, espelhado=direita)       # como está no corte
            fy = [y for o in objs if o.ferro is not None for _x, y in o.ferro.pontos]
            c = _caixa_toda(f, objs)
            if direita:
                sd._mover_croqui(objs, x_dir - c[0], pts[1][1] - min(fy))
                x_dir = _caixa_toda(f, objs)[2] + 3.0 * t
            else:
                sd._mover_croqui(objs, x_esq - c[2], pts[1][1] - min(fy))
                x_esq = _caixa_toda(f, objs)[0] - 3.0 * t
    # as horizontais das paredes paralelas ao corte, embaixo, no x da barra (de canto externo a canto externo)
    y_lin = _caixa_toda(f, f.objetos[n0:] + list(corte))[1] - 3.0 * t
    for p in calc.entrada.paredes:
        (xa, ya), (xb, yb) = p.p0, p.p1
        paralela = abs(ya - yb) < 1e-6 if eixo == "x" else abs(xa - xb) < 1e-6
        if not paralela:
            continue
        ua = min(xa, xb) if eixo == "x" else min(ya, yb)
        for rot in ("interna", "externa", "+", "−"):
            try:
                pos = arm.posicao(p.nome, "a", rot)
            except StopIteration:
                continue
            if pos.nome in feitos:
                continue
            feitos.add(pos.nome)
            objs = _croqui(f, arm, pos)
            fx = [x for o in objs if o.ferro is not None for x, _y in o.ferro.pontos]
            c = _caixa_toda(f, objs)
            sd._mover_croqui(objs, ua - p.espessura / 2 + cs - min(fx), y_lin - c[3])
            y_lin = _caixa_toda(f, objs)[1] - 3.0 * t
    return f.objetos[n0:]


# ------------------------------------------------------------------------------------------------- documento


def notas(calc, arm: ar.ArmacaoPiscina) -> list[str]:
    return [(f"Cobrimentos: {sd.texto_cm(arm.cobrimento)} cm nas faces com água e "
             f"{sd.texto_cm(arm.cobrimento_solo)} cm nas faces com solo. Medidas em cm."),
            f"Aço {arm.aco}; concreto fck = {arm.fck:g} MPa.",
            "Forma das barras e ancoragens: hipótese D-830 (conservadora), a confirmar.",
            "Reforços de canto em L (parede-fundo e parede-parede), do lado da água: hipótese D-831.",
            *[f"Fundo {lj.nome}: armaduras nas plantas positiva e negativa do fundo (detalhado como laje)."
              for lj in calc.entrada.lajes if lj.apoiada_no_solo][:1],
            "Juntas de concretagem com mata-junta (fita) entre o fundo e as paredes.",
            *arm.avisos]


def documento(calc, escala: int | None = None, perdas: float = 0.0) -> dd.DocumentoDesenho:
    """Documento "armadura_piscina" da piscina calculada (`processamento.CalculoPiscina`)."""
    if escala not in ESCALAS_ACEITAS:
        raise ValueError("escala da piscina deve ser automática, 1:20, 1:25 ou 1:50")
    arm = ar.armar(calc)
    escala_pedida = escala
    escala = escala or escala_padrao(calc)
    f = sd._Folha(escala)
    t, vao = f.t, VAO * f.t
    # os croquis das paredes fora da seção, no alinhamento da barra (igual ao muro de arrimo, 28/11/2026 15h56); o
    # fundo é detalhado como laje, nas plantas de armação (`piscina_fundo_desenho`, 28/11/2026 15h48), e entra aqui só
    # nos cortes
    feitos: set = set()
    # os cortes escolhidos em planta (28/11/2026 17h17) ou, sem eles, A-A ao longo de x e B-B ao longo de y pelo meio
    lista = list(getattr(calc, "cortes", None) or []) or [("A", "x", None), ("B", "y", None)]
    caixa_ant = primeiro = None
    for nome_c, eixo_c, plano_c in lista:
        cc = _corte(f, calc, arm, eixo_c, plano_c)
        n = len(f.objetos)
        sd._titulo_corte(f, cc, f"CORTE {nome_c}-{nome_c}")
        cc = cc + f.objetos[n:]
        cc = cc + _croquis_alinhados(f, calc, arm, eixo_c, cc, feitos, plano_c)
        if caixa_ant is not None:                      # um embaixo do outro
            cx = _caixa_toda(f, cc)
            sd._mover_croqui(cc, caixa_ant[0] - cx[0], caixa_ant[1] - 2.0 * vao - cx[3])
        caixa_ant = _caixa_toda(f, cc)
        primeiro = primeiro or cc
    cortes = _caixa_toda(f, f.objetos)
    # o que não ficou ao lado de um corte (parede fora dos dois planos): em coluna à direita, na ordem dos N
    x = cortes[2] + 2.0 * vao
    y = cortes[3]
    largura = 0.0
    for pos in (p for p in arm.posicoes if p.parte != "fundo" and p.nome not in feitos):
        objs = _croqui(f, arm, pos)
        c = f.caixa(objs)
        sd._mover_croqui(objs, x - c[0], y - c[3])
        c = f.caixa(objs)
        largura = max(largura, c[2] - c[0])
        y = c[1] - 4.5 * t
    croquis = (x, y, x + largura, cortes[3])
    xt = (croquis[2] if largura > 0 else cortes[2]) + 2.0 * vao
    yt = cortes[3]
    tabela = rf.TabelaFerros(tipo="ferros", origem=(xt, yt), elemento=calc.nome, perdas=perdas, formato=FORMATO)
    f.objetos.append(dd.ObjetoDesenho(nivel=N_TABELA, tabela=tabela))
    doc = dd.DocumentoDesenho(tipo="armadura_piscina", nome=calc.nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, nome) for n, nome in NIVEIS], objetos=f.objetos)
    c = rf.caixa_do_objeto(tabela, doc, escala)
    resumo = rf.TabelaFerros(tipo="resumo", origem=(xt, c[1] - 2.5 * t), elemento=calc.nome, perdas=perdas,
                             formato=FORMATO)
    f.objetos.append(dd.ObjetoDesenho(nivel=N_TABELA, tabela=resumo))
    yn = rf.caixa_do_objeto(resumo, doc, escala)[1] - 2.0 * t
    for i, linha in enumerate(["NOTAS:"] + [l for n in notas(calc, arm) for l in quebrar(n)]):
        f.texto(N_NOTAS, linha, (xt, yn - i * 1.6 * t), alinhar="esquerda")
    y1 = f.caixa(primeiro)[3] + 2.0 * t
    esquerda = cortes[0]
    f.texto(N_COTA, f"(ESCALA 1:{escala})", (esquerda, y1 + 1.5 * t), alinhar="esquerda")
    f.texto(N_TITULO, f"PISCINA {calc.nome}", (esquerda, y1 + 3.3 * t + (TITULO_DETALHE_MM - TEXTO_MM) * f.mm),
            altura_mm=TITULO_DETALHE_MM, alinhar="esquerda")
    # PS.5f: a memória de cálculo vai gravada no documento, para o memorial ler sem refazer a análise em cascas
    from estructo.piscinas import memoria_piscina as mpi
    doc.aplicacao = {"tipo": "piscina", "piscina": calc.nome, "escala": escala_pedida, "perdas": perdas,
                     "formato": FORMATO, "objetos": [o.id for o in doc.objetos],
                     "memoria": mpi.memoria(calc, arm).para_dict()}
    return doc


def refazer(doc: dd.DocumentoDesenho, calc, escala: int | None = None, perdas: float = 0.0):
    """Comando com desfazer (como `muro_desenho.refazer`): troca os objetos gerados pelos do cálculo de hoje."""
    from estructo.desenho import comandos_documento as cd
    try:
        novo_doc = documento(calc, escala, perdas)
    except ValueError as erro:
        raise cd.ComandoRecusado(str(erro)) from erro
    gerados = set(doc.aplicacao.get("objetos", [])) if doc.aplicacao.get("tipo") == "piscina" else set()
    apagados = tuple(cd.EntradaDocumento(o.id, k, o) for k, o in enumerate(doc.objetos) if o.id in gerados)
    restam = len(doc.objetos) - len(apagados)
    criados = tuple(cd.EntradaDocumento(o.id, restam + i, o) for i, o in enumerate(novo_doc.objetos))
    numeros = {n.numero for n in doc.niveis}
    niveis_ = copy.deepcopy(doc.niveis) + [n for n in novo_doc.niveis if n.numero not in numeros]
    props = (("niveis", copy.deepcopy(doc.niveis), niveis_), ("escala", doc.escala, novo_doc.escala),
             ("aplicacao", copy.deepcopy(doc.aplicacao), novo_doc.aplicacao))
    return cd.DiferencaDocumento(f"Piscina {calc.nome}", doc.id, criados=criados, apagados=apagados,
                                 propriedades=props)
