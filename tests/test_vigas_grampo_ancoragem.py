"""Grampos horizontais de ancoragem no apoio extremo (pedido do Eng. Rodrigo, 18/11/2026; D-409; critério K4 do TQS).

Caso: viga 20/50 biapoiada em pilares de 12 cm (eixos a 5,0 m), q = 24 kN/m, fck 25, c = 2,5 cm, φt = 5 mm, positivos
φ12,5.

Oráculo (à mão):
- o gancho não cabe: trecho reto no apoio t − c = 12 − 2,5 = 9,5 cm < r + 5,5φ = 2,5·1,25 + 5,5·1,25 = 10 cm
  (18.3.2.4.1, pino 5φ da Tabela 9.1) → grampo;
- grampo φ10 CA-50, boa aderência: fctd = 0,7·0,3·25^(2/3)/1,4 = 1,2825 MPa; fbd = 2,25·1,2825 = 2,886 MPa;
  ℓb = (10/4)·434,78/2,886 = 376,6 mm = 37,66 cm (≥ 25φ = 25 cm) (9.3.2.1, 9.4.2.4);
- perna = ⌈9,5 + 37,66⌉ = 48 cm; largura = ⌊20 − 5 − 1⌋ = 14 cm; C = 2·48 + 14 = 110 cm;
- quantidade: n = ⌈As,rst/(2·0,785)⌉ com As,rst = (aℓ/d)·Vd/fyd do apoio (18.3.2.4.1).
"""
import math

from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, EsforcoViga
from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga


def _caso(**k):
    res = dm.dimensionar_viga(_viga([0.0, 5.0], t=0.12), EsforcoViga("V1", DIGITADO, (_biapoiada(24.0, 5.0),)), _par())
    return res, am.armar_viga(res, am.ParametrosArmacao(**k))


def test_grampos_quando_o_gancho_nao_cabe():
    _res, arm = _caso()
    g0, g1 = sorted(arm.grampos_ancoragem, key=lambda g: g.s0)
    assert (g0.apoio, g1.apoio, g0.sentido, g1.sentido) == ("P1", "P2", 1, -1)
    assert all((g.phi, g.perna, g.largura, g.comprimento) == (10.0, 48, 14, 110) for g in (g0, g1))
    a = next(x for x in arm.ancoragens if "inferior" in x.rotulo)
    assert g0.qtd == max(1, math.ceil(a.as_calc / (2 * math.pi * 1.0 ** 2 / 4)))
    # os positivos que vão aos apoios ficam retos (sem o gancho que não cabe)
    pos = [b for b in arm.barras if b.face == am.INFERIOR and "até os apoios" in b.descricao]
    assert pos and all(b.gancho_e == 0 and b.gancho_d == 0 for b in pos)
    assert any(p.marca == arm.marca(g0) and p.quantidade == g0.qtd + g1.qtd for p in arm.posicoes())


def test_criterio_desligado_volta_ao_aviso():
    _res, arm = _caso(grampo_ancoragem=False)
    assert arm.grampos_ancoragem == [] and any("insuficiente" in a for a in arm.avisos)


def test_desenho_do_grampo():
    from estructo.aplicacoes import viga_desenho as vd
    res, arm = _caso()
    doc = vd.documento(res, arm, "V1")
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "C=110" in textos and "48" in textos and "14" in textos
