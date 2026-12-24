"""PS.5d: plantas de armação do fundo da piscina, detalhado como laje (pedido do Eng. Rodrigo, 28/11/2026 15h48
Cuiabá: «A laje de fundo é detalhada como laje»). Sem Qt.

O fundo segue as regras da planta de lajes maciças (`laje_desenho`, arranjo do TQS L_3_14/L_3_15):

- uma planta por face: «Armadura positiva» (malha inferior, a do solo) e «Armadura negativa» (malha superior, a da
  água), documentos «armadura_laje» que vão para a pasta Lajes;
- a forma ao fundo: o contorno do fundo e as paredes da piscina em planta (como as vigas da planta de lajes), com o
  título «PA1.1 20/145» (espessura/altura, cm) do lado de fora; o nome do fundo e a espessura «LF1 h=25» no centro;
- uma barra representativa por direção, na posição real, com as dobras do U rebatidas na planta (positiva: U para cima
  na barra horizontal e para a esquerda na vertical; negativa ao contrário);
- a faixa de distribuição cruzando a barra, de borda a borda menos o cobrimento (a mesma largura que conta as barras
  em `piscinas.armacao`), com a seta aberta e a largura «(L)»; a chamada «28 N1 ø16 C/17.5 C=462» ao longo da barra;
- sem tabela, resumo ou notas no detalhe (a tabela sai na prancha, como a de lajes).

As marcas são as da piscina (`piscinas.armacao`): o N1 dos cortes é o N1 das plantas. Coordenadas: as do modelo (m).
"""
from __future__ import annotations

import copy
import itertools
import math

from estructo.aplicacoes import laje_desenho as ld
from estructo.aplicacoes.laje_desenho import (
    ESCALA_MM,
    ESPACO_TITULO_MM,
    N_ESCALA,
    N_FERRO,
    N_FORMA,
    N_NOME,
    N_ROTULO,
    N_TITULO,
    NOME_MM,
    ROTULO_MM,
    TITULO_MM,
)
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fd
from estructo.desenho.cotas import largura_do_texto_mm
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import Ferro
from estructo.desenho.ferros import aco_da_bitola
from estructo.piscinas import armacao as ar

ESCALA_PADRAO = 25            # todo o detalhamento da piscina em 1:25 (pedido de 28/11/2026 17h11 Cuiabá)
ESCALAS_ACEITAS = (20, 25, 50, 75, 100)
FACES = (("inferior", "Armadura positiva"), ("superior", "Armadura negativa"))
NIVEIS = ((N_FORMA, "Paredes e contorno do fundo"), (N_FERRO, "Armaduras"), (N_NOME, "Nome do fundo"),
          (N_TITULO, "Título"), (N_ESCALA, "Escala do título"), (N_ROTULO, "Títulos das paredes"))
ACOS = {"CA-50": "50A", "CA-60": "60A"}
# onde a barra representativa e a faixa ficam no fundo (fração do vão), como as duas direções da planta de lajes:
# a barra em x a 30 % da altura e a faixa dela a 20 % do trecho reto; a barra em y a 70 % da largura, a faixa a 80 %
POS_BARRA = {"a": 0.30, "b": 0.70}
POS_FAIXA = {"a": 0.20, "b": 0.80}
ARRANJOS_MAX = 400               # arranjos tentados numa planta: um fundo pequeno pode não ter nenhum livre
AFASTA_ROTULO_MM = 1.5          # papel livre entre o contorno do fundo e o título da parede


def _espacamento(tr: ar.Trecho) -> float:
    return float(tr.barra.split("c/")[1]) / 100.0


