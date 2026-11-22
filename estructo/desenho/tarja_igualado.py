"""Tarja «Elemento IGUALADO» (pedido do Eng. Rodrigo, 21/11/2026, com a figura do BE13 do escritório). Sem Qt.

O elemento igualado a outro pelo «Igualar elementos similares» (`modelo.igualacao`) continua com o detalhe próprio no
editor de armaduras, mas quem vai para a prancha é o detalhe do grupo; para não confundir, o desenho dele leva uma tarja
vermelha grande na diagonal (de baixo à esquerda para cima à direita, como a figura) com o texto «Elemento IGUALADO».
A tarja fica num nível próprio («Tarja IGUALADO»), vermelho na tela (`cores_tela`).
"""
from __future__ import annotations

import math

from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.modelo.elementos import DesenhoPlanta

N_TARJA = 249
NOME_NIVEL = "Tarja IGUALADO"
TEXTO = "Elemento IGUALADO"
LARGURA = 0.16                 # largura da faixa / diagonal do desenho (figura do BE13)
EXCESSO = 0.06                 # a faixa passa das pontas da diagonal (fração dela)
OCUPACAO = 0.62                # comprimento do texto / diagonal
LARGURA_LETRA = 0.8            # largura média da letra (Romans) / altura, como `sapata_desenho.LARGURA_LETRA`


def tem_tarja(doc: dd.DocumentoDesenho) -> bool:
    return doc.nivel(N_TARJA) is not None


def tarjar(doc: dd.DocumentoDesenho, grupo: str = "") -> bool:
    """Põe a tarja sobre o desenho (uma vez só). `grupo`: o nome do detalhe do grupo («B1=B2»), guardado em
    `doc.aplicacao["igualado_em"]`. Devolve se pôs."""
    if tem_tarja(doc):
        return False
    c = dd.caixa(doc, so_visiveis=False)
    if c is None:
        return False
    x0, y0, x1, y1 = c
    dx, dy = x1 - x0, y1 - y0
    diag = math.hypot(dx, dy)
    if diag <= 0:
        return False
    u = (dx / diag, dy / diag)
    n = (-u[1], u[0])
    meio = ((x0 + x1) / 2, (y0 + y1) / 2)
    m = diag * (0.5 + EXCESSO)
    w = diag * LARGURA / 2
    cantos = [(meio[0] + s * m * u[0] + t * w * n[0], meio[1] + s * m * u[1] + t * w * n[1])
              for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    doc.niveis.append(dd.NivelDesenho(N_TARJA, NOME_NIVEL))
    doc.objetos.append(dd.ObjetoDesenho(nivel=N_TARJA, primitiva=Primitiva("Polilinha", cantos, fechada=True)))
    mm = doc.escala / 1000.0                                   # m do desenho por mm de papel
    comprimento = diag * OCUPACAO
    altura_mm = comprimento / (len(TEXTO) * LARGURA_LETRA * mm)
    altura_mm = min(altura_mm, 0.8 * 2 * w / mm)               # cabe na largura da faixa
    larg = len(TEXTO) * LARGURA_LETRA * altura_mm * mm
    h = altura_mm * mm
    ang = math.atan2(u[1], u[0])
    # a anotação guarda o canto de baixo à esquerda do texto
    p = (meio[0] - u[0] * larg / 2 - n[0] * h / 2, meio[1] - u[1] * larg / 2 - n[1] * h / 2)
    doc.objetos.append(dd.ObjetoDesenho(nivel=N_TARJA, anotacao=DesenhoPlanta(
        tipo="Texto", pontos=[p], texto=TEXTO, altura_texto=altura_mm, angulo=ang)))
    doc.aplicacao = dict(doc.aplicacao or {}, igualado_em=grupo)
    return True
