"""VN.6 (D-4092): a calculadora de vento lê o galpão aberto e leva de volta os dados de vento.

Oráculo: a geometria com que o galpão é montado em test_vento_cobertura_met21c2 (10 × 20 m, pé-direito de 5 m, tan θ = 0,175, pórticos a cada 5 m, terças a cada
2,5 m em planta) e o arrasto e a sucção à mão, q × Ce × área."""
from __future__ import annotations

import copy
import math
from dataclasses import replace

import pytest

from estructo.aplicacoes import vento_do_edificio as ve
from estructo.cargas import calculadora_vento as cv
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import pre_moldado as pm
from estructo.modelo.vento import Vento, validar_vento
from tests.test_vento_cobertura_met21c2 import SOBE, B, H, L, carregado, galpao


def levado(e, **campos):
    d, _nome, _avisos = ve.dados_do_edificio(e)
    return ve.vento_novo(e.vento, cv.calcular(copy.copy(d) if not campos else ve.replace(d, **campos)))


def test_le_o_galpao():
    _p, e = galpao()
    e.vento.categoria, e.vento.classe, e.vento.s3 = "II", "A", 0.95
    d, nome, avisos = ve.dados_do_edificio(e)
    assert (d.tipo, d.nome) == (cv.DUAS_AGUAS, e.nome) and nome and avisos == []
    assert (d.comprimento, d.largura, d.altura, d.entre_porticos) == pytest.approx((L, B, H, 5.0))
    assert d.inclinacao == pytest.approx(math.degrees(math.atan(SOBE / 5.0)), abs=0.05)
    assert d.entre_tercas == pytest.approx(2.5 * math.hypot(1.0, 0.175), abs=0.01)
    assert (d.v0, d.categoria, d.classe, d.s3, d.cpi_max, d.cpi_min) == (40.0, "II", "A", 0.95, 0.2, -0.3)


def test_o_beiral_fica_fora_da_largura():
    _p, e = galpao(ys=(-1.0, 0.0, 2.5, 5.0, 7.5, 10.0, 11.0), beiral=1.0)
    d, _nome, avisos = ve.dados_do_edificio(e)
    assert (d.comprimento, d.largura, d.altura, d.altura_total) == pytest.approx((L, B, H, H + SOBE), abs=0.01) and any("beirais" in a for a in avisos)


def test_uma_agua():
    _p, e = galpao(cotas_z=lambda y: H + 0.1 * y)
    d, _nome, _avisos = ve.dados_do_edificio(e)
    assert d.tipo == cv.UMA_AGUA and d.altura == pytest.approx(H) and d.inclinacao == pytest.approx(math.degrees(math.atan(0.1)), abs=0.05)


def test_uma_agua_com_beiral_mede_a_altura_na_parede():
    _p, e = galpao(ys=(-1.0, 0.0, 2.5, 5.0, 7.5, 10.0, 11.0), cotas_z=lambda y: H + 0.175 * y)
    for b in e.barras_metalicas:                                        # os caibros acompanham a água, com 1 m de beiral de cada lado
        if b.funcao == "Viga de cobertura":
            b.inicio, b.fim = ((x, y, H + 0.175 * y) for x, y in ((b.inicio[0], -1.0 if b.inicio[1] < 0.1 else 5.0), (b.fim[0], 5.0 if b.fim[1] < 5.1 else 11.0)))
    d, _nome, _avisos = ve.dados_do_edificio(e)
    assert d.tipo == cv.UMA_AGUA and (d.largura, d.altura) == pytest.approx((B, H), abs=0.01)


def test_sem_tercas_vem_so_o_vento():
    _p, e = galpao(ys=())
    d, nome, avisos = ve.dados_do_edificio(e)
    assert nome == "" and avisos and d.v0 == 40.0


def test_ida_e_volta_sem_mexer_nao_muda_o_vento_geral():
    """cpi de 0,2 e −0,3 digitados voltam iguais; só a classe, que a calculadora acha pela dimensão, pode mudar."""
    _p, e = galpao()
    novo, mudancas, _avisos = levado(e)
    assert {m.campo for m in mudancas} <= {"Classe"}
    assert (novo.v0, novo.s1, novo.s3, novo.cpi_max, novo.cpi_min) == (e.vento.v0, e.vento.s1, e.vento.s3, 0.2, -0.3)


