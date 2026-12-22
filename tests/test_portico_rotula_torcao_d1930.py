"""D-1930 (VI.10b3i, OBRA-2): ponta de viga apoiada em viga que tem divisor de torção próprio menor que o dos critérios.

A rótula do giro em torno do y local na ponta apoiada em viga (D-51) faz o papel da torção desprezível da viga que
recebe: o TQS não põe rótula, liga a ponta e divide a inércia à torção da viga por 100 (FOR0001.POR da OBRA-2: campo
100 nas seções das vigas comuns). A VPROT101 da OBRA-2 tem «TOR» 0,01 (J × 100 no .POR, seção 68) e a V124 que nasce
nela sai com M− de 128 kN·m na ponta (barra 443, comb. 12); com a rótula, a V124 descarregava na V138, que saía com o
dobro do Mk+ do TQS. Só conectividade, sem solver: oráculos escritos à mão em cada teste.
"""
from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

import pytest

pytestmark = pytest.mark.usefixtures("portico_viga_apoiada_rotula_antes_d2352")

LIVRE = (False,) * 6


def _pilar(ed, nome, x, y, nasce):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=nasce.id)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.20
    ed.pilares.append(p)


def _caso(divisor_v1, criterio=None):
    """V1 (0;0)→(5;0) nos pilares P1 e P2; VB (2,5;0)→(2,5;4) apoiada na V1 (apoio declarado) e no P3 (2,5;4): dois
    apoios, então a ponta sobre a V1 é a rotulada da D-51 (não é o balanço da D-1221)."""
    ed = Edificio("Pórtico", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                        Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    crit = [] if criterio is None else [Criterio("portico_divisor_torcao_vigas", criterio, "edifício", ed.id)]
    proj = Projeto(edificios=[ed], criterios=crit)
    fund, cob = ed.pavimentos
    for nome, x, y in (("P1", 0.0, 0.0), ("P2", 5.0, 0.0), ("P3", 2.5, 4.0)):
        _pilar(ed, nome, x, y, fund)
    v1 = el.Viga("V1", b=0.30, h=0.70, pontos=[(0.0, 0.0), (5.0, 0.0)], divisor_torcao=divisor_v1)
    vb = el.Viga("VB", b=0.15, h=0.50, pontos=[(2.5, 0.0), (2.5, 4.0)], apoios=[v1.id])
    cob.vigas += [v1, vb]
    s = portico.gerar(proj, ed)
    assert s.erros == []
    def no_encontro(n):
        return (round(s.no(n).x, 6), round(s.no(n).y, 6)) == (2.5, 0.0)
    # alturas diferentes: a VB chega ao nó dela no encontro, ligado ao da V1 por elo rígido (K.2)
    (b,) = [x for x in s.barras_de(vb.id) if x.tipo == "portico" and (no_encontro(x.no_i) or no_encontro(x.no_j))]
    lib = b.liberacoes_i if no_encontro(b.no_i) else b.liberacoes_j
    return lib, s, v1


def test_viga_que_recebe_com_torcao_dos_criterios_mantem_a_rotula():
    """Oráculo: sem divisor próprio (o dos critérios, 100) a ponta da VB sobre a V1 continua rotulada só no giro em
    torno do y local (5º grau de liberdade), como antes (D-51)."""
    lib, _s, _v1 = _caso(None)
    assert lib == (False, False, False, False, True, False)


def test_viga_que_recebe_com_tor_proprio_menor_fica_continua_d1930():
    """Oráculo: V1 com «TOR» 0,01 (a VPROT101 da OBRA-2): a ponta da VB fica sem liberação nenhuma, e a torção da V1
    entra com J × 100 (fator 1/0,01 nos três conjuntos de rigidez)."""
    lib, s, v1 = _caso(0.01)
    assert lib == LIVRE
    for barra in (x for x in s.barras_de(v1.id) if x.tipo == "portico"):
        assert {c: m[3] for c, m in barra.modificadores} == {"ELS": 100.0, "ELU_horizontal": 100.0,
                                                             "ELU_vertical": 100.0}


def test_tor_proprio_igual_ou_maior_que_o_dos_criterios_mantem_a_rotula():
    """Oráculo: «TOR» 100 (igual ao critério) e 200 (torção ainda menor) não pedem a torção da viga: rótula mantida.
    Com o critério do edifício em 1 (J cheio em todas), «TOR» 0,5 fica contínua e «TOR» 1 não."""
    for divisor in (100.0, 200.0):
        assert _caso(divisor)[0] == (False, False, False, False, True, False)
    assert _caso(0.5, criterio=1.0)[0] == LIVRE
    assert _caso(1.0, criterio=1.0)[0] == (False, False, False, False, True, False)
