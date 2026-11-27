"""Detalhe do pilar inclinado desenhado na inclinação dele (pedido do Eng. Rodrigo, 27/11/2026 23h40 Cuiabá, com o
croqui dele: os níveis continuam horizontais e as barras sobem inclinadas, com as emendas ao longo do eixo; D-576).

O gerador do detalhe (`aplicacoes.pilar_detalhe`) desenha a elevação reta, com as cotas medidas ao longo do eixo a
partir da base (verdadeira grandeza, `armacao_modelo._ao_longo_do_eixo`). Aqui a elevação é levada à inclinação real
por uma transformação que preserva o comprimento de tudo que corre ao longo do eixo:

    X = x + (y − y_b)·sen α,   Y = y_b + (y − y_b)·cos α

Um segmento vertical de comprimento ℓ vira um segmento inclinado de α com a vertical e o mesmo comprimento ℓ
(√((ℓ sen α)² + (ℓ cos α)²) = ℓ), e a sua altura passa a ser ℓ·cos α = Δz, a do pavimento. Uma linha horizontal
continua horizontal (as linhas dos níveis), só deslocada para o eixo naquele nível. Os textos em pé giram de α para
acompanhar as barras. Os croquis das seções e dos estribos, à esquerda, não mudam (são cortes perpendiculares ao
eixo). A inclinação segue o lado real do topo (Eng. Rodrigo, 27/11/2026 23h46; `pilar_inclinado.sentido_no_detalhe`):
α > 0 desenha para a direita e α < 0 para a esquerda. Para a esquerda, a elevação toda anda para a direita o quanto
for preciso para o ponto mais à esquerda ficar onde estava, sem invadir os croquis.
Geometria analítica elementar. Sem Qt.
"""
from __future__ import annotations

import math
import re

from estructo.desenho import documento as dd

N_SECAO_PILAR = 228          # «Pilar (seção)»: os croquis das seções ficam à esquerda da elevação
MARGEM_SEPARACAO = 0.10      # m do desenho entre o croqui mais à direita e o começo da elevação
TOL = 1e-9
ESCALA = re.compile(r"^\s*1\s*:\s*\d+(?:[.,]\d+)?\s*$")   # o texto da escala («1:35»)


def _pontos(o: dd.ObjetoDesenho) -> list:
    if o.primitiva is not None:
        return list(o.primitiva.pontos)
    if o.ferro is not None:
        return list(o.ferro.pontos)
    if o.anotacao is not None:
        return list(o.anotacao.pontos)
    return []


def limite_da_elevacao(doc: dd.DocumentoDesenho) -> float:
    """x a partir do qual fica a elevação: à direita do croqui de seção mais à direita."""
    xs = [x for o in doc.objetos if o.nivel == N_SECAO_PILAR for x, _y in _pontos(o)]
    return (max(xs) if xs else 0.0) + MARGEM_SEPARACAO


def transformar(x: float, y: float, yb: float, s: float, c: float, x0: float = 0.0) -> tuple[float, float]:
    return x + (y - yb) * s + x0, yb + (y - yb) * c


def _da_elevacao(o: dd.ObjetoDesenho, x_sep: float) -> bool:
    pts = _pontos(o)
    return bool(pts) and min(p[0] for p in pts) >= x_sep


