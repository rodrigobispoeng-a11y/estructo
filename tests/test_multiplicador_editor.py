"""Pedidos do Eng. Rodrigo (23/11/2026) no editor de armaduras: «botão de multiplicador: insere um texto ao lado do título
do detalhe no estilo (x2) e a tabela de quantitativo sai multiplicada»; «o multiplicador pode ser editado como um texto
convencional, e a tabela é atualizada de acordo com o valor informado»; «pode ser um texto separado do título».

Oráculo feito à mão, escala 1:50 (1 mm de papel = 0,05 m): ferro N1, 3 barras ø 10 de 2,00 m (C = 200 cm).
- Título «V1» em (1; 5), altura 5 mm: o «(x2)», de 3 mm impresso (pedido de 12h14), vai a
  (1 + (largura Romans de «V1» + 2 × 3) × 0,05; 5): a folga é de 2 alturas do próprio multiplicador.
- Tabela com multiplicador 2: N1 com 3 × 2 = 6 barras e comprimento total 6 × 200 = 1200 cm; nome «V1 (x2)».
- O texto editado para «(x5)»: 3 × 5 = 15 barras, 3000 cm."""
from __future__ import annotations

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import relacao_ferros as rf
from estructo.desenho.ferro_desenho import Ferro
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.modelo.elementos import DesenhoPlanta


def _doc():
    doc = dd.DocumentoDesenho(nome="V1", objetos=[
        dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], marca=1, bitola=10, quantidade=3), id="F"),
        dd.ObjetoDesenho(222, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(1.0, 5.0)], texto="V1", altura_texto=5.0),
                         id="T"),
        dd.ObjetoDesenho(220, tabela=rf.TabelaFerros(elemento="V1", origem=(10.0, 0.0), tipo="ferros"), id="TAB")],
        niveis=[dd.NivelDesenho(220, "Armaduras"), dd.NivelDesenho(222, "Título")])
    doc.escala = 50
    return doc


def _n1(doc):
    rep_linhas = [l for l in rf.tabela(doc, "V1")]
    assert len(rep_linhas) == 1
    return rep_linhas[0]


def test_multiplicador_ao_lado_do_titulo_e_tabela_multiplicada():
    doc = _doc()
    assert _n1(doc).quantidade == 3
    cd.aplicar(doc, cd.definir_multiplicador(doc, 2))
    assert doc.multiplicador == 2
    m = [o for o in doc.objetos if cd.e_multiplicador(o, doc)]
    assert len(m) == 1 and m[0].anotacao.texto == "(x2)" and m[0].id != "T"        # texto separado do título
    assert m[0].anotacao.altura_texto == 3.0                    # 3 mm impresso (23/11/2026 12h14)
    x = 1.0 + (largura_do_texto("V1", 5.0) + 2 * 3.0) * 0.05
    assert list(m[0].anotacao.pontos[0]) == pytest.approx([x, 5.0])
    assert doc.nivel(cd.N_MULTIPLICADOR).nome == "Indicações"
    # a tabela desenhada: 6 barras, 1200 cm, nome «V1 (x2)»
    rep = rf.desenho_do_objeto(next(o.tabela for o in doc.objetos if o.tabela is not None), doc, 50)
    textos = [t.texto for t in rep.textos]
    assert "V1 (x2)" in textos and "6" in textos and "1200" in textos
    # editado como texto comum: «(x5)» → 15 barras; desfazer volta a 2
    dif = cd.editar_anotacao(doc, m[0].id, texto="(x5)")
    cd.aplicar(doc, dif)
    assert doc.multiplicador == 5
    textos = [t.texto for t in rf.desenho_do_objeto(doc.objetos[2].tabela, doc, 50).textos]
    assert "V1 (x5)" in textos and "15" in textos and "3000" in textos
    cd.reverter(doc, dif)
    assert doc.multiplicador == 2
    with pytest.raises(cd.ComandoRecusado):
        cd.editar_anotacao(doc, m[0].id, texto="duas vezes")
    # 1 tira o texto
    cd.aplicar(doc, cd.definir_multiplicador(doc, 1))
    assert doc.multiplicador == 1 and not any(cd.e_multiplicador(o, doc) for o in doc.objetos)


def test_leitura_do_multiplicador():
    assert cd.valor_do_multiplicador("(x2)") == 2 and cd.valor_do_multiplicador("( X 12 )") == 12
    assert cd.valor_do_multiplicador("2X") == 2                     # o das pranchas antigas
    assert cd.valor_do_multiplicador("(x0)") is None and cd.valor_do_multiplicador("V1") is None


def test_multiplicador_selecionavel_no_editor():
    doc = _doc()
    doc.aplicacao = {"objetos": ["F", "T", "TAB"]}
    cd.aplicar(doc, cd.definir_multiplicador(doc, 3))
    m = next(o for o in doc.objetos if cd.e_multiplicador(o, doc))
    assert cd.selecionavel_no_editor(doc, m)
    assert cd.N_MULTIPLICADOR in cd.niveis_livres_no_editor(doc)


def test_multiplicador_depois_da_escala_na_linha_do_titulo():
    """«V1» e, na mesma linha, a seção «20/50» (2,5 mm) a 3 mm de papel do fim do nome: o multiplicador vai depois da
    seção, a 2 alturas do multiplicador (6 mm = 0,3 m) do fim dela."""
    doc = _doc()
    x_sec = 1.0 + (largura_do_texto("V1", 5.0) + 3.0) * 0.05
    doc.objetos.append(dd.ObjetoDesenho(221, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(x_sec, 5.0)], texto="20/50",
                                                                    altura_texto=2.5)))
    cd.aplicar(doc, cd.definir_multiplicador(doc, 2))
    m = next(o for o in doc.objetos if cd.e_multiplicador(o, doc))
    assert m.anotacao.pontos[0][0] == pytest.approx(x_sec + largura_do_texto("20/50", 2.5) * 0.05 + 0.3)


def test_nivel_240_ocupado_vai_para_outro():
    """Na viga, o 240 é o «Aviso de arranque de pilar»: o multiplicador vai para um nível «Indicações» próprio."""
    doc = _doc()
    doc.niveis.append(dd.NivelDesenho(240, "Aviso de arranque de pilar"))
    cd.aplicar(doc, cd.definir_multiplicador(doc, 2))
    m = next(o for o in doc.objetos if cd.e_multiplicador(o, doc))
    assert m.nivel != 240 and doc.nivel(m.nivel).nome == "Indicações"


def test_botao_multiplicador_e_duplo_clique_no_editor(qtbot, monkeypatch):
    from PySide6.QtWidgets import QInputDialog
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    doc = _doc()
    j = JanelaDocumentoProjeto(doc, None)
    qtbot.addWidget(j)
    assert any(k.endswith(".multiplicador") for k in j.ribbon.botoes)
    monkeypatch.setattr(QInputDialog, "getInt", staticmethod(lambda *_a, **_k: (2, True)))
    assert j.pedir_multiplicador()
    assert j.campos_alterados()["multiplicador"] == 2 and doc.multiplicador == 1      # o original só ao gravar
    m = next(o for o in j.vista.doc.objetos if cd.e_multiplicador(o, j.vista.doc))
    j.perguntar_texto = lambda *_a, **_k: "(x4)"
    assert j.editar_texto(m.id)
    assert j.vista.doc.multiplicador == 4
