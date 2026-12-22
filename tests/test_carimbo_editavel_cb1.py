"""CB.1 (19/12/2026, pedido do Eng. Rodrigo): carimbo editável na emissão.

«Eu gostaria de poder editar livremente o carimbo das pranchas na emissão; os dados preenchidos ou modificados
manualmente ficam com uma cor vermelha na tela (mas são pretos na impressão).» e «deixe um campo de texto editável para
todos os dados do carimbo; ao clicar duas vezes em cima do carimbo abre a edição do mesmo (ou clicar com o direito e
editar dados do carimbo)».

Oráculo: o próprio pedido. O texto escrito à mão substitui o automático no carimbo e no DXF; só ele sai marcado como
manual (vermelho na tela); no DXF ele vai na camada do carimbo, sem cor própria (BYLAYER, preto na plotagem), como os
automáticos; o campo que volta ao valor automático deixa de ser manual.
"""
import copy

import pytest

from estructo.desenho import carimbo as cb
from estructo.desenho import folha as fl
from estructo.modelo.pranchas import CriteriosPranchas
from tests.test_carimbo_p7b import _projeto

ESCRITORIO = CriteriosPranchas(modelo_carimbo="Escritório")


def _folha(ed, conteudo="Armação de fundações"):
    return next(x for x in ed.folhas if x.conteudo == conteudo)


def test_campo_manual_substitui_o_automatico_e_so_ele_fica_marcado():
    projeto, ed, _ = _projeto()
    f = _folha(ed)
    auto = cb.dados_do_carimbo(projeto, ed, f, ESCRITORIO)
    assert auto["manuais"] == ()
    f.carimbo_manual = {"cliente": "João da Silva", "titulo": "Bloco B\nFundações\nFolha extra",
                        "autores_lista": "Fulano | Eng. Civil CREA 123"}
    d = cb.dados_do_carimbo(projeto, ed, f, ESCRITORIO)
    assert d["cliente"] == "João da Silva" and d["titulo"] == ["Bloco B", "Fundações", "Folha extra"]
    assert d["autores_lista"] == ["Fulano | Eng. Civil CREA 123"] and d["autores"] == "Fulano"
    assert d["manuais"] == ("autores", "autores_lista", "cliente", "titulo")
    assert d["obra"] == auto["obra"] and d["codigo"] == auto["codigo"]            # o resto continua automático
    # sem os manuais (a janela mostra o automático ao lado do editado)
    assert cb.dados_do_carimbo(projeto, ed, f, ESCRITORIO, manuais=False)["cliente"] == auto["cliente"]


def test_desenho_marca_so_os_textos_manuais():
    projeto, ed, _ = _projeto()
    f = _folha(ed)
    f.carimbo_manual = {"cliente": "João da Silva", "data": "19/12/2026"}
    p = fl.papel_da_folha(f, ESCRITORIO)
    el = [e for e in cb.desenhar(p, cb.dados_do_carimbo(projeto, ed, f, ESCRITORIO), ESCRITORIO) if e.tipo == "texto"]
    manuais = {e.texto for e in el if e.manual}
    assert manuais == {"JOÃO DA SILVA", "19/12/2026"}
    assert not any(e.manual for e in el if e.rotulo)
    # o carimbo provisório também marca o campo dele
    provisorio = CriteriosPranchas(modelo_carimbo="Provisório")
    p2 = fl.papel_da_folha(f, provisorio)
    el2 = cb.desenhar(p2, cb.dados_do_carimbo(projeto, ed, f, provisorio), provisorio)
    assert {e.texto for e in el2 if e.manual} == {"João da Silva", "19/12/2026"}


