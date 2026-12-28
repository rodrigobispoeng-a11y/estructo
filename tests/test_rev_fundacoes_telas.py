"""REV (26/12/2026), telas de blocos, sapatas e tubulões: a janela não perde nem arredonda o que ninguém mudou, e o que está
na tela é do cálculo atual."""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.fundacoes.blocos import arranjos as ar
from estructo.fundacoes.blocos import cargas as cg
from estructo.fundacoes.blocos import edicao_trelica as et
from estructo.fundacoes.blocos.contrato import Esforcos, Estaca
from estructo.modelo import blocos as bl
from estructo_ui.ferramenta_isolada import ATUALIZADO, DESATUALIZADO


# ------------------------------------------------------------------ janelas de lançamento e edição
def test_aplicar_sem_mudar_nada_nao_arredonda_a_sapata(qapp):
    """A base centrada na resultante e a altura de 62,5 cm saíam arredondadas em 1 cm."""
    from estructo_ui.sapatas.lancamento import DialogoSapata
    v = {"tipo": "Isolada", "modo": "dimensoes", "b": 1.2345, "l": 2.0617, "altura": 0.625, "altura_borda": 0.255,
         "folga": 0.025, "aba": 0.40}
    d = DialogoSapata(v, pilares=[("P1", [(-0.1, -0.25), (0.1, -0.25), (0.1, 0.25), (-0.1, 0.25)])], editar="S1")
    assert {k: d.valores()[k] for k in v} == v
    d.b.setValue(1.30)
    assert d.valores()["b"] == 1.30 and d.valores()["l"] == 2.0617
    d.deleteLater()


def test_aplicar_sem_mudar_nada_nao_move_as_estacas(qapp):
    from estructo_ui.blocos.lancamento import DialogoBloco
    v = {"n": 4, "arranjo": ar.CATALOGO[4][0].nome, "diametro": 0.355, "espacamento": 3.125, "folga": 0.125,
         "altura": 0.775}
    d = DialogoBloco(None, v, editar="B1")
    assert {k: d.valores()[k] for k in v} == v
    d.deleteLater()
    pts = [(-0.63335, 0.0), (0.63335, 0.0), (0.0, 1.09702)]
    d = DialogoBloco(None, {"n": ar.NOME_LIVRE, "arranjo": ar.NOME_LIVRE, "diametro": 0.40, "estacas": pts}, editar="B1")
    assert d.estacas_livres() == pts
    d.tabela.item(0, 1).setText("-0,1")
    assert d.estacas_livres() == [(-0.63335, -0.1), *pts[1:]]
    d.deleteLater()


def test_posicao_ilegivel_nao_tira_a_estaca_do_bloco(qapp):
    """Com «1,2o» numa célula, «Aplicar» lançava o bloco sem aquela estaca."""
    from estructo_ui.blocos.lancamento import DialogoBloco
    pts = [(-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6)]
    d = DialogoBloco(None, {"n": ar.NOME_LIVRE, "arranjo": ar.NOME_LIVRE, "diametro": 0.40, "estacas": pts})
    assert d.botao_aplicar.isEnabled()
    d.tabela.item(2, 0).setText("0,6o")
    assert not d.botao_aplicar.isEnabled() and "E3" in d.erro_livre.text()
    d.tabela.item(2, 0).setText("0,7")
    assert d.botao_aplicar.isEnabled() and len(d.estacas_livres()) == 4
    d.deleteLater()


def test_editar_o_bloco_guarda_os_dados_das_estacas():
    velhas = [Estaca("E1", 0.0, 0.0, 0.40, comprimento=12.0, adm_compressao=900.0, inclinacao=5.0, azimute=180.0),
              Estaca("E2", 1.2, 0.0, 0.40, comprimento=12.0, adm_compressao=850.0, inclinacao=5.0)]
    novas = [Estaca("E1", 0.0, 0.0, 0.40), Estaca("E2", 1.4, 0.0, 0.40)]
    assert bl.manter_dados_das_estacas(novas, velhas) == [velhas[0], replace(velhas[1], x=1.4)]
    # mais estacas: vale o que era igual em todas; outro diâmetro: a carga admissível era da estaca antiga
    tres = bl.manter_dados_das_estacas([*novas, Estaca("E3", 2.8, 0.0, 0.40)], velhas)
    assert [(e.comprimento, e.inclinacao, e.adm_compressao) for e in tres] == [(12.0, 5.0, None)] * 3
    grossas = bl.manter_dados_das_estacas([replace(e, diametro=0.50) for e in novas], velhas)
    assert [(e.comprimento, e.adm_compressao, e.diametro) for e in grossas] == [(12.0, None, 0.50)] * 2


# ------------------------------------------------------------------ calculadoras
def test_esforco_ilegivel_nao_apaga_a_tabela_da_sapata(qapp):
    from estructo_ui.sapatas.calculadora import CalculadoraSapata
    c = CalculadoraSapata(esforcos={"G": Esforcos(N=600.0), "Q": Esforcos(N=200.0)})
    t = c.calculo.tabela
    q = t.item(1, 0).text()
    t.item(0, 0).setText("61x")
    assert not c.calcular() and "inválido" in c.erro.text()
    assert c.calculo.tabela.item(1, 0).text() == q and c.calculo.faixa_estado.estado == DESATUALIZADO
    c.calculo.tabela.item(0, 0).setText("61")
    assert c.calcular() and c.erro.text() == "" and c.calculo.faixa_estado.estado == ATUALIZADO
    c.deleteLater()


