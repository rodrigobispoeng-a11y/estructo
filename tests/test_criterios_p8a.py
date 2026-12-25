"""P.8a: critério com tipo de valor e categorias em grupos (regra geral do Eng. Rodrigo, 13/11/2026; PLANEJAMENTO 7.2).

Oráculo: as próprias regras de cada tipo, escritas aqui à mão (escolha só entre as opções; sim/não só booleano; lista
sem repetição e dentro das opções; cor no formato #RRGGBB; fonte e texto não vazios). A lista de bitolas padrão é a
dos diâmetros nominais da NBR 7480:2022 para barras CA-50 mais o fio de 5,0 mm do CA-60, como nos apps da família
(MuroCalc, SapataCalc).
"""
import dataclasses
import json

import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio, Edificio, Obra, Projeto, validar, ERRO


def _def(tipo, padrao, opcoes=()):
    return cr.DefinicaoCriterio("teste", "Teste", "Teste", padrao, 0.0, 0.0, "adimensional", "—",
                                ("escritório", "edifício"), (), ("Gerais",), tipo, opcoes)


def test_tipos_validam_pelos_proprios_criterios():
    escolha = _def("escolha", "Rankine", ("Rankine", "Coulomb"))
    assert escolha.valido("Coulomb") and not escolha.valido("Terzaghi") and not escolha.valido(1.0)
    sim = _def("sim/não", True)
    assert sim.valido(False) and not sim.valido(1.0) and not sim.valido("sim")
    lista = _def("lista", (8.0, 10.0), (6.3, 8.0, 10.0))
    assert lista.valido((6.3, 10.0)) and lista.valido([8.0])          # lista lida do arquivo vem como list
    assert not lista.valido(()) and not lista.valido((8.0, 8.0)) and not lista.valido((9.0,))
    cor = _def("cor", "#28604D")
    assert cor.valido("#ffffff") and not cor.valido("28604D") and not cor.valido("#12345")
    fonte = _def("fonte", "OpenGost Type A")
    assert fonte.valido("Romans") and not fonte.valido("  ") and not fonte.valido(3.0)
    texto = _def("texto", "x")
    assert texto.valido("ABC") and not texto.valido("")
    numero = cr.POR_CHAVE["gama_c"]
    assert numero.tipo == "número" and numero.valido(1.5) and not numero.valido(True)
    with pytest.raises(ValueError):
        _def("tabela", 1.0)


def test_grandeza_de_todo_criterio_numerico_existe_nas_unidades():
    """Grandeza desconhecida («m» no lugar de «comprimento», VI.11f4e) derruba o campo na Central de critérios."""
    from estructo import unidades as u
    conhecidas = set(u.PERFIS[u.PERFIL_PADRAO])
    assert [d.chave for d in cr.POR_CHAVE.values() if d.tipo == "número" and d.grandeza not in conhecidas] == []


def test_ler_e_formatar_valor_na_tela():
    lista = _def("lista", (8.0,), (6.3, 8.0, 12.5))
    assert cr.ler_valor(lista, "6,3; 12,5") == (6.3, 12.5)
    assert cr.formatar_valor(lista, (6.3, 12.5)) == "6,3; 12,5"
    sim = _def("sim/não", True)
    assert cr.ler_valor(sim, "não") is False and cr.formatar_valor(sim, True) == "sim"
    escolha = _def("escolha", "A", ("A", "B"))
    assert cr.ler_valor(escolha, "B") == "B"
    with pytest.raises(ValueError):
        cr.ler_valor(escolha, "C")
    with pytest.raises(ValueError):
        cr.ler_valor(lista, "6,3; abc")
    assert cr.faixa_texto(escolha) == "A, B"
    assert cr.faixa_texto(cr.POR_CHAVE["gama_c"]) == "1,000 a 2,000"


