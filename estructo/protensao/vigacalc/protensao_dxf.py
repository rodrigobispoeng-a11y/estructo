"""Elevação dos cabos e corte das ancoragens em DXF (passos 3 e 4), no modelo da prancha 006.

Desenho em cm e em escala real. Os textos e símbolos são dimensionados para a escala de plotagem
(1:50 por padrão: textos de 2 mm no papel = 10 cm no modelo); o corte das ancoragens e as seções
são ampliados 2,5x. Números com ponto decimal, como na prancha ("32.5"). Camadas com nome; a
prancha de referência veio de plotagem e só serve de medida. Os ajustes manuais da janela de
detalhamento (protensao_detalhe.Ajustes) entram aqui: eixos, seções, ancoragens, cotas, título,
quantidade e escala. Referência visual: docs/protensao/referencias/elevacao-V503.png.
"""

from __future__ import annotations

import functools
import io
import math
import os
import re
import threading
from pathlib import Path

import ezdxf
from ezdxf.addons import Importer
from ezdxf.enums import TextEntityAlignment as Al

from . import protensao_detalhe as pd

# tamanhos em 1:50 (cm no modelo); multiplicados por escala/50
TXT = 10.0                     # 2 mm no papel
TXT_EIXO = 14.0
R_EIXO = 16.0
TICK = 3.0                     # traço de cota a 45°
LTSCALE = 25.0                 # escala dos tipos de linha (traço-ponto dos eixos) em 1:50
CORTE = 2.0                    # ampliação do corte das ancoragens e das seções: 1:25 com a elevação em 1:50, a
#                                escala do corte da seção das vigas de concreto armado (viga_desenho.S; Eng. Rodrigo,
#                                09/12/2026, VP201 da OBRA-3; era 2,5 = 1:20, do FNSvigas)

CAMADAS = {                    # nome: cor ACI (monocromático como a prancha; cabos em azul)
    "PROT-GABARITO": 7, "PROT-HACHURA": 254, "PROT-CABOS": 5, "PROT-ANCORAGENS": 4,
    "PROT-EIXOS": 7, "PROT-COTAS": 7, "PROT-TEXTOS": 7, "PROT-PASSIVA": 7,
    "PROT-CABO-MEDIO": 9,
    "PROT-ARM-PASSIVA": 8,     # ferros e estribo do corte do TQS projetados nas vistas frontais      # cabo médio original do TQS, tracejado cinza claro (Rodrigo)
}
PENAS = {"PROT-CABOS": 50, "PROT-GABARITO": 35, "PROT-ANCORAGENS": 35}  # 1/100 mm
HACHURA_RGB = (230, 239, 235)  # cinza-esverdeado claro da prancha
# blocos do escritório (tirados do DXF da V503, base na face da viga / centro da placa):
# PROT-ANC-ATIVA (ponta de 90 cm, cunha, placa e tubo até 18,4 cm), PROT-ANC-PASSIVA (placa e
# tubo) e PROT-PLACA-FRONTAL (vista frontal da placa, desenhada em 2x)
BLOCOS = Path(__file__).parent / "assets" / "protensao" / "ancoragens.dxf"
ATIVA, PASSIVA, FRONTAL = "PROT-ANC-ATIVA", "PROT-ANC-PASSIVA", "PROT-PLACA-FRONTAL"
NOMES_ANC = {"A": "ANC. ATIVA", "P": "ANC. PASSIVA", "": "SEM ANCORAGEM"}
OBSERVACAO = ("OBSERVAÇÃO: AS COTAS PREVALECEM SOBRE O DESENHO",
              "(AS ORDENADAS EM PLANTA REPRESENTAM A MÉDIA DAS",
              "ELEVAÇÕES DOS CABOS)")


def num(v: float) -> str:
    """32.5, 25, 8.1: uma casa, sem zero à direita, ponto decimal (prancha 006)."""
    return f"{round(v, 1):g}"


