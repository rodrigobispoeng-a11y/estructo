"""PS.3: piscina lançada como paredes e lajes no modelo do pavimento (pedido do Eng. Rodrigo, 28/11/2026).

Oráculo: a mesma piscina montada à mão na geometria de cálculo (`test_piscina_ps1_analise._piscina`) — o tradutor do
modelo tem de chegar às mesmas superfícies médias, à mesma região da água e, portanto, aos mesmos esforços. Mais as
contas à mão do nível d'água (topo − folga), da base da parede (superfície média do fundo) e das cargas de enchimento
(γ·altura) e de escada (γc·(Δh/2 + espelho/2)).
"""
import math
import sys

import numpy as np
import pytest

from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import comandos as cm
from estructo.modelo.elementos import Escada, Laje
from estructo.modelo.piscinas import Parede, Piscina, validar_parede
from estructo.modelo.volumetria import ObjetoVolumetria
from estructo.piscinas import analise as an
from estructo.piscinas import modelo as pm

sys.path.insert(0, "tests")
from test_piscina_ps1_analise import _piscina


def _edificio(L=4.0, B=2.0, H=1.2, t=0.20, h=0.25, aba=0.0, banco=False, escada=False):
    X, Y = L / 2 + t / 2, B / 2 + t / 2
    ex, ey = L / 2 + t + aba, B / 2 + t + aba
    pav = Pavimento(nome="Térreo", cota=H)                    # topo das paredes na cota da planta
    laje = Laje(nome="LF1", contorno=[(-ex, -ey), (ex, -ey), (ex, ey), (-ex, ey)], espessura=h, rebaixo=H)
    paredes = [Parede(nome="PA1", pontos=[(-X, -Y), (X, -Y), (X, Y), (-X, Y), (-X, -Y)], espessura=t, altura=H + h)]
    pav.lajes.append(laje)
    pav.paredes.extend(paredes)
    pis = Piscina(nome="PIS1", paredes=[p.id for p in paredes], lajes=[laje.id], folga_agua=0.0, desnivel_terreno=0.0,
                  gama=18.0, gama_sat=20.0, phi=math.radians(30.0), sobrecarga=10.0, kv=1e5)
    if banco:
        v = ObjetoVolumetria(nome="BANCO", tipo="Caixa", origem=(-0.5, -0.75), largura=1.0, profundidade=0.5,
                             altura=0.45, material="Alvenaria", peso_especifico=13.0)
        pav.volumetria.append(v)
        pis.enchimentos.append(v.id)
    if escada:
        esc = Escada(nome="E1", pontos=[(1.0, 0.0), (1.8, 0.0)], largura=0.8, espelho=0.2, desnivel_inicio=H,
                     desnivel_fim=H - 0.6)
        pav.escadas.append(esc)
        pis.escadas.append(esc.id)
    pav.piscinas.append(pis)
    e = Edificio(pavimentos=[pav])
    return e, pav, pis


def test_tradutor_chega_a_geometria_feita_a_mao():
    e, pav, pis = _edificio()
    ent = pm.entrada_da_piscina(e, pav, pis, malha=0.3)
    mao = _piscina(L=4.0, B=2.0, H=1.2, malha=0.3)
    assert len(ent.paredes) == 4
    for p in ent.paredes:
        assert p.z_base == pytest.approx(-0.125) and p.z_topo == pytest.approx(1.2)
    assert ent.nivel_agua == pytest.approx(1.2)               # topo da parede − folga 0
    assert len(ent.regioes_agua) == 1
    assert an.area_poligono(ent.regioes_agua[0]) == pytest.approx(4.0 * 2.0, rel=1e-6)
    r1, r2 = an.analisar(ent), an.analisar(mao)
    for caso in ("PP", "AGUA", "SOLO", "Q"):
        assert r1.casos[caso].resultante == pytest.approx(r2.casos[caso].resultante, rel=1e-6, abs=1e-6)
        assert np.max(np.abs(r1.casos[caso].elementos)) == pytest.approx(np.max(np.abs(r2.casos[caso].elementos)),
                                                                         rel=1e-6)


def test_aba_fica_fora_da_regiao_da_agua():
    e, pav, pis = _edificio(aba=0.4)
    ent = pm.entrada_da_piscina(e, pav, pis, malha=0.3)
    assert len(ent.regioes_agua) == 1
    assert an.area_poligono(ent.regioes_agua[0]) == pytest.approx(8.0, rel=1e-6)


def test_banco_e_escada_viram_carga_a_mao():
    e, pav, pis = _edificio(banco=True, escada=True)
    ent = pm.entrada_da_piscina(e, pav, pis, malha=0.3)
    cargas = sorted(q for _p, q in ent.cargas_area)
    assert cargas == pytest.approx(sorted([13.0 * 0.45, 25.0 * (0.6 / 2 + 0.2 / 2)]))
    banco = next(p for p, q in ent.cargas_area if q == pytest.approx(13.0 * 0.45))
    assert an.area_poligono(banco) == pytest.approx(0.5)


def test_parede_sem_laje_na_base_recusada():
    e, pav, pis = _edificio()
    pav.paredes[0].altura = 0.5                               # base no ar
    with pytest.raises(an.PiscinaInvalida, match="sem laje de fundo"):
        pm.entrada_da_piscina(e, pav, pis)


def test_validacao_e_comandos():
    e, pav, _pis = _edificio()
    assert validar_parede(Parede(pontos=[(0, 0)]), "x")
    assert not validar_parede(pav.paredes[0], "x")
    dif = cm.criar(e, Parede(nome="PA9", pontos=[(0, 0), (1, 0)]), pav.id)
    cm.aplicar(e, dif)
    assert any(p.nome == "PA9" for p in pav.paredes)
    cm.aplicar(e, dif.inversa())
    assert not any(p.nome == "PA9" for p in pav.paredes)
    from estructo.modelo import validar
    proj = Projeto(edificios=[e]) if "edificios" in Projeto.__dataclass_fields__ else None
    if proj is not None:
        erros = [p for p in validar(proj) if "piscinas" in p.caminho or "paredes" in p.caminho]
        assert not [p for p in erros if p.severidade == "erro"]
