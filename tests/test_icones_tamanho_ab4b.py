"""AB.4b (06/12/2026, thread «APARENCIA E BOTÕES»): nenhum ícone do ribbon desenhado pequeno no quadro.

Pedido do Eng. Rodrigo (06/12/2026): «botões com ícones maiores». Texto, Medir distância, Modos de captura,
Reservatórios e Textos ocupavam 65–69 % do quadro de 24 px e pareciam menores que os vizinhos.
"""
from __future__ import annotations

from estructo_ui.tema import caminho_icone

LADO_MINIMO = 0.70      # maior lado da tinta / lado do quadro (os bons ficam entre 0,72 e 0,92)


def test_icones_do_ribbon_ocupam_o_quadro(qapp):
    from PySide6.QtCore import QByteArray, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    from estructo_ui.ribbon import ETAPAS

    n = 96
    nomes = {it.icone for e in ETAPAS for a in e.abas for g in a.grupos for it in g.itens}
    pequenos = {}
    for nome in sorted(nomes):
        img = QImage(n, n, QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        QSvgRenderer(QByteArray(caminho_icone(nome).read_bytes())).render(p)
        p.end()
        pontos = [(x, y) for y in range(n) for x in range(n) if img.pixelColor(x, y).alpha() > 40]
        xs = [x for x, _ in pontos]
        ys = [y for _, y in pontos]
        lado = max(max(xs) - min(xs), max(ys) - min(ys)) / n
        if lado < LADO_MINIMO:
            pequenos[nome] = round(lado, 2)
    assert not pequenos
