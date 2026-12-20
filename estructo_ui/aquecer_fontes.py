"""JA.24 (20/12/2026, frente JA): a 1ª procura de fonte de reserva do Qt numa linha à parte, logo depois da partida.

No notebook do Eng. Rodrigo (Windows) a 1ª calculadora aberta na sessão levava ~1 s a mais que as seguintes
(calculadora de viga: construtor 1,07 s na 1ª, 0,26 s na 2ª; na nuvem 0,14 s). Medido com
`tools/bench/fontes_primeira_vez.py`: é o custo da 1ª vez em que o Qt mede um caractere que a fonte da tela não tem
(os símbolos dos cartões, ⚙ ⬡ ▦ ✓ …): ele monta a lista das fontes de reserva do sistema (558 ms só no 1º símbolo;
os seguintes 0–2 ms). Feito antes, numa linha à parte, a 1ª calculadora não paga mais essa conta.

O banco de fontes do Qt tem trava própria e a medida de texto (`QFontMetrics`) pode rodar fora da linha da tela;
nenhum widget nasce aqui. A linha só começa depois que a janela principal aparece (`app.py`), para não disputar o
banco com a montagem dela.
"""
from __future__ import annotations

import threading

# os caracteres fora do latim que as janelas usam nos títulos, cartões, indicadores e botões
SIMBOLOS = "⚙≈⫽✓✗⬡⤓▦⟲⊓Øθφ→←↑↓·…▶◀▲▼✕○●◆□■△▽⊥∥∑√±×÷≤≥≠°²³µΔγψ★⚠⟳⤢⇄"


def _medir(fontes) -> None:
    from PySide6.QtGui import QFontMetrics
    for fonte in fontes:
        QFontMetrics(fonte).horizontalAdvance(SIMBOLOS)


def iniciar() -> threading.Thread:
    """Começa a medida numa linha de fundo (daemon) com a fonte da aplicação, normal e negrito; devolve a linha."""
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication
    base = QFont(QApplication.font())
    negrito = QFont(base)
    negrito.setBold(True)
    linha = threading.Thread(target=_medir, args=((base, negrito),), name="aquecer-fontes", daemon=True)
    linha.start()
    return linha
