"""D-2369 (VI.11c2b, 20/12/2026): a linha da laje que, entre a face e o eixo da viga, corta o canto de um pilar apoia nele.

Oráculo: o FOR0003M.GRE/.RSX do TQS V25 do Piso 1 do modelo-padrão de geometria especial (EST-OP-GEOMETRIA-2, só no
material privado). P2 25 × 50 girado a 30° com centro (6,00; 0,00) no eixo da V1 (15 cm, y = 0); a nervura x = 6,257
entra no pilar 4 mm antes do eixo da V1 e sai pela face menor em y = 0,054. O TQS tem:
- barra 1017 (seção 7, a da nervura, sem plastificar) do nó da V1 (6,257; 0) ao nó da face (6,257; 0,054);
- barra 1029 (seção 15 = seção 7 com I/40) de 0,054 a 0,064: a ponta plastificada G13 na face;
- barras RIGID 1015 (nó da V1) e 1016 (nó da face) ao centro do P2, nó 91 (6,00; 0,00), o único apoio;
- nenhum nó na face da V1 (y = 0,075).

Caso montado à mão com a mesma geometria, deslocada: nervurada bidirecional de intereixo 0,65 (nervuras em x = 0,65·k),
laje 3,90 × 3,90 com vigas de borda de 15 cm e o P5 0,50 × 0,25 girado a 30° com centro (1,693; 0) no eixo da V1. A
nervura x = 1,95 fica a 0,257 do centro, como a x = 6,257 do TQS. Cantos do P5, à mão: meio-lado maior
(0,25·cos 30°; 0,25·sen 30°) = (0,2165; 0,125), meio-lado menor (−0,125·sen 30°; 0,125·cos 30°) = (−0,0625; 0,1083);
canto de baixo à direita (1,693 + 0,21651 + 0,0625; 0,125 − 0,10825) = (1,97201; 0,01675). A face menor desse canto vai
até (1,97201 − 0,125; 0,01675 + 0,21651): em x = 1,95, t = 0,02201/0,125 = 0,17608 e y = 0,01675 + 0,17608·0,21651 =
0,05487. A outra face, até (1,97201 − 0,43301; 0,01675 − 0,25): em x = 1,95, t = 0,05083 e y = 0,01675 − 0,01271 =
0,00404, a 4 mm do eixo da V1 (menos de 1 cm: o nó da viga)."""
import math

import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_grelha_pavimento import _gerar, _no_em, _pilar

LADO = 3.90
X = 1.95
Y_FACE = 0.05487


def _caso(ligado):
    ed = Edificio("Canto do pilar", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                               Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (LADO, 0.0), (LADO, LADO), (0.0, LADO)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    p5 = _pilar(ed, "P5", 1.693, 0.0, fund, fund, b=0.50, h=0.25, angulo=math.radians(30.0))
    for nome, pts in (("V1", [(0.0, 0.0), (LADO, 0.0)]), ("V2", [(0.0, LADO), (LADO, LADO)]),
                      ("V3", [(0.0, 0.0), (0.0, LADO)]), ("V4", [(LADO, 0.0), (LADO, LADO)])):
        cob.vigas.append(el.Viga(nome, b=0.15, h=0.50, pontos=pts))
    forma = FormaNervura("C65", "Teste", "bidirecional", 0.21, 0.65, 0.60, 0.56, 0.65, 0.60, 0.56)
    vazios = [(0.325 + 0.65 * i, 0.325 + 0.65 * j) for i in range(6) for j in range(6)]
    cob.lajes.append(el.Laje("L1", tipo="Nervurada", contorno=[(0.0, 0.0), (LADO, 0.0), (LADO, LADO), (0.0, LADO)],
                             espessura=0.25, nervura=el.NervuraLaje(forma, 0.04, 0.0, 0.0,
                                                                    [el.VazioLaje(c) for c in vazios])))
    proj.criterios.append(Criterio("grelha_laje_corta_canto_pilar", 1.0 if ligado else 0.0, "edifício", ed.id))
    return proj, ed, cob, p5


def _laje_na_linha(s, y_max=0.40):
    out = []
    for b in s.barras:
        a, c = s.no(b.no_i), s.no(b.no_j)
        if b.tipo == "grelha_laje" and abs(a.x - X) < 1e-6 and abs(c.x - X) < 1e-6 and max(a.y, c.y) < y_max:
            out.append((round(min(a.y, c.y), 4), round(max(a.y, c.y), 4), b))
    return sorted(out, key=lambda t: t[0])


def _elos_ao_centro(s, ponto):
    ids = {n.id for n in _no_em(s, *ponto)}
    centro = {n.id for n in _no_em(s, 1.693, 0.0)}
    return [b for b in s.barras if b.tipo == "elo_rigido" and {b.no_i, b.no_j} & ids and {b.no_i, b.no_j} & centro]


def test_criterio_no_catalogo_ligado_por_padrao():
    d = cr.POR_CHAVE["grelha_laje_corta_canto_pilar"]
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)


def test_nervura_que_corta_o_canto_apoia_no_pilar_como_o_tqs():
    proj, ed, cob, _p5 = _caso(True)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    linha = _laje_na_linha(s)
    # V1 (0) → face (0,0548) → ponta de 1 cm → cruzamento seguinte; sem nó na face da viga (0,075)
    assert [t[:2] for t in linha[:2]] == [(0.0, pytest.approx(Y_FACE, abs=1e-4)),
                                          (pytest.approx(Y_FACE, abs=1e-4), pytest.approx(Y_FACE + 0.01, abs=1e-4))]
    assert not _no_em(s, X, 0.075)
    fi_ponta = dict(linha[1][2].modificadores)["grelha"][1]
    fi_dentro = dict(linha[0][2].modificadores)["grelha"][1]
    assert fi_ponta == pytest.approx(fi_dentro / 40.0)        # G13: I/40 (seção 15 = seção 7 / 40 no .GRE)
    # RIGID do nó da V1 (barra 1015) e do nó da face (1016) ao centro do pilar
    assert _elos_ao_centro(s, (X, 0.0))
    face = [n for n in s.nos if abs(n.x - X) < 1e-6 and abs(n.y - Y_FACE) < 1e-4]
    assert len(face) == 1 and _elos_ao_centro(s, (face[0].x, face[0].y))


def test_sem_o_criterio_a_regra_de_antes():
    proj, ed, cob, _p5 = _caso(False)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    linha = _laje_na_linha(s)
    assert linha[0][:2] == (0.0, 0.075)                       # toco da face ao eixo da V1
    assert not _elos_ao_centro(s, (X, 0.0))
    assert not [n for n in s.nos if abs(n.x - X) < 1e-6 and abs(n.y - Y_FACE) < 1e-3]
