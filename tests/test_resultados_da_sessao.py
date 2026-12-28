"""Revisão de 26/12/2026: o resultado de outro modelo, ou do processamento que deu erro, não fica na tela como se fosse o de agora."""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo import avisos as av
from estructo import execucao_global as eg
from estructo.modelo import Edificio, Folha, Obra, Pavimento, Projeto


def _projeto(nome: str) -> Projeto:
    e = Edificio(nome, pavimentos=[Pavimento("Tipo", 3.0, 3.0, "Tipo"), Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    e.folhas.append(Folha(titulo="F1"))
    return Projeto(obra=Obra(nome), edificios=[e])


@pytest.fixture
def janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(_projeto("Torre A"))
    return j


def test_outro_projeto_nao_herda_resultados_nem_a_folha_aberta(janela):
    from estructo_ui.navegador import alvo_do_item
    e = janela.projeto.edificios[0]
    janela.abrir_editor(alvo_do_item(("pavimento", e.id, e.pavimentos[0].id), janela._rotulos))
    janela.abrir_folha(e.id, e.folhas[0].id)
    janela.processamentos_pilares[e.id] = janela.processamentos_vigas[e.pavimentos[0].id] = object()
    janela.resultado_global = (e.id, NS(vigas={}), "", 1.0)
    assert janela.abas_centrais.count() == 3
    janela.definir_projeto(_projeto("Torre B"))
    assert not janela.processamentos_pilares and not janela.processamentos_vigas and janela.resultado_global is None
    assert [janela.abas_centrais.tabText(i) for i in range(janela.abas_centrais.count())] == ["Início", "Modelador • Torre B"]
    b = janela.projeto.edificios[0]
    janela.abrir_editor(alvo_do_item(("pavimento", b.id, b.pavimentos[0].id), janela._rotulos))
    assert janela.abas_centrais.count() == 2                        # o mesmo modelador, não um segundo


def test_mesmo_projeto_de_novo_guarda_os_resultados(janela):
    e = janela.projeto.edificios[0]
    janela.processamentos_pilares[e.id] = "pilares"
    janela.definir_projeto(janela.projeto)
    assert janela.processamentos_pilares == {e.id: "pilares"}


def test_grupo_que_deu_erro_larga_o_resultado_anterior(janela):
    e = janela.projeto.edificios[0]
    tipo, cobertura = (p.id for p in e.pavimentos)
    janela.processamentos_vigas.update({tipo: "velho", cobertura: "velho"})
    janela.processamentos_pilares[e.id] = janela.processamentos_blocos[e.id] = "velho"
    r = eg.ResultadoGlobal((eg.VIGAS, eg.PILARES), erros_vigas={tipo: "não resolve"}, erros={eg.PILARES: "sem pórtico"})
    janela._largar_processamentos_com_erro(e, r)
    assert janela.processamentos_vigas == {cobertura: "velho"}      # a cobertura não rodou de novo, nem os blocos
    assert not janela.processamentos_pilares and janela.processamentos_blocos == {e.id: "velho"}


def test_cada_processamento_tem_a_marca_do_modelo_dele(janela):
    e = janela.projeto.edificios[0]
    pav = e.pavimentos[0].id
    janela._marcar_processamentos(e, eg.ResultadoGlobal((), vigas={pav: "v"}, pilares="p"))
    assert not janela.processamento_desatualizado("processamentos_pilares", e.id)
    janela.projeto.registrar_alteracao()
    janela._marcar_processamentos(e, eg.ResultadoGlobal((), vigas={pav: "v"}))           # só as vigas, com o modelo mudado
    assert not janela.processamento_desatualizado("processamentos_vigas", pav)
    assert janela.processamento_desatualizado("processamentos_pilares", e.id)


def test_central_do_edificio_sem_as_vigas_de_outro(janela, monkeypatch):
    from estructo.vigas import central as vc
    outro = Edificio("Torre 2", pavimentos=[Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    janela.projeto.edificios.append(outro)
    e = janela.projeto.edificios[0]

    def proc(nome):
        return NS(vigas={nome: NS(ok=True, calculada=True, resultado_central=lambda pid: (nome, pid))},
                  snapshot=NS(diagnosticos=()), deslocamentos_absurdos=())
    janela.processamentos_vigas[outro.pavimentos[0].id] = proc("da torre 2")
    recebidos = []
    monkeypatch.setattr(vc, "registrar", lambda central, projeto, edificio, resultados: recebidos.extend(resultados))
    monkeypatch.setattr(av, "montar_central", lambda *a, **k: av.Central())
    monkeypatch.setattr(janela, "_gravar_resultados", lambda e=None: True)
    janela._aplicar_global(e, eg.ResultadoGlobal((eg.VIGAS,), vigas={e.pavimentos[0].id: proc("da torre 1")}))
    assert recebidos == [("da torre 1", e.pavimentos[0].id)]
