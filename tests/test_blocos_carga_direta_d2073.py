"""D-2073 (OBRA-7, BE27, 11/12/2026): bloco de 2 estacas com o pilar largo quase sobre elas. A estaca mais próxima de
cada nó do pilar fica com tg θ > 2 (fora da faixa da 22.3.1) e os nós só tinham bielas CRUZADAS até a estaca do outro
lado: um momento My pequeno passava com o sinal trocado e a treliça virava mecanismo (17 blocos da OBRA-7).

Caso (geometria do BE27): estacas ø40 em x = ±0,50; pilar 70 × 70 no centro; h = 0,90 m. Nós do pilar nos centros dos
quartos, x = ±0,175. Até a estaca do mesmo lado: Δx = 0,325, até a do outro: 0,675. Com d ≈ 0,79 m (d' = 0,112):
tg θ = 0,79/0,325 = 2,4 > 2 (fora) e 0,79/0,675 = 1,17 (dentro), por isso as bielas cruzavam.
Oráculo de estática: na segunda tentativa a treliça fecha (resíduo ~0) e as estacas somam N; com My > 0 a estaca de
+x recebe mais (R = N/2 ± My/1,0)."""
from dataclasses import replace

import pytest

from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import calculo as ck
from estructo.fundacoes.blocos.contrato import (Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco,
                                                retangulo)
from estructo.fundacoes.blocos.cargas import Combinacao
from estructo.fundacoes.blocos.criterios import parametros
from estructo.fundacoes.blocos.reacoes import ForaDoDominio

N, MY = 1000.0, 20.0


def _bloco():
    est = (Estaca("E1", -0.5, 0.0, 0.4), Estaca("E2", 0.5, 0.0, 0.4))
    return Bloco("B", ((-0.9, -0.5), (0.9, -0.5), (0.9, 0.5), (-0.9, 0.5)), 0.9, est,
                 (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.7, 0.7)),), embutimento=0.1, fck=30)


def test_sem_a_carga_direta_e_mecanismo_e_com_ela_fecha():
    b = _bloco()
    car = Carregamento("ELU1", {"P1": Esforcos(N=N, My=MY)}, com_peso_proprio=False)
    reac = bt.rigido_6gl(b, car)
    kw = parametros().trelica(b)
    with pytest.raises(ForaDoDominio):
        bt.resolver(bt.montar(b, car, reac, **kw), b)
    m = bt.montar(b, car, reac, diretas=True, **kw)
    assert any("D-2073" in a for a in m.avisos)
    res = bt.resolver(m, b)
    assert res.residuo < 1e-6
    r = {e.id: x.normal for e, x in zip(b.estacas, reac.estacas)}
    assert r["E2"] - r["E1"] == pytest.approx(2 * MY / 1.0, rel=1e-6)
    assert r["E1"] + r["E2"] == pytest.approx(N, rel=1e-6)


def test_calcular_bloco_tenta_de_novo_so_quando_falha():
    b = _bloco()
    crit = replace(parametros(), gama_n=1.0)
    car = Carregamento("ELU1", {"P1": Esforcos(N=N, My=MY)}, com_peso_proprio=False)
    r = ck.calcular_bloco(b, [Combinacao("ELU1", "ELU", (), car, False)], crit)
    c = r.combinacoes[0]
    assert c.erro is None or "bielas" not in c.erro
    assert any("D-2073" in a for a in c.trelica.modelo.avisos)
