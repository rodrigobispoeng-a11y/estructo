"""MET.14c: nó de treliça com chapa. Oráculos: método elástico do grupo de parafusos à mão, equilíbrio e o caso resolvido no CYPE Connect (D-3057)."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se

S275, S355 = lm.Aco("S275", 275.0, 430.0), lm.Aco("S355", 355.0, 490.0)
PILAR = lt.Barra("Pilar", se.secao_i(0.190, 0.200, 0.0065, 0.010, 0.018), S275)
L70 = se.secao_l(0.070, 0.070, 0.005)


def _no(angulos, forcas, **campos) -> lt.Parametros:
    p = lt.Parametros(tipo=lt.TRELICA, pilar=PILAR, aco_chapa=S275, t_chapa=10.0, altura_chapa=185.0, solda_alma=4.0, fw=427.62, no_x=95.0, folga=10.0,
                      furos=lt.Furacao(12.0, "6.8", 2.0), casos={"A": tuple(forcas)},
                      diagonais=[lt.Diagonal(lt.Barra(f"D{k + 1}", L70, S355), a, 3, 37.5) for k, a in enumerate(angulos)])
    for k, v in campos.items():
        assert hasattr(p, k)
        setattr(p, k, v)
    return p


@pytest.fixture(scope="module")
def calibracao() -> lm.Resultado:
    """Barras de 2 L 70 × 5 com 3 M12: D1 com 60 kN e furos a cada 50 mm, D2 com −30 kN. Os ângulos saem das forças do relatório."""
    return lm.calcular(lt.montar(_no((34.5, 0.0), (60.0, -30.0))))


def test_parafusos_como_no_cype(calibracao):
    """Força por parafuso no relatório: 22,50, 19,93 e 22,24 kN. A tração de cada um lá fica abaixo de 5 kN."""
    b = calibracao.casos[0].parafusos
    corte = [2 * b[f"D1-{k}"].corte for k in (1, 2, 3)]
    assert calibracao.casos[0].fator == 1.0 and corte == pytest.approx([22.50, 19.93, 22.24], rel=0.03)
    assert max(x.tracao for x in b.values()) < 6.0
    assert max(v.conferencia.sd for v in calibracao.verificacoes if v.elemento == "D1 aba na chapa, esq." and v.conferencia.titulo == "Deformação da chapa") < 0.2


def test_corte_pelo_metodo_elastico(calibracao):
    """A linha dos furos fica a 37,5 − 18,97 = 18,5 mm do eixo: o momento N·e reparte-se nos dois parafusos de fora, com braço de 100 mm."""
    e = 37.5 - 1000 * L70.yg
    for barra, n in (("D1", 60.0), ("D2", 30.0)):
        fora = math.hypot(n / 3, n * e / 100)
        b = calibracao.casos[0].parafusos
        assert [2 * b[f"{barra}-{k}"].corte for k in (1, 2, 3)] == pytest.approx([fora, n / 3, fora], rel=0.01)


def test_equilibrio(calibracao):
    a = math.radians(34.5)
    r = calibracao.casos[0].reacoes.reshape(-1, 6)[:, :3].sum(axis=0)
    assert r == pytest.approx([-(60 * math.cos(a) - 30), 0.0, -60 * math.sin(a)], abs=0.02)


def test_solda_leva_a_resultante_dos_dois_lados():
    """±45° com 40 kN de tração: só sobra a resultante horizontal, 40·√2 = 56,6 kN, dividida por 2 cordões de 185 mm: 7,64 kN em 50 mm se fosse uniforme. A mesa
    flexível do pilar concentra a força no meio, atrás da alma, e nos cantos da chapa, mas a direção é a perpendicular ao cordão."""
    r = lm.calcular(lt.montar(_no((45.0, -45.0), (40.0, 40.0))))
    s = [r.casos[0].soldas[f"{lt.CHAPA_DE_NO}, {k}"] for k in ("esquerda", "direita")]
    assert s[0].forca == pytest.approx(s[1].forca, rel=1e-3) and 7.64 < s[0].forca < 2 * 7.64 and s[0].teta > 60
    b = r.casos[0].parafusos
    assert [b[f"D1-{k}"].corte for k in (1, 2, 3)] == pytest.approx([b[f"D2-{k}"].corte for k in (1, 2, 3)], rel=0.03)


def test_barras_nao_se_tocam_e_ficam_na_chapa():
    p = _no((55.0, 20.0, -10.0, -60.0), (10.0,) * 4, folga=12.0)
    barras = lt._barras_na_chapa(p, 0.095)
    c = [q.contorno(q.livre) for q in barras]
    assert min(c[i].distance(c[j]) for i in range(4) for j in range(i)) > 0.012 - 1e-6 and min(q.contorno().bounds[0] for q in barras) > 0.095 + 0.012 - 1e-6
    g = lt.montar(p)
    chapa = g.peca(lt.CHAPA_DE_NO).poligonos[0]
    assert len(g.parafusos) == 12 and np.ptp(chapa[np.abs(chapa[:, 0] - 0.095) < 1e-9, 2]) == pytest.approx(0.185, abs=1e-3)
    lm.malhar(g)


@pytest.mark.parametrize("campos, motivo", (
    ({"diagonais": []}, "não tem barras"), ({"diagonais": [lt.Diagonal(lt.Barra("D1", PILAR.secao, S275), 0)]}, "cantoneira, perfil U ou tubo"),
    ({"diagonais": [lt.Diagonal(lt.Barra("D1", L70, S355), 88)]}, "85"), ({"diagonais": [lt.Diagonal(lt.Barra("D1", L70, S355), 0)] * 2}, "mesmo nome"),
    ({"diagonais": [lt.Diagonal(lt.Barra(n, L70, S355), 10) for n in "ab"]}, "não cabe"),
    ({"diagonais": [lt.Diagonal(lt.Barra("D1", L70, S355), 0, 1)]}, "dois parafusos"), ({"diagonais": [lt.Diagonal(lt.Barra("D1", L70, S355), 78)]}, "diminua o ângulo"), ({"ponta": 5.0}, "encosta na borda")))
def test_no_que_nao_monta_diz_o_motivo(campos, motivo):
    with pytest.raises(lm.LigacaoInvalida, match=motivo):
        lm.malhar(lt.montar(_no((30.0,), (10.0,), **campos)))


@pytest.mark.parametrize("perfil", ('L 1.3/4" × 3/16"', 'L 2" × 1/4"', 'L 3" × 5/16"', 'L 5" × 1/2"'))
def test_medidas_sugeridas_montam_e_cumprem_as_distancias(perfil):
    p = lt.sugerir(lt.TRELICA, None, PILAR, diagonais=[lt.Diagonal(lt.Barra(f"D{a}", se.secao(perfil), S275), a) for a in (45, -45)])
    p.casos = {"A": (10.0, 10.0)}
    g = lt.montar(p)
    lm.malhar(g)
    assert all(v.conferencia.ok for v in lm._disposicao(g)), [(v.elemento, v.conferencia.titulo, v.conferencia.sd, v.conferencia.rd) for v in lm._disposicao(g) if not v.conferencia.ok]
