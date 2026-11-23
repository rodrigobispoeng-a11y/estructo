"""Fatia 2 de vigas, item 2 (pedido do Eng. Rodrigo, 18/11/2026): armadura de suspensão na viga que recebe outra
(NBR 6118:2023, 18.3.6; hipóteses da D-293 e da D-294), ligada ao processamento do pavimento e ao detalhe.

Caso: o da fatia 2 (`test_fatia_viga_continua.caso`): V1 20/50 apoiada na V2 25/80 no meio dela.

Oráculos independentes:
- Rd: equilíbrio. Sem peso próprio, toda a carga da V2 vem da V1, então a reação da V1 sobre a V2 é a soma das
  reações dos pilares P4 e P5 da V2 na mesma combinação ELU (saltos do cortante da V2, calculados pela V2, não pela V1).
- Posição: a V2 vai de (4,5; −3) a (4,5; 3) e a V1 corre em y = 0, então o cruzamento fica a s = 3,0 m da V2.
- Dobrada (D-294, cálculo à mão): fywd = mín(0,7·500/1,15; 435) = 304,3 MPa = 30,43 kN/cm²; A1(φ16) = π·1,6²/4 =
  2,0106 cm²; uma barra suspende pelos dois trechos 2·2,0106·sen 45°·30,43 = 86,53 kN.
- Grampos em U (padrão, D-405, cálculo à mão): fywd = 500/1,15 = 434,8 MPa = 43,48 kN/cm²; A1(φ10) = π·1,0²/4 =
  0,7854 cm²; um grampo suspende pelas duas pernas 2·0,7854·43,48 = 68,30 kN; n = ⌈Rd/68,30⌉. Fundo = bw − 2c − 2φt
  e perna = h − 2c − φt (por dentro do estribo), em cm inteiros para baixo; dobra de 90° em cada ponta com 8φ + D/2 + φ
  (9.4.2.3); C = 2·(perna + dobra) + fundo.
- Estribos (D-293, à mão; zona h da viga que recebe, h/2 = 0,40 m de cada lado, decisão de 18/11/2026): fywd = 435 MPa = 43,48 kN/cm² (CA-50, 17.4.2.2); As,susp = Rd/fywd; n = ⌈As,susp /
  (2·A1(φ5))⌉, A1(φ5) = π·0,5²/4 = 0,19635 cm².
"""
import math

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import diagramas as dg
from estructo.vigas import processamento as pr
from test_fatia_viga_continua import X_V2, caso


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    """Os oráculos deste arquivo foram feitos à mão sem a abertura do vibrador (antes da D-522, 23/11/2026): o arranjo
    aqui segue sem ela; a abertura tem os testes próprios em test_arranjo_vibrador.py."""
    from estructo.vigas import armacao as _am
    monkeypatch.setattr(_am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)



def _proc(peso_proprio=False):
    proj, ed, ter, v1, v2 = caso(peso_proprio=peso_proprio)
    return pr.processar_pavimento(proj, ed, ter.id, servico=False), v1, v2


def test_reacao_da_v1_sobre_a_v2_pelo_equilibrio_da_v2():
    proc, v1, v2 = _proc()
    cargas = pr.cargas_indiretas(proc)
    assert list(cargas) == [v2.id]
    (cg,) = cargas[v2.id]
    assert cg.nome == "V1" and cg.s == pytest.approx(3.0, abs=1e-9)
    assert (cg.bw, cg.h) == (0.20, 0.50)
    d2 = dg.montar(proc, v2.id)
    rd, comb = pr.reacao_de_calculo(proc.vigas[v1.id].esforco, X_V2)
    soma_pilares = sum(mx.valor for a, mx, _ in d2.reacoes([comb]) if a.tipo == "pilar")
    assert cg.rd == pytest.approx(rd) and rd == pytest.approx(soma_pilares, rel=1e-6)


