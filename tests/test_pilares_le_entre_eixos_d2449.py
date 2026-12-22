"""VI.11d2n (22/12/2026, D-2449): ℓe do pilar pela distância entre os eixos dos elementos que o travam, mesmo menor que o
piso a piso, como o TQS Pilar (INICIA.LST: ℓe = FLAMB × PD).

Oráculo, à mão, P3 do modelo de transição (25 × 95; PD = 3,00 m; na planta de cima viga de 190 cm na direção x e de 60 cm na
direção y; embaixo a fundação, sem viga):
- x: 3,00 − 1,90/2 = 2,05 m (TQS: FLAMB 0,683, λ = 2,05·√12/0,95 = 7,5);
- y: 3,00 − 0,60/2 = 2,70 m (TQS: FLAMB 0,900, λ = 2,70·√12/0,25 = 37,4).
Lance de cima, com vigas de 50 cm no topo: x: 3,00 + 0,95 − 0,25 = 3,70 m (1,233); y: 3,00 + 0,30 − 0,25 = 3,05 (1,017).
A 15.6 dá ℓe = mín(ℓ0 + h; ℓ): em y, ℓ0 + h = 2,40 + 0,25 = 2,65 m, menor que os 2,70 usados.
"""
from __future__ import annotations

import math

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el
from estructo.modelo import travamento_pilar as tp


@pytest.fixture
def p3():
    fund, tran, piso = Pavimento("Fundação", 0.0, 0.0), Pavimento("Transição", 3.0, 3.0), Pavimento("Piso 2", 6.0, 3.0)
    e = Edificio(pavimentos=[fund, tran, piso])
    for pv, hx, hy in ((tran, 1.90, 0.60), (piso, 0.50, 0.50)):
        pv.vigas.append(el.Viga("VX", b=0.25, h=hx, pontos=[(-3.0, 0.0), (3.0, 0.0)]))
        pv.vigas.append(el.Viga("VY", b=0.25, h=hy, pontos=[(0.0, -3.0), (0.0, 3.0)]))
    p = el.Pilar("P3", x=0.0, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=piso.id)
    el.sincronizar_lances(e, p)
    for lc in p.lances:
        lc.b, lc.h = 0.95, 0.25
    e.pilares.append(p)
    return e, p, tran, piso


def test_le_entre_eixos_a_mao(p3):
    e, p, tran, piso = p3
    lx, ly = tp.comprimentos_por_direcao(e, p, tran.id, 0.0, entre_eixos=True)
    assert (lx, ly) == (pytest.approx(2.05), pytest.approx(2.70))
    assert ly * math.sqrt(12.0) / 0.25 == pytest.approx(37.4, abs=0.05)
    assert lx * math.sqrt(12.0) / 0.95 == pytest.approx(7.5, abs=0.05)
    # lance de cima: igual com e sem o critério (já era maior que o piso a piso)
    for liga in (True, False):
        assert tp.comprimentos_por_direcao(e, p, piso.id, 0.0, entre_eixos=liga) == (pytest.approx(3.70), pytest.approx(3.05))


def test_sem_o_criterio_nunca_menor_que_o_lance(p3):
    e, p, tran, _piso = p3
    assert tp.comprimentos_por_direcao(e, p, tran.id, 0.0) == (pytest.approx(3.0), pytest.approx(3.0))


def test_criterio_chega_ao_dimensionamento(p3, monkeypatch):
    from dataclasses import replace

    import estructo.pilares.dimensionamento as dm
    from estructo.modelo import Criterio
    from estructo.pilares import calculadora as calc
    from estructo.pilares.contrato import EsforcoPilar
    from estructo.pilares.opcoes import opcoes_dos_criterios
    assert opcoes_dos_criterios().le_entre_eixos is True
    fora = opcoes_dos_criterios([Criterio("pilares_le_entre_eixos", False)])
    assert fora.le_entre_eixos is False
    e, p, tran, _piso = p3
    vistos = []
    monkeypatch.setattr(calc, "dimensionar_lance", lambda d, la, es: vistos.append((d.le_x, d.le_y)) or "ok")
    monkeypatch.setattr(dm, "replace", lambda r, **kw: r)
    es = [EsforcoPilar(p.id, tran.id, est, z, "C1", "ELU", "Estructo", N=200.0)
          for est, z in (("base", 0.0), ("topo", 3.0))]
    base = replace(fora, acrescimo_sapata=0.0)
    dm.dimensionar_lance_do_modelo(e, p, tran.id, es, opcoes=replace(base, le_entre_eixos=True))
    dm.dimensionar_lance_do_modelo(e, p, tran.id, es, opcoes=base)
    assert vistos == [(pytest.approx(2.70), pytest.approx(2.05)), (pytest.approx(3.0), pytest.approx(3.0))]
