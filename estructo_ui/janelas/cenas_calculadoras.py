"""P.12f: a cena em 3D de cada calculadora (`esquema_3d.Cena`), montada com o que a figura plana dela já guarda: as
medidas dos campos, na hora, sem calcular. Medidas do desenho em cm (estaca e muro em m). A planta das figuras planas
tem y para cima; aqui ela entra com o y trocado de sinal, para o lado de cima da planta ficar atrás."""
from __future__ import annotations

import math
from collections.abc import Sequence

from estructo_ui.janelas.esquema_3d import (Cena, Cota3D, Face, Linha3D, P2, Ponto3D, Texto3D, circulo, prisma, redondo,
                                            tronco)

ACO = "#C0392B"                   # o vermelho do aço das figuras planas
ATRAS, ESQUERDA, FRENTE, DIREITA = (0, -1, 0), (-1, 0, 0), (0, 1, 0), (1, 0, 0)
CANTO_ESQ, CANTO_DIR = (-1, 1, 0), (1, -1, 0)      # na tela: para a esquerda e para a direita
TOL = 1e-6


def _n(v: float, casas: int = 1) -> str:
    texto = f"{v:.{casas}f}"
    return (texto.rstrip("0").rstrip(".") if casas else texto).replace(".", ",")


def _m(v: float) -> str:
    return f"{v:.2f}".replace(".", ",") + " m"


def _espelhar(contorno: Sequence[P2], k: float = 100.0) -> list[P2]:
    return [(float(x) * k, -float(y) * k) for x, y in contorno]


def _caixa(c: Sequence[P2]) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in c], [p[1] for p in c]
    return min(xs), max(xs), min(ys), max(ys)


def _retangulo(x0: float, x1: float, y0: float, y1: float) -> list[P2]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _centro_e_raio(c: Sequence[P2]) -> tuple[float, float, float]:
    x, y = sum(p[0] for p in c) / len(c), sum(p[1] for p in c) / len(c)
    return x, y, max(math.hypot(p[0] - x, p[1] - y) for p in c)


def _cotas_da_secao(c: Sequence[P2], z: float, nomes: tuple[str, str] = ("", "")) -> list[Cota3D]:
    """Cotas da seção em planta na altura `z`: os totais atrás e à esquerda e, na L, U e T, as espessuras que chegam
    a esses dois lados, junto da peça (os totais vão para fora). Círculo: o diâmetro, na horizontal da tela."""
    x0, x1, y0, y1 = _caixa(c)
    if redondo(c):
        x, y, r = _centro_e_raio(c)
        t = r * math.sqrt(2.0)
        return [Cota3D(f"Ø {_n(2 * r)}", (x - t, y, z), (x, y - t, z), (-1, -1, 0))]
    partes: dict[int, dict[str, Cota3D]] = {0: {}, 1: {}}
    for a, b in zip(c, [*c[1:], c[0]], strict=True):
        for k, (fixo, borda, total, sentido) in enumerate(((1, y0, x1 - x0, ATRAS), (0, x0, y1 - y0, ESQUERDA))):
            medida = abs(b[k] - a[k])
            if abs(a[fixo] - borda) < TOL and abs(b[fixo] - borda) < TOL and TOL < medida < total - TOL:
                partes[k].setdefault(_n(medida), Cota3D(_n(medida), (*a, z), (*b, z), sentido))
    cotas = [q for lado in partes.values() for q in lado.values()]
    for k, (a, b, sentido) in enumerate((((x0, y0, z), (x1, y0, z), ATRAS), ((x0, y1, z), (x0, y0, z), ESQUERDA))):
        valor = (x1 - x0, y1 - y0)[k]
        cotas.append(Cota3D(f"{nomes[k]} {_n(valor)}".strip(), a, b, sentido, 2 if partes[k] else 1))
    return cotas


def viga(f) -> Cena | None:
    """Um trecho da viga com a seção de frente: retangular ou T."""
    return None if f.dados is None else _trecho_de_viga(*f._dim())


def _contorno_da_viga(bw: float, h: float, bf: float, hf: float) -> list[P2]:
    """Seção retangular ou T com o fundo em z = 0 e o eixo em 0."""
    a, m = bw / 2, bf / 2
    return [(-a, 0), (a, 0), (a, h - hf), (m, h - hf), (m, h), (-m, h), (-m, h - hf), (-a, h - hf)] \
        if hf > 0 and bf > bw else [(-a, 0), (a, 0), (a, h), (-a, h)]


def _trecho_de_viga(bw: float, h: float, bf: float, hf: float) -> Cena | None:
    if min(bw, h) <= 0 or hf >= h:
        return None
    c = _contorno_da_viga(bw, h, bf, hf)
    fundo = -1.8 * max(h, 0.6 * bf)
    cena = Cena(prisma(c, fundo, 0, "y"))
    m = max(x for x, _z in c)
    cena.cotas = [Cota3D(f"bw {_n(bw)}", (-bw / 2, 0, 0), (bw / 2, 0, 0), FRENTE),
                  Cota3D(f"h {_n(h)}", (-m, 0, 0), (-m, 0, h), CANTO_ESQ)]
    if len(c) > 4:
        cena.cotas += [Cota3D(f"bf {_n(bf)}", (-m, fundo, h), (m, fundo, h), ATRAS),
                       Cota3D(f"hf {_n(hf)}", (m, fundo, h - hf), (m, fundo, h), CANTO_DIR)]
    return cena


def viga_protendida(d) -> Cena | None:
    """O trecho da viga com o cabo médio, visto por dentro, e a altura dele na seção (`DadosProtendida`, m)."""
    if d is None:
        return None
    bw, h, y = d.bw * 100, d.h * 100, d.y_cabo * 100
    cena = _trecho_de_viga(bw, h, (d.bf or 0.0) * 100, (d.hf or 0.0) * 100)
    if cena is None or not 0 < y < h:
        return cena
    fundo = min(p[1] for p in cena.pontos())
    cena.pecas += [Linha3D((0, fundo, y), (0, 0, y), ACO, tracejada=True), Ponto3D((0, 0, y), 0.0, ACO)]
    cena.cotas.append(Cota3D(f"cabo {_n(y)}", (bw / 2, fundo, 0), (bw / 2, fundo, y), CANTO_DIR))
    return cena