def _ferro(arm: ar.ArmacaoPiscina, pos: ar.PosicaoPiscina, tr: ar.Trecho, caixa: tuple,
           pos_barra: dict = POS_BARRA, pos_faixa: dict = POS_FAIXA, apoios: tuple | None = None) -> Ferro:
    """A barra representativa do trecho (face e direção do fundo) com as dobras rebatidas e a faixa cruzando. A barra
    vai até `apoios` (`armacao.caixa_de_armacao`, a face de lá da parede de apoio); a faixa cobre a laje (`caixa`)."""
    x0, y0, x1, y1 = caixa
    e0, f0, e1, f1 = apoios or caixa
    cs = arm.cobrimento_solo
    dobra = pos.pernas[0] / 100.0 if len(pos.pernas) > 1 else 0.0        # reta: a tampa fina do reservatório
    positiva = tr.rotulo == "inferior"
    if tr.direcao == "a":                                  # paralela a x
        y = y0 + pos_barra["a"] * (y1 - y0)
        xa, xb = e0 + cs, e1 - cs
        sg = 1.0 if positiva else -1.0
        pts = [(xa, y + sg * dobra), (xa, y), (xb, y), (xb, y + sg * dobra)]
        u = x0 + cs + pos_faixa["a"] * (x1 - x0 - 2 * cs)
        ini, fim = (u, y0 + cs), (u, y1 - cs)
    else:                                                  # paralela a y
        x = x0 + pos_barra["b"] * (x1 - x0)
        ya, yb = f0 + cs, f1 - cs
        sg = -1.0 if positiva else 1.0
        pts = [(x + sg * dobra, ya), (x, ya), (x, yb), (x + sg * dobra, yb)]
        u = y0 + cs + pos_faixa["b"] * (y1 - y0 - 2 * cs)
        ini, fim = (x0 + cs, u), (x1 - cs, u)
    if dobra == 0.0:
        pts = pts[1:3]
    return Ferro(pontos=pts, bitola=pos.diametro,
                 aco=aco_da_bitola(pos.diametro, ACOS.get(arm.aco, "50A")), marca=int(pos.nome[1:]),
                 faixa=[ini, fim, _espacamento(tr), tr.quantidade], tipo="generico", comprimento_cm=pos.comprimento,
                 arcos=None if pos.diametro >= ld.BITOLA_COM_ARCO else [])


def _texto(nivel, texto, ponto, altura_mm, angulo=0.0):
    return ld._texto(nivel, texto, ponto, altura_mm, angulo)


