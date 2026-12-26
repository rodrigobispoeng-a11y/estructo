"""O pilar metálico nos detalhes de sapata e bloco (Eng. Rodrigo, 25/12/2026): a seção real dos perfis na planta e as arestas à vista deles nos
cortes, sem arranques nem «PREVER ARRANQUES». Com a placa de base no 3D (MET.20l), também ela, os chumbadores e o embutimento. Só para o pilar em perfil de aço; o de concreto segue o desenho de sempre. Sem Qt.
"""
from __future__ import annotations

import math

from estructo.fundacoes.placa_de_base import ARRUELA
from estructo.modelo.pecas_soldadas import COM_PLACA

SUAVE = math.cos(math.radians(20.0))          # vértice de círculo aproximado: não é aresta


def em_vista(contornos, eixo: str) -> tuple[list[tuple[float, float]], list[float]]:
    """([(u0, u1)] da projeção dos perfis, unida; as posições u das arestas verticais à vista). O corte A-A (eixo "x") é visto de baixo e o B-B
    (eixo "y"), da direita, como em `sapata_desenho.vista_alem`. O perfil não é cortado: aparece inteiro, e o da frente esconde o de trás."""
    secoes = [[(x, y) if eixo == "x" else (y, -x) for x, y in c] for c in contornos]        # (u, profundidade): a menor está na frente

    def frente(u: float) -> float:
        return min((wa + (u - ua) / (ub - ua) * (wb - wa) for c in secoes for (ua, wa), (ub, wb) in zip(c, c[1:] + c[:1])
                    if min(ua, ub) < u < max(ua, ub)), default=math.inf)
    us = set()
    for c in secoes:
        for (ua, wa), (u, w), (ub, wb) in zip(c[-1:] + c[:-1], c, c[1:] + c[:1]):
            d1, d2 = (u - ua, w - wa), (ub - u, wb - w)
            n = math.hypot(*d1) * math.hypot(*d2)
            lisa = n > 0 and (d1[0] * d2[0] + d1[1] * d2[1]) / n > SUAVE and d1[0] * d2[0] > 0
            if not lisa and w <= max(frente(u - 1e-6), frente(u + 1e-6)) + 1e-5:
                us.add(round(u, 5))
    faixas: list[list[float]] = []
    for u0, u1 in sorted((min(q[0] for q in c), max(q[0] for q in c)) for c in secoes):
        if faixas and u0 <= faixas[-1][1] + 1e-6:
            faixas[-1][1] = max(faixas[-1][1], u1)
        else:
            faixas.append([u0, u1])
    return [tuple(f) for f in faixas], sorted(us)


def na_planta(f, nivel: int, contornos) -> None:
    """A seção cheia, como a dos pilares, com o contorno do perfil."""
    from estructo.aplicacoes.sapata_desenho import COR_PILAR
    from estructo.desenho import documento as dd
    from estructo.modelo.elementos import DesenhoPlanta
    for c in contornos:
        f.objetos.append(dd.ObjetoDesenho(nivel=nivel, anotacao=DesenhoPlanta(
            tipo="Hachura", pontos=list(c), padrao_hachura="Sólida", cor=COR_PILAR, opacidade=1.0)))
        f.prim(nivel, "Polilinha", list(c), fechada=True)


def no_corte(f, nivel: int, contornos, eixo: str, z: float, topo: float, quebra: float) -> list[tuple[float, float]]:
    """Os perfis em vista do topo da fundação (`z`) à linha de interrupção (`topo`, com o zigue-zague de `quebra`). Devolve as faixas."""
    faixas, us = em_vista(contornos, eixo)
    for u in us:
        f.prim(nivel, "Linha", [(u, z), (u, topo)])
    for a, b in faixas:
        m = b - a
        f.prim(nivel, "Polilinha", [(a - 0.15 * m, topo), (a + 0.4 * m, topo), (a + 0.47 * m, topo + quebra), (a + 0.53 * m, topo - quebra),
                                    (a + 0.6 * m, topo), (b + 0.15 * m, topo)])
    return faixas


# --- a placa de base (MET.20l, D-3552) ----------------------------------------------------------------------------------
def placas_na_planta(f, nivel: int, placas) -> None:
    for p in placas:
        f.prim(nivel, "Polilinha", list(p.contorno), fechada=True)
        for c in p.chumbadores:
            f.prim(nivel, "Círculo", [c], raio=p.diametro / 2000)


def pe_do_perfil(placas, z: float) -> float:
    """Onde o perfil começa no corte: em cima da placa."""
    return z + max(((p.graute + p.espessura) / 1000 for p in placas), default=0.0)


def ponta_dos_chumbadores(placas, z: float, folga: float) -> float:
    """Até onde o toco do pilar sobe para a linha de interrupção passar acima dos chumbadores; 0 sem placa."""
    return max((z + p.ponta / 1000 + folga for p in placas), default=0.0)


def _no_corte(p, eixo: str):
    k = 0 if eixo == "x" else 1
    return min(q[k] for q in p.contorno), max(q[k] for q in p.contorno), sorted({round(q[k], 3) for q in p.chumbadores})