class _Des:
    """Desenho no model space com os tamanhos da escala de plotagem (k = escala/50)."""

    def __init__(self, msp, escala: int = 50) -> None:
        self.m = msp
        self.k = escala / 50.0
        self.caixas: list[tuple[float, float, float, float]] = []   # textos já colocados

    # ---- caixas dos textos, para evitar sobreposição de cotas (Rodrigo, 02/11/2026)
    @staticmethod
    def caixa(t: str, p, alt: float, rot: float, al) -> tuple[float, float, float, float]:
        """Retângulo envolvente aproximado do texto (largura ~0,78·altura por caractere, como
        os algarismos em Arial; altura = altura do texto)."""
        w, h = 0.78 * alt * max(len(t), 1), alt
        nome = al.name                                   # ex.: "BOTTOM_CENTER", "MIDDLE_RIGHT"
        v, _, hz = nome.partition("_")
        ax = {"LEFT": 0.0, "CENTER": w / 2, "RIGHT": w}.get(hz, w / 2)
        ay = {"BOTTOM": 0.0, "BASELINE": 0.0, "MIDDLE": h / 2, "TOP": h}.get(v, h / 2)
        cs, sn = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        pts = [(x - ax, y - ay) for x, y in ((0, 0), (w, 0), (w, h), (0, h))]
        xs = [p[0] + x * cs - y * sn for x, y in pts]
        ys = [p[1] + x * sn + y * cs for x, y in pts]
        return min(xs), min(ys), max(xs), max(ys)

    def livre(self, cx, folga: float = 0.0) -> bool:
        x0, y0, x1, y1 = cx
        return not any(x0 < b[2] + folga and b[0] < x1 + folga and y0 < b[3] + folga
                       and b[1] < y1 + folga for b in self.caixas)

    def linha(self, a, b, camada, tipo=None):
        at = {"layer": camada}
        if tipo:
            at["linetype"] = tipo
        self.m.add_line(a, b, dxfattribs=at)

    def poli(self, pts, camada, fechada=False):
        self.m.add_lwpolyline(pts, close=fechada, dxfattribs={"layer": camada})

    def texto(self, t, p, alt=None, rot=0.0, al=Al.MIDDLE_CENTER, camada="PROT-TEXTOS",
              outras=()):
        """Texto; com ``outras`` [(p, al, rot)], usa a primeira posição (a pedida ou uma das
        outras) que não encosta em texto já colocado. Devolve a posição usada."""
        alt = alt or TXT * self.k
        opcoes = [(p, al, rot)] + list(outras)
        escolha = opcoes[0]
        if len(opcoes) > 1:
            for op in opcoes:
                if self.livre(self.caixa(t, op[0], alt, op[2], op[1]), 0.8 * self.k):
                    escolha = op
                    break
        p, al, rot = escolha
        e = self.m.add_text(t, height=alt, rotation=rot, dxfattribs={"layer": camada})
        e.set_placement(p, align=al)
        self.caixas.append(self.caixa(t, p, alt, rot, al))
        return p

    def tick(self, x, y):
        t = TICK * self.k
        self.linha((x - t, y - t), (x + t, y + t), "PROT-COTAS")

    def cota_h(self, x1, x2, y, texto, y_ref=None, acima=True):
        """Cota horizontal entre x1 e x2 na altura y, com linhas de chamada até y_ref."""
        k = self.k
        self.linha((x1, y), (x2, y), "PROT-COTAS")
        for x in (x1, x2):
            self.tick(x, y)
            if y_ref is not None:
                self.linha((x, y_ref), (x, y + (2 * k if y > y_ref else -2 * k)), "PROT-COTAS")
        if texto:
            dy = 2.5 * k if acima else -2.5 * k - TXT * k     # folga do texto à linha
            xm, w = (x1 + x2) / 2, 0.78 * TXT * k * len(texto)
            cabe = abs(x2 - x1) >= w + 2 * k
            # posições: no meio (se cabe), por fora das pontas, abaixo da linha e níveis acima;
            # fica a primeira que não encosta em outro texto
            ops = []
            for n in range(3):
                yy = y + dy + n * 1.3 * TXT * k
                meio = [((xm, yy), Al.BOTTOM_CENTER, 0.0)] if cabe or n else []
                fora = [((max(x1, x2) + 5 * k, yy), Al.BOTTOM_LEFT, 0.0),
                        ((min(x1, x2) - 5 * k, yy), Al.BOTTOM_RIGHT, 0.0)]
                ops += (meio + fora) if cabe else (fora + meio)
                if n == 0:
                    ops.append(((xm, y - 3 * k), Al.TOP_CENTER, 0.0))
            self.texto(texto, ops[0][0], al=ops[0][1], outras=ops[1:])

    def cota_v(self, x, y1, y2, texto, x_ref=None, esquerda=True, evitar=()):
        """Cota vertical; ``evitar``: alturas de linhas horizontais (cabos) que o texto não pode
        cruzar. Nesse caso o texto desce (Rodrigo, 03/11/2026): no trecho da cota abaixo do
        cabo mais baixo, se couber, senão por fora, abaixo da cota."""
        k = self.k
        self.linha((x, y1), (x, y2), "PROT-COTAS")
        for y in (y1, y2):
            self.tick(x, y)
            if x_ref is not None:
                self.linha((x_ref, y), (x + (2 * k if x > x_ref else -2 * k), y), "PROT-COTAS")
        # texto girado 90°: o lado de cima dele fica para a esquerda. À esquerda da linha, a base
        # encosta na linha; à direita, o topo — com folga maior que o traço da cota (3) e a
        # altura das letras acima dos algarismos, para a linha não passar sobre o texto
        if esquerda:
            xt, v = x - 2.5 * k, "BOTTOM"
        else:
            xt, v = x + 4 * k, "TOP"
        lo, hi = min(y1, y2), max(y1, y2)
        ym, w = (lo + hi) / 2, 0.78 * TXT * k * len(texto)
        folga = 2 * k
        cruza = lambda a, b: any(a - folga < yy < b + folga for yy in evitar)
        abaixo = ((xt, lo - 6 * k), Al[f"{v}_RIGHT"], 90.0)
        acima = ((xt, hi + 6 * k), Al[f"{v}_LEFT"], 90.0)
        ops = []
        if hi - lo >= w + 2 * k and not cruza(ym - w / 2, ym + w / 2):
            ops.append(((xt, ym), Al[f"{v}_CENTER"], 90.0))
        cortes = sorted(yy for yy in evitar if lo < yy <= hi)
        if cortes and cortes[0] - lo >= w + 2 * folga:          # trecho abaixo do cabo mais baixo
            ops.append(((xt, (lo + cortes[0]) / 2), Al[f"{v}_CENTER"], 90.0))
        ops += [abaixo, acima] if evitar else [acima, abaixo]
        self.texto(texto, ops[0][0], rot=90, al=ops[0][1], outras=ops[1:])

    def cota_alinhada(self, c: pd.Cota):
        """Cota manual: horizontal, vertical ou alinhada, afastada da linha medida."""
        k = self.k
        dx, dy = c.x2 - c.x1, c.y2 - c.y1
        comp = math.hypot(dx, dy)
        if comp < 1e-9:
            return
        nx, ny = -dy / comp, dx / comp                 # normal à esquerda de 1 -> 2
        a = c.afastamento * k
        p1 = (c.x1 + nx * a, c.y1 + ny * a)
        p2 = (c.x2 + nx * a, c.y2 + ny * a)
        self.linha(p1, p2, "PROT-COTAS")
        for (xo, yo), (xp, yp) in (((c.x1, c.y1), p1), ((c.x2, c.y2), p2)):
            self.linha((xo + nx * 2 * k, yo + ny * 2 * k), (xp + nx * 2 * k, yp + ny * 2 * k),
                       "PROT-COTAS")
            self.tick(xp, yp)
        ang = math.degrees(math.atan2(dy, dx))
        if ang > 90.0001 or ang <= -90:
            ang -= 180 if ang > 0 else -180
        meio = ((p1[0] + p2[0]) / 2 + nx * 2.5 * k, (p1[1] + p2[1]) / 2 + ny * 2.5 * k)
        self.texto(c.texto or num(c.medida), meio, rot=ang, al=Al.BOTTOM_CENTER)