def _forma(objetos: list, calc, lj, mm: float) -> None:
    """O contorno do fundo e as paredes em planta, com os títulos delas do lado de fora da piscina."""
    objetos.append(dd.ObjetoDesenho(nivel=N_FORMA, primitiva=Primitiva(
        "Polilinha", [tuple(p) for p in lj.contorno], fechada=True)))
    cx = sum(p[0] for p in lj.contorno) / len(lj.contorno)
    cy = sum(p[1] for p in lj.contorno) / len(lj.contorno)
    x0, y0, x1, y1 = ar._caixa(lj.contorno)
    for p in calc.entrada.paredes:
        (xa, ya), (xb, yb) = p.p0, p.p1
        L = ((xb - xa) ** 2 + (yb - ya) ** 2) ** 0.5
        if L < 1e-9:
            continue
        ux, uy = (xb - xa) / L, (yb - ya) / L
        nx, ny = -uy, ux
        e = p.espessura / 2
        # só as paredes em volta deste fundo (com prainha, as do outro fundo ficam na planta dele)
        # (a linha média corre ao longo do fundo, com a face encostada nele ou dentro; a parede só encostada pela
        # ponta, como a do outro fundo na mesma linha, fica de fora)
        if abs(ux) >= abs(uy):
            ao_longo = min(max(xa, xb), x1) - max(min(xa, xb), x0)
            perto = y0 - e - 1e-6 <= ya <= y1 + e + 1e-6
        else:
            ao_longo = min(max(ya, yb), y1) - max(min(ya, yb), y0)
            perto = x0 - e - 1e-6 <= xa <= x1 + e + 1e-6
        if ao_longo <= e + 1e-3 or not perto:
            continue
        # de face externa a face externa nos cantos (a parede do canto cobre a ponta da outra)
        a = (xa - ux * e, ya - uy * e)
        b = (xb + ux * e, yb + uy * e)
        objetos.append(dd.ObjetoDesenho(nivel=N_FORMA, primitiva=Primitiva("Polilinha", [
            (a[0] + nx * e, a[1] + ny * e), (b[0] + nx * e, b[1] + ny * e),
            (b[0] - nx * e, b[1] - ny * e), (a[0] - nx * e, a[1] - ny * e)], fechada=True)))
        # título «PA1.1 20/145» do lado de fora da piscina, além do contorno do fundo (o texto não passa sobre as linhas
        # da forma, regra de desenho técnico), paralelo à parede e lido da esquerda para a direita ou de baixo
        mx, my = (xa + xb) / 2, (ya + yb) / 2
        lp = ar._laje_da_parede(calc.entrada, p)          # a laje em que a parede nasce (prainha: a mais baixa)
        altura = round((p.z_topo - (lp.z_topo - lp.espessura)) * 100)
        rot = f"{p.nome} {round(p.espessura * 100):d}/{altura:d}"
        w = largura_do_texto_mm(rot, ROTULO_MM) * mm
        folga = AFASTA_ROTULO_MM * mm
        if abs(ux) >= abs(uy):                           # horizontal: acima da de cima, abaixo da de baixo
            if y0 + 3 * e < my < y1 - 3 * e:             # a divisória do reservatório: o título em cima dela
                y = my + e + folga
            elif my >= cy:
                y = max(y1, my + e) + folga
            else:
                y = min(y0, my - e) - folga - ROTULO_MM * mm
            objetos.append(_texto(N_ROTULO, rot, (mx - w / 2, y), ROTULO_MM))
            objetos[-1].fora = (0.0, 1.0 if my >= cy else -1.0)
            if y0 + 3 * e < my < y1 - 3 * e:
                objetos[-1].corre = (0, min(xa, xb), max(xa, xb), w)
        else:                                            # vertical: girado 90°, à direita da da direita e à esquerda
            if x0 + 3 * e < mx < x1 - 3 * e:
                x = mx - e - folga
            elif mx >= cx:
                x = max(x1, mx + e) + folga + ROTULO_MM * mm
            else:
                x = min(x0, mx - e) - folga
            objetos.append(_texto(N_ROTULO, rot, (x, my - w / 2), ROTULO_MM, angulo=math.pi / 2))
            objetos[-1].fora = (1.0 if mx >= cx else -1.0, 0.0)
            if x0 + 3 * e < mx < x1 - 3 * e:
                objetos[-1].corre = (1, min(ya, yb), max(ya, yb), w)


def _arranjos(com_aberturas: bool = False):
    """Os arranjos tentados, o padrão primeiro. Com aberturas a evitar, as faixas têm mais lugares."""
    faixas_b, faixas_a = ((0.80, 0.70, 0.30, 0.20), (0.20, 0.30, 0.70, 0.80)) if com_aberturas else (
        (0.80, 0.50, 0.20), (0.20, 0.50, 0.80))
    yield POS_BARRA, POS_FAIXA, (0.5, 0.5)
    nomes = ((0.5, 0.5), (0.3, 0.7), (0.3, 0.5), (0.5, 0.7))
    if com_aberturas:                         # quatro células: o centro é o cruzamento das divisórias
        nomes = ((0.5, 0.5), (0.18, 0.44), (0.3, 0.66), (0.7, 0.66), (0.25, 0.72), (0.62, 0.62))
    for fn in nomes:
        for b in (0.70, 0.80, 0.60, 0.85) + ((0.55,) if com_aberturas else ()):
            for a in (0.30, 0.20, 0.40) + ((0.62,) if com_aberturas else ()):
                for fb in faixas_b:
                    for fa in faixas_a:
                        yield {"a": a, "b": b}, {"a": fa, "b": fb}, fn


