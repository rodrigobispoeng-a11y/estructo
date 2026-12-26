"""VN.9b: a força do vento por parafuso da telha na calculadora de vento (D-4093)."""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.cargas import calculadora_vento as cv


@pytest.fixture
def calc(qtbot):
    from estructo_ui.janelas.calculadora_vento import CalculadoraVento
    c = CalculadoraVento()
    qtbot.addWidget(c)
    return c


def _linha(d, nome):
    return next(l for l in cv.calcular(d).locais if l.nome == nome)


def test_forca_a_mao_no_telhado_e_na_parede():
    """Galpão de partida: oitão com −1,315 kN/m² (test_calculadora_vento_vn1). Terças a 2,00 m, dois vãos, 1,5 onda de 196 mm: 1,4 · 1,315 · 2,50 · 0,294 = 1,353 kN;
    a telha resiste a 1,170 kN. Um parafuso em cada onda: 0,902 kN. Na parede, 1,25 · 1,80 m, com a pressão da linha dela."""
    d = cv.DadosVento()
    r = cv.no_parafuso(d, _linha(d, "Telhado, junto aos oitões"))
    assert r.forca == pytest.approx(1.353, abs=2e-3) and r.aproveitamento == pytest.approx(1.353 / 1.170, abs=3e-3) and r.bastam == 5
    parede = _linha(d, "Paredes, junto às arestas")
    assert cv.no_parafuso(d, parede).forca == pytest.approx(1.4 * -parede.pressao * 1.25 * 1.8 * 0.294)
    # o balanço é só do telhado
    com = replace(d, balanco_telha=1.5)
    assert cv.no_parafuso(com, parede).forca == cv.no_parafuso(d, parede).forca
    assert cv.no_parafuso(com, _linha(d, "Telhado, junto aos oitões")).forca > r.forca


def test_so_a_succao_puxa():
    d = cv.DadosVento(tipo=cv.ISOLADA_DUAS, largura=10.0)
    por = {l.nome: cv.no_parafuso(d, l).forca for l in cv.calcular(d).locais}
    assert por["Telhas e fixações, para baixo"] == 0.0 and por["Telhas e fixações, para cima"] > 0.0


@pytest.mark.parametrize("d", [cv.DadosVento(tipo=cv.CILINDRO, largura=8.0, flecha=1.0), cv.DadosVento(telha="")])
def test_onde_a_conta_nao_sai(d):
    assert all(cv.no_parafuso(d, l) is None for l in cv.calcular(d).locais)


def test_a_platibanda_fica_de_fora():
    d = cv.DadosVento(platibanda=1.0)
    assert cv.no_parafuso(d, _linha(d, "Platibanda, as duas faces")) is None


@pytest.mark.parametrize("ruim", [{"telha": "Outra"}, {"mesa_apoio": 0.0}, {"parafusos": 1}, {"vaos_telha": 0}, {"gama_vento": 0.0}, {"entre_longarinas": 0.0}])
def test_recusa_dado_impossivel(ruim):
    with pytest.raises(ValueError):
        cv.calcular(replace(cv.DadosVento(), **ruim))


def test_arquivo_antigo_abre_com_a_telha_de_partida():
    import json
    texto = json.loads(cv.para_texto(cv.DadosVento()))
    for nome in cv.DA_TELHA:
        del texto["dados"][nome]
    assert cv.de_texto(json.dumps(texto)) == cv.DadosVento()


def test_a_tela_mostra_a_forca_e_o_conselho(calc):
    k = next(i for i in range(calc.locais.rowCount()) if calc.locais.item(i, 0).text() == "Telhado, junto aos oitões")
    assert calc.locais.item(k, 6).text() == "116 %" and calc.locais.item(k, 7).text() == "5"
    texto = calc.sobre_parafusos.text()
    assert texto.startswith("Não atende: 116 %") and "passe para 5 parafusos por telha" in texto and "Falta a tração do próprio parafuso" in texto
    calc.parafusos.setValue(5)
    assert calc.calcular() and calc.sobre_parafusos.text().startswith("Incompleta")
    calc.tracao_parafuso.setValue(1.26)
    assert calc.calcular() and calc.sobre_parafusos.text().startswith("Atende") and "Falta" not in calc.sobre_parafusos.text()


def test_ida_e_volta_pela_tela(calc):
    d = replace(cv.DadosVento(), telha="Isotelha trapezoidal 1000, PIR 30 mm", parafusos=3, entre_longarinas=1.5, vaos_telha=3, balanco_telha=0.4, mesa_apoio=0.003,
                fu_apoio=450.0, tracao_parafuso=9.80665, ensaio_telha=4.903325, gama_vento=1.5)
    calc.definir_dados(d)
    lido = calc.dados()
    for nome in ("telha", "parafusos", "entre_longarinas", "vaos_telha", "balanco_telha", "fu_apoio", "gama_vento"):
        assert getattr(lido, nome) == getattr(d, nome)
    assert (lido.mesa_apoio, lido.tracao_parafuso, lido.ensaio_telha) == pytest.approx((0.003, 9.80665, 4.903325))
    assert not calc.ensaio_telha.isHidden()