def _novo():
    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 5            # cm
    for nome, cor in CAMADAS.items():
        doc.layers.add(nome, color=cor, lineweight=PENAS.get(nome, 18))
    doc.layers.get("PROT-EIXOS").dxf.linetype = "DASHDOT"
    doc.layers.get("PROT-CABO-MEDIO").dxf.linetype = "DASHED"
    # escala dos tipos de linha na própria entidade (25 por k, ver desenhar): o $LTSCALE do
    # arquivo não vai junto quando o desenho entra como bloco na prancha, e os eixos saíam
    # contínuos (Rodrigo, 03/11/2026)
    doc.header["$LTSCALE"] = 1.0
    with _LER:
        imp = Importer(_fonte(str(BLOCOS), os.path.getmtime(BLOCOS))[0], doc)
        imp.import_blocks([ATIVA, PASSIVA, FRONTAL])
        imp.import_tables("layers")
        imp.finalize()
    return doc


# Os DXF de origem (blocos do escritório e armadura passiva do TQS) eram lidos do disco a cada
# desenho, ~0,7 s de cada clique no editor (Rodrigo, 03/11/2026: «leva alguns segundos para o
# objeto ser desenhado»). Ficam em memória pela data de modificação; o Importer só lê a fonte, e
# o lock evita duas sessões importando da mesma fonte ao mesmo tempo.
_LER = threading.RLock()


@functools.lru_cache(maxsize=16)
def _fonte(caminho: str, mtime: float):
    """Documento ezdxf de um arquivo e o y mínimo do model space (fica guardado)."""
    from estructo.desenho.caixa_ezdxf import bbox

    doc = ezdxf.readfile(caminho)
    caixa = bbox.extents(doc.modelspace(), fast=True)
    return doc, (caixa.extmin.y if caixa.has_data else 0.0)


