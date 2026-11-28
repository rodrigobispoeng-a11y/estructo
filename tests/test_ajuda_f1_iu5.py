"""IU.5 (thread «Melhorar interface e usabilidade», 28/11/2026): a ajuda F1 e as dicas usam a explicação própria de
cada comando, nunca a frase genérica «Abre X: preencha ou confira os campos…»; a situação mostrada é a real."""
from estructo_ui.dicas_comandos import dica


def _janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    return j


def test_todo_comando_tem_explicacao_propria(qtbot):
    from estructo_ui.dicas_botoes import DICAS_BOTOES
    from estructo_ui.dicas_comandos import DICAS
    from estructo_ui.dicas_em_construcao import DICAS_EM_CONSTRUCAO, DICAS_ETAPAS, DICAS_GERAIS
    j = _janela(qtbot)
    extras = j.dicas_extras()
    fontes = (DICAS, extras, DICAS_BOTOES, DICAS_GERAIS, DICAS_ETAPAS, DICAS_EM_CONSTRUCAO)
    sem = [c.id for c in j.registro.todos() if not any(c.id in f for f in fontes)]
    assert sem == []
    for c in j.registro.todos():
        texto = dica(c, extras)
        assert "preencha ou confira os campos" not in texto, c.id
    novas = {**DICAS_GERAIS, **DICAS_ETAPAS, **DICAS_EM_CONSTRUCAO}
    assert all(len(t) <= 260 for t in novas.values())


def test_em_construcao_diz_o_que_vai_fazer_e_a_situacao_e_a_real(qtbot):
    from estructo_ui.ajuda_comandos import JanelaAjudaComandos
    from estructo_ui.dicas_em_construcao import DICAS_EM_CONSTRUCAO
    j = _janela(qtbot)
    for id_, texto in DICAS_EM_CONSTRUCAO.items():
        # a lista de em construção não guarda comando que já ficou pronto (a frase «Vai…» ficaria mentindo)
        assert not j.registro.implementado(id_), id_
        assert texto.startswith(("Vai ", "Calculadora ")), id_
    em_construcao = next(iter(DICAS_EM_CONSTRUCAO))
    ajuda = JanelaAjudaComandos(j.registro, j, extras=j.dicas_extras(), inicial=em_construcao)
    qtbot.addWidget(ajuda)
    html = ajuda.texto.toPlainText()
    assert DICAS_EM_CONSTRUCAO[em_construcao] in html and "em construção" in html
    assert not ajuda.botao_executar.isEnabled()
    assert ajuda.mostrar_comando("projeto.salvar")
    assert "pronto para uso" in ajuda.texto.toPlainText() and ajuda.botao_executar.isEnabled()


def test_comandos_do_arquivo_e_etapas_explicam_o_que_fazem(qtbot):
    j = _janela(qtbot)
    assert "assistente" in dica(j.registro.obter("projeto.novo"))
    assert "nome e a pasta" in dica(j.registro.obter("projeto.salvar"))
    assert "Vigas e lajes protendidas" in dica(j.registro.obter("etapa.10"))