def laje_protendida(d, espacamento: float | None) -> Cena | None:
    """A faixa de 1 m da laje com os feixes no espaçamento informado; a figura alarga quando o espaçamento não cabe."""
    if d is None or not espacamento or min(d.h, espacamento) <= 0:
        return None
    h, y, s = d.h * 100, d.y_cabo * 100, espacamento * 100
    largura = 100.0 if s <= 80.0 else 1.3 * s
    m, fundo = largura / 2, -100.0
    cena = Cena(prisma(_retangulo(-m, m, 0, h), fundo, 0, "y"))
    if largura > 100.0:
        cena.pecas += [Linha3D((x, fundo, h), (x, 0, h), "texto_secundario", tracejada=True) for x in (-50.0, 50.0)]
    n = int((largura - 10.0) / s) + 1
    feixes = [(k - (n - 1) / 2) * s for k in range(n)]
    cena.cotas = [Cota3D("faixa 100", (-50, fundo, h), (50, fundo, h), ATRAS),
                  Cota3D(f"h {_n(h)}", (-m, 0, 0), (-m, 0, h), CANTO_ESQ)]
    if 0 < y < h:
        for x in feixes:
            cena.pecas += [Linha3D((x, fundo, y), (x, 0, y), ACO, tracejada=True), Ponto3D((x, 0, y), 0.0, ACO)]
        cena.cotas += [Cota3D(f"feixes a cada {_n(s)}", (feixes[-2], 0, 0), (feixes[-1], 0, 0), FRENTE),
                       Cota3D(f"cabo {_n(y)}", (m, fundo, 0), (m, fundo, y), CANTO_DIR)]
    return cena


def viga_vpro(v) -> Cena | None:
    """A viga protendida inteira em escala, com os apoios e os cabos vistos por dentro (`vpro.VigaVPro`, cm)."""
    if v is None:
        return None
    s = v.secao
    c = _contorno_da_viga(s.bw, s.h, s.bf, s.hf)
    L, m, toco = v.comprimento, max(x for x, _z in c), 0.8 * s.h
    cena = Cena()
    for a, b in v.apoios:
        cena.pecas += prisma(_retangulo(a, b, -s.bw / 2, s.bw / 2), -toco, 0, cor="bloco_pilar")
    cena.pecas += prisma(c, 0, L, "x")
    for cabo in v.cabos:
        xs = [cabo.x0 + (cabo.x1 - cabo.x0) * k / 60 for k in range(61)]
        cena.pecas += [Linha3D((p, 0, cabo.z(p)), (q, 0, cabo.z(q)), ACO) for p, q in zip(xs, xs[1:])]
        cena.pecas += [Ponto3D((x, 0, cabo.z(x)), 0.0, ACO) for x in (cabo.x0, cabo.x1)]
    y = s.bw / 2
    for (_a, a), (b, _b) in zip(v.apoios, v.apoios[1:]):
        cena.cotas.append(Cota3D(_n(b - a), (a, y, -toco), (b, y, -toco), FRENTE))
    cena.cotas += [Cota3D(f"{_n(b - a)}", (a, y, -toco), (b, y, -toco), FRENTE) for a, b in v.apoios]
    cena.cotas += [Cota3D(f"total {_n(L)}", (0, y, -toco), (L, y, -toco), FRENTE, 2),
                   Cota3D(f"h {_n(s.h)}", (0, m, 0), (0, m, s.h), CANTO_ESQ),
                   Cota3D(f"bw {_n(s.bw)}", (L, s.bw / 2, -toco), (L, -s.bw / 2, -toco), DIREITA)]
    if len(c) > 4:
        cena.cotas += [Cota3D(f"bf {_n(s.bf)}", (0, m, s.h), (0, -m, s.h), ESQUERDA),
                       Cota3D(f"hf {_n(s.hf)}", (L, -m, s.h - s.hf), (L, -m, s.h), CANTO_DIR)]
    return cena


def alavanca(d, s2) -> Cena | None:
    """A viga alavanca sobre a sapata de divisa e, se houver, a do P2, com as bases no mesmo nível (m → cm)."""
    if d is None or min(d.z, d.B1, d.A1, d.h1, d.h0, d.bw, d.hv) <= 0 or d.h0 > d.h1 or d.hv < d.h1:
        return None
    f, B, A, h1, h0, bw, hv = (v * 100 for v in (d.f, d.B1, d.A1, d.h1, d.h0, d.bw, d.hv))
    p1, p2, fim, b = d.x_p1 * 100, d.x_p2 * 100, d.xend * 100, bw / 2
    borda = B if s2 is None else p2 - s2.B * 50
    if fim <= B or borda < B or bw > A:
        return None
    perfil = [(-A / 2, 0), (A / 2, 0), (A / 2, h0), (b, h1), (-b, h1), (-A / 2, h0)] if h0 < h1 - TOL else \
        [(-A / 2, 0), (A / 2, 0), (A / 2, h1), (-A / 2, h1)]
    cena = Cena(prisma(perfil, 0, B, "x"))
    # a viga por cima da sapata de divisa; na do P2, primeiro a sapata esconde o fundo da viga e depois sai o que passa
    # do topo dela, sem emenda
    cena.pecas += prisma([(0, h1), (B, h1), (B, 0), (fim, 0), (fim, hv), (0, hv)], -b, b, "y")
    toco = max(0.5 * hv, 40.0)
    topo2 = hv
    if s2 is not None:
        L2, h2 = s2.L * 100, s2.h * 100
        x0, x1 = borda, p2 + s2.B * 50
        cena.pecas += prisma(_retangulo(x0, x1, -L2 / 2, L2 / 2), 0, h2)
        topo2 = max(hv, h2)
        if hv > h2 + TOL:
            faces = prisma([(x0, h2), (fim, h2), (fim, hv), (x0, hv)], -b, b, "y")
            cena.pecas += [Face(q.contornos, q.cor, q.claro, borda=False) for q in faces]
            cantos = [(x0, b, h2), (fim, b, h2), (fim, b, hv), (x0, b, hv)]
            atras = [(fim, -b, h2), (fim, -b, hv), (x0, -b, hv)]
            cena.pecas += [Linha3D(p, q, "texto", grossura=1.4) for p, q in (
                *zip(cantos, cantos[1:]), (cantos[1], atras[0]), (atras[0], atras[1]), (cantos[2], atras[1]),
                (atras[1], atras[2]))]
        cena.cotas += [Cota3D(f"B {_n(x1 - x0)}", (x0, -L2 / 2, h2), (x1, -L2 / 2, h2), ATRAS),
                       Cota3D(f"L {_n(L2)}", (x1, L2 / 2, 0), (x1, -L2 / 2, 0), DIREITA),
                       Cota3D(f"h {_n(h2)}", (x1, -L2 / 2, 0), (x1, -L2 / 2, h2), CANTO_DIR)]
    for eixo, p, base in ((p1, d.p1, hv), (p2, d.p2, topo2)):
        bx, by = p.bx * 100, p.by * 100
        cena.pecas += prisma(_retangulo(eixo - bx / 2, eixo + bx / 2, -by / 2, by / 2), base, base + toco,
                             cor="bloco_pilar")
        divisa = f", a {_n(f)} da divisa" if p is d.p1 and f > TOL else ""
        cena.textos.append(Texto3D((eixo - 0.08 * fim, -0.08 * fim, base + toco), f"{p.id} {_n(bx)} × {_n(by)}{divisa}"))
    cena.textos.append(Texto3D(((B + min(borda, fim)) / 2, b + 0.05 * fim, 0), f"viga {_n(bw)} × {_n(hv)}", -1))
    cena.cotas += [Cota3D(f"z {_n(p2 - p1)}", (p1, A / 2, 0), (p2, A / 2, 0), FRENTE, 2),
                   Cota3D(f"B1 {_n(B)}", (0, A / 2, 0), (B, A / 2, 0), FRENTE),
                   Cota3D(f"A1 {_n(A)}", (0, A / 2, h0), (0, -A / 2, h0), ESQUERDA),
                   Cota3D(f"h1 {_n(h1)}", (0, A / 2, 0), (0, A / 2, h1), CANTO_ESQ)]
    if h0 < h1 - TOL:
        cena.cotas.append(Cota3D(f"h0 {_n(h0)}", (B, -A / 2, 0), (B, -A / 2, h0), CANTO_DIR))
    return cena


