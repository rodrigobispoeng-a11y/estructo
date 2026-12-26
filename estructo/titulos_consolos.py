"""PRE.5d: o lugar do nome do consolo na planta, sem cair sobre outro texto.

Cada nome tem o seu lugar de sempre junto da ponta do consolo; só sai dele quando encosta num título de viga, de pilar, de
laje ou de outro consolo, ou na seção de um pilar. Aí vai para o primeiro lugar livre, escorregando no sentido em que o consolo
aponta, e o que fica afastado ganha linha de chamada (Eng. Rodrigo, 26/12/2026). Em metros do modelo, com y para cima; `k` é um
milímetro de papel em metros. Só desenho: o modelo não muda."""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from estructo import planta as pl

FOLGA_LADO_MM = 2.0       # entre o título do consolo e o que está ao lado: não se lê como continuação dele
FOLGA_MM = 1.0            # e o que está em cima e embaixo
DIAMETRO_DESNIVEL_MM = 9.0             # o círculo do desnível depois da seção, com a folga
BARRA_MM = 1.0            # quanto a barra da seção do pilar passa embaixo das letras
ALCANCE_MM = 40           # até onde ele escorrega, de milímetro em milímetro
FOLGA_PONTA_MM = 1.0      # entre a ponta do consolo e o título
AFASTADO_MM = 2.0         # do contorno ao nome: daí em diante, com linha de chamada

Caixa = tuple[float, float, float, float]


@dataclass(frozen=True)
class Titulo:
    """Um título a colocar: o contorno do consolo, para onde ele aponta e o tamanho do texto."""
    contorno: tuple
    direcao: tuple[float, float]
    largura: float
    altura: float

    @property
    def deitado(self) -> bool:
        return abs(self.direcao[0]) > 0.5


def _caixas_do_texto(ponto, angulo: float | None, ini: float, fim: float, baixo: float, alto: float) -> list[Caixa]:
    """As caixas do texto que vai de `ini` a `fim` (m) ao longo do ângulo e de `baixo` a `alto` na outra direção, a partir de
    `ponto`. O inclinado sai em pedaços, para a caixa não cobrir o que está longe do texto."""
    ang = math.radians(angulo or 0.0)
    c, s = math.cos(ang), math.sin(ang)
    n = 1 if min(abs(s), abs(c)) < 0.05 else max(1, math.ceil((fim - ini) / (alto - baixo)))
    x, y = ponto
    passo = (fim - ini) / n
    return [pl._caixa_de([[(x + c * t - s * h, y + s * t + c * h) for t in (ini + passo * i, ini + passo * (i + 1))
                           for h in (baixo, alto)]]) for i in range(n)]


def _com_desnivel(ponto, angulo, fim: float, centro: float, desnivel, k: float) -> list[Caixa]:
    """O círculo do desnível, depois do texto que acaba em `fim`."""
    if desnivel is None:
        return []
    r = DIAMETRO_DESNIVEL_MM / 2.0 * k
    return _caixas_do_texto(ponto, angulo, fim, fim + 2.0 * r, centro - r, centro + r)


def _caixas_da_viga(f, k: float, denominador: float) -> list[Caixa]:
    """O título da viga: o nome e a seção juntos ou, com a seção levada pelo grip, cada um no seu lugar; e a seção própria
    dos trechos."""
    a = pl.ALTURAS_TEXTO_MM
    nome = len(f.titulo or "") * a["titulo"] * pl.CHAR_TITULO * k
    total = nome + (len(f.dimensao or "") + 1) * a["dimensao"] * pl.CHAR_TITULO * k
    alto = a["titulo"] * k
    ini = {"inicio": 0.0, "fim": -total}.get(f.ancora_rotulo, -total / 2.0)
    ponto, ang = f.posicao_rotulo, f.angulo_rotulo
    if f.deslocamento_dimensao is None:
        lugar, saida = ponto, _caixas_do_texto(ponto, ang, ini, ini + total, 0.0, alto)
    else:
        dx, dy = pl.deslocamento_na_escala(f.deslocamento_dimensao, denominador)
        lugar = (ponto[0] + dx, ponto[1] + dy)
        saida = _caixas_do_texto(ponto, ang, ini, ini + nome, 0.0, alto)
        saida += _caixas_do_texto(lugar, ang, ini + nome, ini + total, 0.0, alto)
    saida += _com_desnivel(lugar, ang, ini + total, alto / 2.0, f.desnivel, k)
    return saida


