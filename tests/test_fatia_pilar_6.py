"""Fatia 6 de pilares (20/11/2026): pilar-parede (alongado) com estribo aberto, pelo exemplo do Eng. Rodrigo (seção
170 × 30, 28 φ25, «2x8 N3 ø 8 C/20 C=231» e «12x8 N4 ø 8 C=43»). Oráculos à mão em cada teste (D-425)."""
from __future__ import annotations

import pytest

from estructo import criterios as cr
from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.pilares import armacao as ar

COB = 0.03


def _lances(b=1.70, h=0.30, n=28, arranjo=(14, 2)):
    return [ar.LanceArmacao("GAR1", 0.0, 3.42, b, h, n, 25.0, 8.0, 0.20, arranjo=arranjo),
            ar.LanceArmacao("LZR", 3.42, 6.5, b, h, n, 25.0, 8.0, 0.20, arranjo=arranjo)]


def _armar(lances, estribo, grampos=ar.GRAMPO_TODAS):
    return ar.armar_pilar(lances, fck=35.0, cobrimento=COB, prolongamento_topo=0.35, embutimento_arranque=0.5,
                          arranque_junto=False, estribos_fundacao=True, traspasse_escritorio=True, fim_no_topo=True,
                          estribo_parede=estribo, grampos=grampos)


def _do_tipo(arm, tipo):
    return [p for p in arm.posicoes if p.tipo == tipo]


def test_criterio_padrao_aberto():
    d = cr.POR_CHAVE["pilares_estribo_parede"]
    assert tuple(d.opcoes) == ar.ESTRIBOS_PAREDE and d.padrao == ar.ESTRIBO_PAREDE_ABERTO


def test_pilar_parede_pela_14_4_2_4():
    # 170 / 30 = 5,67 > 5: pilar-parede; 140 / 30 = 4,67: não
    assert ar.eh_parede_retangular(_lances()[0])
    assert not ar.eh_parede_retangular(_lances(b=1.40, n=24, arranjo=(12, 2))[0])


def test_dois_estribos_em_u_por_camada():
    aberto, fechado = _armar(_lances(), ar.ESTRIBO_PAREDE_ABERTO), _armar(_lances(), ar.ESTRIBO_PAREDE_FECHADO)
    (u,), (f,) = _do_tipo(aberto, "estribo"), _do_tipo(fechado, "estribo")
    assert u.aberto and not f.aberto
    # costas = 170 − 2·3 = 164, perna = 30 − 2·3 = 24 (o exemplo: «164» e «24»)
    assert u.medidas_cm == (164.0, 24.0)
    # C = costas + perna + grampo de 24 (a outra perna e os dois ganchos; o grampo de 24 sai com C = 45 nesta
    # armação): 164 + 24 + 45 = 233 (o exemplo, com o grampo de 43: 164 + 24 + 43 = 231)
    (g,) = _do_tipo(aberto, "grampo")
    assert g.medidas_cm == (24.0,) and g.comprimento_cm == 45
    assert u.comprimento_cm == 164 + 24 + 45
    # 2 peças por camada: o dobro do estribo fechado, lance a lance
    assert u.quantidades == [2 * q for q in f.quantidades]


def test_grampo_em_toda_barra_que_nao_e_de_canto():
    arm = _armar(_lances(), ar.ESTRIBO_PAREDE_ABERTO)
    (u,), (g,) = _do_tipo(arm, "estribo"), _do_tipo(arm, "grampo")
    # 14 × 2 barras: 14 − 2 = 12 grampos em pé por camada (o exemplo: «12x8 N4»)
    camadas = [q // 2 for q in u.quantidades]
    camadas[0] -= arm.estribos_fundacao          # os da fundação não levam grampo
    assert g.quantidades == [12 * c for c in camadas]


def test_criterio_dos_grampos():
    d = cr.POR_CHAVE["pilares_grampos"]
    assert tuple(d.opcoes) == ar.GRAMPOS and d.padrao == ar.GRAMPO_ENVOLVE


def test_grampo_que_envolve_o_estribo_segue_os_20_phi_t():
    # envolvendo o estribo (padrão, 18.2.4): a mesma contagem do estribo fechado, que conta com os 20φt (16 cm com φt 8)
    todas = _armar(_lances(), ar.ESTRIBO_PAREDE_ABERTO)
    envolve = _armar(_lances(), ar.ESTRIBO_PAREDE_ABERTO, ar.GRAMPO_ENVOLVE)
    fechado = _armar(_lances(), ar.ESTRIBO_PAREDE_FECHADO, ar.GRAMPO_ENVOLVE)
    (ge,), (gf,), (gt,) = _do_tipo(envolve, "grampo"), _do_tipo(fechado, "grampo"), _do_tipo(todas, "grampo")
    assert ge.quantidades == gf.quantidades and sum(ge.quantidades) < sum(gt.quantidades)
    assert gt.em_toda_barra and not ge.em_toda_barra


def test_fora_do_pilar_parede_fica_o_fechado():
    arm = _armar(_lances(b=1.40, n=24, arranjo=(12, 2)), ar.ESTRIBO_PAREDE_ABERTO)
    assert not any(p.aberto for p in _do_tipo(arm, "estribo"))


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


@pytest.mark.parametrize("modelo", (pdt.MODELO_LANCE, pdt.MODELO_PRUMADA))
@pytest.mark.parametrize("posicao", pdt.POSICOES_ESTRIBO)
def test_detalhe_com_os_dois_u_e_a_chamada_2x(modelo, posicao):
    ls = _lances()
    arm = _armar(ls, ar.ESTRIBO_PAREDE_ABERTO)
    docs = pdt.documentos("P1", ls, arm, nivel_base="FUND", cobrimento=COB, embutimento_arranque=0.5, modelo=modelo,
                          posicao_estribo=posicao)
    t = _textos(docs[0])
    assert "2x32" in t and "C=233" in t and "164" in t and t.count("24") >= 3     # 2 pernas do croqui + grampo
    assert any(x.startswith("2XN") for x in t)          # faixa da elevação: «2XN3 12XN4» (2 peças por camada)
    assert all(pdt.sobreposicoes(d) == [] for d in docs)
