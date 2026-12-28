"""Propriedades geométricas das seções de aço, em metros (NBR 8800:2024, símbolos do Anexo D e de 5.3.5).

Eixos: x horizontal e y vertical, com a alma na vertical; ix é a flexão no plano da alma. Origem da seção: canto inferior
esquerdo da caixa. x0 e y0 vão do centroide ao centro de cisalhamento.

Como cada família é calculada (D-3043):
- I soldado: três chapas, sem o cordão de solda.
- W e HP: chapas mais os quatro raios de concordância. O catálogo não guarda o raio; ele sai da área publicada.
- Cantoneira: duas chapas de cantos vivos, com a área publicada.
- U laminado: a mesa é inclinada de fábrica e a chapa de espessura constante daria até 25 % a mais de inércia no eixo fraco;
  valem a área, ix, iy e wy publicados. A torção e o empenamento seguem a chapa constante, a favor da segurança.
- U e Ue dobrados: linha média com os cantos arredondados (raio interno igual à espessura).
- I de mesas diferentes: três chapas, com o centro de cisalhamento na proporção das inércias das mesas. T soldado: duas chapas. T laminado: o
  contorno com os raios. A torção do T laminado leva o encontro da alma com a mesa, como nos W.
- Tubos quadrados e retangulares: cantos com raio externo 2t e interno t.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, replace
from functools import cache, lru_cache

from estructo.aco.materiais import E
from estructo.aco.parede_fina import principais, propriedades_linha_media
from estructo.modelo import cabos
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.perfis_metalicos import Perfil, raio_de_concordancia

C_FILETE = (10 - 3 * math.pi) / (12 - 3 * math.pi)      # centroide do raio de concordância, a partir do canto (× r)
A_FILETE = 1 - math.pi / 4                              # área do raio de concordância (× r²)
I_FILETE = 1 - 5 * math.pi / 16 - A_FILETE * C_FILETE ** 2          # inércia própria do raio de concordância (× r⁴)


# U laminado: ix (cm⁴), iy (cm⁴) e wy (cm³) publicados e xg (cm) = bf − iy/wy. Tabela de viga U padrão americano de
# fabricadoprojeto.com.br, consultada em 25/12/2026. No de 4" × 9,30 a página traz iy = 155; o raio publicado (1,14 cm) dá 15,5.
_U_LAMINADO = {
    '3" × 6,10': (68.9, 8.2, 3.3, 1.10), '3" × 7,44': (77.2, 10.3, 3.8, 1.09),
    '4" × 8,04': (159.5, 13.1, 4.6, 1.16), '4" × 9,30': (174.4, 15.5, 5.1, 1.14),
    '6" × 12,20': (546, 28.8, 8, 1.28), '6" × 15,62': (632, 36, 9.2, 1.26),
    '8" × 17,10': (1356, 54.9, 12.8, 1.45), '8" × 20,50': (1503, 63.6, 14, 1.41),
    '10" × 22,77': (2800, 95.1, 19, 1.59), '10" × 29,76': (3290, 117, 21.6, 1.54),
    '12" × 30,80': (5370, 161.1, 28.3, 1.78), '12" × 37,00': (6010, 186.1, 30.9, 1.72),
}


@dataclass(frozen=True)
class SecaoAco:
    forma: str                  # "I", "U", "Ue", "L", "2L", "2UC" (dois U pelas costas), "2LU" (duas cantoneiras em U), "T", "TR", "TC" ou "R" (redonda maciça)
    h: float
    b: float
    tw: float
    tf: float
    raio: float
    area: float
    ix: float
    iy: float
    ixy: float
    wx: float                   # menor módulo elástico de cada eixo
    wy: float
    zx: float
    zy: float
    j: float
    cw: float
    xg: float
    yg: float
    x0: float
    y0: float
    avx: float                  # área de cisalhamento da força na direção x (mesas) e y (alma), para a análise
    avy: float
    i2: float                   # menor inércia principal (na cantoneira, a do eixo z)
    enrijecedor: float = 0.0
    nome: str = ""
    soldado: bool = False
    mesas: tuple[tuple[float, float], ...] = ()         # I monossimétrico: (largura, espessura) de cima e de baixo
    rmin_componente: float = 0.0                        # 2L e 2UC: menor raio de giração de um dos dois
    folga: float = 0.0                                  # 2L e 2UC: distância entre as costas
    componente: SecaoAco | None = None                  # 2UC e 2LU: um dos dois

    @property
    def rx(self) -> float:
        return math.sqrt(self.ix / self.area)

    @property
    def ry(self) -> float:
        return math.sqrt(self.iy / self.area)

    @property
    def rmin(self) -> float:
        return math.sqrt(self.i2 / self.area)

    @property
    def r0(self) -> float:
        return math.sqrt((self.ix + self.iy) / self.area + self.x0 ** 2 + self.y0 ** 2)


def _plastico(faixas: list[tuple[float, float, float]]) -> float:
    """Módulo plástico de faixas (início, fim, largura) ao longo da altura: Σ A·|distância à linha que divide a área|."""
    area = sum((b - a) * w for a, b, w in faixas)
    cortes = sorted({v for a, b, _ in faixas for v in (a, b)})
    abaixo, linha = 0.0, cortes[-1]
    for a, b in itertools.pairwise(cortes):
        largura = sum(w for c, d, w in faixas if c <= a and d >= b)
        if largura and abaixo + largura * (b - a) >= area / 2:
            linha = a + (area / 2 - abaixo) / largura
            break
        abaixo += largura * (b - a)
    z = 0.0
    for a, b, w in faixas:
        for c, d in ((a, min(b, linha)), (max(a, linha), b)):
            if d > c:
                z += w * (d - c) * abs((c + d) / 2 - linha)
    return z


def _chapas(forma: str, h: float, b: float, chapas: list[tuple[float, float, float, float]], raio: float = 0.0,
            filetes: tuple[tuple[float, float], ...] = (), **resto) -> SecaoAco:
    """Soma de retângulos (x0, x1, y0, y1) sem sobreposição e de raios de concordância, estes dados pelo centroide."""
    pecas = [((c - a) * (f - e), (a + c) / 2, (e + f) / 2, (c - a) * (f - e) ** 3 / 12, (f - e) * (c - a) ** 3 / 12)
             for a, c, e, f in chapas]
    af, i_f = A_FILETE * raio ** 2, I_FILETE * raio ** 4
    pecas += [(af, x, y, i_f, i_f) for x, y in filetes]
    area = sum(p[0] for p in pecas)
    xg, yg = sum(p[0] * p[1] for p in pecas) / area, sum(p[0] * p[2] for p in pecas) / area
    ix = sum(p[3] + p[0] * (p[2] - yg) ** 2 for p in pecas)
    iy = sum(p[4] + p[0] * (p[1] - xg) ** 2 for p in pecas)
    ixy = sum(p[0] * (p[1] - xg) * (p[2] - yg) for p in pecas)
    if abs(ixy) < 1e-12 * (ix + iy):
        ixy = 0.0
    zx = _plastico([(e, f, c - a) for a, c, e, f in chapas])
    zy = _plastico([(a, c, f - e) for a, c, e, f in chapas])
    # raios aos pares, simétricos: não movem a linha que divide a área (só o I os tem)
    zx += sum(af * abs(y - yg) for _, y in filetes)
    zy += sum(af * abs(x - xg) for x, _ in filetes)
    return SecaoAco(forma, h, b, raio=raio, area=area, ix=ix, iy=iy, ixy=ixy, wx=ix / max(yg, h - yg), wy=iy / max(xg, b - xg),
                    zx=zx, zy=zy, xg=xg, yg=yg, i2=principais(ix, iy, ixy)[1], **resto)


def secao_i(d: float, b: float, tw: float, tf: float, raio: float = 0.0, b_inf: float | None = None,
            tf_inf: float | None = None) -> SecaoAco:
    """I ou H; `b_inf` e `tf_inf` diferentes dão a seção monossimétrica. `b` e `tf` são da mesa de cima."""
    bi, ti = b if b_inf is None else b_inf, tf if tf_inf is None else tf_inf
    largura, meio = max(b, bi), max(b, bi) / 2
    chapas = [(meio - bi / 2, meio + bi / 2, 0, ti),
              (meio - tw / 2, meio + tw / 2, ti, d - tf), (meio - b / 2, meio + b / 2, d - tf, d)]
    c = C_FILETE * raio
    filetes = tuple((meio + s * (tw / 2 + c), y) for s in (-1, 1) for y in (ti + c, d - tf - c)) if raio else ()
    if raio:
        j = 2 * _mesa(b, tf) + (d - 2 * tf) * tw ** 3 / 3 + 2 * _encontro_t(tw, tf, raio)
    else:
        j = (b * tf ** 3 + bi * ti ** 3 + (d - tf - ti) * tw ** 3) / 3
    h0, isup, iinf = d - (tf + ti) / 2, tf * b ** 3 / 12, ti * bi ** 3 / 12
    s = _chapas("I", d, largura, chapas, raio, filetes, tw=tw, tf=tf, j=j, cw=0.0, x0=0.0, y0=0.0,
                avx=5 / 6 * (b * tf + bi * ti), avy=d * tw)
    if (b, tf) == (bi, ti):
        return replace(s, cw=s.iy * h0 ** 2 / 4)                                        # Anexo D
    ys = ti / 2 + h0 * isup / (isup + iinf)                                             # centro de cisalhamento
    return replace(s, cw=h0 ** 2 * isup * iinf / (isup + iinf), y0=ys - s.yg, mesas=((b, tf), (bi, ti)))


def virada(s: SecaoAco) -> SecaoAco:
    """O I de mesas diferentes com a de baixo em cima; os outros I ficam como estão."""
    if not s.mesas:
        return s
    return replace(s, tf=s.mesas[1][1], yg=s.h - s.yg, y0=-s.y0, mesas=s.mesas[::-1])


def _mesa(b: float, t: float) -> float:
    """Torção de uma mesa retangular com o efeito das pontas (El Darwish e Johnston, 1965)."""
    return b * t ** 3 / 3 - 0.21 * t ** 4 * (1 - t ** 4 / (12 * b ** 4))


def _encontro_t(tw: float, tf: float, r: float) -> float:
    """Acréscimo de torção no encontro da alma com a mesa: α·D⁴ (El Darwish e Johnston, 1965)."""
    alfa = -0.042 + 0.2204 * tw / tf + 0.1355 * r / tf - 0.0865 * tw * r / tf ** 2 - 0.0725 * (tw / tf) ** 2
    circulo = ((tf + r) ** 2 + tw * (r + tw / 4)) / (2 * r + tf)
    return alfa * circulo ** 4


def secao_u(d: float, b: float, tw: float, tf: float) -> SecaoAco:
    bm, h0 = b - tw / 2, d - tf                                                         # medidas da linha média
    e = 3 * bm ** 2 * tf / (6 * bm * tf + h0 * tw)
    cw = tf * bm ** 3 * h0 ** 2 / 12 * (3 * bm * tf + 2 * h0 * tw) / (6 * bm * tf + h0 * tw)      # Anexo D
    s = _chapas("U", d, b, [(0, b, 0, tf), (0, tw, tf, d - tf), (0, b, d - tf, d)], tw=tw, tf=tf,
                j=(2 * bm * tf ** 3 + h0 * tw ** 3) / 3, cw=cw, x0=0.0, y0=0.0, avx=5 / 3 * b * tf, avy=d * tw)
    return replace(s, x0=tw / 2 - e - s.xg)


def secao_l(h: float, b: float, t: float) -> SecaoAco:
    """Cantoneira com o canto embaixo, à esquerda. O empenamento é desprezado (as linhas médias se cruzam num ponto)."""
    s = _chapas("L", h, b, [(0, b, 0, t), (0, t, t, h)], tw=t, tf=t, j=(h + b - t) * t ** 3 / 3, cw=0.0, x0=0.0, y0=0.0,
                avx=5 / 6 * b * t, avy=5 / 6 * h * t)
    return replace(s, x0=t / 2 - s.xg, y0=t / 2 - s.yg)


def secao_t(d: float, b: float, tw: float, tf: float) -> SecaoAco:
    """T com a mesa em cima; empenamento desprezado."""
    s = _chapas("T", d, b, [((b - tw) / 2, (b + tw) / 2, 0, d - tf), (0, b, d - tf, d)], tw=tw, tf=tf,
                j=(b * tf ** 3 + (d - tf / 2) * tw ** 3) / 3, cw=0.0, x0=0.0, y0=0.0, avx=5 / 6 * b * tf, avy=5 / 6 * d * tw)
    return replace(s, y0=d - tf / 2 - s.yg)


def secao_2l(h: float, b: float, t: float, folga: float = 0.0, area: float | None = None) -> SecaoAco:
    """Duas cantoneiras em T, abas `b` em cima formando a mesa e abas `h` costa a costa, separadas pela chapa (`folga`). `h` e
    `b` da seção são os do conjunto; `tw` é a espessura de uma aba. `area` publicada de uma cantoneira, se houver."""
    um = secao_l(h, b, t)
    m = b + folga / 2
    s = _chapas("2L", h, 2 * b + folga, [(m - folga / 2 - b, m - folga / 2, h - t, h), (m + folga / 2, m + folga / 2 + b, h - t, h),
                                         (m - folga / 2 - t, m - folga / 2, 0, h - t), (m + folga / 2, m + folga / 2 + t, 0, h - t)],
                tw=t, tf=t, j=2 * um.j, cw=0.0, x0=0.0, y0=0.0, avx=5 / 3 * b * t, avy=5 / 3 * h * t)
    return replace(s, y0=h - t / 2 - s.yg, area=2 * (area or um.area), rmin_componente=um.rmin, folga=folga)


def secao_2u(um: SecaoAco, folga: float) -> SecaoAco:
    """Dois U iguais em forma de I, com a chapa entre as costas (`folga`). J e Cw são a soma dos dois soltos, a favor da segurança (D-3269)."""
    d = folga / 2 + um.xg
    iy, b = 2 * (um.iy + um.area * d ** 2), 2 * um.b + folga
    return SecaoAco("2UC", um.h, b, um.tw, um.tf, 0.0, 2 * um.area, 2 * um.ix, iy, 0.0, 2 * um.wx, 2 * iy / b, 2 * um.zx, 2 * um.area * d, 2 * um.j, 2 * um.cw,
                    b / 2, um.h / 2, 0.0, 0.0, 2 * um.avx, 2 * um.avy, min(2 * um.ix, iy), rmin_componente=um.rmin, folga=folga, componente=um)


def secao_par_em_u(um: SecaoAco, b: float, folga: float) -> SecaoAco:
    """MET.37: duas cantoneiras espelhadas, com `b` de fora a fora, sem ligação entre elas ao longo da barra: tudo é a soma das duas soltas (D-3830)."""
    dobro = {k: 2 * getattr(um, k) for k in ("area", "ix", "iy", "wx", "wy", "zx", "zy", "j", "cw", "avx", "avy", "i2")}
    return replace(um, forma="2LU", b=b, ixy=0.0, xg=b / 2, x0=0.0, rmin_componente=um.rmin, folga=folga, componente=um, **dobro)


def _cheio(b: float, h: float, r: float) -> tuple[float, float, float, float, float]:
    """Área, ix, iy, zx, zy do retângulo cheio de cantos arredondados."""
    a, c, i = A_FILETE * r ** 2, C_FILETE * r, I_FILETE * r ** 4
    return (b * h - 4 * a, b * h ** 3 / 12 - 4 * (i + a * (h / 2 - c) ** 2), h * b ** 3 / 12 - 4 * (i + a * (b / 2 - c) ** 2),
            b * h ** 2 / 4 - 4 * a * (h / 2 - c), h * b ** 2 / 4 - 4 * a * (b / 2 - c))


def secao_tubo_retangular(h: float, b: float, t: float, raio_externo: float | None = None) -> SecaoAco:
    re = 2 * t if raio_externo is None else raio_externo
    ri, rm = max(re - t, 0.0), max(re - t / 2, 0.0)
    area, ix, iy, zx, zy = (f - v for f, v in zip(_cheio(b, h, re), _cheio(b - 2 * t, h - 2 * t, ri)))
    am = (b - t) * (h - t) - (4 - math.pi) * rm ** 2                                    # área e perímetro da linha média
    pm = 2 * (b + h - 2 * t) - (8 - 2 * math.pi) * rm
    return SecaoAco("TR", h, b, t, t, re, area, ix, iy, 0.0, 2 * ix / h, 2 * iy / b, zx, zy,
                    4 * am ** 2 * t / pm + pm * t ** 3 / 3, 0.0, b / 2, h / 2, 0.0, 0.0, 2 * b * t, 2 * h * t, min(ix, iy))


def secao_tubo_circular(d: float, t: float) -> SecaoAco:
    v = d - 2 * t
    area, i, z = math.pi * (d ** 2 - v ** 2) / 4, math.pi * (d ** 4 - v ** 4) / 64, (d ** 3 - v ** 3) / 6
    return SecaoAco("TC", d, d, t, t, 0.0, area, i, i, 0.0, 2 * i / d, 2 * i / d, z, z, 2 * i, 0.0, d / 2, d / 2, 0.0, 0.0,
                    area / 2, area / 2, i)


def secao_redonda(d: float) -> SecaoAco:
    """Barra maciça: geometria exata do círculo."""
    a, i = math.pi * d ** 2 / 4, math.pi * d ** 4 / 64
    return SecaoAco("R", d, d, d, d, 0.0, a, i, i, 0.0, 2 * i / d, 2 * i / d, d ** 3 / 6, d ** 3 / 6, 2 * i, 0.0, d / 2, d / 2, 0.0, 0.0, 0.9 * a, 0.9 * a, i)


def linha_media_u(h: float, b: float, t: float, enrijecedor: float = 0.0, raio_interno: float | None = None,
                  lados: int = 8) -> list[tuple[float, float]]:
    """Linha média do U (ou Ue) dobrado, da ponta da mesa de baixo à da mesa de cima; cada dobra vira `lados` cordas."""
    r = (t if raio_interno is None else raio_interno) + t / 2
    x0, x1, y0, y1 = t / 2, b - t / 2, t / 2, h - t / 2
    cantos = [((x0, y0), math.pi * 1.5), ((x0, y1), math.pi)]
    if enrijecedor:
        pontas = [(x1, enrijecedor), (x1, h - enrijecedor)]
        cantos = [((x1, y0), 0.0), *cantos, ((x1, y1), math.pi / 2)]
    else:
        pontas = [(b, y0), (b, y1)]
    nos = [pontas[0]]
    for (x, y), inicio in cantos:                                                       # percorre no sentido horário
        cx, cy = x + (r if x == x0 else -r), y + (r if y == y0 else -r)
        nos += [(cx + r * math.cos(inicio - k * math.pi / 2 / lados), cy + r * math.sin(inicio - k * math.pi / 2 / lados))
                for k in range(lados + 1)]
    return [*nos, pontas[1]]


def secao_dobrada(h: float, b: float, t: float, enrijecedor: float = 0.0) -> SecaoAco:
    nos = linha_media_u(h, b, t, enrijecedor)
    p = propriedades_linha_media(nos, [(i, i + 1, t) for i in range(len(nos) - 1)])
    metade = p.area / 2
    trechos = [(math.dist(a, c) * t, (a[0] + c[0]) / 2, (a[1] + c[1]) / 2)              # trechos curtos para o módulo plástico
               for i in range(len(nos) - 1) for a, c in _dividir(nos[i], nos[i + 1], 40)]
    zx = sum(a * abs(y - h / 2) for a, _, y in trechos)
    acumulada = 0.0
    for a, linha, _ in sorted(trechos, key=lambda v: v[1]):
        acumulada += a
        if acumulada >= metade:
            break
    zy = sum(a * abs(x - linha) for a, x, _ in trechos)
    return SecaoAco("Ue" if enrijecedor else "U", h, b, t, t, 2 * t, p.area, p.ix, p.iy, 0.0, p.ix / max(p.yg, h - p.yg),
                    p.iy / max(p.xg, b - p.xg), zx, zy, p.j, p.cw, p.xg, p.yg, p.x0, 0.0, 5 / 3 * b * t, h * t, min(p.ix, p.iy),
                    enrijecedor)


def _dividir(a, b, n: int):
    pontos = [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n + 1)]
    return itertools.pairwise(pontos)


def de_perfil(p: Perfil) -> SecaoAco:
    h, b, tw, tf, area = p.h / 1000, p.b / 1000, p.tw / 1000, p.tf / 1000, p.area / 1e4
    if p.familia == pf.U_LAMINADO and p.categoria:
        return _u_proprio(p, secao_u(h, b, tw, tf))
    if p.familia in (pf.CAIXAO_U, pf.CAIXAO_UE):
        from estructo.aco.dobrados import secao_dobrada as caixao          # que importa este módulo
        return replace(caixao(p.forma, h, b / 2, tw, p.enrijecedor / 1000), nome=p.nome)
    if p.forma == "2L":
        folga = p.folga / 1000
        return replace(secao_2l(h, (b - folga) / 2, tw, folga, area / 2), nome=p.nome)
    if p.forma == "2UC":
        return replace(secao_2u(de_perfil(pf.componente(p)), p.folga / 1000), nome=p.nome)
    if p.forma == "2LU":
        return replace(secao_par_em_u(de_perfil(pf.componente(p)), b, p.folga / 1000), nome=p.nome)
    if p.forma == "I" and p.mesas:
        (bs, ts), (bi, ti) = ((b / 1000, t / 1000) for b, t in p.mesas)
        s = secao_i(h, bs, tw, ts, b_inf=bi, tf_inf=ti)
    elif p.forma == "T":
        s = secao_t(h, b, tw, tf)
        if p.raio:
            s = _t_com_raio(p, s)
    elif p.forma == "I":
        s = secao_i(h, b, tw, tf, raio_de_concordancia(p) if p.area else 0.0)
    elif p.forma == "TR":
        s = secao_tubo_retangular(h, b, tw)
    elif p.forma == "TC":
        s = secao_tubo_circular(h, tw)
    elif p.familia == pf.CABO:                               # D-4304: o pórtico tem um E só, e a área menor dá o E·A do cabo
        s, area = secao_redonda(h), area * cabos.E_DO_CABO / E
    elif p.forma == "R":
        s = secao_redonda(h)
    elif p.familia in (pf.U_DOBRADO, pf.UE_DOBRADO):
        s = secao_dobrada(h, b, tw, p.enrijecedor / 1000)
    elif p.forma == "L":
        s = secao_l(h, b, tw)
        if p.h != p.b:
            s = _l_desigual(p, s)
    else:
        s = _u_laminado(p.nome, secao_u(h, b, tw, tf))
    if area:
        s = replace(s, area=area)
    return replace(s, nome=p.nome, soldado=p.familia in pf.SOLDADOS)


def _u_laminado(nome: str, s: SecaoAco) -> SecaoAco:
    return _com_publicadas(s, *(v * e for v, e in zip(_U_LAMINADO[nome[2:]], (1e-8, 1e-8, 1e-6, 1e-2))))


def do_contorno(pontos) -> tuple[float, float, float, float, float]:
    """Área, ix, iy e o centroide (x, y) do polígono anti-horário, nos eixos do centroide (fórmulas do trapézio)."""
    a = sx = sy = ixx = iyy = 0.0
    for (x0, y0), (x1, y1) in itertools.pairwise([*pontos, pontos[0]]):
        c = x0 * y1 - x1 * y0
        a, sx, sy = a + c / 2, sx + (y0 + y1) * c / 6, sy + (x0 + x1) * c / 6
        ixx, iyy = ixx + (y0 * y0 + y0 * y1 + y1 * y1) * c / 12, iyy + (x0 * x0 + x0 * x1 + x1 * x1) * c / 12
    xg, yg = sy / a, sx / a
    return a, ixx - a * yg * yg, iyy - a * xg * xg, xg, yg


def _u_proprio(p: Perfil, s: SecaoAco) -> SecaoAco:
    """BP.1 (D-3570): o U laminado próprio não tem as propriedades publicadas; elas saem da seção com a mesa inclinada e os raios."""
    area, ix, iy, xg, _yg = do_contorno(pf.contorno(p))
    xg += s.b / 2                                                       # o contorno tem a origem no centro da caixa
    s = _com_publicadas(s, ix, iy, iy / max(xg, s.b - xg), xg)
    if p.mesa:
        s = _u_europeu(p, s)
    return replace(s, area=p.area / 1e4 or area, nome=p.nome)


def _l_desigual(p: Perfil, s: SecaoAco) -> SecaoAco:
    """BP.2b (D-3572): sem tabela de fábrica, as inércias da cantoneira de abas desiguais saem da seção com os raios; de cantos vivos, a da aba
    menor passa da publicada em até 3,5 %."""
    pontos = pf.contorno(p)
    _area, ix, iy, xg, yg = do_contorno(pontos)
    ixy = sum((x0 * y1 - x1 * y0) * (x0 * y1 + 2 * x0 * y0 + 2 * x1 * y1 + x1 * y0) for (x0, y0), (x1, y1) in
              itertools.pairwise([(x - xg, y - yg) for x, y in (*pontos, pontos[0])])) / 24
    xg, yg = xg + s.b / 2, yg + s.h / 2                                 # o contorno tem a origem no centro da caixa
    return replace(s, ix=ix, iy=iy, ixy=ixy, i2=principais(ix, iy, ixy)[1], wx=ix / max(yg, s.h - yg), wy=iy / max(xg, s.b - xg),
                   zx=s.zx * ix / s.ix, zy=s.zy * iy / s.iy, xg=xg, yg=yg, x0=s.tw / 2 - xg, y0=s.tw / 2 - yg)


def _t_com_raio(p: Perfil, s: SecaoAco) -> SecaoAco:
    """BP.2c: o T laminado, que não tem tabela de fábrica, sai do contorno com os raios. `raio` fica na seção: a alma dele conta inteira
    (NBR 8800:2024, 5.1.2.2)."""
    pontos, raio = pf.contorno(p), p.raio / 1000
    area, ix, iy, _xg, yg = do_contorno(pontos)
    yg += s.h / 2                                                       # o contorno tem a origem no centro da caixa
    return replace(s, raio=raio, area=area, ix=ix, iy=iy, i2=min(ix, iy), wx=ix / max(yg, s.h - yg), wy=2 * iy / s.b,
                   zx=_plastico_do_contorno([(y, -x) for x, y in pontos]), zy=_plastico_do_contorno(pontos), yg=yg, y0=s.h - s.tf / 2 - yg,
                   j=_mesa(s.b, s.tf) + (s.h - s.tf) * s.tw ** 3 / 3 + _encontro_t(s.tw, s.tf, raio))


def _u_europeu(p: Perfil, s: SecaoAco) -> SecaoAco:
    """BP.2a (D-3571): os módulos plásticos saem do contorno; J, Cw e o centro de cisalhamento, da linha média com a espessura da mesa
    que varia da raiz à ponta. No padrão americano ficam as contas de mesa constante, que são as da tabela publicada dele."""
    trechos, eixo = 20, s.tw / 2
    xs = [s.b - (s.b - eixo) * k / trechos for k in range(trechos + 1)]
    mesa = [(x, pf.espessura_da_mesa(p, x)) for x in xs]
    nos = [(x, t / 2) for x, t in mesa] + [(x, s.h - t / 2) for x, t in reversed(mesa)]
    t = [pf.espessura_da_mesa(p, (a + b) / 2) for a, b in itertools.pairwise(xs)]
    m = propriedades_linha_media(nos, [(k, k + 1, e) for k, e in enumerate([*t, s.tw, *reversed(t)])])
    pontos = pf.contorno(p)
    return replace(s, zx=_plastico_do_contorno([(y, x) for x, y in reversed(pontos)]), zy=_plastico_do_contorno(pontos), j=m.j, cw=m.cw,
                   x0=m.xg + m.x0 - s.xg)


def _plastico_do_contorno(pontos) -> float:
    """Módulo plástico do polígono anti-horário para a flexão em torno da linha vertical que divide a área ao meio."""
    def ate(linha: float) -> tuple[float, float]:
        """Área e momento estático, em torno da linha, da parte à esquerda dela."""
        corte = []
        for (x0, y0), (x1, y1) in itertools.pairwise([*pontos, pontos[0]]):
            if x0 <= linha:
                corte.append((x0 - linha, y0))
            if (x0 <= linha) != (x1 <= linha):
                corte.append((0.0, y0 + (y1 - y0) * (linha - x0) / (x1 - x0)))
        lados = [(a, b, a[0] * b[1] - b[0] * a[1]) for a, b in itertools.pairwise([*corte, *corte[:1]])]
        return sum(c for *_, c in lados) / 2, sum((a[0] + b[0]) * c for a, b, c in lados) / 6
    menor, maior = min(x for x, _ in pontos), max(x for x, _ in pontos)
    total = ate(maior)
    for _ in range(60):
        linha = (menor + maior) / 2
        menor, maior = (linha, maior) if ate(linha)[0] < total[0] / 2 else (menor, linha)
    fim = max(x for x, _ in pontos)
    return total[1] + total[0] * (fim - linha) - 2 * ate(linha)[1]


def _com_publicadas(s: SecaoAco, ix: float, iy: float, wy: float, xg: float) -> SecaoAco:
    return replace(s, ix=ix, iy=iy, i2=iy, wx=2 * ix / s.h, wy=wy, xg=xg, x0=s.x0 + s.xg - xg, zx=min(s.zx, s.zx * ix / s.ix),
                   zy=s.zy * iy / s.iy)


@cache
def secao(nome: str) -> SecaoAco:
    """Seção do catálogo (`perfis_metalicos.catalogo()`) pelo nome; na altura variável, a do meio da barra, que tem a área média."""
    return na_altura(nome, 0.5)


@lru_cache(maxsize=20000)
def na_altura(nome: str, t: float) -> SecaoAco:
    """A seção na fração `t` da barra, de 0 no início a 1 no fim."""
    return de_perfil(pf.na_altura(pf.perfil(nome), t))


pf.ao_mudar(secao.cache_clear)
pf.ao_mudar(na_altura.cache_clear)
