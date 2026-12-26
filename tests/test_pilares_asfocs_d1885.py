"""VI.10e (D-1885, 12/12/2026): o aço necessário dos pilares do TQS é o «As nec.» da `PILAR\\NNNN\\ASFOCS.LST` (por
lance e bitola), não o AS da LISPIL, que é o aço EFETIVO do arranjo. A LISPIL da raiz da PILAR é só a do último
processamento: os pilares que faltam vêm das subpastas numeradas de cada pilar.

Oráculos à mão:
- ASFOCS sintética no formato da V22 (cabeçalho genérico, sem o licenciado): P1 L.1 com ø10 em dois arranjos (As efet.
  7,9 e 8,6; As nec. 6,9 e 7,1 → fica 6,9, o menor dos arranjos) e ø12,5 com As nec. 6,8 e uma observação à direita;
  L.2 só ø10 (2,1). D-2402: o ø10 de 7,9 cm² vinha em duas linhas iguais (mesmo arranjo, 7,9 e 7,9) até 20/12; o
  TQS V25 repete a linha do MESMO arranjo com o As,mín na 1ª e o necessário na 2ª (teste abaixo), e o arranjo
  diferente da mesma bitola, que a D-1885 previa, fica com As efetivo diferente;
- a LISPIL do Mod-Padrão (tests/test_tqs_resultados_pilares.py) escolhe ø12,5 no P1 L.1 → As nec. 6,8 cm²;
  limite do item 13 = 0,03·6,8 + 0,05 = 0,254 cm²: Estructo 7,00 (|Δ| 0,20) → dentro; 7,36 (|Δ| 0,56) → fora;
- Nd da LISPIL em tf vira kN pelo fator (1 tf = 9,80665 kN); Md em tf·cm ÷ 100.
"""
from __future__ import annotations

import dataclasses

import pytest

from estructo.tqs import comparar_pilares as cp
from estructo.tqs import resultados_pilares as rp
from estructo.tqs.comparar_vigas import OK

ASFOCS = """\
ESCRITORIO                                 ASFOCS - Relat. de Dimensionamento de pilares     (V22.13.2   )     Pg   1
     T   Q   S        Projeto: 0001 -                                                                  01/01/26
-----------------------------------------------------------------------------------------------------------------------------------
Projeto    1
-------.-----.-----.----------------.-------.--------.--------.--------------------------------------------------------------------
Pilar: P1
        Num   Lance  Dim (cm)        Bit(mm)  As Efet As nec.   Observação
-------.-----.-----.----------------.-------.--------.--------.--------------------------------------------------------------------
           1     1    20.0 x  50.0
                                       10.0       7.9      6.9
                                       10.0       8.6      7.1
                                       12.5       7.4      6.8
                                                                * Bit 25.0 > 1/8 *  20.0 ( =   2.5) cm  (NBR 6118/2014 18.4.2.1)
                                       25.0      19.6      6.8    * Bit 25.0 > 1/8 *  20.0 ( =   2.5) cm
                 2    20.0 x  50.0
                                       10.0       4.7      2.1
"""


def test_ler_asfocs():
    a = rp.ler_asfocs(ASFOCS)
    assert a == {"P1": {1: {10.0: 6.9, 12.5: 6.8, 25.0: 6.8}, 2: {10.0: 2.1}}}


ASFOCS_V25_PILAR_NA_LAJE = """\
Pilar: P16
        Num   Lance  Dim (cm)        Bit(mm)  As Efet As nec.   Observação
          16     9    20.0 x  20.0
                                       12.5       4.9      1.6
                                       12.5       4.9      4.7
                                       16.0       8.0      1.6
                                       16.0       8.0      4.9
"""


def test_ler_asfocs_mesmo_arranjo_em_duas_linhas_fica_o_maior():
    """D-2402 (EST-OP-TRANS-5, TQS V25, P16 20 × 20 que nasce na laje; linhas no formato copiado da ASFOCS): a 1ª linha
    de cada bitola tem o As,mín (0,4 % · 20 · 20 = 1,6 cm²) e a 2ª, do mesmo arranjo (mesmo As efetivo), o necessário.
    Oráculo: a LISPIL do mesmo pilar dá ASnec 4,74 cm² com ø12,5 (→ 4,7 na ASFOCS, 1 casa) e 4,88 com ø16 (→ 4,9)."""
    assert rp.ler_asfocs(ASFOCS_V25_PILAR_NA_LAJE) == {"P16": {9: {12.5: 4.7, 16.0: 4.9}}}


ASFOCS_V26_SECAO_QUALQUER = """\
Pilar: P13
        Num   Lance  Dim (cm)        Bit(mm)  As Efet As nec.   Observação
          13     1   200.0 x 240.0                              Seção: 013
                                       10.0      62.8     48.3
                                       12.5      98.2     48.5
                 2   200.0 x 240.0                              Seção: 013
                                       10.0      62.8     48.3
"""


