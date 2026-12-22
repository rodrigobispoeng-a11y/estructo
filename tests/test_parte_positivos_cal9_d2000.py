"""CAL.9 (calibração do detalhamento contra o TQS, 11/12/2026): parte dos positivos corrida pelo apoio interno quando a
quantidade muda entre os vãos.

Achado na OBRA-3 R02 (V118): 4 ø10 que vão aos apoios num vão e 2 ø10 no vizinho; o TQS corre 2 ø10 pelo apoio
interno e as outras 2 do vão maior param nele. Depois da CAL.7 (D-1828, só quantidades iguais) o Estructo parava as
duas peças 10φ além de cada face. D-2000: as n = menor quantidade viram uma barra só pelo apoio; as que sobram na peça
maior ficam como estavam.

Oráculos à mão, barras montadas no teste (viga de 20 cm com pilares de 20 cm nos centros 0, 4 e 8 m; P2 de 3,90 a
4,10 m; ø10; 10φ = 0,10 m; ponta extrema a −0,075 e 8,075 m com gancho de 12 cm):
- vão 1: 4 ø10 de −0,075 a 4,00 m (3,90 + 10φ), gancho 12 à esquerda: reto 407,5 cm, C = ⌈407,5 + 12⌉ = 420 cm;
- vão 2: 2 ø10 de 4,00 (4,10 − 10φ) a 8,075 m, gancho 12 à direita: C = 420 cm.
Com o critério: 2 ø10 de −0,075 a 8,075 m, reto 815 cm, ganchos 12 e 12, C = 839 cm; ficam 2 ø10 do vão 1 de
−0,075 a 4,00 m (C = 420). Comprimento total de barras: antes 4·420 + 2·420 = 2 520 cm; depois 2·839 + 2·420 =
2 518 cm (o apoio de 20 cm é igual a 20φ: a sobreposição das pontas some, sobram os arredondamentos).
Em cada seção passam as mesmas barras de antes: 4 no vão 1, 2 no vão 2 e, no P2, as 4 que chegavam pela esquerda
(2 corridas + 2 que param 10φ além da face) e as 2 que chegavam pela direita (as corridas).
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.vigas import armacao as am

from test_vigas_v6_armacao import _viga

VIGA = _viga([0.0, 4.0, 8.0])


def _pos(v: int, qtd: int, s0: float, s1: float, ge: float, gd: float, mrd: float, phi: float = 10.0,
         papel: str = am.PRINCIPAL) -> am.BarraViga:
    desc = f"positivo do vão {v} (até os apoios)" if papel == am.PRINCIPAL else "porta-estribos (sem positivo)"
    return am.BarraViga(am.INFERIOR, qtd, phi, s0, s1, ge, gd, desc, mrd, papel)


def _rodar(viga, barras, emendados=frozenset()):
    barras, comp = list(barras), []
    am._juntar_parte_positivos(barras, viga.vaos, list(barras), set(emendados), viga, comp)
    return barras, comp


def _metros(barras) -> float:
    return sum(b.qtd * b.comprimento for b in barras)


def test_oraculos_a_mao():
    assert math.ceil(407.5 + 12) == 420
    assert math.ceil(815.0 + 24) == 839
    assert 4 * 420 + 2 * 420 == 2520 and 2 * 839 + 2 * 420 == 2518


def test_quatro_e_duas_correm_duas_pelo_apoio():
    b1 = _pos(1, 4, -0.075, 4.00, 12, 0.0, 9.0)
    b2 = _pos(2, 2, 4.00, 8.075, 0.0, 12, 7.0)
    barras, comp = _rodar(VIGA, [b1, b2])
    junta, resto = sorted(barras, key=lambda b: -b.s1)
    assert (junta.qtd, junta.phi, junta.papel) == (2, 10.0, am.PRINCIPAL)
    assert (junta.s0, junta.s1, junta.gancho_e, junta.gancho_d) == (-0.075, 8.075, 12, 12)
    assert junta.reto == pytest.approx(815.0) and junta.comprimento == 839
    assert junta.mrd_barra == 7.0                                  # o menor MRd por barra das duas peças
    assert resto == replace(b1, qtd=2)                             # as que sobram, como estavam
    assert resto.comprimento == 420
    assert _metros([b1, b2]) == 2520 and _metros(barras) == 2518
    assert junta.descricao == "positivo dos vãos 1 e 2 (parte corrida pelo P2)"
    assert any("D-2000" in c[2] for c in comp)


def test_mais_barras_a_direita_sobram_a_direita():
    b1 = _pos(1, 2, -0.075, 4.00, 12, 0.0, 7.0)
    b2 = _pos(2, 4, 4.00, 8.075, 0.0, 12, 9.0)
    barras, _ = _rodar(VIGA, [b1, b2])
    junta, resto = sorted(barras, key=lambda b: b.s0)[0], sorted(barras, key=lambda b: b.s0)[1]
    assert (junta.qtd, junta.s0, junta.s1) == (2, -0.075, 8.075)
    assert resto == replace(b2, qtd=2)


def test_tres_vaos_quatro_duas_quatro():
    """Vãos de 4 m (centros 0, 4, 8, 12): 4/2/4 ø10. A junta segue como a peça da esquerda no P3: 2 ø10 de −0,075 a
    12,075 m (reto 1 215 cm + 24 = 1 239 cm > 1 200) não cabe; fica a junta dos vãos 1 e 2 e o vão 3 inteiro."""
    viga = _viga([0.0, 4.0, 8.0, 12.0])
    b1 = _pos(1, 4, -0.075, 4.00, 12, 0.0, 9.0)
    b2 = _pos(2, 2, 4.00, 8.00, 0.0, 0.0, 7.0)
    b3 = _pos(3, 4, 8.00, 12.075, 0.0, 12, 9.0)
    barras, _ = _rodar(viga, [b1, b2, b3])
    assert sorted((b.qtd, b.s0, b.s1) for b in barras) == [(2, -0.075, 4.00), (2, -0.075, 8.00), (4, 8.00, 12.075)]
    # com vãos de 3 m cabe tudo: 2 ø10 de −0,075 a 9,075 m (reto 915 + 24 = 939 cm) e as que sobram nos vãos 1 e 3
    viga = _viga([0.0, 3.0, 6.0, 9.0])
    b1 = _pos(1, 4, -0.075, 3.00, 12, 0.0, 9.0)
    b2 = _pos(2, 2, 3.00, 6.00, 0.0, 0.0, 7.0)
    b3 = _pos(3, 4, 6.00, 9.075, 0.0, 12, 9.0)
    barras, _ = _rodar(viga, [b1, b2, b3])
    assert sorted((b.qtd, b.s0, b.s1) for b in barras) == [(2, -0.075, 3.00), (2, -0.075, 9.075), (2, 6.00, 9.075)]
    (junta,) = [b for b in barras if b.s1 - b.s0 > 9]
    assert junta.comprimento == 939


@pytest.mark.parametrize("caso", ["bitola", "iguais", "12m", "so_porta", "emenda"])
def test_casos_que_nao_juntam(caso):
    viga = VIGA
    b1 = _pos(1, 4, -0.075, 4.00, 12, 0.0, 9.0)
    b2 = _pos(2, 2, 4.00, 8.075, 0.0, 12, 7.0)
    emendados = set()
    if caso == "bitola":
        b2 = replace(b2, phi=12.5)
    elif caso == "iguais":                                      # quantidades iguais são da CAL.7 (D-1828)
        b2 = replace(b2, qtd=4)
    elif caso == "12m":                                         # centros 0, 6, 12: reto 1 215 + 24 > 1 200 cm
        viga = _viga([0.0, 6.0, 12.0])
        b1 = _pos(1, 4, -0.075, 6.00, 12, 0.0, 9.0)
        b2 = _pos(2, 2, 6.00, 12.075, 0.0, 12, 7.0)
    elif caso == "so_porta":                                    # dois porta-estribos não viram positivo
        b1, b2 = replace(b1, papel=am.PORTA), replace(b2, papel=am.PORTA)
    elif caso == "emenda":                                      # o apoio já tem a emenda da D-1829
        emendados = {id(viga.apoios[1])}
    barras, comp = _rodar(viga, [b1, b2], emendados)
    assert barras == [b1, b2] and comp == []


@pytest.mark.parametrize("mudanca", [{"secoes": ((-0.1, 0.20, 0.50), (4.0, 0.20, 0.40))},     # h 50 → 40
                                     {"desniveis": ((-0.1, 0.0), (4.0, 0.10))}])               # topo 10 cm abaixo
def test_fundo_diferente_nao_junta(mudanca):
    viga = replace(VIGA, **mudanca)
    b1 = _pos(1, 4, -0.075, 4.00, 12, 0.0, 9.0)
    b2 = _pos(2, 2, 4.00, 8.075, 0.0, 12, 7.0)
    barras, _ = _rodar(viga, [b1, b2])
    assert barras == [b1, b2]


def test_criterio_no_catalogo_e_no_processamento():
    from estructo import criterios as cr
    assert cr.valor_efetivo("vigas_juntar_parte_positivos", (), "NBR 6118:2023").valor is True
    import inspect
    from estructo.vigas import processamento as vpr
    assert "juntar_parte_positivos=bool(v(\"vigas_juntar_parte_positivos\"))" in inspect.getsource(vpr)
    assert am.ParametrosArmacao().juntar_parte_positivos is False