def test_bitolas_disponiveis_no_catalogo():
    d = cr.POR_CHAVE["bitolas_disponiveis"]
    assert d.tipo == "lista"
    assert d.padrao == (5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 22.0, 25.0, 32.0, 40.0)
    assert set(d.padrao) <= set(d.opcoes)
    assert "Preferências do usuário" in d.elementos and "Armações" in d.elementos
    # sobrescrita do escritório vence o padrão; o valor efetivo volta como tupla mesmo vindo de lista
    s = [Criterio("bitolas_disponiveis", [8.0, 10.0, 12.5], "escritório")]
    v = cr.valor_efetivo("bitolas_disponiveis", s, "NBR 6118:2023")
    assert v.valor == (8.0, 10.0, 12.5) and v.escopo == "escritório"
    assert cr.comparar_com_padrao(s, "NBR 6118:2023", "e1") == {"bitolas_disponiveis": (d.padrao, (8.0, 10.0, 12.5))}
    assert cr.comparar_com_padrao([Criterio("bitolas_disponiveis", list(d.padrao), "escritório")],
                                  "NBR 6118:2023", "e1") == {}


def test_validacao_do_projeto_e_arquivo(tmp_path):
    from estructo.modelo.arquivo_provisorio import abrir as ler, salvar
    e = Edificio("Torre")
    p = Projeto(obra=Obra("X"), edificios=[e], criterios=[Criterio("bitolas_disponiveis", (8.0, 9.0), "escritório")])
    erros = [x.mensagem for x in validar(p) if x.severidade == ERRO and x.caminho.startswith("criterios")]
    assert erros and "9" in erros[0]
    p.criterios[0].valor = (8.0, 10.0)
    assert not [x for x in validar(p) if x.severidade == ERRO and x.caminho.startswith("criterios")]
    caminho = tmp_path / "p.json"
    salvar(p, caminho)
    lido = ler(caminho)
    c = next(c for c in lido.criterios if c.chave == "bitolas_disponiveis")
    assert c.valor == (8.0, 10.0)


def test_grupos_cobrem_todas_as_categorias():
    nomes = [c for _, cats in cr.GRUPOS for c in cats]
    assert sorted(nomes) == sorted(cr.CATEGORIAS) and len(nomes) == len(set(nomes))
    for nova in ("Interface", "Aparência", "Layout", "Emissão", "Modelagem", "Muros", "Escadas",
                 "Preferências do usuário"):
        assert nova in cr.CATEGORIAS
    assert [g for g, _ in cr.GRUPOS] == ["Projeto e norma", "Interface e aparência", "Modelagem e análise",
                                         "Elementos", "Desenho e detalhamento", "Layout e emissão",
                                         "Preferências do usuário"]
    assert cr.do_grupo("Elementos") == sorted(set(cr.do_grupo("Elementos")), key=cr.do_grupo("Elementos").index)
    assert "gama_c" in cr.do_grupo("Elementos") and "bitolas_disponiveis" in cr.do_grupo("Preferências do usuário")
    with pytest.raises(ValueError):
        cr.do_grupo("Inexistente")