def test_dxf_sai_com_o_texto_manual_preto_na_camada_do_carimbo():
    from estructo.desenho import saida_folha as sf
    projeto, ed, _ = _projeto()
    f = _folha(ed)
    f.carimbo_manual = {"cliente": "João da Silva", "escala": "1:75"}
    dxf = sf.dxf_da_folha(projeto, ed, f, ESCRITORIO, escala="1:50")
    textos = {t.dxf.text: t for t in dxf.modelspace().query("TEXT")}
    manual, automatico = textos["JOÃO DA SILVA"], textos["PROPRIETÁRIO:"]
    assert manual.dxf.layer == automatico.dxf.layer
    assert manual.dxf.get("color", 256) == 256 == automatico.dxf.get("color", 256)      # BYLAYER: preto na plotagem
    assert "1:50" not in " ".join(textos)                       # a escala escrita à mão não é trocada pela da emissão


def test_campo_igual_ao_automatico_nao_e_manual():
    projeto, ed, _ = _projeto()
    f = _folha(ed)
    auto = cb.dados_do_carimbo(projeto, ed, f, ESCRITORIO, manuais=False)
    textos = {c: cb.texto_do_campo(auto, c) for c, _r, _m in cb.CAMPOS_EDITAVEIS}
    assert cb.manuais_editados(auto, textos) == {}
    textos["obra"] = "Outra obra"
    textos["titulo"] = textos["titulo"] + "\n"                       # linha vazia no fim não conta
    assert cb.manuais_editados(auto, textos) == {"obra": "Outra obra"}


def test_revisoes_escritas_a_mao():
    projeto, ed, _ = _projeto()
    f = _folha(ed)
    f.carimbo_manual = {"revisoes": "R00 | 01/12/2026 | Emissão inicial\nR01 | 19/12/2026 | Ajuste do carimbo"}
    d = cb.dados_do_carimbo(projeto, ed, f, ESCRITORIO)
    assert d["revisoes"] == [("R00", "01/12/2026", "Emissão inicial"), ("R01", "19/12/2026", "Ajuste do carimbo")]
    assert cb.texto_do_campo(d, "revisoes") == f.carimbo_manual["revisoes"]


def test_comando_editar_carimbo_nao_mexe_na_lista_e_recusa_campo_estranho():
    _, ed, _ = _projeto()
    f = _folha(ed)
    antes = copy.deepcopy(ed.folhas)
    novas = cb.editar_carimbo(ed.folhas, f.id, {"cliente": "X"})
    assert next(x for x in novas if x.id == f.id).carimbo_manual == {"cliente": "X"}
    assert [x.carimbo_manual for x in ed.folhas] == [x.carimbo_manual for x in antes]
    with pytest.raises(ValueError):
        cb.editar_carimbo(ed.folhas, f.id, {"nao_existe": "X"})
    with pytest.raises(ValueError):
        cb.editar_carimbo(ed.folhas, "outra", {"cliente": "X"})


def test_carimbo_manual_volta_do_arquivo(tmp_path):
    from estructo.modelo import arquivo
    projeto, ed, _ = _projeto()
    _folha(ed).carimbo_manual = {"cliente": "João da Silva", "titulo": "A\nB"}
    caminho = arquivo.salvar(projeto, tmp_path / "obra.estr")
    lido = arquivo.abrir(caminho)
    folha = next(x for e in lido.edificios for x in e.folhas if x.conteudo == "Armação de fundações")
    assert folha.carimbo_manual == {"cliente": "João da Silva", "titulo": "A\nB"}


# --- tela -----------------------------------------------------------------------------------------------------------
def _aba(qtbot):
    from estructo_ui.folha.vista_folha import AbaFolha
    projeto, ed, hist = _projeto()
    projeto.criterios_pranchas = ESCRITORIO
    f = _folha(ed)
    gravados = []

    def gravar(fid, manuais):
        gravados.append((fid, manuais))
        ed.folhas = cb.editar_carimbo(ed.folhas, fid, manuais)
        return True

    aba = AbaFolha(projeto, ed, f.id, hist.executar, editar_carimbo=gravar)
    qtbot.addWidget(aba)
    return aba, ed, f, gravados


def _ponto_no_carimbo(vista):
    from PySide6.QtCore import QPointF
    x0, y0, x1, y1 = vista.papel().carimbo
    return QPointF((x0 + x1) / 2, (y0 + y1) / 2)


