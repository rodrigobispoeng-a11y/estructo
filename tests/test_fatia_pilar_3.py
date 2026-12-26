"""Fatia 3 de pilares (19/11/2026): número de barras diferente entre lances, pelo modelo do TQS enviado pelo Eng.
Rodrigo (P1 Lances 1 - 3: 8 ø16 → 6 ø16 → 4 ø12,5).

Regra (Eng. Rodrigo, 19/11/2026): barra com barra acima no mesmo alinhamento continua (○) e faz o traspasse; barra
sem barra acima morre (●) no nível de cima menos o cobrimento, numa posição própria («2 N3 ø16 C=297» em cada lance
do modelo). Oráculo à mão:
- pé-direito 300 cm, cobrimento 3 cm (CAA II): a que morre tem C = ⌊300 − 3⌋ = 297;
- traspasse do escritório (fck ≥ 30, D-422) para ø16: 40φ = 64 → 65 cm; a que continua: 300 + 65 = 365
  (o modelo do TQS mostra 364, sem o arredondamento de 5 em 5 do escritório);
- Térreo: 8 barras, o Primeiro tem 6 → 6 continuam e 2 morrem; Primeiro: 6, a Cobertura tem 4 → 4 continuam e 2
  morrem; Cobertura (último lance, D-309): 4 ø12,5 com C = 297;
- arranque separado: 8 barras (todas as do primeiro lance).
"""
from __future__ import annotations

import pytest

from estructo.pilares import armacao as ar

PD, C = 300, 3


def _lances():
    return [ar.LanceArmacao("Térreo", 0.0, 3.0, 0.50, 0.20, 8, 16.0, 5.0, 0.12, arranjo=(4, 2)),
            ar.LanceArmacao("Primeiro", 3.0, 6.0, 0.50, 0.20, 6, 16.0, 5.0, 0.12, arranjo=(3, 2)),
            ar.LanceArmacao("Cobertura", 6.0, 9.0, 0.50, 0.20, 4, 12.5, 5.0, 0.12, arranjo=(2, 2))]


def _armar():
    return ar.armar_pilar(_lances(), fck=30.0, cobrimento=C / 100, prolongamento_topo=0.35,
                          embutimento_arranque=0.57, arranque_junto=False, estribos_fundacao=True,
                          traspasse_escritorio=True, fim_no_topo=True)


def test_barras_que_morrem_contra_a_conta_a_mao():
    arm = _armar()
    longs = [(p.bitola_mm, p.comprimento_cm, p.lances, p.quantidades, p.morre)
             for p in arm.posicoes if p.tipo == "longitudinal"]
    l0 = ar.traspasse_do_escritorio_cm(16.0)
    assert l0 == 65
    assert longs == [(16.0, PD + l0, ["Térreo", "Primeiro"], [6, 4], False),
                     (16.0, PD - C, ["Térreo", "Primeiro"], [2, 2], True),
                     (12.5, PD - C, ["Cobertura"], [4], False)]
    (arr,) = [p for p in arm.posicoes if p.tipo == "arranque"]
    assert arr.quantidade == 8
    assert [ar.barras_que_morrem(_lances(), i) for i in range(3)] == [2, 2, 0]


def test_mesmo_numero_de_barras_nao_cria_posicao_que_morre():
    ls = _lances()
    ls[1] = ar.LanceArmacao("Primeiro", 3.0, 6.0, 0.50, 0.20, 8, 16.0, 5.0, 0.12, arranjo=(4, 2))
    arm = ar.armar_pilar(ls, fck=30.0, cobrimento=0.03, prolongamento_topo=0.35, embutimento_arranque=0.57,
                         arranque_junto=False, traspasse_escritorio=True, fim_no_topo=True)
    assert [(p.lances, p.quantidades) for p in arm.posicoes if p.morre] == [(["Primeiro"], [4])]


def test_detalhe_simbolos_e_secao():
    from estructo.aplicacoes import pilar_detalhe as pdt
    ls, arm = _lances(), _armar()
    b0, _ = pdt._barras_do_lance(arm, ls, 0, 35, 0.57)
    b1, _ = pdt._barras_do_lance(arm, ls, 1, 35, 0.57)
    b2, _ = pdt._barras_do_lance(arm, ls, 2, 35, 0.57)
    assert [(b.pos.tipo, b.q, b.simbolo) for b in b0] == [("arranque", 8, "aberta"), ("longitudinal", 6, "aberta"),
                                                          ("longitudinal", 2, "cheia")]
    assert [(b.q, b.simbolo) for b in b1] == [(4, "aberta"), (2, "cheia")]
    assert [(b.q, b.simbolo) for b in b2] == [(4, "cheia")]
    # na seção: as barras sem par no arranjo de cima (as 2 do meio de cada face comprida que sobram)
    baixo = [(0.0, 0.0), (3.0, 0.0), (0.0, 1.0), (3.0, 1.0), (1.0, 0.0), (2.0, 0.0), (1.0, 1.0), (2.0, 1.0)]
    cima = [(0.0, 0.0), (3.0, 0.0), (0.0, 1.0), (3.0, 1.0), (1.5, 0.0), (1.5, 1.0)]
    mortos = pdt._sem_par(baixo, cima, 2)
    assert len(mortos) == 2 and all(baixo[k][0] in (1.0, 2.0) for k in mortos)
    assert {baixo[k][1] for k in mortos} == {0.0, 1.0}          # uma em cada face


def test_documento_sem_sobreposicao():
    from estructo.aplicacoes import pilar_detalhe as pdt
    docs = pdt.documentos("P1", _lances(), _armar(), nivel_base="Fundação", cobrimento=0.03,
                          embutimento_arranque=0.57)
    assert len(docs) == 1
    assert not pdt.sobreposicoes(docs[0])