def test_leva_os_dados_e_o_resto_fica():
    _p, e = galpao()
    e.vento.observacao, e.vento.excentricidade = "nota", 7.5
    e.vento.casos[0].ca = 1.2
    novo, mudancas, avisos = levado(e, v0=45.0, categoria="II", s3=1.0, relevo=cv.VALE, aberturas=cv.ESTANQUE)
    assert (novo.v0, novo.origem_v0, novo.categoria, novo.s1, novo.cpi_max, novo.cpi_min) == (45.0, ve.ORIGEM, "II", 0.9, 0.0, -0.2)
    assert (novo.observacao, novo.excentricidade, novo.casos) == ("nota", 7.5, e.vento.casos)
    assert not validar_vento(novo)
    assert next(m for m in mudancas if m.campo == "V0").depois == "45,0 m/s" and any("Ca digitado" in a for a in avisos)
    assert e.vento.v0 == 40.0                                                       # quem grava é o comando da janela


def test_v0_que_faltava_e_s1_do_talude():
    _p, e = galpao(v0=0.0)
    d, _nome, avisos = ve.dados_do_edificio(e)
    assert any("V0" in a for a in avisos)
    novo, mudancas, _avisos = ve.vento_novo(e.vento, cv.calcular(ve.replace(d, v0=35.0)))
    assert next(m for m in mudancas if m.campo == "V0").antes == "não informado" and novo.v0 == 35.0
    r = cv.calcular(ve.replace(d, v0=35.0, relevo=cv.TALUDE))
    novo, _m, avisos = ve.vento_novo(e.vento, r)
    assert novo.s1 == pytest.approx(max(cv.s1(r.dados, z / 100) for z in range(589)), abs=0.01) and any("S1 só" in a for a in avisos)


def test_s1_digitado_no_edificio_nao_cai_sem_aviso():
    _p, e = galpao()
    e.vento.s1 = 1.1
    novo, _mudancas, avisos = levado(e)
    assert novo.s1 == 1.1 and any("S1 do edifício continua" in a for a in avisos)


def test_estrutura_aberta_nao_mexe_na_classe_nem_no_cpi():
    v = Vento(v0=40.0, classe="C", cpi_max=0.1, cpi_min=-0.1)
    novo, _mudancas, avisos = ve.vento_novo(v, cv.calcular(cv.DadosVento(tipo=cv.TORRE, altura=20.0, largura=2.0, largura_topo=1.0, indice=0.2, indice_topo=0.2)))
    assert (novo.classe, novo.cpi_max, novo.cpi_min) == ("C", 0.1, -0.1) and any("fechada" in a for a in avisos)


def test_o_edificio_recalcula_com_o_vento_levado():
    """As pressões crescem com Vk²: V0 de 40 para 48 m/s multiplica as forças por 1,44, com a mesma classe, terreno e cpi."""
    p, e = galpao()
    e.vento.classe = levado(e)[0].classe
    antes, _av = carregado(p, e)
    novo, mudancas, _avisos = levado(e, v0=48.0)
    assert [m.campo for m in mudancas] == ["V0"]
    e.vento = novo
    depois, _av = carregado(p, e)
    pares = [(a, d) for a, d in zip(antes.cargas, depois.cargas) if a.caso.startswith("V") and any(a.q)]
    assert pares
    for a, d in pares:
        assert (a.caso, a.barra_id) == (d.caso, d.barra_id) and d.q == pytest.approx([1.44 * q for q in a.q], rel=1e-6, abs=1e-9)


def test_o_que_o_edificio_nao_aceita_e_recusado():
    _p, e = galpao()
    with pytest.raises(ValueError, match="V0 deve estar"):
        levado(e, v0=65.0)


@pytest.mark.parametrize("banzos, u, normal", [
    ("2", (0.0, 1.0, 0.0), (1.0, 0.0, 0.0)), ("4", (0.0, 1.0, 0.0), (1.0, 0.0, 0.0)), ("2", (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))])
def test_pilares_trelicados_marcam_os_porticos_de_eixo_a_eixo(banzos, u, normal):
    """Pórticos a cada 5 m, com o pilar de dois banzos no vão, de quatro banzos e de dois banzos ao longo da cumeeira."""
    _p, e = galpao()
    e.pilares.clear()
    assert any("entre pórticos" in a for a in ve.dados_do_edificio(e)[2])
    for k, y in enumerate((0.0, B), 1):
        macro = cj.ConjuntoMetalico(f"PT{k}", cj.PILAR, [(0.0, y, 0.0), (0.0, y, H)], u=u, normal=normal,
                                    parametros={"linha": cj.CENTRO, "quantidade": 5, "espacamento": 5.0, "banzos": banzos})
        if u[0]:                                                                    # a repetição do conjunto corre na normal, aqui no vão
            for n in range(5):
                um = replace(macro, id=f"pt{k}{n}", nome=f"PT{k}{n}", pontos=[(5.0 * n, y, 0.0), (5.0 * n, y, H)], parametros={**macro.parametros, "quantidade": 1})
                cm.aplicar(e, cj.lancar(e, um))
        else:
            cm.aplicar(e, cj.lancar(e, macro))
    d, _nome, avisos = ve.dados_do_edificio(e)
    assert d.entre_porticos == pytest.approx(5.0) and not any("entre pórticos" in a for a in avisos)


