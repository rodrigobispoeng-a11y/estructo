"""VI.11b (D-2233, 14/12/2026): As NECESSÁRIO contínuo do lance do pilar, o par do «As nec.» da ASFOCS do TQS.

Oráculos à mão (C30, γc = 1,4, CA-50, γs = 1,15, Es = 210 GPa; seção 30 × 30 cm, Ac = 0,09 m²; 4 ø20 nos cantos a
±10 cm, As do arranjo = 4·π·2,0²/4 = 12,566 cm²):
- fcd = 30/1,4 = 21,4286 MPa; 0,85·fcd = 18,2143 MPa (17.2.2 e, 8.2.10.1, ηc = 1); fyd = 500/1,15 = 434,78 MPa.
- Compressão centrada: deformação uniforme εc2 = 2 ‰ (8.2.10.1; 17.2.2 g); σs = 210 000 · 0,002 = 420 MPa < fyd. Com
  a área das barras descontada do concreto: NRd = 18 214,29·(0,09 − As) + 420 000·As (kN, m²).
  (a) Nd = 2 000 kN: As,calc = (2 000 − 1 639,29)/(420 000 − 18 214,29) = 360,714/401 785,71 = 8,978 cm²;
      As,mín = máx(0,15·2 000/434 782,6 = 6,900; 0,4 %·900 = 3,600) = 6,900 cm² → As,nec = 8,978 cm².
  (b) Nd = 1 500 kN: o concreto sozinho dá 1 639 kN ≥ 1 500 → o mínimo governa:
      As,mín = máx(0,15·1 500/434 782,6 = 5,175; 3,600) = 5,175 cm² → As,nec = 5,175 cm².
  (c) Nd = 500 kN com Md = 10 kN·m: As,mín = máx(1,725; 3,600) = 3,600 cm² (o «As nec.» 3,6 do P11 30 × 30 da
      ASFOCS da obra-padrão) → As,nec = 3,600 cm².
- Comparação (item 13, ±(0,03·t + 0,05) cm²): TQS 3,60 × Estructo As,nec 3,60 → dentro, mesmo com o arranjo 4 ø12,5
  = 4,91 cm² (antes: fora, D-1885).
"""
from __future__ import annotations

import dataclasses
from types import SimpleNamespace

import pytest

from estructo.concreto.secao.geometria import Barra, SecaoConcreto
from estructo.concreto.secao.materiais import Concreto
from estructo.pilares.as_necessario import _passa, as_necessario, secao_escalada
from estructo.pilares.verificacao import Verificacao

A_ARR = 4 * 3.141592653589793 * 0.020 ** 2 / 4


def _escolha(nd: float, mx: float = 0.0, com_detalhamento: bool = True):
    sec = SecaoConcreto.retangular(Concreto(30.0), 0.30, 0.30,
                                   barras=[Barra(x, y, 20.0) for x in (-0.10, 0.10) for y in (-0.10, 0.10)])
    secoes = [SimpleNamespace(n=nd, mx=mx, my=0.0, estacao="topo", combinacao="ELU1")]
    as_min = max(0.15 * nd / (500e3 / 1.15), 0.004 * 0.09)
    det = (Verificacao("17.3.5.3.1", True, A_ARR, as_min, ""),) if com_detalhamento else ()
    return SimpleNamespace(secao=sec, resultado=SimpleNamespace(verificadas=[SimpleNamespace(secao=s) for s in secoes]),
                           detalhamento=det)


@pytest.mark.parametrize("det", [True, False])
def test_compressao_centrada_calculo_governa(det):
    r = as_necessario(_escolha(2000.0, com_detalhamento=det))
    assert r.as_min * 1e4 == pytest.approx(6.900, abs=0.001)
    assert r.as_nec * 1e4 == pytest.approx(8.978, abs=0.015)          # bisseção a 0,1 % de 12,57 cm²
    assert not r.governa_minimo
    assert r.as_arranjo * 1e4 == pytest.approx(12.566, abs=0.001)


def test_compressao_centrada_minimo_por_nd():
    r = as_necessario(_escolha(1500.0))
    assert r.governa_minimo and r.as_nec * 1e4 == pytest.approx(5.175, abs=0.001)


def test_minimo_de_04_porcento_como_o_tqs():
    r = as_necessario(_escolha(500.0, mx=10.0))
    assert r.governa_minimo and r.as_nec * 1e4 == pytest.approx(3.600, abs=0.001)


def test_o_necessario_passa_e_um_pouco_menos_nao():
    e = _escolha(2000.0)
    r = as_necessario(e)
    secoes = [v.secao for v in e.resultado.verificadas]
    assert _passa(secao_escalada(e.secao, r.as_nec / r.as_arranjo), secoes)
    assert not _passa(secao_escalada(e.secao, 0.99 * r.as_nec / r.as_arranjo), secoes)


def test_comparacao_usa_o_necessario_do_estructo():
    """P11 da obra-padrão: TQS As nec. 3,6 (ASFOCS) × Estructo 4 ø12,5 = 4,91 (fora) → As,nec 3,60 (dentro)."""
    from estructo.tqs import comparar_pilares as cp
    from estructo.tqs import resultados_pilares as rp
    from estructo.tqs.comparar_vigas import OK
    from tests.test_tqs_resultados_pilares import LISPIL
    li = rp.ler_lispil(LISPIL)
    li["P1"][0].as_nec_asfocs = {b: 3.6 for b, _a, _n in li["P1"][0].bitolas}
    base = cp.LanceEstructo(1, "Térreo", 30.0, 30.0, None, None, "4 ø12,5", 4, 12.5, 4.91, "", 500.0, True, "atende")
    comps, _ = cp.comparar_edificio({}, li, {}, {"P1": [base]})
    nec = next(x for x in comps[0].linhas if x.vao == 1 and x.grupo == "Aço necessário")
    assert nec.estructo == 4.91 and nec.situacao != OK
    assert nec.grandeza.endswith("As dimensionada (Estructo)")
    comps, _ = cp.comparar_edificio({}, li, {}, {"P1": [dataclasses.replace(base, as_nec_cm2=3.60)]})
    nec = next(x for x in comps[0].linhas if x.vao == 1 and x.grupo == "Aço necessário")
    assert nec.tqs == 3.6 and nec.estructo == 3.60 and nec.situacao == OK
    assert nec.grandeza == "As nec. (TQS ASFOCS) × As nec. (Estructo, máx(As,mín; As,calc))"
