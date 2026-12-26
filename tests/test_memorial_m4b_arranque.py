"""U.15j (28/11/2026): o arranque da sapata com o Ø das barras do pilar processado (antes NÃO VERIFICADO: o motor do
SapataCalc não recebia o Ø). O Ø é o maior do lance mais baixo de cada pilar que nasce na sapata.

Oráculo à mão (caso de `test_fatia_sapata`: S1 h = 0,60 m, c = 3,0 cm, malha inferior Ø12,5 nas duas direções, C30,
CA-50):
- 9.3.2.1 e 9.4.2.4: fctd = 0,7·0,3·30^(2/3)/1,4 = 1,448 MPa; fbd = 2,25·1·1·fctd = 3,259 MPa (barra vertical, boa);
  ℓb = φ/4·fyd/fbd, fyd = 500/1,15 = 434,8 MPa; Ø16: 53,37 cm; Ø12,5: 41,70 cm;
- 9.4.2.5 (α = 1 na compressão, As,calc/As,ef = 1): ℓb,nec = máx(ℓb; 0,3·ℓb; 10φ; 10 cm) = ℓb;
- 22.6.4.1.2: trecho reto = h − c − Øx − Øy − 3,5·Øp: Ø16: 60 − 3 − 2,5 − 5,6 = 48,9 cm < 53,37 → NÃO ATENDE;
  Ø12,5: 60 − 3 − 2,5 − 4,375 = 50,125 cm ≥ 41,70 → ATENDE.
"""
from __future__ import annotations

import math
from types import SimpleNamespace as NS

import pytest
from test_fatia_sapata import _caso

from estructo import memoria as me
from estructo.fundacoes.sapatas import memoria_sapata as ms
from estructo.fundacoes.sapatas import processamento as ps

pytestmark = pytest.mark.usefixtures("lajes_materiais_classe_antes_d2430",
                                      "fundacoes_materiais_classe_antes_d2430")   # D-2430: C30/CA-50 da classe

FBD = 2.25 * 0.7 * 0.3 * 30 ** (2 / 3) / 1.4


def _lance(cota, phi, canto=None):
    return NS(cota_base=cota, resultado=NS(escolha=NS(arranjo=NS(bitola_mm=phi, bitola_canto_mm=canto))))


def _pilares(ed, phi):
    ids = [p for s in ed.pavimentos[0].sapatas for p in s.pilares]
    # o lance de cima tem Ø10: vale o mais baixo
    return NS(pilares={pid: NS(lances=[_lance(3.0, 10.0), _lance(0.0, phi)]) for pid in ids})


def _arranque(phi):
    proj, ed = _caso()
    proc = ps.processar(proj, ed, pilares=_pilares(ed, phi))
    sp = proc.ordenadas()[0]
    m = ms.memoria_da_sapata(ed, sp)
    sec = next(s for s in m.secoes if s.titulo == "Arranque dos pilares")
    return m, [b for b in sec.blocos if isinstance(b, me.Verificacao)]


def test_bitola_do_arranque():
    assert ps.bitola_do_arranque(None, ["a"]) is None
    pil = NS(pilares={"a": NS(lances=[_lance(3.0, 20.0), _lance(0.0, 12.5, canto=16.0)]),
                      "b": NS(lances=[_lance(0.0, 10.0)])})
    assert ps.bitola_do_arranque(pil, ["a", "b"]) == 16.0
    assert ps.bitola_do_arranque(pil, ["a", "c"]) is None             # pilar sem processamento
    # IP.1: lance recusado (a exceção no lugar do resultado, sem `escolha`) conta como não dimensionado
    from estructo.pilares.dimensoes import DimensaoInsuficiente
    recusado = NS(pilares={"d": NS(lances=[NS(cota_base=0.0, resultado=DimensaoInsuficiente("área < 360 cm²"))])})
    assert ps.bitola_do_arranque(recusado, ["d"]) is None


def test_bitola_do_arranque_com_o_lance_de_baixo_recusado():
    """07/12/2026 (OBRA-13): o lance recusado guarda a exceção no resultado; o arranque fica NÃO VERIFICADO (None),
    como sem processamento, em vez de parar as sapatas da obra."""
    from estructo.pilares.dimensoes import DimensaoInsuficiente
    pil = NS(pilares={"a": NS(lances=[_lance(3.0, 20.0), NS(cota_base=0.0, resultado=DimensaoInsuficiente("b < 14"))])})
    assert ps.bitola_do_arranque(pil, ["a"]) is None


def test_bitola_do_arranque_de_pilar_circular():
    """OBRA-9 (11/12/2026): o pilar circular (ArranjoCircular, sem barras de canto) sobre sapata parava as sapatas
    da obra inteira («'ArranjoCircular' object has no attribute 'bitola_canto_mm'»). O Ø é o das barras do círculo."""
    from estructo.pilares.arranjo_poligonal import ArranjoCircular
    circ = NS(cota_base=0.0, resultado=NS(escolha=NS(arranjo=ArranjoCircular(bitola_mm=12.5, n=8, diametro=0.40))))
    pil = NS(pilares={"a": NS(lances=[circ]), "b": NS(lances=[_lance(0.0, 10.0)])})
    assert ps.bitola_do_arranque(pil, ["a"]) == 12.5
    assert ps.bitola_do_arranque(pil, ["a", "b"]) == 12.5


def test_arranque_phi16_nao_atende_contra_a_conta_a_mao():
    lb = 1.6 / 4 * 500 / 1.15 / FBD
    assert lb == pytest.approx(53.37, abs=0.01)
    m, vs = _arranque(16.0)
    assert vs and all(v.situacao == me.NAO_ATENDE for v in vs)
    assert f"ℓb,nec = {lb:.1f}".replace(".", ",") in vs[0].calculo and "48,9 cm" in vs[0].calculo
    assert not any("rranque" in p for p in m.pendencias)
    k = 1 + [s.titulo for s in m.secoes].index("Arranque dos pilares")
    assert k in {i for i, _t, _v in m.falhas()}


def test_arranque_phi125_atende():
    lb = 1.25 / 4 * 500 / 1.15 / FBD
    disp = 60 - 3 - 2 * 1.25 - 3.5 * 1.25
    assert lb == pytest.approx(41.70, abs=0.01) and disp == pytest.approx(50.125) and lb < disp
    _m, vs = _arranque(12.5)
    assert vs and all(v.situacao == me.ATENDE for v in vs)
    assert f"ℓb,nec = {lb:.1f}".replace(".", ",") in vs[0].calculo
    assert math.isclose(disp, 50.125) and "50,1 cm" in vs[0].calculo
