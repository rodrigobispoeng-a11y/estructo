"""PG.42 (11/12/2026): grade das caixas das barras no desconto do peso dos vazios da nervurada. A grade só escolhe
candidatas; oráculo: a varredura de todas as caixas com o mesmo teste de sobreposição de antes, em ordem."""
import random

from estructo.analitico import cargas


def test_grade_acha_todas_as_caixas_que_se_sobrepoem_e_em_ordem():
    rnd = random.Random(42)
    caixas = []
    for _ in range(400):
        x, y = rnd.uniform(-20, 20), rnd.uniform(-20, 20)
        caixas.append((x, y, x + rnd.uniform(0.0, 6.0), y + rnd.uniform(0.0, 0.8)))
    caixas.append((-3.0, -3.0, 3.0, 3.0))            # caixa com a borda exatamente num múltiplo da célula
    grade = cargas._grade_de_caixas(caixas)
    for _ in range(500):
        x, y = rnd.uniform(-25, 25), rnd.uniform(-25, 25)
        xs, ys = (x, x + rnd.uniform(0.0, 1.2)), (y, y + rnd.uniform(0.0, 1.2))
        antes = [k for k, c in enumerate(caixas)
                 if not (max(xs) <= c[0] or min(xs) >= c[2] or max(ys) <= c[1] or min(ys) >= c[3])]
        candidatas = cargas._caixas_que_podem_tocar(grade, min(xs), min(ys), max(xs), max(ys))
        assert candidatas == sorted(candidatas)
        assert set(antes) <= set(candidatas)
        assert [k for k in candidatas if k in set(antes)] == antes
