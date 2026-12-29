"""MET.38f2: o cálculo das macros de tubo (D-4351 e D-4352). As contas à mão usam a NBR 8800:2024 (γa1 1,10, γa2 1,35, γw2 1,35) e a NBR 16239:2013."""
from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np
import pytest
from test_macros_que_faltam_met38f import ligar
from test_soldas_do_modelo_met25b import _verificador_falso

from estructo.aco import tubo_na_chapa as tn
from estructo.aco.materiais import aco
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import ligacoes_modelo as lm

A36 = aco("ASTM A36")                                        # fy 250, fu 400


# --- as contas, uma a uma -----------------------------------------------------------------------------------------------
def test_a_chapa_do_tubo_puxada_fora_do_eixo():
    """Chapa 110 × 9,5 com um furo de 23 (21 + 2) na seção, 100 kN puxando com 4,75 mm de excentricidade.
    Ag = 1.045 mm² → 237,5 kN; Ae = (110 − 23)·9,5 = 826,5 mm² → 244,9 kN; vale 237,5. Z = 110·9,5²/4 = 2.481,9 mm³ → MRd = 0,5641 kN·m.
    M = 0,475 kN·m: 100/237,5 + 8/9·0,475/0,5641 = 0,4211 + 0,7485."""
    f = tn.Folha("chapa do tubo", 9.5, A36, 110.0, 200.0, 1.2, furos=23.0, desvio=4.75)
    c = tn.normal_e_flexao(f, 100.0)
    assert c.aproveitamento == pytest.approx(1.1696, abs=0.001)


def test_a_chapa_do_tubo_comprimida_fora_do_eixo():
    """A mesma, com 60 kN empurrando e 200 mm livres: KL/r = 240/2,7424 = 87,51; λ0 = 0,9849; χ = 0,658^0,9700 = 0,6663; NRd = 158,3 kN.
    Ne = π²·200.000·7.859,4/240² = 269,3 kN; B = 1/(1 − 60/269,3) = 1,2866; M = 60·4,75·B = 0,3667 kN·m: 0,3792 + 8/9·0,3667/0,5641."""
    f = tn.Folha("chapa do tubo", 9.5, A36, 110.0, 200.0, 1.2, furos=23.0, desvio=4.75)
    assert tn.normal_e_flexao(f, -60.0).aproveitamento == pytest.approx(0.9570, abs=0.001)


def test_as_duas_chapas_de_fora_dividem_a_forca():
    """Sem excentricidade: 100 kN em duas de 110 × 6,3. Cada uma: 50/(693·250/1,1 = 157,5) = 0,3175, e abaixo de 0,2 a parcela seria a metade."""
    f = tn.Folha("chapas de fora", 6.3, A36, 110.0, 0.0, 1.2, parte=0.5)
    assert tn.normal_e_flexao(f, 100.0).aproveitamento == pytest.approx(0.3175, abs=0.0005)
    assert tn.normal_e_flexao(f, 40.0).aproveitamento == pytest.approx(0.127 / 2, abs=0.0005)


def test_a_forca_de_lado_dobra_a_chapa_no_plano_dela():
    """V = 5 kN a 100 mm: M = 0,5 kN·m no plano; Z = 9,5·110²/4 = 28.737,5 mm³ → 6,531 kN·m. A força, com o corte pela tensão equivalente: √3·5 = 8,66 kN."""
    f = tn.Folha("chapa do tubo", 9.5, A36, 110.0, 0.0, 1.2)
    assert tn.normal_e_flexao(f, 0.0, v=5.0, no_plano=0.5).aproveitamento == pytest.approx(8.660 / 237.5 / 2 + 0.5 / 6.531, abs=0.0005)


