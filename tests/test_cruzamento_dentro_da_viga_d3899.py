"""D-3899 (VI.11j4): duas linhas da laje que se cruzam entre a face e o eixo de uma viga inclinada têm nó ali, como no TQS (FOR0004M,
FOR0005M e FOR0006M.GRE da OBRA-6, V25, só no material privado).

Caso à mão: laje nervurada triangular (0; 0), (4; 0), (4; 3), com a V3 (20 cm) na hipotenusa, y = 0,75·x, e cubetas a cada 0,50 com as nervuras em
x = 0,5·i e y = 0,5·j + o. A face da V3 fica 0,10/cos θ = 0,125 m abaixo do eixo, na vertical (cos θ = 0,8). Do cruzamento ao eixo, na
vertical: h = 0,375·i − 0,5·j − o = 0,125·(3i − 4j) − o; na horizontal, h/0,75.
- o = 0,055: 3i − 4j = 1 fica dentro da viga, h = 0,07 e 0,093 na horizontal, os dois além dos 5 cm da D-3126. As nervuras i = 3 e j = 2 têm
  cubeta dos dois lados: nó em (1,5; 1,055);
- o = 0,085: 3i − 4j = 1 dá h = 0,04, menos de 5 cm da ponta das duas linhas: (1,5; 1,085) fica sem nó (D-3126).
Na laje maciça a mesma leitura é a da D-3785 (`test_grelha_viga_obliqua_d3784_d3785.py`)."""
import math

import pytest

from estructo.modelo import Criterio
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_grelha_pavimento import _caso, _de_tipo, _direcao, _gerar, _pilar


def _triangulo(o, **criterios):
    proj, ed, cob, laje = _caso(0.5, vigas=(), pilares=False)
    fund = ed.pavimentos[0]
    quinas = [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)]
    laje.contorno, laje.tipo, laje.espessura = quinas, "Nervurada", 0.30
    cubetas = [el.VazioLaje((0.25 + 0.5 * i, 0.25 + 0.5 * j + o)) for i in range(7) for j in range(6)      # as que cabem até a face da V3
               if 0.5 * (j + 1) + o < 0.75 * 0.5 * i - 0.13]
    laje.nervura = el.NervuraLaje(FormaNervura("N", "t", "bidirecional", 0.20, 0.50, 0.40, 0.36, 0.50, 0.40, 0.36), 0.10, 0.0, 0.0, cubetas)
    for i, q in enumerate(quinas):
        _pilar(ed, f"P{i + 1}", *q, fund, fund)
        cob.vigas.append(el.Viga(f"V{i + 1}", b=0.20, h=0.50, pontos=[q, quinas[(i + 1) % 3]]))
    for chave, valor in {"grelha_origem_y": o, **criterios}.items():
        proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    return s


def _na_faixa(s):
    """Nós que juntam as duas direções da malha dentro da V3, fora do eixo dela."""
    por_no = {}
    for b in _de_tipo(s, "grelha_laje"):
        for n in (b.no_i, b.no_j):
            por_no.setdefault(n, set()).add(_direcao(s, b))
    return sorted((round(n.x, 3), round(n.y, 3)) for n in s.nos if por_no.get(n.id) == {"x", "y"}
                  and 1e-3 < 0.75 * n.x - n.y < 0.124 and 0.3 < n.x < 3.8)


def test_cruzamento_da_face_ao_eixo_tem_no():
    assert (1.5, 1.055) in _na_faixa(_triangulo(0.055))


def test_a_menos_de_5_cm_da_ponta_segue_sem_no():
    com = _na_faixa(_triangulo(0.085))
    assert com and (1.5, 1.085) not in com


def test_criterio_desligado_e_comprimento_de_laje_igual():
    com, sem = _triangulo(0.055), _triangulo(0.055, grelha_cruzamento_dentro_da_viga=0.0)
    pontos = _na_faixa(com)
    assert _na_faixa(sem) == [] and pontos
    for x, y in pontos:                                      # as duas linhas passam pelo nó: quatro barras
        no = next(n for n in com.nos if math.dist((n.x, n.y), (x, y)) < 1e-3)
        assert sum(no.id in (b.no_i, b.no_j) for b in _de_tipo(com, "grelha_laje")) == 4

    def comprimento(s):
        return sum(abs(s.no(b.no_i).x - s.no(b.no_j).x) + abs(s.no(b.no_i).y - s.no(b.no_j).y) for b in _de_tipo(s, "grelha_laje"))
    assert comprimento(com) == pytest.approx(comprimento(sem), rel=1e-9)
    assert len({b.id for b in com.barras}) == len(com.barras)
