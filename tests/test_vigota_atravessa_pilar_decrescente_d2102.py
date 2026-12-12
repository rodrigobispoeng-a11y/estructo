"""D-2102 (12/12/2026, OBRA-3; FOR0005M.GRE do TQS V22 da Cobertura, P19).

No .GRE do TQS a linha da treliçada também atravessa o pilar quando sai dele no sentido DECRESCENTE da coordenada:
- a nervura de travamento x = 4,078 (2 cm além do eixo x = 4,058 da V320, que nasce no P19) vem da L309 por +y, entra
  no P19 (14 × 30, y de −6,534 a −6,234) pela face y = −6,234 (nó 536, ponta 1284 de 0,01 m com I/? da seção 30),
  sai pela −6,535 (nó 535, ponta 1261) e segue dentro da V320 até o eixo da V323 em y = −7,769 (ponta 1260, seção 26);
- a vigota y = −6,279 (2,5 cm além do eixo y = −6,304 da V310, que morre no P19) vem por −x, atravessa o P19
  (faces 469 e 468, x = 4,128 e 3,988) e segue dentro da V310 até a face do P18 (x = 2,123, barra rígida 1030).
O Estructo (D-1976) só atravessava no sentido crescente e punha o G11 na face nos dois casos.

Caso: o da D-1976 espelhado em y (a linha vem de cima, atravessa o P5 descendo e corre dentro da V5 até a V1).
Treliçada com vigotas em y (fôrma a 90°), intereixo 0,42, linhas em x = 0,21 + k·0,42; vigas de 14 cm V1 (y = 0),
V2 (y = 2,4), V3 (x = 0), V4 (x = 3,0); P5 de 30 × 14 em (1,02; 1,20) (x de 0,87 a 1,17, y de 1,13 a 1,27); V5 da V1
ao P5 (x = 1,02) e V6 da V3 ao P5 (y = 1,20). L1 = (0;2,4)-(3;2,4)-(3;0)-(1,02;0)-(1,02;1,2)-(0;1,2); L2 = o resto.

Oráculos (à mão, geometria):
- a linha x = 1,05 (0,03 além do eixo da V5, dentro da meia largura 0,07, dentro da L1) entra no P5 em y = 1,27 e sai
  em y = 1,13: as duas faces por barra rígida ao centroide (1,02; 1,20), sem G11; pontas de 0,01 m nas faces com a
  flexão ÷ 40; segue dentro da V5 até o eixo da V1 (y = 0), ponta 0,00–0,01 com a flexão ÷ 200, nó da V1;
- com o critério `grelha_vigota_atravessa_pilar_decrescente` = 0 (a D-1976 de antes) para na face y = 1,27 com o G11
  e não há barra de laje em x = 1,05 abaixo do pilar.
"""
import pytest

from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_grelha_pavimento import _de_tipo, _gerar, _pilar, _pontos
from tests.test_vigota_atravessa_pilar_d1976 import _barra, _barras_em, _g11, _no, _rigido_ao_centro


def _caso(regra=1.0):
    xa = 1.02
    ed = Edificio("D-2102", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (3.0, 0.0), (3.0, 2.4), (0.0, 2.4)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    _pilar(ed, "P5", xa, 1.2, fund, fund, b=0.30, h=0.14)
    for nome, pts in (("V1", [(0.0, 0.0), (3.0, 0.0)]), ("V2", [(0.0, 2.4), (3.0, 2.4)]),
                      ("V3", [(0.0, 0.0), (0.0, 2.4)]), ("V4", [(3.0, 0.0), (3.0, 2.4)]),
                      ("V5", [(xa, 0.0), (xa, 1.2)]), ("V6", [(0.0, 1.2), (xa, 1.2)])):
        cob.vigas.append(el.Viga(nome, b=0.14, h=0.40, pontos=pts))
    forma = FormaNervura("TR12", "Teste", "unidirecional", 0.12, 0.42, 0.30, 0.33)
    for nome, cont in (("L1", [(0.0, 2.4), (3.0, 2.4), (3.0, 0.0), (xa, 0.0), (xa, 1.2), (0.0, 1.2)]),
                       ("L2", [(0.0, 0.0), (xa, 0.0), (xa, 1.2), (0.0, 1.2)])):
        cob.lajes.append(el.Laje(nome, tipo="Treliçada", contorno=cont, espessura=0.16,
                                 nervura=el.NervuraLaje(forma, 0.04, 90.0, 0.0)))
    proj.criterios.append(Criterio("grelha_vigota_atravessa_pilar_decrescente", regra, "edifício", ed.id))
    return _gerar(proj, ed, cob)


def test_atravessa_o_pilar_descendo_e_segue_ate_a_viga():
    s = _caso()
    assert s.erros == []
    entrada, saida = _no(s, 1.05, 1.27), _no(s, 1.05, 1.13)
    assert entrada is not None and saida is not None
    assert not _g11(s, entrada)
    assert _rigido_ao_centro(s, entrada, (1.02, 1.2)) and _rigido_ao_centro(s, saida, (1.02, 1.2))
    assert dict(_barra(s, 1.05, 1.27, 1.28).modificadores)["grelha"][1] == pytest.approx(1 / 40)
    assert dict(_barra(s, 1.05, 1.12, 1.13).modificadores)["grelha"][1] == pytest.approx(1 / 40)
    assert dict(_barra(s, 1.05, 0.00, 0.01).modificadores)["grelha"][1] == pytest.approx(1 / 200)
    trechos = sorted(sorted(p[1] for p in _pontos(s, b)) for b in _barras_em(s, 1.05))
    abaixo = [t for t in trechos if t[1] <= 1.13 + 1e-6]
    assert abaixo[0][0] == pytest.approx(0.0) and abaixo[-1][1] == pytest.approx(1.13)
    assert all(a[1] == pytest.approx(b[0]) for a, b in zip(abaixo, abaixo[1:]))
    fim = _no(s, 1.05, 0.0)
    assert any(b.tipo == "grelha_viga" and fim.id in (b.no_i, b.no_j) for b in s.barras)
    assert len({round(b.largura_tributaria, 6) for b in _barras_em(s, 1.05)}) == 1


def test_sem_o_criterio_para_na_face():
    s = _caso(0.0)
    entrada = _no(s, 1.05, 1.27)
    assert entrada is not None and _g11(s, entrada)
    assert not [b for b in _barras_em(s, 1.05) if max(p[1] for p in _pontos(s, b)) <= 1.13 + 1e-6]