def _caixas_dos_trechos(f, k: float) -> list[Caixa]:
    """A seção própria de cada trecho da viga, em cima ou embaixo dela, com o círculo do desnível."""
    alto = pl.ALTURAS_TEXTO_MM["dimensao"] * k
    saida = []
    for ponto, ang, ancora, texto, desnivel, abaixo in f.dimensoes_trecho:
        largura = len(texto) * alto * pl.CHAR_TITULO
        inteira = largura + (DIAMETRO_DESNIVEL_MM * k if desnivel is not None else 0.0)
        ini = 0.0 if ancora == "inicio" else -inteira
        baixo = -2.0 * alto if abaixo else 0.0                   # embaixo, o texto desce a partir da face
        saida += _caixas_do_texto(ponto, ang, ini, ini + largura, baixo, baixo + (2.0 if abaixo else 1.0) * alto)
        saida += _com_desnivel(ponto, ang, ini + largura, baixo + alto / 2.0, desnivel, k)
    return saida


def obstaculos(figuras, denominador: float, com_texto=lambda tipo, parte: True) -> list[Caixa]:
    """As caixas em que o título do consolo não encosta, na escala 1:`denominador`: a seção dos pilares e os títulos e seções
    de pilares, vigas e lajes do pavimento ativo. `com_texto(tipo, "titulo" ou "dimensao")` diz o que aparece na vista."""
    k = denominador / 1000.0
    saida = []
    for f in pl.figuras_ativas(figuras, ("Pilar", "Viga", "Laje")):
        if f.tipo == "Pilar" and f.contornos:
            saida.append(pl._caixa_de(f.contornos))
        if f.tipo == "Viga" and f.dimensoes_trecho and com_texto(f.tipo, "dimensao"):
            saida += _caixas_dos_trechos(f, k)
        if not f.titulo or not com_texto(f.tipo, "titulo"):
            continue
        if f.tipo == "Viga":
            saida += _caixas_da_viga(f, k, denominador)
            continue
        if f.tipo == "Laje" and f.sem_contorno:
            continue
        if f.tipo == "Pilar":                                    # a barra de «40/40» desce abaixo das letras
            x0, y0, x1, y1 = pl._caixa_titulo_pilar(f, f.posicao_rotulo, k)
            caixa = x0, y0 - BARRA_MM * k, x1, y1
        else:
            caixa = pl.caixa_titulo_laje(f, f.posicao_rotulo, k)
        saida.append(caixa)
        if f.deslocamento_dimensao is not None:                  # a seção levada pelo grip: a caixa toda, no lugar novo
            dx, dy = pl.deslocamento_na_escala(f.deslocamento_dimensao, denominador)
            saida.append((caixa[0] + dx, caixa[1] + dy, caixa[2] + dx, caixa[3] + dy))
    return saida


def _lugares(t: Titulo, k: float):
    """O canto de cima à esquerda do texto em cada lugar, do preferido ao último."""
    folga = FOLGA_PONTA_MM * k
    xs, ys = [q[0] for q in t.contorno], [q[1] for q in t.contorno]
    ux, uy = t.direcao
    if t.deitado:                                       # sob a viga, depois da ponta; à esquerda do pilar o nome termina nela
        x = max(xs) + folga if ux > 0 else min(xs) - folga - t.largura
        lados = (min(ys) - folga, max(ys) + folga + t.altura)            # embaixo e, sem lugar, do outro lado da viga
    else:                                               # à direita do consolo, sem encostar no contorno
        x, y = min(t.contorno[1:3], key=lambda q: (round(q[1], 4), -q[0]))       # o canto de baixo da ponta
        x, lados = x + folga, (y - folga,)
    for y in lados:
        for n in range(ALCANCE_MM + 1):
            yield x + ux * n * k, y + uy * n * k