def test_central_edita_lista_e_mostra_grupos(qtbot):
    from estructo.modelo import Pavimento
    from estructo_ui.janelas.criterios import JanelaCriterios
    e = Edificio("Torre", pavimentos=[Pavimento("Tipo", 0.0, 3.0)])
    j = JanelaCriterios(Projeto(obra=Obra("X", autores=["Eng"]), edificios=[e]))
    qtbot.addWidget(j)
    j.mostrar_grupo("Preferências do usuário")
    assert j.visiveis() == ["bitolas_disponiveis"]
    j.mostrar_grupo("Elementos")
    assert "gama_c" in j.visiveis() and "bitolas_disponiveis" not in j.visiveis()
    j.mostrar_categoria("Muros")
    assert j.visiveis() == ["muros_malha_tamanho", "muros_kv", "muros_kh_relativo", "muros_base_engastada",
                            "muros_empuxo_repouso_travado",
                            "muros_gama_sat", "muros_sobrecarga_minima", "muros_fs_tombamento", "muros_fs_deslizamento", "muros_e_max",
                            # P.6h2: cortinas de estacas
                            "cortinas_metodo_ficha", "cortinas_seguranca", "cortinas_fp", "cortinas_gama_ficha",
                            "cortinas_provisoria", "cortinas_desloc_limite", "cortinas_ei_fator",
                            "cortinas_folga_fase_tirante",
                            # FR.9a (França 9505, D-1244): sugestão de estroncas
                            "cortinas_estronca_limite", "cortinas_vh_limite", "cortinas_estronca_secao",
                            "cortinas_vh_secao", "cortinas_vl_secao"]   # + P.6c8a, D-450, P.6h8
    j.mostrar_grupo("Preferências do usuário")
    j.adicionar()
    t = j.tabelas["bitolas_disponiveis"]
    assert t.modelo.linhas[0]["valor"] == "5; 6,3; 8; 10; 12,5; 16; 20; 22; 25; 32; 40"
    t.modelo.setData(t.modelo.index(0, 2), "8; 10; 12,5")
    c = next(c for c in j.criterios() if c.chave == "bitolas_disponiveis")
    assert c.valor == (8.0, 10.0, 12.5)
    assert j.barra.botao_aplicar.isEnabled()
    t.modelo.setData(t.modelo.index(0, 2), "8; 9")          # 9 mm não é bitola nominal
    assert not j.barra.botao_aplicar.isEnabled() and "bitolas" in j.pendencias.text().lower()


def test_biblioteca_do_escritorio_compara_lista_pelo_tipo(tmp_path):
    # revisão do P.8a, rodada 1: a lista volta do JSON como list e o projeto guarda tupla; precisa dar "igual"
    from estructo.modelo import biblioteca as bib
    p = Projeto(obra=Obra("X"), criterios=[Criterio("bitolas_disponiveis", (6.3, 8.0, 10.0), "escritório")])
    caminho = bib.salvar(bib.do_projeto(p, "Escritório"), tmp_path / "esc.json")
    lida = bib.abrir(caminho)
    assert lida.criterios[0].valor == (6.3, 8.0, 10.0)
    assert [d.acao for d in bib.comparar(p, lida) if d.chave == "bitolas_disponiveis"] == ["igual"]
    p.criterios[0].valor = (8.0, 10.0)
    assert [d.acao for d in bib.comparar(p, lida) if d.chave == "bitolas_disponiveis"] == ["substitui"]


@pytest.fixture
def criterio_sim_nao_de_edificio(monkeypatch):
    """Critério sim/não com escopo edifício só para o teste (os de liga e desliga entram no P.8c)."""
    d = cr.DefinicaoCriterio("teste_liga", "Teste: liga", "Teste", True, 0.0, 0.0, "adimensional", "—",
                             ("escritório", "edifício"), (), ("Gerais",), "sim/não")
    monkeypatch.setattr(cr, "CATALOGO", cr.CATALOGO + (d,))
    monkeypatch.setitem(cr.POR_CHAVE, "teste_liga", d)
    return d


def test_template_e_dados_do_edificio_com_criterio_nao_numerico(tmp_path, qtbot, criterio_sim_nao_de_edificio):
    from estructo.modelo import template_edificio as te
    e = Edificio("Torre")
    p = Projeto(obra=Obra("X"), edificios=[e], criterios=[Criterio("teste_liga", False, "edifício", e.id)])
    t = te.do_projeto(p, e)
    assert t.criterios["teste_liga"] is False
    lido = te.ler(te.salvar(t, tmp_path / "t.json"))
    novo = Edificio("Outro")
    p2 = Projeto(obra=Obra("Y"), edificios=[novo])
    te.aplicar_criterios(p2, novo, lido.criterios)
    assert [c.valor for c in p2.criterios if c.chave == "teste_liga"] == [False]
    # a aba de critérios dos Dados do edifício mostra o valor pelo tipo
    from estructo_ui.janelas.edificio import JanelaEdificio
    j = JanelaEdificio(e, projeto=p)
    qtbot.addWidget(j)
    t_ = j.tabela_criterios
    linha = next(r for r in range(t_.rowCount()) if t_.item(r, 0).text() == "Teste: liga")
    assert t_.item(linha, 1).text() == "não"
