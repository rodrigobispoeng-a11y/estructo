"""MET.21m (D-3078 e D-3982): duas águas pela figura da Tabela 7 da NBR 6123:2023.

Oráculos: as linhas da tabela e as cotas da figura, lidas no PDF da norma, e área × pressão à mão num galpão de 10 × 20 m."""
import math

import pytest

from estructo.analitico import vento_cobertura as vcb
from estructo.cargas import vento_cobertura as vc
from estructo.modelo import barras_metalicas as bm
from tests import test_vento_cobertura_met21c2 as base


def galpao(monkeypatch, h, **k):
    monkeypatch.setattr(base, "H", h)
    return base.galpao(**k)


@pytest.mark.parametrize("a, b, h, x", [
    (20, 10, 5, 5.0),           # max(3,33; 5) = 5 < 10
    (12, 10, 5, 10 / 3),        # max(3,33; 3)
    (60, 24, 6, 12.0),          # max(8; 15) = 15 > 2h = 12
    (24, 24, 3, 6.0)])          # max(8; 6) = 8 > 2h = 6
def test_faixa_de_barlavento_ate_2h(a, b, h, x):
    assert vc.faixa_de_barlavento(a, b, h) == pytest.approx(x)
    faixas = vc.longitudinal(vc.DUAS_AGUAS, 10, a, b, h)
    assert [ate for ate, _ce in faixas] == pytest.approx([x, a / 2, math.inf])


def test_resultante_ao_longo_no_edificio_baixo(monkeypatch):
    """h = 2 m: E/G até 2h = 4 m, e não 5 m. h/b = 0,2; Ce −0,8 em 4 m, F/H em 6 m e −0,2 nos 10 m do fim (a/b = 2), com cpi = +0,2."""
    p, e = galpao(monkeypatch, 2.0)
    s, _av = base.carregado(p, e)
    (c,), _ = vcb.coberturas(e)
    q, f_h = vcb.pressao_dinamica(e, c), 0.4 + (c.theta - 5) / 5 * 0.2
    assert base.resultante(s, "Vento 0° cpi +0,20")[2] == pytest.approx(q * 10 * (4 * (0.8 + 0.2) + 6 * (f_h + 0.2) + 10 * (0.2 + 0.2)), rel=1e-6)


def test_altura_ate_a_ponta_do_beiral(monkeypatch):
    """Beiral de 1 m a 17,5 %: a ponta fica 0,175 m abaixo da terça de borda."""
    _p, e = galpao(monkeypatch, 5.0, beiral=1.0)
    assert vcb.coberturas(e)[0][0].h == pytest.approx(4.825)
    # uma água não muda: a terça mais baixa
    _p, e = galpao(monkeypatch, 5.0, beiral=1.0, cotas_z=lambda y: 5.0 + 0.175 * y)
    for b in e.barras_metalicas:
        if b.fim[1] > 10.0:
            b.fim = (b.fim[0], b.fim[1], 5.0 + 0.175 * b.fim[1])       # a ponta alta sobe
    assert vcb.coberturas(e)[0][0].h == pytest.approx(5.0)


@pytest.mark.parametrize("h_b, theta, esperado", [
    (0.5, 5, (-1.4, -1.2, -1.2, -1.0)), (1.0, 10, (-2.0, -2.0, -1.5, -1.2)), (1.5, 15, (-1.8, -1.5, -1.5, -1.2)), (1.0, 20, (-1.5, -1.5, -1.5, -1.0)),
    (3.0, 15, (-1.8, -1.8, -1.5, -1.2)), (0.3, 0, (-2.0, -2.0, -2.0, None)), (1.0, 7.5, (-2.0, -2.0, -1.5, -1.1)),
    # células vazias (D-3982): o último valor da coluna, até o dos oitões da mesma linha
    (0.5, 10, (-1.4, -1.4, -1.2, -1.2)), (0.5, 20, (-1.0, -1.0, -1.0, -1.2)), (0.5, 30, (-0.8, -0.8, -0.8, -1.1)), (0.5, 45, (-0.8, -0.8, -0.8, -1.1)),
    (1.0, 30, (-1.0, -1.0, -1.0, -1.0)), (3.0, 30, (-1.5, -1.5, -1.5, -1.2)), (3.0, 40, (-1.0, -1.0, -1.0, -1.0))])