def secao_avulsa(secao) -> Cena | None:
    """Um trecho com a seção em cima e as barras; o comprimento é só ilustrativo e não leva cota."""
    if secao is None:
        return None
    x0, x1, y0, y1 = _caixa(secao.contornos[0])
    alto = 1.5 * max(x1 - x0, y1 - y0)
    cena = pilar(secao, float(alto))
    cena.cotas.pop()                                  # a do comprimento
    cena.pecas += [Ponto3D((b.x * 100, -b.y * 100, alto * 100), b.bitola_mm / 10, ACO) for b in secao.barras]
    return cena


def pilar(secao, comprimento: float | None) -> Cena | None:
    """O lance com a seção em cima. O pilar esbelto demais para caber em escala sai interrompido, com a cota real."""
    if secao is None or not comprimento or comprimento <= 0:
        return None
    c = _espelhar(secao.contornos[0])
    furos = [_espelhar(x) for x in secao.furos]
    x0, x1, y0, y1 = _caixa(c)
    real = comprimento * 100
    alto = min(real, 3.0 * max(x1 - x0, y1 - y0))
    cena = Cena()
    trechos = [(0.0, alto)] if alto >= real - TOL else [(0.0, 0.46 * alto), (0.54 * alto, alto)]
    for z0, z1 in trechos:
        cena.pecas += prisma(c, z0, z1, furos=furos)
    cena.cotas = _cotas_da_secao(c, alto, ("b", "h"))
    if furos:                                   # vazada: a parede de trás e a da esquerda
        fx0, _fx1, fy0, _fy1 = _caixa(furos[0])
        cena.cotas = [Cota3D(q.texto, q.a, q.b, q.sentido, 2) for q in cena.cotas]
        cena.cotas += [Cota3D(_n(fx0 - x0), (x0, y0, alto), (fx0, y0, alto), ATRAS),
                       Cota3D(_n(fy0 - y0), (x0, fy0, alto), (x0, y0, alto), ESQUERDA)]
    if len(c) > 4 and not redondo(c):           # espessuras que só chegam aos lados da frente: embaixo
        ja = {q.texto for q in cena.cotas}
        for a, b in zip(c, [*c[1:], c[0]], strict=True):
            for k, fixo, borda, total, sentido in ((0, 1, y1, x1 - x0, FRENTE), (1, 0, x1, y1 - y0, DIREITA)):
                medida = abs(b[k] - a[k])
                na_borda = abs(a[fixo] - borda) < TOL and abs(b[fixo] - borda) < TOL
                if na_borda and TOL < medida < total - TOL and _n(medida) not in ja:
                    ja.add(_n(medida))
                    cena.cotas.append(Cota3D(_n(medida), (*a, 0), (*b, 0), sentido))
    canto = (x0, y1)
    if redondo(c):                              # o ponto mais à esquerda na tela
        x, y, r = _centro_e_raio(c)
        canto = (x - r * math.sqrt(0.5), y + r * math.sqrt(0.5))
    cena.cotas.append(Cota3D(f"{_n(real)}", (*canto, 0), (*canto, alto), CANTO_ESQ))
    return cena