def _caixas_de_texto(objetos: list, escala: int, mm: float) -> list:
    """(dono, x0, y0, x1, y1) de cada texto (m), a partir do ponto de inserção e do ângulo: o canto
    inferior esquerdo nos textos da planta, o meio da base nos do ferro (`ferro_desenho`)."""
    saida = []

    def caixa(dono, t, no_meio=False):
        (x, y), h = t.pontos[0], t.altura_texto * mm
        w = largura_do_texto_mm(t.texto, t.altura_texto) * mm
        if no_meio:
            x, y = x - math.cos(t.angulo) * w / 2, y - math.sin(t.angulo) * w / 2
        if abs(t.angulo) < 1e-9:
            saida.append((dono, x, y, x + w, y + h))
        elif abs(abs(t.angulo) - math.pi / 2) < 1e-6:      # 90°: sobe a partir do ponto, as letras para −x
            saida.append((dono, x - h, y, x, y + w))
        else:                                              # inclinado (diagonal da abertura): em pedaços quadrados
            c, s = math.cos(t.angulo), math.sin(t.angulo)
            n = max(1, round(w / h))
            for i in range(n):
                xm, ym = x + c * (i + 0.5) * w / n - s * h / 2, y + s * (i + 0.5) * w / n + c * h / 2
                saida.append((dono, xm - 0.6 * h, ym - 0.6 * h, xm + 0.6 * h, ym + 0.6 * h))
    for k, o in enumerate(objetos):
        if o.anotacao is not None:
            caixa(k, o.anotacao)
        elif o.ferro is not None:
            for t in fd.representacao(o.ferro, escala, formato=fd.FORMATO_LAJE).textos:
                caixa(k, t, no_meio=True)
    return saida


def _afastar_titulos_das_paredes(objetos: list, escala: int, mm: float) -> None:
    """O título da parede («PA1.1 20/145») que encosta num texto de ferro (a dobra rebatida perto da borda, a chamada)
    se afasta para fora da piscina, de meio em meio milímetro de papel, até ficar livre (regra de textos afastados)."""
    for k, o in enumerate(objetos):
        fora = getattr(o, "fora", None)
        if o.anotacao is None or fora is None:
            continue
        for _ in range(40):
            cx = _caixas_de_texto(objetos, escala, mm)
            minha = [c for c in cx if c[0] == k]
            f = 0.5 * mm
            if not any(d != k and a0 - f < c1 and c0 - f < a1 and b0 - f < d1 and d0 - f < b1
                       for _k, a0, b0, a1, b1 in minha for d, c0, d0, c1, d1 in cx):
                break
            (x, y) = o.anotacao.pontos[0]
            o.anotacao.pontos[0] = (x + fora[0] * 0.5 * mm, y + fora[1] * 0.5 * mm)


def _linhas_da_planta(objetos: list) -> list:
    """Os trechos retos das barras, das faixas e das formas."""
    linhas = [q for o in objetos if o.ferro is not None for q in
              (*itertools.pairwise(o.ferro.pontos), *([o.ferro.faixa[:2]] if o.ferro.faixa else []))]
    return linhas + [q for o in objetos if o.primitiva is not None for q in
                     itertools.pairwise([*o.primitiva.pontos, *(o.primitiva.pontos[:1] if o.primitiva.fechada else [])])]


def _afastar_nome_das_linhas(objetos: list, contorno, escala: int, mm: float) -> None:
    """RS.5: o nome da laje do reservatório e o «h=» vão juntos ao lugar livre mais perto, sem tocar linha nem texto."""
    nomes = [k for k, o in enumerate(objetos) if o.anotacao is not None and o.nivel == N_NOME]
    cx = _caixas_de_texto(objetos, escala, mm)
    meus, outros = [c[1:] for c in cx if c[0] in nomes], [c[1:] for c in cx if c[0] not in nomes]
    linhas, f = _linhas_da_planta(objetos), 1.0 * mm
    a0, b0 = min(c[0] for c in meus) - f, min(c[1] for c in meus) - f
    a1, b1 = max(c[2] for c in meus) + f, max(c[3] for c in meus) + f
    obstaculos = outros + [(min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1])) for p, q in linhas]
    x0, y0, x1, y1 = ar._caixa(contorno)
    passo = 2.0 * mm
    lugares = sorted(((i * passo, j * passo) for i in range(-int((a0 - x0) / passo), int((x1 - a1) / passo) + 1)
                      for j in range(-int((b0 - y0) / passo), int((y1 - b1) / passo) + 1)), key=lambda v: math.hypot(*v))
    for dx, dy in lugares:
        if not any(a0 + dx < c1 and c0 < a1 + dx and b0 + dy < d1 and d0 < b1 + dy for c0, d0, c1, d1 in obstaculos):
            for k in nomes:
                t = objetos[k].anotacao
                t.pontos[0] = (t.pontos[0][0] + dx, t.pontos[0][1] + dy)
            return


