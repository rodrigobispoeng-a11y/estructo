"""MET.14i: chapas de mesa, tampa do pilar e reforço da alma no ajuste automático, no detalhe em DXF e na calculadora. O cálculo é conferido em
test_ligacao_mesas_met14i.py."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_mesas as ms
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacao_metalica_desenho as de
from estructo_ui.janelas import calculadora_ligacao_mesas as cm
from estructo_ui.janelas import calculadora_ligacao_metalica as cj

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
VIGA, PILAR = lt.Barra("Viga", se.secao("W 310 × 38,7"), ACO), lt.Barra("Pilar", se.secao("HP 250 × 62,0"), ACO)


def _p(como: str = ms.SOLDADAS, tampa: bool = False) -> lt.Parametros:
    p = ms.sugerir(VIGA, PILAR, como=como, tampa=tampa)
    p.casos = {"ELU 1": (0.0, 0.0, -40.0, 0.0, 60.0, 0.0)}
    return p


def _textos(p: lt.Parametros) -> list[str]:
    g = lt.montar(p)
    caso = lm.ResultadoCaso("ELU 1", 1.0, "", *(np.zeros(0),) * 3, {}, {}, np.zeros(6), 0.0)
    doc = de.documento(lm.Resultado(g, np.zeros(0), np.zeros(0), np.zeros(0), [caso], []), "LM1", de.perfis_dos(p))
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def test_ajuste_engrossa_a_solda_da_chapa_na_viga():
    """Cordões laterais de 3 mm e 60 kN·m: 60/0,310 = 194 kN em dois cordões de 170 mm dão 0,57 kN/mm na média, contra 0,6 · 485 · 2,12/1,35 = 457 N/mm resistentes. A perna
    cresce, sem passar de 12,5 − 1,5 = 11 mm na borda da chapa nem de 9,7 − 1,5 = 8,2 mm na da mesa da viga."""
    p = _p()
    p.mesas.solda = 3 / math.sqrt(2)
    a = aj.ajustar(p, 5.0, 5.0)
    assert a.ok, a.motivo
    assert 3 < a.parametros.mesas.solda * math.sqrt(2) <= 8.2 and p.mesas.solda == pytest.approx(3 / math.sqrt(2))
    assert any(m.o_que == "Perna da solda da chapa na viga" for m in a.mudancas)


def test_reforco_fino_demais_para_o_cordao_engrossa():
    """Cordão de 8 mm na borda de uma chapa de 6,3 mm, que só recebe 6,3 (6.2.6.2.2): a primeira comercial que o recebe é a de 9,5 mm, com 8,0."""
    p = _p()
    p.reforco_pilar, p.solda_alma = 6.3, 8 / math.sqrt(2)
    a = aj._Ajustador(p)
    assert a.acertar() == "" and a.p.reforco_pilar == 9.5


def test_solda_do_pilar_no_limite_da_folga_cresce_com_ela():
    """Perna de 5 mm com folga de 6: a perna maior pede folga de perna + 1, e os furos acompanham a ponta da viga."""
    p = _p()
    p.solda_mesa = 5 / math.sqrt(2)
    p = ms.com_folga(p, 6.0)
    a = aj._Ajustador(p)
    _, soldas = a._donos()
    assert soldas["Chapa de mesa superior, no pilar, por fora"] == (0, "solda_mesa")
    a._por("solda_mesa", 10 / math.sqrt(2), "teste")
    assert a.p.folga == 15.0 and a.p.furos.posicoes[0][0] == p.furos.posicoes[0][0] + 9
    lt.montar(a.p)
    assert [m.o_que for m in a.mudancas()] == ["Perna da solda das mesas", "Folga"]


def test_macro_do_3d_diz_que_nao_repete():
    with pytest.raises(il.NaoVaiAo3D, match="ainda não tem macro"):
        il.parametros(_p())
    p = lt.sugerir(lt.TOPO, VIGA, PILAR)
    p.casos, p.reforco_pilar = {"ELU 1": (0.0,) * 6}, 9.5
    with pytest.raises(il.NaoVaiAo3D, match="reforço"):
        il.parametros(p)


def test_simbolos_de_solda_das_chapas_deitadas():
    """Chapa de cima: três cordões, um em cada borda, chamados com um só lado e «TIP.»; a de baixo, os dois das bordas da mesa. O reforço fecha o contorno: o círculo de solda
    em toda a volta, uma vez por chapa."""
    p = _p()
    p.reforco_pilar, p.reforco_pilar_lados = 9.5, 2
    c = {(x.peca, x.em_volta): x for x in de.cordoes(lt.montar(p)) if x.pontos}
    cima, baixo, reforco = c["Chapa de mesa superior", False], c["Viga mesa inferior", False], c["Reforço do pilar direito", True]
    assert (cima.bordas, baixo.bordas, reforco.bordas) == (3, 2, 2) and not any(x.dois_lados for x in c.values())


def test_detalhe_da_tampa():
    """Tampa: 246 + 100 de balanço por 256 mm de largura. Chapa de cima, de 5 em 5 mm: da última fila mais 35 mm até o comprimento soldado."""
    p = _p(tampa=True)
    q, t, h = p.mesas, _textos(p), 1000 * PILAR.secao.h
    chapa = max(x for x, _ in q.furos_tampa.posicoes) + 35 + q.comprimento
    assert any(x.startswith("Tampa do pilar CH") and f"{h + 100:g}".replace(".", ",") in x for x in t)
    assert any(x.startswith("Chapa de mesa CH") and f"{chapa:g}" in x for x in t)
    assert any(x.startswith("Nervura da tampa CH") and "100 x 100" in x for x in t)


def test_cota_do_corte_e_da_chapa_simples_e_nao_do_reforco():
    p = _p()
    sem = _textos(p)
    p.reforco_pilar = 9.5
    com = _textos(p)
    dentro = f"{(310 - p.altura_chapa) / 2:g}"
    assert sem.count(dentro) == com.count(dentro) == 2


@pytest.fixture
def calc(qapp):
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    c.tipo.setCurrentIndex(c.tipo.findData(lt.CHAPAS_DE_MESA))
    yield c
    c.close()


def _como(c, dado) -> None:
    c.chapas_de_mesa.como.setCurrentIndex(c.chapas_de_mesa.como.findData(dado))


def test_calculadora_monta_os_tres_modos_e_a_tampa(calc):
    c, m = calc, calc.chapas_de_mesa
    visivel = lambda sec, w: c.secoes[sec].layout_conteudo.itemAt(0).layout().isRowVisible(w)
    for como, furos, chapas in ((ms.PARAFUSADAS, True, 2), (ms.SOLDADAS, False, 2), (ms.DIRETAS, False, 0)):
        _como(c, como)
        assert c.atualizar_previa(), c.erro.text()
        assert sum(q.nome.startswith("Chapa de mesa") for q in c._malha[0].pecas) == chapas
        assert visivel(cj.PARAFUSOS, c.mesa_colunas) is furos and visivel(cm.MESAS, m.perna) is (como == ms.SOLDADAS)
    m.com_tampa.setChecked(True)
    assert c.atualizar_previa() and any(q.nome == ms.TAMPA for q in c._malha[0].pecas)
    assert not c.secao_ligacao.layout_conteudo.itemAt(0).layout().isRowVisible(c.dois_lados)


def test_calculadora_guarda_e_abre_igual(calc):
    c, m = calc, calc.chapas_de_mesa
    m.com_tampa.setChecked(True)
    m.reforco.setValue(9.5)
    m.lados.setCurrentIndex(m.lados.findData(2))
    d = gd.guardar(c.dados())
    outra = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    outra.abrir_dados(gd.ler(d), 5.0, 5.0)
    assert gd.guardar(outra.dados()) == d and d["mesas"]["tampa"] > 0 and (d["reforco_pilar"], d["reforco_pilar_lados"]) == (9.5, 2)
    outra.close()


def test_reforco_e_do_pilar_nos_dois_lados(calc):
    c, m = calc, calc.chapas_de_mesa
    _como(c, ms.SOLDADAS)
    c.dois_lados.setChecked(True)
    assert cm.TAMPA not in c._itens and c.atualizar_previa(), c.erro.text()
    c.trocar_lado(True)
    m.reforco.setValue(12.5)
    c.trocar_lado(False)
    assert m.reforco.value() == 12.5 and c.dados().reforco_pilar == 12.5
    assert c.dados().outra.mesas.como == ms.SOLDADAS


def test_clique_no_3d_abre_o_item_da_peca():
    da = cm.MesasDaLigacao.da_peca
    assert (da("Tampa do pilar"), da("Nervura da tampa"), da("Reforço do pilar esquerdo"), da("Chapa de mesa inferior")) == (cm.TAMPA, cm.TAMPA, cm.REFORCO, cm.MESAS)
    assert da("Chapa simples") == "" and da("Enrijecedor superior direito") == ""


@pytest.mark.parametrize("de, para", [(ms.SOLDADAS, ms.DIRETAS), (ms.DIRETAS, ms.PARAFUSADAS)])
def test_com_duas_vigas_a_escolha_das_mesas_fica(calc, de, para):
    """As alturas dos enrijecedores mudam com o modo: a outra viga passa para ele também, em vez de desfazer a escolha."""
    _como(calc, de)
    calc.dois_lados.setChecked(True)
    _como(calc, para)
    assert calc.chapas_de_mesa.como.currentData() == para and calc.dados().outra.mesas.como == para
    assert calc.atualizar_previa(), calc.erro.text()


def test_reforco_recusa_enrijecedor_livre_no_pilar_com_aviso(calc):
    calc.acrescentar_livre("enrijecedor")
    assert calc.dados().livres[0].barra == "Pilar"
    calc.chapas_de_mesa.reforco.setValue(9.5)
    assert not calc.atualizar_previa() and "não recebe cortes nem enrijecedores livres" in calc.erro.text()


def test_perna_minima_que_nao_cabe_volta_como_motivo():
    """Perna de 3 mm com 4 mm de cada lado; a mínima, de 5, pediria 6: o ajuste diz o que falta em vez de cair."""
    p = _p()
    p.mesas.solda, p.mesas.largura_sup, p.mesas.largura_inf = 3 / math.sqrt(2), 157.0, 173.0
    assert "não deixa lugar para o cordão" in aj._Ajustador(p).acertar()


def test_memorial_conta_a_tampa_e_o_reforco(calc):
    p = _p(ms.PARAFUSADAS, tampa=True)
    p.reforco_pilar, p.reforco_pilar_lados = 9.5, 2
    t = calc.chapas_de_mesa.descrever(p)
    assert "soldada na viga e parafusada na tampa" in t and t.endswith("Reforço da alma do pilar de 9,5 mm, dos dois lados.")
