"""U.13a: armação do pilar ao longo dos lances. Oráculos à mão (NBR 6118:2023, 9.3.2.1, 9.4.2.4, 9.4.2.5, 9.4.6.1,
9.5.2.2, 9.5.2.3 e 9.5.2.4).

Valores comuns (C25, CA-50, boa aderência): fctm = 0,3·25^(2/3) = 2,5650; fctd = 0,7·2,5650/1,4 = 1,2825;
fbd = 2,25·1,2825 = 2,8856 MPa; fyd = 500/1,15 = 434,78 MPa; φ10: ℓb = 10/4·434,78/2,8856 = 376,7 mm (≥ 25φ = 250).
Estribo CA-60: fywd = mín(600/1,15 = 521,7; 435) = 435 MPa (17.4.2.2).
Ramos na emenda φ10 com estribo φ5: n ≥ (10²·434,78)/(5²·435) = 3,998 → 4; 1 ramo por estribo na emenda de canto
(CONSERVADOR, D-310) → 4 estribos, 2 em cada terço extremo; s,emenda = mín(12; 40/3/2 = 6,67) = 6,67 cm; no traspasse
de 40 cm: ⌈40/6,67⌉ = 6, mais 2 a 4φ além das pontas = 8.
"""
from __future__ import annotations

import math

import pytest

from estructo.pilares import armacao as ar


def test_traspasse_de_compressao_a_mao():
    """φ10: ℓb,nec = ℓb = 376,7 mm; ℓ0c = máx(376,7; 0,6·376,7 = 226; 150; 200) = 376,7 mm; 40φ = 400 mm → 40 cm.
    φ12,5: ℓb = 470,8 mm; 40φ = 500 → 50 cm. φ20: ℓb = 753,4; 40φ = 800 → 80 cm.
    C20: fctm = 0,3·20^(2/3) = 2,2104; fbd = 2,25·0,7·2,2104/1,4 = 2,4867; φ10: ℓb = 2,5·434,78/2,4867 = 437,1 mm >
    40φ = 400 → 43,7 cm, de 5 em 5 para cima: 45 cm (a norma governa)."""
    assert ar.traspasse_compressao_cm(25.0, 10.0) == 40
    assert ar.traspasse_compressao_cm(25.0, 12.5) == 50
    assert ar.traspasse_compressao_cm(25.0, 20.0) == 80
    assert ar.traspasse_compressao_cm(20.0, 10.0) == 45


def test_traspasse_de_tracao_a_mao():
    """9.5.2.2.1, α0t = 2,0 (100 % emendadas na mesma seção, Tabela 9.4). C25 φ10: ℓ0t = 2,0·376,7 = 753,4 mm ≥
    máx(0,3·2,0·376,7 = 226; 150; 200) e > 40φ = 400 → 75,3 cm → 80 cm. φ20: 2,0·753,4 = 1506,8 mm → 150,7 → 155 cm."""
    assert ar.traspasse_tracao_cm(25.0, 10.0) == 80
    assert ar.traspasse_tracao_cm(25.0, 20.0) == 155


def test_ramos_de_estribo_na_emenda_a_mao():
    """9.5.2.4.1: n·At·fywd ≥ Aφ·fyd. φ10/φ5: 3,998 → 4. φ20/φ5: 400·434,78/(25·435) = 15,99 → 16.
    φ20/φ6,3: 400·434,78/(39,69·435) = 10,07 → 11."""
    assert ar.ramos_na_emenda(10.0, 5.0) == 4
    assert ar.ramos_na_emenda(20.0, 5.0) == 16
    assert ar.ramos_na_emenda(20.0, 6.3) == 11


def test_comprimento_do_estribo_30x14_a_mao():
    """Estribo φ5 CA-60, medidas externas 25 × 9 cm, ganchos de 135° (9.4.6.1). Pino 3φ = 15 mm → raio no eixo
    r = 7,5 + 2,5 = 10 mm; ponta reta máx(5φ; 5 cm) = 50 mm; trecho do gancho r·tg 67,5° + 50 = 24,14 + 50 = 74,14 mm.
    Eixo: 24,5 + 8,5 + 24,5 + 8,5 = 66 cm, mais 2 ganchos de 7,414 = 80,83 cm. Convenção de medidas externas: + φ·tg(θ/2)
    por dobra: 3 cantos de 90° × 0,5 = 1,5 cm e 2 dobras de 135° × 0,5·tg 67,5° = 2,41 cm → 84,74 cm → 85 cm.
    (A prancha-modelo cota 83, pela convenção do escritório: fica na D-309.)"""
    assert ar._comprimento_estribo_cm(0.25, 0.09, 5.0, "60A") == 85


def _lances():
    return [ar.LanceArmacao("TER", 0.00, 3.35, 0.30, 0.14, 4, 10.0, 5.0, 0.12),
            ar.LanceArmacao("COB1", 3.35, 6.50, 0.30, 0.14, 4, 10.0, 5.0, 0.12),
            ar.LanceArmacao("COB2", 6.50, 8.40, 0.30, 0.14, 4, 10.0, 5.0, 0.12)]


