"""D-1811 (11/12/2026, OBRA-9): a viga com o eixo fora da seção do pilar (D-1523/D-1525) liga ao pilar pela mola P1
«de lado»: o lado do pilar PERPENDICULAR à viga faz o papel de Capo e o lado ao longo dela o de Lapo.

Oráculo: o pórtico do TQS V22 da OBRA-9 original, em Modelo VI (ESPACIAL/FOR0001.POR e .RSX, caso 6 «Todas permanentes
e acidentais dos pavimentos - VTN», pasta privada). A V211 (30/40) passa 1 cm fora do P12 (14 × 40; 40 ao longo da
viga), ligada ao nó do pilar por offset rígido (0,08; −0,13). Pelos momentos e deslocamentos do .RSX, as duas barras da
V211 que chegam ao P12 têm a ponta girando 2,98 mrad, e o nó do pilar 0,10 mrad; o momento que passa à ligação é
102,0 − 83,4 = 18,6 kN·m. K = 18,6/2,88·10⁻³ = 6,46·10³ kN·m/rad. Com a convenção da P1 (trecho de 0,10 m,
I_ef = 1,4·I·G/E, D-188, conferida nas outras 30 ligações do mesmo piso, razão 1,70), I = 6,46·10³·0,10/30,08·10⁶·1,70 =
3,65·10⁻⁵ m⁴. A fórmula da P1 com Capo = 0,14 e Lapo = 0,40 dá 0,75·min(1,5·0,30; 0,40)·0,14³/12·(1/3,63 + 1/3,22)/1,1 =
3,65·10⁻⁵ m⁴; com Capo = 0,40 daria 2,9·10⁻⁴ (8 vezes mais rígida). A V205, com o eixo dentro do mesmo P12, segue a P1
de sempre (1,92·10⁻⁵ medido e calculado).

Caso de teste (o da D-1525 com o pilar retangular): Fundação 0, Piso 1 a 3 m. P1 (0; 0) e P2 (6; 0), 20 × 20; P3 (3;
0,10), 14 × 40 girado 90° (40 em x), da fundação ao Piso 1. VA (0; 0)–(6; 0), 30 × 50. O eixo da VA fica 3 cm fora da face do P3 (a
meia altura 0,07 < 0,10) e a largura entra 8 cm nele (D-1525). Cálculo à mão da P1 de lado no P3 (um lance, L = 3,00):
    Capo = 0,14 (y, perpendicular à VA), Lapo = 0,40 (x)
    Leqv = mín(1,5 × 0,30; 0,40) = 0,40
    I = 0,75 × 0,40 × 0,14³/12 × (1/3,00) / 1,0 / 1,1 = 2,0788·10⁻⁵ m⁴

D-4230 (VI.11j7, 26/12/2026; FOR*MSE.GRE do TQS V25 da OBRA-15): Capo e Lapo são o B e o H da seção como lançada. O P12 é 14 × 40
(B = 14), e o caso é lançado assim (antes 40 × 14, a mesma planta; o resultado esperado não mudou). Com o P3 lançado 40 × 14 sem
giro, como o P27 da OBRA-15 (50 × 19, a 7,19·10⁻⁴ m⁴ no TQS contra 1,04·10⁻⁴ pelo lado perpendicular):
    Capo = 0,40, Lapo = 0,14; Leqv = mín(0,45; 0,14) = 0,14
    I = 0,75 × 0,14 × 0,40³/12 × (1/3,00) / 1,0 / 1,1 = 1,6970·10⁻⁴ m⁴
"""
import math

import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

I_MAO = 0.75 * 0.40 * 0.14 ** 3 / 12 * (1 / 3.00) / 1.0 / 1.1
I_LANCADO_40_14 = 0.75 * 0.14 * 0.40 ** 3 / 12 * (1 / 3.00) / 1.0 / 1.1