def _interrupcoes(d: _Des, gabarito, apoios) -> None:
    """Linha de interrupção no pé de cada pilar do gabarito (o pilar continua, desenho
    interrompido; pedido do Rodrigo em 02/11/2026): traço horizontal um pouco além das faces do
    pilar com o "Z" no meio, na ponta de baixo das linhas do pilar."""
    k = d.k
    for x0, w in apoios:
        x1 = x0 + w
        ys = [min(a[1], b[1]) for a, b in gabarito
              if abs(a[0] - b[0]) < 1e-6 and (abs(a[0] - x0) < 0.5 or abs(a[0] - x1) < 0.5)]
        if not ys or min(ys) > -1:
            continue
        y = min(ys)
        e, m = 3 * k, (x0 + x1) / 2
        a, b = min(w / 5, 3 * k), 3 * k
        d.poli([(x0 - e, y), (m - a, y), (m - a / 2, y + b), (m + a / 2, y - b), (m + a, y),
                (x1 + e, y)], "PROT-GABARITO")


def _elevacao(d: _Des, det: pd.DetalheCabos, gabarito, aj: pd.Ajustes, apoios=()) -> None:
    L, h, k = det.comprimento, det.h, d.k
    # gabarito real (armadura passiva) e hachura clara da viga
    hat = d.m.add_hatch(color=254, dxfattribs={"layer": "PROT-HACHURA"})
    hat.rgb = HACHURA_RGB
    hat.paths.add_polyline_path([(0, 0), (L, 0), (L, h), (0, h)], is_closed=True)
    # pilares do gabarito também hachurados (Rodrigo, 02/11/2026): do fundo da viga ao pé
    for x0, w in apoios:
        ys = [min(a[1], b[1]) for a, b in gabarito if abs(a[0] - b[0]) < 1e-6
              and (abs(a[0] - x0) < 0.5 or abs(a[0] - x0 - w) < 0.5)]
        if ys and min(ys) < -1:
            yb = min(ys)
            hat.paths.add_polyline_path([(x0, yb), (x0 + w, yb), (x0 + w, 0), (x0, 0)],
                                        is_closed=True)
    for a, b in gabarito:
        d.linha(a, b, "PROT-GABARITO")
    _interrupcoes(d, gabarito, apoios)

    # cabo médio original do TQS, de face a face, tracejado em cinza claro (referência; pedido do
    # Rodrigo em 02/11/2026), por baixo das camadas
    d.poli([(x, o) for x, o in det.medio if -1e-6 <= x <= L + 1e-6], "PROT-CABO-MEDIO")

    # camadas do feixe (do fim do tubo de uma ancoragem ao da outra)
    for c in det.camadas:
        d.poli(list(c.pontos), "PROT-CABOS")

    # blocos de ancoragem, um por camada; a ativa traz a ponta de 90 cm para o macaco. Os blocos
    # são desenhados para a ativa à esquerda e a passiva à direita; do outro lado, espelhados.
    # Camada sem ancoragem (apagada na janela de detalhamento): só o cabo até a face.
    pontas = {}
    for x, lado, arr in ((0.0, "ini", det.arranjo_inicio), (L, "fim", det.arranjo_fim)):
        tipos = pd.tipos_ancoragem(det, aj, lado)
        pontas[lado] = tipos
        for o, tipo in zip(arr.camadas, tipos):
            if not tipo:
                xt = pd.TUBO if lado == "ini" else L - pd.TUBO
                d.linha((x, o), (xt, o), "PROT-CABOS")
                continue
            nome = ATIVA if tipo == "A" else PASSIVA
            espelho = (nome == ATIVA and lado == "fim") or (nome == PASSIVA and lado == "ini")
            d.m.add_blockref(nome, (x, o), dxfattribs={
                "layer": "PROT-ANCORAGENS", "xscale": -1.0 if espelho else 1.0})

    # eixos numerados com a ordenada média do cabo (automáticos e extras)
    eixos = pd.eixos_finais(det, aj)
    y_txt = h + 55 * k
    y_circ = h + 105 * k
    r = R_EIXO * k
    centros = centros_baloes(det, aj)
    for i, (x, o) in enumerate(eixos, start=1):
        xc = centros[i - 1]
        d.linha((x, -20 * k), (x, h + 30 * k), "PROT-EIXOS", "DASHDOT")
        if xc > x + 0.01:                        # chamada dobrada, como o eixo 08 da V503
            if xc - x < 1.2 * TXT * k:
                # deslocamento pequeno (eixo 08 da V503): dobra alta, texto no eixo
                yd, xt, yt = y_txt + 22 * k, x, y_txt
            else:
                # eixos muito juntos: dobra baixa e o texto da ordenada sobe com o círculo,
                # ao lado da chamada (sem sobrepor os textos dos eixos vizinhos)
                yd, xt, yt = h + 33 * k, xc, (h + 33 * k + y_circ - r) / 2
            d.poli([(x, h + 30 * k), (x, yd), (xc, yd), (xc, y_circ - r)], "PROT-EIXOS")
        else:
            d.linha((x, h + 30 * k), (x, y_circ - r), "PROT-EIXOS", "DASHDOT")
            xt, yt = x, y_txt
        d.m.add_circle((xc, y_circ), r, dxfattribs={"layer": "PROT-EIXOS", "linetype": "CONTINUOUS"})
        d.texto(f"{i:02d}", (xc, y_circ), alt=TXT_EIXO * k)
        d.texto(num(o), (xt - 1.5 * k, yt), rot=90, al=Al.BOTTOM_CENTER,
                outras=[((xt + 3 * k, yt), Al.TOP_CENTER, 90.0)])

    # seções transversais marcadas na elevação (antes das cotas, que desviam dos rótulos)
    for nome, x in aj.secoes:
        for y0, y1, sent in ((-35 * k, -12 * k, -1), (h + 12 * k, h + 35 * k, 1)):
            d.linha((x, y0), (x, y1), "PROT-COTAS")
            yb = y0 if sent < 0 else y1
            d.linha((x, yb), (x + 12 * k, yb), "PROT-COTAS")
            d.texto(nome, (x + 16 * k, yb), al=Al.MIDDLE_LEFT)

    # ordenadas de cada camada nos eixos, cotadas do fundo da viga (D57)
    for x, _ in eixos:
        if x in (0.0, L):
            continue
        ords = sorted({round(c.ordenada(x), 1) for c in det.camadas})
        if len(ords) == 1:
            ords = [dict(eixos)[x]]
        for j, o in enumerate(ords):
            xc = x + 13 * k * j                  # texto (10) + folga: não encosta na linha vizinha
            d.linha((xc, 0), (xc, o), "PROT-COTAS")
            d.tick(xc, o)
            # texto ao lado da linha do eixo, como a ordenada média em cima (antes ficava
            # centrado nela e a linha cortava o texto; Rodrigo, 02/11/2026)
            # sem lugar ao lado (eixos muito juntos): à direita da linha ou mais abaixo, ao longo
            # da linha de chamada que desce até a cadeia
            passo = 0.78 * TXT * k * len(num(o)) + 3 * k
            ops = [((xc + (-1.5 if sx < 0 else 3) * k, -4 * k - n * passo), al_, 90.0)
                   for n in range(3) for sx, al_ in ((-1, Al.BOTTOM_RIGHT), (1, Al.TOP_RIGHT))]
            d.texto(num(o), ops[0][0], rot=90, al=ops[0][1], outras=ops[1:])

    # ordenadas das camadas nas faces, por fora da viga
    for x, lado, arr, ponta in ((0.0, -1, det.arranjo_inicio, "ini"), (L, 1, det.arranjo_fim, "fim")):
        # por fora da face só passam as pontas de 90 cm das ativas: o texto não as cruza
        pontas_90 = [o for o, t in zip(arr.camadas, pontas[ponta]) if t == "A"]
        # a menor ordenada fica mais perto da face (a cota interna): a linha de chamada de uma
        # camada nunca cruza a linha de cota da outra (Rodrigo, 03/11/2026)
        for j, o in enumerate(sorted(arr.camadas)):
            xc = x + lado * (20 + 22 * j) * k
            d.cota_v(xc, 0, o, num(o), x_ref=x, esquerda=lado < 0, evitar=pontas_90)

    # ponta para protensão nas camadas com ancoragem ativa
    for lado, arr, x0, x1 in (("ini", det.arranjo_inicio, -pd.PONTA_ATIVA, 0.0),
                              ("fim", det.arranjo_fim, L, L + pd.PONTA_ATIVA)):
        ativas = [o for o, t in zip(arr.camadas, pontas[lado]) if t == "A"]
        if ativas:
            t = max(ativas)
            d.cota_h(x0, x1, t + 25 * k, num(pd.PONTA_ATIVA), y_ref=t)

    # cadeia de cotas embaixo e comprimento total
    xs = [x for x, _ in eixos]
    y1, y2 = -75 * k, -105 * k
    for a, b in zip(xs, xs[1:]):
        d.cota_h(a, b, y1, num(b - a))
    for x in xs:
        # linha de chamada do eixo até a cadeia (Rodrigo, 02/11/2026): continua a linha do eixo
        # (que para em -20) passando ao lado dos textos das ordenadas
        d.linha((x, y1 - 4 * k), (x, -20 * k), "PROT-COTAS")
    d.cota_h(0, L, y2, num(L))
    for x in (0, L):
        d.linha((x, y2), (x, y1), "PROT-COTAS")

    for c in aj.cotas:
        d.cota_alinhada(c)

    for i, t in enumerate(OBSERVACAO):
        d.texto(t, (0, -140 * k - i * 1.6 * TXT * k), al=Al.LEFT)