def test_pilar_de_tres_lances_a_mao():
    """Pilar 30 × 14, c = 2,5 cm, 4 φ10 em todos os lances, estribo φ5 c/12, C25; lances de 335, 315 e 190 cm, com
    80 cm de prolongamento no último (o arranjo da prancha-modelo). Barras comprimidas (hipótese, D-309).
    Longitudinais: 335 + 40 = 375; 315 + 40 = 355; último 190 + 80 = 270 (sem traspasse).
    Estribos: medidas 30 − 5 = 25 e 14 − 5 = 9 cm.
      TER (sem emenda no pé, sem arranque): ⌈335/12⌉ = 28.
      COB1: 8 na emenda + ⌈(315 − 40)/12 = 22,9⌉ = 23 → 31.
      COB2: 8 na emenda + ⌈(270 − 40)/12 = 19,2⌉ = 20 → 28. Total 28 + 31 + 28 = 87 da mesma posição.
    (A prancha-modelo tem 28 + 27 + 23 = 78: não adensa na emenda; a 9.5.2.4 manda adensar quando é preciso, D-310.)
    Prolongamento 80 cm ≥ ℓb,nec = 37,7 cm: sem pendência.
    Numeração: N1 estribos, N2 a N4 as longitudinais de baixo para cima."""
    arm = ar.armar_pilar(_lances(), fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    est = arm.da_posicao(1)
    assert est.tipo == "estribo" and est.medidas_cm == (25.0, 9.0) and est.quantidade == 28 + 31 + 28
    assert est.espacamento_cm == 12.0 and est.lances == ["TER", "COB1", "COB2"] and est.comprimento_cm == 85
    longs = [arm.da_posicao(n) for n in (2, 3, 4)]
    assert [(p.tipo, p.comprimento_cm, p.quantidade, p.lances) for p in longs] == [
        ("longitudinal", 375, 4, ["TER"]), ("longitudinal", 355, 4, ["COB1"]), ("longitudinal", 270, 4, ["COB2"])]
    assert arm.traspasses_cm == {(10.0, False): 40}
    assert [(e.nivel, e.comprimento_cm, e.ramos_necessarios, e.s_emenda_cm, e.estribos) for e in arm.emendas] == [
        ("COB1", 40, 4, 6.7, 8), ("COB2", 40, 4, 6.7, 8)]
    assert arm.pendencias == ()


def test_arranque_separado_do_primeiro_lance():
    """U.13e3f (D-317), o arranque separado, como o TQS-Pilar sem "Juntar armadura do arranque e primeiro lance": os
    três lances de 300 cm do test_arranque_e_lances_iguais_somam, 4 φ10 comprimidas, embutimento 60 cm, gancho 20.
    Arranque: 20 + 60 + 40 (traspasse φ10 comprimida, o mesmo dos outros lances) = 120 cm, 4 barras.
    Longitudinais: L1 300 + 40 = 340 (agora começa no nível de baixo), L2 340 e L3 300 + 40 de prolongamento = 340 →
    uma posição só com 12 barras.
    Emenda no pé de L1 como nos outros lances (40 cm, 4 ramos, s = 40/3/2 = 6,7, 8 estribos):
    estribos L1 8 + ⌈260/12⌉ = 22 → 30; L2 30; L3 8 + ⌈300/12⌉ = 25 → 33. Total 93.
    Na faixa constante (D-356), só ⌈altura/s⌉: 25 + 25 + ⌈340/12⌉ = 29 → 79, sem estribos na emenda."""
    ls = [ar.LanceArmacao("L1", 0.0, 3.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12),
          ar.LanceArmacao("L2", 3.0, 6.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12),
          ar.LanceArmacao("L3", 6.0, 9.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12)]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.40, embutimento_arranque=0.60,
                         arranque_junto=False)
    assert [(p.tipo, p.comprimento_cm, p.quantidade, p.lances) for p in arm.posicoes] == [
        ("arranque", 120, 4, ["L1"]), ("estribo", 85, 93, ["L1", "L2", "L3"]),
        ("longitudinal", 340, 12, ["L1", "L2", "L3"])]
    assert [(e.nivel, e.comprimento_cm, e.ramos_necessarios, e.s_emenda_cm, e.estribos) for e in arm.emendas] == [
        ("L1", 40, 4, 6.7, 8), ("L2", 40, 4, 6.7, 8), ("L3", 40, 4, 6.7, 8)]
    cte = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.40, embutimento_arranque=0.60,
                         arranque_junto=False, estribos_traspasse=ar.TRASPASSE_CONSTANTE)
    assert cte.da_posicao(2).quantidade == 25 + 25 + 29
    # sem embutimento não há arranque: a opção não muda nada
    sem = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.40, arranque_junto=False)
    assert sem == ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.40)


def test_criterio_de_juntar_o_arranque():
    """D-317 e D-421: sempre junto, sempre separado, ou pelos limites: junta com φ ≥ a bitola mínima e pé-direito do
    primeiro lance ≤ o máximo; padrões do escritório (Eng. Rodrigo, 19/11/2026): qualquer bitola e até 2,00 m."""
    assert ar.juntar_arranque(ar.ARRANQUE_SEMPRE_JUNTO, 10.0, 9.0)
    assert not ar.juntar_arranque(ar.ARRANQUE_SEPARADO, 25.0, 3.0)
    assert ar.juntar_arranque(ar.ARRANQUE_PELOS_LIMITES, 10.0, 1.10)        # P26 do modelo: junto
    assert ar.juntar_arranque(ar.ARRANQUE_PELOS_LIMITES, 10.0, 2.0)
    assert not ar.juntar_arranque(ar.ARRANQUE_PELOS_LIMITES, 10.0, 3.0)     # fatia 2: separado (D-421)
    assert not ar.juntar_arranque(ar.ARRANQUE_PELOS_LIMITES, 20.0, 2.01)
    assert not ar.juntar_arranque(ar.ARRANQUE_PELOS_LIMITES, 12.5, 1.5, bitola_min_mm=16.0)
    assert ar.juntar_arranque(ar.ARRANQUE_PELOS_LIMITES, 16.0, 6.0, bitola_min_mm=16.0, pe_direito_max=6.0)
    with pytest.raises(ValueError):
        ar.juntar_arranque("talvez", 16.0, 3.0)


def test_arranque_e_lances_iguais_somam():
    """Arranque como na prancha-modelo (D-311, regra trocada a pedido do Eng. Rodrigo em 15/11/2026: o desenho idêntico
    à prancha; antes era um arranque separado de 60 + 40 = 100 cm): as barras do primeiro lance descem 60 cm na
    fundação com o gancho de 20 cm no pé: N1 = 20 + 60 + 300 + 40 = 420 cm, 4 barras, sem emenda no pé do L1.
    Três lances de 300 cm, prolongamento de 40 cm: L2 300 + 40 = 340 e o último 300 + 40 = 340 → uma posição, 8 barras.
    Estribos: L1 sem emenda ⌈300/12⌉ = 25; L2 8 + ⌈260/12 = 21,7⌉ = 22 → 30; L3 (altura 340) 8 + ⌈300/12⌉ = 25 → 33.
    Total 88. Prolongamento 40 ≥ 37,7: sem pendência. Conferência com a prancha (P39, só medidas): 20 + 35 + 120 + 40 =
    215 = o C do N1 dela."""
    ls = [ar.LanceArmacao("L1", 0.0, 3.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12),
          ar.LanceArmacao("L2", 3.0, 6.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12),
          ar.LanceArmacao("L3", 6.0, 9.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12)]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.40, embutimento_arranque=0.60)
    assert (arm.da_posicao(1).tipo, arm.da_posicao(1).comprimento_cm, arm.da_posicao(1).quantidade) == ("arranque", 420, 4)
    assert (arm.da_posicao(2).tipo, arm.da_posicao(2).quantidade) == ("estribo", 25 + 30 + 33)
    longs = [p for p in arm.posicoes if p.tipo == "longitudinal"]
    assert [(p.comprimento_cm, p.quantidade, p.lances) for p in longs] == [(340, 8, ["L2", "L3"])]
    assert [e.nivel for e in arm.emendas] == ["L2", "L3"] and arm.pendencias == ()
    p39 = [ar.LanceArmacao("SUB", -1.20, 0.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12),
           ar.LanceArmacao("TER", 0.0, 3.35, 0.30, 0.14, 4, 10.0, 5.0, 0.12)]
    assert ar.armar_pilar(p39, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80,
                          embutimento_arranque=0.35).da_posicao(1).comprimento_cm == 215


