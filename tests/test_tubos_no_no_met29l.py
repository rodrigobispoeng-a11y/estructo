"""MET.29l: tubos rasgados e soldados na chapa do nó de treliça (D-3520). Oráculos: contas à mão com a NBR 8800:2024, equilíbrio e, no tubo redondo, os
números já conferidos em `test_chapa_de_no_met22b4`."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import parede_do_tubo as pt
from estructo.aco import secoes as se

A36 = lm.Aco("ASTM A36", 250.0, 400.0)
PILAR = lt.Barra("Pilar", se.secao("W 200 × 46,1"), A36)
REDONDO = se.secao_tubo_circular(0.0889, 0.004)
TQ, TR = se.secao("TQ 90 × 3,00"), se.secao("TR 120 × 60 × 3,00")


def _no(angulos, forcas, secao=REDONDO, vira=False, **campos) -> lt.Parametros:
    p = lt.Parametros(tipo=lt.TRELICA, pilar=PILAR, aco_chapa=A36, t_chapa=10.0, altura_chapa=300.0, solda_alma=5.0 / 2 ** 0.5, no_x=101.5, folga=15.0, cobre=100.0,
                      casos={"A": tuple(forcas)},
                      diagonais=[lt.Diagonal(lt.Barra(f"D{k + 1}", secao, A36), a, pecas=1, vira=vira) for k, a in enumerate(angulos)])
    for k, v in campos.items():
        assert hasattr(p, k)
        setattr(p, k, v)
    return p


def _da(r: lm.Resultado, titulo: str, barra: str = "D1"):
    return [v.conferencia for v in r.verificacoes if v.conferencia.titulo == titulo and (v.elemento.startswith(barra) or v.elemento == lt.CHAPA_DE_NO)]


@pytest.fixture(scope="module")
def redondo() -> lm.Resultado:
    return lm.calcular(lt.montar(_no((45.0, -45.0), (80.0, -60.0))))


# --- as resistências pela norma ------------------------------------------------------------------------------------------
def test_tubo_redondo_pela_norma(redondo):
    """88,9 × 4,0 com 100 mm soldados na chapa de 10 mm, tudo A36: parede 4·100·4·0,6·250/1,1 = 218,2 kN; ec = 88,9/π = 28,3, Ct = 0,8398 e
    An = 1066,9 − 2·4·13 = 962,9 mm², que dão 239,6 kN; rasgamento da chapa (0,6·250·2000 + 400·889)/1,35 = 485,6 kN, que governa sobre a ruptura do trecho cisalhado."""
    parede, = _da(redondo, "Parede do tubo junto da solda")
    secao, = _da(redondo, "Seção rasgada do tubo")
    chapa, = _da(redondo, "Rasgamento da chapa junto do tubo")
    assert (parede.sd, secao.sd, chapa.sd) == (80.0, 80.0, 80.0)
    assert parede.rd == pytest.approx(4 * 100 * 4 * 0.6 * 250 / 1.1 / 1000, rel=1e-6)
    an, ct = math.pi * 84.9 * 4 - 2 * 4 * 13, (1 + (88.9 / math.pi / 100) ** 3.2) ** -10
    assert ct == pytest.approx(0.8398, abs=5e-4) and secao.rd == pytest.approx(ct * an * 400 / 1.35 / 1000, rel=1e-4) == pytest.approx(239.6, abs=0.1)
    assert chapa.rd == pytest.approx(min(0.6 * 400 * 2000 + 400 * 889, 0.6 * 250 * 2000 + 400 * 889) / 1.35 / 1000, rel=1e-4)


def test_barra_comprimida_nao_rompe_a_secao_liquida(redondo):
    assert [c.sd for c in _da(redondo, "Parede do tubo junto da solda", "D2")] == [60.0]
    assert not [v for v in redondo.verificacoes if v.elemento.startswith("D2") and v.conferencia.titulo == "Seção rasgada do tubo"]


@pytest.mark.parametrize("vira, ec, largura", ((False, 25.0, 120.0), (True, 40.0, 60.0)))
def test_tubo_retangular_pela_norma(vira, ec, largura):
    """TR 120 × 60 × 3: a meia seção em U tem o centro geométrico a (F² + 2·F·L)/(4·(F + L)) do plano da chapa, com L no plano dela e F para fora:
    em pé, (3600 + 14400)/720 = 25 mm; deitado, (14400 + 14400)/720 = 40 mm."""
    q, = lt.montar(_no((0.0,), (50.0,), TR, vira)).tubos
    assert q.ponta.tubo.ec == pytest.approx(ec) and q.ponta.largura == pytest.approx(largura) and q.ponta.comprimento == pytest.approx(100.0)
    assert q.ponta.tubo.area == pytest.approx(1e6 * TR.area) and q.ponta.tubo.parede == pytest.approx(3.0) and q.ponta.tubo.perna == pytest.approx(5.0)


# --- a malha --------------------------------------------------------------------------------------------------------------
def test_equilibrio(redondo):
    r = redondo.casos[0].reacoes.reshape(-1, 6)[:, :3].sum(axis=0)
    c = math.cos(math.radians(45))
    assert redondo.casos[0].fator == 1.0 and r == pytest.approx([-(80 - 60) * c, 0.0, -(80 + 60) * c], abs=0.02)


@pytest.mark.parametrize("secao, vira", ((REDONDO, False), (TQ, False), (TR, True)))
def test_os_quatro_cordoes_repartem_a_forca(secao, vira):
    """Com 50 mm soldados, que são o trecho de verificação, a força ao longo de cada cordão é N/4, por equilíbrio e simetria. A parede
    flexível acrescenta uma parte perpendicular pequena."""
    g = lt.montar(_no((0.0,), (60.0,), secao, vira, cobre=50.0))
    r = lm.calcular(g, rigidez=False)
    meus = [f for nome, f in r.casos[0].soldas.items() if nome.startswith("D1")]
    assert len(meus) == 4 and [f.trecho for f in meus] == pytest.approx([50.0] * 4)
    assert [f.forca * math.cos(math.radians(f.teta)) for f in meus] == pytest.approx([15.0] * 4, rel=0.005) and max(f.teta for f in meus) < 20


@pytest.mark.parametrize("secao, folga", ((REDONDO, 1e-6), (TQ, 0.03), (TR, 0.03)))
def test_as_faces_tem_a_area_do_tubo(secao, folga):
    """No redondo, exata; no retangular de cantos vivos, até 3 % a mais que o de catálogo, que tem a dobra arredondada. A conta pela norma usa a do perfil."""
    g = lt.montar(_no((0.0,), (10.0,), secao))
    area = sum(t * np.linalg.norm(b - a) for a, b, t in lm._cortes(g, g.extremos[2], espessura=True))  # noqa: SLF001
    assert secao.area * (1 - 1e-6) <= area <= secao.area * (1 + folga)


# --- a geometria ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("secao, vira, faces", ((REDONDO, False, 12), (TR, False, 4), (TR, True, 4)))
def test_rasgo_livre_e_filete_dentro_da_chapa(secao, vira, faces):
    """A chapa não encosta no fundo do rasgo, passa 15 mm de cada lado do tubo e as paredes cortadas param nas faces dela."""
    from shapely.geometry import LineString, Polygon
    g = lt.montar(_no((50.0, 0.0, -50.0), (10.0,) * 3, secao, vira))
    chapa = Polygon(g.peca(lt.CHAPA_DE_NO).poligonos[0][:, [0, 2]])
    assert not g.parafusos and not g.contatos and len(g.tubos) == 3 and len(g.soldas) == 2 + 12
    for e in g.extremos[2:]:
        dele = [p for p in g.pecas if p.barra == e.barra]
        assert len(dele) == faces
        for p in dele:
            for pol in p.poligonos:
                dentro = [LineString([a[[0, 2]], b[[0, 2]]]) for a, b in zip(pol, np.roll(pol, -1, axis=0)) if abs(a[1]) < 0.0049 and abs(b[1]) < 0.0049]
                assert not any(chapa.distance(x) < 0.0099 for x in dentro)
    for s in (s for s in g.soldas if s.de != lt.CHAPA_DE_NO):
        assert abs(s.a[1]) == abs(s.b[1]) == pytest.approx(0.005) and np.linalg.norm(s.b - s.a) == pytest.approx(0.100)
        meia = s.lado * (0.060 if secao is TR and not vira else 0.030 if secao is TR else 0.04445) / np.linalg.norm(s.lado)
        i = int(s.nome[1]) - 1
        u = g.extremos[2 + i].eixos[0]
        assert chapa.buffer(1e-4).contains(LineString([(p + (meia @ s.lado + 0.015 - (p - g.extremos[2 + i].origem) @ s.lado) * s.lado)[[0, 2]] for p in (s.a, s.b)])), u


@pytest.mark.parametrize("campos, motivo", (
    ({"cobre": 35.0}, "40 mm"), ({"cobre": 45.0, "solda_alma": 12.0 / 2 ** 0.5}, "48 mm"), ({"t_chapa": 50.0}, "estreito demais"),
    ({"diagonais": [lt.Diagonal(lt.Barra("D1", REDONDO, A36), 40, pecas=2)]}, "uma peça só"),
    ({"diagonais": [lt.Diagonal(lt.Barra("D1", REDONDO, A36), 40), lt.Diagonal(lt.Barra("D2", se.secao_l(0.07, 0.07, 0.005), A36), -40)]}, "mistura"),
    ({"pilar": lt.Barra("Banzo", se.secao_l(0.1, 0.1, 0.01), A36), "diagonais": [lt.Diagonal(lt.Barra("D1", REDONDO, A36), 40, pecas=1)]}, "perfil I"),
    ({"diagonais": [lt.Diagonal(lt.Barra("D1", REDONDO, A36), 10, pecas=1), lt.Diagonal(lt.Barra("D2", REDONDO, A36), 12, pecas=1)]}, "não cabe"),
))
def test_no_que_nao_monta_diz_o_motivo(campos, motivo):
    with pytest.raises(lm.LigacaoInvalida, match=motivo):
        lm.malhar(lt.montar(_no((30.0,), (10.0,), **campos)))


@pytest.mark.parametrize("perfil", ("TC 48,30 × 3,00", "TC 141,30 × 4,75", "TQ 50 × 2,00", "TR 60 × 40 × 2,00", "TR 160 × 80 × 8,00"))
def test_medidas_sugeridas_montam_e_cumprem_as_pernas(perfil):
    """A sugestão solda 1,5 vez a largura do tubo, 60 mm no mínimo, como a macro «Chapa de nó»."""
    s = se.secao(perfil)
    p = lt.sugerir(lt.TRELICA, None, PILAR, diagonais=[lt.Diagonal(lt.Barra(f"D{a}", s, A36), a, pecas=1) for a in (45, -45)])
    p.casos = {"A": (10.0, 10.0)}
    g = lt.montar(p)
    lm.malhar(g)
    assert p.cobre == 5 * math.ceil(max(60, 1500 * s.h) / 5 - 1e-9) and all(v.conferencia.ok for v in lm._disposicao(g))  # noqa: SLF001


@pytest.mark.parametrize("angulo, folga, perna, secao", ((60.0, 10.0, 5.0, REDONDO), (60.0, 5.0, 5.0, REDONDO), (60.0, 15.0, 12.0, REDONDO), (55.0, 15.0, 12.0, TR), (0.0, 0.0, 5.0, REDONDO)))
def test_a_chapa_nao_entra_no_pilar(angulo, folga, perna, secao):
    """A borda da chapa passa do tubo para o filete caber; no tubo inclinado, o canto dela chegaria antes dele à mesa, em x = 101,5 mm. A ponta do tubo recua o que faltar."""
    p = _no((angulo, -angulo) if angulo else (0.0,), (40.0, -30.0)[:2 if angulo else 1], secao, folga=folga, solda_alma=perna / 2 ** 0.5)
    g = lt.montar(p)
    chapa = next(q for q in g.pecas if q.nome == lt.CHAPA_DE_NO)
    x = np.array([v for f in chapa.poligonos for v in f])[:, 0]
    face = 1000 * lt._face(p)  # noqa: SLF001
    assert 1000 * x.min() == pytest.approx(face, abs=1e-6)
    a = math.radians(angulo)
    borda, h = max(15.0, 5 * math.ceil((perna + 5) / 5 - 1e-9)), 1000 * secao.h
    tubo, canto = (r * math.cos(a) - (h / 2 + extra) * math.sin(a) for r, extra in ((lt.comeco_das_barras(p)[0], 0.0), (lt.comeco_das_barras(p)[0], borda)))
    assert tubo >= face + folga - 0.01 and canto >= face + 4.99
    assert min(tubo - face - folga, canto - face - 5) < 2.51              # e não recua mais que o necessário
    lm.calcular(g)


def test_ct_e_area_do_tubo_retangular():
    """TR 120 × 60 × 3 em pé com 180 mm soldados: ec = 25 mm, Ct = (1 + (25/180)^3,2)^−10 = 0,982; An = Ag − 2·3·13."""
    q, = _da(lm.calcular(lt.montar(_no((0.0,), (50.0,), TR, cobre=180.0))), "Seção rasgada do tubo")
    ct = (1 + (25 / 180) ** 3.2) ** -10
    assert ct == pytest.approx(0.982, abs=1e-3) and q.rd == pytest.approx(ct * (1e6 * TR.area - 78) * 400 / 1.35 / 1000, rel=1e-6)


@pytest.mark.parametrize("secao, minima", ((se.secao_tubo_circular(0.1683, 0.0035), 168.3 / 45), (se.secao_tubo_retangular(0.100, 0.050, 0.003), 50 / 45)))
def test_parede_da_ponta_rasgada(secao, minima):
    """NBR 16239, 5.1.2: d/t e h/t até 45, com h perpendicular à chapa. 168,3 × 3,5 dá 48,1 e fica fora; no 100 × 50 com a chapa ao longo dos 100, h é 50."""
    p = lt.sugerir(lt.TRELICA, None, PILAR, diagonais=[lt.Diagonal(lt.Barra("D1", secao, A36), 30.0, pecas=1)])
    p.casos = {"A": (10.0,)}
    c, = [v.conferencia for v in lm._disposicao(lt.montar(p)) if v.conferencia.titulo == pt.RASGADO_FINO]  # noqa: SLF001
    assert c.rd == pytest.approx(minima) and c.ok is (minima < 1000 * secao.tw)