def _acomodar_titulos_das_divisorias(objetos: list, escala: int, mm: float) -> None:
    """O título da divisória do reservatório corre ao longo dela até o lugar em que não toca texto nem linha."""
    linhas = _linhas_da_planta(objetos)
    f = 0.5 * mm
    for k, o in enumerate(objetos):
        if getattr(o, "corre", None) is None:
            continue
        i, lo, hi, w = o.corre
        melhor = None
        for fr in (0.5, 0.35, 0.65, 0.25, 0.75, 0.15, 0.85, 0.45, 0.55):
            v = lo + fr * (hi - lo) - w / 2
            if v < lo or v + w > hi:
                continue
            p = list(o.anotacao.pontos[0])
            p[i] = v
            o.anotacao.pontos[0] = tuple(p)
            cx = _caixas_de_texto(objetos, escala, mm)
            _k, a0, b0, a1, b1 = next(c for c in cx if c[0] == k)
            n = sum(1 for d, c0, d0, c1, d1 in cx if d != k and a0 - f < c1 and c0 - f < a1 and b0 - f < d1 and d0 - f < b1)
            n += sum(1 for (xa, ya), (xb, yb) in linhas if min(xa, xb) < a1 and max(xa, xb) > a0 and min(ya, yb) < b1
                     and max(ya, yb) > b0)
            if melhor is None or n < melhor[0]:
                melhor = (n, tuple(p))
        if melhor is not None:
            o.anotacao.pontos[0] = melhor[1]
        o.fora = None


def _colisoes(objetos: list, escala: int, mm: float, sem_titulos: bool = False) -> int:
    """Quantos pares de textos de donos diferentes se tocam (com 0,5 mm de papel de folga). `sem_titulos`: sem os
    títulos das paredes, que se afastam depois (`_afastar_titulos_das_paredes`)."""
    cx = _caixas_de_texto(objetos, escala, mm)
    if sem_titulos:
        cx = [c for c in cx if getattr(objetos[c[0]], "fora", None) is None]
    f = 0.5 * mm
    n = 0
    for i, (da, a0, b0, a1, b1) in enumerate(cx):
        for db, c0, d0, c1, d1 in cx[i + 1:]:
            if da != db and a0 - f < c1 and c0 - f < a1 and b0 - f < d1 and d0 - f < b1:
                n += 1
    return n


def _textos_na_faixa(objetos: list, escala: int, mm: float) -> int:
    """Quantos textos ficam em cima da linha de uma faixa que corre ao longo deles."""
    cx, n = _caixas_de_texto(objetos, escala, mm), 0
    for k, o in enumerate(objetos):
        if o.ferro is None or not o.ferro.faixa:
            continue
        i = 0 if abs(o.ferro.faixa[0][1] - o.ferro.faixa[1][1]) < 1e-9 else 1
        v = o.ferro.faixa[0][1 - i]
        n += sum(1 for d, *c in cx if d != k and c[3 - i] - c[1 - i] < c[2 + i] - c[i] and c[1 - i] < v < c[3 - i])
    return n


