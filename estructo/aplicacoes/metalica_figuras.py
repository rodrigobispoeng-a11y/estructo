"""AS.2z7: o que as figuras dos detalhes típicos têm em comum: a vista explodida com os parafusos levantados, a linha até o furo, o perfil das dobras com as
medidas e os ângulos, as chamadas em coluna e a montagem das vistas de um detalhe. Medidas em mm. Sem Qt."""
from __future__ import annotations

import math

import numpy as np

from estructo.aplicacoes import metalica_telha_detalhes as mt
from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.metalica_folha import (
    COTA_1,
    N_CHAPA,
    N_COTA,
    N_FURO,
    N_OCULTA,
    N_PERFIL,
    N_QUADRO,
    _Folha,
    _largura,
    _mm,
)
from estructo.desenho import documento as dd
from estructo.geometria import vista_de_solidos as vs
from estructo.modelo import fixacoes_fechamento as fx
from estructo.modelo import perfis_metalicos as pf

ESCALA = 5
EM_X = np.array([[0.0, 0.0, 1.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])                          # o contorno (y, z) levado ao longo de x
EM_Y = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 1.0, 0.0]])                          # o contorno (x, z) levado ao longo de y
ZERO = np.zeros(3)
NIVEIS = {"apoio": N_PERFIL, "telha": N_CHAPA, "painel": N_CHAPA, "rufo": N_CHAPA, "parafuso": N_FURO, "fita": N_OCULTA, "massa": N_OCULTA, "clipe": N_PERFIL}
AMPLIADO = 2.5               # os parafusos das perspectivas, para se verem
ENTRE_VISTAS_MM, LINHA = 10.0, 1.65 * sd.TEXTO_MM
TEXTO_LARGO_MM = 38.0        # das chamadas: o que passa quebra em mais linhas
SETA_MM, FORA_DO_DESENHO_MM, ALINHAR_MM = 3.5, 0.5, 6.0      # a seta mais curta; o cotovelo fora do desenho; os cotovelos que se alinham
UNIDADES, PRESAS = {"mm", "m", "%", "×"}, {"×", "Ue", "US", "W", "A", "E", "DE", "DA", "DO", "EM", "NA", "NO", "COM", "SEM", "POR", "ATÉ", "01x", "MÁX.", "MÍN."}


# --- peças no espaço --------------------------------------------------------------------------------------------------
def cavaleira(graus: float, reduz: float) -> np.ndarray:
    """A vista de frente com a profundidade y levada na direção `graus`, reduzida: para olhar de (−90, 0)."""
    a = math.radians(graus)
    return np.array([[1.0, reduz * math.cos(a), 0.0], [0.0, 1.0, 0.0], [0.0, reduz * math.sin(a), 1.0]])


def chapa(secoes, n=(0.0, 0.0, -2.0), tipo: str = "telha") -> vs.Corpo:
    """A chapa dobrada que passa pelas seções, todas com os mesmos pontos, com a espessura `n`."""
    s = [np.asarray(x, float) for x in secoes]
    b = [x + np.asarray(n, float) for x in s]
    m, faces = len(s[0]), []
    for p, q in zip(s, s[1:]):
        faces += [np.array([p[j], p[j + 1], q[j + 1], q[j]]) for j in range(m - 1)]
    for p, q in zip(b, b[1:]):
        faces += [np.array([p[j], q[j], q[j + 1], p[j + 1]]) for j in range(m - 1)]
    for p, q in ((s[0], b[0]), (b[-1], s[-1])):
        faces += [np.array([p[j], q[j], q[j + 1], p[j + 1]]) for j in range(m - 1)]
    for j in (0, m - 1):
        faces += [np.array([p[j], q[j], v[j], u[j]]) for p, q, u, v in zip(s, s[1:], b, b[1:])]
    return vs.corpo(faces, tipo=tipo)


def ao_longo(linha, y1: float, y2: float, n=(0.0, 0.0, -2.0), tipo: str = "telha") -> vs.Corpo:
    """A chapa de contorno (x, z), de y1 a y2."""
    return chapa([[(x, y, z) for x, z in linha] for y in (y1, y2)], n, tipo)


