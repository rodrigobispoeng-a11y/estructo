"""D-1967 (11/12/2026, OBRA-4): a soma Σ(1/Lᵢ) da mola P1 (D-188) usa o lance INTEIRO do pilar entre plantas, também
quando um nível auxiliar (patamar da escada, K.9a2) parte o lance com nó próprio; no nó do nível auxiliar, os lances do
nó do topo do lance.

Oráculo: o pórtico do TQS V26 da OBRA-4 (ESPACIAL/FOR0001.POR, pasta privada). P5 e P6, com o patamar a meia altura de
cada andar-tipo (pé-direito 3,06, barras de 1,53): as barras de ligação de 0,10 m das vigas do piso têm a inércia da
fórmula com Σ = 2/3,06 (o Estructo dava 2/1,53, o dobro, em 80 ligações); a do patamar (V901 a 53,76, lance
52,33–55,39 e o de cima 55,39–58,65) com Σ = 1/3,06 + 1/3,26.

Caso de teste: Fundação 0, Piso 1 a 3 m, Piso 2 a 6 m; o Piso 1 com nível auxiliar 1 a 1,50 m abaixo (cota 1,50).
P1 (0; 0) e P2 (5; 0), 30 × 30, até o Piso 2 (dois lances de 3,00). V1 15 × 50 no Piso 1 e VP 15 × 40 no nível 1, as
duas de P1 a P2. Cálculo à mão (REDMOL 1,0; fator do módulo 1,1; 0,75; Capo = Lapo = 0,30;
Leqv = mín(1,5 × 0,15; 0,30) = 0,225):
    V1 no Piso 1:   Σ = 1/3,00 + 1/3,00 = 0,6667   I = 0,75 × 0,225 × 0,30³/12 × 0,6667 / 1,1 = 2,3011·10⁻⁴ m⁴
    VP no patamar:  os lances do nó do topo, o mesmo Σ = 0,6667, a mesma I
    regra antiga:   V1 com 1/1,50 + 1/3,00 = 1,0 (× 1,5); VP com 1/1,50 + 1/1,50 = 1,3333 (× 2)

Pilar que nasce numa planta com outra embaixo, com rebaixo da base (OBRA-4: P919 nasce no lazer, 3,01, rebaixo 0,50,
barra de 2,51 a 3,01; o .POR tem Σ = 1/3,11 + 1/3,42, o andar de baixo de planta a planta): P3 (10; 0) 30 × 30 nasce no
Piso 1 (lance 3,00–6,00) com rebaixo 0,50; V3 15 × 50 de P2 a P3 no Piso 1. No P3:
    Σ = 1/3,00 (Fundação 0,00 → Piso 1 3,00) + 1/3,00 = 0,6667, a mesma I; regra antiga 1/0,50 + 1/3,00 = 2,3333 (× 3,5)
"""
import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, NivelAuxiliar, Pavimento, Projeto
from estructo.modelo import elementos as el

BASE = 0.75 * 0.225 * 0.30 ** 3 / 12 / 1.0 / 1.1
I_NOVA = BASE * (2 / 3.00)


def _gerar(regra: float | None):
    ed = Edificio("D-1967", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                                                      Pavimento("Piso 2", 6.0, 3.0, "Cobertura")])
    fund, piso1, piso2 = ed.pavimentos
    piso1.niveis_auxiliares = [NivelAuxiliar(1, 1.50, "Patamar")]
    for nome, x in (("P1", 0.0), ("P2", 5.0)):
        p = el.Pilar(nome, x=x, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=piso1.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.30, 0.30
        ed.pilares.append(p)
    p3 = el.Pilar("P3", x=10.0, y=0.0, nasce_pavimento_id=piso1.id, morre_pavimento_id=piso1.id, rebaixo_base=0.50)
    el.converter_pilar_antigo(ed, p3)
    el.sincronizar_lances(ed, p3)
    for lc in p3.lances:
        lc.b, lc.h = 0.30, 0.30
    ed.pilares.append(p3)
    piso1.vigas.append(el.Viga("V3", id="V3", b=0.15, h=0.50, pontos=[(5.0, 0.0), (10.0, 0.0)]))
    piso1.vigas.append(el.Viga("V1", id="V1", b=0.15, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)]))
    piso1.vigas.append(el.Viga("VP", id="VP", b=0.15, h=0.40, pontos=[(0.0, 0.0), (5.0, 0.0)], nivel_auxiliar=1))
    piso2.vigas.append(el.Viga("V2", id="V2", b=0.15, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)]))
    crit = [Criterio(k, v, "edifício", ed.id) for k, v in (("portico_lepmol", 1.5), ("portico_redmol", 1.0),
                                                           ("portico_fator_modulo", 1.1),
                                                           ("portico_p1_fator_inercia", 0.75),
                                                           ("portico_flexibilizar_ligacoes", 1.0))]
    if regra is not None:
        crit.append(Criterio("portico_p1_lance_inteiro", regra, "edifício", ed.id))
    return portico.gerar(Projeto(edificios=[ed], criterios=crit), ed)


def _molas(snap, viga_id):
    (b,) = snap.barras_de(viga_id)
    if viga_id == "V3":                                          # só a ponta no P3 (x = 10)
        no = b.no_j if snap.no(b.no_j).x > snap.no(b.no_i).x else b.no_i
        return (b.mola_j if no == b.no_j else b.mola_i).inercia
    assert b.mola_i is not None and b.mola_j is not None
    return b.mola_i.inercia, b.mola_j.inercia


def test_lance_partido_pelo_patamar_conta_inteiro():
    snap = _gerar(None)                                         # padrão: como o TQS
    assert [d.codigo for d in snap.diagnosticos if d.gravidade == "erro"] == []
    assert sorted({round(n.z, 6) for n in snap.nos}) == [0.0, 1.5, 2.5, 3.0, 6.0]   # patamar; base do P3 rebaixada
    for viga in ("V1", "VP"):
        assert _molas(snap, viga) == pytest.approx((I_NOVA, I_NOVA), rel=1e-9)
    assert _molas(snap, "V3") == pytest.approx(I_NOVA, rel=1e-9)


def test_regra_antiga_usa_a_barra_partida():
    snap = _gerar(0.0)
    assert _molas(snap, "V1") == pytest.approx((BASE * 1.0, BASE * 1.0), rel=1e-9)
    assert _molas(snap, "VP") == pytest.approx((BASE * 4 / 3, BASE * 4 / 3), rel=1e-9)
    assert _molas(snap, "V3") == pytest.approx(BASE * (1 / 0.50 + 1 / 3.00), rel=1e-9)
