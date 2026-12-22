"""Item 7 do 3º ranking de desempenho (13/12/2026): o redesenho da planta em passos.

O desenho de um pavimento inteiro é escrito como gerador (`yield` entre uma figura e outra, um desenho e outro, uma
etapa e outra). Quem desenha de uma vez (o comando, a troca de pavimento) só esgota o gerador: o código é um só e o
resultado é o mesmo. O pré-aquecimento das cenas dos outros pavimentos (M2b2, `cenas.py`) anda alguns milissegundos
por vez e devolve a vez à tela entre um passo e outro, em vez de parar a tela 0,1–1,3 s por pavimento (OBRA-7).
"""
from __future__ import annotations


def esgotar(gerador):
    """Anda o gerador até o fim e devolve o valor do `return` dele."""
    try:
        while True:
            next(gerador)
    except StopIteration as fim:
        return fim.value
