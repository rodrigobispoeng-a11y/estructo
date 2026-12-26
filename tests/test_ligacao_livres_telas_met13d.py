"""MET.13d: os enrijecedores e cortes livres na janela da calculadora. O cálculo tem os oráculos em test_ligacao_livres_met13d.py."""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.aco import ligacao_livres as ll
from estructo.aco import ligacao_tipos as lt
from estructo_ui.janelas import calculadora_ligacao_livres as cl
from estructo_ui.janelas import calculadora_ligacao_metalica as cj
from estructo_ui.janelas import vista_ligacao as vl


@pytest.fixture
def calc(qtbot):
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    c.enrijecedores.setValue(0)
    assert c.atualizar_previa()
    return c


def _textos(c) -> str:
    return " | ".join(i.text(0) for i in c._itens.values())


def test_acrescentar_editar_e_excluir(calc):
    assert not calc.livres.tirar_bt.isEnabled()
    calc.livres.acrescentar[cl.MORRIS].click()
    calc.livres.acrescentar[cl.ENRIJECEDOR].click()
    calc.livres.acrescentar[cl.ABERTURA].click()
    assert calc.atualizar_previa(), calc.erro.text()
    assert calc.item == "corte:0" and calc.livres.tirar_bt.isEnabled()
    assert "Enrijecedor Morris 1  ·  Pilar" in _textos(calc) and "Enrijecedor livre 2" in _textos(calc) and "Corte 1  ·  Alma (" in _textos(calc)

    calc.escolher_item("livre:0")
    calc.livres.x2.setValue(30)
    calc.livres.t.setValue(10)
    e = calc.dados().livres[0]
    assert (e.barra, e.x2, e.t) == ("Pilar", 30.0, 10.0) and calc.dados().livres[1].t != 10.0   # só o escolhido
    calc.livres.reto.setValue(0)                            # sem a dobra deixa de ser Morris
    assert calc.atualizar_previa() and "Enrijecedor livre 1" in _textos(calc)

    calc.livres.tirar_bt.click()
    assert len(calc.livres.enrijecedores) == 1 and calc.item == cj.VIGA and not calc.livres.tirar_bt.isEnabled()
    assert "livre:1" not in calc._itens and calc.atualizar_previa()


def test_formulario_mostra_so_o_que_vale(calc):
    calc.acrescentar_livre(cl.ENRIJECEDOR)
    lv = calc.livres
    form = lv.secoes[cl.LIVRE].layout_conteudo.itemAt(0).layout()
    assert form.isRowVisible(lv.x2) and form.isRowVisible(lv.reto) and not form.isRowVisible(lv.altura)
    lv.mesas.setCurrentIndex(lv.mesas.findData(ll.PRIMEIRA))
    assert not form.isRowVisible(lv.x2) and not form.isRowVisible(lv.reto) and form.isRowVisible(lv.altura)
    assert calc.atualizar_previa(), calc.erro.text()        # a altura de partida cabe
    calc.acrescentar_livre(cl.ABERTURA)
    form = lv.secoes[cl.CORTE].layout_conteudo.itemAt(0).layout()
    assert not form.isRowVisible(lv.corte_h) and form.labelForField(lv.corte_l).text() == "Diâmetro"
    lv.forma.setCurrentIndex(lv.forma.findData(ll.RETANGULAR))
    assert form.isRowVisible(lv.corte_h) and form.labelForField(lv.corte_l).text() == "Largura"


def test_trocar_a_ligacao_guarda_os_livres_e_diz_o_que_nao_cabe(calc):
    """Na emenda não há pilar: o enrijecedor dele fica na lista, e a mensagem diz o que falta."""
    calc.acrescentar_livre(cl.MORRIS)
    calc.tipo.setCurrentIndex(calc.tipo.findData(lt.EMENDA_TOPO))
    assert not calc.atualizar_previa() and "Pilar" in calc.erro.text()
    calc.escolher_item("livre:0")
    assert calc.livres.barra.currentData() == "Pilar" and "não existe nesta ligação" in calc.livres.barra.currentText()
    calc.livres.tirar_bt.click()
    assert calc.atualizar_previa(), calc.erro.text()