def _corte(d: _Des, x0: float, y0: float, bw: float, h: float,
           placas: list[tuple[float, float]], deitada: bool, titulo: str,
           blocos: bool = True, feixe: bool = False, secao=None) -> None:
    """Corte da viga com as placas (bloco em vista frontal) ou as cordoalhas (círculos) e as
    cotas, ampliado CORTE vezes."""
    s, k = CORTE, d.k
    d.poli([(x0, y0), (x0 + bw * s, y0), (x0 + bw * s, y0 + h * s), (x0, y0 + h * s)],
           "PROT-GABARITO", fechada=True)
    if secao is not None:
        # projeção da armadura passiva do TQS (Rodrigo, 02/11/2026): estribo e barras
        # longitudinais do corte do TQS, em cinza, por baixo das placas e cordoalhas
        for pol in secao.estribos:
            d.poli([(x0 + z * s, y0 + y * s) for z, y in pol], "PROT-ARM-PASSIVA")
        for z, y, r in secao.barras:
            c = (x0 + z * s, y0 + y * s)
            d.m.add_circle(c, r * s, dxfattribs={"layer": "PROT-ARM-PASSIVA"})   # sem hachura
    for z, o in placas:
        if blocos:              # bloco da placa em vista frontal (desenhado em 2x)
            d.m.add_blockref(FRONTAL, (x0 + z * s, y0 + o * s), dxfattribs={
                "layer": "PROT-ANCORAGENS", "xscale": s / 2, "yscale": s / 2,
                "rotation": 90.0 if deitada else 0.0})
        else:                   # cordoalha engraxada: Ø 12,7 mm com a capa (1,5 cm), no tamanho
            # real para os círculos do feixe encostarem sem sobrepor (Rodrigo, 03/11/2026)
            d.m.add_circle((x0 + z * s, y0 + o * s), pd.D_CORDOALHA / 2 * s,
                           dxfattribs={"layer": "PROT-CABOS"})
    for i, t in enumerate(titulo.split("\n")):
        d.texto(t, (x0 - 10 * k, y0 + h * s + 70 * k - i * 1.7 * 12 * k), alt=12 * k,
                al=Al.LEFT)

    if feixe:
        # cordoalhas juntas em feixe: cota só do centro de cada feixe ao fundo, e bw e h
        cy = sum(o for _, o in placas) / len(placas)
        xv = x0 + bw * s + 20 * k
        d.cota_v(xv, y0, y0 + cy * s, num(cy), x_ref=x0 + bw * s, esquerda=False)
        d.cota_v(xv, y0 + cy * s, y0 + h * s, num(h - cy), x_ref=x0 + bw * s, esquerda=False)
        d.cota_v(xv + 25 * k, y0, y0 + h * s, num(h), esquerda=False)
        _chamadas_topo_fundo(d, x0 + bw * s, xv + 25 * k, y0, y0 + h * s)

    # horizontais: borda, entre eixos (de placa ou de feixe), borda e bw
    zs = sorted({round(z, 2) for z, _ in placas})
    if feixe:               # centro de cada feixe: cordoalhas a menos de 2,5 cm entre si
        grupos = [[zs[0]]]
        for z in zs[1:]:
            if z - grupos[-1][-1] < 2.5:
                grupos[-1].append(z)
            else:
                grupos.append([z])
        zs = [round(sum(g) / len(g), 2) for g in grupos]
    marcas = [0.0] + zs + [bw]
    yh = y0 - 20 * k
    trechos = list(zip(marcas, marcas[1:]))
    for i, (a, b) in enumerate(trechos):
        xa, xb = x0 + a * s, x0 + b * s
        if (b - a) * s >= 3 * TXT * k or len(trechos) == 1:
            d.cota_h(xa, xb, yh, num(b - a), y_ref=y0)
            continue
        # trecho curto: texto por fora (bordas) ou centrado acima (miolo), como na prancha
        d.cota_h(xa, xb, yh, "", y_ref=y0)
        if i == 0:
            d.texto(num(b - a), (xa - 5 * k, yh), al=Al.MIDDLE_RIGHT)
        elif i == len(trechos) - 1:
            d.texto(num(b - a), (xb + 5 * k, yh), al=Al.MIDDLE_LEFT)
        else:
            d.texto(num(b - a), ((xa + xb) / 2, yh + 2.5 * k), al=Al.BOTTOM_CENTER)
    d.cota_h(x0, x0 + bw * s, yh - 25 * k, num(bw), y_ref=yh)
    if feixe:
        return

    # verticais: fundo, entre camadas, topo e h
    cam = sorted({round(o, 1) for _, o in placas})
    marcas = [0.0] + cam + [h]
    xv = x0 + bw * s + 20 * k
    for a, b in zip(marcas, marcas[1:]):
        if b - a > 1e-6:
            d.cota_v(xv, y0 + a * s, y0 + b * s, num(b - a), x_ref=x0 + bw * s, esquerda=False)
    d.cota_v(xv + 25 * k, y0, y0 + h * s, num(h), esquerda=False)
    _chamadas_topo_fundo(d, x0 + bw * s, xv + 25 * k, y0, y0 + h * s)