def test_cpe_medio_de_cada_zona(h_b, theta, esperado):
    assert vc.cpes_locais(vc.DUAS_AGUAS, theta, h_b) == pytest.approx(esperado)
    assert vc.cpe_medio(vc.DUAS_AGUAS, theta, h_b) == pytest.approx(min(v for v in esperado if v is not None))


def test_uma_agua_segue_com_o_mais_nocivo_da_tabela_8():
    assert vc.cpes_locais(vc.UMA_AGUA, 10, 0.5) == pytest.approx((-2.0, -2.0, -2.0, None))


def test_zonas_ao_longo_da_terca_do_beiral(monkeypatch):
    """h = 7 m (h/b = 0,7), θ = 9,93°, a = 20 m: x = 5 m e y = 1,5 m. Vento a 270°, terça a sotavento (Ce −0,6): até 5 m de cada oitão,
    −2,0; no meio, −1,5."""
    _p, e = galpao(monkeypatch, 7.0)
    (c,), _ = vcb.coberturas(e)
    borda = next(p for p in c.panos if p.s - vcb._em_planta(p) / 2 < 1e-6)                                            # noqa: SLF001
    zonas = list(vcb._acrescimos(c, borda, c.ce(math.radians(270))))                                                    # noqa: SLF001
    assert [a for a, *_ in zonas] == pytest.approx([0, 1.5, 5, 15, 18.5]) and [b for _a, b, _d in zonas] == pytest.approx([1.5, 5, 15, 18.5, 20])
    assert [d for *_t, d in zonas] == pytest.approx([-1.4, -1.4, -0.9, -1.4, -1.4])
    texto = vcb.quadro(e)[0][1][-1][1]
    assert "-2,00 junto aos oitões, -2,00 nos beirais até 5,0 m do oitão, -1,50 no resto deles e -1,20 na cumeeira" in texto


# --- o que a revisão apontou: beirais, águas desiguais e cumeeira na menor dimensão -----------------------------------
def test_altura_relativa_com_b_entre_paredes(monkeypatch):
    """Paredes a 10 m, beiral de 1 m, terça de borda a 6,1 m: h/b = 5,925/10 = 0,59, linha do meio (sotavento −0,6; oitão −2,0). Com o b de 12 m do
    telhado daria 0,49 e a linha de baixo."""
    p, e = galpao(monkeypatch, 6.1, beiral=1.0)
    (c,), _ = vcb.coberturas(e)
    assert c.h_b == pytest.approx(0.5925) and c.b == pytest.approx(12.0)
    k = (c.theta - 5) / 5
    barlavento, q = -0.9 - 0.2 * k, vcb.pressao_dinamica(e, c)
    # 20 × 6 m por água em planta; no beiral de barlavento a face de baixo leva +0,7 no lugar do cpi
    esperado = q * 20 * (6 * (0.2 - barlavento) + 6 * (0.2 + 0.6) + 1.0 * (0.7 - 0.2))
    assert base.resultante(base.carregado(p, e)[0], "Vento 90° cpi +0,20")[2] == pytest.approx(esperado, rel=1e-6)
    assert c.locais_mais_nocivos()[0] == pytest.approx(-2.0)


