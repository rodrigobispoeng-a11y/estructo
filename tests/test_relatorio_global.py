"""Janela de ocorrências ao fim do processamento global (Eng. Rodrigo, 22/11/2026): «ao finalizar o processamento
global, deve ser aberta uma janela com a lista de erros: elementos sem dimensionamento, elementos com erro, etc.»

Oráculo: o próprio resultado do global montado à mão (cada processamento já validado diz se o elemento fechou); o
relatório só junta e classifica, e nenhum elemento que não fechou pode faltar na lista.
"""
from __future__ import annotations

from types import SimpleNamespace as NS

from estructo import execucao_global as eg
from estructo import relatorio_global as rg
from estructo.modelo import Edificio, Pavimento


def _edificio():
    return Edificio("R", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Tipo"),
                                                    Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])


def _resultado(ed):
    ter, cob = ed.pavimentos
    r = eg.ResultadoGlobal((eg.PORTICO, eg.VIGAS, eg.PILARES, eg.SAPATAS, eg.DETALHAR))
    r.vigas = {ter.id: NS(vigas={"v1": NS(ok=True, nome="V1", erro=None),
                                 "v2": NS(ok=False, nome="V2", erro="sem apoio")})}
    r.erros_vigas = {cob.id: "S2-MOLA-REGRA"}
    lance_ok = NS(erro=None, ok=True, nivel="Térreo")
    lance_falha = NS(erro="nenhum arranjo atende", ok=False, nivel="Cobertura")
    r.pilares = NS(pilares={"p1": NS(nome="P1", lances=[lance_ok, lance_falha])})
    r.sapatas = NS(sapatas={"s1": NS(nome="S1", pavimento_id=ter.id, erro=None, ok=False,
                                     resultado=NS(solo_atende=False, flexao_atende=True, cortante_atende=True,
                                                  puncao_atende=None))},
                   alavancas={"a": NS(nome="VA1", ok=False, erro="bw < ap1 + 5 cm")})
    r.avisos_detalhes = ["Lajes maciças e treliçadas (esforços da grelha do pavimento): Cobertura L3: não detalhada "
                         "(laje nervurada fica para a L.10)",
                         "Vigas (esforços da grelha do pavimento): Térreo V1: Vão 1: As calculada (0,65 cm²) menor que "
                         "As,min (0,90 cm²): adotada As,min.",
                         # o mesmo elemento já listado como erro não se repete como «sem dimensionamento»
                         "Sapatas e vigas alavanca: VA1: sem o dimensionamento (bw < ap1 + 5 cm); sai com a armação "
                         "de partida"]
    return r


def test_lista_todo_elemento_que_nao_fechou():
    ed = _edificio()
    oc = rg.ocorrencias(ed, _resultado(ed))
    erros = {(o.etapa, o.local, o.elemento) for o in oc if o.gravidade == rg.ERRO}
    assert ("Vigas", "Cobertura", "") in erros                    # grelha que não resolve
    assert ("Vigas", "Térreo", "V2") in erros and ("Vigas", "Térreo", "V1") not in erros
    assert ("Pilares", "Cobertura", "P1") in erros and ("Pilares", "Térreo", "P1") not in erros
    assert ("Sapatas", "Térreo", "S1") in erros
    s1 = next(o for o in oc if o.elemento == "S1")
    assert "tensão no solo" in s1.mensagem and "flexão" not in s1.mensagem
    assert ("Sapatas", "Edifício", "VA1") in erros
    sem = [o for o in oc if o.gravidade == rg.SEM_DIMENSIONAMENTO]
    assert [(o.etapa, o.local, o.elemento) for o in sem] == [("Lajes maciças e treliçadas", "Cobertura", "L3")]
    assert sem[0].mensagem == "não detalhada (laje nervurada fica para a L.10)"     # local e elemento em colunas
    aviso = next(o for o in oc if o.gravidade == rg.AVISO)
    assert (aviso.etapa, aviso.local, aviso.elemento) == ("Vigas", "Térreo", "V1")
    # ordem: erros, depois sem dimensionamento, depois avisos
    assert [o.gravidade for o in oc] == sorted((o.gravidade for o in oc), key=rg.ORDEM_GRAVIDADE.index)
    assert rg.contagem(oc) == {rg.ERRO: 5, rg.SEM_DIMENSIONAMENTO: 1, rg.AVISO: 1}