def test_rasgamento_com_uma_fila_e_com_duas():
    """Uma fila de dois, a 60, com 35 até a ponta e 55 até a borda, em 9,5 mm: Agv = 95·9,5 = 902,5; Anv = (95 − 1,5·23)·9,5 = 574,75; Ant = (55 − 11,5)·9,5 = 413,25.
    min(137,94; 135,38) + 165,3 = 300,68/1,35 = 222,7 kN.
    Duas filas a 60, com 25 até a borda. Os dois cortes: 2·135,38 + 400·(60 − 23)·9,5 = 270,75 + 140,6 → 304,7 kN. Um corte só: 135,38 + 400·(85 − 34,5)·9,5 = 327,3 → 242,4 kN."""
    um = tn.rasgamento("x", 100.0, 9.5, A36, 95.0, 2, 1, 23.0, 0.0, 55.0)
    assert um.rd == pytest.approx(222.7, abs=0.1)
    dois = tn.rasgamento("x", 100.0, 9.5, A36, 95.0, 2, 2, 23.0, 60.0, 25.0)
    assert dois.rd == pytest.approx(242.4, abs=0.1)


def test_secao_rasgada_do_tubo_quadrado():
    """NBR 16239, 5.1.1, no TQ 80 × 4,75 (1.386 mm² com os cantos do catálogo), 120 mm no rasgo e chapa de 9,5: ec = (80² + 2·80·80)/(4·160) = 30 mm;
    Ct = 1/(1 + 0,25^3,2)^10 = 0,8894; An = 1.386 − 2·4,75·12,5 = 1.267,25 mm²; fu 400: 0,8894·1.267,25·400/1,35 = 333,9 kN."""
    ec = tn.excentricidade_do_rasgado(False, 80.0, 80.0)
    assert ec == pytest.approx(30.0)
    c = tn.secao_rasgada(100.0, 1386.0, 4.75, 9.5, ec, 120.0, 400.0)
    assert c.rd == pytest.approx(333.9, abs=0.3)
    assert tn.excentricidade_do_rasgado(True, 101.6, 101.6) == pytest.approx(101.6 / math.pi)


def test_a_chapa_que_atravessa_o_tubo_retangular():
    """NBR 16239, Tab. 22, chapa passante, no tubo de 150 × 6,3 (fy 300) com chapa de 9,5 × 230: 2,2·300·6,3²/(1 − 9,5/150)·(2·230/150 + 4·√(1 − 0,06333))/1,1
    = 26.195,4/0,93667·(3,06667 + 3,87127)/1,1 = 176,39 kN, o dobro da chapa de um lado só; o momento, 0,5·0,230·176,39 = 20,28 kN·m. No redondo a tabela não traz a
    passante, e fica a de um lado."""
    from estructo.aco import parede_do_tubo as pt
    p = pt.Parede(False, 150.0, 150.0, 6.3, 300.0, 400.0, 9.5, 230.0, passante=True)
    assert pt.forca_resistente(p) == pytest.approx(176.39, abs=0.05)
    assert pt.momento_resistente(p) == pytest.approx(20.28, abs=0.01)
    redondo = [pt.forca_resistente(pt.Parede(True, 168.3, 168.3, 6.3, 300.0, 400.0, 9.5, 230.0, passante=x)) for x in (True, False)]
    assert redondo[0] == redondo[1]


# --- no modelo ----------------------------------------------------------------------------------------------------------
def _verificar(ident: str, forcas, **valores):
    """({(peça, peça): a solda verificada}, edifício, ids). `forcas(eixos)`: a do resto de cada barra na ponta dela, dado o eixo de cada uma, para fora do nó."""
    e, x, ids, h = ligar(ident, **valores)
    nome = {i: k for k, i in x.criadas.items()} | {i: f"peça {k}" for k, i in enumerate(ids)}
    eixos = [np.subtract(b.fim, b.inicio) / np.linalg.norm(np.subtract(b.fim, b.inicio)) for i in ids for b in e.barras_metalicas if b.id == i]
    v = _verificador_falso(SimpleNamespace(projeto=h.projeto, e=e), {i: (f, (0.0, 0.0, 0.0)) for i, f in zip(ids, forcas(eixos))}, True)
    return {tuple(nome[i] for i in s.pecas): s for s in v.todas_as_soldas()}, e, ids


def _axial(n: float):
    return lambda eixos: [np.zeros(3), *(n * u for u in eixos[1:])]


def _de(s, titulo: str):
    return next(c for c in s.conferencias if c.titulo == titulo)


def _passo(c, simbolo: str) -> float:
    return next(p.valor for p in c.passos if p.simbolo == simbolo)


