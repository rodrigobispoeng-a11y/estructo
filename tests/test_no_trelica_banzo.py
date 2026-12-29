"""MET.14d e MET.14e: nó de treliça com o banzo de duas cantoneiras ou dois U parafusado na chapa, e a força mínima de cálculo. Oráculos: método elástico do
grupo de parafusos e equilíbrio, à mão (D-3233)."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import ligacao_contravento as cv
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se

ACO = lm.Aco("ASTM A36", 250.0, 400.0)
L25 = se.secao('L 2.1/2" × 1/4"')
VIGA, PILAR = lt.Barra("Viga", se.secao("W 310 × 38,7"), ACO), lt.Barra("Pilar", se.secao("W 250 × 73,0"), ACO)


def _no(banzo: str, forcas=(60.0, -60.0), angulos=(45, -45), **campos) -> lt.Parametros:
    p = lt.sugerir(lt.TRELICA, None, lt.Barra("Banzo", se.secao(banzo), ACO), diagonais=[lt.Diagonal(lt.Barra(f"D{k}", L25, ACO), a) for k, a in enumerate(angulos, 1)])
    p.casos = {"A": tuple(forcas)}
    for k, v in campos.items():
        assert hasattr(p, k)
        setattr(p, k, v)
    return p


def _corte(r: lm.Resultado) -> list[float]:
    """kN por parafuso do banzo, nos dois planos de corte."""
    return [2 * f.corte for nome, f in r.casos[0].parafusos.items() if nome.startswith("Banzo-")]


def test_banzo_de_cantoneiras_leva_a_resultante_com_a_excentricidade():
    """±45° com +60 e −60 kN: a resultante corre no eixo do banzo, 60·√2 = 84,85 kN. São 3 parafusos a cada 50 mm, na linha a 40 mm da quina; o centro de
    gravidade de duas faixas (76,2 × 7,94 e 68,26 × 7,94 mm) fica a (38,1·605,0 + 3,97·542,0)/1147,0 = 21,97 mm. e = 18,03 mm, M = 1530 kN·mm e, nos de fora,
    1530/100 = 15,30 kN na transversal: √(28,28² + 15,30²) = 32,16 kN; no do meio, 28,28."""
    p = _no('L 3" × 5/16"')
    r = lm.calcular(lt.montar(p))
    assert (p.n_banzo, p.entre_furos, p.gabarito_banzo) == (3, 50.0, 40.0) and r.casos[0].fator == 1.0
    assert _corte(r) == pytest.approx([32.16, 28.28, 32.16], rel=0.015)


@pytest.mark.parametrize("banzo, filas, n", (('U 4" × 8,04', 0.0, 3), ('U 8" × 17,10', 110.0, 2)))
def test_banzo_de_u_reparte_por_igual(banzo, filas, n):
    """O grupo fica no eixo do banzo, por onde passa a resultante de 84,85 kN: cada parafuso leva a mesma parte."""
    p = _no(banzo)
    r = lm.calcular(lt.montar(p))
    corte = _corte(r)
    assert (p.gabarito_banzo, p.n_banzo) == (filas, n) and len(corte) == n * (2 if filas else 1)
    assert corte == pytest.approx([60 * math.sqrt(2) / len(corte)] * len(corte), rel=0.02)
    assert r.casos[0].reacoes.reshape(-1, 6)[:, :3].sum(axis=0) == pytest.approx([0.0, 0.0, -84.853], abs=0.02)


def test_pecas_do_banzo_no_lugar():
    """Costas a costas com a chapa no meio, o eixo da barra em x = 0 e a quina para trás; a chapa passa dos furos só a distância do furo à ponta."""
    for banzo in ('L 3" × 5/16"', 'U 6" × 12,20'):
        p = _no(banzo)
        s, g = p.pilar.secao, lt.montar(p)
        na_chapa = [q for q in g.pecas if q.barra == "Banzo" and abs(q.normal[1]) > 0.9]
        assert sorted(q.poligonos[0][0, 1] for q in na_chapa) == pytest.approx([-(p.t_chapa / 1000 + s.tw) / 2, (p.t_chapa / 1000 + s.tw) / 2])
        chapa = g.peca(lt.CHAPA_DE_NO).poligonos[0]
        fila = 0.040 - s.yg if s.forma == "L" else -0.0425
        assert chapa[:, 0].min() == pytest.approx(fila - p.ponta / 1000) and not g.soldas
        area = sum(q.t * float(np.ptp(q.poligonos[0] @ (np.cross(q.normal, lt.Z)))) for q in g.pecas if q.barra == "Banzo")
        assert area == pytest.approx(2 * s.area, rel=0.06)                                 # as linhas médias, sem a concordância nem a sobreposição nos cantos
        # o eixo da seção: Σ A·x = 0
        x = sum(q.t * float(np.ptp(q.poligonos[0] @ (np.cross(q.normal, lt.Z)))) * float(q.poligonos[0][:, 0].min() + q.poligonos[0][:, 0].max()) / 2
                for q in g.pecas if q.barra == "Banzo") / area
        assert x == pytest.approx(0.0, abs=0.001)


@pytest.mark.parametrize("banzo", ('L 2" × 1/4"', 'L 5" × 1/2"', 'U 3" × 6,10', 'U 12" × 30,80', "U 150 × 50 × 3,00", "U 100 × 50 × 3,00"))
def test_medidas_sugeridas_montam_e_cumprem_as_distancias(banzo):
    g = lt.montar(_no(banzo))
    lm.malhar(g)
    assert [(v.elemento, v.conferencia.titulo, v.conferencia.sd, v.conferencia.rd) for v in lm._disposicao(g) if not v.conferencia.ok] == []


@pytest.mark.parametrize("campos, motivo", (({"n_banzo": 1}, "dois parafusos por fila"),
                                            ({"gabarito_banzo": 72.0}, "borda")))
def test_banzo_que_nao_monta_diz_o_motivo(campos, motivo):
    with pytest.raises(lm.LigacaoInvalida, match=motivo):
        lm.malhar(lt.montar(_no('L 3" × 5/16"', **campos)))


def test_forca_minima_em_todos_os_tipos():
    """45 kN (NBR 8800, 6.1.5.2): vale a maior força entre os casos, por barra na treliça; o momento conta pelo binário nas mesas."""
    barras = lambda p: dict(lm.abaixo_do_minimo(lt.montar(p)))
    p = _no('L 3" × 5/16"', (30.0, -45.0))
    assert barras(p) == {"D1": pytest.approx(30.0)}
    p.casos["B"] = (-50.0, 10.0)
    assert barras(p) == {}
    cruz = cv.sugerir(lt.Parametros(tipo=lt.CRUZAMENTO), [lt.Diagonal(lt.Barra(f"D{k}", L25, ACO), a) for k, a in ((1, 45.0), (2, -45.0))])
    cruz.casos = {"A": (30.0, -45.0)}
    assert barras(cruz) == {"D1": pytest.approx(30.0)}
    volta = cv.sugerir(lt.Parametros(tipo=lt.CONTORNO, viga=VIGA, pilar=PILAR, contra=cv.Contravento(segunda=replace(VIGA, nome="V2"))), [lt.Diagonal(lt.Barra("D1", L25, ACO), 45.0)])
    volta.casos = {"A": (30.0,)}
    assert barras(volta)["D1"] == pytest.approx(30.0)
    l = lt.sugerir(lt.EMENDA_L, lt.Barra("Barra", se.secao('L 3" × 5/16"'), ACO))
    l.casos = {"A": (30.0,)}
    assert barras(l) == {"Barra": pytest.approx(30.0)}
    for tipo in (t for t in lt.TIPOS if t not in (*lt.COM_DIAGONAIS, lt.CRUZAMENTO, lt.CONTORNO, lt.EMENDA_L)):
        p = lt.sugerir(tipo, replace(PILAR, nome="Pilar de cima") if tipo == lt.EMENDA_PILAR else VIGA, PILAR)
        barra = (p.viga or p.pilar).nome
        for caso, f in (((20.0, 0.0, -30.0, 0.0, 0.0, 0.0), math.hypot(20, 30)), ((0.0, 0.0, -45.0, 0.0, 0.0, 0.0), None), ((0.0, 0.0, 0.0, 0.0, 20.0, 0.0), None)):
            p.casos = {"A": caso}
            assert barras(p) == ({barra: pytest.approx(f)} if f else {}), (tipo, caso)