def test_suspensao_em_grampos_pelo_calculo_a_mao():
    proc, v1, v2 = _proc(peso_proprio=True)
    vp = proc.vigas[v2.id]
    arm = vp.armacao
    (cg,) = pr.cargas_indiretas(proc)[v2.id]
    f1 = 2 * (math.pi * 1.0 ** 2 / 4) * (500 / 1.15 / 10)
    assert f1 == pytest.approx(68.30, abs=0.01)
    (g,) = arm.grampos
    assert g.qtd == math.ceil(cg.rd / f1) and g.phi == 10.0 and g.suspensao == "V1"
    assert (g.s0, g.s1) == (pytest.approx(3.0 - 0.40), pytest.approx(3.0 + 0.40))   # zona h da V2 (D-293)
    c, phi_t = vp.dimensionamento.parametros.cobrimento * 100, vp.dimensionamento.parametros.phi_estribo / 10
    assert g.largura == math.floor(25 - 2 * c - 2 * phi_t + 1e-6)
    assert g.perna == math.floor(80 - 2 * c - phi_t + 1e-6)
    # dobra a 90° na ponta de cada perna: 8φ + D/2 + φ = (8 + 2,5 + 1)·1,0 = 11,5 → 12 cm (9.4.2.3, CA-50, D = 5φ)
    assert g.gancho == 12
    assert g.comprimento == 2 * (g.perna + g.gancho) + g.largura
    assert arm.dobradas == [] and not [e for e in arm.estribos if e.suspensao]   # os grampos levam tudo
    assert any(p.marca == arm.marca(g) and p.quantidade == g.qtd and p.comprimento_cm == g.comprimento
               for p in arm.posicoes())                            # vai à tabela


def test_suspensao_em_barra_dobrada_pelo_calculo_a_mao():
    proc, v1, v2 = _proc(peso_proprio=True)
    vp = proc.vigas[v2.id]
    arm = am.armar_viga(vp.dimensionamento)
    (cg,) = pr.cargas_indiretas(proc)[v2.id]
    am.suspender(arm, vp.dimensionamento, [cg], am.ParametrosArmacao(suspensao_grampo=False))
    f1 = 2 * (math.pi * 1.6 ** 2 / 4) * math.sin(math.radians(45)) * min(0.7 * 500 / 1.15, 435) / 10
    assert f1 == pytest.approx(86.53, abs=0.01)
    n = math.ceil(cg.rd / f1)
    (dob,) = arm.dobradas
    assert dob.qtd == n and dob.phi == 16.0 and dob.suspensao == "V1" and dob.s == pytest.approx(3.0)
    assert not [e for e in arm.estribos if e.suspensao]           # as dobradas levam tudo
    assert any(p.marca == arm.marca(dob) and p.quantidade == n for p in arm.posicoes())   # vai à tabela


def test_suspensao_em_estribos_quando_sem_dobradas():
    proc, v1, v2 = _proc(peso_proprio=True)
    vp = proc.vigas[v2.id]
    arm = am.armar_viga(vp.dimensionamento)
    (cg,) = pr.cargas_indiretas(proc)[v2.id]
    am.suspender(arm, vp.dimensionamento, [cg], am.ParametrosArmacao(suspensao_grampo=False, suspensao_dobrada=False))
    (est,) = [e for e in arm.estribos if e.suspensao]
    base = next(e for e in arm.estribos if not e.suspensao)
    a1 = math.pi * (base.phi / 10) ** 2 / 4
    assert est.qtd == math.ceil(cg.rd / (500 / 1.15 / 10) / (2 * a1))
    meia = 0.80 / 2                                                # zona h da V2, que recebe (D-293, 18/11/2026)
    assert (est.s0, est.s1) == (pytest.approx(3.0 - meia), pytest.approx(3.0 + meia))


def test_detalhe_da_v2_com_a_suspensao():
    """O grampo aparece rebatido abaixo dos positivos como no TQS (perna, fundo, perna e a chamada «n Nk ø 10 C=...»);
    os estribos de suspensão (quando há) ficam numa linha de faixa própria, acima da dos estribos da cortante."""
    from estructo.aplicacoes import viga_desenho as vd
    proc, v1, v2 = _proc(peso_proprio=True)
    vp = proc.vigas[v2.id]
    doc = vd.documento(vp.dimensionamento, vp.armacao, "V2")
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    (g,) = vp.armacao.grampos
    assert f"C={g.comprimento}" in textos and textos.count(str(g.perna)) >= 2 and str(g.largura) in textos
    assert textos.count(str(g.gancho)) >= 2
    assert "V1" in textos                                          # nome da projeção da viga apoiada
    # estribos de suspensão: faixa em H + Y_ESTRIBOS + DY_SUSPENSAO
    arm = am.armar_viga(vp.dimensionamento)
    (cg,) = pr.cargas_indiretas(proc)[v2.id]
    am.suspender(arm, vp.dimensionamento, [cg], am.ParametrosArmacao(suspensao_grampo=False, suspensao_dobrada=False))
    v = vd._Viga(vp.dimensionamento, arm)
    (est,) = [e for e in arm.estribos if e.suspensao]
    base = next(e for e in arm.estribos if not e.suspensao)
    assert v._y_faixa(est) == pytest.approx(v._y_faixa(base) + vd.DY_SUSPENSAO)
    doc2 = vd.documento(vp.dimensionamento, arm, "V2")
    textos2 = [o.anotacao.texto for o in doc2.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "(suspensão V1)" in textos2