def test_lance_tracionado_usa_traspasse_de_tracao():
    """L1 com barras tracionadas: traspasse de tração de 80 cm (acima). L1: C = 300 + 80 = 380. L2 (último, 40 cm de
    prolongamento): 340. Emenda no pé do L2 com 80 cm: 4 ramos, s,emenda = mín(12; 80/3/2 = 13,3) = 12;
    ⌈80/12 = 6,7⌉ = 7 + 2 = 9 no traspasse; fora: ⌈(340 − 80)/12 = 21,7⌉ = 22 → 31. L1 sem emenda: ⌈300/12⌉ = 25."""
    ls = [ar.LanceArmacao("L1", 0.0, 3.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12, tracionadas=True),
          ar.LanceArmacao("L2", 3.0, 6.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12)]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.40)
    longs = [p for p in arm.posicoes if p.tipo == "longitudinal"]
    assert [(p.comprimento_cm, p.lances) for p in longs] == [(380, ["L1"]), (340, ["L2"])]
    assert arm.traspasses_cm == {(10.0, True): 80}
    (e,) = arm.emendas
    assert (e.nivel, e.comprimento_cm, e.tracionadas, e.estribos) == ("L2", 80, True, 9)
    assert arm.da_posicao(1).quantidade == 25 + 31


def test_tracao_no_lance_de_cima_tambem_governa_a_emenda():
    """L1 comprimido, L2 tracionado, L3 comprimido: a emenda no pé do L2 tem barras do L1 e do L2, e o L2 traciona →
    traspasse de tração de 80 cm (CONSERVADOR); a do pé do L3 também (barras do L2 tracionadas). L1: 300 + 80 = 380;
    L2: 300 + 80 = 380; L3: 300 + 40 = 340."""
    ls = [ar.LanceArmacao("L1", 0.0, 3.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12),
          ar.LanceArmacao("L2", 3.0, 6.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12, tracionadas=True),
          ar.LanceArmacao("L3", 6.0, 9.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12)]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.40)
    assert [(e.nivel, e.comprimento_cm, e.tracionadas) for e in arm.emendas] == [("L2", 80, True), ("L3", 80, True)]
    longs = [p for p in arm.posicoes if p.tipo == "longitudinal"]
    assert [(p.comprimento_cm, p.lances) for p in longs] == [(380, ["L1", "L2"]), (340, ["L3"])]


def test_bitolas_diferentes_emendam_pela_maior():
    """φ12,5 embaixo e φ10 em cima: traspasse e ramos pela φ12,5 (CONSERVADOR): 50 cm; L1 = 300 + 50 = 350.
    Ramos: 156,25·434,78/(25·435) = 6,25 → 7. φ > 32 mm: sem traspasse (9.5.2.1), recusado."""
    ls = [ar.LanceArmacao("L1", 0.0, 3.0, 0.30, 0.14, 4, 12.5, 5.0, 0.12),
          ar.LanceArmacao("L2", 3.0, 6.0, 0.30, 0.14, 4, 10.0, 5.0, 0.12)]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.40)
    (e,) = arm.emendas
    assert (e.bitola_mm, e.comprimento_cm, e.ramos_necessarios) == (12.5, 50, 7)
    assert [p.comprimento_cm for p in arm.posicoes if p.tipo == "longitudinal"] == [350, 340]
    grossas = [ar.LanceArmacao("L1", 0.0, 3.0, 0.60, 0.60, 4, 40.0, 10.0, 0.20),
               ar.LanceArmacao("L2", 3.0, 6.0, 0.60, 0.60, 4, 40.0, 10.0, 0.20)]
    with pytest.raises(ar.ArmacaoNaoCoberta):
        ar.armar_pilar(grossas, fck=25.0, cobrimento=0.025, prolongamento_topo=2.0)


def test_emenda_de_barra_grossa_adensa_os_estribos():
    """Dois lances de 300 cm, 4 φ20, estribo φ5 c/12, C25, 40 cm de prolongamento no topo. Traspasse φ20 = 80 cm
    (acima); 16 ramos → 16 estribos, 8 em cada terço extremo: s,emenda = mín(12; 80/3/8 = 3,33) = 3,33 cm;
    ⌈80/3,33⌉ = 24 + 2 = 26 no traspasse; fora: ⌈(340 − 80)/12⌉ = 22 → L2 com 48; L1: ⌈300/12⌉ = 25.
    Prolongamento 40 cm < ℓb,nec φ20 = 75,3 cm → pendência (ancoragem do topo não verificada)."""
    ls = [ar.LanceArmacao("L1", 0.0, 3.0, 0.40, 0.40, 4, 20.0, 5.0, 0.12),
          ar.LanceArmacao("L2", 3.0, 6.0, 0.40, 0.40, 4, 20.0, 5.0, 0.12)]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.40)
    (e,) = arm.emendas
    assert (e.ramos_necessarios, e.s_emenda_cm, e.estribos) == (16, 3.3, 26)
    assert arm.da_posicao(1).quantidade == 25 + 48
    assert len(arm.pendencias) == 1 and "75 cm" in arm.pendencias[0]


def test_prolongamento_curto_fica_pendente():
    """φ10, prolongamento de 30 cm < ℓb,nec = 37,7 cm → pendência; 40 cm → sem pendência."""
    curto = ar.armar_pilar(_lances(), fck=25.0, cobrimento=0.025, prolongamento_topo=0.30)
    assert len(curto.pendencias) == 1 and "COB2" in curto.pendencias[0]
    assert ar.armar_pilar(_lances(), fck=25.0, cobrimento=0.025, prolongamento_topo=0.40).pendencias == ()
    with pytest.raises(TypeError):
        ar.armar_pilar(_lances(), fck=25.0, cobrimento=0.025)     # prolongamento obrigatório


def test_aumento_de_secao_emenda_no_pe_do_lance_de_cima():
    """U.13e3a, seção que aumenta no lance de cima, sem engarrafamento (D-313, CONSERVADOR): a emenda fica no pé do
    lance de cima, como na seção igual; as barras de baixo cabem na seção de cima e sobem o traspasse, acrescido da
    distância entre os eixos no pior caso (alinhamento por um canto) quando passa de 4φ (analogia com a 9.5.2.2, como
    na D-312); as de cima nascem no nível. L1 0–3,00 m 25 × 50 e L2 3,00–6,00 m 30 × 60, 4 φ10, estribo φ5 c/12,
    c = 2,5 cm, C25, 80 cm de prolongamento.
    - traspasse de compressão φ10: 40 cm (U.13a); distância √(5² + 10²) = 11,18 cm > 4φ = 4 cm → 51,18 → 55 cm;
    - L1: 300 + 55 = 355; L2: 300 + 80 = 380, começando no nível;
    - estribos L1 (20 × 45): ⌈300/12⌉ = 25; L2 (25 × 55): emenda no pé, 4 ramos (U.13a), s = mín(12; 55/3/2 = 9,17)
      → ⌈55/9,17⌉ + 2 = 8, mais ⌈(380 − 55)/12 = 27,1⌉ = 28 → 36.
    Seção que aumenta numa direção e diminui na outra fica recusada."""
    ls = [ar.LanceArmacao("L1", 0.0, 3.00, 0.25, 0.50, 4, 10.0, 5.0, 0.12),
          ar.LanceArmacao("L2", 3.00, 6.00, 0.30, 0.60, 4, 10.0, 5.0, 0.12)]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    pos = [(p.tipo, p.comprimento_cm, p.quantidade, p.lances, p.medidas_cm) for p in arm.posicoes]
    assert pos == [("estribo", ar._comprimento_estribo_cm(0.20, 0.45, 5.0, "60A"), 25, ["L1"], (20.0, 45.0)),
                   ("estribo", ar._comprimento_estribo_cm(0.25, 0.55, 5.0, "60A"), 36, ["L2"], (25.0, 55.0)),
                   ("longitudinal", 355, 4, ["L1"], ()), ("longitudinal", 380, 4, ["L2"], ())]
    (e,) = arm.emendas
    assert (e.nivel, e.comprimento_cm, e.estribos, e.no_lance_de_baixo, e.descida_cm) == ("L2", 55, 8, False, 0.0)
    with pytest.raises(ar.ArmacaoNaoCoberta, match="aumenta numa direção e diminui na outra"):
        ar.armar_pilar([ar.LanceArmacao("L1", 0.0, 3.00, 0.30, 0.50, 4, 10.0, 5.0, 0.12),
                        ar.LanceArmacao("L2", 3.00, 6.00, 0.25, 0.60, 4, 10.0, 5.0, 0.12)],
                       fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)