def test_ler_asfocs_de_secao_qualquer():
    """D-3514 (núcleo em U, TQS V26.8; linhas no formato da ASFOCS): o lance de seção L, U ou T traz «Seção: nome» depois das dimensões.
    Oráculo: a área do U é 12.000 cm² (SELEC), e o As,mín de 0,4 % dá 48,0 cm², logo abaixo dos 48,3 impressos."""
    assert rp.ler_asfocs(ASFOCS_V26_SECAO_QUALQUER) == {"P13": {1: {10.0: 48.3, 12.5: 48.5}, 2: {10.0: 48.3}}}


def _pasta(tmp_path, lispil_na_raiz: bool):
    from tests.test_tqs_resultados_pilares import LISPIL, SELEC
    pil = tmp_path / "PILAR"
    (pil / "0001").mkdir(parents=True)
    (pil / "SELEC.LST").write_text(SELEC, encoding=rp.ENCODING)
    (pil / "0001" / "LISPIL.LST").write_text(LISPIL, encoding=rp.ENCODING)
    (pil / "0001" / "ASFOCS.LST").write_text(ASFOCS, encoding=rp.ENCODING)
    if lispil_na_raiz:     # a raiz com o último pilar processado só (um P9 que não existe na subpasta)
        (pil / "LISPIL.LST").write_text(LISPIL.replace("PILAR:P1", "PILAR:P9", 1), encoding=rp.ENCODING)
    return tmp_path


@pytest.mark.parametrize("na_raiz", [False, True])
def test_lispil_das_subpastas_e_asfocs(tmp_path, na_raiz):
    _selec, lispil, _carpil, avisos = cp.ler_pilares(_pasta(tmp_path, na_raiz))
    assert "P1" in lispil and lispil["P1"][0].as_nec_asfocs == {10.0: 6.9, 12.5: 6.8, 25.0: 6.8}
    assert not any("LISPIL" in a for a in avisos)
    if na_raiz:
        assert "P9" in lispil


def test_aco_necessario_pela_asfocs(tmp_path):
    selec, lispil, carpil, _ = cp.ler_pilares(_pasta(tmp_path, False))
    li = lispil["P1"][0]
    assert li.bitolas[0][0] == 12.5
    base = cp.LanceEstructo(1, "Térreo", 50.0, 20.0, None, None, "6 ø12,5", 6, 12.5, 7.0, "ø6,3 c/14", 800.0, True,
                            "atende", nd_gov=500.0, mxd_gov=-30.0, myd_gov=12.0, le_m=(2.8, 2.8), lam=(19.4, 48.5))
    for as_e, sit in ((7.00, OK), (7.36, "fora")):
        comps, _ = cp.comparar_edificio(selec, lispil, carpil, {"P1": [dataclasses.replace(base, as_cm2=as_e)]})
        lin = [x for x in comps[0].linhas if x.vao == 1]
        nec = next(x for x in lin if x.grupo == "Aço necessário")
        assert nec.grandeza.startswith("As nec. (TQS ASFOCS)")
        assert nec.tqs == 6.8 and nec.estructo == as_e and nec.situacao == sit
        # o AS efetivo da LISPIL fica informativo
        assert next(x for x in lin if x.grandeza.startswith("AS das Nb")).tqs == li.bitolas[0][1]
    g = {x.grandeza: x for x in lin if x.grupo == "Esforços de cálculo"}
    assert g["Nd da seção que dimensiona"].estructo == 500.0
    if li.nd_tf is not None:
        assert g["Nd da seção que dimensiona"].tqs == pytest.approx(li.nd_tf * cp.KN_POR_TF)
    assert g["Md, eixo de maior momento"].estructo == 30.0 and g["Md, eixo de menor momento"].estructo == 12.0
    assert g["λ (maior)"].estructo == 48.5
    assert g["ℓe x / ℓe y (Estructo)"].texto_estructo == "2,80 / 2,80"


def test_sem_asfocs_fica_o_asnec_da_lispil_e_sem_ele_o_as_das_nb():
    """A ASFOCS não repete o lance igual ao de baixo: vale o ASnec da LISPIL (P1 L.1 do Mod-Padrão: 5,1 cm²); no
    pilar-parede a LISPIL não imprime o ASnec e fica o AS das Nb (7,36), com o nome dizendo qual é."""
    from tests.test_tqs_resultados_pilares import LISPIL
    est = cp.LanceEstructo(1, "Térreo", 50.0, 20.0, None, None, "6 ø12,5", 6, 12.5, 7.36, "", 800.0, True, "atende")
    li = rp.ler_lispil(LISPIL)
    comps, _ = cp.comparar_edificio({}, li, {}, {"P1": [est]})
    nec = next(x for x in comps[0].linhas if x.vao == 1 and x.grupo == "Aço necessário")
    assert nec.grandeza.startswith("As nec. (TQS LISPIL ASnec)") and nec.tqs == 5.1
    li["P1"][0].bitolas = [(b, a, None) for b, a, _n in li["P1"][0].bitolas]
    comps, _ = cp.comparar_edificio({}, li, {}, {"P1": [est]})
    nec = next(x for x in comps[0].linhas if x.vao == 1 and x.grupo == "Aço necessário")
    assert nec.grandeza.startswith("As dimensionada (TQS LISPIL, Nb)") and nec.tqs == 7.36