def _chamadas_topo_fundo(d: _Des, x_face: float, x_total: float, y_fundo: float,
                         y_topo: float) -> None:
    """Linhas de chamada do topo e do fundo da seção até a cota total (Rodrigo, 02/11/2026)."""
    for y in (y_fundo, y_topo):
        d.linha((x_face, y), (x_total + 2 * d.k, y), "PROT-COTAS")


def _passiva(doc, viga, y_livre: float, folga: float) -> None:
    """Desenho da armadura passiva do TQS, sem mudança (camadas e cores do TQS), acima da
    elevação dos cabos e alinhado com ela, como na prancha 006: vira o bloco PROT-PASSIVA-<viga>
    com base na face inicial e no fundo da viga, inserido em x = 0, com o ponto mais baixo do
    desenho ``folga`` acima de ``y_livre``."""
    with _LER:
        fonte, y0 = _fonte(viga.caminho, os.path.getmtime(viga.caminho))
        nome = f"PROT-PASSIVA-{viga.nome}"
        blk = doc.blocks.new(nome, base_point=(viga.origem[0], viga.origem[1]))
        imp = Importer(fonte, doc)
        imp.import_entities(fonte.modelspace(), blk)
        imp.finalize()
    ymin = y0 - viga.origem[1]
    doc.modelspace().add_blockref(nome, (0, y_livre + folga - ymin),
                                  dxfattribs={"layer": "PROT-PASSIVA"})


