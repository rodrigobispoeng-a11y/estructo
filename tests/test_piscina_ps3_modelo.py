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
    """A altura lançada não vale na piscina (a parede acompanha a laje de fundo, 28/11/2026 16h40): é recusada a parede
    sem laje de fundo embaixo."""
    e, pav, pis = _edificio()
    fora = Parede(nome="PA9", pontos=[(5.0, -1.0), (5.0, 1.0)], espessura=0.20, altura=1.45)
    pav.paredes.append(fora)
    pis.paredes.append(fora.id)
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


def test_parede_interna_de_desnivel_nao_baixa_o_nivel():
    """Revisão B1: a parede da prainha (x = 0, topo 0,50 m abaixo, água dos dois lados) não é o extravasor: o nível
    continua no topo das paredes do contorno, 1,20 − folga 0 = 1,20 m (antes saía 0,70)."""
    e, pav, pis = _edificio()
    prainha = Parede(nome="PA2", pontos=[(0.0, -1.1), (0.0, 1.1)], espessura=0.20, altura=1.2 + 0.25 - 0.5, dfs=0.5)
    pav.paredes.append(prainha)
    pis.paredes.append(prainha.id)
    ent = pm.entrada_da_piscina(e, pav, pis, malha=0.3)
    assert len(ent.regioes_agua) == 2
    assert ent.nivel_agua == pytest.approx(1.2)
    contorno = pm.paredes_do_contorno(ent.paredes, ent.regioes_agua)
    assert {p.nome for p in contorno} == {"PA1.1", "PA1.2", "PA1.3", "PA1.4"}


def _projeto_com(e, **valores):
    from estructo.modelo import Criterio
    proj = Projeto(edificios=[e])
    for k, v in valores.items():
        proj.criterios.append(Criterio(k, v, "escritório", ""))
    return proj


def test_criterios_da_central_chegam_ao_calculo():
    """Revisão B2 e A9: γsat do critério `muros_gama_sat` (piscina sem γsat próprio e edifício sem) = 21,5;
    γf da água 1,3, malha 0,5 e cobrimento 6 cm vindos da Central; sem projeto, os padrões (20, 1,2, 0,25, 4,5 cm)."""
    e, pav, pis = _edificio()
    pis.gama_sat = None
    e.empuxo.gama_sat = None
    proj = _projeto_com(e, muros_gama_sat=21.5, piscinas_gama_agua=1.3, piscinas_malha=0.5, piscinas_cobrimento=0.06)
    ent = pm.entrada_da_piscina(e, pav, pis, projeto=proj)
    assert ent.solo.gama_sat == pytest.approx(21.5)
    assert ent.fatores.gama_agua == pytest.approx(1.3)
    assert ent.malha == pytest.approx(0.5)
    assert pm.criterios_de_dimensionamento(proj, e, pis).cobrimento == pytest.approx(0.06)
    ent0 = pm.entrada_da_piscina(e, pav, pis)
    assert (ent0.solo.gama_sat, ent0.fatores.gama_agua, ent0.malha) == pytest.approx((20.0, 1.2, 0.25))
    assert pm.criterios_de_dimensionamento(None, e, pis).cobrimento == pytest.approx(0.045)


def test_fck_diferenciado_da_parede_governa():
    """Revisão PS.3b: parede com fck 25 numa piscina de fck 30 (edifício): o cálculo usa 25 (o menor)."""
    e, pav, pis = _edificio()
    pis.fck = 30.0
    pav.paredes[0].fck = 25.0
    assert pm.entrada_da_piscina(e, pav, pis, malha=0.5).fck == 25.0
    pav.paredes[0].fck = None
    assert pm.entrada_da_piscina(e, pav, pis, malha=0.5).fck == 30.0