def laje(f) -> Cena | None:
    """O painel com as vigas de bordo e, tracejado na planta, o começo da laje vizinha."""
    lx, ly, h, b, hv = f.lx, f.ly, f.h, f.b_viga, max(f.h_viga, f.h)
    if min(lx, ly, h) <= 0:
        return None
    m, faixa = b / 2, 0.18 * max(lx, ly)
    vizinha = {k for k, tipo in f.lados.items() if tipo == "vizinha"}
    caixas = {"y1": (-m, lx + m, -ly - m, -ly + m), "x0": (-m, m, -ly + m, -m),
              "x1": (lx - m, lx + m, -ly + m, -m), "y0": (-m, lx + m, -m, m)}
    faixas = {"y1": (m, lx - m, -ly - m - faixa, -ly - m), "x0": (-m - faixa, -m, -ly + m, -m),
              "x1": (lx + m, lx + m + faixa, -ly + m, -m), "y0": (m, lx - m, m, m + faixa)}
    cena = Cena()

    def lado(k: str) -> None:
        if k in vizinha and k in ("y1", "x0"):
            cena.pecas += prisma(_retangulo(*faixas[k]), -h, 0, cor="hachura_corte_fundo")
        cena.pecas.extend(prisma(_retangulo(*caixas[k]), -hv, 0))
        if k in vizinha and k in ("x1", "y0"):
            cena.pecas += prisma(_retangulo(*faixas[k]), -h, 0, cor="hachura_corte_fundo")
    lado("y1")
    lado("x0")
    cena.pecas += prisma(_retangulo(m, lx - m, -ly + m, -m), -h, 0)
    lado("x1")
    lado("y0")
    fy = -ly - m - (faixa if "y1" in vizinha else 0)
    fx = -m - (faixa if "x0" in vizinha else 0)
    fd = lx + m
    cena.cotas = [Cota3D(f"lx {_m(lx / 100)}", (0, fy, 0), (lx, fy, 0), ATRAS),
                  Cota3D(f"ly {_m(ly / 100)}", (fx, 0, 0), (fx, -ly, 0), ESQUERDA)]
    # a altura da viga no canto que a laje vizinha não esconde
    cena.cotas.append(Cota3D(_n(hv), (fd, -ly - m, -hv), (fd, -ly - m, 0), CANTO_DIR) if "x1" not in vizinha else
                      Cota3D(_n(hv), (-m, m, -hv), (-m, m, 0), CANTO_ESQ))
    cena.textos = [Texto3D((lx / 2, -ly / 2, 0), f"h {_n(h)}")]
    if "x1" not in vizinha:
        cena.cotas.append(Cota3D(_n(b), (fd - b, m, -hv), (fd, m, -hv), FRENTE))
    return cena


def escada(f) -> Cena | None:
    """O lance com a largura, de lado: o pé à frente, subindo para trás."""
    if f.caixa() is None or not f.dados.largura > 0:
        return None
    d = f.dados
    L, H, _n_deg, _alfa, _t, lp, h = f._geometria()
    cima, baixo = f.perfil()
    contorno: list[P2] = []
    for s, z in cima + baixo:                         # (y, z), sem ponto repetido
        if not contorno or abs(contorno[-1][0] + s) > TOL or abs(contorno[-1][1] - z) > TOL:
            contorno.append((-s, z))
    larg = d.largura * 100
    cena = Cena(prisma(contorno, -larg, 0, "x"))
    pe = lp > 0 and d.lado_patamar == "pé"
    y_pe, z_pe = -baixo[-1][0], baixo[-1][1]
    z0 = min(z for _y, z in contorno)
    fim = min(y for y, _z in contorno)
    cena.cotas = [Cota3D(f"largura {_n(larg)}", (-larg, y_pe, z_pe), (0, y_pe, z_pe), FRENTE),
                  Cota3D(f"ℓ {_m(L / 100)}", (0, 0, z0), (0, -L, z0), DIREITA),
                  Cota3D(_m(H / 100), (0, fim, 0), (0, fim, H), CANTO_DIR)]
    if lp > 0:
        a, b = (lp, 0.0) if pe else (-L, -L - lp)
        cena.cotas.append(Cota3D(_m(lp / 100), (0, a, z0), (0, b, z0), DIREITA))
        ponta = z_pe if pe else H - h
        y = lp if pe else fim
        cena.cotas.append(Cota3D(f"h {_n(h)}", (-larg, y, ponta), (-larg, y, ponta + h), CANTO_ESQ if pe else ATRAS))
    return cena


def sapata(f) -> Cena | None:
    if f.caixa() is None:
        return None
    B, L, h1, h0, bx, by = f._medidas()
    alto = h1 + max(0.6 * h1, 30.0)
    plana = h0 >= h1
    cena = Cena(prisma(_retangulo(-B / 2, B / 2, -L / 2, L / 2), 0, h1 if plana else h0))
    if not plana:
        a, b = min(bx + 2 * f.folga, B), min(by + 2 * f.folga, L)
        cena.pecas.pop()                              # o topo da aba: as faces inclinadas o cobrem por inteiro
        cena.pecas += tronco((B, L), (a, b), h0, h1)
    cena.pecas += prisma(_retangulo(-bx / 2, bx / 2, -by / 2, by / 2), h1, alto, cor="bloco_pilar")
    cena.cotas = [Cota3D(f"B {_n(B)}", (-B / 2, L / 2, 0), (B / 2, L / 2, 0), FRENTE),
                  Cota3D(f"L {_n(L)}", (B / 2, L / 2, 0), (B / 2, -L / 2, 0), DIREITA),
                  Cota3D(f"{'h' if plana else 'h1'} {_n(h1)}", (B / 2, -L / 2, 0), (B / 2, -L / 2, h1), CANTO_DIR)]
    if not plana:
        cena.cotas.append(Cota3D(f"h0 {_n(h0)}", (-B / 2, L / 2, 0), (-B / 2, L / 2, h0), CANTO_ESQ))
    cena.cotas += _cotas_da_secao(_retangulo(-bx / 2, bx / 2, -by / 2, by / 2), alto, ("bx", "by"))
    return cena


def bloco(f) -> Cena | None:
    if f.bloco is None:
        return None
    b = f.bloco
    c = _espelhar(b.contorno)
    x0, x1, y0, y1 = _caixa(c)
    h = b.altura * 100
    diametro = max(e.diametro for e in b.estacas) * 100
    trecho = max(0.8 * h, 1.2 * diametro)
    cena = Cena()
    estacas = sorted(((e.x * 100, -e.y * 100, e.diametro * 50) for e in b.estacas), key=lambda e: e[0] + e[1])
    for x, y, r in estacas:
        cena.pecas += prisma(circulo(x, y, r), -trecho, 0, cor="bloco_estaca")
    cena.pecas += prisma(c, 0, h)
    # o toco do pilar passa do canto de trás do bloco: as cotas de um não caem nas do outro
    alto = h + max(0.6 * h, 30.0, 0.3 * (x1 - x0 + y1 - y0))
    p = _espelhar(b.pilares[0].contorno())
    cena.pecas += prisma(p, h, alto, cor="bloco_pilar")
    direita = max(c, key=lambda q: q[0] - q[1])       # o canto mais à direita na tela
    cena.cotas = [Cota3D(_n(x1 - x0), (x0, y0, h), (x1, y0, h), ATRAS),
                  Cota3D(_n(y1 - y0), (x0, y1, h), (x0, y0, h), ESQUERDA),
                  Cota3D(f"h {_n(h)}", (*direita, 0), (*direita, h), CANTO_DIR), *_cotas_da_secao(p, alto, ("bx", "by"))]
    x, y, r = max(estacas, key=lambda e: round(e[0] - e[1], 3))           # a da direita da tela
    cena.cotas.append(Cota3D(f"Ø {_n(2 * r)}", (x + r, y + r, -trecho), (x + r, y - r, -trecho), DIREITA))
    x, y, r = max(estacas, key=lambda e: (round(e[1], 3), e[0]))          # a da frente
    vizinha = max((e for e in estacas if abs(e[1] - y) < TOL and e[0] < x - TOL), default=None)
    if vizinha is not None:
        cena.cotas.append(Cota3D(f"e {_n(x - vizinha[0])}", (vizinha[0], y + r, -trecho), (x, y + r, -trecho), FRENTE))
    return cena


