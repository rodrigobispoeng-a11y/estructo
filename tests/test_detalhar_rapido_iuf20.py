"""IU.F20 (06/12/2026): o teste de colisão dos textos dos pilares olha só os itens que tocam a caixa do outro lado;
a resposta é a da conta completa (oráculo: todos com todos, escrito aqui)."""
import random

from estructo.aplicacoes import pilar_detalhe as pd


def _todos_com_todos(A, B) -> bool:
    for _t, p, cp in A[0]:
        for _u, q, cq in B[0]:
            if pd._toca(cp, cq) and not pd._separados(p, q):
                return True
        for s, cs in B[1]:
            if pd._toca(cp, cs) and not pd._separados(p, s):
                return True
    for _t, p, cp in B[0]:
        for s, cs in A[1]:
            if pd._toca(cp, cs) and not pd._separados(p, s):
                return True
    return False


def _caixa(pts):
    xs, ys = [x for x, _y in pts], [y for _x, y in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _formas(g, n):
    textos, linhas = [], []
    for _ in range(n):
        x, y = g.uniform(0, 10), g.uniform(0, 10)
        w, h = g.uniform(0.2, 1.5), g.uniform(0.1, 0.4)
        p = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
        textos.append(("T", p, _caixa(p)))
        a, b = (g.uniform(0, 10), g.uniform(0, 10)), (g.uniform(0, 10), g.uniform(0, 10))
        linhas.append(([a, b], _caixa([a, b])))
    return textos, linhas


def test_mesma_resposta_que_todos_com_todos():
    g = random.Random(20)
    vistos = set()
    for _ in range(400):
        A, B = _formas(g, g.randint(0, 6)), _formas(g, g.randint(0, 6))
        r = _todos_com_todos(A, B)
        vistos.add(r)
        assert pd._colide(A, B) is r
    assert vistos == {True, False}