def test_sem_telha_as_colunas_somem(calc):
    calc.telha.setCurrentIndex(0)
    assert calc.calcular() and calc.locais.isColumnHidden(5) and calc.sobre_parafusos.isHidden() and calc.parafusos.isHidden()


def test_unidade_da_tela_na_tracao(calc):
    from estructo import unidades as un
    calc.tracao_parafuso.setValue(2.0)
    assert calc.dados().tracao_parafuso == pytest.approx(un.para_interna(2.0, "forca", calc.u_forca))


def test_obstrucao_soma_o_cpi_nas_bordas():
    """Duas águas a 10° com h/b = 0,6: cpe médio de −2,0 na borda (Tabela 7, h/b de 1/2 a 3/2) e cpi de +0,8 (7.2.1), −2,8."""
    d = cv.DadosVento(tipo=cv.ISOLADA_DUAS, largura=10.0, obstrucao=True)
    l = _linha(d, "Telhas e fixações, com obstrução, para cima")
    fechada = _linha(replace(d, tipo=cv.DUAS_AGUAS), "Telhado, junto aos oitões")
    assert (l.cpe, l.cpi) == (-2.0, 0.8) and l.cpe == fechada.cpe
    livre = _linha(d, "Telhas e fixações, para cima")
    assert l.pressao / livre.pressao == pytest.approx((0.8 - l.cpe) / 2.0)
    assert not any("obstrução" in x.nome for x in cv.calcular(replace(d, obstrucao=False)).locais)


@pytest.mark.parametrize("tipo", [cv.ISOLADA_UMA, cv.ISOLADA_DUAS, cv.ISOLADA_CALHA, cv.MARQUISE])
@pytest.mark.parametrize("comprimento, largura, altura, graus", [(40, 12, 3, 5), (6, 12, 3, 20), (12, 2.5, 5, 8), (30, 10, 4, 0), (12, 2.5, 12, 30)])
def test_toda_obstruida_que_calculava_continua(tipo, comprimento, largura, altura, graus):
    d = cv.DadosVento(tipo=tipo, comprimento=comprimento, largura=largura, altura=altura, inclinacao=graus, obstrucao=True, altura_edificio=30.0)
    try:
        cv._obstruidas(d)                                                                        # noqa: SLF001
    except ValueError:
        return
    assert any("com obstrução" in l.nome and l.pressao < 0 for l in cv.calcular(d).locais)


def test_ler_do_edificio_guarda_a_telha(qtbot):
    from estructo_ui.janelas.calculadora_vento import CalculadoraVento
    from tests.test_edificio_metalico_met20a import _edificio
    ed = _edificio()
    c = CalculadoraVento(edificio=lambda: ed, levar=lambda v: True)
    qtbot.addWidget(c)
    c.telha.setCurrentIndex(c.telha.findData("Trapezoidal 40/980, 0,43 mm"))
    c.mesa_apoio.setValue(1.25)
    assert c.ler_do_edificio()
    assert c.dados().telha == "Trapezoidal 40/980, 0,43 mm" and c.dados().mesa_apoio == pytest.approx(0.00125)


def test_termoacustica_sem_ensaio_nao_diz_quantos_bastam(calc):
    calc.telha.setCurrentIndex(calc.telha.findData("Isotelha trapezoidal 1000, PIR 30 mm"))
    assert calc.calcular() and not any(calc.locais.item(i, 7).text() for i in range(calc.locais.rowCount()))
    assert "Das resistências conhecidas" in calc.sobre_parafusos.text()


def test_mais_parafusos_que_ondas(calc):
    calc.parafusos.setValue(8)
    assert calc.calcular() and "tem 5 ondas baixas" in calc.sobre_parafusos.text()


def test_catalogo_em_kgf_cabe_na_tela(qtbot, monkeypatch):
    from estructo import unidades as un
    from estructo_ui.janelas.calculadora_vento import CalculadoraVento
    antes = un.unidade_de_apresentacao
    monkeypatch.setattr(un, "unidade_de_apresentacao", lambda g, *a: "kgf" if g == "forca" else antes(g, *a))
    c = CalculadoraVento(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    c.definir_dados(cv.DadosVento(tracao_parafuso=12.36))
    assert c.tracao_parafuso.value() == pytest.approx(1260.37, abs=0.01) and c.dados().tracao_parafuso == pytest.approx(12.36, abs=1e-4)