def test_cancelado_e_passo_com_erro():
    ed = _edificio()
    r = eg.ResultadoGlobal((eg.PORTICO,), erros={eg.PORTICO: "o pórtico não monta"}, cancelado=True)
    oc = rg.ocorrencias(ed, r)
    assert [o.etapa for o in oc] == ["Processamento", "Pórtico espacial"]
    assert all(o.gravidade == rg.ERRO for o in oc)


def test_janela_filtra_e_resume(qtbot):
    from estructo_ui.janelas.relatorio_global import JanelaRelatorioGlobal
    ed = _edificio()
    j = JanelaRelatorioGlobal(rg.ocorrencias(ed, _resultado(ed)), duracao=125.0)
    qtbot.addWidget(j)
    assert not j.isModal()
    assert "5 erro(s), 1 elemento(s) sem dimensionamento e 1 aviso(s)" in j.resumo.text()
    assert "2 min 05 s" in j.resumo.text()
    assert {g for g, *_ in j.linhas()} == {rg.ERRO, rg.SEM_DIMENSIONAMENTO}     # padrão: sem os avisos
    j.filtro.setCurrentIndex(4)                                                # «Todas»
    assert len(j.linhas()) == 7


def test_janela_sem_erros_mostra_tudo(qtbot):
    from estructo_ui.janelas.relatorio_global import JanelaRelatorioGlobal
    j = JanelaRelatorioGlobal([rg.Ocorrencia(rg.AVISO, "Vigas", "Térreo", "V1", "As,min adotada")])
    qtbot.addWidget(j)
    assert "sem erros" in j.resumo.text() and len(j.linhas()) == 1


def test_processamento_global_abre_a_janela_ao_terminar(qtbot, monkeypatch):
    from estructo.modelo import Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import andamento as ja
    ed = _edificio()
    proj = Projeto(edificios=[ed])
    monkeypatch.setattr(ja.JanelaAndamento, "exec", ja.JanelaAndamento.executar_aqui)

    def falha(projeto, edificio, grupos, aviso=None, cancelar=None, processos=1, detalhar=False, pavimento=""):
        return eg.ResultadoGlobal((eg.VIGAS,), erros_vigas={edificio.pavimentos[1].id: "S2-MOLA-REGRA"})
    monkeypatch.setattr(eg, "executar", falha)
    monkeypatch.setattr(eg, "passos_do_plano", lambda *a, **k: (eg.VIGAS,))
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(proj)
    j.processar_global(eg.DIMENSIONAR["vigas"], "Dimensionar vigas", ed)
    rel = j.janela_relatorio_global
    assert rel is not None and rel.isVisible()
    assert rel.linhas() and rel.linhas()[0][:3] == (rg.ERRO, "Vigas", "Cobertura")


def test_carga_fora_do_portico_e_erro():
    """Auditoria de 24/12/2026: com a grelha do Tipo fora do pórtico, o P6 do edifício-exemplo cai de 2093 para 665 kN e tudo sai
    «atende»; o relatório não dizia nada de pilares e fundações. O texto vem do próprio `transferencia.avisos_de_fora`."""
    from estructo.analitico import transferencia as tr
    ed = _edificio()
    ter = ed.pavimentos[0]
    diag = [NS(codigo=tr.FORA, elemento_id=ter.id, mensagem=f"lajes fora do pórtico (ocorrência {k}, nível 0): a grelha da planta não "
               "resolve (S2-MOLA: sem apoio); pilares, vigas e fundações ficam sem a carga dessas lajes até a grelha resolver (VI.10d3a)")
            for k in (1, 2)]
    r = _resultado(ed)
    r.avisos_portico = ["DESAPRUMO: θa = 0,0033 rad", *tr.avisos_de_fora(ed, NS(diagnosticos=diag), "processamento global"),
                        "processamento global sem a transferência das grelhas (memória)"]
    r.sapatas.avisos = list(r.avisos_portico)                     # repetidos nas fundações: uma linha só
    linhas = [(o.gravidade, o.local, o.mensagem) for o in rg.ocorrencias(ed, r) if o.etapa == "Pórtico"]
    assert [(g, local) for g, local, _m in linhas] == [(rg.ERRO, "Edifício"), (rg.ERRO, "Térreo")]
    assert "sem a transferência das grelhas" in linhas[0][2]
    assert "S2-MOLA: sem apoio" in linhas[1][2] and "sem a carga das lajes" in linhas[1][2]
