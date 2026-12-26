"""Viga lançada pela face guarda o eixo no CG (pedido do Eng. Rodrigo, 22/11/2026 21h25 Cuiabá): «ao inserir uma viga
pela face como ponto de inserção, o eixo da viga deve se manter no CG e não no ponto de inserção; os pontos de
vinculação da viga também ficam no CG».

Oráculo (cálculo manual): polilinha (0;0) → (4;0) → (4;3), b = 0,20 m. «Face superior»: a linha é a face da esquerda e
a viga fica à direita; com excentricidade e (positiva para a esquerda) o CG fica a −b/2 + e da linha, na normal à
esquerda de cada trecho. No 1º trecho (sentido +x, esquerda = +y) o CG fica em y = −0,10 + e; no 2º (sentido +y,
esquerda = −x) em x = 4 + 0,10 − e; o vértice é o cruzamento das duas retas."""
import pytest

from estructo.geometria.solidos import faixa_viga
from estructo.modelo import elementos as el
from estructo.modelo.comandos_modelador import levar_eixo_ao_cg


@pytest.mark.parametrize("e", [0.0, 0.05])
def test_viga_pela_face_superior_guarda_o_eixo_no_cg(e):
    v = el.Viga(pontos=[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)], b=0.20, alinhamento="Face superior", excentricidade=e)
    faces = faixa_viga((0.0, 0.0), (4.0, 0.0), 0.20, "Face superior", e)
    levar_eixo_ao_cg(v)
    s = -0.10 + e
    esperado = [(0.0, s), (4.0 - s, s), (4.0 - s, 3.0)]
    assert v.alinhamento == "Eixo" and v.excentricidade == 0.0
    assert all(p == pytest.approx(q, abs=1e-12) for p, q in zip(v.pontos, esperado))
    # as faces do 1º trecho não se movem (mesmas retas y = constante)
    depois = faixa_viga(v.pontos[0], v.pontos[1], v.b, v.alinhamento, v.excentricidade)
    assert {round(p[1], 9) for p in depois} == {round(p[1], 9) for p in faces}


def test_viga_pelo_eixo_fica_como_esta():
    v = el.Viga(pontos=[(0.0, 0.0), (4.0, 0.0)], b=0.20)
    levar_eixo_ao_cg(v)
    assert v.pontos == [(0.0, 0.0), (4.0, 0.0)] and v.alinhamento == "Eixo"
