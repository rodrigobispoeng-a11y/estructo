"""D-1976 (11/12/2026, OBRA-9; FOR0004M.GRE e FOR0005M.GRE do TQS V22, P13 do Superior e P10 da Cobertura).

A vigota da treliçada que chega à face do pilar e, do outro lado dele, corre dentro da faixa de uma viga PARALELA a
ela, do lado de coordenada maior do eixo da viga e dentro do contorno da própria laje, atravessa o pilar (as duas faces
por barra rígida ao centroide, ponta de 0,01 m com I/40 em cada face) e segue até o próximo apoio da linha (eixo de
viga, ponta de 0,01 m com I/200 da treliçada). Só no sentido crescente da coordenada.

Caso (a topologia do P10 da Cobertura): treliçada com vigotas em y (fôrma a 90°), intereixo 0,42, linhas em
x = 0,21 + k·0,42; vigas de 14 cm V1 (y = 0), V2 (y = 2,4), V3 (x = 0), V4 (x = 3,0); P5 de 30 × 14 em (1,02; 1,20)
(x de 0,87 a 1,17, y de 1,13 a 1,27) no canto reentrante da L1; V5 do P5 à V2 (x = 1,02) e V6 da V3 ao P5 (y = 1,20).
L1 = (0,0)-(3;0)-(3;2,4)-(1,02;2,4)-(1,02;1,2)-(0;1,2); L2 = o resto, (0;1,2)-(1,02;1,2)-(1,02;2,4)-(0;2,4).

Oráculos (à mão, geometria):
- a linha x = 1,05 (0,03 além do eixo da V5, dentro da meia largura 0,07, dentro da L1) entra no P5 em y = 1,13 e
  sai em y = 1,27: as duas faces ligadas por barra rígida ao centroide (1,02; 1,20), sem mola G11 na face;
- pontas de 0,01 m nas faces: 1,12–1,13 e 1,27–1,28 com a flexão ÷ 40 (G13, seção 54 do .GRE do TQS);
- a linha segue dentro da V5 até o eixo da V2 (y = 2,40), ponta 2,39–2,40 com a flexão ÷ 200 (seção 53), e o nó em
  (1,05; 2,40) é da V2;
- com o eixo da V5 em x = 1,08 (a linha 0,03 AQUÉM do eixo) o TQS para na face: G11 em (1,05; 1,13) e nenhuma barra
  de laje em x = 1,05 acima do pilar; idem sem o critério `grelha_vigota_atravessa_pilar`.
"""
import pytest

from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_grelha_pavimento import _de_tipo, _gerar, _pilar, _pontos


def _caso(xa=1.02, regra=1.0):
    ed = Edificio("D-1976", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                       Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (3.0, 0.0), (3.0, 2.4), (0.0, 2.4)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    _pilar(ed, "P5", xa, 1.2, fund, fund, b=0.30, h=0.14)
    for nome, pts in (("V1", [(0.0, 0.0), (3.0, 0.0)]), ("V2", [(0.0, 2.4), (3.0, 2.4)]),
                      ("V3", [(0.0, 0.0), (0.0, 2.4)]), ("V4", [(3.0, 0.0), (3.0, 2.4)]),
                      ("V5", [(xa, 1.2), (xa, 2.4)]), ("V6", [(0.0, 1.2), (xa, 1.2)])):
        cob.vigas.append(el.Viga(nome, b=0.14, h=0.40, pontos=pts))
    forma = FormaNervura("TR12", "Teste", "unidirecional", 0.12, 0.42, 0.30, 0.33)
    for nome, cont in (("L1", [(0.0, 0.0), (3.0, 0.0), (3.0, 2.4), (xa, 2.4), (xa, 1.2), (0.0, 1.2)]),
                       ("L2", [(0.0, 1.2), (xa, 1.2), (xa, 2.4), (0.0, 2.4)])):
        cob.lajes.append(el.Laje(nome, tipo="Treliçada", contorno=cont, espessura=0.16,
                                 nervura=el.NervuraLaje(forma, 0.04, 90.0, 0.0)))
    proj.criterios.append(Criterio("grelha_vigota_atravessa_pilar", regra, "edifício", ed.id))
    return _gerar(proj, ed, cob)


def _no(s, x, y):
    return next((n for n in s.nos if abs(n.x - x) < 1e-6 and abs(n.y - y) < 1e-6), None)


def _barras_em(s, x):
    return [b for b in _de_tipo(s, "grelha_laje") if all(abs(p[0] - x) < 1e-6 for p in _pontos(s, b))]


def _barra(s, x, y0, y1):
    for b in _barras_em(s, x):
        ys = sorted(p[1] for p in _pontos(s, b))
        if abs(ys[0] - y0) < 1e-6 and abs(ys[1] - y1) < 1e-6:
            return b
    raise AssertionError(f"sem barra em x = {x} de {y0} a {y1}")


def _g11(s, no):
    return any(v.no == no.id and v.origem[0].motivo == "apoio_laje_grelha" for v in s.vinculos)


def _rigido_ao_centro(s, no, c):
    """Elo rígido do nó a um nó no centroide (no ponto há também o nó das vigas, à parte do nó de apoio)."""
    centros = {n.id for n in s.nos if abs(n.x - c[0]) < 1e-6 and abs(n.y - c[1]) < 1e-6}
    return any(b.tipo == "elo_rigido" and no.id in (b.no_i, b.no_j) and ({b.no_i, b.no_j} - {no.id}) <= centros
               for b in s.barras)


def test_vigota_atravessa_o_pilar_e_segue_ate_a_viga():
    s = _caso()
    assert s.erros == []
    entrada, saida = _no(s, 1.05, 1.13), _no(s, 1.05, 1.27)
    assert entrada is not None and saida is not None
    assert not _g11(s, entrada)
    assert _rigido_ao_centro(s, entrada, (1.02, 1.2)) and _rigido_ao_centro(s, saida, (1.02, 1.2))
    assert dict(_barra(s, 1.05, 1.12, 1.13).modificadores)["grelha"][1] == pytest.approx(1 / 40)
    assert dict(_barra(s, 1.05, 1.27, 1.28).modificadores)["grelha"][1] == pytest.approx(1 / 40)
    assert dict(_barra(s, 1.05, 2.39, 2.40).modificadores)["grelha"][1] == pytest.approx(1 / 200)
    # o trecho além do pilar é contínuo da face de saída ao eixo da V2
    trechos = sorted(sorted(p[1] for p in _pontos(s, b)) for b in _barras_em(s, 1.05))
    acima = [t for t in trechos if t[0] >= 1.27 - 1e-6]
    assert acima[0][0] == pytest.approx(1.27) and acima[-1][1] == pytest.approx(2.40)
    assert all(a[1] == pytest.approx(b[0]) for a, b in zip(acima, acima[1:]))
    fim = _no(s, 1.05, 2.40)
    assert any(b.tipo == "grelha_viga" and fim.id in (b.no_i, b.no_j) for b in s.barras)
    # a mesma largura de carga da vigota
    larg = {round(b.largura_tributaria, 6) for b in _barras_em(s, 1.05)}
    assert len(larg) == 1


@pytest.mark.parametrize("xa, regra", [(1.08, 1.0), (1.02, 0.0)])
def test_lado_menor_do_eixo_ou_sem_criterio_para_na_face(xa, regra):
    s = _caso(xa, regra)
    entrada = _no(s, 1.05, 1.2 - 0.07)
    assert entrada is not None and _g11(s, entrada)
    assert not [b for b in _barras_em(s, 1.05) if min(p[1] for p in _pontos(s, b)) >= 1.27 - 1e-6]