def mover(c: vs.Corpo, R, T=ZERO) -> vs.Corpo:
    return vs.corpo([f @ np.asarray(R, float).T + np.asarray(T, float) for f in c.faces], tipo=c.tipo)


def fita(linha, y: float, larga: float, sobe: float = 1.0) -> list[vs.Corpo]:
    """A fita por cima das ondas, em três tiras para sair cheia no desenho."""
    t = larga / 3
    return [ao_longo([(x, z + sobe) for x, z in linha], y + (k - 1.5) * t, y + (k - 0.5) * t, (0.0, 0.0, -0.8), "fita") for k in range(3)]


def cilindro(cx: float, cy: float, d: float, z0: float, z1: float, R=None, T=None, lados: int = 8) -> vs.Corpo:
    return vs.prisma([(cx + d / 2 * math.cos(2 * math.pi * k / lados), cy + d / 2 * math.sin(2 * math.pi * k / lados)) for k in range(lados)], z0, z1, R, T, tipo="parafuso")


def terca(perfil, y: float, x1: float, x2: float, topo: float = 0.0, vira: bool = False) -> vs.Corpo:
    """O perfil do apoio ao longo de x, com a mesa de cima em z = topo e o meio dela em y."""
    return vs.prisma([(y + a, topo + b) for a, b in contorno(perfil, vira)], x1, x2, EM_X, ZERO, tipo="apoio")


def contorno(perfil, vira: bool = False) -> list[tuple[float, float]]:
    """O do perfil em mm, com o meio da mesa em x = 0 e o topo em y = 0."""
    c = [(1000 * a, 1000 * b) for a, b in pf.contorno(perfil)]
    xs, ys = zip(*c)
    m, t = (min(xs) + max(xs)) / 2, max(ys)
    return [((m - a) if vira else (a - m), b - t) for a, b in c]


class Cena:
    """Os corpos de uma perspectiva e os parafusos levantados, com a linha até o furo."""

    def __init__(self, M=None) -> None:
        self.corpos: list[vs.Corpo] = []
        self.guias: list[tuple] = []
        self.M = None if M is None else np.asarray(M, float)

    def por(self, *corpos) -> Cena:
        self.corpos += corpos
        return self

    def parafuso(self, q, sobe: float, compr: float, n=(0.0, 0.0, 1.0), furos=(), grosso: float = 5.5, vezes: float = AMPLIADO):
        """O parafuso com o furo em q, levantado: a ponta fica a `sobe` do furo. Com `sobe` zero, a cabeça encosta. Devolve o alto da cabeça."""
        q, n = np.asarray(q, float), np.asarray(n, float) / np.linalg.norm(n)
        u = np.cross((0.0, 1.0, 0.0) if abs(n[1]) < 0.9 else (1.0, 0.0, 0.0), n)
        u /= np.linalg.norm(u)
        R = np.column_stack([u, np.cross(n, u), n])
        pe = q + n * (sobe + compr * vezes if sobe else 0.5)
        m = vezes
        self.corpos += [cilindro(0, 0, 14.0 * m, 0, 2.0 * m, R, pe), cilindro(0, 0, 9.0 * m, 2.0 * m, 7.0 * m, R, pe, 6)]
        if sobe:
            self.corpos += [cilindro(0, 0, grosso * m * 0.9, -compr * m, 0, R, pe, 6)]
            self.guias.append((pe - n * compr * m, q, [q, *(np.asarray(x, float) for x in furos)], R[:, :2] * 4.0 * m))
        return pe + n * 7.0 * m

    def desenhar(self, f: _Folha, k: float, x0: float, y0: float, de_onde=(-58.0, 30.0)):
        """Devolve a função do ponto no espaço para mm da vista e a caixa (mm)."""
        M = np.eye(3) if self.M is None else self.M
        em, caixa = perspectiva(f, self.corpos if self.M is None else [mover(c, M) for c in self.corpos], k, x0, y0, NIVEIS, de_onde)

        def no_papel(q):
            return em(M @ np.asarray(q, float))
        for a, b, furos, R in self.guias:
            f.reta(N_FURO, no_papel(a), no_papel(b), False)
            for q in furos:
                f.anel(N_FURO, [no_papel(q + R @ (math.cos(t), math.sin(t))) for t in np.linspace(0, 2 * math.pi, 12, endpoint=False)])
        return no_papel, caixa