def _pilar(ed, nome, x, y, b, h, nasce, morre):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=morre.id)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = b, h
    ed.pilares.append(p)
    return p


def _gerar(modelo: str, modo: float | None, lancado=(0.14, 0.40), giro: float = math.pi / 2, **outros):
    ed = Edificio("D-1811", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = modelo
    fund, _piso = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.0, 0.20, 0.20, fund, fund)
    _pilar(ed, "P2", 6.0, 0.0, 0.20, 0.20, fund, fund)
    p3 = _pilar(ed, "P3", 3.0, 0.10, *lancado, fund, fund)
    p3.angulo = giro
    ed.pavimentos[1].vigas.append(el.Viga("VA", b=0.30, h=0.50, pontos=[(0.0, 0.0), (6.0, 0.0)]))
    crit = [Criterio(k, v, "edifício", ed.id) for k, v in (("portico_lepmol", 1.5), ("portico_redmol", 1.0),
                                                           ("portico_fator_modulo", 1.1),
                                                           # OBRA-9 no V22: Eci no pórtico e no superelemento (D-2597)
                                                           ("portico_vi_p1_modulo_tangente", 0.0),
                                                           ("portico_p1_fator_inercia", 0.75),
                                                           ("portico_flexibilizar_ligacoes", 1.0))]
    crit += [Criterio(k, v, "edifício", ed.id) for k, v in outros.items()]
    if modo is not None:
        crit.append(Criterio("portico_p1_eixo_fora", modo, "edifício", ed.id))
    snap = portico.gerar(Projeto(edificios=[ed], criterios=crit), ed)
    return snap, p3


def _molas_no_p3(snap, p3):
    topo = max((n for n in snap.nos if n.origem and any(o.elemento_id == p3.id for o in n.origem)), key=lambda n: n.z)
    off = {o.id for o in snap.offsets if o.no_analitico == topo.id and o.motivo == "ligacao_viga_pilar"}
    barras = [b for b in snap.barras if b.offset_i in off or b.offset_j in off]
    assert len(barras) == 2                         # a VA dos dois lados do P3 (D-1525)
    return [b.mola_i if b.offset_i in off else b.mola_j for b in barras]


def test_p1_de_lado_com_o_lado_perpendicular_como_capo():
    snap, p3 = _gerar("IV", 1.0)
    molas = _molas_no_p3(snap, p3)
    for m in molas:
        assert m is not None and m.comprimento == pytest.approx(0.10)
        assert m.inercia == pytest.approx(I_MAO, rel=1e-9)
    assert any(d.codigo == "K2-P1-DE-LADO" and "D-1811" in d.mensagem for d in snap.diagnosticos)


def test_a_secao_lancada_ao_contrario_da_a_ligacao_do_outro_lado_d4230():
    snap, p3 = _gerar("IV", 1.0, lancado=(0.40, 0.14), giro=0.0)
    assert [m.inercia for m in _molas_no_p3(snap, p3)] == pytest.approx([I_LANCADO_40_14] * 2, rel=1e-9)
    snap, p3 = _gerar("IV", 1.0, lancado=(0.40, 0.14), giro=0.0, portico_p1_de_lado_secao_lancada=0.0)      # como antes
    assert [m.inercia for m in _molas_no_p3(snap, p3)] == pytest.approx([I_MAO] * 2, rel=1e-9)


def test_padrao_pelo_modelo_vi_com_p1_iv_rigida():
    snap, p3 = _gerar("VI", None)
    assert all(m is not None and m.inercia == pytest.approx(I_MAO, rel=1e-9) for m in _molas_no_p3(snap, p3))
    snap, p3 = _gerar("IV", None)                  # D-1528 no Modelo IV: só o trecho rígido
    assert all(m is None for m in _molas_no_p3(snap, p3))


def test_zero_mantem_so_o_trecho_rigido():
    snap, p3 = _gerar("VI", 0.0)
    assert all(m is None for m in _molas_no_p3(snap, p3))
