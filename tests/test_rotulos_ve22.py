"""VE.22 (22/12/2026): os rótulos dos extremos de cada barra montados em vetor, na mesma ordem de antes (a da iteração
do conjunto {máx., mín.} do Python). Oráculos: o próprio conjunto do Python (todos os pares até 1024) e, numa grelha
real, a montagem barra a barra de antes (o máximo e o mínimo pelo `max`/`min` do Python, o conjunto e o limite de 2 %
nas barras e 30 % nas lajes), comparada rótulo a rótulo (posição, texto e prioridade, na ordem)."""
import numpy as np
import pytest

from estructo.analitico import visualizador_esforcos as ve
from estructo_ui.janelas import visualizador_esforcos as vz
from test_ve18_troca_combinacao import _arr, grelha  # noqa: F401  (fixture)


def test_ordem_igual_a_do_conjunto_do_python():
    n = 1024
    a, b = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
    a, b = a.ravel(), b.ravel()
    fora = a != b
    a, b = a[fora], b[fora]
    calc = vz._primeiro_no_conjunto(a, b)
    esperado = np.fromiter((next(iter({i for i in (x, y)})) == x for x, y in zip(a.tolist(), b.tolist())),
                           dtype=bool, count=len(a))
    assert np.array_equal(calc, esperado)


def _rotulos(atores):
    rot = atores["valores"][0].GetMapper().GetInputAlgorithm().GetInputDataObject(0, 0)
    pd = rot.GetPointData()
    return (_arr(rot.GetPoints().GetData()).tolist(),
            [pd.GetAbstractArray("rotulos").GetValue(i) for i in range(rot.GetNumberOfPoints())],
            _arr(pd.GetArray("prioridade")).tolist())


@pytest.mark.parametrize("grandeza", ["My", "Vz", "D"])
def test_rotulos_iguais_a_montagem_barra_a_barra(grelha, grandeza):  # noqa: F811
    from estructo.analitico import visualizador_grelha as vg
    snap, res, combs, _av = grelha
    av = ve.avaliador(snap, res)
    escala = 0.7
    for c in (combs[0], combs[-1], vg.envoltorias(combs)[0]):
        cena = ve.cena(snap, res, c, grandeza, divisoes=5, avaliador=av)
        assert cena.vetores is not None
        pts, txt, pri = _rotulos(vz.atores_diagramas(cena, escala))
        vmax = max(abs(cena.maximo), abs(cena.minimo)) or 1.0
        e_pts, e_txt, e_pri = [], [], []
        for d in cena.diagramas.values():
            vs = [vz.apresentar(p.valor, grandeza)[0] for p in d.pontos]
            m = len(vs)
            i_max = max(range(m), key=lambda i: vs[i])
            i_min = min(range(m), key=lambda i: vs[i])
            minimo = (0.30 if d.tipo == "laje" else 0.02) * vmax
            for i in {i for i in (i_max, i_min) if abs(d.pontos[i].valor) >= minimo}:
                p = d.pontos[i]
                desenho = (tuple(b + escala * u for b, u in zip(p.base, p.deslocado)) if p.deslocado is not None
                           else tuple(b + p.valor * escala * u for b, u in zip(p.base, p.direcao)))
                e_pts.append(desenho)
                e_txt.append(vz._fmt(vs[i]))
                e_pri.append(int(1000 * abs(p.valor) / vmax))
        assert len(txt) > 1
        assert pts == np.array(e_pts, dtype=np.float32).tolist()
        assert txt == e_txt
        assert pri == e_pri