def test_morris_sem_barra_que_receba_diz_o_motivo(calc):
    calc.tipo.setCurrentIndex(calc.tipo.findData(lt.EMENDA_TOPO))
    calc.atualizar_previa()
    calc.acrescentar_livre(cl.MORRIS)
    assert not calc.livres.enrijecedores and "nenhuma recebe" in calc.erro.text()


def test_clique_no_3d_escolhe_o_enrijecedor(calc):
    calc.acrescentar_livre(cl.ENRIJECEDOR)
    calc.acrescentar_livre(cl.MORRIS)
    calc.atualizar_previa()
    calc.escolher_item(cj.VIGA)
    nome = next(q.nome for q in calc.ligacao().pecas if q.nome.startswith(f"{ll.NOME} 2"))
    calc.escolher(vl.CHAPAS, nome)
    assert calc.item == "livre:1"


def test_dois_lados_levam_os_mesmos_livres(calc):
    calc.acrescentar_livre(cl.MORRIS)
    calc.dois_lados.setChecked(True)
    assert calc.atualizar_previa(), calc.erro.text()
    calc.trocar_lado(True)
    p = calc.dados()
    assert len(p.livres) == 1 and sum(q.nome.startswith(ll.NOME) for q in lt.montar(p).pecas) == 4      # dois lados da alma, dois trechos


def test_memorial_descreve_todos(calc):
    calc.acrescentar_livre(cl.MORRIS)
    calc.acrescentar_livre(cl.ABERTURA)
    calc.livres.peca.setCurrentIndex(calc.livres.peca.findData("Viga alma"))
    calc.livres.corte_l.setValue(90)
    linhas = calc.livres.descrever().split("\n")
    assert len(linhas) == 2 and "com dobra a" in linhas[0] and "do meio da ligação" in linhas[0] and linhas[1].startswith("Corte 1: Alma (viga), redondo, ø 90 mm")


def test_excluir_um_enrijecedor_leva_os_cortes_dele_e_guarda_os_dos_outros(calc):
    lv = calc.livres
    lv.enrijecedores = [ll.Enrijecedor("Pilar", x, x) for x in (-350.0, -300.0, 300.0)]
    lv.cortes = [ll.Corte(f"{ll.NOME} {k} direito", 0.0, 0.0, ll.REDONDA, 30.0) for k in (1, 2)] + [ll.Corte("Viga alma", 200.0, 0.0, ll.REDONDA, 60.0)]
    calc._montar_arvore()
    assert calc.atualizar_previa(), calc.erro.text()
    altura = lambda n: lt.montar(calc.dados()).peca(f"{ll.NOME} {n} direito").aberturas[0][:, 2].mean()  # noqa: E731
    antes = altura(2)
    calc.escolher_item("corte:0")
    assert "não existe" not in calc.livres.peca.currentText()                                       # os enrijecedores livres estão na lista de peças
    calc.escolher_item("livre:0")
    lv.tirar_bt.click()
    assert [c.peca for c in lv.cortes] == [f"{ll.NOME} 1 direito", "Viga alma"] and altura(1) == pytest.approx(antes)


def test_abrir_a_ligacao_guardada_traz_os_livres(calc):
    calc.acrescentar_livre(cl.MORRIS)
    calc.acrescentar_livre(cl.ABERTURA)
    p = calc.dados()
    calc.abrir_dados(replace(p, livres=[], cortes=[]), 5.0, 5.0)
    assert not calc.livres and "livre:0" not in calc._itens
    calc.abrir_dados(p, 5.0, 5.0)
    assert {"livre:0", "corte:0"} <= calc._itens.keys() and calc.dados().livres == p.livres and calc.dados().cortes == p.cortes
    assert calc.atualizar_previa(), calc.erro.text()