def placas_no_corte(f, nivel: int, placas, eixo: str, z: float) -> None:
    """Graute, placa, porcas e chumbadores, com a ponta de baixo do tipo deles. `z`: o topo da fundação."""
    def caixa(u0, u1, z0, z1):
        f.prim(nivel, "Polilinha", [(u0, z0), (u1, z0), (u1, z1), (u0, z1)], fechada=True)
    k = 0 if eixo == "x" else 1
    for p in placas:
        u0, u1, us = _no_corte(p, eixo)
        d, zg = p.diametro / 1000, z + p.graute / 1000
        zp, fundo, ponta = zg + p.espessura / 1000, z - p.embutimento / 1000, z + p.ponta / 1000
        if p.graute > 0:
            caixa(u0, u1, z, zg)
        caixa(u0, u1, zg, zp)
        meio = [sum(q[i] for q in p.chumbadores) / len(p.chumbadores) for i in (0, 1)]
        for u in us:
            caixa(u - 0.92 * d, u + 0.92 * d, zp, zp + ARRUELA + 1.6 * d)
            f.prim(nivel, "Polilinha", [(u - d / 2, zp + ARRUELA + 1.6 * d), (u - d / 2, ponta), (u + d / 2, ponta), (u + d / 2, zp + ARRUELA + 1.6 * d)])
            if p.raio > 0:                                       # o gancho em J vira para o meio do grupo, como no 3D
                q = min((c for c in p.chumbadores if abs(c[k] - u) < 0.0006), key=lambda c: abs(c[1 - k] - meio[1 - k]))
                vira = (meio[0] - q[0], meio[1] - q[1])
                s = vira[k] / (math.hypot(*vira) or 1.0)
                base = fundo + d / 2 + p.raio
                for r in (p.raio + d / 2, p.raio - d / 2):
                    arco = [(u + s * (p.raio - r * math.cos(a)), base - r * math.sin(a)) for a in (math.pi * i / 12 for i in range(13))]
                    f.prim(nivel, "Polilinha", [(arco[0][0], z), *arco, (arco[-1][0], base + 2 * d)])
                f.prim(nivel, "Linha", [(u + s * (2 * p.raio - d / 2), base + 2 * d), (u + s * (2 * p.raio + d / 2), base + 2 * d)])
                continue
            f.prim(nivel, "Polilinha", [(u - d / 2, z), (u - d / 2, fundo), (u + d / 2, fundo), (u + d / 2, z)])
            if p.tipo == COM_PLACA:
                caixa(u - 2 * d, u + 2 * d, fundo + d, fundo + d + ARRUELA)


def textos_da_placa(p) -> list[str]:
    from estructo.unidades import formatar_numero
    n = lambda v: formatar_numero(v, 1 if abs(v - round(v)) > 0.05 else 0)  # noqa: E731
    a, b = p.medidas
    return [f"PLACA {n(a)} × {n(b)} × {n(p.espessura)} mm", f"{len(p.chumbadores)} CHUMB. ø{p.bitola}, EMBUT. {n(p.embutimento)} mm"]


def chamar_placas(f, nivel: int, placas, eixo: str, z: float, t: float, choques=()) -> None:
    """A placa e os chumbadores escritos ao lado do pilar, com a seta na ponta do chumbador; placas iguais, uma vez. A mais à esquerda de várias
    chama para a esquerda. `choques`: o `colisao.chumbadores.Choque` de cada placa, que entra embaixo do texto dela."""
    from estructo.aplicacoes.sapata_desenho import TEXTO_MM
    from estructo.desenho.fonte_romans import largura_do_texto
    dos: dict = {}
    com = [(p, c.na_prancha) for p, c in zip(placas, choques)] if choques else [(p, []) for p in placas]
    for p, aviso in sorted(com, key=lambda q: _no_corte(q[0], eixo)[0]):
        dos[(tuple(textos_da_placa(p)), tuple(aviso))] = p                       # das iguais, a mais à direita
    for i, ((linhas, aviso), p) in enumerate(dos.items()):
        u0, u1, us = _no_corte(p, eixo)
        esq = len(dos) > 1 and i == 0
        s, u = (-1.0, us[0]) if esq else (1.0, us[-1])
        largura = max(largura_do_texto(x, TEXTO_MM * f.mm) for x in linhas + aviso)
        zc = z + p.ponta / 1000
        zl = zc + 1.0 * t
        ui = (u0 if esq else u1) + s * 1.2 * t
        for j, texto in enumerate(reversed(linhas)):
            f.texto(nivel, texto, (ui - largura if esq else ui, zl + 0.4 * t + TEXTO_MM * f.mm / 2 + j * 1.7 * t), alinhar="esquerda")
        for j, texto in enumerate(aviso):
            f.texto(nivel, texto, (ui - largura if esq else ui, zl - 0.4 * t - TEXTO_MM * f.mm / 2 - j * 1.7 * t), alinhar="esquerda")
        f.prim(nivel, "Polilinha", [(u, zc), (ui, zl), (ui + s * largura, zl)])
        g = math.atan2(zl - zc, ui - u)
        for a in (g + math.radians(25), g - math.radians(25)):
            f.prim(nivel, "Linha", [(u, zc), (u + 0.6 * t * math.cos(a), zc + 0.6 * t * math.sin(a))])