@pytest.mark.parametrize("terca_na_ponta", [False, True])
@pytest.mark.parametrize("na_frente, atras, h", [(0.5, 1.5, 6.1 - 0.5 * 0.175), (3.0, 3.0, 6.1 - 1.0 * 0.175)])
def test_beirais_desiguais_e_longos(monkeypatch, na_frente, atras, h, terca_na_ponta):
    """A ponta mais alta das duas; além de 0,1·b = 1 m da parede, a ponta não abaixa h (D-3983)."""
    _p, e = galpao(monkeypatch, 6.1, beiral=1.0)
    for x in e.barras_metalicas:
        if x.inicio[1] < 0.0:
            x.inicio = (x.inicio[0], -na_frente, 6.1 - na_frente * 0.175)
        if x.fim[1] > 10.0:
            x.fim = (x.fim[0], 10.0 + atras, 6.1 - atras * 0.175)
    for k, (y, passa) in enumerate(((-na_frente, na_frente), (10.0 + atras, atras)) if terca_na_ponta else ()):
        z = 6.1 - passa * 0.175
        e.barras_metalicas.append(bm.BarraMetalica(f"TP{k}", inicio=(0.0, y, z), fim=(20.0, y, z), perfil="Ue 150 × 60 × 20 × 2,00", funcao="Terça"))
    assert vcb.coberturas(e)[0][0].h == pytest.approx(h)


def test_cada_agua_com_a_sua_inclinacao_na_succao_local(monkeypatch):
    """h/b = 0,4. Água de 5° até y = 5 m (oitão −1,4; beiral −1,2) e de 20° depois (−1,0 e, com a célula vazia, −1,0). Vento a 270° na primeira,
    a sotavento, Ce −0,4."""
    t5, t20 = (math.tan(math.radians(g)) for g in (5, 20))
    alto = 4.0 + 5.0 * t5                                              # h pelo beiral mais alto, o da água de 5° (D-3983)
    _p, e = galpao(monkeypatch, 4.0, cotas_z=lambda y: alto - (5.0 - y) * t5 if y <= 5.0 else alto - (y - 5.0) * t20)
    (c,), _ = vcb.coberturas(e)
    assert c.inclinacoes == pytest.approx((5.0, 20.0)) and c.h_b == pytest.approx(0.4)
    borda = next(p for p in c.panos if p.s - vcb._em_planta(p) / 2 < 1e-6)                                            # noqa: SLF001
    zonas = [d for *_t, d in vcb._acrescimos(c, borda, c.ce(math.radians(270)))]                                       # noqa: SLF001
    assert zonas == pytest.approx([-1.0, -0.8, -0.8, -0.8, -1.0])
    assert c.locais_mais_nocivos() == pytest.approx((-1.4, -1.2, -1.2, -1.2))


def test_cumeeira_na_menor_dimensao_sem_alivio_no_beiral(monkeypatch):
    _p, e = galpao(monkeypatch, 5.0)
    for x in list(e.barras_metalicas):
        if x.inicio[0] > 5.0:
            e.barras_metalicas.remove(x)
        elif x.funcao == "Terça":
            x.fim = (5.0, *x.fim[1:])
    (c,), _ = vcb.coberturas(e)
    assert c.t1 - c.t0 == pytest.approx(5.0) and c.a == pytest.approx(10.0)
    oitao, perto, longe, _alto = c.locais(c.theta)
    assert oitao == perto == longe


def test_arco_abatido_com_a_faixa_do_telhado_plano_ate_2h():
    """20 × 20 m, h = 3 m, flecha de cerca de 1 m. Telhado plano: −0,8 até min(20/3; 2h) = 6 m e depois −0,4; arco: −0,8 até 5 m, −0,6 até 10 m, −0,3 até
    15 m e −0,2. Vale o pior de cada trecho, com −0,4 do plano na segunda metade (a/b = 1)."""
    c = vcb.Cobertura((1.0, 0.0), vc.EM_ARCO, 0.0, 20.0, 20.0, 3.0, 4.0, 0.0, 20.0, 10.0, 1, (), (0.0, 0.0), s0=0.0, s1=20.0, raio=50.5)
    assert c.abatido
    faixas = c.ce(0.0).faixas(5.0)
    assert [ate for _t0, ate, _ce in faixas] == pytest.approx([6.0, 10.0, 20.0]) and [ce for *_t, ce in faixas] == pytest.approx([-0.8, -0.6, -0.4])