def perspectiva(f: _Folha, corpos, k: float, x0: float, y0: float, niveis: dict, de_onde=(-58.0, 30.0)):
    """Os corpos com a origem em (x0, y0). Devolve a função do ponto no espaço para mm do detalhe e a caixa (mm)."""
    az, el = (math.radians(v) for v in de_onde)
    para = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
    direita = np.array([-math.sin(az), math.cos(az), 0.0])
    cima = np.cross(para, direita)
    ls = vs.perspectiva(corpos, direita, cima)
    f.em(x0, y0, k)
    for v in ls:
        f.reta(niveis.get(v.corpo.tipo, N_CHAPA), v.a, v.b)
    xs, ys = zip(*(q for v in ls for q in (v.a, v.b)))
    return (lambda q: (float(np.asarray(q, float) @ direita), float(np.asarray(q, float) @ cima))), (min(xs), min(ys), max(xs), max(ys))


# --- anotações --------------------------------------------------------------------------------------------------------
def nota(f: _Folha, textos, alvo, onde, lado: float) -> None:
    """A chamada com a seta no alvo (mm do detalhe) e o texto a `onde` (mm de papel da origem do detalhe)."""
    mv.chamada(f, textos, f.p(alvo), (f.x0 + onde[0] * f.mm, f.y0 + onde[1] * f.mm), lado)


def quebrar(textos, largura: float = TEXTO_LARGO_MM) -> list[str]:
    """As linhas da chamada, cada uma partida em outras de até `largura` (mm de papel), sem separar o número da unidade nem começar linha por ela."""
    saida: list[str] = []
    for texto in textos:
        partes: list[str] = []
        for w in texto.split():
            if partes and (w.rstrip(",") in UNIDADES or partes[-1].split()[-1] in PRESAS):
                partes[-1] += f" {w}"
            else:
                partes.append(w)
        n = len(partes)
        melhor: list = [(0, 0.0, [])] + [None] * n           # (linhas, o desequilíbrio delas, as linhas) até cada parte
        for b in range(1, n + 1):
            for a in range(b):
                linha = " ".join(partes[a:b])
                w = _largura(linha, sd.TEXTO_MM)
                if w <= largura or a == b - 1:
                    de, soma, linhas = melhor[a]
                    c = (de + 1, soma + w * w, [*linhas, linha])
                    if melhor[b] is None or c[:2] < melhor[b][:2]:
                        melhor[b] = c
        saida += melhor[n][2]
    return saida


def em_coluna(f: _Folha, caixa, notas) -> None:
    """As chamadas dos dois lados da vista, na ordem das alturas dos alvos, com o texto quebrado e encostado no desenho. `caixa`: a da peça (mm da vista), usada
    quando a vista ainda não tem desenho; `notas`: [(textos, alvo, lado)]. Dentro de `montar`, saem no fim da vista, para desviarem também das cotas."""
    adiadas = getattr(f, "chamadas_adiadas", None)
    if adiadas is not None:
        adiadas.append((f.x0, f.y0, f.k, caixa, notas))
        return
    _escrever(f, caixa, notas, f._desde)  # noqa: SLF001


def _escrever(f: _Folha, caixa, notas, desde: int) -> None:
    ocupado = _ocupado(f, f.objetos[desde:]) or [(*f.p(caixa[:2]), *f.p(caixa[2:]))]
    limpo = getattr(f, "sem_a_obra", str)                    # a folha da biblioteca tira o que é da obra antes de o texto quebrar
    for lado in (-1.0, 1.0):
        dele = sorted(((quebrar([v for x in t if (v := limpo(x))]), f.p(a)) for t, a, s in notas if s == lado), key=lambda x: -x[1][1])
        if dele:
            _de_um_lado(f, ocupado, dele, lado)


