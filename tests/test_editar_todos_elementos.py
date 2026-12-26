"""Pedido do Eng. Rodrigo (07/12/2026 14h01 Cuiabá): copiar, mover e espelhar valem para todos os elementos. A parede
de concreto da piscina (PS.3) e o alinhamento de alvenaria não andavam no Mover, no Espelhar nem no Girar. Oráculos
à mão."""
import math

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import comandos as cm
from estructo.modelo.elementos import AlinhamentoAlvenaria
from estructo.modelo.piscinas import Parede


def _caso():
    pav = Pavimento(nome="Fundação", cota=0.0)
    parede = Parede(nome="PA1", pontos=[(0.0, 0.0), (4.0, 0.0)])
    alv = AlinhamentoAlvenaria(nome="Parede 1", pontos=[(1.0, 1.0), (1.0, 3.0)])
    pav.paredes.append(parede)
    pav.alinhamentos_alvenaria.append(alv)
    return Edificio(nome="E", pavimentos=[pav]), parede, alv


def _plano(pontos):
    return [c for p in pontos for c in p]


def test_mover_copiar_espelhar_e_girar_parede_e_alvenaria():
    """Mover (+2; +1): PA1 (2; 1)–(6; 1), alvenaria (3; 2)–(3; 4). Copiar igual, com nomes novos e os originais no
    lugar. Espelhar pela reta x = 5: x → 10 − x: PA1 (10; 0)–(6; 0), alvenaria (9; 1)–(9; 3). Girar 90° em volta da
    origem: (x; y) → (−y; x): PA1 (0; 0)–(0; 4), alvenaria (−1; 1)–(−3; 1)."""
    ed, parede, alv = _caso()
    dif = cm.mover(ed, [parede.id, alv.id], 2.0, 1.0)
    depois = {e.id: e.depois for e in dif.alterados}
    assert _plano(depois[parede.id].pontos) == pytest.approx([2.0, 1.0, 6.0, 1.0])
    assert _plano(depois[alv.id].pontos) == pytest.approx([3.0, 2.0, 3.0, 4.0])
    criados = {e.objeto.nome: e.objeto for e in cm.copiar(ed, [parede.id, alv.id], 2.0, 1.0).criados}
    assert _plano(criados["PA1'"].pontos) == pytest.approx([2.0, 1.0, 6.0, 1.0])
    assert parede.pontos == [(0.0, 0.0), (4.0, 0.0)]
    dif = cm.espelhar(ed, [parede.id, alv.id], (5.0, 0.0), (5.0, 1.0), apagar_originais=True)
    depois = {e.id: e.depois for e in dif.alterados}
    assert _plano(depois[parede.id].pontos) == pytest.approx([10.0, 0.0, 6.0, 0.0])
    assert _plano(depois[alv.id].pontos) == pytest.approx([9.0, 1.0, 9.0, 3.0])
    dif = cm.girar(ed, [parede.id, alv.id], (0.0, 0.0), math.pi / 2)
    depois = {e.id: e.depois for e in dif.alterados}
    assert _plano(depois[parede.id].pontos) == pytest.approx([0.0, 0.0, 0.0, 4.0], abs=1e-12)
    assert _plano(depois[alv.id].pontos) == pytest.approx([-1.0, 1.0, -3.0, 1.0], abs=1e-12)