def inclinar(doc: dd.DocumentoDesenho, alfa: float, yb: float) -> bool:
    """Leva a elevação do detalhe à inclinação α (rad, com a vertical) em volta do nível da base `yb` (m do desenho).
    A moldura (que abraça os croquis e a elevação) cresce para conter o que andou. Devolve se mudou."""
    if abs(alfa) <= TOL:
        return False
    s, c = math.sin(alfa), math.cos(alfa)
    x_sep = limite_da_elevacao(doc)
    # para a esquerda, a elevação anda para a direita até o ponto mais à esquerda voltar ao lugar de antes
    elev = [p for o in doc.objetos if _da_elevacao(o, x_sep) for p in _pontos(o)]
    x0 = max(0.0, min(x for x, _y in elev) - min(x + (y - yb) * s for x, y in elev)) if elev else 0.0
    molduras, deslocados, escalas = [], [], []
    for o in doc.objetos:
        pts = _pontos(o)
        if not pts:
            continue
        xs = [p[0] for p in pts]
        if o.ferro is not None and o.ferro.faixa and min(q[0] for q in o.ferro.faixa[:2]) >= x_sep:
            # o estribo tem o desenho no croqui (à esquerda) e a faixa na elevação: só a faixa inclina
            fx = list(o.ferro.faixa)
            fx[0], fx[1] = transformar(*fx[0], yb, s, c, x0), transformar(*fx[1], yb, s, c, x0)
            o.ferro.faixa = fx
            faixa_feita = True
        else:
            faixa_feita = False
        if min(xs) < x_sep:
            fechada = o.primitiva is not None and (o.primitiva.fechada or (len(pts) > 3 and pts[0] == pts[-1]))
            if max(xs) > x_sep and fechada:
                molduras.append(o)                  # a moldura atravessa as duas partes: ajustada no fim
            continue
        if o.anotacao is not None and ESCALA.match(getattr(o.anotacao, "texto", "") or ""):
            # o texto da escala fica vertical, sem alteração (Eng. Rodrigo, 27/11/2026 23h49), e preso junto da linha
            # da moldura, à mesma distância de antes (23h50): ajustado no fim, depois que a moldura cresce
            escalas.append(o)
            continue
        novos = [transformar(x, y, yb, s, c, x0) for x, y in pts]
        if o.primitiva is not None:
            o.primitiva.pontos = novos
        elif o.ferro is not None:
            o.ferro.pontos = novos
            if o.ferro.faixa and not faixa_feita:
                fx = list(o.ferro.faixa)
                fx[0], fx[1] = transformar(*fx[0], yb, s, c, x0), transformar(*fx[1], yb, s, c, x0)
                o.ferro.faixa = fx
            if getattr(o.ferro, "chamada", None):
                o.ferro.chamada = list(transformar(*o.ferro.chamada, yb, s, c, x0))
        else:
            o.anotacao.pontos = novos
            if abs(abs(math.sin(o.anotacao.angulo)) - 1.0) < 1e-6:     # texto em pé: acompanha as barras
                o.anotacao.angulo = o.anotacao.angulo - alfa
        deslocados += novos
    x1_antes = max((x for o in molduras for x, _y in o.primitiva.pontos), default=None)
    if deslocados:
        x_max = max(x for x, _y in deslocados)
        for o in molduras:
            pts = o.primitiva.pontos
            x1 = max(x for x, _y in pts)
            novo_x1 = max(x1, x_max + MARGEM_SEPARACAO)
            o.primitiva.pontos = [(novo_x1 if abs(x - x1) < TOL else x, y) for x, y in pts]
    x1_depois = max((x for o in molduras for x, _y in o.primitiva.pontos), default=None)
    for o in escalas:
        dx = (x1_depois - x1_antes) if x1_antes is not None else x0
        o.anotacao.pontos = [(x + dx, y) for x, y in o.anotacao.pontos]
    doc.aplicacao = dict(doc.aplicacao or {}, inclinacao=alfa)
    return True


N_TEXTOS = 221               # «Cotas e textos»: a indicação vai no nível das notas («PREVER ARRANQUES»)
ALTURA_NOTA_MM = 2.0         # mm de papel, a mesma dos textos do detalhe (`pilar_detalhe.T`)
ENTRELINHA = 1.6             # × altura entre as linhas da nota
AFASTAMENTO_NOTA_MM = 5.0    # mm de papel abaixo do último croqui


def _cm(v: float) -> str:
    return f"{v * 100.0:.0f}"


def texto_da_nota(alfa: float, topo_dx: float, topo_dy: float) -> list[str]:
    """As linhas da nota do inclinado (D-576, pendente escolhido pelo Eng. Rodrigo em 27/11/2026 23h55): a inclinação
    com a vertical, em graus com duas casas e vírgula, e o deslocamento do topo em relação à base, em cm, por eixo."""
    graus = f"{math.degrees(abs(alfa)):.2f}".replace(".", ",")
    partes = [f"{e} = {_cm(v)} cm" for e, v in (("x", topo_dx), ("y", topo_dy)) if abs(v) > 1e-6]
    return ["PILAR INCLINADO", f"INCLINAÇÃO {graus}° COM A VERTICAL", "TOPO DESLOCADO DA BASE:", "; ".join(partes)]


def anotar(doc: dd.DocumentoDesenho, alfa: float, topo_dx: float, topo_dy: float, escala: float = 35.0) -> None:
    """Põe a nota do inclinado abaixo do último croqui das seções, alinhada à esquerda com eles, fora das barras e
    das cotas (regras de desenho técnico; textos afastados das linhas). `escala` é a da folha do detalhe (1:35):
    m do desenho por mm de papel = escala / 1000."""
    from estructo.desenho.documento import ObjetoDesenho
    from estructo.modelo.elementos import DesenhoPlanta
    x_sep = limite_da_elevacao(doc)
    croquis = [p for o in doc.objetos if o.nivel in (N_SECAO_PILAR, 220, 221, 229)
               and not (o.anotacao is not None and ESCALA.match(getattr(o.anotacao, "texto", "") or ""))
               for p in _pontos(o) if p[0] < x_sep]
    secoes = [p for o in doc.objetos if o.nivel == N_SECAO_PILAR for p in _pontos(o)]
    if not croquis or not secoes:
        return
    mm = escala / 1000.0
    x = min(q[0] for q in secoes)
    y = min(q[1] for q in croquis) - AFASTAMENTO_NOTA_MM * mm - ALTURA_NOTA_MM * mm
    for k, linha in enumerate(texto_da_nota(alfa, topo_dx, topo_dy)):
        doc.objetos.append(ObjetoDesenho(nivel=N_TEXTOS, anotacao=DesenhoPlanta(
            tipo="Texto", pontos=[(x, y - k * ENTRELINHA * ALTURA_NOTA_MM * mm)], texto=linha,
            altura_texto=ALTURA_NOTA_MM, angulo=0.0, fonte="Romans")))
