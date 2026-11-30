"""Menu Arquivo do editor de armaduras (pedido do Eng. Rodrigo, 23/11/2026): Novo (pergunta se salva, formato e desenho
limpo em rascunho), Abrir, Fechar, Salvar (o rascunho pede pavimento e pasta), Salvar como, Exportar DXF e PDF."""
from __future__ import annotations

import pytest

from estructo.desenho import arquivo_editor as ae
from estructo.desenho.arvore_detalhes import pasta_do_documento
from tests.test_detalhes_arvore_p7i import _com_detalhes
from tests.test_editor_documento_p3h import _doc, _janela


def _desenhar(j):
    assert j.usar("Ferro reto")
    j.vista.clicar_ponto((0.0, 0.40))
    j.vista.clicar_ponto((1.0, 0.40))
    j.vista.ativar_selecionar()


def test_menu_arquivo_com_as_opcoes(qtbot):
    j = _janela(qtbot, _doc())
    assert [a.text() for a in j.acoes_arquivo.values()] == [
        "Novo…", "Abrir…", "Fechar", "Salvar", "Salvar como…", "Exportar em DXF…", "Exportar em PDF…"]


def test_novo_pergunta_se_salva_e_pede_o_formato(qtbot):
    j = _janela(qtbot, _doc())
    j.show()
    _desenhar(j)
    j.perguntar_novo = lambda: ("Pilar", "P9", 25)
    j.perguntar_salvar_mudancas = lambda: "cancelar"
    assert not j.arquivo_novo() and j.isVisible()                    # cancelou: continua no desenho
    j.perguntar_salvar_mudancas = lambda: "nao"
    assert j.arquivo_novo()
    assert j.novo_pedido == ("Pilar", "P9", 25) and j.campos_alterados() == {}   # «Não»: o desenho atual não muda


def test_novo_com_salvar_grava_o_atual(qtbot):
    j = _janela(qtbot, _doc())
    _desenhar(j)
    j.perguntar_novo = lambda: ("Viga", "", 50)
    j.perguntar_salvar_mudancas = lambda: "sim"
    assert j.arquivo_novo()
    assert set(j.campos_alterados()) == {"objetos"}                  # a janela principal grava antes de abrir o novo


def test_rascunho_salvar_pede_pavimento_e_pasta(qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    j = JanelaDocumentoProjeto(ae.novo_documento("Laje", "L1"), rascunho=True)
    qtbot.addWidget(j)
    assert "rascunho" in j.windowTitle()
    j.perguntar_destino = lambda titulo: None
    assert not j.arquivo_salvar()                                     # sem destino não salva
    j.perguntar_destino = lambda titulo: {"nome": "L1", "pavimento_id": "pav1", "pasta": "lajes"}
    assert j.arquivo_salvar() and j.salvar_pedido["pasta"] == "lajes" and j.reabrir_pedido


def test_exportar_dxf_e_pdf(qtbot, tmp_path):
    j = _janela(qtbot, _doc())
    j.perguntar_arquivo_saida = lambda ext: str(tmp_path / f"s9.{ext}")
    assert j.arquivo_exportar_dxf() and (tmp_path / "s9.dxf").exists()
    assert j.arquivo_exportar_pdf() and (tmp_path / "s9.pdf").read_bytes().startswith(b"%PDF")


@pytest.fixture
def principal(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def test_novo_e_salvar_rascunho_entra_no_projeto(principal, monkeypatch):
    from estructo_ui.folha import editor_documento as ed_doc
    projeto, e, s1 = _com_detalhes()
    principal.definir_projeto(projeto)
    pav = e.pavimentos[0].id
    real = ed_doc.JanelaDocumentoProjeto
    abertos = []

    class Roteiro(real):
        def exec(self):
            abertos.append((self.vista.doc.tipo, self.rascunho))
            if len(abertos) == 1:                                     # o detalhe do projeto: Arquivo > Novo
                self.perguntar_novo = lambda: ("Viga", "V-nova", 50)
                self.arquivo_novo()
            elif len(abertos) == 2:                                   # o rascunho: desenha e salva com destino
                _desenhar(self)
                self.perguntar_destino = lambda t: {"nome": "V-nova", "pavimento_id": pav, "pasta": "desenhos"}
                self.arquivo_fechar = real.arquivo_fechar.__get__(self)
                self.perguntar_salvar_mudancas = lambda: "sim"
                self.arquivo_fechar()
            return self.result()
    monkeypatch.setattr(ed_doc, "JanelaDocumentoProjeto", Roteiro)
    n = len(e.documentos)
    principal.abrir_documento_do_projeto(e, s1.id)
    assert abertos == [(s1.tipo, False), ("armadura_viga", True)]
    assert len(e.documentos) == n + 1
    novo = e.documentos[-1]
    assert novo.nome == "V-nova" and novo.tipo == "armadura_viga" and len(novo.objetos) == 1
    assert pasta_do_documento(novo, {p.id for p in e.pavimentos}) == ("desenhos", pav)


def test_salvar_como_copia_e_original_fica(principal, monkeypatch):
    from estructo_ui.folha import editor_documento as ed_doc
    projeto, e, s1 = _com_detalhes()
    principal.definir_projeto(projeto)
    real = ed_doc.JanelaDocumentoProjeto
    abertos = []

    class Roteiro(real):
        def exec(self):
            abertos.append(self.vista.doc.id)
            if len(abertos) == 1:
                _desenhar(self)
                self.perguntar_destino = lambda t: {"nome": "S1 cópia", "pavimento_id": "", "pasta": "fundacoes"}
                self.arquivo_salvar_como()
            return self.result()
    monkeypatch.setattr(ed_doc, "JanelaDocumentoProjeto", Roteiro)
    antes = len(s1.objetos)
    principal.abrir_documento_do_projeto(e, s1.id)
    copia = e.documentos[-1]
    assert copia.nome == "S1 cópia" and copia.id != s1.id and len(copia.objetos) == antes + 1
    assert len(s1.objetos) == antes                                   # o original como estava
    assert abertos == [s1.id, copia.id]                               # continua na cópia