def test_engarrafamento_na_secao_que_diminui():
    """U.13e3b, engarrafamento como opção (D-312; a NBR 6118 não trata: ACI 318-19, 10.7.4 por analogia): inclinação
    ≤ 1:6, sem dobrar quando uma face recua 75 mm ou mais, estribos a até 150 mm da dobra para 1,5 × a componente
    horizontal da força no trecho inclinado. L1 0–3,00 m 30 × 60, L2 3,00–6,00 m 25 × 55, estribo φ5 CA-60 c/12,
    c = 2,5 cm, C25, 80 cm de prolongamento, inclinação 1:6.
    - recuos 5 e 5 cm < 7,5: dobra. No pior caso (alinhamento por um canto) a barra do canto oposto anda 5 e 5 cm; a
      dobrada termina dentro do estribo de cima, ao lado da barra de cima ao longo da face, a (φ1 + φ2)/2 = 1,0 cm entre
      eixos (U.13e3b2d): desvio √((5 + 1,0)² + 5²) = 7,81 cm com φ10; trecho inclinado em Lv = 6 × 7,81 = 46,9 → 47 cm,
      terminando no nível; o inclinado mede √(47² + 7,81²) = 47,64 cm, 0,64 cm a mais que a altura que vence;
    - 4 φ10: traspasse de compressão 40 cm sem a distância (barras encostadas depois da dobra); L1: ⌈300 + 0,64⌉ + 40 =
      341; L2: 380, nascendo no nível; estribos L2 (20 × 50): emenda no pé, 4 ramos, s = mín(12; 40/3/2 = 6,67) →
      ⌈40/6,67⌉ + 2 = 8, mais ⌈340/12 = 28,3⌉ = 29 → 37. Dobra: força na barra 0,785 cm² × 43,48 kN/cm² = 34,15 kN;
      desvio na direção de maior componente 5 + 1,0 = 6,0 cm no trecho de 47,64; × 4 barras × 1,5 = 34,15 × 6,0/47,64
      × 6 = 25,80 kN; estribo com 2 ramos: 2 × 0,196 × 43,5 = 17,08 kN → ⌈1,51⌉ = 2 estribos; na faixa de ±15 cm há
      ⌊30/12⌋ = 2 → nenhum a mais: L1 com ⌈300/12⌉ = 25; camadas na rampa ⌊47/12⌋ + 1 = 4;
    - 4 φ16: desvio √((5 + 1,6)² + 5²) = 8,28 cm, Lv = 6 × 8,28 = 49,7 → 50 cm, inclinado √(50² + 8,28²) = 50,68;
      traspasse 65 cm (40φ = 64 → 65); L1: ⌈300,68⌉ + 65 = 366; força 2,011 × 43,48 = 87,42 kN; componente 6,6 cm;
      87,42 × 4 × 6,6/50,68 × 1,5 = 68,30 kN → ⌈68,30/17,08 = 3,998⌉ = 4 estribos, 2 a mais → L1 com 27; camadas
      ⌊50/12⌋ + 1 + 2 = 7;
    - 30 × 60 → 25 × 50 (a face recua 10 cm ≥ 7,5) não dobra: esperas como na D-312; com o trecho inclinado maior que o
      lance de baixo (inclinação 1:20: Lv = 20 × 7,81 = 157 cm > 120 cm), também esperas.
    (A primeira versão levava a barra dobrada até a posição da de cima, sobre ela: desvio 7,07 e Lv 43; a segunda
    (U.13e3b2a) a parava na diagonal antes dela, 6,07 e Lv 37, fora do estribo de cima. A colocação 3D mostrou as duas
    colisões (D-388); a regra mudou, não a conta.)"""
    def arma(b2, h2, phi, altura1=3.00, inclinacao=1 / 6):
        ls = [ar.LanceArmacao("L1", 0.0, altura1, 0.30, 0.60, 4, phi, 5.0, 0.12),
              ar.LanceArmacao("L2", altura1, altura1 + 3.00, b2, h2, 4, phi, 5.0, 0.12)]
        return ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80,
                              engarrafamento_inclinacao=inclinacao)

    arm = arma(0.25, 0.55, 10.0)
    pos = [(p.tipo, p.comprimento_cm, p.quantidade, p.lances) for p in arm.posicoes]
    assert pos == [("estribo", ar._comprimento_estribo_cm(0.25, 0.55, 5.0, "60A"), 25, ["L1"]),
                   ("estribo", ar._comprimento_estribo_cm(0.20, 0.50, 5.0, "60A"), 37, ["L2"]),
                   ("longitudinal", 341, 4, ["L1"]), ("longitudinal", 380, 4, ["L2"])]
    (e,) = arm.emendas
    assert (e.nivel, e.comprimento_cm, e.estribos, e.no_lance_de_baixo) == ("L2", 40, 8, False)
    assert arm.engarrafamentos == (ar.Engarrafamento("L2", 7.81, 47, 0, 4),)
    arm = arma(0.25, 0.55, 16.0)
    assert [(p.tipo, p.comprimento_cm, p.quantidade) for p in arm.posicoes if p.lances == ["L1"]] == [
        ("estribo", ar._comprimento_estribo_cm(0.25, 0.55, 5.0, "60A"), 27), ("longitudinal", 366, 4)]
    assert arm.engarrafamentos == (ar.Engarrafamento("L2", 8.28, 50, 2, 7),)
    for arm in (arma(0.25, 0.50, 10.0), arma(0.25, 0.55, 10.0, altura1=1.20, inclinacao=0.05), arma(0.25, 0.55, 10.0, inclinacao=0.0)):
        assert arm.engarrafamentos == () and arm.emendas[0].no_lance_de_baixo
    with pytest.raises(ValueError, match="1:6"):
        arma(0.25, 0.55, 10.0, inclinacao=0.2)
    # φ16 embaixo e φ10 em cima: encosto (16 + 10)/2 = 1,3 cm, e a de baixo 0,3 cm mais para dentro para não passar do
    # estribo de cima: desvio √((5 + 1,3)² + (5 + 0,3)²) = √67,78 = 8,23 cm, Lv = ⌈49,4⌉ = 50, inclinado 50,67;
    # força 87,42 × 4 × 6,3/50,67 × 1,5 = 65,2 kN → ⌈3,82⌉ = 4, 2 a mais; camadas 4 + 1 + 2 = 7; traspasse φ16 65 cm
    ls = [ar.LanceArmacao("L1", 0.0, 3.00, 0.30, 0.60, 4, 16.0, 5.0, 0.12),
          ar.LanceArmacao("L2", 3.00, 6.00, 0.25, 0.55, 4, 10.0, 5.0, 0.12)]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, engarrafamento_inclinacao=1 / 6)
    assert arm.engarrafamentos == (ar.Engarrafamento("L2", 8.23, 50, 2, 7),)
    assert [p.comprimento_cm for p in arm.posicoes if p.tipo == "longitudinal"] == [366, 380]
    # 30 × 60 → 29 × 60 com φ10: a barra ainda tem que entrar no estribo de cima e ficar ao lado da de cima: desvio
    # √((1 + 1)² + 0²) = 2 cm, Lv = 12, camadas ⌊12/12⌋ + 1 = 2 (antes do U.13e3b2d: esperas)
    arm = arma(0.29, 0.60, 10.0)
    assert arm.engarrafamentos == (ar.Engarrafamento("L2", 2.0, 12, 0, 2),) and not arm.emendas[0].no_lance_de_baixo
    # dois engarrafamentos seguidos, de baixo para cima: o do meio tem emenda no pé (φ16: 65 cm, sem a distância) e a
    # dobra de cima tem que caber acima dela: 50 + 65 = 115 cm. Com L2 de 1,16 m cabe; com 1,14 m não cabe e cairia
    # em esperas, que pedem ainda mais (65 + 75 + folga): recusado
    def tres(altura2):
        ls = [ar.LanceArmacao("L1", 0.0, 3.00, 0.30, 0.60, 4, 16.0, 5.0, 0.12),
              ar.LanceArmacao("L2", 3.00, 3.00 + altura2, 0.25, 0.55, 4, 16.0, 5.0, 0.12),
              ar.LanceArmacao("L3", 3.00 + altura2, 6.00 + altura2, 0.20, 0.50, 4, 16.0, 5.0, 0.12)]
        return ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, engarrafamento_inclinacao=1 / 6)

    assert [(g.nivel, g.altura_cm) for g in tres(1.16).engarrafamentos] == [("L2", 50), ("L3", 50)]
    with pytest.raises(ar.ArmacaoNaoCoberta, match="maior que o lance L2"):
        tres(1.14)