def _mais_perto(p, contorno) -> tuple[float, float]:
    """O ponto do contorno mais perto de `p`."""
    melhor = []
    for (ax, ay), (bx, by) in zip(contorno, (*contorno[1:], contorno[0])):
        dx, dy = bx - ax, by - ay
        t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
        melhor.append((ax + t * dx, ay + t * dy))
    return min(melhor, key=lambda q: math.dist(p, q))


def chamada(t: Titulo, canto: tuple[float, float], k: float):
    """((ponta do sublinhado, ponto no contorno), sublinhado) do nome posto em `canto`, ou None se ele está junto do consolo."""
    x, y = canto
    baixo = y - t.altura
    # entre a caixa do nome e o contorno, que não se cruzam: do canto de um ao lado do outro
    cantos = ((x, y), (x + t.largura, y), (x + t.largura, baixo), (x, baixo))
    distancias = [math.dist(p, _mais_perto(p, c)) for a, c in ((cantos, t.contorno), (t.contorno, cantos)) for p in a]
    if min(distancias) <= AFASTADO_MM * k:
        return None
    sublinhado = ((x, baixo), (x + t.largura, baixo))
    de = min(sublinhado, key=lambda p: math.dist(p, _mais_perto(p, t.contorno)))
    return (de, _mais_perto(de, t.contorno)), sublinhado


def _cruza(a, b, caixas) -> bool:
    """O segmento passa por alguma das caixas (linhas de um array)?"""
    ini, fim = np.zeros(len(caixas)), np.ones(len(caixas))
    livre = np.zeros(len(caixas), bool)
    for e in (0, 1):
        d = b[e] - a[e]
        if abs(d) < 1e-9:
            livre |= (caixas[:, e] >= a[e]) | (caixas[:, e + 2] <= a[e])
            continue
        t0, t1 = (caixas[:, e] - a[e]) / d, (caixas[:, e + 2] - a[e]) / d
        ini, fim = np.maximum(ini, np.minimum(t0, t1)), np.minimum(fim, np.maximum(t0, t1))
    return bool((~livre & (ini < fim)).any())


def colocar(titulos: Sequence[Titulo], ocupados: Sequence[Caixa], k: float) -> list[tuple[float, float]]:
    """O canto de cima à esquerda de cada nome, na ordem dada. Os dos consolos para cima e para baixo escolhem primeiro:
    ficam ao lado do consolo, e os outros têm mais lugar para onde ir. De preferência, a linha de
    chamada também não passa por outro texto. Sem lugar livre, o nome fica no de sempre."""
    lado, m = FOLGA_LADO_MM * k, FOLGA_MM * k
    caixas = np.array(ocupados, float).reshape(-1, 4)
    saida: list = [None] * len(titulos)
    for i in sorted(range(len(titulos)), key=lambda i: (titulos[i].deitado, i)):
        t = titulos[i]
        lugares = list(_lugares(t, k))
        px, py = zip(*lugares)
        # só o que está ao alcance dos lugares entra na conferência de cada um
        perto = caixas[(caixas[:, 0] < max(px) + t.largura + lado) & (caixas[:, 2] > min(px) - lado)
                       & (caixas[:, 1] < max(py) + m) & (caixas[:, 3] > min(py) - t.altura - m)]

        def livre(x: float, y: float) -> bool:
            return not ((perto[:, 0] < x + t.largura + lado) & (perto[:, 2] > x - lado)
                        & (perto[:, 1] < y + m) & (perto[:, 3] > y - t.altura - m)).any()

        def linha_livre(canto: tuple[float, float]) -> bool:
            linha = chamada(t, canto, k)
            return linha is None or not _cruza(*linha[0], perto)
        livres = [p for p in lugares if livre(*p)]
        saida[i] = x, y = next(filter(linha_livre, livres), (livres or lugares)[0])
        caixas = np.vstack([caixas, (x, y - t.altura, x + t.largura, y)])
    return saida
