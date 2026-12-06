"""D-1224 (VI.10b, obra real): linhas de laje de malhas diferentes chegando à mesma viga a 3 mm uma da outra.

Caso à mão: viga V4 em x = 3 entre a laje maciça L1 (x de 0 a 3, malha 0,351 m com origem 0: linhas y = 0,351·k) e a
treliçada L2 (x de 3 a 6, vigotas correndo em x a meio intereixo do bordo: y = 0,21 + 0,42·k). Em y = 1,05 (vigota)
e y = 1,053 (linha da maciça) as duas chegam à V4 a 3 mm, acima da precisão de 2 mm (D-97): sem a regra, a V4 ganha
uma barra de 3 mm, rígida ao lado das de 35 cm, e o sistema da obra real ficou mal condicionado (o solver acusou
resíduo alto). Hipótese D-1224: a linha que chega a menos de 5 mm de uma estação já existente na viga usa o nó dela.
"""
import pytest

from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_grelha_pavimento import _gerar, _pilar

pytestmark = pytest.mark.usefixtures("plastifica_face_ao_eixo")


def _caso():
    ed = Edificio("Nós próximos", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                              Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("grelha_espacamento_macica", 0.351, "edifício", ed.id))
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (3.0, 0.0), (6.0, 0.0), (6.0, 2.4), (3.0, 2.4), (0.0, 2.4)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    for nome, pts in (("V1", [(0.0, 0.0), (6.0, 0.0)]), ("V2", [(0.0, 2.4), (6.0, 2.4)]),
                      ("V3", [(0.0, 0.0), (0.0, 2.4)]), ("V4", [(3.0, 0.0), (3.0, 2.4)]),
                      ("V5", [(6.0, 0.0), (6.0, 2.4)])):
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    cob.lajes.append(el.Laje("L1", tipo="Maciça", contorno=[(0.0, 0.0), (3.0, 0.0), (3.0, 2.4), (0.0, 2.4)],
                             espessura=0.12))
    forma = FormaNervura("TR12", "Teste", "unidirecional", 0.12, 0.42, 0.30, 0.33)
    cob.lajes.append(el.Laje("L2", tipo="Treliçada", contorno=[(3.0, 0.0), (6.0, 0.0), (6.0, 2.4), (3.0, 2.4)],
                             espessura=0.16, nervura=el.NervuraLaje(forma, 0.04, 0.0, 0.0)))
    return proj, ed, cob


def test_linhas_a_3_mm_na_mesma_viga_usam_o_mesmo_no():
    proj, ed, cob = _caso()
    s = _gerar(proj, ed, cob)
    v4 = next(v for v in cob.vigas if v.nome == "V4")
    ys = sorted({round(s.no(n).y, 6) for b in s.barras_de(v4.id) for n in (b.no_i, b.no_j)})
    curtas = [(a, b) for a, b in zip(ys, ys[1:]) if b - a < 0.005]
    assert curtas == []
    assert len({1.05, 1.053} & set(ys)) == 1          # o nó fica com a linha que chegou primeiro
    # a vigota (y = 1,05) e a linha da maciça (y = 1,053) chegam ao mesmo nó da V4
    nos_v4 = {n for b in s.barras_de(v4.id) for n in (b.no_i, b.no_j)}
    pontas = set()
    for b in s.barras:
        if b.tipo != "grelha_laje" or not ({b.no_i, b.no_j} & nos_v4):
            continue
        fora = b.no_j if b.no_i in nos_v4 else b.no_i
        if any(abs(s.no(fora).y - y) < 1e-6 for y in (1.05, 1.053)):
            pontas.add(b.no_i if b.no_i in nos_v4 else b.no_j)
    assert len(pontas) == 1
