"""IU.F127 (16/12/2026): os vizinhos do 3D com muitos alterados (a laje nervurada ajustada leva as cubetas, antes e
depois) comparam só as caixas que decidem o resultado. O resultado tem de ser o mesmo da conta inteira.

Oráculo: a definição de `encontros.vizinhos`, escrita aqui por extenso, prisma a prisma e alterado a alterado: entra o
elemento de cada alterado e o de todo prisma cuja caixa em planta toca (intervalos abertos) a caixa do alterado com
folga de 1 mm e cuja faixa de cotas toca a dele (tolerância TOL_Z nas duas pontas)."""
from __future__ import annotations

import random

from estructo.geometria import encontros as en
from estructo.geometria.solidos import Prisma


def _retangulo(x0, y0, x1, y1):
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _prisma(ident, tipo, caixa, z0, z1):
    return Prisma(id=ident + ":p:0", elemento_id=ident, tipo=tipo, pavimento_id="pav", ocorrencia=0,
                  contorno=_retangulo(*caixa), z0=z0, z1=z1)


def _vizinhos_por_extenso(prismas, alterados) -> set[str]:
    saida = {q.elemento_id for q in alterados}
    for p in prismas:
        px0, py0, px1, py1 = en._caixa(p)
        for q in alterados:
            qx0, qy0, qx1, qy1 = en._caixa(q)
            qx0, qy0, qx1, qy1 = qx0 - 1e-3, qy0 - 1e-3, qx1 + 1e-3, qy1 + 1e-3
            if (qx0 < px1 and px0 < qx1 and qy0 < py1 and py0 < qy1
                    and q.z0 <= p.z1 + en.TOL_Z and p.z0 <= q.z1 + en.TOL_Z):
                saida.add(p.elemento_id)
                break
    return saida


def _laje_nervurada(nome, x0, y0, nx, ny, z0=3.0, z1=3.3, passo=0.6, lado=0.5, deslocar=0.0):
    laje = _prisma(nome, "Laje", (x0, y0, x0 + nx * passo, y0 + ny * passo), z0, z1)
    cubetas = [_prisma(f"{nome}#cubeta:{i * ny + j}", "Cubeta",
                       (x0 + i * passo + 0.05 + deslocar, y0 + j * passo + 0.05,
                        x0 + i * passo + 0.05 + lado + deslocar, y0 + j * passo + 0.05 + lado), z0, z1 - 0.05)
               for i in range(nx) for j in range(ny)]
    return laje, cubetas


def test_laje_nervurada_ajustada_da_o_mesmo_que_a_conta_inteira():
    rnd = random.Random(127)
    laje, cubetas = _laje_nervurada("L1", 0.0, 0.0, 12, 10)
    laje_depois, cubetas_depois = _laje_nervurada("L1", 0.0, 0.0, 12, 10, deslocar=0.01)
    vizinha, cub_viz = _laje_nervurada("L2", 7.2, 0.0, 10, 10)
    outros = []
    for k in range(300):                  # vigas, pilares e cubetas soltas por perto e longe, em várias cotas
        x, y = rnd.uniform(-3, 16), rnd.uniform(-3, 9)
        z0 = rnd.choice((0.0, 2.7, 3.0, 3.3 + en.TOL_Z / 2, 3.3 + 2 * en.TOL_Z, 6.0))
        outros.append(_prisma(f"E{k}", rnd.choice(("Viga", "Pilar", "Cubeta")),
                              (x, y, x + rnd.uniform(0.0005, 2), y + rnd.uniform(0.0005, 2)), z0, z0 + rnd.uniform(0, 3)))
    viga = _prisma("V1", "Viga", (0.0, -0.2, 7.2, 0.0), 2.7, 3.3)
    prismas = [laje_depois, *cubetas_depois, vizinha, *cub_viz, viga, *outros]
    alterados = [laje, *cubetas, viga, laje_depois, *cubetas_depois]
    assert len(en._caixas_que_bastam(__import__("numpy").array(
        [(*en._caixa(q), q.z0, q.z1) for q in alterados]))) < 10       # a laje basta pelas cubetas dela
    assert en._vizinhos(prismas, alterados) == _vizinhos_por_extenso(prismas, alterados)


def test_caixas_aleatorias_aninhadas_e_repetidas():
    rnd = random.Random(2026)
    for rodada in range(25):
        alterados = []
        for k in range(rnd.randint(5, 120)):
            x, y = rnd.uniform(0, 10), rnd.uniform(0, 10)
            w, h = rnd.choice((0.001, 0.3, 2.0, 8.0)), rnd.choice((0.001, 0.3, 2.0, 8.0))
            z0 = rnd.choice((0.0, 1.0, 1.0 + en.TOL_Z))
            q = _prisma(f"A{rodada}-{k}", rnd.choice(("Laje", "Cubeta", "Viga")), (x, y, x + w, y + h), z0,
                        z0 + rnd.choice((0.0, 0.2, 1.0)))
            alterados.append(q)
            if rnd.random() < 0.3:
                alterados.append(q)                            # o mesmo antes e depois
        prismas = []
        for k in range(400):
            x, y = rnd.uniform(-2, 14), rnd.uniform(-2, 14)
            z0 = rnd.choice((-1.0, 0.0, 0.2, 1.0, 1.2 + en.TOL_Z / 2, 2.2 + 2 * en.TOL_Z))
            prismas.append(_prisma(f"P{rodada}-{k}", "Viga", (x, y, x + rnd.uniform(0.0001, 1.5),
                                                              y + rnd.uniform(0.0001, 1.5)), z0, z0 + rnd.uniform(0, 1)))
        assert en._vizinhos(prismas, alterados) == _vizinhos_por_extenso(prismas, alterados), rodada


def test_caixa_igual_a_outra_nao_some_pelas_duas():
    """Duas caixas iguais: uma fica (a repetida sai pelo `unique`, nunca as duas pela contenção mútua)."""
    import numpy as np
    cx = np.array([(0, 0, 1, 1, 0, 1)] * 3 + [(5, 5, 6, 6, 0, 1)] * 9, dtype=float)
    assert sorted(map(tuple, en._caixas_que_bastam(cx))) == [(0, 0, 1, 1, 0, 1), (5, 5, 6, 6, 0, 1)]
