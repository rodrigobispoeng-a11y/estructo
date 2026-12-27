"""D-3131 (VI.11f4h): o lance tracionado com 2 vezes o As do equilíbrio e com momento mínimo, como o TQS Pilar.

Oráculos: (1) equilíbrio à mão do tirante e da flexo-tração com a seção toda tracionada; (2) o «ASnec» do TQS V26 na
rodada dos 15 pilares 19 × 30 da `tools/sonda_pilar_tracionado_tqs.py`, com 5 % de tolerância."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from estructo.concreto.secao.geometria import SecaoConcreto
from estructo.concreto.secao.materiais import Concreto
from estructo.pilares.arranjos import ArranjoRetangular, _primeira_falha_de_secao
from estructo.pilares.as_necessario import secao_escalada
from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios
from estructo.pilares.secoes_lance import ENVOLTORIA_MINIMA, TOPO, SecaoLance, verificar_secoes_lance
from estructo.pilares.tracao import momento_minimo_na_tracao, secoes_na_tracao

FYD = 50.0 / 1.15          # kN/cm²
B, H, C, PHI_T, PHI = 0.19, 0.30, 0.03, 5.0, 16.0


def _secao():
    barras = ArranjoRetangular(2, 2, PHI).barras(B, H, cobrimento=C, estribo_mm=PHI_T)
    return SecaoConcreto.retangular(Concreto(30.0), B, H, barras=barras)


def _as_nec(secoes) -> float:
    """cm²: o menor As (as quatro barras escaladas) com que todas as `secoes` passam, por bisseção."""
    sec, lo, hi = _secao(), 0.08, 3.0
    while hi - lo > 1e-4:
        f = 0.5 * (lo + hi)
        lo, hi = (lo, f) if _primeira_falha_de_secao(secao_escalada(sec, f), secoes) is None else (f, hi)
    return hi * sec.area_aco * 1e4


def test_tirante_a_mao():
    # sem momento, As = |Nd|/fyd = 120/43,48 = 2,76 cm² no equilíbrio, e o dobro com o fator 2
    assert _as_nec([SecaoLance("c", TOPO, -120.0, 0.0, 0.0, "1ª ordem")]) == pytest.approx(120.0 / FYD, rel=2e-3)
    assert _as_nec([SecaoLance("c", TOPO, -120.0, 0.0, 0.0, "1ª ordem", fator_as=2.0)]) == pytest.approx(240.0 / FYD, rel=2e-3)


def test_flexo_tracao_com_a_secao_toda_tracionada_a_mao():
    # barras a ±z/2, z = 30 − 2·(3 + 0,5 + 0,8) = 21,4 cm; e = 0,9/120 = 0,75 cm: a face mais tracionada em
    # fyd dá As/2·fyd = Nd/2 + Md/z, ou As = (120 + 2·90/21,4)/43,48 = 2,95 cm²; com o fator 2, 5,91 cm². O concreto não
    # trabalha: a outra face fica a 0,87·fyd (1,8 ‰) e, com 10 ‰ na primeira, a borda a 4,3 cm dela ainda está tracionada
    z = 100 * H - 2 * (100 * C + 0.1 * PHI_T + 0.05 * PHI)
    a = (120.0 + 2 * 90.0 / z) / FYD
    assert a == pytest.approx(2.95, abs=0.005)
    assert _as_nec([SecaoLance("c", TOPO, -120.0, 0.9, 0.0, "1ª ordem")]) == pytest.approx(a, rel=5e-3)
    assert _as_nec([SecaoLance("c", TOPO, -120.0, 0.9, 0.0, "1ª ordem", fator_as=2.0)]) == pytest.approx(2 * a, rel=5e-3)


def test_momento_minimo_a_mao():
    # h = 19 cm e ℓe = 3,0 m: λ = 3·√12/0,19 = 54,7 > 35. e = 1,5 + 0,03·19 = 2,07 cm; e2 = 300²/10 · 0,005/19 = 2,368 cm;
    # 43 kN · 4,438 cm = 1,909 kN·m. Com ℓe = 1,5 m (λ = 27) fica só a e_mín: 0,890 kN·m
    assert momento_minimo_na_tracao(-43.0, 0.19, 3.0, (0.015, 0.03)) == pytest.approx(1.909, abs=1e-3)
    assert momento_minimo_na_tracao(-43.0, 0.19, 1.5, (0.015, 0.03)) == pytest.approx(0.890, abs=1e-3)


def test_so_a_tracao_muda():
    lance = SimpleNamespace(secao=_secao(), le_x=3.0, le_y=3.0)
    comp, trac = SecaoLance("a", TOPO, 80.0, 5.0, 0.0, "1ª ordem"), SecaoLance("b", TOPO, -43.0, 5.0, 1.0, "1ª ordem")
    assert secoes_na_tracao([comp, trac], lance, 1.0, (0.015, 0.03)) == (comp, trac)
    ss = secoes_na_tracao([comp, trac], lance, 2.0, (0.015, 0.03))
    assert ss[0] is comp and ss[1].fator_as == 2.0 and (ss[1].mx, ss[1].my) == (5.0, 1.0)
    minimas = ss[2:]
    assert len(minimas) == 4 and {s.estacao for s in minimas} == {ENVOLTORIA_MINIMA}
    # My (em torno de y) trabalha com os 19 cm; Mx, com os 30: λ = 34,6 ≤ 35, só 1,5 + 0,03·30 = 2,4 cm
    assert max(s.my for s in minimas) == pytest.approx(1.909, abs=1e-3)
    assert max(s.mx for s in minimas) == pytest.approx(43.0 * 0.024, abs=1e-6)
    # as duas verificações (a da busca do arranjo e a do relatório) aplicam o mesmo fator
    sec = _secao()
    assert _primeira_falha_de_secao(secao_escalada(sec, 0.4), [ss[1]]) is not None
    assert not verificar_secoes_lance(secao_escalada(sec, 0.4), [ss[1]]).ok
    assert verificar_secoes_lance(secao_escalada(sec, 0.4), [trac]).ok


def test_criterio():
    assert OpcoesPilar().kw_tracao() == {} and OpcoesPilar().fator_as_tracao == 1.0
    assert opcoes_dos_criterios().kw_lance()["fator_as_tracao"] == 2.0


# «ASnec» (cm²) do TQS V26.8 na rodada, pela numeração dos casos, na primeira distribuição de barras de cada lance
ASNEC_TQS = {1: 2.54, 2: 4.45, 3: 3.49, 4: 2.54, 5: 4.47, 6: 4.73, 7: 7.42, 8: 5.35, 9: 16.26, 10: 9.36, 12: 3.41, 13: 6.14,
             14: 13.33, 15: 13.34}


def test_rodada_do_tqs():
    from estructo import execucao_global as eg
    from estructo.pilares.as_necessario import as_necessario
    from tools.sonda_pilar_tracionado_tqs import CASOS, projeto
    from tools.validar_obra import GRUPOS

    proj = projeto()
    ed = proj.edificios[0]
    pilares = eg.executar(proj, ed, GRUPOS).pilares
    nomes = {p.id: p.nome for p in ed.pilares}
    nosso = {int(nomes[k[0]][1:]): as_necessario(r.escolha).as_nec * 1e4 for k, r in pilares.resultados.items()}
    assert len(CASOS) == 15
    assert {k: nosso[k] for k in ASNEC_TQS} == pytest.approx(ASNEC_TQS, rel=0.05)