def test_editor_nao_abre_a_sapata_anterior(qapp):
    from estructo_ui.sapatas.calculadora import CalculadoraSapata
    c = CalculadoraSapata(esforcos={"G": Esforcos(N=600.0)})
    c.B.setValue(c.B.value() + 0.4)
    assert c.abrir_editor() is None and "Calcular" in c.erro.text()
    c.deleteLater()


def test_calcular_a_sapata_calcula_uma_vez(qapp, monkeypatch):
    from estructo.fundacoes.sapatas import calculo as sk
    from estructo_ui.sapatas.calculadora import CalculadoraSapata
    c = CalculadoraSapata(esforcos={"G": Esforcos(N=600.0)})
    vezes, original = [], sk.calcular_sapata
    monkeypatch.setattr(sk, "calcular_sapata", lambda *a, **k: vezes.append(1) or original(*a, **k))
    assert c.calcular() and len(vezes) == 1
    c.deleteLater()


@pytest.mark.parametrize("h, atende", [(0.60, False), (1.00, True)])           # baixa, a armadura não ancora
def test_faixa_da_sapata_que_nao_atende(qapp, h, atende):
    """«Atualizado» em verde com verificação que não atende lia como aprovado."""
    from estructo.fundacoes.sapatas import calculo as sk
    from estructo_ui.sapatas.calculadora import CalculadoraSapata
    c = CalculadoraSapata(esforcos={"G": Esforcos(N=600.0)})
    c.h1.setValue(h)
    c.h0.setValue(h if atende else 0.25)
    assert c.calcular()
    assert any(x.atende is False for x in sk.linhas_do_resultado(c.resultado)) != atende
    assert c.calculo.faixa_estado.estado == ATUALIZADO and c.calculo.faixa_estado.nao_atende != atende
    c.deleteLater()


def test_trelica_editada_continua_no_calcular_e_vai_ao_detalhe(qapp, monkeypatch):
    """A treliça editada na tela sumia no Calcular seguinte, e o detalhe exportado saía da treliça automática."""
    from estructo.fundacoes.blocos import calculo as ck
    from estructo_ui.blocos.calculadora import CalculadoraBloco
    c = CalculadoraBloco()
    e = et.EdicaoBarra("desligar", "E1", "E2", "")
    assert c.visualizador._editar("acrescentar", e, (e,))
    vistos, original = [], ck.calcular_bloco
    monkeypatch.setattr(ck, "calcular_bloco", lambda b, *a, **k: vistos.append(b.edicao_trelica) or original(b, *a, **k))
    from estructo_ui.exportar_calculadora import ErroExportacao
    try:
        c.documentos_do_detalhe()
    except ErroExportacao:                                      # sem a barra, a treliça pode não detalhar: só a entrada importa
        pass
    assert vistos == [(e,)]
    c.altura.setValue(1.20)
    c.calcular()
    assert c.visualizador.bloco.edicao_trelica == (e,)
    c.n.setCurrentIndex(c.n.findData(5))                        # outro arranjo: treliça automática
    c.calcular()
    assert c.visualizador.bloco.edicao_trelica == ()
    c.deleteLater()


def test_milhar_ambiguo_na_calculadora_de_bloco(qapp):
    """«1.100» valia 1,1 sem aviso; como nas outras janelas, a tela pede para esclarecer."""
    from estructo_ui.blocos.calculadora import CalculadoraBloco
    c = CalculadoraBloco()
    c.tabela.item(0, 0).setText("1.100")
    c.calcular()
    assert "inválido" in c.erro.text()
    c.tabela.item(0, 0).setText("1.100,5")
    assert next(x for x in c.casos() if x.nome == "G").esforcos["P1"].N == pytest.approx(1100.5 * 9.80665)
    c.deleteLater()


# ------------------------------------------------------------------ comparações do sólido 3D
def test_trocar_a_combinacao_larga_as_comparacoes_da_anterior(qapp, monkeypatch):
    from types import SimpleNamespace

    from estructo_ui.blocos import campo_tensoes as ct
    b = ar.bloco_padrao(ar.CATALOGO[4][0], 0.40, 1.0, 0.5, 0.5)
    cargas = [cg.Carregamento(n, {"P1": Esforcos(N=v)}) for n, v in (("ELU1", 1500.0), ("ELU2", 2500.0))]
    monkeypatch.setattr(ct.JanelaBlocoFlexivel, "calcular", lambda self: None)
    j = ct.JanelaBlocoFlexivel(b, cargas[0], envoltoria=SimpleNamespace(cargas=cargas))
    assert "kN" not in j.tab_modelos.horizontalHeaderItem(1).text()
    for t in (j.tab_modelos, j.tab_armaduras, j.tab_b5):
        t.setRowCount(4)
    j.nota_modelos.setText("R3: máx. 3 % na E1.")
    j.topologia = object()
    j.combinacao.setCurrentIndex(1)
    assert j.carga.nome == "ELU2" and j.topologia is None and j.nota_modelos.text() == ""
    assert [t.rowCount() for t in (j.tab_modelos, j.tab_armaduras, j.tab_b5)] == [0, 0, 0]
    j.deleteLater()
