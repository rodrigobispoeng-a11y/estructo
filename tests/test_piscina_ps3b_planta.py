"""PS.3b: a parede da piscina na planta e no 3D.

Oráculo à mão: o anel 4,2 × 2,2 m (linha média) com t = 0,20 tem a projeção de 4,4 × 2,4 por fora e 4,0 × 2,0 por
dentro (o vazio da piscina): área 10,56 − 8,00 = 2,56 m²; o prisma vai do topo (cota 1,20 − dfs 0) até 1,20 − 1,45
= −0,25 (face inferior da laje de 25 cm), volume 2,56 × 1,45 = 3,712 m³.
"""
import sys

import pytest

from estructo import planta as pl
from estructo.geometria import poligonos as pg
from estructo.geometria import solidos as so
from estructo.modelo import piscinas as ps

sys.path.insert(0, "tests")
from test_piscina_ps3_modelo import _edificio


def test_projecao_do_anel_a_mao():
    _e, pav, _pis = _edificio()
    contornos, furos = ps.planta_da_parede(pav.paredes[0])
    assert len(contornos) == 1 and len(furos) == 1
    assert pg.area(contornos[0]) == pytest.approx(4.4 * 2.4, abs=1e-6)
    assert pg.area(furos[0]) == pytest.approx(4.0 * 2.0, abs=1e-6)


def test_figura_da_parede_na_planta():
    e, pav, _pis = _edificio()
    pav.paredes[0].dfs = 0.10
    figs = [f for f in pl.figuras_da_planta(e, pav.id) if f.tipo == "Parede"]
    assert len(figs) == 1
    f = figs[0]
    # a parede acompanha a laje de fundo (28/11/2026 16h40): topo 1,20 − 0,10 = 1,10 até a face inferior da laje,
    # −0,25: H = 1,35 m (a altura lançada, 1,45, não vale na piscina)
    assert f.titulo == "PA1" and f.dimensao == "20/135" and f.desnivel == pytest.approx(-0.10)
    assert len(f.contornos) == 1 and len(f.furos) == 1
    assert pg.area_assinada(f.contornos[0]) > 0


def test_solido_da_parede_a_mao():
    e, pav, _pis = _edificio()
    sol = so.solidos_do_elemento(e, pav.paredes[0].id)
    assert len(sol) == 1
    p = sol[0]
    assert (p.z0, p.z1) == pytest.approx((-0.25, 1.2))
    area = pg.area(p.contorno) - sum(pg.area(f) for f in p.furos)
    assert area * (p.z1 - p.z0) == pytest.approx(3.712, abs=1e-6)
    assert p.tipo == "Parede"


def test_parede_reta_sem_furo():
    par = ps.Parede(pontos=[(0.0, 0.0), (2.0, 0.0)], espessura=0.2)
    contornos, furos = ps.planta_da_parede(par)
    assert not furos and pg.area(contornos[0]) == pytest.approx(2.2 * 0.2, abs=1e-6)


def test_criar_piscina_da_selecao():
    _e, pav, _pis = _edificio(banco=True)
    pav.piscinas.clear()
    ids = [pav.paredes[0].id, pav.lajes[0].id, pav.volumetria[0].id]
    nova = ps.piscina_da_selecao(pav, ids)
    assert nova.nome == "PIS1" and nova.paredes == [pav.paredes[0].id] and nova.lajes == [pav.lajes[0].id]
    assert nova.enchimentos == [pav.volumetria[0].id] and nova.escadas == []
    with pytest.raises(ValueError, match="paredes e as lajes"):
        ps.piscina_da_selecao(pav, [pav.paredes[0].id])
    pav.piscinas.append(nova)
    with pytest.raises(ValueError, match="outra piscina"):
        ps.piscina_da_selecao(pav, ids)