def test_barras_com_a_funcao_pilar_marcam_os_porticos():
    _p, e = galpao()
    e.pilares = [p for p in e.pilares if p.x in (0.0, L)]
    for y in (0.0, B):
        for x in (5.0, 10.0, 15.0):
            e.barras_metalicas.append(bm.BarraMetalica(bm.proximo_nome(e), inicio=(x, y, 0.0), fim=(x, y, H), perfil="W 310 × 52,0", funcao=bm.PILAR))
    assert ve.dados_do_edificio(e)[0].entre_porticos == pytest.approx(5.0)


def test_arredondar_o_campo_nao_e_mudanca():
    _p, e = galpao(v0=42.55)
    e.vento.s3, e.vento.origem_v0 = 1.065, "mapa"
    novo, mudancas, _avisos = levado(e, v0=42.5, s3=1.06)
    assert {m.campo for m in mudancas} <= {"Classe"} and (novo.v0, novo.s3, novo.origem_v0) == (42.55, 1.065, "mapa")


# --- a janela -------------------------------------------------------------------------------------------------------
@pytest.fixture
def aberta(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    p, e = galpao()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(p)
    j.registro.executar("calculadora.vento")
    c = j._calculadora_vento
    qtbot.addWidget(c)
    qtbot.waitUntil(lambda: c.resultado is not None, timeout=60000)
    return j, p, p.edificios[0], c


def test_a_janela_le_leva_e_desfaz(aberta, monkeypatch):
    from estructo_ui.janelas import calculadora_vento as jv
    j, _p, e, c = aberta
    assert c.resultado.dados.comprimento == 20.0 and e.nome in c.lido.text()
    c.v0.setValue(45.0)
    monkeypatch.setattr(jv.DialogoLevar, "exec", lambda self: jv.QDialog.DialogCode.Rejected)
    assert not c.levar_ao_edificio() and e.vento.v0 == 40.0
    monkeypatch.setattr(jv.DialogoLevar, "exec", lambda self: jv.QDialog.DialogCode.Accepted)
    assert c.levar_ao_edificio() and e.vento.v0 == 45.0 and "Processe" in c.lido.text()
    assert not c.levar_ao_edificio() and "já está" in c.lido.text()
    j.pilha_configuracoes.undo()
    assert e.vento.v0 == 40.0
    assert c.ler_do_edificio() and c.v0.value() == 40.0


def test_so_grava_no_edificio_em_que_abriu(aberta):
    j, _p, e, c = aberta
    e.tipo_estrutura = pm.MOLDADA_NO_LOCAL
    assert not c.levar_ao_edificio() and "metálico" in c.lido.text()
    e.tipo_estrutura = pm.METALICA
    outro, _e = galpao()
    j.definir_projeto(outro)
    assert not c.levar_ao_edificio() and not c.ler_do_edificio()


def test_leitura_recusada_nao_leva_os_valores_padrao(aberta, monkeypatch):
    from estructo_ui.janelas import calculadora_vento as jv
    _j, _p, e, c = aberta
    monkeypatch.setattr(jv.DialogoLevar, "exec", lambda self: jv.QDialog.DialogCode.Accepted)
    e.vento.v0 = 70.0
    assert not c.ler_do_edificio() and "não foi lido" in c.lido.text()
    assert not c.levar_ao_edificio() and e.vento.v0 == 70.0
    e.vento.v0, e.vento.s3 = 50.0, 1.7
    assert c.ler_do_edificio() and c.resultado.dados.s3 == 1.7


def test_licenca_que_so_le_nao_muda(aberta, monkeypatch):
    from estructo_ui.janelas import calculadora_vento as jv
    j, _p, e, c = aberta
    monkeypatch.setattr(jv.DialogoLevar, "exec", lambda self: jv.QDialog.DialogCode.Accepted)
    monkeypatch.setattr(j, "_licenca_permite_edicao", lambda: False)
    c.v0.setValue(45.0)
    assert not c.levar_ao_edificio() and e.vento.v0 == 40.0 and "não mudou" in c.lido.text()


def test_calculadora_avulsa_nao_tem_os_botoes(qtbot):
    from estructo_ui.janelas.calculadora_vento import CalculadoraVento, QPushButton
    c = CalculadoraVento(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    assert not any("edifício" in b.text() for b in c.findChildren(QPushButton))
