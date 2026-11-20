"""Fatia 5 de pilares (20/11/2026): seção que muda entre lances, critério `pilares_variacao_secao` com as três opções
do Eng. Rodrigo e a rotação (PE44), a redução maior que 5 cm com chumbadores (P5 Lance 5) e o engarrafamento só da
fiada da face que recua (P1 Lance 5). Oráculos calculados à mão em cada teste (D-424 para as hipóteses)."""
from __future__ import annotations

import math

import pytest

from estructo import criterios as cr
from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.pilares import armacao as ar

COB = 0.03


def _armar(lances, fck, opcao):
    return ar.armar_pilar(lances, fck=fck, cobrimento=COB, prolongamento_topo=0.35, embutimento_arranque=0.5,
                          arranque_junto=False, estribos_fundacao=True, traspasse_escritorio=True, fim_no_topo=True,
                          variacao_secao=opcao)


def _p5():
    # P5 Lance 5 do escritório: 120 × 35 embaixo, 120 × 25 em cima com a face de baixo comum (redução de 10 cm)
    return [ar.LanceArmacao("GAR1", 0.0, 3.42, 1.20, 0.35, 18, 25.0, 8.0, 0.20, arranjo=(9, 2)),
            ar.LanceArmacao("LZR", 3.42, 6.5, 1.20, 0.25, 18, 25.0, 8.0, 0.20, arranjo=(9, 2))]


def _pe44():
    # PE44: 122 × 30 embaixo; em cima 30 × 70 (girado), a 48,6 cm da face esquerda, 20 cm abaixo da face de baixo
    return [ar.LanceArmacao("GAR3", 0.0, 3.24, 1.22, 0.30, 24, 12.5, 5.0, 0.12, arranjo=(12, 2)),
            ar.LanceArmacao("TER", 3.24, 6.24, 0.30, 0.70, 8, 12.5, 5.0, 0.12, arranjo=(2, 4),
                            origem=(0.486, -0.20))]


def _p1():
    # P1 Lance 5 do escritório: 170 × 30 embaixo; em cima 165 × 25, recuando 5 cm na face esquerda e na de baixo
    return [ar.LanceArmacao("GAR1", 0.0, 3.42, 1.70, 0.30, 28, 25.0, 8.0, 0.20, arranjo=(14, 2)),
            ar.LanceArmacao("LZR", 3.42, 6.5, 1.65, 0.25, 28, 25.0, 8.0, 0.20, arranjo=(14, 2), origem=(0.05, 0.05))]


def _longs(arm, nivel):
    return [p for p in arm.posicoes if p.tipo == "longitudinal" and nivel in p.lances]


def test_criterio_tem_as_tres_opcoes_e_padrao_seguem():
    d = cr.POR_CHAVE["pilares_variacao_secao"]
    assert tuple(d.opcoes) == ar.VARIACOES
    assert d.padrao == ar.VARIACAO_SEGUEM


def test_p5_opcao3_seguem_as_de_baixo_e_nascem_chumbadores():
    arm = _armar(_p5(), 25.0, ar.VARIACAO_CHUMBADORES)
    baixo = _longs(arm, "GAR1")
    seguem = [p for p in baixo if not p.morre]
    morrem = [p for p in baixo if p.morre]
    # a fiada de baixo (9) cabe no estribo de cima; a de cima (9) fica fora e morre
    assert [p.quantidade for p in seguem] == [9] and [p.quantidade for p in morrem] == [9]
    assert seguem[0].comprimento_cm == 342 + 100          # pé-direito + 40φ (D-422)
    assert morrem[0].comprimento_cm == math.floor(342 - 3)   # nível menos o cobrimento (7.4.7)
    ch = [p for p in arm.posicoes if p.tipo == "chumbador"]
    assert len(ch) == 1 and ch[0].quantidade == 9          # as 9 de cima sem par
    # P5: 40φ abaixo (regra do escritório, D-424) e 40φ acima: 100 + 100 = 200
    assert ch[0].medidas_cm == (100, 100) and ch[0].comprimento_cm == 200
    assert not any("D-424" in p for p in arm.pendencias)


def test_p5_opcao2_sem_chumbadores_fica_pendencia():
    arm = _armar(_p5(), 25.0, ar.VARIACAO_SEGUEM)
    assert not [p for p in arm.posicoes if p.tipo == "chumbador"]
    assert any("D-424" in p for p in arm.pendencias)