def centros_baloes(det: pd.DetalheCabos, aj: pd.Ajustes) -> list[float]:
    """x do centro do balão de cada eixo, todos na mesma altura (alinhados). Automático: no
    eixo, ou deslocado para não encostar no anterior; o engenheiro pode arrastar o balão na
    horizontal (``aj.baloes``: x do eixo -> deslocamento em cm; Rodrigo, 05/11/2026) e a
    chamada dobra até ele."""
    r = R_EIXO * aj.escala / 50.0
    manuais = {round(float(x), 1): float(dx) for x, dx in (getattr(aj, "baloes", None) or {}).items()}
    out, xc_ant = [], -1e9
    for x, _ in pd.eixos_finais(det, aj):
        dx = next((v for xm, v in manuais.items() if abs(xm - x) < 0.5), None)
        xc = x + dx if dx is not None else max(x, xc_ant + 2.6 * r)
        out.append(xc)
        xc_ant = xc
    return out


def desenhar(det: pd.DetalheCabos, gabarito, apoios=(), titulo: str = "",
             ajustes: pd.Ajustes | None = None, passiva=None, secao=None) -> bytes:
    """DXF (bytes) de ``documento``."""
    return escrever(documento(det, gabarito, apoios, titulo, ajustes, passiva, secao))


def chave_texto(e) -> str:
    """Identidade de um TEXT do desenho para a edição na tela: camada e ponto de inserção (o de
    alinhamento quando o texto é alinhado), que não mudam com o conteúdo."""
    al = e.dxf.get("halign", 0) or e.dxf.get("valign", 0)
    p = e.dxf.align_point if al and e.dxf.hasattr("align_point") else e.dxf.insert
    return f"{e.dxf.get('layer', '0')}|{p.x:.1f}|{p.y:.1f}"


def escrever(doc) -> bytes:
    """Bytes do DXF de um documento ezdxf."""
    buf = io.StringIO()
    doc.write(buf)
    return buf.getvalue().encode("utf-8")


