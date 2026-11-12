"""P.1e3: índice espacial em grade do editor 2D. Oráculo: a força bruta (toda caixa conferida contra a consulta)."""
import random

import pytest

from estructo.desenho.indice_espacial import CELULAS_MAX, IndiceEspacial


def _toca(c, q):
    return c[0] <= q[2] and c[2] >= q[0] and c[1] <= q[3] and c[3] >= q[1]


def test_consulta_igual_a_forca_bruta_com_insercao_troca_e_remocao():
    rnd = random.Random(7)
    idx, caixas = IndiceEspacial(0.5), {}
    for k in range(400):
        x, y = rnd.uniform(-10, 10), rnd.uniform(-10, 10)
        c = (x, y, x + rnd.uniform(0, 3), y + rnd.uniform(0, 3))
        idx.inserir(f"o{k}", c)
        caixas[f"o{k}"] = c
    for k in range(0, 400, 3):                       # troca de caixa (mover) e remoção (apagar)
        x, y = rnd.uniform(-10, 10), rnd.uniform(-10, 10)
        caixas[f"o{k}"] = (x, y, x + 0.2, y + 0.2)
        idx.inserir(f"o{k}", caixas[f"o{k}"])
    for k in range(1, 400, 5):
        idx.remover(f"o{k}")
        del caixas[f"o{k}"]
    assert len(idx) == len(caixas) and "o1" not in idx and "o0" in idx
    for _ in range(200):
        x, y = rnd.uniform(-12, 12), rnd.uniform(-12, 12)
        q = (x, y, x + rnd.uniform(0, 4), y + rnd.uniform(0, 4))
        assert idx.consultar(q) == {k for k, c in caixas.items() if _toca(c, q)}
    assert idx.consultar((-100, -100, 100, 100)) == set(caixas)     # consulta maior que a grade


def test_borda_inclusive_ponto_e_objeto_grande():
    idx = IndiceEspacial(1.0)
    idx.inserir("ponto", (2.0, 2.0, 2.0, 2.0))
    idx.inserir("grande", (0.0, 0.0, 100.0, 100.0))           # 101² células > CELULAS_MAX: lista dos grandes
    assert 101 * 101 > CELULAS_MAX and "grande" in idx._grandes
    assert idx.consultar((1.0, 1.0, 2.0, 2.0)) == {"ponto", "grande"}     # toca só na quina
    assert idx.consultar((2.0000001, 2.0, 3.0, 3.0)) == {"grande"}
    assert idx.consultar((200.0, 200.0, 201.0, 201.0)) == set()
    idx.remover("grande")
    idx.remover("nao_existe")                                  # remover o que não está não falha
    assert not idx._grandes and idx.consultar((0, 0, 5, 5)) == {"ponto"}
    with pytest.raises(ValueError):
        IndiceEspacial(0.0)