def test_dois_cliques_no_carimbo_abrem_a_edicao_e_o_manual_fica_vermelho(qtbot):
    from estructo_ui.folha.vista_folha import COR_MANUAL
    aba, ed, f, gravados = _aba(qtbot)
    v = aba.vista
    pedidos = []

    def pedir(auto, editados, titulo):
        pedidos.append((auto["cliente"], dict(editados)))
        return {"cliente": "João da Silva"}

    v.pedir_dados_do_carimbo = pedir
    v.duplo_clique(_ponto_no_carimbo(v))
    assert pedidos and gravados == [(f.id, {"cliente": "João da Silva"})]
    textos = {i.text(): i for i in v.cena.items() if hasattr(i, "text") and callable(i.text)}
    assert textos["JOÃO DA SILVA"].brush().color().name().upper() == COR_MANUAL.upper()
    assert textos["PROPRIETÁRIO:"].brush().color().name().upper() != COR_MANUAL.upper()


def test_botao_direito_no_carimbo_tem_editar_dados(qtbot):
    aba, ed, f, gravados = _aba(qtbot)
    v = aba.vista
    v.pedir_dados_do_carimbo = lambda auto, editados, titulo: {}
    menu = v.menu_da_vista(_ponto_no_carimbo(v))
    assert menu is not None
    acao = next(a for a in menu.actions() if a.text() == "Editar dados do carimbo…")
    acao.trigger()
    assert gravados == []                         # nada mudou: nada gravado


def test_janela_pinta_o_campo_mudado_e_volta_ao_automatico(qtbot):
    from estructo_ui.janelas.carimbo import COR_MANUAL, JanelaCarimbo
    projeto, ed, _ = _projeto()
    f = _folha(ed)
    auto = cb.dados_do_carimbo(projeto, ed, f, ESCRITORIO, manuais=False)
    j = JanelaCarimbo(auto, {"obra": "Outra"})
    qtbot.addWidget(j)
    assert set(j.editores) == cb.CHAVES_EDITAVEIS
    assert j.manuais() == {"obra": "Outra"} and COR_MANUAL in j.editores["obra"].styleSheet()
    j.definir("cliente", "Fulano")
    assert j.manuais() == {"obra": "Outra", "cliente": "Fulano"}
    j.voltar_ao_automatico("obra")
    assert j.manuais() == {"cliente": "Fulano"} and COR_MANUAL not in j.editores["obra"].styleSheet()
    j.tudo_automatico()
    assert j.manuais() == {}


def test_janela_mostra_so_os_campos_do_modelo_e_guarda_os_outros(qtbot):
    from estructo_ui.janelas.carimbo import JanelaCarimbo
    projeto, ed, _ = _projeto()
    f = _folha(ed)
    auto = cb.dados_do_carimbo(projeto, ed, f, ESCRITORIO, manuais=False)
    campos = cb.campos_do_modelo(ESCRITORIO)
    assert {c for c, _r, _m in campos} == cb.CAMPOS_DO_MODELO["Escritório"]
    assert "fck" not in {c for c, _r, _m in campos}          # o carimbo do escritório não desenha o concreto
    # o manual de um campo que o modelo não mostra (gravado no outro modelo) fica, salvo «Tudo automático»
    j = JanelaCarimbo(auto, {"fck": "fck = 40 MPa", "cliente": "X"}, campos=campos)
    qtbot.addWidget(j)
    assert j.manuais() == {"fck": "fck = 40 MPa", "cliente": "X"}
    j.tudo_automatico()
    assert j.manuais() == {}
    # com o template, autores e escritório ficam desabilitados e o manual deles se mantém
    j2 = JanelaCarimbo(auto, {"autores_lista": "Outro"}, com_template=True, campos=campos)
    qtbot.addWidget(j2)
    assert not j2.editores["autores_lista"].isEnabled() and j2.manuais() == {"autores_lista": "Outro"}
