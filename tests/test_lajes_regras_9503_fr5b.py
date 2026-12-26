"""FR.5b (06/12/2026): regras do procedimento França 9503 no dimensionamento das lajes (D-1169; padrões escolhidos pelo
Eng. Rodrigo em 06/12/2026: garagem e pilar ligados, positivo de 16 a 20 cm desligado).

Oráculos à mão (área de uma barra π·φ²/4; s = área/As arredondado para baixo em cm):
- As = 1,00 cm²/m: ø5 (0,19635 cm²) → s = 19 cm; ø6,3 (0,31172 cm²) → 31 cm, limitado a 20 cm;
  série do escritório (10, 12, 15, 20): ø5 → c/15 (o ø5 só a partir de 15 cm, D-1030); ø6,3 → c/20;
- França 16–20: As = 1,00 → ø5 c/19; As = 1,50 → ø5 0,19635/1,5 = 13 cm (< 16), ø6,3 0,31172/1,5 = 20 cm → ø6,3 c/20;
  As = 2,00 → ø5 9, ø6,3 15 (< 16), ø8 0,50265/2 = 25 → 20 → ø8 c/20;
  As = 15,00 → ø12,5 1,22718/15 = 8 cm < 16 e < 10 (mínimo geral): não cabe, volta à regra geral (ø12,5 c/10) com aviso.
"""
from __future__ import annotations

import dataclasses

import pytest

from estructo.lajes import dimensionamento as dm
from estructo.lajes import processamento as lpr

PAR = dm.ParametrosLaje(fck=25.0, cobrimento=0.025, bitolas=(5.0, 6.3, 8.0, 10.0, 12.5), espacamento_minimo=0.10,
                        espacamentos=dm.SERIE_ESCRITORIO, espacamento_minimo_phi5=0.15)


def _esc(as_nec, par=PAR, face=dm.INFERIOR):
    b, s, av = dm.escolher(as_nec, 0.20, 12.5, par, face)
    return b, round(s * 100), av


def test_sem_as_regras_fica_a_serie_do_escritorio():
    assert _esc(1.0)[:2] == (5.0, 15)


def test_garagem_positivo_com_o_6_3():
    par = dataclasses.replace(PAR, bitola_minima_positivo=6.3)
    assert _esc(1.0, par)[:2] == (6.3, 20)
    # a face de cima não muda (o negativo tem a mínima própria)
    assert _esc(1.0, par, dm.SUPERIOR)[:2] == _esc(1.0, PAR, dm.SUPERIOR)[:2]


@pytest.mark.parametrize("as_nec, esperado", [(1.0, (5.0, 19)), (1.5, (6.3, 20)), (2.0, (8.0, 20))])
def test_positivo_de_16_a_20(as_nec, esperado):
    par = dataclasses.replace(PAR, positivo_espacamento=(0.16, 0.20))
    b, s, av = _esc(as_nec, par)
    assert (b, s) == esperado and av == []
    assert 16 <= s <= 20


def test_positivo_de_16_a_20_que_nao_cabe_volta_a_regra_geral():
    par = dataclasses.replace(PAR, positivo_espacamento=(0.16, 0.20))
    b, s, av = _esc(15.0, par)
    assert (b, s) == (12.5, 10)
    assert av[0] == "As = 15.00 cm²/m não cabe com s de 16 a 20 cm (França 9503): regra geral"


def test_16_a_20_nao_vale_no_negativo():
    par = dataclasses.replace(PAR, positivo_espacamento=(0.16, 0.20))
    assert _esc(1.0, par, dm.SUPERIOR)[:2] == _esc(1.0, PAR, dm.SUPERIOR)[:2]


def test_parametros_pelo_pavimento_e_pelos_criterios():
    from estructo.modelo import Criterio, arquivo
    p = arquivo.abrir("exemplos/Edificio-exemplo-completo" + arquivo.EXTENSAO)
    e = p.edificios[0]
    ter = next(x for x in e.pavimentos if x.nome == "Térreo")
    par = lpr.parametros(p, e, ter)
    assert par.bitola_minima_positivo == 0.0 and par.positivo_espacamento == ()
    ter.tipo = "Garagem"
    assert lpr.parametros(p, e, ter).bitola_minima_positivo == 6.3
    ter.tipo = "Térreo"
    e.uso = "Garagem e estacionamento"
    assert lpr.parametros(p, e, ter).bitola_minima_positivo == 6.3
    p.criterios.append(Criterio("lajes_garagem_bitola_minima", 0.0, "edifício", e.id))
    assert lpr.parametros(p, e, ter).bitola_minima_positivo == 0.0
    p.criterios.append(Criterio("lajes_positivo_espacamento_franca", True, "edifício", e.id))
    assert lpr.parametros(p, e, ter).positivo_espacamento == (0.16, 0.20)


def test_garagem_no_exemplo_troca_o_5_pelo_6_3():
    """O Térreo do exemplo (positivos ø5 c/15) como garagem: nenhum positivo abaixo de ø6,3."""
    from estructo.modelo import arquivo
    p = arquivo.abrir("exemplos/Edificio-exemplo-completo" + arquivo.EXTENSAO)
    e = p.edificios[0]
    ter = next(x for x in e.pavimentos if x.nome == "Térreo")
    antes = lpr.processar_pavimento(p, e, ter.id)
    assert any(c.bitola == 5.0 for lp in antes.lajes.values() if lp.dimensionamento
               for c in lp.dimensionamento.camadas if c.face == dm.INFERIOR)
    ter.tipo = "Garagem"
    depois = lpr.processar_pavimento(p, e, ter.id)
    cams = [c for lp in depois.lajes.values() if lp.dimensionamento for c in lp.dimensionamento.camadas
            if c.face == dm.INFERIOR]
    assert cams and all(c.bitola >= 6.3 and c.ok for c in cams)