def _ocupado(f: _Folha, objetos) -> list[tuple]:
    """As caixas do que a vista já tem; a linha comprida vai em pedaços, para a inclinada não tomar a caixa inteira."""
    saida = []
    for o in objetos:
        if o.primitiva is not None and o.primitiva.tipo in ("Linha", "Polilinha"):
            pontos = [*o.primitiva.pontos, *(o.primitiva.pontos[:1] if o.primitiva.fechada else ())]
            retas = list(zip(pontos, pontos[1:]))
        elif o.anotacao is not None and o.anotacao.tipo == "Cota alinhada":
            retas = _da_cota(*(np.array(q[:2], float) for q in o.anotacao.pontos[:3]), 3.0 * f.mm)
        else:
            if dd.caixa_objeto(o) is not None:
                saida.append(f.caixa([o]))
            continue
        for a, b in retas:
            n = 1 if min(abs(a[0] - b[0]), abs(a[1] - b[1])) < 1e-9 else 12
            for k in range(n):
                u, v = (tuple(a[i] + (b[i] - a[i]) * t / n for i in (0, 1)) for t in (k, k + 1))
                saida.append((min(u[0], v[0]), min(u[1], v[1]), max(u[0], v[0]), max(u[1], v[1])))
    return saida


def _da_cota(p, q, meio, alto: float) -> list[tuple]:
    """As linhas da cota e a de cima do número, que fica `alto` acima da linha dela."""
    d = (q - p) / max(math.dist(p, q), 1e-9)
    if d[0] < -1e-9 or abs(d[0]) < 1e-9 and d[1] < 0:
        d = -d
    n = np.array([-d[1], d[0]])
    a, b = (v + n * ((meio - v) @ n) for v in (p, q))
    lados = (1, -1) if min(abs(d)) > 1e-6 else (1,)          # na inclinada o número pode ficar de qualquer lado
    return [(p, a), (q, b), (a, b), *((a + k * alto * n, b + k * alto * n) for k in lados)]


def _corta(a, b, caixa) -> bool:
    oc = mv.Ocupado()
    oc.reta(a, b)
    return oc.linhas(caixa) > 0


def _de_um_lado(f: _Folha, ocupado, dele, lado: float) -> None:
    mm = f.mm
    meias = [(LINHA * len(t) / 2 + 0.9) * mm for t, _a in dele]
    ys = [a[1] for _t, a in dele]
    for _ in range(40):                                      # afasta as que se encostam, por igual
        for i in range(len(ys) - 1):
            falta = meias[i] + meias[i + 1] - (ys[i] - ys[i + 1])
            if falta > 1e-3 * mm:
                ys[i] += falta / 2
                ys[i + 1] -= falta / 2
    xs = []                                                  # de cada cotovelo, medido para fora: fora do desenho na altura do texto e a seta não muito em pé
    for (_t, a), y, m in zip(dele, ys, meias):
        fora = [lado * c[2 if lado > 0 else 0] for c in ocupado if c[3] > y - m - 0.3 * mm and c[1] < y + m + 0.3 * mm]
        xs.append(max([lado * a[0] + max(SETA_MM * mm, 0.4 * abs(y - a[1])), *(v + FORA_DO_DESENHO_MM * mm for v in fora)]))
    for i in range(1, len(xs)):                              # os quase alinhados, alinhados
        for k in (i, i - 1):
            if 0 < xs[i - 1 if k == i else i] - xs[k] < ALINHAR_MM * mm:
                xs[k] = xs[i - 1 if k == i else i]
    larguras = [(3.2 + max(_largura(x, sd.TEXTO_MM) for x in t)) * mm for t, _a in dele]
    for _ in range(len(xs)):                                 # a seta de uma não passa pelo texto da outra
        for i, (_t, a) in enumerate(dele):
            for k, (y, m) in enumerate(zip(ys, meias)):
                if k != i and _corta((lado * a[0], a[1]), (xs[i], ys[i]), (xs[k], y - m, xs[k] + larguras[k], y + m)):
                    xs[i] = xs[k] = max(xs[i], xs[k])
    for (t, a), x, y in zip(dele, xs, ys):
        mv.chamada(f, t, a, (lado * x, y), lado)


