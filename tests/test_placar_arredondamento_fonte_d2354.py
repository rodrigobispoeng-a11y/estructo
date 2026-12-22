"""D-2354: o placar desconta o arredondamento da listagem do TQS (TOLERANCIAS v1, seção 1: o atol tem a «meia unidade
da última casa que a listagem imprime»), que o julgamento linha a linha já descontava.

Oráculo (cálculo manual, obra-padrão, P3 piso 5, |M| do eixo de menor momento):
- a CARPIL imprime 0,02 tf·m → T = 0,02 · 9,80665 = 0,196 kN·m; o caso 1 do FOR0001.RSX dá 0,0153 tf·m (0,150 kN·m),
  que a listagem arredonda para 0,02; o Estructo dá 0,14 kN·m.
- meia unidade da 2ª casa: 0,005 tf·m · 9,80665 = 0,0490 kN·m.
- |E − T| = 0,056; sem o arredondamento, com piso 0: 0,056 / 0,196 = 28,6 %; com ele: (0,056 − 0,049) / 0,196 = 3,5 %.
- vigas: a VGESFS imprime 3 casas em tf → meia unidade 0,0005 · 9,80665 = 0,0049 kN·m.
"""
from __future__ import annotations

import pytest

from estructo.tqs import comparar_pilares as cp
from estructo.tqs import placar as pl
from estructo.tqs import resultados_pilares as rp
from estructo.tqs.comparar_vigas import Linha

TF = 9.80665


def _comp_pilar(m_menor_est: float):
    carpil = [rp.PisoCarpil(1, (rp.BarraCarpil(1, 736, 1, 0.02, 0.51, 16.26, 0.02, 0.39, 17.38),))]
    est = [cp.LanceEstructo(1, "Piso 1", 20, 40, 16.26 * TF, 17.38 * TF, m_maior=0.51 * TF, m_menor=m_menor_est,
                            piso=1)]
    return cp.comparar_pilar("P3", [], [], carpil, est, 200.0, m_max_grupo=0.0)


def test_linha_de_pilar_guarda_o_arredondamento_da_carpil():
    c = _comp_pilar(0.14)
    ln = next(x for x in c.linhas if x.grandeza == "|M| máx, eixo de menor momento (G + Q)")
    assert ln.tqs == pytest.approx(0.02 * TF)
    assert ln.arredondamento == pytest.approx(0.005 * TF)
    n = next(x for x in c.linhas if x.grandeza == "N topo (G + Q)")
    assert n.arredondamento == pytest.approx(0.005 * TF)


def test_placar_desconta_o_arredondamento():
    c = _comp_pilar(0.14)
    placar, fora = pl.calcular({"Pilares": [c]})
    ln = next(x for x in c.linhas if x.grandeza == "|M| máx, eixo de menor momento (G + Q)")
    t = 0.02 * TF
    # a linha sozinha no grupo: piso = 5 % de |T|, menor que |T|; a base é |T|
    assert pl.diferenca_relativa(ln.estructo, ln.tqs, t, ln.folga + ln.arredondamento) == \
        pytest.approx((abs(0.14 - t) - 0.005 * TF) / t)
    assert pl.diferenca_relativa(ln.estructo, ln.tqs, t) == pytest.approx(abs(0.14 - t) / t)
    assert not [f for f in fora if "menor momento" in f.linha]


def test_fora_do_arredondamento_continua_fora():
    """E = 0,30 kN·m: |E − T| = 0,104 > 0,049; (0,104 − 0,049) / 0,196 = 28 % segue fora da meta de 5 %."""
    c = _comp_pilar(0.30)
    _placar, fora = pl.calcular({"Pilares": [c]})
    f = next(f for f in fora if "menor momento" in f.linha)
    assert f.diferenca == pytest.approx((0.30 - 0.02 * TF - 0.005 * TF) / (0.02 * TF))


def test_linha_sem_arredondamento_por_padrao():
    ln = Linha("V1", 1, "Esforços", "Mk+ máx", "kN·m", 1.0, 1.1)
    assert ln.arredondamento == 0.0
