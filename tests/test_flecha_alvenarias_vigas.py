"""Verificação «Alvenarias» das vigas (Tabela 13.3, ℓ/500 e 10 mm) quando a parte diferida sai da própria grelha: o
método do TQS (α por incremento, D-2605) e a fluência pelo módulo efetivo (D-823). Antes a viga ficava sem a verificação,
com o aviso «resultado de outro snapshot».

Oráculo à mão: viga de um vão, 7 m, 20 × 60, peso próprio g1 = 25·0,2·0,6 = 3 kN/m e permanente g2 = 3 kN/m. O maior
momento, 6·7²/8 = 36,8 kN·m, não passa de Mr = 1,2·0,2896·0,2·0,6²/6·10⁴ = 41,7 kN·m: sem fissura, tudo linear. Com w a
flecha imediata da quase permanente (g1 + g2), a do peso próprio sozinho é w·g1/(g1 + g2) = w/2 e a das alvenarias é
(1 + α)·w − w/2. No método do TQS 1 + α = (5·2,5 + 5·2,3 + 2)/12 = 26/12, e a razão alvenaria/visual é
(26/12 − 1/2)/(26/12) = 10/13. O meio do vão (3,5 m) cai dentro de uma barra da grelha: a parcela da carga no vão, de cada
estado, também tem de entrar na diferença.
"""
from __future__ import annotations

import pytest

from estructo.analitico import flechas_grelha as fg
from estructo.lajes import flecha_diferida as fd
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

from test_fatia_laje import _pilar

VAO, PERMANENTE = 7.0, 3.0


def _flechas(metodo, trechos=(None,)):
    ed = Edificio("Viga", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                     Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    fund, ter = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, fund, fund)
    _pilar(ed, "P2", VAO, 0.0, fund, fund)
    ter.vigas.append(el.Viga("V1", b=0.20, h=0.60, pontos=[(0.0, 0.0), (VAO, 0.0)],
                             cargas=[el.CargaAplicada(valor=PERMANENTE, trecho=t) for t in trechos]))
    proj = Projeto(edificios=[ed], criterios=[Criterio("flecha_diferida_metodo", metodo, "edifício", ed.id)])
    return fg.calcular(proj, ed, ter.id)


@pytest.mark.parametrize("metodo", [fd.ALFA_TQS, fd.FLUENCIA_NA_GRELHA])
def test_alvenaria_da_viga_e_a_visual_menos_o_peso_proprio(metodo):
    fl = _flechas(metodo)
    assert not [a for a in fl.avisos if "não calculada" in a]
    (visual,), (alv,) = fl.verificacoes["visual"].vigas, fl.verificacoes["alvenaria"].vigas
    assert min(abs(x - VAO / 2) for x, _y, _z in fl.nos.values()) > 0.2          # o meio do vão não é nó da grelha
    assert visual.flecha.s_max == pytest.approx(VAO / 2) and alv.flecha.s_max == pytest.approx(VAO / 2)
    assert alv.at == pytest.approx(visual.at - visual.flecha.ai / 2.0, rel=1e-6)
    if metodo == fd.ALFA_TQS:
        assert alv.at / visual.at == pytest.approx(10.0 / 13.0, rel=1e-6)
    assert alv.lim == pytest.approx(0.010) and alv.flecha.lim_den == 500         # ℓ/500 = 14 mm, teto de 10 mm


@pytest.mark.parametrize("metodo", [fd.ALFA_TQS, fd.FLUENCIA_NA_GRELHA])
def test_parede_em_trechos_da_a_mesma_flecha_da_carga_corrida(metodo):
    """A carga em trecho cria estações que o peso próprio sozinho não tem. Superposição: a mesma carga de 3 kN/m partida em
    três trechos que cobrem o vão (cortes a 1,33 e 4,77 m, fora dos nós) dá a flecha da carga corrida."""
    corrida, = _flechas(metodo).verificacoes["alvenaria"].vigas
    fl = _flechas(metodo, trechos=((0.0, 1.33), (1.33, 4.77), (4.77, VAO)))
    assert not [a for a in fl.avisos if "não calculada" in a]
    partida, = fl.verificacoes["alvenaria"].vigas
    visual, = fl.verificacoes["visual"].vigas
    assert partida.at == pytest.approx(corrida.at, rel=1e-3)
    assert partida.at == pytest.approx(visual.at - visual.flecha.ai / 2.0, rel=1e-3)
