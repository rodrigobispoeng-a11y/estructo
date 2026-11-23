"""D-541: regras da rotina de escadas do Eng. Rodrigo para o AutoCAD (lisa.lsp), escolhidas por ele em 23/11/2026,
na escada E1 do edifício-modelo com os apoios do corte A-A (V6 e L4 no pé, V7 e L5 no topo).

Oráculo à mão (contas abaixo, não pelo código):
- E1: h = 0,12; c = 0,025; L = 4,20; tg α = 18/28 = 0,642857; 1/cos α = u = 1,188808; fundo no pé z0 = −h·u =
  −0,142657. Ø8 em tudo: a = c + Ø/2 = 0,029; gancho hk = h − 2c = 0,07 (7 cm). fck 30 (o do pavimento).
- ℓb (NBR 6118:2023, 9.4.2.4): fctm = 0,3·30^(2/3) = 2,8965; fctd = 0,7·2,8965/1,4 = 1,44824; fbd = 2,25·1,44824 =
  3,25854 MPa; ℓb = (8/4)·434,783/3,25854 = 266,9 mm ≥ 25Ø = 200 → 27 cm.
- Apoios: V6 de s = −0,10 a 0,10, topo 0; V7 de 4,425 a 4,575, topo 2,88.
- N1: de s = −0,10 + c = −0,075 a 4,575 − c = 4,55; z na linha da armadura de baixo z0 + s·tg + a·u: −0,156396 no pé
  e 2,816818 no topo (abaixo de 2,88 − a = 2,851: sem dobra); ganchos para baixo nos dois apoios; trechos: gancho 7, inclinado 4,625·u = 5,4982 → 550,
  gancho 7: C = 564.
- N2 (pé): y1 = 0 − a = −0,029; encontra a linha de baixo em s = (−0,029 + 0,142657 − 0,034475)/0,642857 =
  0,123172; trechos: gancho 7, horizontal 0,198172 → 20, ℓb 27, gancho 7: C = 61.
- N4 (chegada): y2 = 2,88 − 0,12 + 0,029 = 2,789; encontra a linha de cima (h − a = 0,091 na normal) em
  s = (2,789 + 0,142657 − 0,108182)/0,642857 = 4,392073; trechos 7, 4,55 − 4,392073 = 0,157927 → 16, 27, 7: C = 57.
- N5 (reforço): ar = c + (8 + 8)/2000 = 0,033; yr = 2,847; canto em s = (2,847 + 0,142657 − 0,087·u)/0,642857 =
  4,489693; horizontal até mín(4,489693 + 0,60; 4,55) = 4,55 → 0,060307 → 7; lance 60; ganchos 7: C = 81.
- N3 Ø6.3 C/20: no lance 4,20·u = 4,993 → ⌊4,993/0,20⌋ + 1 = 25; sob a N2, ℓb 0,27 → 2; no topo, o maior de ℓb e
  ℓr, 0,60 → 4: 31. Quantidade das longitudinais: ⌊(1,20 − 0,05)/0,15⌋ + 1 = 8.
"""
import pytest

from estructo.aplicacoes import escada_aplicacao as ea
from estructo.aplicacoes import escada_lisa as el


@pytest.fixture(scope="module")
def dados():
    from tools.exemplo_3d import projeto_exemplo
    e = projeto_exemplo().edificios[0]
    pav = next(p for p in e.pavimentos if p.escadas)
    return ea.dados_da_escada(e, pav, pav.escadas[0])


def test_lb_da_rotina():
    assert el.lb_cm(30.0, 8.0) == 27.0


def test_pecas_da_e1_com_apoios(dados):
    assert dados.fck == 30.0
    arm = el.armar(dados.escada, dados.cobrimento, dados.parametros, dados.apoios, dados.fck)
    obtido = [(p.marca, p.familia, p.quantidade, p.trechos_cm, p.comprimento_cm) for p in arm.pecas]
    assert obtido == [(1, "inferior", 8, (7, 550, 7), 564), (2, "negativa", 8, (7, 20, 27, 7), 61),
                      (3, "distribuicao", 31, (), 115), (4, "chegada", 8, (7, 16, 27, 7), 57),
                      (5, "reforco", 8, (7, 7, 60, 7), 81)]
    n1 = arm.peca("inferior")
    assert n1.pontos[1] == pytest.approx((-0.075, -0.156396), abs=5e-6)
    # a dobra do pé entra para baixo na V6 (pedido de 23/11/2026): −0,156396 − 0,07
    assert n1.pontos[0] == pytest.approx((-0.075, -0.226396), abs=5e-6)   # contas à mão com 6 casas
    assert n1.pontos[2] == pytest.approx((4.55, 2.816818), abs=5e-6)   # contas à mão com 6 casas
    assert arm.peca("negativa").pontos[2] == pytest.approx((0.123172, -0.029), abs=5e-6)   # contas à mão com 6 casas
    assert arm.peca("chegada").pontos[2] == pytest.approx((4.392073, 2.789), abs=5e-6)   # contas à mão com 6 casas
    assert arm.peca("reforco").pontos[2] == pytest.approx((4.489693, 2.847), abs=5e-6)   # contas à mão com 6 casas


def test_sem_reforco_e_sem_apoios(dados):
    from dataclasses import replace
    par = replace(dados.parametros, reforco=False)
    arm = el.armar(dados.escada, dados.cobrimento, par, dados.apoios, dados.fck)
    assert [p.marca for p in arm.pecas] == [1, 2, 3, 4]
    assert arm.peca("distribuicao").quantidade == 25 + 2 + 2          # no topo só ℓb 0,27 → 2
    # sem apoios no corte, o arranjo de partida (P.6g1) continua
    assert [p.comprimento_cm for p in el.armar(dados.escada, dados.cobrimento).pecas] == [508, 139, 115]


def test_documento_da_aplicacao(dados):
    from estructo.desenho import relacao_ferros as rf
    doc = ea.novo(dados)
    ps = {p.marca: (p.quantidade, p.comprimento_cm) for p in rf.posicoes(doc, "E1")}
    assert ps == {1: (8, 564), 2: (8, 61), 3: (31, 115), 4: (8, 57), 5: (8, 81)}
    assert ea.dados(doc).fck == 30.0 and ea.diferencas(doc, dados) == []
