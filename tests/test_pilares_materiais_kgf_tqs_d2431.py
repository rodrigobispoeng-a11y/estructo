"""D-2431 (VI.11c2w): pilares com fck do lance e fyk das barras e dos estribos de classe lidos em kgf/cm² como o TQS
(C30 = 300 kgf/cm² = 29,42 MPa; CA-50 = 5000 kgf/cm² = 490,3 MPa), como vigas (D-2429), lajes e fundações (D-2430).

Oráculo (conta à mão, NBR 6118:2023, 17.3.5.3.1): pilar 40 × 40, Nd = 2000 kN centrado, curto.
- As,mín = máx(0,15·Nd/fyd; 0,4 %·Ac); 0,4 % × 1600 = 6,40 cm²;
- com a conversão: fyd = 490,3325 / 1,15 = 426,376 MPa = 42,6376 kN/cm² → 0,15 × 2000 / 42,6376 = 7,036 cm²;
- com os valores da classe: fyd = 43,4783 kN/cm² → 6,900 cm² (2,0 % abaixo: o P7, o P8 e o P9 do lance 1 da
  obra-padrão ficavam 1,9–2,2 % abaixo do «As nec.» da ASFOCS do TQS).
Estribos: fywd = 426,376 MPa (< 435 da 17.4.2.2), em vez de 434,78.
"""
from __future__ import annotations

import pytest

from estructo import criterios as cr
from estructo.pilares.as_necessario import as_necessario
from estructo.pilares.calculadora import DadosPilar, calcular
from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios


def _pilar(kgf: bool):
    o = OpcoesPilar(materiais_kgf_tqs=kgf)
    d = DadosPilar(b=0.40, h=0.40, comprimento=2.8, le_x=2.8, le_y=2.8, fck=o.fck_calculo(30.0), n=2000.0, opcoes=o)
    return calcular(d)


def test_as_minimo_com_o_aco_em_kgf():
    r = _pilar(True)
    assert all(b.aco.fyk == pytest.approx(490.3325) for b in r.escolha.secao.barras)
    assert r.escolha.secao.concreto.fck == pytest.approx(29.41995)
    assert as_necessario(r.escolha).as_nec * 1e4 == pytest.approx(7.036, abs=0.001)


def test_as_minimo_com_os_valores_da_classe():
    r = _pilar(False)
    assert {b.aco.fyk for b in r.escolha.secao.barras} == {500.0}
    assert as_necessario(r.escolha).as_nec * 1e4 == pytest.approx(6.900, abs=0.001)


def test_estribo_com_o_fywk_em_kgf():
    assert OpcoesPilar(materiais_kgf_tqs=True).kw_cortante()["fywk"] == pytest.approx(490.3325)
    assert "fywk" not in OpcoesPilar().kw_cortante()
    assert "aco" not in OpcoesPilar().kw_arranjo()          # sem o critério, os argumentos ficam como antes


def test_criterio_ligado_por_padrao():
    d = cr.POR_CHAVE["pilares_materiais_kgf_tqs"]
    assert d.tipo == "sim/não" and d.padrao is True
    assert opcoes_dos_criterios().materiais_kgf_tqs is True


def test_arranque_leva_o_fyk_da_categoria():
    """O η1 da ancoragem no bloco (tabela por categoria) recebe 500 MPa, não o 490,33 do cálculo."""
    from estructo.normas.materiais_6118 import fyk_da_categoria
    assert fyk_da_categoria(500.0 * 0.980665) == 500.0
    assert fyk_da_categoria(500.0) == 500.0
    assert fyk_da_categoria(437.0) == 437.0


def test_relatorio_mostra_o_fck_da_classe():
    """O SELEC do TQS lista «fck (MPa) 30.0»: o relatório mostra a classe, não 29,42."""
    from estructo.normas.materiais_6118 import fck_da_classe, fck_kgf_tqs
    assert fck_da_classe(fck_kgf_tqs(30.0)) == 30.0
    assert fck_da_classe(30.0) == 30.0 and fck_da_classe(27.5) == 27.5