def estaca(f, cores_solo: dict[str, tuple[int, int, int]] | None = None) -> Cena | None:
    """A estaca no terreno aberto em duas paredes, com as camadas da sondagem (m)."""
    from estructo_ui.janelas.croqui_calculadora import _CORES_SOLO, COR_AGUA
    d = f.dados
    if d is None or not d.camadas or not (d.diametro > 0 and d.ponta > d.topo):
        return None
    cores = cores_solo or _CORES_SOLO
    fundo = f._fundo()
    a = max(0.20 * fundo, 1.5 * d.diametro)
    cena = Cena()
    camadas = sorted(d.camadas, key=lambda c: c.topo)
    for i, c in enumerate(camadas):
        base = fundo if i == len(camadas) - 1 else c.base
        r, g, b = cores.get(c.solo.split()[0], (160, 160, 160))
        cor = "#" + "".join(f"{round(v + (255 - v) * 0.45):02X}" for v in (r, g, b))
        fino = 0.02 * a
        cena.pecas += prisma(_retangulo(-a - fino, a, -a - fino, -a), -base, -c.topo, cor=cor)
        cena.pecas += prisma(_retangulo(-a - fino, -a, -a, a), -base, -c.topo, cor=cor)
        cena.textos.append(Texto3D((-a, a, -(c.topo + base) / 2), c.solo, -1))
    if d.nivel_agua is not None and 0 <= d.nivel_agua < fundo:
        z = -d.nivel_agua
        cena.pecas += [Linha3D((-a, a, z), (-a, -a, z), COR_AGUA), Linha3D((-a, -a, z), (a, -a, z), COR_AGUA)]
        nomes = [t.p[2] for t in cena.textos]         # ao lado das camadas, sem cair em cima do nome de uma
        passo = 0.08 * fundo
        livre = next((q for q in (z, z + passo, z - passo) if all(abs(q - n) >= passo for n in nomes)), z)
        cena.textos.append(Texto3D((-a, a, livre), f"NA {_m(d.nivel_agua)}", -1))
    raio = max(d.diametro / 2, 0.012 * fundo)         # a estaca fina ganha uma largura mínima para ser vista
    cena.pecas += prisma(circulo(0, 0, raio), -d.ponta, -d.topo, cor="bloco_estaca")
    # o canto direito das paredes está, na tela, na altura do eixo da estaca: a cota fica fora do solo
    cena.cotas = [Cota3D(_m(d.ponta - d.topo), (a, -a, -d.ponta), (a, -a, -d.topo), CANTO_DIR),
                  Cota3D(f"Ø {_n(d.diametro * 100)} cm", (-raio, -raio, -d.topo), (raio, -raio, -d.topo), ATRAS, 2)]
    return cena


def chumbamento(f) -> Cena | None:
    """A viga saindo do concreto existente, com o trecho embutido das barras em tracejado."""
    if not f._valido():
        return None
    d, r = f.dados, f.resultado
    bw, h, hef, esp = f._medidas()
    m, comp = bw / 2, max(0.9 * h, 40.0)
    aba, acima = max(0.8 * bw, 15.0), 12.0
    cena = Cena(prisma(_retangulo(-m - aba, m + aba, -acima, h + acima), -esp, 0, "x"))
    cena.pecas += prisma(_retangulo(-m, m, 0, h), 0, comp, "x")
    if r is not None:
        for x, z in r.posicoes:
            y, z = m - x * 100, z * 100               # x da seção a partir da face esquerda, vista da ponta
            cena.pecas += [Linha3D((-hef, y, z), (comp, y, z), ACO, True), Ponto3D((comp, y, z), d.phi / 10, ACO)]
    else:
        cena.pecas.append(Linha3D((-hef, 0, h / 2), (comp, 0, h / 2), "texto_secundario", True))
    topo, atras = h + acima, -m - aba
    cena.cotas = [Cota3D(f"bw {_n(bw)}", (comp, m, 0), (comp, -m, 0), DIREITA),
                  Cota3D(f"h {_n(h)}", (comp, -m, 0), (comp, -m, h), CANTO_DIR),
                  Cota3D(f"hef {_n(hef)}", (-hef, atras, topo), (0, atras, topo), ATRAS)]
    return cena