def _nome_na_parede(objetos: list, calc, lj, escala: int, mm: float, evitar: tuple = ()) -> int:
    """1 quando o nome da laje cai sobre uma parede do meio dela (a divisória do reservatório) ou uma abertura."""
    nomes = {k for k, o in enumerate(objetos) if o.anotacao is not None and o.nivel == N_NOME}
    caixas = [c[1:] for c in _caixas_de_texto(objetos, escala, mm) if c[0] in nomes]
    if any(c[0] < w[2] and c[2] > w[0] and c[1] < w[3] and c[3] > w[1] for c in caixas for w in evitar):
        return 1
    x0, y0, x1, y1 = ar._caixa(lj.contorno)
    for p in calc.entrada.paredes:
        e = p.espessura / 2
        a, b = sorted((p.p0[0], p.p1[0])), sorted((p.p0[1], p.p1[1]))
        w = (a[0] - e, b[0] - e, a[1] + e, b[1] + e)
        if (x0 + 3 * e < w[0] and w[2] < x1 - 3 * e) or (y0 + 3 * e < w[1] and w[3] < y1 - 3 * e):
            if any(c[0] < w[2] and c[2] > w[0] and c[1] < w[3] and c[3] > w[1] for c in caixas):
                return 1
    return 0


def _cruzamentos(objetos: list, caixas: tuple) -> int:
    """Quantas vezes as barras representativas e as faixas passam por cima das caixas a evitar (aberturas)."""
    n = 0
    for o in objetos:
        if o.ferro is None or not o.ferro.faixa:
            continue
        reta = max(itertools.pairwise(o.ferro.pontos), key=lambda q: math.dist(*q))
        for (xa, ya), (xb, yb) in (reta, o.ferro.faixa[:2]):
            n += sum(1 for x0, y0, x1, y1 in caixas if min(xa, xb) < x1 and max(xa, xb) > x0 and min(ya, yb) < y1
                     and max(ya, yb) > y0)
    return n


