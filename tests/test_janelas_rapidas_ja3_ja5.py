"""JA.3 a JA.5 (15/12/2026): a Central de critérios confere só os critérios a cada edição, com os mesmos erros que o
`validar` dava no caminho «criterios…»; Estilos de plotagem monta a tabela uma vez; a conversão do Esquema de plotagem
nasce quando a aba é mostrada."""

from estructo.modelo import (ERRO, Criterio, Edificio, Obra, Pavimento, Projeto, problemas_dos_criterios,
                             problemas_dos_criterios_pranchas, validar)
from estructo.modelo.pranchas import CriteriosPranchas
from estructo.desenho import estilos_plotagem as es
from estructo_ui.janelas import estilos_plotagem as jep


def _projetos():
    e = Edificio("Torre A", pavimentos=[Pavimento("Tipo", 0.0, 3.0)])
    pav = e.pavimentos[0]
    casos = [
        [],
        [Criterio("gama_c", 1.5, "escritório", ""), Criterio("flecha_denominador", 300.0, "edifício", e.id)],
        [Criterio("nao_existe", 1.0, "escritório", "")],
        [Criterio("gama_c", -3.0, "escritório", "")],
        [Criterio("flecha_denominador", 300.0, "edifício", "id-que-nao-ha")],
        [Criterio("flecha_denominador", 300.0, "pavimento", "id-que-nao-ha")],
        [Criterio("flecha_denominador", 300.0, "pavimento", pav.id)],
        [Criterio("flecha_denominador", 300.0, "elemento", "  ")],
        [Criterio("gama_c", 1.5, "escritório", ""), Criterio("gama_c", 1.4, "escritório", "")],
    ]
    for criterios in casos:
        yield Projeto(obra=Obra("X", autores=["Eng. Rodrigo"]), edificios=[e], criterios=criterios)
    ruim = CriteriosPranchas()
    for nome in vars(ruim):
        if isinstance(getattr(ruim, nome), (int, float)) and not isinstance(getattr(ruim, nome), bool):
            setattr(ruim, nome, -1)
    yield Projeto(obra=Obra("X", autores=["Eng. Rodrigo"]), edificios=[e], criterios_pranchas=ruim)


def test_erros_dos_criterios_iguais_aos_do_validar():
    """Oráculo: a regra antiga da Central (IU.F19), `validar(documentos=False)` filtrado pelo caminho «criterios»."""
    vistos = 0
    for p in _projetos():
        antigo = [(x.caminho, x.mensagem) for x in validar(p, documentos=False)
                  if x.severidade == ERRO and x.caminho.startswith("criterios")]
        novo = [(x.caminho, x.mensagem) for x in (*problemas_dos_criterios_pranchas(p), *problemas_dos_criterios(p))
                if x.severidade == ERRO]
        assert novo == antigo
        vistos += bool(antigo)
    assert vistos >= 6                                  # os casos ruins dão erro de fato


def test_estilos_de_plotagem_montam_a_tabela_uma_vez(qtbot, monkeypatch):
    feitas = []
    original = jep.JanelaEstilosPlotagem._montar_tabela
    monkeypatch.setattr(jep.JanelaEstilosPlotagem, "_montar_tabela", lambda self: (feitas.append(1), original(self)))
    j = jep.JanelaEstilosPlotagem(None, es.FORMAS)
    qtbot.addWidget(j)
    assert len(feitas) == 1 and j.tabela.rowCount() > 0


def test_conversao_do_esquema_nasce_ao_mostrar_e_da_o_mesmo(qtbot):
    from estructo.desenho import esquema_plotagem as ep
    from estructo_ui.janelas.esquema_plotagem import JanelaEsquemaPlotagem
    feito = ep.do_edificio({})
    feito.conversao[7] = ep.Conversao("#123456", 0.35)
    sob = ep.diferencas(ep.padrao(), feito)
    preguicosa = JanelaEsquemaPlotagem(sob)
    qtbot.addWidget(preguicosa)
    assert preguicosa._tabela_conversao.rowCount() == 0            # nada montado ao abrir
    montada = JanelaEsquemaPlotagem(sob)
    qtbot.addWidget(montada)
    montada.abas.setCurrentIndex(1)                                 # mostrar a aba monta
    assert montada._tabela_conversao.rowCount() == ep.NIVEIS[1]
    assert preguicosa.sobreposicao() == montada.sobreposicao() == sob
    assert preguicosa._tabela_conversao.rowCount() == 0             # ler o resultado não precisa montar
    preguicosa.restaurar_padrao()                                   # trocar o esquema antes de montar
    assert preguicosa.tabela_conversao.item(6, 2).text() == ep.padrao().pena_impressa(7).cor
    assert preguicosa.sobreposicao() == {}
