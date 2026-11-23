"""V.6c2: cortes da seção da viga para o desenho.

Oráculo à mão (biapoiada do V.6a, 20×50, c = 2,5 cm, φt 5 mm, 4 φ12,5 no vão e 2 φ10 porta-estribos em cima):
largura interna do estribo 20 − 2·(2,5 + 0,5) = 14 cm; centro da barra de canto a c + φt + φ/2 = 2,5 + 0,5 + 0,625 =
3,625 cm das faces; passo (14 − 1,25)/3 = 4,25 cm → x = 3,625; 7,875; 12,125; 16,375 cm, y = 3,625 cm. Porta-estribos
φ10: x = 2,5 + 0,5 + 0,5 = 3,5 e 16,5 cm, y = 50 − 3,5 = 46,5 cm. As 2 corridas (mais longas) ficam nos cantos.
"""
from __future__ import annotations

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, EsforcoViga
from tests.test_vigas_v6_armacao import _biapoiada, _dois_vaos, _par, _viga


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    """Os oráculos deste arquivo foram feitos à mão sem a abertura do vibrador (antes da D-522, 23/11/2026): o arranjo
    aqui segue sem ela; a abertura tem os testes próprios em test_arranjo_vibrador.py."""
    from estructo.vigas import armacao as _am
    monkeypatch.setattr(_am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)



def test_corte_no_meio_da_biapoiada():
    res = dm.dimensionar_viga(_viga([0.0, 5.0]), EsforcoViga("V1", DIGITADO, (_biapoiada(24.0, 5.0),)), _par())
    arm = am.armar_viga(res)
    [corte] = am.cortes(arm, res)
    assert corte.rotulo == "A-A" and corte.secao == "Vão 1" and corte.s == pytest.approx(2.5)
    corr, cort = sorted((b for b in arm.barras if b.face == am.INFERIOR), key=lambda b: b.s0)
    [porta] = [b for b in arm.barras if b.face == am.SUPERIOR]
    esperado = [(arm.marca(corr), 3.625, 3.625), (arm.marca(cort), 7.875, 3.625), (arm.marca(cort), 12.125, 3.625),
                (arm.marca(corr), 16.375, 3.625), (arm.marca(porta), 3.5, 46.5), (arm.marca(porta), 16.5, 46.5)]
    assert [(b.marca, b.x, b.y) for b in corte.barras] == [(m, pytest.approx(x), pytest.approx(y))
                                                           for m, x, y in esperado]
    assert corte.estribo == arm.marca(arm.estribos[0]) and corte.pele is None
    assert (corte.bw, corte.h) == (20.0, 50.0)


def _xs(n: int) -> list[float]:
    """x (cm) de n φ12,5 numa camada: 3,625 + j·(14 − 1,25)/(n − 1)."""
    return [3.625 + j * (14 - 1.25) / (n - 1) for j in range(n)]


def test_cortes_da_continua_em_ordem_e_com_o_negativo_em_cima():
    res = dm.dimensionar_viga(_viga([0.0, 5.0, 10.0]), EsforcoViga("V1", DIGITADO, (_dois_vaos(24.0, 5.0),)), _par())
    arm = am.armar_viga(res)
    cs = am.cortes(arm, res)
    assert [c.rotulo for c in cs] == ["A-A", "B-B", "C-C"]
    assert [c.secao for c in cs] == ["Vão 1", "Apoio P2", "Vão 2"]
    topo = [b for b in cs[1].barras if b.y > 25]
    n = len(topo)
    assert 2 <= n <= 4                                       # uma camada: as posições à mão valem
    assert [b.x for b in topo] == pytest.approx(_xs(n)) and all(b.y == pytest.approx(50 - 3.625) for b in topo)
    assert all(not c.avisos for c in cs)


def test_armadura_dupla_as_linha_no_lugar_do_porta_estribos():
    """q = 80 kN/m na biapoiada 20×50: Md = 250 kN·m pede As′. No meio do vão, o As′ φ12,5 ocupa os cantos de cima
    (x = 3,625 e 16,375 cm com 2 barras; y = 50 − 3,625). Desde a V.6c3b o As′ vai até o cobrimento nos apoios
    extremos e faz o papel do porta-estribos, que nem entra na armação: nenhuma barra sobreposta."""
    res = dm.dimensionar_viga(_viga([0.0, 5.0]), EsforcoViga("V1", DIGITADO, (_biapoiada(80.0, 5.0),)), _par())
    arm = am.armar_viga(res)
    [linha] = [b for b in arm.barras if b.papel == am.COMPRIMIDA]
    assert not [b for b in arm.barras if b.papel == am.PORTA and b.face == am.SUPERIOR]
    [corte] = am.cortes(arm, res)
    topo = [b for b in corte.barras if b.y > 25]
    assert {b.marca for b in topo} == {arm.marca(linha)}
    assert len(topo) == linha.qtd and linha.qtd <= 4
    assert [b.x for b in topo] == pytest.approx(_xs(linha.qtd))
    assert all(b.y == pytest.approx(50 - 3.625) for b in topo)
    pares = [(a, b) for i, a in enumerate(corte.barras) for b in corte.barras[i + 1:]]
    assert all(((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5 >= (a.phi + b.phi) / 20 for a, b in pares)