def documento(det: pd.DetalheCabos, gabarito, apoios=(), titulo: str = "",
              ajustes: pd.Ajustes | None = None, passiva=None, secao=None):
    """DXF da elevação dos cabos, do corte das ancoragens e das seções pedidas de uma viga.

    ``passiva``: a ``VigaPassivaTQS`` cujo desenho vai acima da elevação, alinhado (None: sem).
    ``secao``: a ``SecaoPassiva`` do TQS, projetada nas vistas frontais e nas seções."""
    aj = ajustes or pd.Ajustes()
    doc = _novo()
    d = _Des(doc.modelspace(), aj.escala)
    k = d.k
    _elevacao(d, det, gabarito, aj, apoios)
    tit = aj.titulo_completo(titulo)
    if tit:
        d.texto(tit, (0, det.h + 160 * k), alt=20 * k, al=Al.LEFT)
        d.texto(f"ESC. 1:{aj.escala}", (0, det.h + 140 * k), al=Al.LEFT)

    # corte das ancoragens: um só quando as duas faces são iguais
    ti = [t for t in pd.tipos_ancoragem(det, aj, "ini") if t]
    tf = [t for t in pd.tipos_ancoragem(det, aj, "fim") if t]
    nome_i = "/".join(NOMES_ANC[t] for t in dict.fromkeys(ti)) or NOMES_ANC[""]
    nome_f = "/".join(NOMES_ANC[t] for t in dict.fromkeys(tf)) or NOMES_ANC[""]
    ai, af = det.arranjo_inicio, det.arranjo_fim
    x0 = det.comprimento + 230 * k
    passo = det.bw * CORTE + 220 * k
    if ai.placas == af.placas:
        if nome_i == nome_f:
            tit_c = nome_i
        elif "/" not in nome_i + nome_f:
            tit_c = f"{nome_i}/\n{nome_f}"            # ANC. ATIVA/ ANC. PASSIVA (prancha)
        else:
            tit_c = f"INÍCIO: {nome_i}\nFIM: {nome_f}"
        _corte(d, x0, 0, det.bw, det.h, ai.placas, ai.deitada, tit_c, secao=secao)
        x0 += passo
    else:
        # placas diferentes nas duas faces: uma vista frontal para cada (Rodrigo, 02/11/2026);
        # com o mesmo tipo nas duas, o título diz qual face
        ti_c, tf_c = nome_i, nome_f
        if nome_i == nome_f:
            ti_c, tf_c = f"{nome_i}\n(INÍCIO)", f"{nome_f}\n(FIM)"
        _corte(d, x0, 0, det.bw, det.h, ai.placas, ai.deitada, ti_c, secao=secao)
        x0 += passo
        _corte(d, x0, 0, det.bw, det.h, af.placas, af.deitada, tf_c, secao=secao)
        x0 += passo

    # seções transversais em qualquer posição: cordoalhas na posição da camada ali
    for nome, x in aj.secoes:
        pos = pd.secao_em(det, x)
        juntas = max(o for _, o in pos) - min(o for _, o in pos) < 4 * pd.D_CORDOALHA
        _corte(d, x0, 0, det.bw, det.h, pos, False,
               f"SEÇÃO {nome}-{nome}\n(x = {num(x)})", blocos=False, feixe=juntas,
               secao=secao)
        x0 += passo

    if passiva is not None:
        from estructo.desenho.caixa_ezdxf import bbox
        topo = bbox.extents(doc.modelspace(), fast=True).extmax.y
        _passiva(doc, passiva, topo, 60 * k)

    for e in doc.modelspace().query("TEXT"):          # textos editados na tela
        novo = aj.textos.get(chave_texto(e))
        if novo is not None:
            e.dxf.text = novo
    for e in doc.modelspace():
        tipo = e.dxf.get("linetype", "BYLAYER").upper()
        camada = e.dxf.get("layer", "0")
        if tipo in ("DASHDOT", "DASHED") or (tipo == "BYLAYER" and camada in
                                              ("PROT-EIXOS", "PROT-CABO-MEDIO")):
            e.dxf.ltscale = LTSCALE * k
    return doc


def svg(dados_dxf: bytes) -> str:
    """Prévia do DXF em SVG (fundo branco) para a janela de detalhamento."""
    from ezdxf.addons.drawing import Frontend, RenderContext, layout
    from ezdxf.addons.drawing import svg as svgb
    from ezdxf.addons.drawing.config import BackgroundPolicy, ColorPolicy, Configuration

    from estructo.desenho.fonte_romans import registrar_no_ezdxf
    registrar_no_ezdxf()

    doc = ezdxf.read(io.StringIO(dados_dxf.decode("utf-8")))
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE,
                        color_policy=ColorPolicy.COLOR, min_lineweight=0.25)
    back = svgb.SVGBackend()
    Frontend(RenderContext(doc), back, config=cfg).draw_layout(doc.modelspace())
    txt = back.get_string(layout.Page(0, 0, layout.Units.mm, margins=layout.Margins.all(4)))
    # sem tamanho fixo em mm: ocupa a largura do cartão, na proporção do desenho
    txt = re.sub(r'<svg([^>]*?) width="[^"]*" height="[^"]*"',
                 r'<svg\1 width="100%" style="height:auto"', txt, count=1)
    return txt[txt.index("<svg"):]
