"""U.15k (28/11/2026): memória da viga alavanca com a sapata de divisa, pelas verificações do motor do SapataCalc, e o
arranque do P1 com o Ø do pilar processado (U.15j).

Caso de `test_sapata_alavanca_motor` (P1 e P2 a 5,00 m; S1 de divisa 1,40 × 2,60, h 60/25, na face do P1 de 50 × 20;
VA1 30 × 80). Oráculo à mão (Bastos, 2019, 1.10, eq. 1.77):
- e1 = B1/2 − f − bp1/2 = 0,70 − 0 − 0,25 = 0,45 m; z = 5,00 m;
- R1 = N1·z/(z − e1) = N1·5,00/4,55, com N1 a normal do P1 na ELU1 (a ação que entrou no motor), em tf.
"""
from __future__ import annotations

import re

from types import SimpleNamespace as NS

import pytest
from test_fatia_pilar_2 import caso

from estructo import memoria as me
from estructo.fundacoes.sapatas import memoria_sapata as ms
from estructo.fundacoes.sapatas import processamento as ps
from estructo.modelo import sapatas as sm

# D-2238: oráculos à mão com a carga da viga também no trecho rígido (comportamento anterior)
pytestmark = pytest.mark.usefixtures("carga_viga_no_rigido_antes_d2238")

KN_TF = 9.80665


def _montar():
    proj, ed = caso()
    for pav in ed.pavimentos[1:]:
        for v in pav.vigas:
            v.cargas[0].valor = 60.0
    fund = ed.pavimentos[0]
    s1o, s2 = fund.sapatas
    s1 = sm.sapata_sob_pilares(ed, fund.id, [s1o.pilares[0]], "Divisa", dimensoes=(1.4, 2.6), lado_divisa="Esquerda",
                               altura=0.6, altura_borda=0.25, nome="S1")
    s1.profundidade, s1.tensao_admissivel = 0.6, 300.0
    s2.contorno = [(-0.9, -0.9), (0.9, -0.9), (0.9, 0.9), (-0.9, 0.9)]
    s2.altura = s2.altura_borda = 0.5
    s2.profundidade, s2.tensao_admissivel = 0.6, 300.0
    fund.sapatas = [s1, s2]
    fund.vigas_alavanca = [sm.viga_alavanca_entre(ed, fund, s1.id, s2.id, b=0.30, h=0.80)]
    return proj, ed, s1


@pytest.fixture(scope="module")
def alavanca():
    proj, ed, s1 = _montar()
    pil = NS(pilares={s1.pilares[0]: NS(lances=[NS(cota_base=0.0, resultado=NS(escolha=NS(arranjo=NS(
        bitola_mm=12.5, bitola_canto_mm=None))))])})
    proc = ps.processar(proj, ed, pilares=pil)
    ap = next(iter(proc.alavancas.values()))
    return ed, ap, ms.memoria_da_alavanca(ed, ap)


def test_reacao_da_divisa_contra_a_conta_a_mao(alavanca):
    _ed, ap, m = alavanca
    assert m.elemento == "Viga alavanca VA1"
    assert [s.titulo for s in m.secoes] == ["Dados da viga alavanca", "Geometria e cargas", "Viga alavanca",
                                            "Sapata de divisa"]
    pares = dict(m.secoes[0].blocos[0].pares)
    assert pares["Excentricidade da divisa"].startswith("e1 = B1/2 − f − bp1/2 = 0,450 m")
    n1 = next(a["N"] for a in ap.calculo["projeto"]["actions"] if a["case"] == "ELU1" and a["column"] == "P1")
    r1 = n1 * 5.00 / 4.55 / KN_TF
    flex = next(b for b in m.secoes[3].blocos if b.nome == "Sapata de divisa: flexão")
    # a ELU1 e a ELU1 (VTN) dão o mesmo R1 neste caso (sem viga de transição); qual das duas o memorial mostra é
    # desempate de arredondamento (D-1662 trocou), o oráculo é o valor
    assert re.search(r"ELU1( \(VTN\))?: R1 = " + f"{r1:.2f}".replace(".", ",") + " tf", flex.calculo)
    assert flex.situacao == me.ATENDE


def test_textos_em_tf_e_arranque_com_o_pilar(alavanca):
    _ed, _ap, m = alavanca
    todos = " ".join(v.calculo for v in m.verificacoes())
    assert " kN" not in todos and "(6,03 cm²)" in todos
    arr = next(v for v in m.verificacoes() if v.nome.startswith("Arranque do P1"))
    assert arr.situacao in (me.ATENDE, me.NAO_ATENDE) and "Ø12,5" in arr.calculo.replace("Ø12.5", "Ø12,5")
    assert not any("Arranque" in p for p in m.pendencias)


def test_alavanca_entra_no_memorial(alavanca):
    from estructo.aplicacoes import memorias as mm
    ed, ap, _m = alavanca
    proc = ps.ProcessamentoSapatas({}, [], alavancas={ap.alavanca_id: ap})
    assert [x.elemento for x in mm.memorias_de_fundacoes(ed, {"sapatas": proc}, nomes=["VA1"])] == ["Viga alavanca VA1"]


def test_alavanca_sem_calculo_fica_pendente():
    ap = ps.AlavancaProcessada("va", "VA9", "p", erro="sem a sapata do equilíbrio")
    m = ms.memoria_da_alavanca(None, ap)
    assert m.situacao == me.NAO_VERIFICADO and any("sem a sapata" in p for p in m.pendencias)
