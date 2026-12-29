"""J.9 (pendência do aceite do G05A): editar um elemento só numa ocorrência do tipo pelo painel Propriedades.

Teste de tela, sem cálculo. Oráculo à mão: o tipo tem 8 ocorrências; o valor digitado numa ocorrência fica só nela
(exceção), o tipo não muda, o Ctrl+Z volta, e o valor igual ao do tipo tira a exceção.
"""
import pytest

from estructo.modelo import Edificio, Material, Obra, Pavimento, Projeto, Secao
from estructo.modelo import comandos as cm
from estructo.modelo import pavimento_tipo as pt
from estructo.modelo.elementos import Laje, Pilar, Viga, sincronizar_lances
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.janelas import elementos as jel


def _projeto() -> Projeto:
    e = Edificio("Torre", "Residencial", pavimentos=[
        Pavimento("Térreo", 0.0, 3.0, "Térreo"), Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8),
        Pavimento("Cobertura", 26.04, 3.0, "Cobertura")])
    return Projeto(obra=Obra("X", autores=["A"]), edificios=[e], materiais=[Material("C30", "concreto", 30.0)],
                   secoes=[Secao("P 30x30", "retangular", {"b": 0.30, "h": 0.30})])


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(_projeto())
    e = j.projeto.edificios[0]
    tipo = e.pavimentos[1]
    p = Pilar("P1", x=0.0, y=0.0, nasce_pavimento_id=e.pavimentos[0].id, morre_pavimento_id=tipo.id)
    sincronizar_lances(e, p)
    assert j._executar_dominio(cm.criar(e, p, ""))
    assert j._executar_dominio(cm.criar(e, Viga("V1", b=0.14, h=0.40, pontos=[(0.0, 0.0), (4.0, 0.0)]), tipo.id))
    _planta(j, tipo.id)
    return j


def _planta(j, pav_id):
    j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(pav_id))
    assert j.pavimento_atual == pav_id


def _mostrar_pilar(j):
    j._selecionar_do_3d(frozenset({j.projeto.edificios[0].pilares[0].id}))


def _mostrar_viga(j):
    j._selecionar_do_3d(frozenset({j.projeto.edificios[0].pavimentos[1].vigas[0].id}))


def test_grupo_ocorrencia_so_na_planta_que_se_repete(janela):
    _mostrar_pilar(janela)
    assert "Ocorrência" in janela.inspector.grupos
    assert janela.inspector.campos["ocorrencia"].count() == 9               # todas + 8 ocorrências
    _planta(janela, janela.projeto.edificios[0].pavimentos[0].id)            # Térreo: uma ocorrência só
    _mostrar_pilar(janela)
    assert "Ocorrência" not in janela.inspector.grupos


def test_secao_do_pilar_so_na_ocorrencia_3_com_desfazer(janela):
    e = janela.projeto.edificios[0]
    tipo, p = e.pavimentos[1], e.pilares[0]
    b_tipo = p.lance(tipo.id).b
    _mostrar_pilar(janela)
    janela._aplicar_propriedades({"ocorrencia": 3})
    assert janela.inspector.objetos[0].ocorrencia == 3                      # o painel ficou na ocorrência 3
    assert not janela.inspector.campos["nome"].isEnabled()                  # o nome não varia por ocorrência
    assert janela.inspector.campos["b"].isEnabled()
    antes = janela.pilha_desfazer.count()
    janela._aplicar_propriedades({"b": b_tipo + 0.10})
    assert p.excecoes == {f"{tipo.id}#3": {"b": pytest.approx(b_tipo + 0.10)}}
    assert p.lance(tipo.id).b == b_tipo                                     # o tipo não muda
    assert janela.pilha_desfazer.count() == antes + 1                       # uma ação só no Ctrl+Z
    assert janela.inspector.objetos[0].get("b") == pytest.approx(b_tipo + 0.10)
    assert janela.inspector.objetos[0].get("excecoes_ocorrencia") == "b"
    janela.registro.executar("editar.desfazer")
    assert p.excecoes == {}


def test_valor_igual_ao_do_tipo_tira_a_excecao_e_todas_volta_ao_tipo(janela):
    e = janela.projeto.edificios[0]
    tipo, v = e.pavimentos[1], e.pavimentos[1].vigas[0]
    _mostrar_viga(janela)
    janela._aplicar_propriedades({"ocorrencia": 5})
    janela._aplicar_propriedades({"h": 0.60})
    assert v.excecoes == {f"{tipo.id}#5": {"h": 0.60}} and v.h == 0.40
    janela._aplicar_propriedades({"h": 0.40})                               # igual ao tipo
    assert v.excecoes == {}
    janela._aplicar_propriedades({"ocorrencia": jel.TODAS_OCORRENCIAS, "h": 0.50})   # de volta ao tipo
    assert v.h == 0.50 and v.excecoes == {}
    assert [pt.ler(v, tipo.id, n).h for n in (1, 5, 8)] == [0.50, 0.50, 0.50]


def test_laje_na_ocorrencia(janela):
    e = janela.projeto.edificios[0]
    tipo = e.pavimentos[1]
    laje = Laje("L1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)])
    assert janela._executar_dominio(cm.criar(e, laje, tipo.id))
    laje = tipo.lajes[-1]
    janela._selecionar_do_3d(frozenset({laje.id}))
    assert "Ocorrência" in janela.inspector.grupos
    janela._aplicar_propriedades({"ocorrencia": 2, "espessura": laje.espessura + 0.02})
    assert laje.excecoes == {f"{tipo.id}#2": {"espessura": pytest.approx(laje.espessura + 0.02)}}


def test_base_semirrigida_do_tipo_na_ocorrencia(janela):
    """MET.43c: a mola da placa é do tipo. Na ocorrência só se articula a base ou se volta a ela, e nunca se grava a opção da tela."""
    e = janela.projeto.edificios[0]
    p, k = e.pilares[0], f"{e.pavimentos[1].id}#1"
    for lance in p.lances:
        lance.perfil = "HP 250 × 62,0"
    p.semirrigidas = {"base": {"sj": 7000.0, "lateral_livre": False}}
    _mostrar_pilar(janela)
    janela._aplicar_propriedades({"ocorrencia": 1})
    lida = lambda: janela.inspector.objetos[0].get("base_articulada_portico")  # noqa: E731
    assert lida() == jel.MOLA
    janela._aplicar_propriedades({"base_articulada_portico": True})
    assert p.excecoes == {k: {"base_articulada_portico": True}} and lida() is True and p.semirrigidas
    janela._aplicar_propriedades({"base_articulada_portico": jel.MOLA})
    assert p.excecoes == {} and lida() == jel.MOLA and p.semirrigidas