def test_chapa_na_ponta_rasgada_puxada():
    """TQ 80 × 4,75 com 100 kN, chapa do tubo e de nó de 9,5 em A36, dois A325 de 3/4" em linha a 60 mm.
    Parafuso: 50/(0,4·285,02·825/1,35 = 69,67). A força, à meia soma das espessuras, dá 0,475 kN·m em cada chapa e 0,475/0,06 = 7,92 kN de tração no parafuso.
    Whitmore: 2·60·tan 30° = 69,28 mm; Ae = 46,28·9,5 = 439,7 → 130,3 kN; MRd = 69,28·9,5²/4·250/1,1 = 0,3553 kN·m: 0,7676 + 8/9·1,337 = 1,956.
    Solda: 4 cordões de 120, com o momento de 0,475 kN·m neles."""
    feitas, *_ = _verificar("no-tubo-rasgada", _axial(100.0))
    s = feitas["peça 1", "CR1"]
    assert s.situacao == sm.NAO_ATENDE
    assert _de(s, "Cisalhamento no parafuso").aproveitamento == pytest.approx(50 / 69.67, abs=0.001)
    assert _passo(_de(s, "Tração e cisalhamento combinados"), "Ft,Sd") == pytest.approx(7.92, abs=0.01)
    for chapa in ("chapa do tubo", "chapa de nó"):
        assert _de(s, f"Normal e flexão, {chapa}").aproveitamento == pytest.approx(1.956, abs=0.002)
    # J = 4·(120³/12)·(em volta da largura) + o que a meia espessura dá: 4·(0,144e6 + 120·4,75²) = 586.830 mm³; na ponta, f = M·r/J com r = (60; 4,75)
    j = 4 * (120 ** 3 / 12 + 120 * 4.75 ** 2)
    ao_longo, fora = 100e3 / 480 + 0.475e6 * 4.75 / j, 0.475e6 * 60 / j
    assert _de(s, "Metal da solda").sd == pytest.approx(math.hypot(ao_longo, fora), rel=0.002)
    assert _de(s, "Pressão de contato no furo, chapa do tubo").sd == pytest.approx(50.0)
    # a de nó leva a força inteira das duas barras até o pilar
    assert feitas["peça 0", "CH"].situacao == sm.ATENDE


def test_chapa_na_ponta_rasgada_comprimida():
    """O comprimento de flambagem vai da ponta do tubo à mesa do pilar, no eixo da barra, com K = 1,2."""
    feitas, e, ids = _verificar("no-tubo-rasgada", _axial(-30.0))
    s, b = feitas["peça 2", "CR2"], next(b for b in e.barras_metalicas if b.id == ids[2])
    u = np.subtract(b.fim, b.inicio) / np.linalg.norm(np.subtract(b.fim, b.inicio))
    rasgo = next(r for r in e.ligacoes_metalicas[0].rasgos if r[0] == b.id)
    comeca = min(float((np.array(p) - b.inicio) @ u) for p in rasgo[1:3])                    # m, a ponta do tubo no eixo dele
    eixo = np.array(b.inicio) + comeca * u
    livre = min((eixo - q)[0] / u[0] for q in ([0.1015, 0, 0], [-0.1015, 0, 0]) if (eixo - q)[0] / u[0] > 0) * 1000          # W 200 × 46,1: h = 203
    c = _de(s, "Normal e flexão, chapa do tubo")
    assert _passo(c, "L") == pytest.approx(livre, rel=0.01) and _passo(c, "K") == 1.2
    lambda0 = 1.2 * livre / (9.5 / math.sqrt(12)) / math.pi * math.sqrt(250 / 200000)
    chi = 0.658 ** lambda0 ** 2 if lambda0 <= 1.5 else 0.877 / lambda0 ** 2
    npl, m_rd = 69.282 * 9.5 * 0.250, 69.282 * 9.5 ** 2 / 4 * 250 / 1.1e6
    m = 30 * 4.75e-3 / (1 - 30 * lambda0 ** 2 / npl)
    a = 30 / (chi * npl / 1.1)
    assert c.aproveitamento == pytest.approx(a + 8 / 9 * m / m_rd if a >= 0.2 else a / 2 + m / m_rd, rel=0.005)


