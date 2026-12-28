"""IU.RM1: abas da estrutura metálica na etapa Modelo.

Oráculo: pedido do Eng. Rodrigo de 26/12/2026 («organize os botões da ribbon para edifícios em estruturas metálicas») e os
limites de ACESSO-FERRAMENTAS, seção 5. A ribbon do edifício de concreto não muda.
"""
from dataclasses import replace

import pytest

from estructo.modelo import pre_moldado as pm
from estructo_ui import ribbon_aco as aco
from estructo_ui.ferramentas_metalicas import SO_NO_METALICO
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.ribbon import LIMITES, Ribbon
from estructo_ui.ribbon_dados import _p
from estructo_ui.ribbon_etapas import e02_modelo
from tests.test_edificio_metalico_met20a import _edificio, _projeto

ABAS = list(aco.ARRANJO)


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.resize(1366, 768)
    j.show()
    return j


def _declarados():
    return [i.id for g in e02_modelo.DECLARADA.abas[0].grupos if g.nome in aco.GRUPOS_DECLARADOS for i in g.itens]


def test_todo_comando_declarado_aparece_uma_vez():
    etapa = aco.organizar(e02_modelo.DECLARADA)
    proprios = [i.id for a in etapa.abas if a.nome in ABAS for g in a.grupos for i in g.itens if i.id not in a.copias]
    assert sorted(proprios) == sorted(_declarados())
    arranjados = [e for g in aco.ARRANJO.values() for es in g.values() for e in es if not e.startswith("=")]
    assert len(arranjados) == len(set(arranjados))


def test_comando_novo_sem_lugar_no_arranjo_nao_some():
    primeira, *demais = e02_modelo.DECLARADA.abas
    grupos = tuple(replace(g, itens=g.itens + (_p("metalica.novo", "Novo", "viga"),)) if g.nome == aco.GRUPO_DECLARADO else g
                   for g in primeira.grupos)
    etapa = aco.organizar(replace(e02_modelo.DECLARADA, abas=(replace(primeira, grupos=grupos), *demais)))
    ultimo = next(a for a in etapa.abas if a.nome == ABAS[0]).grupos[-1]
    assert ultimo.nome == aco.OUTRAS and "metalica.novo" in [i.id for i in ultimo.itens]


# rótulos dos PRs das frentes que ainda não chegaram à main: a aba tem de caber já com eles
DE_OUTRAS_FRENTES = {
    "metalica.abertura": "Porta ou janela", "metalica.posicao": "Posição do perfil", "metalica.conferir_modelo": "Conferir modelo",
    "metalica.telhas": "Telhas da cobertura", "metalica.telhas_parede": "Telhas da parede", "metalica.steel_deck": "Steel deck e painéis",
    "metalica.escada": "Escada metálica", "metalica.escada_lu": "Escada em L ou U", "metalica.escada_central": "Longarina central", "metalica.escada_marinheiro": "Escada marinheiro",
    "metalica.escada_helicoidal": "Escada helicoidal", "metalica.laje_mista": "Laje de steel deck", "metalica.curvar": "Curvar perfil",
    "metalica.carga_barra": "Carga em barra", "metalica.carga_no": "Carga em nó", "metalica.carga_plano": "Carga em plano",
    "metalica.editar_carga": "Editar carga", "metalica.tabela_cargas": "Tabela de cargas", "metalica.guarda_corpo": "Guarda-corpo", "metalica.piso": "Piso metálico", "metalica.numerar": "Numerar peças",
    "metalica.listas": "Listas e lotes", "metalica.lista_chapas": "Lista de chapas",
    "metalica.biblioteca_ligacoes": "Biblioteca de ligações"}


def test_com_todos_os_comandos_previstos_nada_vira_menu_em_1366(qtbot):
    declarados = set(_declarados())
    primeira, *demais = e02_modelo.DECLARADA.abas
    novos = tuple(_p(i, r, "viga") for i, r in DE_OUTRAS_FRENTES.items() if i not in declarados)
    ja = {i.id for g in primeira.grupos for i in g.itens}
    edicao = tuple(_p(f"editar.{k}", r, "mover") for k, r in (("dividir", "Dividir peças"), ("unir", "Unir peças"),
                   ("ajustar_ponta", "Ajustar ponta"), ("cortar", "Cortar")) if f"editar.{k}" not in ja)       # IU.TM2
    extra = {aco.GRUPO_DECLARADO: novos, "Modificar": edicao}
    grupos = tuple(replace(g, itens=g.itens + extra.get(g.nome, ())) for g in primeira.grupos)
    etapa = aco.organizar(replace(e02_modelo.DECLARADA, abas=(replace(primeira, grupos=grupos), *demais)))
    previstos = {e.lstrip("*") for g in aco.ARRANJO.values() for es in g.values() for e in es if not e.startswith("=")}
    assert previstos <= declarados | set(DE_OUTRAS_FRENTES)
    r = Ribbon((etapa,))
    qtbot.addWidget(r)
    r.resize(1366, r.height())
    r.show()
    for aba in (a for a in etapa.abas if a.nome in ABAS):
        assert len(aba.grupos) < LIMITES["grupos_por_aba"] and aco.OUTRAS not in [g.nome for g in aba.grupos]
        r.setCurrentIndex(r.nomes_das_abas().index(aba.nome))
        r.ajustar_grupos(1366)
        assert not any(g.recolhido for g in r._grupos if r.currentWidget().isAncestorOf(g)), aba.nome


def test_abas_so_no_edificio_metalico(janela):
    r = janela.ribbon
    janela.trocar_etapa(2)
    assert not set(ABAS) & set(r.nomes_das_abas())                     # sem projeto
    concreto, metal = _edificio("Concreto", pm.MOLDADA_NO_LOCAL), _edificio("Metal")
    janela.definir_projeto(_projeto(concreto, metal))
    combo = janela.barra_topo.pavimento
    combo.setCurrentIndex(combo.findData(concreto.pavimentos[1].id))
    janela.trocar_etapa(2)
    assert not set(ABAS) & set(r.nomes_das_abas()) and len(r.nomes_das_abas()) <= LIMITES["abas_por_etapa"]
    combo.setCurrentIndex(combo.findData(metal.pavimentos[1].id))
    assert r.nomes_das_abas()[1:3] == ABAS


def test_nada_vira_menu_na_tela_de_1366_e_a_copia_executa_o_comando(janela):
    janela.definir_projeto(_projeto(_edificio()))
    janela.trocar_etapa(2)
    r = janela.ribbon
    for nome in ABAS:
        assert janela.mostrar_aba(nome)
        r.ajustar_grupos(1366)
        pagina = r.currentWidget()
        grupos = [g for g in r._grupos if pagina.isAncestorOf(g)]
        assert grupos and not any(g.recolhido for g in grupos), nome
    # o comando repetido continua morando na aba do elemento
    assert janela.registro.obter("modelagem.viga").caminho == "Modelo › Vigas › Criar"
    pagina = r._paginas[next(a for a in r._paginas if a.nome == ABAS[0])]
    assert not pagina.isAncestorOf(r.botoes["modelagem.viga"])
    chamados = []
    r.comandoAcionado.connect(chamados.append)
    copia = next(g.botoes["modelagem.viga"] for g in r._grupos if pagina.isAncestorOf(g) and "modelagem.viga" in g.botoes)
    copia.click()
    assert chamados == ["modelagem.viga"]
    assert janela.registro.obter("metalica.tesoura").caminho == "Modelo › Estrutura metálica › Cobertura"
    assert set(_declarados()) <= SO_NO_METALICO
