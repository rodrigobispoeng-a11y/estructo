"""Pedido de 10/11/2026 00h16: a viga poligonal tinha sobras (pontas em X) e entalhe nos vértices. As faixas dos
trechos passam a se encontrar em esquadria. Oráculos à mão:

- viga em L (0;0) → (4;0) → (4;3), b = 0,20, pelo eixo: as faces de fora se encontram em (4,1; −0,1) e as de dentro
  em (3,9; 0,1); o contorno desenhado é o hexágono (0;−0,1) (4,1;−0,1) (4,1;3) (3,9;3) (3,9;0,1) (0;0,1),
  área 0,2 × (4 + 3) = 1,40 m²;
- em esquadria, a área da viga é sempre comprimento do eixo × b (cada vértice troca um triângulo por outro igual):
  zigue-zague (0;0) → (4;1) → (5;−1) → (8;1), b = 0,14: área = 0,14 × (√17 + √5 + √13)."""
import math

import pytest

from estructo.geometria import poligonos as pg
from estructo.geometria.solidos import faixas_da_polilinha
from estructo.planta import acabamento_dos_encontros


def _area(contornos):
    return sum(abs(pg.area_assinada(c)) for c in contornos)


def test_l_em_esquadria():
    faixas = faixas_da_polilinha([(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)], 0.20)
    assert len(faixas) == 2
    assert any(math.dist(p, (4.1, -0.1)) < 1e-9 for p in faixas[0])
    assert any(math.dist(p, (3.9, 0.1)) < 1e-9 for p in faixas[0])
    assert _area(faixas) == pytest.approx(1.40)
    contorno = acabamento_dos_encontros([("V1", ((0.0, 0.0), (4.0, 0.0), (4.0, 3.0)), faixas, (-0.5, 0.0))])["V1"]
    assert len(contorno) == 1 and _area(contorno) == pytest.approx(1.40, abs=1e-6)
    esperado = {(0.0, -0.1), (4.1, -0.1), (4.1, 3.0), (3.9, 3.0), (3.9, 0.1), (0.0, 0.1)}
    assert {(round(x, 6), round(y, 6)) for x, y in contorno[0]} == esperado


def test_zigue_zague_sem_sobra_nem_entalhe():
    eixo = ((0.0, 0.0), (4.0, 1.0), (5.0, -1.0), (8.0, 1.0))
    faixas = faixas_da_polilinha(eixo, 0.14)
    esperado = 0.14 * (math.sqrt(17) + math.sqrt(5) + math.sqrt(13))
    assert _area(faixas) == pytest.approx(esperado)
    contorno = acabamento_dos_encontros([("V12", eixo, faixas, (-0.4, 0.0))])["V12"]
    assert len(contorno) == 1 and _area(contorno) == pytest.approx(esperado, abs=1e-5)


def test_trecho_reto_e_alinhamento_pela_face():
    # continuação em linha reta: o vértice não muda nada; pela face superior a viga fica à direita do eixo
    faixas = faixas_da_polilinha([(0.0, 0.0), (2.0, 0.0), (5.0, 0.0)], 0.2, "Face superior")
    assert _area(faixas) == pytest.approx(1.0)
    assert all(-0.2 - 1e-9 <= y <= 1e-9 for f in faixas for _, y in f)


def test_no_3d_os_trechos_em_esquadria_nao_se_esticam():
    """Os prismas dos trechos da mesma viga, já em esquadria, ficam como estão (área total 1,40 m², sem sobra)."""
    from estructo.geometria.encontros import recortar_encontros
    from estructo.geometria.solidos import Prisma
    faixas = faixas_da_polilinha([(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)], 0.20)
    prismas = [Prisma(f"V:p:1:{k}", "V", "Viga", "p", 1, f, (), -0.5, 0.0) for k, f in enumerate(faixas, start=1)]
    r = recortar_encontros(prismas)["V"]
    assert _area([x.contorno for x in r]) == pytest.approx(1.40, abs=1e-6)
    xs = [p[0] for x in r for p in x.contorno]
    ys = [p[1] for x in r for p in x.contorno]
    assert max(xs) == pytest.approx(4.1) and min(ys) == pytest.approx(-0.1)     # nada além das faces de fora