def test_pilar_circular():
    """U.13e3c1, seção circular (D-314): estribo circular fechado, pontas sobrepostas 15 cm (ACI 318-19 25.7.2.4.1 por
    analogia) com ganchos de 135°; sem grampos (ACI 318-19 25.7.2.3 por analogia). D = 40 cm, c = 2,5 cm, 6 φ12,5,
    estribo φ5 CA-60 c/15, C25, dois lances de 3,00 m, 80 cm de prolongamento.
    - estribo: diâmetro externo 40 − 5 = 35 cm; círculo no eixo π × 34,5 = 108,38; os dois ganchos de 135° como no
      grampo (test_comprimento_do_grampo_a_mao: 2 × 7,414 + 2,41 = 17,24); + 15 → 140,62 → 141;
    - traspasse φ12,5: 50 cm (40φ, U.13a); L1 300 + 50 = 350; L2 300 + 80 = 380;
    - estribos: L1 ⌈300/15⌉ = 20; L2 emenda no pé, ramos ⌈12,5² × 434,8 / (5² × 435)⌉ = ⌈6,25⌉ = 7, 4 estribos por
      terço, s = mín(15; 50/3/4 = 4,17) → ⌈50/4,17⌉ + 2 = 14, mais ⌈330/15⌉ = 22 → 36; mesma posição: 56;
    - seção que diminui de D = 40 para 30: distância no pior caso (círculos tangentes num ponto) ΔD = 10 cm > 4φ →
      traspasse 50 + 10 = 60; forma que muda entre lances e forma desconhecida são recusadas. (A primeira versão usava
      √2·ΔD = 14,1 → 65, o pior caso do retangular, que no círculo não acontece: a regra mudou, não a conta.)"""
    def lance(nome, z0, d, forma="circular"):
        return ar.LanceArmacao(nome, z0, z0 + 3.00, d, d, 6, 12.5, 5.0, 0.15, forma=forma)

    assert ar._comprimento_estribo_circular_cm(0.35, 5.0, "60A") == 141
    arm = ar.armar_pilar([lance("L1", 0.0, 0.40), lance("L2", 3.0, 0.40)], fck=25.0, cobrimento=0.025,
                         prolongamento_topo=0.80)
    assert [(p.tipo, p.comprimento_cm, p.quantidade, p.medidas_cm) for p in arm.posicoes] == [
        ("estribo", 141, 56, (35.0,)), ("longitudinal", 350, 6, ()), ("longitudinal", 380, 6, ())]
    assert arm.pendencias == ()
    arm = ar.armar_pilar([lance("L1", 0.0, 0.40), lance("L2", 3.0, 0.30)], fck=25.0, cobrimento=0.025,
                         prolongamento_topo=0.80)
    assert arm.emendas[0].comprimento_cm == 60 and arm.emendas[0].no_lance_de_baixo
    with pytest.raises(ar.ArmacaoNaoCoberta, match="forma muda"):
        ar.armar_pilar([lance("L1", 0.0, 0.40), lance("L2", 3.0, 0.40, "retangular")], fck=25.0, cobrimento=0.025,
                       prolongamento_topo=0.80)
    with pytest.raises(ar.ArmacaoNaoCoberta, match="forma em L"):
        ar.armar_pilar([lance("L1", 0.0, 0.40, "em L")], fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)


