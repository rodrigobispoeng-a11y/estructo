"""Anexos pela tela (28/11/2026): botão «Adicionar anexo» do 3D (item existente e item novo com a vista), relatório
de compatibilização (anexar, remover, abrir) e PDF com o link. Oráculo: os bytes da cópia e as contagens à mão."""
from __future__ import annotations

import pytest

from estructo.modelo.anotacoes import Anotacao


@pytest.fixture
def jp(qtbot, tmp_path):
    from estructo.modelo import arquivo
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    j.caminho_projeto = str(tmp_path / ("obra" + arquivo.EXTENSAO))
    yield j
    for janela in list(j.janelas_3d):
        janela.close()


@pytest.fixture
def arquivo_pdf(tmp_path):
    p = tmp_path / "fora" / "planta hidraulica.pdf"
    p.parent.mkdir()
    p.write_bytes(b"%PDF-1.4 anexo")
    return str(p)


def test_botao_do_3d_sem_em_construcao(jp):
    j = jp.abrir_vista3d_em_janela(jp.projeto.edificios[0])
    b = j.barra_selecao.botoes["anexo"]
    assert b.isEnabled() and "construção" not in b.toolTip() and "anexo" in b.toolTip().lower()


def test_anexo_num_item_existente_com_desfazer(jp, arquivo_pdf, tmp_path):
    from estructo_ui.janelas.anotacoes import SubstituirAnotacoes
    e = jp.projeto.edificios[0]
    item = Anotacao("Prumada AF-1", disciplina="EST × HID")
    jp._configurar(SubstituirAnotacoes(jp.projeto, e, e.anotacoes + [item]))
    j = jp.abrir_vista3d_em_janela(e)
    vistas = []
    jp.pedir_arquivos_anexo = lambda: [arquivo_pdf]
    jp.escolher_item_anexo = lambda opcoes: vistas.append(opcoes) or opcoes[-1]
    j.anexoPedido.emit()
    assert vistas[0][0] == jp.NOVO_ITEM_ANEXO and vistas[0][-1].endswith("EST × HID · Prumada AF-1")
    [a] = [x for x in e.anotacoes if x.id == item.id]
    [x] = a.anexos
    assert x.nome == "planta hidraulica.pdf" and open(x.caminho, "rb").read() == b"%PDF-1.4 anexo"
    assert str(tmp_path / "obra-anexos") in x.caminho
    jp.pilha_configuracoes.undo()
    assert [x for x in e.anotacoes if x.id == item.id][0].anexos == []


def test_anexo_cria_item_com_a_vista(jp, arquivo_pdf):
    e = jp.projeto.edificios[0]
    j = jp.abrir_vista3d_em_janela(e)
    j.pedir_anotacao = lambda marcacoes, camera: Anotacao("Interferência na V5", disciplina="EST × ELE",
                                                          camera=camera, marcacoes=list(marcacoes))
    jp.escolher_item_anexo = lambda opcoes: opcoes[0]
    a = jp.anexar_do_3d(e, j, [arquivo_pdf])
    assert a.titulo == "Interferência na V5" and a.camera and [x.nome for x in a.anexos] == ["planta hidraulica.pdf"]
    assert jp.anexar_do_3d(e, j, []) is None


def test_relatorio_anexa_remove_e_pdf_tem_link(jp, arquivo_pdf, qtbot, tmp_path):
    from estructo.desenho.relatorio_compatibilizacao import gerar_pdf
    from estructo_ui.janelas.relatorio_compatibilizacao import JanelaRelatorioCompatibilizacao
    e = jp.projeto.edificios[0]
    e.anotacoes.append(Anotacao("Furo na laje L2", disciplina="EST × SAN"))
    r = JanelaRelatorioCompatibilizacao(jp.projeto, e, None)
    qtbot.addWidget(r)
    r.pasta_anexos = str(tmp_path / "anexos")
    r.abrir_disciplina("EST × SAN")
    r.escolher_item(r.itens()[0])
    assert r.lista_anexos.count() == 0 and r.botao_anexar.isEnabled() and not r.botao_abrir_anexo.isEnabled()
    assert not r.barra.botao_aplicar.isEnabled()                       # nada mudou: OK apagado
    [x] = r.anexar([arquivo_pdf])
    assert r.lista_anexos.count() == 1 and r.alterado() and r.barra.botao_aplicar.isEnabled()
    assert "1 anexo(s)" in " ".join(w.text() for w in r.cartoes_item[0].findChildren(__import__(
        "PySide6.QtWidgets", fromlist=["QLabel"]).QLabel))
    r.lista_anexos.setCurrentRow(0)
    assert r.botao_remover_anexo.isEnabled()
    pdf = tmp_path / "r.pdf"
    import copy
    com_anexo = copy.copy(e)
    com_anexo.anotacoes = r.anotacoes
    gerar_pdf(jp.projeto, com_anexo, str(pdf))
    assert b"/URI" in pdf.read_bytes() and b"planta" in pdf.read_bytes()     # o link do anexo no PDF
    assert r.remover_anexo(x.id) and r.lista_anexos.count() == 0