def test_chapas_sanduiche():
    """Corte duplo, metade da força em cada chapa de fora e nenhuma flexão: 50/139,3; a de fora, 6,3 × 69,28, com 50 kN."""
    feitas, *_ = _verificar("no-tubo-sanduiche", _axial(100.0))
    s = feitas["peça 1", "CR1"]
    assert s.situacao == sm.ATENDE
    assert _de(s, "Cisalhamento no parafuso").aproveitamento == pytest.approx(50 / 139.35, abs=0.001)
    assert not any("combinados" in c.titulo for c in s.conferencias)
    fora = _de(s, "Normal e flexão, chapas de fora")
    t = _passo(fora, "t")
    assert fora.aproveitamento == pytest.approx(50 / (46.282 * t * 400 / 1350), abs=0.002)
    assert _de(s, "Metal da solda").sd == pytest.approx(100 / 0.480, rel=0.002)


def test_tubo_soldado_direto_na_chapa_de_no():
    """A mesma ponta rasgada, sem parafusos: a solda, o rasgamento e a chapa de nó. Whitmore: 80 + 2·ℓ·tan 30°."""
    feitas, *_ = _verificar("no-tubo-rasgada", _axial(100.0), prender=lm.SOLDADA)
    s = feitas["peça 1", "CH"] if ("peça 1", "CH") in feitas else feitas["CH", "peça 1"]
    assert s.situacao == sm.ATENDE
    assert {"Metal da solda", "Seção rasgada do tubo", "Rasgamento da chapa junto do tubo", "Normal e flexão, chapa de nó"} <= {c.titulo for c in s.conferencias}


def test_a_chapa_que_atravessa_leva_as_duas_vigas():
    """TQ 150 × 6,3, chapa de 9,5 × 230. Só a primeira viga com 40 kN, nos parafusos a 125 mm do eixo do tubo: M = 5 kN·m na parede, e nas duas ao mesmo tempo, nenhum.
    A solda: 4 cordões de 230 levam 80 kN juntos."""
    uma, e, _ids = _verificar("duas-vigas-atravessa", lambda _u: [np.zeros(3), np.array([0.0, 0.0, -40.0]), np.zeros(3)])
    s = uma["peça 0", "CH"]
    flexao = _de(s, "Flexão da parede do tubo")
    fy = _passo(flexao, "fy")
    nrd = 2.2 * fy * 6.3 ** 2 / (1 - 9.5 / 150) * (2 * 230 / 150 + 4 * math.sqrt(1 - 9.5 / 150)) / 1.1e3
    assert flexao.aproveitamento == pytest.approx(5.0 / (0.5 * 0.230 * nrd), rel=0.01)
    duas, *_ = _verificar("duas-vigas-atravessa", lambda _u: [np.zeros(3), np.array([0.0, 0.0, -40.0]), np.array([0.0, 0.0, -40.0])])
    s = duas["peça 0", "CH"]
    assert s.situacao == sm.ATENDE
    assert _de(s, "Metal da solda").sd == pytest.approx(80 / 0.920, rel=0.03)
    assert not any("furar" in c.titulo for c in s.conferencias)


@pytest.mark.parametrize("ident", ["no-tubo-rasgada", "no-tubo-sanduiche", "duas-vigas-atravessa"])
def test_as_macros_dizem_onde_a_ligacao_se_confere(ident):
    e, x, *_ = ligar(ident)
    avisos = " ".join(gl.gerar(e, x).avisos)
    assert "não entra no cálculo" not in avisos and "Soldas" in avisos


def test_o_que_nao_se_confere_diz_por_que():
    """Sem os parafusos na chapa de nó, a do tubo fica solta: nada de «Atende»."""
    e, x, ids, h = ligar("no-tubo-sanduiche")
    grupo = next(g for g in e.parafusos_metalicos if g.id == x.criadas["PF1"])
    grupo.lugares = grupo.lugares[2:]                        # só os do lado do tubo
    v = _verificador_falso(SimpleNamespace(projeto=h.projeto, e=e), {i: ((0.0, 0.0, 50.0), (0.0, 0.0, 0.0)) for i in ids}, True)
    s = next(s for s in v.todas_as_soldas() if set(s.pecas) == {ids[1], x.criadas["CR1"]})
    assert s.situacao != sm.ATENDE