def cota_ao_lado(f: _Folha, a, b, leva, texto: str) -> None:
    """A cota de a até b (mm da vista) levada por `leva`, com as linhas de extensão no sentido dela, como nas perspectivas."""
    u = ESCALA / f.k                                         # 1 mm de papel
    a2, b2, v = np.add(a, leva), np.add(b, leva), np.asarray(leva, float)
    v = v / np.linalg.norm(v)
    for p, q in ((a, a2), (b, b2)):
        f.reta(N_COTA, np.add(p, 1.0 * u * v), q + 1.0 * u * v)
    d = (b2 - a2) / math.dist(a2, b2)
    if d[0] < -1e-9 or abs(d[0]) < 1e-9 and d[1] < 0:
        a2, b2, d = b2, a2, -d
    f.reta(N_COTA, a2 - 1.2 * u * d, b2 + 1.2 * u * d)
    n = np.array([-d[1], d[0]])
    for p in (a2, b2):
        f.reta(N_COTA, p - 0.8 * u * (d + n), p + 0.8 * u * (d + n))
    cabe = math.dist(a2, b2) > (_largura(texto, sd.TEXTO_MM) + 1.0) * u
    meio = (a2 + b2) / 2 + 1.9 * u * n if cabe else a2 - (2.0 + _largura(texto, sd.TEXTO_MM) / 2) * u * d
    f.texto(N_COTA, texto, f.p(meio), angulo=math.atan2(d[1], d[0]))


def angulo(f: _Folha, v, a, b, texto: str, raio_mm: float = 5.0) -> None:
    """O arco do ângulo em v, entre a e b, com o valor do lado de dentro."""
    r = raio_mm * ESCALA / f.k
    t1, t2 = (math.atan2(q[1] - v[1], q[0] - v[0]) for q in (a, b))
    t2 = t1 + (t2 - t1 + math.pi) % (2 * math.pi) - math.pi
    f.prim(N_COTA, "Polilinha", [f.p((v[0] + r * math.cos(t), v[1] + r * math.sin(t))) for t in np.linspace(t1, t2, 13)])
    m, g = (t1 + t2) / 2, r + 3.6 * ESCALA / f.k
    f.texto(N_COTA, texto, f.p((v[0] + g * math.cos(m), v[1] + g * math.sin(m) - 0.5 * ESCALA / f.k)))


def dobras(f: _Folha, pontos, fora: float = 1.0, angulos=(), bainhas=(), textos=None, sem=(), troca=(), longe=(), diz_bainha: bool = False) -> None:
    """O perfil da chapa com a medida de cada trecho. `fora`: as cotas à esquerda (1) ou à direita de quem percorre os pontos. `angulos`: {vértice: texto};
    `bainhas`: as pontas (0, −1) dobradas sobre si; `textos`: {trecho: texto}; `sem`: trechos sem cota; `troca`: os de cota do outro lado; `longe`: os de cota
    mais afastada, para o ângulo caber; `diz_bainha`: escreve a medida das bainhas."""
    grossa(f, N_CHAPA, pontos, 1.2 / f.k)
    for i, (a, b) in enumerate(zip(pontos, pontos[1:])):
        if i not in sem:
            d = np.subtract(b, a) / math.dist(a, b)
            lado = -fora if i in troca else fora
            f.medida(a, b, (-d[1] * lado, d[0] * lado), COTA_1 + 3.0 * (i in longe), (textos or {}).get(i) or _mm(math.dist(a, b)))
    for i, t in dict(angulos).items():
        angulo(f, pontos[i], pontos[i - 1], pontos[i + 1], t)
    for i in bainhas:
        p, q = (pontos[0], pontos[1]) if i == 0 else (pontos[-1], pontos[-2])
        d = np.subtract(q, p) / math.dist(p, q)
        n = np.array([-d[1], d[0]]) * (-fora if i == 0 else fora)
        s = 2.6 / f.k
        a, b = np.add(p, s * n), np.add(p, s * n + fx.BAINHA * d)
        f.reta(N_CHAPA, p, a)
        f.reta(N_CHAPA, a, b)
        if diz_bainha:
            f.texto(N_COTA, _mm(fx.BAINHA), f.p((a + b) / 2 + 2.2 * ESCALA / f.k * n - (0.0, 1.0 * ESCALA / f.k)))


