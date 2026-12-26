"""PRE.5d: o lugar do título do consolo (nome e medidas) na planta, sem cair sobre outro texto.

Cada título tem o seu lugar de sempre junto da ponta do consolo; só sai dele quando encosta num título de viga, de pilar, de
laje ou de outro consolo, ou na seção de um pilar. Aí vai para o primeiro lugar livre, sem se afastar da ponta: o da direita
passa para depois da ponta, sob a viga, e todos escorregam no sentido em que o consolo aponta. Em metros do modelo, com y para
cima; `k` é um milímetro de papel em metros. Só desenho: o modelo não muda."""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from estructo import planta as pl

FOLGA_LADO_MM = 2.0       # entre o título do consolo e o que está ao lado: não se lê como continuação dele
FOLGA_MM = 1.0            # e o que está em cima e embaixo
DIAMETRO_DESNIVEL_MM = 9.0             # o círculo do desnível depois da seção, com a folga
ALCANCE_MM = 40           # até onde ele escorrega, de milímetro em milímetro
FOLGA_PONTA_MM = 1.0      # entre a ponta do consolo e o título
ALTURA_TITULO_PILAR_MM = 9.0         # nome e medidas do pilar, à direita dele, que o título do consolo não cobre

Caixa = tuple[float, float, float, float]


@dataclass(frozen=True)
class Titulo:
    """Um título a colocar: o contorno do consolo, para onde ele aponta e o tamanho do texto."""
    contorno: tuple
    direcao: tuple[float, float]
    largura: float
    altura: float
    no_pilar: bool = True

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
        caixa = pl._caixa_titulo_pilar(f, f.posicao_rotulo, k) if f.tipo == "Pilar" else pl.caixa_titulo_laje(f, f.posicao_rotulo, k)
        saida.append(caixa)
        if f.deslocamento_dimensao is not None:                  # a seção levada pelo grip: a caixa toda, no lugar novo
            dx, dy = pl.deslocamento_na_escala(f.deslocamento_dimensao, denominador)
            saida.append((caixa[0] + dx, caixa[1] + dy, caixa[2] + dx, caixa[3] + dy))
    return saida


def _lugares(t: Titulo, k: float):
    """O canto de cima à esquerda do texto em cada lugar, do preferido ao último."""
    folga = FOLGA_PONTA_MM * k
    xs, ys = [q[0] for q in t.contorno], [q[1] for q in t.contorno]
    x, y = min(t.contorno[1:3], key=lambda q: (round(q[1], 4), -q[0]))       # o canto de baixo da ponta
    ux, uy = t.direcao
    if ux < -0.5:                                       # à esquerda do pilar: o título termina na ponta
        x = min(xs) - folga - t.largura
    elif ux > 0.5 and t.no_pilar:                       # à direita: sob o título do pilar
        x, y = min(xs) + folga, y - ALTURA_TITULO_PILAR_MM * k
    else:                                               # ao lado do consolo, sem encostar no contorno
        x += folga
    y -= folga
    yield x, y
    if ux > 0.5:                                        # depois da ponta, sob a viga
        x, y = max(xs) + folga, min(ys) - folga
        yield x, y
    for n in range(1, ALCANCE_MM + 1):
        yield x + ux * n * k, y + uy * n * k
    if t.deitado:                                       # do outro lado da viga
        y = max(ys) + folga + t.altura
        for n in range(ALCANCE_MM + 1):
            yield x + ux * n * k, y + uy * n * k


def colocar(titulos: Sequence[Titulo], ocupados: Sequence[Caixa], k: float) -> list[tuple[float, float]]:
    """O canto de cima à esquerda de cada título, na ordem dada. Os dos consolos para cima e para baixo escolhem primeiro:
    ficam ao lado do consolo, e os outros têm mais lugar para onde ir. Sem lugar livre, o título fica no de sempre."""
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
        saida[i] = x, y = next(
            ((x, y) for x, y in lugares
             if not ((perto[:, 0] < x + t.largura + lado) & (perto[:, 2] > x - lado)
                     & (perto[:, 1] < y + m) & (perto[:, 3] > y - t.altura - m)).any()), lugares[0])
        caixas = np.vstack([caixas, (x, y - t.altura, x + t.largura, y)])
    return saida
