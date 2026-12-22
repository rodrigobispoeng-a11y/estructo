"""Prévia da linha de chamada e do número da cota na tela (pedido do Eng. Rodrigo, 13/12/2026), comum ao modelador e
aos editores de documento: os caminhos do Qt a partir de `estructo.desenho.previa_chamada` (a conta, sem Qt).

Dois caminhos: o traço contínuo (chamada, patamar, ponta e letras) e o contorno tracejado da caixa onde o texto vai
ficar. A medida da fonte (altura da linha e linha de base) é a da fonte Romans da tela, lida uma vez."""
from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QPointF
from PySide6.QtGui import QFont, QFontMetricsF, QPainterPath, QPolygonF

from estructo.desenho import previa_chamada as pc


@lru_cache(maxsize=4)
def razoes_da_fonte(familia: str = "") -> tuple[float, float]:
    """(altura da linha, linha de base desde o topo) em alturas de maiúscula, como `TextoCad` mede o bloco."""
    from estructo_ui.desenho2d.anotacoes import fonte_na_tela
    fonte = QFont(familia or fonte_na_tela("Romans")[0])
    fonte.setPointSizeF(10.0)
    fm = QFontMetricsF(fonte)
    cap = fm.capHeight()
    if cap <= 0:
        return pc.ALTURA_LINHA, pc.BASE_LINHA
    return fm.height() / cap, fm.ascent() / cap


def _polilinhas(caminho: QPainterPath, polis) -> None:
    for pl in polis:
        if len(pl) >= 2:
            caminho.addPolygon(QPolygonF([QPointF(x, y) for x, y in pl]))


def caminhos(previa: pc.Previa) -> tuple[QPainterPath, QPainterPath]:
    """(traço contínuo, caixa tracejada) da prévia; o preenchimento da seta cheia e do ponto vem de `cheios`."""
    solido, caixa = QPainterPath(), QPainterPath()
    _polilinhas(solido, previa.linhas)
    _polilinhas(solido, previa.texto)
    if previa.caixa:
        _polilinhas(caixa, [previa.caixa])
    return solido, caixa


def cheios(previa: pc.Previa) -> QPainterPath:
    caminho = QPainterPath()
    for pl in previa.cheios:
        caminho.addPolygon(QPolygonF([QPointF(x, y) for x, y in pl]))
        caminho.closeSubpath()
    return caminho


def previa_do_desenho(d, cursor, mm: float) -> pc.Previa:
    """Prévia de um texto com chamada ou tag (`DesenhoPlanta` com a ponta já clicada) com o texto no cursor."""
    alt, base = razoes_da_fonte()
    return pc.chamada(tuple(d.pontos[0]), tuple(cursor), d.texto, d.altura_texto, mm, d.tipo,
                      getattr(d, "terminacao", "Seta cheia"), getattr(d, "margem", 0.0) if d.tipo == "Tag" else 0.0,
                      centrar=getattr(d, "estilo", "") == "ferro", tamanho_seta_mm=getattr(d, "tamanho_seta", 0.0),
                      alt_linha=alt, base=base)


def texto_da_cota(g, altura_mm: float, mm: float) -> QPainterPath:
    alt, base = razoes_da_fonte()
    caminho = QPainterPath()
    _polilinhas(caminho, pc.texto_da_cota(g, altura_mm, mm, alt, base))
    return caminho


def nuvem(p0, p1, mm: float) -> QPainterPath:
    """20/12/2026 (Eng. Rodrigo): a nuvem de revisão como vai ficar, do 1º canto até o cursor (os mesmos arcos em
    caligrafia que o desenho grava, `AnotacoesNucleo._caminho_nuvem`), para preencher na cor do marcador."""
    from estructo_ui.desenho2d.anotacoes import NUVEM_MM, AnotacoesNucleo
    caminho = QPainterPath()
    AnotacoesNucleo._caminho_nuvem(caminho, tuple(p0), tuple(p1), NUVEM_MM["arco"] * mm)
    return caminho
