"""VN.8: marquise pela ASCE 7-16 e pela AS/NZS 1170.2 e cobertura isolada pelo Eurocode (D-4094 a D-4096).

Oráculos: coeficientes lidos no Notus em 27/12/2026, Tabela 7.7 da EN 1991-1-4:2005, exemplo publicado da ASCE 7-16 e contas à mão."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.cargas import calculadora_vento as cv
from estructo.cargas import vento_normas_estrangeiras as vne
from estructo.cargas.vento_cobertura import ForaDaTabela

MARQUISE = cv.DadosVento(tipo=cv.MARQUISE, largura=2.5, comprimento=12.0, altura=3.2, inclinacao=0.0, altura_edificio=9.0)
ISOLADA = cv.DadosVento(tipo=cv.ISOLADA_DUAS, largura=10.0, norma=vne.EUROCODE)


@pytest.mark.parametrize("razao, esbeltez, baixo, cima", [
    (0.1, 1.0, 1.2, -0.2), (0.3556, 1.28, 0.544, -0.2), (0.5, 1.0, 0.5, -0.3), (0.75, 6.75 / 5, 0.4, -0.57), (0.875, 7.875 / 5, 0.3, -0.93),
    (0.875, 7.875 / 2, 0.3, -1.294), (1.0, 9 / 5, 0.2, -1.38), (1.0, 9 / 2, 0.2, -1.5)])
def test_asnzs_igual_ao_notus(razao, esbeltez, baixo, cima):
    assert vne.asnzs(razao, esbeltez) == pytest.approx((baixo, cima), abs=1e-3)


@pytest.mark.parametrize("razao", [0.2, 0.5, 0.7, 0.95])
@pytest.mark.parametrize("area", [0.5, 3.0, 20.0])
def test_asce_nunca_abaixo_do_notus(razao, area):
    """Notus: +0,80 a +0,60 para baixo; −0,55 a −0,45, −0,80 a −0,60 e −1,40 a −1,10 para cima, linear de 0,9 a 9,3 m²."""
    t = min(max((area - 0.9) / 8.4, 0.0), 1.0)
    a, b = (-0.55, -0.45) if razao <= 0.5 else (-0.80, -0.60) if razao <= 0.9 else (-1.40, -1.10)
    baixo, cima = vne.asce(razao, area)
    assert baixo >= 0.80 - 0.20 * t and cima <= a + (b - a) * t + 1e-12


def test_asce_nunca_abaixo_do_exemplo_publicado():
    """50 pés² (4,65 m²) e hc/he de 0,667: +0,725 e −0,710."""
    baixo, cima = vne.asce(0.667, 4.65)
    assert 0.725 <= baixo <= 0.85 and -0.80 <= cima <= -0.710


@pytest.mark.parametrize("inclinacao, obstrucao, cf, b, d", [
    (5.0, False, (0.3, -0.6), (1.8, -1.4), (0.4, -1.1)), (15.0, True, (0.4, -1.3), (1.9, -2.2), (0.4, -2.1)), (30.0, True, (0.9, -1.3), (1.9, -1.9), (0.7, -2.0)),
    (12.5, False, (0.4, -0.75), (1.85, -1.6), (0.4, -1.6)), (12.5, True, (0.4, -1.3), (1.85, -2.1), (0.4, -1.95))])
def test_eurocode_igual_a_tabela_7_7(inclinacao, obstrucao, cf, b, d):
    """Com obstrução, o menor entre as linhas de ϕ = 0 e ϕ = 1: a 30°, a zona B tem −1,9 e −1,8."""
    global_, zonas = vne.eurocode(inclinacao, obstrucao)
    assert global_ == pytest.approx(cf) and zonas["B"] == pytest.approx(b) and zonas["D"] == pytest.approx(d)


@pytest.mark.parametrize("inclinacao", [4.9, 30.1])
def test_eurocode_fora_da_tabela(inclinacao):
    with pytest.raises(ForaDaTabela):
        vne.eurocode(inclinacao, False)


def test_pressao_de_pico_a_mao():
    """V0 = 40 m/s, categoria II, 10 m: vm = 0,69 · 40 · 0,19 · ln 200 = 27,785 m/s; Iv = 1/ln 200 = 0,18874; qp = (1 + 7 · 0,18874) · 0,625 · 27,785² = 1120 N/m²."""
    assert vne.pico_do_eurocode(40.0, 1.0, 1.0, 10.0, "II") == pytest.approx(1.1200, abs=1e-3)
    # abaixo de z mínimo, a pressão dele
    assert vne.pico_do_eurocode(40.0, 1.0, 1.0, 1.0, "III") == vne.pico_do_eurocode(40.0, 1.0, 1.0, 5.0, "III")


def test_marquise_a_mao():
    """Notus, com a marquise a 3,20 m num edifício de 9,00 m: AS/NZS +0,544. ASCE: apoio de 5,00 × 2,50 = 12,5 m², acima de 9,3: +0,65 e −0,50; telhas, +0,90 e −0,60."""
    r = cv.calcular(replace(MARQUISE, norma=vne.ASNZS))
    assert [i.zonas[0].ce for i in r.incidencias if i.zonas] == pytest.approx([0.544, -0.2], abs=1e-3)
    assert [l.cpe for l in r.locais] == pytest.approx([2.0 * 0.5444, -0.4], abs=1e-3)
    r = cv.calcular(replace(MARQUISE, norma=vne.ASCE, entre_porticos=5.0))
    baixo, cima = (i for i in r.incidencias if i.zonas)
    assert (baixo.zonas[0].ce, cima.zonas[0].ce) == (0.65, -0.50) and [l.cpe for l in r.locais] == [0.90, -0.60]
    assert baixo.velocidade.classe == "A" and baixo.velocidade.z == 9.0
    vertical = next(f for f in baixo.forcas if "ertical" in f.nome)
    assert abs(vertical.valor) == pytest.approx(0.65 * baixo.velocidade.q * 12.0 * 2.5)


def test_a_terca_leva_o_coeficiente_da_area_dela():
    """Pórticos a 3,00 m e terças a 1,00 m: 3 m², +0,90 − 0,25 · 2,1/8,4 = +0,8375 e −0,60 + 0,10 · 2,1/8,4 = −0,575; a estrutura, 7,5 m²: +0,7036."""
    d = replace(MARQUISE, norma=vne.ASCE, entre_porticos=3.0, entre_tercas=1.0)
    zonas = [i.zonas[0] for i in cv.calcular(d).incidencias if i.zonas]
    assert [z.ce_terca for z in zonas] == pytest.approx([0.8375, -0.575]) and zonas[0].ce == pytest.approx(0.7036, abs=1e-4)
    # um apoio não carrega mais que a marquise inteira
    curta = cv.calcular(replace(d, comprimento=3.0, entre_porticos=5.0)).incidencias[0].zonas[0]
    assert curta.ce == pytest.approx(0.7036, abs=1e-4)


def test_limites_de_uso():
    with pytest.raises(ForaDaTabela):
        cv.calcular(replace(MARQUISE, norma=vne.ASCE, altura_edificio=18.4))
    for norma in (vne.ASCE, vne.ASNZS):
        assert not any("quase plana" in a for a in cv.calcular(replace(MARQUISE, norma=norma, inclinacao=10.0)).avisos)
        assert any("quase plana" in a for a in cv.calcular(replace(MARQUISE, norma=norma, inclinacao=11.0)).avisos)


def test_a_classe_escondida_nao_muda_o_atrito():
    for d in (replace(MARQUISE, norma=vne.ASCE), ISOLADA):
        assert cv.calcular(replace(d, classe="C")).incidencias == cv.calcular(d).incidencias


def test_eurocode_nas_duas_aguas_ou_numa_so():
    casos = [i for i in cv.calcular(ISOLADA).incidencias if i.zonas]
    assert len(casos) == 6
    cf = vne.eurocode(ISOLADA.inclinacao, False)[0]
    assert sorted(tuple(z.ce for z in i.zonas) for i in casos) == sorted(par for c in cf for par in ((c, c), (c, 0.0), (0.0, c)))
    com = cv.calcular(replace(ISOLADA, obstrucao=True))
    assert min(z.ce for i in com.incidencias for z in i.zonas) == vne.eurocode(ISOLADA.inclinacao, True)[0][1]


def test_so_o_tipo_que_tem_a_norma_a_usa():
    galpao = cv.DadosVento()
    assert cv.calcular(replace(galpao, norma=vne.ASCE)).incidencias == cv.calcular(galpao).incidencias
    with pytest.raises(ValueError, match="norma desconhecida"):
        cv.calcular(replace(galpao, norma="outra"))


def test_a_nbr_continua_sendo_o_padrao():
    assert cv.DadosVento().norma == vne.NBR and not any("ASCE" in a or "Eurocode" in a for a in cv.calcular(MARQUISE).avisos)


@pytest.mark.parametrize("d", [replace(MARQUISE, norma=vne.ASCE), replace(MARQUISE, norma=vne.ASNZS), ISOLADA])
def test_grava_e_abre_com_a_norma(d):
    assert cv.de_texto(cv.para_texto(d)).norma == d.norma


def test_tela_oferece_so_as_normas_do_tipo(qtbot):
    from estructo_ui.janelas.calculadora_vento import CalculadoraVento
    c = CalculadoraVento()
    qtbot.addWidget(c)
    assert c.norma.isHidden() or not c.norma.isVisibleTo(c)
    for d in (replace(MARQUISE, norma=vne.ASNZS), ISOLADA):
        c.definir_dados(d)
        assert c.dados().norma == d.norma and c.calcular(), c.erro.text()
        habilitadas = {c.norma.itemData(k) for k in range(c.norma.count()) if c.norma.model().item(k).isEnabled()}
        assert habilitadas == set(cv.NORMAS_DO_TIPO[d.tipo])
    assert "Eurocode" in c.velocidade.text() and math.isfinite(c.resultado.incidencias[0].velocidade.q)
    c.tipo.setCurrentIndex(c.tipo.findData(cv.MURO))
    assert c.dados().norma == vne.NBR