def test_engarrafamento_no_pilar_circular():
    """Engarrafamento num pilar circular (D-312, D-314; revisão do U.13e3c1): D = 40 → 35 cm, 6 φ12,5, estribo φ5
    CA-60 c/15, c = 2,5 cm, C25, 80 cm de prolongamento, inclinação 1:6.
    - recuo ΔD = 5 cm < 7,5: dobra. Pior caso, círculos tangentes: a barra anda ΔD = 5 cm para dentro e termina ao lado
      da de cima no círculo das barras de cima (raio r = 17,5 − 2,5 − 0,5 − 0,625 = 13,875 cm), a corda (φ1 + φ2)/2 =
      1,25 cm dela (U.13e3b2d): desvio² = ΔD² + 1,25² × (1 + ΔD/r) = 25 + 1,5625 × 1,3604 = 27,126 → 5,21 cm;
      Lv = 6 × 5,208 = 31,2 → 32 cm; inclinado √(32² + 27,126) = 32,42, 0,42 a mais;
    - traspasse 50 cm sem a distância; L1: ⌈300,42⌉ + 50 = 351; L2: 300 + 80 = 380;
    - dobra (no circular, o desvio inteiro numa direção, CONSERVADOR): 1,227 cm² × 43,48 = 53,35 kN por barra;
      6 barras × 5,208/32,42 × 1,5 = 77,1 kN; estribo de 2 ramos 17,08 kN → ⌈4,52⌉ = 5, na faixa de ±15 cm há
      ⌊30/15⌋ = 2 → 3 a mais: L1 com ⌈300/15⌉ + 3 = 23; camadas na rampa ⌊32/15⌋ + 1 + 3 = 6;
    - estribo de L2: diâmetro externo 30, π × 29,5 = 92,68 + 17,24 + 15 = 124,92 → 125; quantidade como no
      test_pilar_circular (emenda no pé): 36."""
    def lance(nome, z0, d):
        return ar.LanceArmacao(nome, z0, z0 + 3.00, d, d, 6, 12.5, 5.0, 0.15, forma="circular")

    arm = ar.armar_pilar([lance("L1", 0.0, 0.40), lance("L2", 3.0, 0.35)], fck=25.0, cobrimento=0.025,
                         prolongamento_topo=0.80, engarrafamento_inclinacao=1 / 6)
    assert [(p.tipo, p.comprimento_cm, p.quantidade, p.lances) for p in arm.posicoes] == [
        ("estribo", 141, 23, ["L1"]), ("estribo", 125, 36, ["L2"]),
        ("longitudinal", 351, 6, ["L1"]), ("longitudinal", 380, 6, ["L2"])]
    assert arm.engarrafamentos == (ar.Engarrafamento("L2", 5.21, 32, 3, 6),)
    # φ16 embaixo e φ10 em cima (revisão do U.13e3b2d): r = 17,5 − 2,5 − 0,5 − 0,5 = 14,0; δ = (16 − 10)/20 = 0,3;
    # encosto 1,3; fim no raio r1 = 13,7 a 1,3 da de cima; a de baixo a r0 = 14,0 + 5 = 19,0 do centro;
    # cos θ = (14,0² + 13,7² − 1,3²)/(2 × 14,0 × 13,7) = 382/383,6 = 0,995829; d² = 19,0² + 13,7² − 2 × 19,0 × 13,7 ×
    # 0,995829 = 30,26 → 5,50 cm; Lv = ⌈6 × 5,501 = 33,01⌉ = 34; inclinado √(34² + 30,26) = 34,44; L1 ⌈300,44⌉ + 65 =
    # 366; força 6 × 2,011 × 43,48 = 524,5 kN × 5,501/34,44 × 1,5 = 125,7 kN → ⌈7,36⌉ = 8, 6 a mais: L1 com 26;
    # camadas ⌊34/15⌋ + 1 + 6 = 9
    ls = [ar.LanceArmacao("L1", 0.0, 3.00, 0.40, 0.40, 6, 16.0, 5.0, 0.15, forma="circular"),
          ar.LanceArmacao("L2", 3.00, 6.00, 0.35, 0.35, 6, 10.0, 5.0, 0.15, forma="circular")]
    grossa = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, engarrafamento_inclinacao=1 / 6)
    assert grossa.engarrafamentos == (ar.Engarrafamento("L2", 5.5, 34, 6, 9),)
    assert [(p.tipo, p.comprimento_cm, p.quantidade) for p in grossa.posicoes if p.lances == ["L1"]] == [
        ("estribo", 141, 26), ("longitudinal", 366, 6)]
    assert arm.emendas[0].comprimento_cm == 50 and not arm.emendas[0].no_lance_de_baixo