def grossa(f: _Folha, nivel: int, pontos, e: float = 1.0) -> None:
    """A chapa dobrada com a espessura à vista, à esquerda de quem percorre os pontos."""
    from shapely.geometry import LineString
    for a in getattr(g := LineString(pontos).buffer(e / 2, cap_style="flat", join_style="mitre"), "geoms", [g]):
        f.anel(nivel, list(a.exterior.coords)[:-1])


def massa(f: _Folha, q, r: float = 3.0) -> None:
    """O cordão de massa, cheio."""
    f.anel(N_OCULTA, [(q[0] + r * math.cos(k * math.pi / 4), q[1] + r * math.sin(k * math.pi / 4)) for k in range(8)])
    for v in (-0.5, 0.0, 0.5):
        m = r * math.sqrt(1 - v * v) * 0.9
        f.reta(N_OCULTA, (q[0] - m, q[1] + v * r), (q[0] + m, q[1] + v * r))


def fita_cortada(f: _Folha, pontos) -> None:
    """A fita de topo ou de lado, cheia: um quadrilátero riscado."""
    f.anel(N_OCULTA, pontos)
    a, b, c, d = (np.asarray(p, float) for p in pontos)
    n = max(2, int(math.dist(a, b) * f.k / ESCALA / 0.5))
    for k in range(1, n):
        f.reta(N_OCULTA, a + (b - a) * k / n, d + (c - d) * k / n)


def rebite(f: _Folha, q, fora) -> None:
    """O rebite pop com a cabeça em q, para o lado de `fora`, e o bulbo do outro."""
    n = np.asarray(fora, float)
    u = np.array([n[1], -n[0]])

    def p(a, b):
        return tuple(np.asarray(q, float) + a * u + b * n)
    f.anel(N_FURO, [p(-4, 0), p(4, 0), p(3, 1.8), p(-3, 1.8)])
    f.anel(N_FURO, [p(-2, 0), p(2, 0), p(2, -3), p(3.2, -5), p(2, -8), p(-2, -8), p(-3.2, -5), p(-2, -3)])


def isolante(f: _Folha, x0: float, x1: float, y0: float, y1: float, leva=None, em_pe: bool | None = None) -> None:
    """O símbolo do isolante dos manuais, de gotas alternadas, ao longo do lado maior. `leva`: do ponto do retângulo para o desenho, no corte inclinado e na
    perspectiva."""
    if min(x1 - x0, y1 - y0) < 3.0:
        return
    em_pe = y1 - y0 > x1 - x0 if em_pe is None else em_pe
    (a, b), (c, d) = ((y0, y1), (x0, x1)) if em_pe else ((x0, x1), (y0, y1))
    n = max(1, round((b - a) / (0.9 * (d - c))))
    passo, pontos = (b - a) / n, []
    for k in range(32 * n + 1):
        t = k / 32
        s, v = a + passo * (t + 0.11 * math.sin(4 * math.pi * t)), (c + d) / 2 - 0.48 * (d - c) * math.cos(2 * math.pi * t)
        q = (v, s) if em_pe else (s, v)
        pontos.append(f.p(leva(q) if leva else q))
    f.prim(N_OCULTA, "Polilinha", pontos)


def painel_em_pe(f: _Folha, e: float, y0: float, y1: float, x0: float = 0.0, cortado=(False, True)) -> None:
    """O painel cortado ao longo, com a face de dentro em x0; interrompido nas pontas `cortado` (de baixo, de cima)."""
    for x in (x0, x0 + e):
        f.reta(N_CHAPA, (x, y0), (x, y1))
    for y, aberto in zip((y0, y1), cortado):
        if aberto:
            mt.quebra(f, (x0, y), (x0 + e, y))
        else:
            f.reta(N_CHAPA, (x0, y), (x0 + e, y))
    isolante(f, x0 + 1, x0 + e - 1, y0 + 2, y1 - 2)