def consolo(f) -> Cena | None:
    """O consolo saindo do pilar, com a almofada; com o resultado em dia, o tirante e a costura por dentro. O pilar sai com
    a largura do consolo, que é o que a calculadora conhece dele."""
    if not f.valido():
        return None
    d, r = f.dados, f.resultado
    b, comp, h, hp, a, lado, c = (v * 100 for v in (d.b, d.comprimento, d.h, d.h_ponta, d.a, d.pilar, d.cobrimento))
    m, abaixo, acima = b / 2, -0.35 * h, 1.7 * h
    cena = Cena(prisma(_retangulo(-lado, 0, -m, m), abaixo, acima, cor="bloco_pilar"))
    perfil = [(0, 0), (comp, h - hp), (comp, h), (0, h)] if hp < h - TOL else [(0, 0), (comp, 0), (comp, h), (0, h)]
    cena.pecas += prisma(perfil, -m, m, "y")
    if r is not None:
        z = h - c - r.phi / 20
        passo = (b - 2 * c - r.phi / 10) / max(r.n - 1, 1)
        for k in range(r.n):
            y = -m + c + r.phi / 20 + k * passo
            cena.pecas.append(Linha3D((-lado + c, y, z), (comp - c, y, z), ACO, True))
        for alt in r.y_costura:
            fim, q = r.fim_costura(alt) * 100, m - c
            cena.pecas += [Linha3D((-lado + c, q, alt * 100), (fim, q, alt * 100), "ambar", True, 1.2),
                           Linha3D((fim, q, alt * 100), (fim, -q, alt * 100), "ambar", True, 1.2)]
    if d.almofada is not None:
        p = d.almofada
        cena.pecas += prisma(_retangulo(a - p.a * 50, a + p.a * 50, -p.b * 50, p.b * 50), h, h + max(p.altura * 100, 0.02 * h),
                             cor="texto_secundario")
        cena.textos.append(Texto3D((comp, m, h - hp - 0.45 * h),
                                   f"almofada {'fretada ' if p.fretada else ''}{_n(p.a * 100)} × {_n(p.b * 100)} × "
                                   f"{_n(p.altura * 100)}"))
    if d.pino is not None:
        x = d.pino.x * 100
        cena.pecas.append(Linha3D((x, 0, h), (x, 0, h + d.pino.altura * 100), ACO, True))
    cena.cotas = [Cota3D(_n(comp), (0, -m, h), (comp, -m, h), ATRAS, 2),
                  Cota3D(f"a {_n(a)}", (0, -m, h), (a, -m, h), ATRAS),
                  Cota3D(f"b {_n(b)}", (-lado, m, acima), (-lado, -m, acima), ESQUERDA),
                  Cota3D(f"pilar {_n(lado)}", (-lado, -m, acima), (0, -m, acima), ATRAS)]
    if hp < h - TOL:
        cena.cotas += [Cota3D(f"h {_n(h)}", (comp, -m, 0), (comp, -m, h), CANTO_DIR, 2),
                       Cota3D(_n(hp), (comp, -m, h - hp), (comp, -m, h), CANTO_DIR)]
    else:
        cena.cotas.append(Cota3D(f"h {_n(h)}", (comp, -m, 0), (comp, -m, h), CANTO_DIR))
    return cena


def dente(f) -> Cena | None:
    """A ponta da viga com o dente ou apoiada sem recorte; com o resultado em dia, os laços e os estribos por dentro."""
    if not f.valido():
        return None
    d, r = f.dados, f.resultado
    L, h, m, v = f.trecho() * 100, d.h * 100, d.b * 50, d.rebaixo * 100
    c = d.dente[0] * 100 if d.dente else 0.0
    perfil = [(c, 0), (L, 0), (L, h), (0, h), (0, v), (c, v)] if d.dente else [(0, 0), (L, 0), (L, h), (0, h)]
    cena = Cena(prisma(perfil, -m, m, "y"))
    if r is not None:
        from estructo.aplicacoes.viga_pre_moldada_desenho import lugares_dos_verticais
        cob = d.cobrimento * 100
        for peca, cor, largo in (("costura", "ambar", 1.2), ("adicionais", "ambar", 1.2), ("tirante", ACO, 2.0)):
            x = r.pecas.get(peca)
            if x is None:
                continue
            x0, q = cob + (c if peca == "adicionais" else 0.0), x.largura_cm / 2
            for y in x.y:
                a, b = (x0, y * 100), (x0 + x.perna_cm, y * 100)
                cena.pecas += [Linha3D((a[0], q, a[1]), (b[0], q, b[1]), cor, True, largo), Linha3D((a[0], q, a[1]), (a[0], -q, a[1]), cor, True, largo)]
        for peca, xs in lugares_dos_verticais(r.ponta).items():
            pe = cob + (v if peca == "estribos" else 0.0)
            cena.pecas += [Linha3D((x * 100, m - cob, pe), (x * 100, m - cob, h - cob), "petroleo", True, 1.0) for x in xs]
    cena.cotas = [Cota3D(f"b {_n(2 * m)}", (0, m, h), (0, -m, h), ESQUERDA),
                  Cota3D(f"h {_n(h)}", (L, -m, 0), (L, -m, h), CANTO_DIR)]
    if d.dente:
        cena.cotas += [Cota3D(_n(c), (0, -m, h), (c, -m, h), ATRAS), Cota3D(_n(h - v), (0, m, v), (0, m, h), CANTO_ESQ)]
    return cena


def ligacao(f) -> Cena | None:
    """A ponta da viga no consolo do pilar, com as barras de cima que o atravessam e as que passam ao lado, na capa."""
    if not f.valido():
        return None
    d = f.dados
    lado, la, cons, trecho = f.medidas()
    b, h, dl = d.b * 100, d.h * 100, d.d_linha * 100
    m, largo = b / 2, max(b, 0.8 * lado) / 2
    esquerda, topo = 0.4 * trecho, 1.35 * h
    cena = Cena(prisma(_retangulo(-lado - esquerda, -lado - 2, -m, m), 0, h))
    if not f.metalico:
        cena.pecas += prisma([(-lado - cons, -0.28 * h), (-lado, -0.5 * h), (-lado, -1.5), (-lado - cons, -1.5)], -m, m, "y", "bloco_pilar")
    cena.pecas += prisma(_retangulo(-lado, 0, -largo, largo), -0.9 * h, topo, cor="bloco_pilar")
    if not f.metalico:
        cena.pecas += prisma([(0, -0.5 * h), (cons, -0.28 * h), (cons, -1.5), (0, -1.5)], -m, m, "y", "bloco_pilar")
        cena.pecas += prisma(_retangulo(la - 0.18 * cons, la + 0.18 * cons, -0.8 * m, 0.8 * m), -1.5, 0, cor="texto_secundario")
    cena.pecas += prisma(_retangulo(2, trecho, -m, m), 0, h)
    if f.metalico:
        cena.pecas.append(Linha3D((-lado - cons, 0, 0.345 * h), (cons, 0, 0.345 * h), "texto_secundario", True, 4.0))
    z, borda = h - dl, max(m - 4.0, 0.0)

    def barras(n: int, y0: float, y1: float, cor: str) -> None:
        for k in range(min(n, 12)):
            y = (y0 + y1) / 2 if n == 1 else y0 + (y1 - y0) * k / (min(n, 12) - 1)
            cena.pecas.append(Linha3D((-lado - esquerda, y, z), (0.75 * trecho, y, z), cor, True, 2.0))
    barras(d.n_dentro, -0.8 * borda, 0.8 * borda, ACO)
    if d.n_fora:
        barras(d.n_fora, largo + 4.0, largo + 4.0 + 0.5 * b, "ambar")
    cena.cotas = [Cota3D(f"h {_n(h)}", (trecho, -m, 0), (trecho, -m, h), CANTO_DIR),
                  Cota3D(f"b {_n(b)}", (trecho, m, 0), (trecho, -m, 0), DIREITA)]
    if la > 0:
        cena.cotas.append(Cota3D(f"La {_n(la)}", (0, m, 0), (la, m, 0), FRENTE))
    return cena


