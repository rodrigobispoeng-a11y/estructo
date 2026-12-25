"""D-3171 (VI.11h6): o pilar entre duas lajes não é atravessado pelas linhas delas.

Oráculo de campo: FOR0009M.GRE do TQS V26 da OBRA-8 (só no material privado), P13 28 × 150 na divisa da L603 com a L602: as linhas y = 46,43, 46,74, 47,04
e 47,65 acabam nas faces, com trecho rígido até o apoio próprio (G11). Nas linhas de uma laje só (74 no Tipo 2 e no Rooftop) a regra da D-2125 vale.

Caso à mão: o da D-2125 (nervurada de 3,90 × 3,90 com o P5 0,20 × 0,60 no centro), com a laje cortada em duas na divisa x = 1,95. A
nervura y = 1,95 é da L1 até x = 1,85 e da L2 a partir de x = 2,05."""
import pytest

from estructo.analitico import grelha
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import elementos as el
from tests.test_grelha_malha_dentro_do_pilar_d2125 import LADO, _caso, _laje_entre, _vinculos_no_p5
from tests.test_grelha_pavimento import _gerar

pytestmark = pytest.mark.usefixtures("linha_na_face_antes_d2304")
DIVISA = 1.95


def _duas_lajes():
    proj, ed, cob, p5 = _caso(True)
    inteira = cob.lajes.pop()
    for nome, x0, x1 in (("L1", 0.0, DIVISA), ("L2", DIVISA, LADO)):
        vazios = [el.VazioLaje(v.centro) for v in inteira.nervura.vazios if x0 < v.centro[0] < x1]
        cob.lajes.append(el.Laje(nome, tipo="Nervurada", contorno=[(x0, 0.0), (x1, 0.0), (x1, LADO), (x0, LADO)], espessura=0.25,
                                 nervura=el.NervuraLaje(inteira.nervura.forma, 0.04, 0.0, 0.0, vazios)))
    return proj, ed, cob, p5


def _dentro_do_pilar(s):
    nos = {n.id: n for n in s.nos}
    return [b for b in s.barras if b.tipo == "grelha_laje" and abs(nos[b.no_i].y - nos[b.no_j].y) < 1e-6 and
            1.85 - 1e-6 < min(nos[b.no_i].x, nos[b.no_j].x) and max(nos[b.no_i].x, nos[b.no_j].x) < 2.05 + 1e-6 and
            1.65 < nos[b.no_i].y < 2.25]


def test_uma_laje_so_atravessa():
    proj, ed, cob, _p5 = _caso(True)
    s = _gerar(proj, ed, cob)
    assert _laje_entre(s, (1.85, 1.95), (1.95, 1.95)) and _dentro_do_pilar(s)


def test_duas_lajes_param_nas_faces_e_ficam_apoiadas():
    proj, ed, cob, p5 = _duas_lajes()
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert _dentro_do_pilar(s) == []
    assert _vinculos_no_p5(s, p5)
    # nada fica solto: a flecha do peso próprio é de laje apoiada
    s = grelha.carregada(proj, ed, cob.id, 1, 0)
    r = ss.resolver_snapshot(s, "PP")
    assert max(abs(d[2]) for d in r.deslocamentos.values()) < 0.005
