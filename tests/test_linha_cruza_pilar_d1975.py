"""D-1975 (11/12/2026, OBRA-9, Superior, P26 circular de 40 cm; superelemento FOR0004MSE.GRE do TQS V22).

Com o critério `grelha_laje_no_pilar_antes_da_viga` (D-1972), a linha de laje que chega à face do pilar e, do outro
lado dele, encontra o eixo de uma viga FORA do pilar, a menos de meia largura da face de saída, atravessa o pilar
(face ligada ao centroide, sem a mola G11), quando a viga fica do lado de coordenada MENOR; com a viga do lado de
coordenada maior a linha para na face com o G11 (nós 71 e 45 do TQS).

Caso: o quadrado 6 × 6 da D-1972 (V1 a V4 de 20 cm nos eixos y = 0, y = 6, x = 0, x = 6; malha de 0,35 m, linha
x = 3,15), com o P5 40 × 20 deslocado para (3; 0,15), ocupando y de 0,05 a 0,25 (o eixo da V1, y = 0, a 0,05 da face
de saída, menos que b/2 = 0,10), e um P6 40 × 20 em (3; 5,85), de 5,75 a 5,95 (o eixo da V2 a 0,05 além da face y = 5,95).

Oráculos (à mão, geometria):
- linha x = 3,15 vinda da laje por +y: face y = 0,25 do P5; saída y = 0,05; viga V1 0,05 além (≤ 0,10, lado de y
  menor) ⇒ atravessa: o nó da face não tem vínculo G11;
- a mesma linha vinda por −y: face y = 5,75 do P6; saída y = 5,95; V2 0,05 além, lado de y maior ⇒ G11 na face;
- sem o critério, G11 nas duas faces.
"""
import pytest

from estructo.analitico import grelha
from tests.test_vi_ligacao_p1_d1972 import _caso
from estructo.modelo import elementos as el

pytestmark = pytest.mark.usefixtures("malha_no_pilar_antes_d2367")   # D-2367: oráculo da regra anterior


def _grelha(regra):
    proj, ed, piso = _caso(regra)
    p5 = next(p for p in ed.pilares if p.nome == "P5")
    p5.y = 0.15
    el.sincronizar_lances(ed, p5)
    p6 = el.Pilar("P6", x=3.0, y=5.85, nasce_pavimento_id=p5.nasce_pavimento_id,
                  morre_pavimento_id=p5.morre_pavimento_id)
    el.converter_pilar_antigo(ed, p6)
    el.sincronizar_lances(ed, p6)
    for lc in p6.lances:
        lc.b, lc.h = 0.40, 0.20
    ed.pilares.append(p6)
    pav, oc, nv = next(k for k in grelha.grelhas_da_transferencia(ed) if k[0] == piso.id)
    g = grelha.gerar(proj, ed, pav, oc, nv)
    return g, {n.id: n for n in g.nos}


def _g11_em(g, nos, x, y):
    no = [n for n in nos.values() if abs(n.x - x) < 1e-5 and abs(n.y - y) < 1e-5]
    assert no, f"sem nó em ({x}; {y})"
    return any(v.no in {n.id for n in no} and v.origem[0].motivo == "apoio_laje_grelha" for v in g.vinculos)


def test_viga_do_lado_menor_a_linha_atravessa_o_pilar():
    g, nos = _grelha(1.0)
    assert not _g11_em(g, nos, 3.15, 0.25)
    assert _g11_em(g, nos, 3.15, 5.75)


def test_sem_o_criterio_g11_nas_duas_faces():
    g, nos = _grelha(0.0)
    assert _g11_em(g, nos, 3.15, 0.25)
    assert _g11_em(g, nos, 3.15, 5.75)