def puncao(f, h_laje: float) -> Cena | None:
    """O pilar atravessando um pedaço da laje, com a borda livre e as aberturas."""
    from estructo.puncao.calcpunc import parametros as pm
    if not f.pontos or h_laje <= 0:
        return None
    c = _espelhar(f.pontos)
    x0, x1, y0, y1 = _caixa(c)
    h = h_laje * 100
    furos = [(100 * (x - a / 2), 100 * (x + a / 2), -100 * (y + b / 2), -100 * (y - b / 2)) for x, y, a, b in f.furos]
    aba = max(3.0 * h, 0.8 * max(x1 - x0, y1 - y0))
    livre = f.livres
    lx0, lx1 = x0 - (0 if pm.ESQUERDA in livre else aba), x1 + (0 if pm.DIREITA in livre else aba)
    ly0, ly1 = y0 - (0 if pm.SUPERIOR in livre else aba), y1 + (0 if pm.INFERIOR in livre else aba)
    beira = 0.5 * h
    if pm.ESQUERDA not in livre:
        lx0 = min([lx0, *(q[0] - beira for q in furos)])
    if pm.DIREITA not in livre:
        lx1 = max([lx1, *(q[1] + beira for q in furos)])
    if pm.SUPERIOR not in livre:
        ly0 = min([ly0, *(q[2] - beira for q in furos)])
    if pm.INFERIOR not in livre:
        ly1 = max([ly1, *(q[3] + beira for q in furos)])
    dentro = [_retangulo(*q) for q in furos if lx0 < q[0] < q[1] < lx1 and ly0 < q[2] < q[3] < ly1]
    trecho = max(2.0 * h, 0.8 * max(x1 - x0, y1 - y0))
    cena = Cena(prisma(c, -trecho, 0, cor="bloco_pilar"))
    cena.pecas += prisma(_retangulo(lx0, lx1, ly0, ly1), 0, h, furos=dentro)
    cena.pecas += prisma(c, h, h + trecho, cor="bloco_pilar")
    cena.cotas = [*_cotas_da_secao(c, h + trecho, ("b", "h")), Cota3D(f"h {_n(h)}", (lx0, ly1, 0), (lx0, ly1, h), CANTO_ESQ)]
    return cena


def muro(e, comprimento: float = 0.0) -> Cena | None:
    """Um trecho do muro com a seção de frente (m), pela seção esquemática (`fundacoes.muros.esquema`)."""
    if e is None or len(e.concreto) < 3:
        return None
    x1, H = max(x for x, _z in e.concreto), max(z for _x, z in e.concreto)
    L = comprimento or 0.9 * max(x1, 0.6 * H)
    c = [p for k, p in enumerate(e.concreto) if p != e.concreto[k - 1]]
    cena = Cena()
    for i in range(2):                                # as estacas de trás, depois as da frente
        for ex0, ey0, ex1, _ey1 in e.estacas:
            r = (ex1 - ex0) / 2
            y = -0.75 * L if i == 0 else -0.25 * L
            cena.pecas += prisma(circulo((ex0 + ex1) / 2, y, r), ey0, 0, cor="bloco_estaca")
    cena.pecas += prisma(c, -L, 0, "y")
    por = {q.chave: q for q in e.cotas}

    def valor(chave: str) -> str:
        return por[chave].texto.replace(" = ", " ")
    q = por["espessura_topo"]
    topo = q.a[1]
    z = min((ey0 for _x0, ey0, _x1, _y1 in e.estacas), default=0.0)      # com estacas, por baixo delas
    cena.cotas = [Cota3D(valor("largura_base"), (0, 0, z), (x1, 0, z), FRENTE, 2 if "ponta" in por else 1),
                  Cota3D(valor("altura"), (0, 0, 0), (0, 0, topo), CANTO_ESQ),
                  Cota3D(valor("espessura_topo"), (q.a[0], -L, topo), (q.b[0], -L, topo), ATRAS)]
    for chave in ("ponta", "talao") if "ponta" in por else ():
        if chave in por:
            p = por[chave]
            cena.cotas.append(Cota3D(p.texto, (p.a[0], 0, z), (p.b[0], 0, z), FRENTE))
    h = por["altura_base"].b[1]
    cena.cotas.append(Cota3D(f"h {por['altura_base'].texto}", (x1, -L, 0), (x1, -L, h), CANTO_DIR))
    return cena


def perfil_metalico(f) -> Cena | None:
    """MET.5: um trecho da barra com o perfil do catálogo; com o resultado em dia, na cor do aproveitamento."""
    from estructo_ui.janelas.croqui_perfil_metalico import (
        ACO_CLARO,
        cor_do_aproveitamento,
        pecas,
    )
    if f.dados is None:
        return None
    s = f.secao
    b, h, vao = s.b * 50, s.h * 50, f.dados.vao * 100
    comp = min(vao, 9 * max(h, b))
    if f.resultado is not None and f.resultado.ligacoes:                       # até passar da primeira chapa intermediária
        comp = min(vao, max(comp, 1.25 * vao / (f.resultado.ligacoes + 1)))
    cor = ACO_CLARO if f.resultado is None else cor_do_aproveitamento(f.resultado.critica.aproveitamento)
    faces = []
    for peca in pecas(f.perfil, s.folga):
        fora, dentro = ([(x * 100, z * 100) for x, z in c] for c in peca)
        faces += prisma(fora, -comp, 0, "y", cor, [dentro] if dentro else [])
    if s.folga and f.resultado is not None and f.resultado.ligacoes:           # chapas das ligações intermediárias
        entre, m = vao / (f.resultado.ligacoes + 1), s.folga * 50
        chapa = [(-m, -h - 0.15 * s.h * 100), (m, -h - 0.15 * s.h * 100), (m, h), (-m, h)]
        meia = min(s.h * 50, entre / 4)
        for i in range(1, f.resultado.ligacoes + 1):
            if entre * i + meia <= comp:
                faces = prisma(chapa, -entre * i - meia, -entre * i + meia, "y", "texto_secundario") + faces   # atrás das abas
    cena = Cena(faces)
    cena.cotas = [Cota3D(_m(f.dados.vao) if comp == vao else f"trecho do vão de {_m(f.dados.vao)}", (b, -comp, -h), (b, 0, -h), DIREITA),
                  Cota3D(f"{_n(s.h * 1000)}", (-b, 0, -h), (-b, 0, h), CANTO_ESQ)]
    if s.forma != "TC":
        cena.cotas.append(Cota3D(f"{_n(s.b * 1000)}", (-b, 0, -h), (b, 0, -h), FRENTE))
    return cena