def tabela(f: _Folha, x: float, y: float, colunas, linhas, atual: int) -> None:
    """A tabela da espessura, com a da obra marcada. (x, y): o canto de cima à esquerda, em mm da vista."""
    u = ESCALA / f.k
    largos = [(mt._largura(max((c, *(v[i] for v in linhas)), key=len), 2.0) + 4.0) * u for i, c in enumerate(colunas)]
    xs, alto = [x + sum(largos[:i]) for i in range(len(largos) + 1)], 5.0 * u
    for k in range(len(linhas) + 2):
        f.reta(N_QUADRO, (xs[0], y - k * alto), (xs[-1], y - k * alto))
    for v in xs:
        f.reta(N_QUADRO, (v, y), (v, y - (len(linhas) + 1) * alto))
    for k, linha in enumerate((colunas, *linhas)):
        for i, t in enumerate(linha):
            f.texto(N_QUADRO, t, f.p(((xs[i] + xs[i + 1]) / 2, y - (k + 0.5) * alto)))
    if atual >= 0:                                           # a da obra, com a moldura dupla
        a, b, g = y - (atual + 1) * alto, y - (atual + 2) * alto, 0.5 * u
        f.anel(N_QUADRO, [(xs[0] + g, a - g), (xs[-1] - g, a - g), (xs[-1] - g, b + g), (xs[0] + g, b + g)])


def da_obra(e: float, valores) -> int:
    return next((k for k, v in enumerate(valores) if abs(v - e) < 0.6), -1)


# --- a montagem das vistas ----------------------------------------------------------------------------------------------
def _vista(f: _Folha, fazer, x: float, y: float) -> float:
    """A vista e, no fim, as chamadas dela. Devolve a ampliação."""
    n, f.chamadas_adiadas = len(f.objetos), []
    fazer(f, x, y)
    adiadas, f.chamadas_adiadas, volta = f.chamadas_adiadas, None, (f.x0, f.y0, f.k)
    for x0, y0, k, caixa, notas in adiadas:
        f.x0, f.y0, f.k = x0, y0, k
        _escrever(f, caixa, notas, n)
    f.x0, f.y0, f.k = volta
    return f.k


def montar(f: _Folha, x0: float, y0: float, filas) -> None:
    """As vistas de um detalhe em filas, com o canto de cima à esquerda em (x0, y0) e o nome de cada uma embaixo. `filas`: [[(nome, desenhar)]], e
    `desenhar(f, x, y)` faz a vista com a origem em (x, y) e a ampliação dela."""
    y = y0
    for fila in filas:
        medidas = []
        for _nome, fazer in fila:
            n, v = len(f.objetos), len(f.vistas)
            _vista(f, fazer, 0.0, 0.0)
            f.em(0.0, 0.0)
            medidas.append(f.caixa(f.objetos[n:]))
            del f.objetos[n:], f.vistas[v:]
            f.em(0.0, 0.0)
        x, fundo = x0, y - max(c[3] - c[1] for c in medidas)
        for (nome, fazer), c in zip(fila, medidas):
            n = len(f.objetos)
            k = _vista(f, fazer, x - c[0], fundo - c[1])
            f.em(0.0, 0.0)
            d = f.caixa(f.objetos[n:])
            if nome:
                texto = nome if nome.startswith("TABELA") else f"{nome}, 1:{_mm(ESCALA / k)}"
                f.texto(N_QUADRO, texto, ((d[0] + d[2]) / 2, fundo - 6.5 * f.mm))
                x = max(d[2], x0 + _largura(texto, sd.TEXTO_MM) * f.mm)
            else:
                x = d[2]
            x += ENTRE_VISTAS_MM * f.mm
        y = fundo - 14.0 * f.mm
