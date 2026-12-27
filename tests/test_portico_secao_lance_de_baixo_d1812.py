"""D-1812 (11/12/2026, OBRA-9): na planta em que o pilar muda de seção, as vigas apoiam na seção do lance de BAIXO (a
da fôrma da planta) e ligam ao nó do topo dele; o lance de cima sai desse nó pelo offset rígido da mudança de seção.

Oráculo: o pórtico do TQS V22 da OBRA-9 original, Modelo VI (ESPACIAL/FOR0001.POR e .RSX, caso 6 «Todas permanentes e
acidentais dos pavimentos - VTN», pasta privada). O P22 passa de 34 × 40 (Térreo → Superior) a 34 × 19 (Superior →
Cobertura), com o centro deslocado 10,5 cm em y. No .POR as vigas do Superior (V252 40/55, barra 813; V218/V219,
barras 644/645) ligam ao nó 297, o centro do 34 × 40; o lance de cima (barra 911) sai do 297 com offset −0,105 em y.
A V252 passa a 1 cm da face do 34 × 19, mas dentro do 34 × 40: pelos momentos e giros do .RSX a ligação tem
K = 219,5/(7,26 − 4,88)·10⁻³ = 9,2·10⁴ kN·m/rad, a P1 normal (Capo 0,34 ao longo da viga); com a P1 «de lado» do
34 × 19 (D-1811, Capo 0,19) a ligação era 6 vezes mais flexível, o nó do P22 girava 1,05 mrad (TQS 4,88) e o
Superior inteiro transladava metade do que transladava no TQS (deriva sob verticais).

Caso de teste: Fundação 0, Piso 1 a 3 m, Piso 2 a 6 m. P1 (0; 0,10) e P2 (6; 0,10), 20 × 20, até o Piso 1. P3 (3; 0,10):
lance do Piso 1 40 (x) × 40 (y), lance do Piso 2 40 (x) × 12 (y), mesmo centro. VA (0; 0)–(6; 0) no Piso 1, 30 × 50,
com o eixo 10 cm fora do centro do P3: dentro do 40 × 40 (meia altura 0,20) e fora do 40 × 12 (meia altura 0,06), mas
dentro da largura da viga (0,15), a ligação de eixo fora da D-1523. Cálculo à mão (Σ 1/Lᵢ dos dois lances no nó,
L = 3,00 cada; REDMOL 1,0; fator do módulo 1,1):
    lance de baixo (regra nova): Capo = 0,40 (x), Lapo = 0,40, Leqv = mín(1,5 × 0,30; 0,40) = 0,40
        I = 0,75 × 0,40 × 0,40³/12 × (2/3,00) / 1,0 / 1,1 = 9,6970·10⁻⁴ m⁴
    lance de cima (regra antiga, P1 de lado da D-1811): Capo = 0,12 (y), Lapo = 0,40, Leqv = 0,40
        I = 0,75 × 0,40 × 0,12³/12 × (2/3,00) / 1,0 / 1,1 = 2,6182·10⁻⁵ m⁴
"""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

SOMA = 2 / 3.00
I_BAIXO = 0.75 * 0.40 * 0.40 ** 3 / 12 * SOMA / 1.0 / 1.1
I_CIMA_DE_LADO = 0.75 * 0.40 * 0.12 ** 3 / 12 * SOMA / 1.0 / 1.1


def _pilar(ed, nome, x, y, secoes, nasce, morre):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=morre.id)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    assert len(p.lances) == len(secoes)
    for lc, (b, h) in zip(p.lances, secoes):
        lc.b, lc.h = b, h
    ed.pilares.append(p)
    return p


def _gerar(regra: float | None):
    ed = Edificio("D-1812", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                                                      Pavimento("Piso 2", 6.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = "VI"
    fund, piso1, _piso2 = ed.pavimentos
    _pilar(ed, "P1", 0.0, 0.10, [(0.20, 0.20)], fund, fund)
    _pilar(ed, "P2", 6.0, 0.10, [(0.20, 0.20)], fund, fund)
    p3 = _pilar(ed, "P3", 3.0, 0.10, [(0.40, 0.40), (0.40, 0.12)], fund, piso1)
    piso1.vigas.append(el.Viga("VA", b=0.30, h=0.50, pontos=[(0.0, 0.0), (6.0, 0.0)]))
    crit = [Criterio(k, v, "edifício", ed.id) for k, v in (("portico_lepmol", 1.5), ("portico_redmol", 1.0),
                                                           ("portico_fator_modulo", 1.1),
                                                           # OBRA-9 no V22: Eci no pórtico e no superelemento (D-2597)
                                                           ("portico_vi_p1_modulo_tangente", 0.0),
                                                           ("portico_p1_fator_inercia", 0.75),
                                                           ("portico_flexibilizar_ligacoes", 1.0),
                                                           # os lados da D-1811, com que este oráculo foi escrito (D-4230)
                                                           ("portico_p1_de_lado_secao_lancada", 0.0))]
    if regra is not None:
        crit.append(Criterio("portico_secao_do_lance_de_baixo", regra, "edifício", ed.id))
    return portico.gerar(Projeto(edificios=[ed], criterios=crit), ed), p3


def _molas_no_p3(snap, p3):
    no = next(n for n in snap.nos if abs(n.z - 3.0) < 1e-6 and n.origem
              and any(o.elemento_id == p3.id for o in n.origem))
    off = {o.id for o in snap.offsets if o.no_analitico == no.id and o.motivo == "ligacao_viga_pilar"}
    barras = [b for b in snap.barras if b.offset_i in off or b.offset_j in off]
    assert len(barras) == 2                         # a VA dos dois lados do P3
    return [b.mola_i if b.offset_i in off else b.mola_j for b in barras]


def test_vigas_apoiam_na_secao_do_lance_de_baixo():
    snap, p3 = _gerar(None)                         # padrão: como o TQS
    for m in _molas_no_p3(snap, p3):
        assert m is not None and m.inercia == pytest.approx(I_BAIXO, rel=1e-9)
    assert not any(d.codigo == "K2-P1-DE-LADO" for d in snap.diagnosticos)


def test_regra_antiga_usa_o_lance_de_cima():
    snap, p3 = _gerar(0.0)
    for m in _molas_no_p3(snap, p3):
        assert m is not None and m.inercia == pytest.approx(I_CIMA_DE_LADO, rel=1e-9)
    assert any(d.codigo == "K2-P1-DE-LADO" for d in snap.diagnosticos)