def calice(f) -> Cena | None:
    """A base com o colarinho aberto em cima e o pilar no furo; com o resultado em dia, os laços e as barras de canto por dentro."""
    if not f.valido():
        return None
    d, r = f.dados, f.resultado
    bx, by = f.bordas()
    h, col, ex, ey, fx, fy, px, py = (v * 100 for v in (d.altura, d.colarinho, d.ext_x / 2, d.ext_y / 2, d.furo_x / 2, d.furo_y / 2, d.hx / 2,
                                                        d.hy / 2))
    topo, base = h + col, (d.altura + d.colarinho - d.lemb) * 100
    furo = _retangulo(-fx, fx, -fy, fy)
    cena = Cena([Linha3D((x * 100, -y * 100, -60.0), (x * 100, -y * 100, 0.0), "texto_secundario", True, 3.0) for x, y in d.estacas])
    cena.pecas += prisma(_retangulo(-bx, bx, -by, by), 0, h, furos=() if col > 0 else (furo,))
    if col > 0:
        cena.pecas += prisma(_retangulo(-ex, ex, -ey, ey), h, topo, furos=(furo,))
    alto = topo + max(px, py) * 2
    cena.pecas += prisma(_retangulo(-px, px, -py, py), topo, alto, cor="bloco_pilar")
    # a parte embutida, tracejada: as arestas à vista e a base
    embutida = [(px, py), (-px, py), (px, -py)]
    cena.pecas += [Linha3D((x, y, base), (x, y, topo), "texto_secundario", True, 1.0) for x, y in embutida]
    cena.pecas += [Linha3D((*a, base), (*b, base), "texto_secundario", True, 1.0) for a, b in ((embutida[0], embutida[1]), (embutida[0], embutida[2]))]
    if r is not None:
        c = d.cobrimento * 100
        cx, cy = ex - c, ey - c
        for prof in (*r.niveis[0], *r.niveis[1]):
            z = topo - prof * 100
            cena.pecas += [Linha3D((-cx, cy, z), (cx, cy, z), ACO, True, 1.2), Linha3D((cx, cy, z), (cx, -cy, z), ACO, True, 1.2)]
        for x, y in ((cx, cy), (-cx, cy), (cx, -cy)):
            cena.pecas.append(Linha3D((x, y, d.cobrimento_fundo * 100), (x, y, topo - c), "ambar", True, 2.0))
    cena.cotas = [Cota3D(f"pilar {_n(2 * px)}", (-px, -py, alto), (px, -py, alto), ATRAS),
                  Cota3D(_n(2 * py), (-px, py, alto), (-px, -py, alto), ESQUERDA),
                  Cota3D(f"embut. {_n(d.lemb * 100)}", (-px, py, base), (-px, py, topo), CANTO_ESQ, 2),
                  Cota3D(_n(2 * bx), (-bx, by, 0), (bx, by, 0), FRENTE),
                  Cota3D(_n(2 * by), (bx, by, 0), (bx, -by, 0), DIREITA),
                  Cota3D(_n(h), (-bx, by, 0), (-bx, by, h), CANTO_ESQ),
                  Cota3D(f"parede {_n(d.hc * 100)}", (fx, -ey, topo), (ex, -ey, topo), ATRAS)]
    if col > 0:
        cena.cotas.append(Cota3D(_n(col), (ex, -ey, h), (ex, -ey, topo), CANTO_DIR))
    return cena


def perfil_metalico(f) -> Cena | None:
    """MET.5: um trecho da barra com o perfil do catálogo; com o resultado em dia, na cor do aproveitamento."""
    from estructo_ui.janelas.croqui_perfil_metalico import (
        ACO_CLARO,
        cor_do_aproveitamento,
        pecas,
    )
    if f.dados is None:
        return None
    s = f.secao
    b = max(x for c, _ in pecas(f.perfil, s.folga) for x, _ in c) * 100
    h, vao = s.h * 50, f.dados.vao * 100
    comp = min(vao, 9 * max(h, b))
    if f.resultado is not None and f.resultado.ligacoes:                       # até passar da primeira chapa intermediária
        comp = min(vao, max(comp, 1.25 * vao / (f.resultado.ligacoes + 1)))
    cor = ACO_CLARO if f.resultado is None else cor_do_aproveitamento(f.resultado.critica.aproveitamento)
    faces = []
    for peca in pecas(f.perfil, s.folga):
        fora, dentro = ([(x * 100, z * 100) for x, z in c] for c in peca)
        faces += prisma(fora, -comp, 0, "y", cor, [dentro] if dentro else [])
    if s.folga and f.resultado is not None and f.resultado.ligacoes:           # chapas das ligações intermediárias
        entre, m = vao / (f.resultado.ligacoes + 1), s.folga * 50
        chapa = [(-m, -h - 0.15 * s.h * 100), (m, -h - 0.15 * s.h * 100), (m, h), (-m, h)]
        meia = min(s.h * 50, entre / 4)
        for i in range(1, f.resultado.ligacoes + 1):
            if entre * i + meia <= comp:
                faces = prisma(chapa, -entre * i - meia, -entre * i + meia, "y", "texto_secundario") + faces   # atrás das abas
    cena = Cena(faces)
    cena.cotas = [Cota3D(_m(f.dados.vao) if comp == vao else f"trecho do vão de {_m(f.dados.vao)}", (b, -comp, -h), (b, 0, -h), DIREITA),
                  Cota3D(f"{_n(s.h * 1000)}", (-b, 0, -h), (-b, 0, h), CANTO_ESQ)]
    if s.forma != "TC":
        cena.cotas.append(Cota3D(f"{_n(20 * b)}", (-b, 0, -h), (b, 0, -h), FRENTE))
    return cena
