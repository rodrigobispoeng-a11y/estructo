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
    if not _por_tarja(doc, N_TARJA, NOME_NIVEL, TEXTO):
        return False
    doc.aplicacao = dict(doc.aplicacao or {}, igualado_em=grupo)
    return True


# --- tarja «Desenho fora do projeto» (pedido do Eng. Rodrigo, 25/11/2026) -------------------------------------------
# O detalhe tirado da folha de propósito (Delete/Excluir com confirmação) fica fora da emissão; para ficar bem claro, o
# desenho leva a mesma tarja diagonal vermelha, com outro texto, num nível próprio. Volta para uma folha: a tarja sai.
N_TARJA_FORA = 251                  # 248 é o dos blocos de EPS da treliçada (N_ENCHIMENTO)
NOME_NIVEL_FORA = "Tarja FORA DO PROJETO"
TEXTO_FORA = "Desenho fora do projeto"


def fora_do_projeto(doc: dd.DocumentoDesenho) -> bool:
    return doc.nivel(N_TARJA_FORA) is not None


def tarjar_fora(doc: dd.DocumentoDesenho) -> bool:
    """Põe a tarja «Desenho fora do projeto» (uma vez só). Devolve se pôs."""
    if fora_do_projeto(doc):
        return False
    return _por_tarja(doc, N_TARJA_FORA, NOME_NIVEL_FORA, TEXTO_FORA)


def tirar_tarja_fora(doc: dd.DocumentoDesenho) -> bool:
    """Tira a tarja «Desenho fora do projeto» (o detalhe voltou para uma folha). Devolve se tirou."""
    if not fora_do_projeto(doc):
        return False
    doc.objetos = [o for o in doc.objetos if o.nivel != N_TARJA_FORA]
    doc.niveis = [n for n in doc.niveis if n.numero != N_TARJA_FORA]
    return True


def _por_tarja(doc: dd.DocumentoDesenho, numero: int, nome_nivel: str, texto: str) -> bool:
    """A faixa vermelha na diagonal com o texto, no nível `numero` (a geometria da figura do BE13)."""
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
    doc.niveis.append(dd.NivelDesenho(numero, nome_nivel))
    doc.objetos.append(dd.ObjetoDesenho(nivel=numero, primitiva=Primitiva("Polilinha", cantos, fechada=True)))
    mm = doc.escala / 1000.0                                   # m do desenho por mm de papel
    comprimento = diag * OCUPACAO
    altura_mm = comprimento / (len(texto) * LARGURA_LETRA * mm)
    altura_mm = min(altura_mm, 0.8 * 2 * w / mm)               # cabe na largura da faixa
    larg = len(texto) * LARGURA_LETRA * altura_mm * mm
    h = altura_mm * mm
    ang = math.atan2(u[1], u[0])
    # a anotação guarda o canto de baixo à esquerda do texto
    p = (meio[0] - u[0] * larg / 2 - n[0] * h / 2, meio[1] - u[1] * larg / 2 - n[1] * h / 2)
    doc.objetos.append(dd.ObjetoDesenho(nivel=numero, anotacao=DesenhoPlanta(
        tipo="Texto", pontos=[p], texto=texto, altura_texto=altura_mm, angulo=ang)))
    return True