def documento(calc, face: str, escala: int = ESCALA_PADRAO, arm: ar.ArmacaoPiscina | None = None,
              laje: str | None = None, lj=None, extras: list | None = None, evitar: tuple = (),
              tipo: str = "PISCINA") -> dd.DocumentoDesenho | None:
    """A planta `face` ("inferior" = positiva, "superior" = negativa) do fundo `laje` da piscina (nome; None = o
    primeiro apoiado no solo); None sem barras na face. Com prainha ou desnível, cada laje do fundo tem as suas.

    RS.2 (reservatório): `lj` é a própria laje (o fundo ou a tampa), `extras` os objetos do reforço das aberturas,
    `evitar` as caixas (x0, y0, x1, y1) que a barra representativa e a faixa não cruzam e `tipo` o nome no título."""
    if escala not in ESCALAS_ACEITAS:
        raise ValueError("escala da planta do fundo deve ser 1:20, 1:25, 1:50, 1:75 ou 1:100")
    arm = arm or ar.armar(calc)
    mm = escala / 1000.0
    if lj is None:
        lj = next(lj for lj in calc.entrada.lajes if lj.apoiada_no_solo and laje in (None, lj.nome))
    caixa = ar._caixa(lj.contorno)
    apoios = ar.caixa_de_armacao(calc.entrada, lj)
    trechos = [(pos, tr) for pos in arm.posicoes if pos.parte == "fundo" for tr in pos.trechos
               if tr.superficie == lj.nome and tr.rotulo == face and tr.corte is None]
    if not trechos:
        return None
    x0, y0, x1, y1 = caixa
    nome_laje = lj.nome
    larg = largura_do_texto_mm(nome_laje, NOME_MM) * mm

    def montar(pb: dict, pfx: dict, fn: tuple) -> list:
        objetos: list = []
        _forma(objetos, calc, lj, mm)
        base = (x0 + fn[0] * (x1 - x0) - larg / 2, y0 + fn[1] * (y1 - y0))
        objetos.append(_texto(N_NOME, nome_laje, base, NOME_MM))
        objetos.append(_texto(N_NOME, f"h={round(lj.espessura * 100):d}", (base[0], base[1] - 1.6 * NOME_MM * mm),
                              ld.DIM_MM))
        for pos, tr in sorted(trechos, key=lambda q: q[1].direcao):
            objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=_ferro(arm, pos, tr, caixa, pb, pfx, apoios)))
        ferros = [o.ferro for o in objetos if o.ferro is not None]
        ld._centrar_chamadas_longas(ferros, mm)
        ld._afastar_textos_das_faixas(ferros, mm)
        ld._centrar_chamadas_no_ferro(ferros, mm)
        return objetos + copy.deepcopy(extras or [])

    # o arranjo padrão (barras a 30 % e 70 %, faixas a 20 % e 80 %, nome no centro); num fundo pequeno (prainha), em
    # que os textos se encostam, as barras, as faixas e o nome mudam de lugar até nenhum texto tocar outro (regra de
    # textos afastados, 22/11/2026)
    melhor = None
    ruins, tentados = set(), 0
    for pb, pfx, fn in _arranjos(bool(evitar) or tipo != "PISCINA"):
        if fn in ruins:                                    # o nome caiu numa parede: nenhum arranjo das barras o salva
            continue
        tentados += 1
        objetos = montar(pb, pfx, fn)
        if tipo != "PISCINA" and melhor is not None and _nome_na_parede(objetos, calc, lj, escala, mm, evitar):
            ruins.add(fn)
            continue
        n = _colisoes(objetos, escala, mm, sem_titulos=True) + _cruzamentos(objetos, evitar) \
            + _nome_na_parede(objetos, calc, lj, escala, mm, evitar)
        if tipo != "PISCINA":
            n += _textos_na_faixa(objetos, escala, mm)
        if melhor is None or n < melhor[0]:
            melhor = (n, objetos)
        if n == 0 or tentados >= ARRANJOS_MAX:
            break
    objetos = melhor[1]
    if tipo != "PISCINA":
        _afastar_nome_das_linhas(objetos, lj.contorno, escala, mm)
    _acomodar_titulos_das_divisorias(objetos, escala, mm)
    _afastar_titulos_das_paredes(objetos, escala, mm)
    rotulo = dict(FACES)[face]
    nome = f"{calc.nome} {lj.nome} - {rotulo}"
    # título e escala acima de tudo o que está desenhado, com ESPACO_TITULO_MM livres (como a planta de lajes)
    y_topo = y1
    for o in objetos:
        if o.primitiva is not None:
            y_topo = max([y_topo] + [p[1] for p in o.primitiva.pontos])
        elif o.anotacao is not None:
            y_topo = max(y_topo, o.anotacao.pontos[0][1] + o.anotacao.altura_texto * mm
                         + (largura_do_texto_mm(o.anotacao.texto, o.anotacao.altura_texto) * mm
                            if abs(o.anotacao.angulo) > 1e-9 else 0.0))
        elif o.ferro is not None:
            r = fd.representacao(o.ferro, escala, formato=fd.FORMATO_LAJE)
            y_topo = max([y_topo] + [p[1] for pr in list(r.eixo) + list(r.faixa) for p in pr.pontos]
                         + [t.pontos[0][1] + t.altura_texto * mm for t in r.textos])
    esquerda = min(min(p[0] for p in pr.pontos) for o in objetos if (pr := o.primitiva) is not None)
    base_escala = y_topo + ESPACO_TITULO_MM * mm
    objetos.append(_texto(N_ESCALA, f"(ESCALA 1:{escala})", (esquerda, base_escala), ESCALA_MM))
    objetos.append(_texto(N_TITULO, f"{tipo} {nome}", (esquerda, base_escala + 2.2 * ESCALA_MM * mm), TITULO_MM))
    doc = dd.DocumentoDesenho(tipo="armadura_laje", nome=nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, t) for n, t in NIVEIS], objetos=objetos)
    doc.aplicacao = {"tipo": "piscina", "piscina": calc.nome, "fundo": lj.nome, "formato": fd.FORMATO_LAJE,
                     "escala": escala, "face": face, "objetos": [o.id for o in doc.objetos]}
    return doc


def documentos(calc, escala: int = ESCALA_PADRAO) -> list[dd.DocumentoDesenho]:
    """As plantas positiva e negativa de cada laje do fundo (positiva primeiro, como no TQS), na ordem das lajes."""
    arm = ar.armar(calc)
    return [d for lj in calc.entrada.lajes if lj.apoiada_no_solo for face, _ in FACES
            if (d := documento(calc, face, escala, arm, lj.nome)) is not None]
