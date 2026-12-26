"""Estribos de 2, 4 e 6 ramos (pedido do Eng. Rodrigo, 18/11/2026; D-406): número de ramos automático pela distância
máxima entre ramos (NBR 6118:2023, 18.3.3.2) e detalhe no formato do V131 da 028 do escritório («(4R)», «2x4 N5»).

Caso: viga 80/40 biapoiada, vão de face a face 4,8 m (pilares de 20 cm, eixos a 5,0 m), fck 25 MPa, c = 2,5 cm,
φt = 5 mm, φℓ estimada 12,5 mm.

Oráculo (cálculo à mão):
- d = 40 − (2,5 + 0,5 + 0,625) = 36,375 cm; αv2 = 1 − 25/250 = 0,9; fcd = 2,5/1,4 = 1,7857 kN/cm²;
  VRd2 = 0,27·0,9·1,7857·80·36,375 = 1262,7 kN (17.4.2.2); 0,20·VRd2 = 252,5 kN.
- st,max (18.3.3.2): VSd ≤ 0,20·VRd2 → mín(d; 80) = 36,375 cm; senão mín(0,6d; 35) = 21,825 cm.
- distância entre ramos st = (bw − 2c − φt)/(n − 1) = 74,5/(n − 1): 2 ramos 74,5; 4 ramos 24,83; 6 ramos 14,9.
- q = 40 kN/m: VSd ≈ 40·2,4 = 96 kN ≤ 252,5 → 4 ramos (24,83 ≤ 36,4; 74,5 não).
- q = 120 kN/m: VSd ≈ 120·2,4 = 288 kN > 252,5 → 6 ramos (14,9 ≤ 21,8; 24,83 não).
- Largura de cada estribo (ramos//2 estribos entrelaçados): ⌈74,5·(n/2)/(n − 1) + 0,5⌉: 4 ramos ⌈50,17⌉ = 51 (o mesmo
  51 do V131 80/40 da 028).
- 6 ramos (revisão de 18/11/2026, exemplo do escritório «69 N5 C=302 / 2x69 N6 C=162»): 1 externo com a largura
  toda, bw − 2c = 75, e 2 internos iguais (ramos 2–4 e 3–5), cada um com 2 casas entre ramos:
  ⌊74,5·2/5 + 0,5⌋ = ⌊30,3⌋ = 30 (para baixo, decisão do Eng. Rodrigo em 18/11/2026: o exemplo dá
  ⌊115,2·2/5 + 0,8⌋ = ⌊46,9⌋ = 46); por posição 1 externo + 2 internos.
"""
import pytest

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

PASSO = 1.0 / 64.0


def _caso(q: float, **k):
    apoios = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 4.9, 5.1))
    ent = VigaEntrada("V1", "V1", 0.80, 0.40, 5.0, apoios, (VaoViga(1, 0.1, 4.9, apoios[0], apoios[1]),))
    xs = [i * PASSO for i in range(int(round(5.0 / PASSO)) + 1)]
    diag = DiagramaViga("ELU1", ELU, tuple(xs), tuple(q * x * (5.0 - x) / 2 for x in xs),
                        tuple(q * (2.5 - x) for x in xs))
    par = dm.ParametrosViga(fck=25.0, cobrimento=0.025, phi_estribo=5.0, phi_long=12.5, **k)
    res = dm.dimensionar_viga(ent, EsforcoViga("V1", DIGITADO, (diag,)), par)
    return res, am.armar_viga(res)


def test_ramos_automaticos_pela_distancia_maxima_entre_ramos():
    res, arm = _caso(40.0)
    est = res.cortante[0].estribos
    assert est.st_max == pytest.approx(36.375) and est.ramos == 4 and est.st == pytest.approx(74.5 / 3)
    res, arm = _caso(120.0)
    est = res.cortante[0].estribos
    assert est.st_max == pytest.approx(21.825) and est.ramos == 6 and est.st == pytest.approx(74.5 / 5)


def test_ramos_fixos_continuam_valendo():
    res, _arm = _caso(40.0, ramos=2)
    assert res.cortante[0].estribos.ramos == 2


def test_estribos_entrelacados_e_tabela():
    _res, arm = _caso(40.0)
    (e,) = arm.estribos
    assert (e.ramos, e.por_posicao, e.b) == (4, 2, 51) and e.qtd == 2 * e.posicoes
    assert any(p.marca == arm.marca(e) and p.quantidade == e.qtd for p in arm.posicoes())
    _res, arm = _caso(120.0)
    ext, inn = arm.estribos
    assert (ext.papel, ext.ramos, ext.por_posicao, ext.b) == ("externo", 6, 1, 75) and ext.qtd == ext.posicoes
    assert (inn.papel, inn.ramos, inn.por_posicao, inn.b) == ("interno", 6, 2, 30) and inn.qtd == 2 * ext.posicoes
    assert arm.marca(ext) != arm.marca(inn)


def test_detalhe_com_4R_e_chamada_2x():
    from estructo.aplicacoes import viga_desenho as vd
    res, arm = _caso(40.0)
    doc = vd.documento(res, arm, "V1")
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    (e,) = arm.estribos
    assert "(4R)" in textos and f"2x{e.posicoes}" in textos and str(e.posicoes) in textos