def test_p45_opcao2_traspasse_sem_a_distancia_entre_barras():
    # P45 da prancha 011: 40 × 19 embaixo (6 φ12,5), 30 × 19 em cima (4), lance de 335; a que segue sai com
    # 335 + 40φ = 335 + 50 = 385, sem somar a distância entre as barras emendadas (Eng. Rodrigo, 20/11/2026, D-424)
    ls = [ar.LanceArmacao("SUB", 0.0, 3.35, 0.40, 0.19, 6, 12.5, 5.0, 0.12, arranjo=(3, 2)),
          ar.LanceArmacao("TER", 3.35, 6.5, 0.30, 0.19, 4, 12.5, 5.0, 0.15, arranjo=(2, 2))]
    arm = _armar(ls, 35.0, ar.VARIACAO_SEGUEM)
    seguem = [p for p in _longs(arm, "SUB") if not p.morre and not p.engarrafa]
    assert [p.comprimento_cm for p in seguem] == [335 + 50]


def test_p5_opcao1_esperas_como_antes():
    arm = _armar(_p5(), 25.0, ar.VARIACAO_ESPERAS)
    assert not [p for p in arm.posicoes if p.tipo == "chumbador"]
    assert any(e.no_lance_de_baixo for e in arm.emendas)   # as de cima descem como esperas (D-312)


@pytest.mark.parametrize("opcao", ar.VARIACOES)
def test_pe44_rotacao_todas_morrem_e_chumbadores(opcao):
    arm = _armar(_pe44(), 35.0, opcao)
    baixo = _longs(arm, "GAR3")
    assert len(baixo) == 1 and baixo[0].morre and baixo[0].quantidade == 24
    assert baixo[0].comprimento_cm == 324 - 3
    ch = [p for p in arm.posicoes if p.tipo == "chumbador"]
    # 40φ = 50 abaixo do nível e 50 acima (o PE44 desenhado tem 40 abaixo; regra do escritório de 20/11/2026)
    assert len(ch) == 1 and ch[0].quantidade == 8 and ch[0].medidas_cm == (50, 50) and ch[0].comprimento_cm == 100


def test_p1_engarrafa_so_a_fiada_que_recua():
    arm = _armar(_p1(), 25.0, ar.VARIACAO_SEGUEM)
    baixo = _longs(arm, "GAR1")
    retas = [p for p in baixo if not p.engarrafa and not p.morre]
    dobra = [p for p in baixo if p.engarrafa]
    # P1: 13 retas (fiada de cima menos o canto esquerdo) e 15 dobradas (fiada de baixo e o canto de cima à esquerda)
    assert [p.quantidade for p in retas] == [13] and [p.quantidade for p in dobra] == [15]
    assert retas[0].comprimento_cm == 342 + 100
    # dobra do escritório (P1 Lance 5): desvio = recuo da face, 5 cm, a 1:5 → 25 cm; trecho √(25² + 5²) = 25,5 → 26
    lv = math.ceil(5.0 * 5.0 - 1e-6)
    assert lv == 25 and dobra[0].medidas_cm == (25, 5.0, 100)
    assert math.ceil(math.hypot(25, 5)) == 26
    assert dobra[0].comprimento_cm == math.ceil(342 + math.hypot(lv, 5.0) - lv - 1e-6) + 100     # 343 + 100
    # o desvio fica na região da viga: sem estribos a mais (Eng. Rodrigo, 20/11/2026)
    assert all(e.estribos_extra == 0 for e in arm.engarrafamentos)


def _docs(lances, arm, nome):
    return pdt.documentos(nome, lances, arm, nivel_base="FUND", cobrimento=COB, embutimento_arranque=0.5,
                          modelo=pdt.MODELO_LANCE)


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def test_detalhe_p5_chumbadores_como_barra_que_nasce_e_cota_em_cadeia():
    ls = _p5()
    arm = _armar(ls, 25.0, ar.VARIACAO_CHUMBADORES)
    docs = _docs(ls, arm, "P5")
    d = docs[0]
    # sem marcação colorida: o chumbador sai com o símbolo de barra que nasce (convenção do escritório, 20/11/2026)
    assert not [o for o in d.objetos if o.anotacao is not None and o.anotacao.tipo == "Hachura"
                and (o.anotacao.cor or "").upper() == "#FF0000"]
    numero = pdt.numeracao_do_lance(arm, "GAR1")
    n_ch = next(p.numero for p in numero.posicoes if p.tipo == "chumbador")
    t = _textos(d)
    assert t.count(f"N{n_ch}") >= 2                       # na legenda da seção e na chamada da elevação
    assert "10" in t and "25" in t and "35" in t          # cadeia 25 | 10 e a total 35
    assert all(pdt.sobreposicoes(x) == [] for x in docs)


def test_detalhe_p1_engarrafada_com_chamada_do_detalhe():
    ls = _p1()
    docs = _docs(ls, _armar(ls, 25.0, ar.VARIACAO_SEGUEM), "P1")
    t = _textos(docs[0])
    assert 'DETALHE "A"' in t and "OBRIGATÓRIO" in t
    assert "5" in t and "165" in t and "170" in t         # cadeia 5 | 165 e a total
    assert all(pdt.sobreposicoes(x) == [] for x in docs)
