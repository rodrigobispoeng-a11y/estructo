"""Miniatura do desenho de um detalhe (P.7i, DOC-15): as linhas, círculos e arcos do documento e o eixo dos ferros,
encolhidos para caber no quadrado da pasta. Sem textos, cotas e tabelas (não se leem nesse tamanho). Com as cores
da prévia principal (fundo preto e a paleta da tela, 23/11/2026). Guardada por documento e revisão do histórico (H.4)."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap

from estructo_ui.tema import CORES

AZUL_FERRO = "#0040FF"                # ACI 160 (critério cor_ferro), como na folha
COR_VERIFICADO = "#2E7D32"            # P.7j: o símbolo verde do detalhe verificado
_CACHE: dict = {}
# Revisão do código, V4 (10/12/2026): cada revisão de cada detalhe deixava a sua miniatura para sempre; agora ficam
# as MAX_MINIATURAS usadas por último (a pasta mostra bem menos que isso de uma vez).
MAX_MINIATURAS = 200


def _chave(doc, tamanho: int, escuro: bool):
    return (doc.id, doc.revisao, len(doc.objetos), getattr(doc, "verificacao", ""), tamanho, escuro)


def _geometria(doc):
    """(primitiva, é ferro) dos objetos visíveis que têm traço."""
    from estructo.desenho import documento as dd
    for o in doc.visiveis():
        if o.tabela is not None or o.anotacao is not None:
            continue
        g = dd.geometria(o)
        if g is not None:
            yield g, o.ferro is not None or "barra" in (doc.nivel(o.nivel).nome.lower() if doc.nivel(o.nivel) else "")


FUNDO_PREVIA = "#000000"


def _geometria_com_cor(doc):
    """(primitiva, cor da tela, é ferro): a cor ACI que a prévia dá pelo tipo do detalhe, o nível e o objeto."""
    from estructo.desenho import documento as dd
    from estructo.desenho.cores_tela import aci_na_tela
    from estructo.desenho.esquema_plotagem import cor_aci
    tipo = (doc.aplicacao or {}).get("tipo", "") if isinstance(doc.aplicacao, dict) else ""
    for o in doc.visiveis():
        if o.tabela is not None or o.anotacao is not None:
            continue
        g = dd.geometria(o)
        if g is None:
            continue
        n = doc.nivel(o.nivel)
        aci = aci_na_tela(tipo, n.nome if n else "", "ferro" if o.ferro is not None else "linha")
        yield g, (cor_aci(aci, True) if aci else AZUL_FERRO if o.ferro is not None else "#FFFFFF"), o.ferro is not None


def miniatura_do_documento(doc, tamanho: int = 72, escuro: bool = False) -> QPixmap:
    chave = _chave(doc, tamanho, escuro)
    if chave in _CACHE:
        _CACHE[chave] = _CACHE.pop(chave)       # usada agora: vai para o fim (a mais recente)
        return _CACHE[chave]
    from estructo.desenho import documento as dd
    imagem = QPixmap(tamanho * 2, tamanho * 2)
    imagem.setDevicePixelRatio(2)
    # pedido do Eng. Rodrigo (23/11/2026 19h51): as miniaturas com as cores da prévia principal (fundo preto e a
    # paleta de tela dos editores, `cores_tela`)
    imagem.fill(QColor(FUNDO_PREVIA))
    p = QPainter(imagem)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    t = float(tamanho)
    p.setPen(QPen(QColor(CORES.borda), 1))
    p.drawRect(QRectF(0.5, 0.5, t - 1, t - 1))
    sem_tabelas = [o for o in doc.visiveis() if o.tabela is None and o.anotacao is None]
    caixas = [c for c in (dd.caixa_objeto(o) for o in sem_tabelas) if c is not None]
    if caixas:
        x0, y0 = min(c[0] for c in caixas), min(c[1] for c in caixas)
        x1, y1 = max(c[2] for c in caixas), max(c[3] for c in caixas)
        margem = t * 0.08
        k = min((t - 2 * margem) / max(x1 - x0, 1e-9), (t - 2 * margem) / max(y1 - y0, 1e-9))
        ox = margem + ((t - 2 * margem) - (x1 - x0) * k) / 2
        oy = margem + ((t - 2 * margem) - (y1 - y0) * k) / 2

        def q(x, y):                                     # y do desenho para cima, da tela para baixo
            return QPointF(ox + (x - x0) * k, t - oy - (y - y0) * k)
        for g, cor, e_ferro in _geometria_com_cor(doc):
            p.setPen(QPen(QColor(cor), 0.9 if e_ferro else 0.8))
            if g.tipo == "Círculo":
                c, r = g.pontos[0], g.raio * k
                p.drawEllipse(q(*c), r, r)
            elif g.tipo == "Arco":
                (cx, cy), r = g.pontos[0], g.raio
                passos = max(4, int(abs(g.varredura) / (math.pi / 16)))
                caminho = QPainterPath(q(cx + r * math.cos(g.inicio), cy + r * math.sin(g.inicio)))
                for i in range(1, passos + 1):
                    a = g.inicio + g.varredura * i / passos
                    caminho.lineTo(q(cx + r * math.cos(a), cy + r * math.sin(a)))
                p.drawPath(caminho)
            elif len(g.pontos) >= 2:
                caminho = QPainterPath(q(*g.pontos[0]))
                for pt in g.pontos[1:]:
                    caminho.lineTo(q(*pt))
                if g.fechada:
                    caminho.closeSubpath()
                p.drawPath(caminho)
    if getattr(doc, "verificacao", "") == "Verificada":
        _cadeado(p, t)
    p.end()
    _CACHE[chave] = imagem
    while len(_CACHE) > MAX_MINIATURAS:           # a usada há mais tempo sai
        del _CACHE[next(iter(_CACHE))]
    return imagem


def _cadeado(p: QPainter, t: float) -> None:
    """P.7j (DOC-22): o cadeado verde no canto da miniatura do detalhe verificado, contra edição acidental."""
    lado = max(10.0, t * 0.24)
    x, y = t - lado - 2, t - lado - 2
    p.setPen(QPen(QColor("#FFFFFF"), 1))
    p.setBrush(QColor(COR_VERIFICADO))
    p.drawRoundedRect(QRectF(x, y, lado, lado), 2, 2)
    corpo = QRectF(x + lado * 0.22, y + lado * 0.46, lado * 0.56, lado * 0.40)
    p.setPen(QPen(QColor("#FFFFFF"), max(1.0, lado * 0.09)))
    p.setBrush(QColor("#FFFFFF"))
    p.drawRect(corpo)
    p.setBrush(QColor(0, 0, 0, 0))
    p.drawArc(QRectF(x + lado * 0.30, y + lado * 0.16, lado * 0.40, lado * 0.50), 0, 180 * 16)


def miniatura_do_alvo(edificios, alvo, tamanho: int, escuro: bool) -> QPixmap | None:
    """Fornecedor do navegador: o documento do alvo (pelo `ref`) em qualquer edifício do projeto."""
    for e in edificios:
        doc = next((d for d in e.documentos if d.id == alvo.ref), None)
        if doc is not None:
            return miniatura_do_documento(doc, tamanho, escuro)
    return None