def test_bitola_de_canto_diferente():
    """U.13e3d, 4 barras de canto com outra bitola (o `ArranjoRetangular.bitola_canto_mm` do U.10b2b): uma posição para
    os cantos e outra para as intermediárias, com o mesmo comprimento; a emenda de todas com o traspasse e o
    adensamento da maior bitola (CONSERVADOR, D-315). 30 × 60, arranjo (2, 4), estribo φ5 CA-60 c/12, c = 2,5 cm, C25.
    - 4 φ20 + 4 φ16, dois lances de 3,00 m, 80 cm de prolongamento, arranque com 35 cm de embutimento e gancho de 20:
      traspasse φ20 = 40φ = 80 cm (ℓb = 20/4 × 434,8/2,886 = 753 mm < 800); arranque 20 + 35 + 300 + 80 = 435 (N1 4 φ20 e
      N2 4 φ16); L2 300 + 80 = 380 (4 φ20 e 4 φ16); emenda: ramos ⌈20² × 434,8/(5² × 435)⌉ = ⌈15,99⌉ = 16, 8 por terço,
      s = mín(12; 80/3/8 = 3,33) → ⌈80/3,33⌉ + 2 = 26, mais ⌈300/12⌉ = 25 → 51 em L2; L1 25. Grampos: canto a
      2,5 + 0,5 + 1,0 = 4,0 cm das faces (eixo y = 26), intermediárias em ±26/3 = ±8,67, a 17,3 cm do canto > 10 →
      2 por camada, 25 cm (C = 42): 50 e 102;
    - engarrafamento 30 × 60 → 25 × 55 com 4 φ16 nos cantos e 4 φ10, 1:6: encosto pela maior, (16 + 16)/2 = 1,6 cm,
      desvio 8,28 e Lv 50 como no test_engarrafamento_na_secao_que_diminui; força de todas as barras
      (4 × 2,011 + 4 × 0,785) × 43,48 = 486,3 kN; 486,3 × 6,6/50,68 × 1,5 = 95,0 kN → ⌈95,0/17,08 = 5,56⌉ = 6, 4 a mais
      → L1 com 29; camadas ⌊50/12⌋ + 1 + 4 = 9; L1 ⌈300,68⌉ + 65 = 366 nas duas posições."""
    def lance(nome, z0, b, h, canto, phi=16.0):
        return ar.LanceArmacao(nome, z0, z0 + 3.00, b, h, 8, phi, 5.0, 0.12, arranjo=(2, 4), bitola_canto_mm=canto)

    arm = ar.armar_pilar([lance("L1", 0.0, 0.30, 0.60, 20.0), lance("L2", 3.0, 0.30, 0.60, 20.0)], fck=25.0,
                         cobrimento=0.025, prolongamento_topo=0.80, embutimento_arranque=0.35)
    assert [(p.tipo, p.bitola_mm, p.comprimento_cm, p.quantidade, p.quantidades) for p in arm.posicoes] == [
        ("arranque", 20.0, 435, 4, [4]), ("arranque", 16.0, 435, 4, [4]), ("estribo", 5.0, 177, 76, [25, 51]),
        ("grampo", 5.0, 42, 152, [50, 102]), ("longitudinal", 20.0, 380, 4, [4]), ("longitudinal", 16.0, 380, 4, [4])]
    (e,) = arm.emendas
    assert (e.bitola_mm, e.comprimento_cm, e.ramos_necessarios, e.estribos) == (20.0, 80, 16, 26)
    arm = ar.armar_pilar([lance("L1", 0.0, 0.30, 0.60, 16.0, 10.0), lance("L2", 3.0, 0.25, 0.55, 16.0, 10.0)],
                         fck=25.0, cobrimento=0.025, prolongamento_topo=0.80, engarrafamento_inclinacao=1 / 6)
    assert arm.engarrafamentos == (ar.Engarrafamento("L2", 8.28, 50, 4, 9),)
    assert [(p.tipo, p.bitola_mm, p.comprimento_cm, p.quantidade) for p in arm.posicoes if p.lances == ["L1"]
            and p.tipo != "grampo"] == [("estribo", 5.0, 177, 29), ("longitudinal", 16.0, 366, 4),
                                        ("longitudinal", 10.0, 366, 4)]
    with pytest.raises(ValueError, match="bitola de canto"):
        ar.armar_pilar([ar.LanceArmacao("L1", 0.0, 3.0, 0.40, 0.40, 6, 12.5, 5.0, 0.15, forma="circular",
                                        bitola_canto_mm=16.0)], fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    with pytest.raises(ValueError, match="menor que a das intermediárias"):
        ar.armar_pilar([lance("L1", 0.0, 0.30, 0.60, 12.5)], fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)


def test_pilar_em_l_com_estribo_por_retangulo():
    """U.13e3e1, pilar em L (D-316, CONSERVADOR): L de 60 × 60 com pernas de 20 cm, c = 2,5 cm, estribo φ5 c/15,
    10 φ12,5, um lance de 3,00 m com 80 cm de prolongamento. Retângulos: a perna de baixo 60 × 20 e a da esquerda
    20 × 60, um estribo fechado cada (55 × 15 e 15 × 55 externos), em todas as ⌈380/15⌉ = 26 camadas.
    Eixos a d = 2,5 + 0,5 + 0,625 = 3,625 cm das faces: vértices (3,625; 3,625), (56,375; 3,625), (56,375; 16,375),
    (16,375; 16,375) (o reentrante), (16,375; 56,375), (3,625; 56,375); intermediárias em x = 30 na face de baixo,
    x = 36,375 na de cima da perna de baixo, y = 30 na da esquerda e y = 36,375 na da direita da perna vertical.
    Grampos (20φt = 10 cm de uma barra travada, que são os cantos de cada estribo e o reentrante, no cruzamento do
    ramo de cima do estribo de baixo com o ramo da direita do outro):
    - estribo de baixo: x = 30 a 26,4 cm dos cantos e x = 36,375 a 20 cm do reentrante e do canto → 2 em pé, medida
      20 − 5 = 15;
    - estribo da esquerda: y = 30 a 26,4 cm e y = 36,375 a 20 cm → 2 deitados, 15;
    4 por camada, C = 14,5 + 14,83 + 2,41 = 31,74 → 32 (test_comprimento_do_grampo_a_mao), 4 × 26 = 104.
    Sem o reentrante como travada, o x = 36,375 (e o y = 36,375) ficaria a 20 cm dele de qualquer jeito: a regra
    também se confere no retângulo, que dá os mesmos grampos do `grampos_por_camada` (30 × 60, 2 × 4 φ12,5)."""
    d, e = 0.03625, 0.16375
    barras = ((d, d), (0.30, d), (0.56375, d), (0.56375, e), (0.36375, e), (e, e), (e, 0.36375), (e, 0.56375),
              (d, 0.56375), (d, 0.30))
    caixas = ((0.0, 0.0, 0.60, 0.20), (0.0, 0.0, 0.20, 0.60))
    la = ar.LanceArmacao("L1", 0.0, 3.00, 0.60, 0.60, 10, 12.5, 5.0, 0.15, forma="L", caixas=caixas,
                         barras_xy=barras)
    assert sorted(ar.grampos_por_caixa(la, 0.025)) == pytest.approx([0.15] * 4)
    arm = ar.armar_pilar([la], fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    assert [(p.tipo, p.comprimento_cm, p.quantidade, p.medidas_cm) for p in arm.posicoes] == [
        ("estribo", ar._comprimento_estribo_cm(0.55, 0.15, 5.0, "60A"), 26, (55.0, 15.0)),
        ("estribo", ar._comprimento_estribo_cm(0.15, 0.55, 5.0, "60A"), 26, (15.0, 55.0)),
        ("grampo", 32, 104, (15.0,)), ("longitudinal", 380, 10, ())]
    # o retângulo pela mesma regra: 30 × 60 com 2 × 4 φ12,5 (test_grampos_pela_18_2_4): 2 grampos de 25 cm
    from estructo.pilares.arranjos import ArranjoRetangular
    bs = ArranjoRetangular(2, 4, 12.5).barras(0.30, 0.60, cobrimento=0.025, estribo_mm=5.0)
    ret = ar.LanceArmacao("L1", 0.0, 3.00, 0.30, 0.60, 8, 12.5, 5.0, 0.15, caixas=((0.0, 0.0, 0.30, 0.60),),
                          barras_xy=tuple((b.x + 0.15, b.y + 0.30) for b in bs))
    assert ar.grampos_por_caixa(ret, 0.025) == pytest.approx([0.25, 0.25])
    # seção em L que muda entre lances e barra fora dos estribos: recusadas
    with pytest.raises(ar.ArmacaoNaoCoberta, match="seção em L que muda"):
        ar.armar_pilar([la, ar.LanceArmacao("L2", 3.0, 6.0, 0.55, 0.60, 10, 12.5, 5.0, 0.15, forma="L",
                                            caixas=((0.0, 0.0, 0.55, 0.20), (0.0, 0.0, 0.20, 0.60)),
                                            barras_xy=barras)], fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    torta = ar.LanceArmacao("L1", 0.0, 3.00, 0.60, 0.60, 10, 12.5, 5.0, 0.15, forma="L", caixas=caixas,
                            barras_xy=barras[:-1] + ((0.10, 0.30),))
    with pytest.raises(ValueError, match="fora dos estribos"):
        ar.armar_pilar([torta], fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)


def test_comprimento_do_grampo_a_mao():
    """Grampo φ5 CA-60 com ganchos de 135° nas duas pontas (mesma regra do estribo acima): reta no eixo = medida
    externa − φ; cada gancho r·tg 67,5° + 50 = 74,14 mm; convenção externas + 2 × 0,5·tg 67,5° = 2,41 cm.
    25 cm: 24,5 + 14,83 + 2,41 = 41,74 → 42. 9 cm: 8,5 + 14,83 + 2,41 = 25,74 → 26."""
    assert ar._comprimento_grampo_cm(0.25, 5.0, "60A") == 42
    assert ar._comprimento_grampo_cm(0.09, 5.0, "60A") == 26


def _um_lance(b, h, n, phi, arranjo, s=0.15):
    return [ar.LanceArmacao("L1", 0.0, 3.00, b, h, n, phi, 5.0, s, arranjo=arranjo)]


def test_grampos_pela_18_2_4():
    """U.13e1, grampos (18.2.4; regra e leitura em `transversal.barras_sem_protecao`, D-238). Estribo φ5: 20φt = 10 cm
    do eixo da barra de canto, ao longo da face. c = 2,5 cm; eixos a c + φt + φ/2 das faces. Um lance de 3,00 m com
    80 cm de prolongamento: ⌈380/15⌉ = 26 estribos; os grampos vão em cada camada de estribo.
    - 30 × 60, 2 × 4 φ12,5: eixos a 2,5 + 0,5 + 0,625 = 3,625 cm; nas faces x = ±b/2 as 4 barras estão em
      y = ±(30 − 3,625) e ±(30 − 3,625)/3: as do meio a 52,75/3 = 17,58 cm do canto > 10 → sem proteção, 2 por face,
      2 ordenadas → 2 grampos por camada, na horizontal, medida externa b − 2c = 25 cm: 2·26 = 52;
    - 30 × 14, 3 × 2 φ10: eixos a 3,5 cm; a do meio a (30 − 7)/2 = 11,5 cm do canto > 10 → 1 grampo em pé, medida
      h − 2c = 9 cm: 26;
    - 25 × 14, 3 × 2 φ10: a do meio a (25 − 7)/2 = 9 cm ≤ 10 → protegida, sem grampo;
    - sem o arranjo e com mais de 4 barras: sem grampo e com pendência (não verificado).
    O comprimento de corte vem do ferro inteligente da Fase P (`tipos_ferro.grampo`, ganchos de 135°), como o do
    estribo."""
    from estructo.desenho import barra as br
    from estructo.desenho import tipos_ferro as tf

    def c_grampo(larg):
        return math.ceil(br.comprimento(tf.grampo(larg, 5.0, "60A", 135)) * 100.0 - 1e-6)

    arm = ar.armar_pilar(_um_lance(0.30, 0.60, 8, 12.5, (2, 4)), fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    g = [p for p in arm.posicoes if p.tipo == "grampo"]
    assert [(p.quantidade, p.medidas_cm, p.comprimento_cm, p.espacamento_cm) for p in g] == [
        (52, (25.0,), c_grampo(0.25), 15.0)]
    assert arm.da_posicao(1).quantidade == 26 and g[0].numero == 2
    arm = ar.armar_pilar(_um_lance(0.30, 0.14, 6, 10.0, (3, 2)), fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    g = [p for p in arm.posicoes if p.tipo == "grampo"]
    assert [(p.quantidade, p.medidas_cm, p.comprimento_cm) for p in g] == [(26, (9.0,), c_grampo(0.09))]
    arm = ar.armar_pilar(_um_lance(0.25, 0.14, 6, 10.0, (3, 2)), fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    assert not [p for p in arm.posicoes if p.tipo == "grampo"] and not arm.pendencias
    arm = ar.armar_pilar(_um_lance(0.30, 0.60, 8, 12.5, None), fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    assert not [p for p in arm.posicoes if p.tipo == "grampo"]
    assert any("18.2.4" in t for t in arm.pendencias)
    with pytest.raises(ValueError, match="arranjo"):
        ar.armar_pilar(_um_lance(0.30, 0.60, 6, 12.5, (2, 4)), fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)


def test_reducao_de_secao_com_esperas():
    """U.13e2a, seção que diminui no lance de cima, sem engarrafamento (D-312, CONSERVADOR): as barras de baixo param
    no topo do lance a menos do cobrimento (arredondado para baixo); as de cima descem como esperas o traspasse abaixo
    do fim delas, acrescido da distância entre os eixos das barras emendadas no pior caso (alinhamento por um canto)
    quando ela passa de 4φ (por analogia com a 9.5.2.2); o adensamento da 9.5.2.4 vai para o topo do lance de baixo.
    L1 0–3,00 m 30 × 60 e L2 3,00–6,00 m 25 × 50, 4 φ10, estribo φ5 c/12, c = 2,5 cm, C25, 80 cm de prolongamento.
    - traspasse de compressão φ10: 40 cm (U.13a); distância: √(5² + 10²) = 11,18 cm > 4φ = 4 cm → 40 + 11,18 =
      51,18 → 55 cm;
    - L1: 300 − 2,5 = 297,5 → 297 (para baixo, 7.4.7): a barra para a 3 cm do nível; as esperas descem o traspasse
      inteiro abaixo dela: 55 + 3 = 58 cm; L2: 58 + 300 + 80 = 438;
    - estribos L1 (25 × 55): emenda no topo, 4 ramos (U.13a), s = mín(12; 55/3/2 = 9,17) → ⌈55/9,17⌉ + 2 = 8, mais
      ⌈(300 − 58)/12 = 20,2⌉ = 21 → 29; L2 (20 × 45): ⌈380/12 = 31,7⌉ = 32, sem emenda no pé.
    (O aumento de seção, antes recusado aqui, entrou no U.13e3a: teste próprio acima.)
    (A primeira versão deste teste usava máx(Δb; Δh) = 10 cm, sem o cobrimento na descida e com 298 arredondado para
    cima; a revisão mostrou que isso ficava contra a segurança, e depois que a descida tem que contar o fim real da
    barra de baixo (2,970 m, não 2,975): a regra mudou, não a conta.)"""
    ls = [ar.LanceArmacao("L1", 0.0, 3.00, 0.30, 0.60, 4, 10.0, 5.0, 0.12),
          ar.LanceArmacao("L2", 3.00, 6.00, 0.25, 0.50, 4, 10.0, 5.0, 0.12)]
    arm = ar.armar_pilar(ls, fck=25.0, cobrimento=0.025, prolongamento_topo=0.80)
    pos = [(p.tipo, p.comprimento_cm, p.quantidade, p.lances, p.medidas_cm) for p in arm.posicoes]
    assert pos == [("estribo", ar._comprimento_estribo_cm(0.25, 0.55, 5.0, "60A"), 29, ["L1"], (25.0, 55.0)),
                   ("estribo", ar._comprimento_estribo_cm(0.20, 0.45, 5.0, "60A"), 32, ["L2"], (20.0, 45.0)),
                   ("longitudinal", 297, 4, ["L1"], ()), ("longitudinal", 438, 4, ["L2"], ())]
    (e,) = arm.emendas
    assert (e.nivel, e.comprimento_cm, e.estribos, e.no_lance_de_baixo) == ("L2", 55, 8, True)
    assert e.descida_cm == 58
