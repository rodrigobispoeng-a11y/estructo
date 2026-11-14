"""Miniatura do desenho de um detalhe (P.7i, DOC-15): as linhas, círculos e arcos do documento e o eixo dos ferros,
encolhidos para caber no quadrado da pasta. Sem textos, cotas e tabelas (não se leem nesse tamanho). As barras em
azul, como na folha; o resto no traço do tema. Guardada por documento e revisão do histórico (H.4)."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap

from estructo_ui.tema import CORES

AZUL_FERRO = "#0040FF"                # ACI 160 (critério cor_ferro), como na folha
COR_VERIFICADO = "#2E7D32"            # P.7j: o símbolo verde do detalhe verificado
_CACHE: dict = {}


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


def miniatura_do_documento(doc, tamanho: int = 72, escuro: bool = False) -> QPixmap:
    chave = _chave(doc, tamanho, escuro)
    if chave in _CACHE:
        return _CACHE[chave]
    from estructo.desenho import documento as dd
    imagem = QPixmap(tamanho * 2, tamanho * 2)
    imagem.setDevicePixelRatio(2)
    imagem.fill(QColor(CORES.fundo_vista_escuro if escuro else CORES.fundo_vista))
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
        traco = QPen(QColor(CORES.texto_vista_escuro if escuro else CORES.texto_secundario), 0.8)
        ferro = QPen(QColor(AZUL_FERRO), 0.9)
        for g, e_ferro in _geometria(doc):
            p.setPen(ferro if e_ferro else traco)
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
