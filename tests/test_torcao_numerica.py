"""K.2e5a: constante de torção J de seção poligonal qualquer por integração numérica (função de tensão de Prandtl,
elementos finitos lineares na seção, MODELO-ANALITICO 4.2). Oráculos de livro, independentes do código:

- Timoshenko & Goodier, *Theory of Elasticity*, 3.ª ed., seção 109 (barra retangular), tabela de k1 em J = k1·a·b³
  (a o lado maior): a/b = 1 → 0,141 (0,1406 com mais algarismos); a/b = 2 → 0,229.
- Timoshenko & Goodier, 3.ª ed., cap. 10 (soluções elementares de torção, triângulo equilátero de lado a):
  J = a⁴·√3 / 80, solução exata.
- Seção circular: J = π·d⁴/32 (momento polar); o polígono regular inscrito de 96 lados fica abaixo do círculo; a conta
  à mão do polígono não é exata, então o teste só cobra o limite superior e a ordem de grandeza.
Tolerância de 0,5 % (a do método numérico, declarada aqui; não é tolerância de comparação com o TQS).
"""
import math

import pytest

from estructo.geometria import secoes as sec


def _girar(pontos, ang):
    c, s = math.cos(ang), math.sin(ang)
    return [(x * c - y * s, x * s + y * c) for x, y in pontos]


def test_quadrado_e_quadrado_girado():
    q = [(0.0, 0.0), (0.30, 0.0), (0.30, 0.30), (0.0, 0.30)]
    oraculo = 0.1406 * 0.30 ** 4
    assert sec.j_integracao_numerica(q) == pytest.approx(oraculo, rel=5e-3)
    assert sec.j_integracao_numerica(_girar(q, math.radians(45))) == pytest.approx(oraculo, rel=5e-3)
    assert sec.j_integracao_numerica(_girar(q, math.radians(17))) == pytest.approx(oraculo, rel=5e-3)


def test_retangulo_2_por_1_girado():
    r = _girar([(0.0, 0.0), (0.40, 0.0), (0.40, 0.20), (0.0, 0.20)], math.radians(30))
    assert sec.j_integracao_numerica(r) == pytest.approx(0.229 * 0.40 * 0.20 ** 3, rel=5e-3)


def test_triangulo_equilatero():
    a = 0.50
    t = [(0.0, 0.0), (a, 0.0), (a / 2, a * math.sqrt(3) / 2)]
    assert sec.j_integracao_numerica(t) == pytest.approx(a ** 4 * math.sqrt(3) / 80, rel=5e-3)
    assert sec.j_integracao_numerica(list(reversed(t))) == pytest.approx(a ** 4 * math.sqrt(3) / 80, rel=5e-3)


def test_poligono_quase_circular_abaixo_do_circulo():
    d = 0.40
    p = [(d / 2 * math.cos(2 * math.pi * k / 96), d / 2 * math.sin(2 * math.pi * k / 96)) for k in range(96)]
    j = sec.j_integracao_numerica(p)
    assert 0.99 * math.pi * d ** 4 / 32 < j < math.pi * d ** 4 / 32


def test_propriedades_poligono_com_lado_inclinado():
    """Antes None (K2-SECAO); agora J numérico e marcado como não aproximado por fórmula. A e inércias pelas fórmulas
    de Green, como no ortogonal: triângulo equilátero de lado 0,5 com centroide na origem, A = √3/4·a², Iy = Iz =
    √3·a⁴/96, Iyz = 0."""
    a = 0.50
    h = a * math.sqrt(3) / 2
    t = [(-a / 2, -h / 3), (a / 2, -h / 3), (0.0, 2 * h / 3)]
    pr = sec.propriedades_poligono(t)
    assert pr is not None and not pr.j_aproximado
    assert pr.area == pytest.approx(math.sqrt(3) / 4 * a * a, rel=1e-12)
    assert pr.iy == pytest.approx(math.sqrt(3) * a ** 4 / 96, rel=1e-12)
    assert pr.iz == pytest.approx(math.sqrt(3) * a ** 4 / 96, rel=1e-12)
    assert pr.j == pytest.approx(a ** 4 * math.sqrt(3) / 80, rel=5e-3)


def test_poligono_ortogonal_mantem_a_regra_dos_retangulos():
    """O L continua pela soma dos retângulos (MODELO-ANALITICO 4.2; trocar pelo numérico é decisão à parte, D-180)."""
    l_ = [(0.0, 0.0), (0.6, 0.0), (0.6, 0.2), (0.2, 0.2), (0.2, 0.6), (0.0, 0.6)]
    pr = sec.propriedades_poligono(l_)
    assert pr.j_aproximado
    assert pr.j == pytest.approx(min(sec.j_retangulo(0.6, 0.2) + sec.j_retangulo(0.2, 0.4),
                                     sec.j_retangulo(0.2, 0.6) + sec.j_retangulo(0.4, 0.2)), rel=1e-12)


def test_concavo_invariante_a_rotacao_e_ao_sentido():
    """L de abas 0,60 × 0,20 (côncavo): girado 17° e 40° e em sentido horário, o mesmo J (a 0,5 %). Sem oráculo de livro
    para o L exato; a soma dos retângulos (aproximação da especificação) fica acima do valor exato, que é menor que ela."""
    l_ = [(0.0, 0.0), (0.6, 0.0), (0.6, 0.2), (0.2, 0.2), (0.2, 0.6), (0.0, 0.6)]
    j17 = sec.j_integracao_numerica(_girar(l_, math.radians(17)))
    assert sec.j_integracao_numerica(_girar(l_, math.radians(40))) == pytest.approx(j17, rel=5e-3)
    assert sec.j_integracao_numerica(list(reversed(_girar(l_, math.radians(17))))) == pytest.approx(j17, rel=1e-9)


def test_lados_cruzados_recusados():
    with pytest.raises(sec.SecaoInvalida):
        sec.j_integracao_numerica([(0.0, 0.0), (2.0, 2.0), (2.0, 0.0), (0.0, 1.0)])


def test_j_guardado_por_poligono_igual_bit_a_bit(monkeypatch):
    """Desempenho do global (28/11/2026): o J do mesmo polígono volta guardado, idêntico à conta original (float.hex),
    sem refazer a malha; outro polígono ou outro número de triângulos refaz."""
    trapezio = [(0.0, 0.0), (0.50, 0.0), (0.40, 0.30), (0.10, 0.30)]
    sec._J_CALCULADOS.clear()
    original = sec._j_integracao_numerica(trapezio)
    contas = []
    conta_original = sec._j_integracao_numerica
    monkeypatch.setattr(sec, "_j_integracao_numerica", lambda v, t=4000: contas.append(t) or conta_original(v, t))
    assert sec.j_integracao_numerica(trapezio).hex() == original.hex()
    assert sec.j_integracao_numerica([list(q) for q in trapezio]).hex() == original.hex()   # lista ou tupla: mesma chave
    assert contas == [4000]
    sec.j_integracao_numerica(trapezio, triangulos=1000)
    sec.j_integracao_numerica([(x + 1.0, y) for x, y in trapezio])
    assert contas == [4000, 1000, 4000]
    with pytest.raises(sec.SecaoInvalida):                       # polígono inválido não fica guardado
        sec.j_integracao_numerica([(0.0, 0.0), (1.0, 0.0)])
    assert len(sec._J_CALCULADOS) == 3
