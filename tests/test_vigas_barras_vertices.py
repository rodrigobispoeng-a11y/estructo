"""Barra em cada vértice do estribo de 4 ou 6 ramos (pedido do Eng. Rodrigo, 18/11/2026; D-412).

Regra construtiva do escritório: com estribos de 4 ou 6 ramos, toda face (em cima e embaixo) tem uma barra em cada
vértice dos estribos. Se o cálculo pede menos barras, entra mais barra; para não aumentar o consumo, a bitola pode
cair para outra de área equivalente (exemplo dele: 5 ø 12.5 no lugar de 3 ø 16).

Caso: viga 80/40 biapoiada (a de `test_vigas_ramos_estribos`: vão livre 4,8 m, fck 25, c = 2,5 cm, φt 5 mm), φℓ
16 mm, q = 27 kN/m. Os estribos saem com 4 ramos (74,5/1 > st,máx; 74,5/3 = 24,8 ≤ 36,4, ver aquele teste).

Oráculo à mão, com a As do V.5 (5,511 cm², lida do dimensionamento, que é a entrada da armação):
- sem a regra: ⌈5,511/2,011⌉ = 3 ø 16 (6,03 cm²), menos que os 4 vértices;
- com a regra (n ≥ 4, bitolas de 10 a 16 mm, a de menor área):
  ø 16: máx(4; 3) = 4 → 8,04 cm²; ø 12.5: máx(4; ⌈5,511/1,227⌉ = 5) = 5 → 6,14 cm²;
  ø 10: máx(4; ⌈5,511/0,785⌉ = 8) = 8 → 6,28 cm² → 5 ø 12.5, como no exemplo do Eng. Rodrigo;
- as barras que vão aos apoios: pelo menos 4 (uma por vértice ao longo da viga);
- no corte, as 4 primeiras posições da 1ª camada nos ramos, igualmente espaçados entre as barras dos cantos.
"""
from __future__ import annotations

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

PASSO = 1.0 / 64.0


def _caso(q: float = 27.0, **k):
    apoios = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 4.9, 5.1))
    ent = VigaEntrada("V1", "V1", 0.80, 0.40, 5.0, apoios, (VaoViga(1, 0.1, 4.9, apoios[0], apoios[1]),))
    xs = [i * PASSO for i in range(int(round(5.0 / PASSO)) + 1)]
    diag = DiagramaViga("ELU1", ELU, tuple(xs), tuple(q * x * (5.0 - x) / 2 for x in xs),
                        tuple(q * (2.5 - x) for x in xs))
    par = dm.ParametrosViga(fck=25.0, cobrimento=0.025, phi_estribo=5.0, phi_long=16.0)
    res = dm.dimensionar_viga(ent, EsforcoViga("V1", DIGITADO, (diag,)), par)
    return res, am.armar_viga(res, am.ParametrosArmacao(**k))


def _positivos(arm):
    return [b for b in arm.barras if b.face == am.INFERIOR and b.papel == am.PRINCIPAL]


def test_sem_a_regra_tres_barras_de_16():
    res, arm = _caso(barra_nos_vertices=False)
    assert res.flexao[0].resultado.as_adotada == pytest.approx(5.511, abs=1e-3)
    assert res.cortante[0].estribos.ramos == 4
    assert [(b.qtd, b.phi) for b in _positivos(arm)] == [(3, 16.0)]


def test_cinco_de_12_5_no_lugar_de_tres_de_16():
    _res, arm = _caso()
    pos = _positivos(arm)
    assert {b.phi for b in pos} == {12.5}
    assert sum(b.qtd for b in pos) == 5
    assert max(b.qtd for b in pos) >= 4                  # as que vão aos apoios cobrem os 4 vértices


def test_no_corte_as_barras_ficam_nos_ramos():
    res, arm = _caso()
    corte = next(c for c in am.cortes(arm, res) if c.secao == "Vão 1")
    baixo = sorted(p.x for p in corte.barras if p.y < 20.0)
    assert len(baixo) == 5
    x0, x1 = baixo[0], baixo[-1]
    ramos = [x0 + (x1 - x0) * i / 3 for i in range(4)]
    for xr in ramos:
        assert min(abs(x - xr) for x in baixo) == pytest.approx(0.0, abs=1e-3)


def test_arranjo_simetrico():
    """Pedido do Eng. Rodrigo (18/11/2026): o arranjo sempre que possível simétrico. 5 barras em 4 ramos: a 5ª no meio
    do vão central, x = (x0 + x1)/2."""
    res, arm = _caso()
    corte = next(c for c in am.cortes(arm, res) if c.secao == "Vão 1")
    baixo = sorted(p.x for p in corte.barras if p.y < 20.0)
    meio = (baixo[0] + baixo[-1]) / 2
    assert [pytest.approx(meio - (x - meio), abs=1e-6) for x in baixo] == baixo[::-1]
    assert min(abs(x - meio) for x in baixo) == pytest.approx(0.0, abs=1e-6)
    assert am._extras_simetricos(2, 3) == [1, 0, 1] and am._extras_simetricos(1, 5) == [0, 0, 1, 0, 0]
