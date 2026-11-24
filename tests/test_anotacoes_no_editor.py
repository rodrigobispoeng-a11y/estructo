"""Pedido do Eng. Rodrigo (23/11/2026): «todas as ferramentas de edição de texto, linhas, hachuras, eixos etc. do
modelador devem estar também disponíveis no editor de armaduras».

Oráculos feitos à mão (escala 1:50: 1 mm de papel = 0,05 m):
- cota linear de (0; 0) a (2; 0), linha em y = 0,5: horizontal ("horizontal"), DesenhoPlanta «Cota linear» com os 3 pontos;
- cota contínua: (0; 0)–(1; 0) na linha y = 0,5 e o clique (2; 0) cria a segunda de (1; 0) a (2; 0), mesma cadeia;
- eixo vertical de (0,3; 0) a (0,5; 3): o fim fica em x = 0,3 → linha (0,3; 0)–(0,3; 3), círculo de raio 0,25 (5 mm)
  com centro em (0,3; 3,25), nome «1»; o segundo eixo sai «2»;
- polígono de 6 lados, centro (0; 0), vértice (1; 0): o 2º vértice é (cos 60°; sen 60°) = (0,5; 0,866025);
- elipse de centro (0; 0), semieixos 1 (em x) e 0,5: 48 pontos, o de t = 90° é (0; 0,5)."""
from __future__ import annotations

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_documento as fd


def _rodar(doc, nome, pontos, **opcoes):
    f = fd.nova(nome, **opcoes)
    dif = None
    for p in pontos:
        dif = f.clicar(doc, [], p) or dif
    if dif is None:
        dif = f.concluir(doc)
    cd.aplicar(doc, dif)
    return f


def _doc():
    doc = dd.DocumentoDesenho()
    doc.escala = 50
    return doc


def test_cotas_eixos_formas_e_hachura_no_documento():
    doc = _doc()
    _rodar(doc, "Cota linear", [(0, 0), (2, 0), (1, 0.5)])
    cota = doc.objetos[-1].anotacao
    assert cota.tipo == "Cota linear" and cota.orientacao == "horizontal" and len(cota.pontos) == 3
    with pytest.raises(cd.ComandoRecusado):
        _rodar(doc, "Cota de raio", [(0, 0), (0, 0)])
    f = fd.nova("Cota contínua")
    for p in [(0, 0), (1, 0), (0.5, 0.5)]:
        dif = f.clicar(doc, [], p)
    cd.aplicar(doc, dif)
    cd.aplicar(doc, f.clicar(doc, [], (2, 0)))
    a, b = (o.anotacao for o in doc.objetos[-2:])
    assert [tuple(q) for q in b.pontos[:2]] == [(1.0, 0.0), (2.0, 0.0)] and a.cadeia == b.cadeia
    n = len(doc.objetos)
    _rodar(doc, "Eixo vertical", [(0.3, 0), (0.5, 3)])
    linha, circulo, nome = doc.objetos[n:n + 3]
    assert [v for p in linha.primitiva.pontos for v in p] == pytest.approx([0.3, 0.0, 0.3, 3.0])
    assert circulo.primitiva.raio == pytest.approx(0.25) and circulo.primitiva.pontos[0] == pytest.approx((0.3, 3.25))
    assert nome.anotacao.texto == "1"
    _rodar(doc, "Eixo horizontal", [(0, 5), (3, 5.4)])
    assert doc.objetos[-1].anotacao.texto == "2"
    _rodar(doc, "Polígono", [(0, 0), (1, 0)])
    assert doc.objetos[-1].primitiva.pontos[1] == pytest.approx((0.5, 0.866025), abs=1e-6)
    _rodar(doc, "Elipse", [(0, 0), (1, 0), (0.3, 0.5)])
    pts = doc.objetos[-1].primitiva.pontos
    assert len(pts) == 48 and pts[12] == pytest.approx((0.0, 0.5), abs=1e-9)
    _rodar(doc, "Hachura por contorno", [(0, 0), (1, 0), (1, 1)], padrao_hachura="Diagonal")
    h = doc.objetos[-1].anotacao
    assert h.tipo == "Hachura" and len(h.pontos) == 3 and h.opacidade == 1.0
    _rodar(doc, "Texto com chamada", [(0, 0), (1, 1)], texto="VER DETALHE")
    assert doc.objetos[-1].anotacao.tipo == "Chamada"
    assert dd.validar(doc) == []


def test_editor_tem_os_botoes_do_modelador(qtbot, tmp_path):
    from tests.test_editor_detalhe import _editor
    _j, ed = _editor(qtbot, tmp_path)
    for nome in ("Texto com chamada", "Tag", "Nota", "Nuvem de revisão", "Cota linear", "Cota contínua",
                 "Cota angular", "Hachura por contorno", "Eixo vertical", "Elipse", "Polígono", "Nível em vista"):
        assert nome in ed.botoes, nome
    ed.perguntar_texto = lambda *_a, **_k: "VER DETALHE"
    assert ed.usar("Texto com chamada")
    ed.vista.clicar_ponto((1.0, 1.0))
    ed.vista.clicar_ponto((2.0, 2.0))
    o = ed.vista.doc.objetos[-1]
    assert o.anotacao is not None and o.anotacao.tipo == "Chamada" and o.id in ed.vista.itens
    assert ed.usar("Cota linear")
    for p in ((0.0, 0.0), (2.0, 0.0), (1.0, 0.5)):
        ed.vista.clicar_ponto(p)
    o = ed.vista.doc.objetos[-1]
    assert o.anotacao.tipo == "Cota linear" and o.id in ed.vista.itens


def test_propriedades_do_selecionado_na_barra_lateral(qtbot, tmp_path):
    """Pedido de 23/11/2026: selecionar mostra as propriedades na barra lateral e elas mudam na hora (desfazer)."""
    from estructo.desenho.ferro_desenho import Ferro
    from estructo.modelo.elementos import DesenhoPlanta
    from tests.test_editor_detalhe import _editor
    _j, ed = _editor(qtbot, tmp_path)
    doc = ed.vista.doc
    doc.objetos += [dd.ObjetoDesenho(doc.niveis[0].numero, ferro=Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], marca=3,
                                                                       quantidade=2), id="F"),
                    dd.ObjetoDesenho(doc.niveis[0].numero, anotacao=DesenhoPlanta(
                        tipo="Hachura", pontos=[(0, 1), (1, 1), (1, 2)], padrao_hachura="Diagonal"), id="H")]
    ed.vista.redesenhar()
    ed.vista.selecionar(["F"])
    p = ed.propriedades
    assert p.campos["marca"].value() == 3 and p.campos["quantidade"].value() == 2
    p.campos["quantidade"].setValue(5)
    p.campos["quantidade"].editingFinished.emit()
    assert next(o for o in ed.vista.doc.objetos if o.id == "F").ferro.quantidade == 5
    ed.vista.selecionar(["H"])
    p.campos["padrao"].setCurrentText("Concreto")
    p.campos["transparencia"].setValue(40)
    p.campos["transparencia"].editingFinished.emit()
    h = next(o for o in ed.vista.doc.objetos if o.id == "H").anotacao
    assert h.padrao_hachura == "Concreto" and h.opacidade == pytest.approx(0.6)
    ed.vista.desfazer()
    assert next(o for o in ed.vista.doc.objetos if o.id == "H").anotacao.opacidade == pytest.approx(0.45)   # a de antes (padrão)


def test_barra_lateral_largura_constante_e_faixa_com_quantidade(qtbot, tmp_path):
    """Pedidos de 23/11/2026 19h38–19h39: a barra lateral não muda de largura com ou sem seleção; no ferro com faixa, o
    espaçamento recalcula a quantidade e a quantidade, o espaçamento (oráculo em test_espacamento_quantidade_faixa)."""
    from estructo.desenho.ferro_desenho import Ferro, faixa_de
    from estructo_ui.folha.edicao_documento import LARGURA_BARRA_LATERAL
    from tests.test_editor_detalhe import _editor
    _j, ed = _editor(qtbot, tmp_path)
    doc = ed.vista.doc
    doc.objetos.append(dd.ObjetoDesenho(doc.niveis[0].numero, ferro=Ferro(
        pontos=[(0.0, 0.0), (5.0, 0.0)], bitola=5.0, aco="60A", marca=2, faixa=[(1.0, -1.0), (1.0, 1.0), 0.12, 18]),
        id="F"))
    ed.vista.redesenhar()
    larguras = [ed.barra_lateral.width()]
    ed.vista.selecionar(["F"])
    larguras.append(ed.barra_lateral.width())
    p = ed.propriedades
    p.campos["espacamento"].setValue(10.0)
    p.campos["espacamento"].editingFinished.emit()
    assert faixa_de(next(o for o in ed.vista.doc.objetos if o.id == "F").ferro).quantidade == 22
    ed.vista.selecionar([])
    larguras.append(ed.barra_lateral.width())
    assert larguras == [LARGURA_BARRA_LATERAL] * 3


def test_editor_de_armaduras_sem_escolha_de_nivel_no_topo(qtbot, tmp_path):
    """Pedido de 23/11/2026 19h43: no editor de armaduras o desenho à mão vai sozinho ao «Desenho do usuário»; a escolha
    do nível sai da linha de cima e fica no quadro «Níveis» (aba Exibir)."""
    from estructo.desenho.ferro_desenho import Ferro
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    doc = dd.DocumentoDesenho(niveis=[dd.NivelDesenho(220, "Armaduras"), dd.NivelDesenho(221, "Nome das lajes")])
    doc.objetos.append(dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], marca=1), id="F"))
    j = JanelaDocumentoProjeto(doc)
    qtbot.addWidget(j)
    j.show()
    assert j.quadro_niveis is not None and j.nivel.window() is j.quadro_niveis and not j.nivel.isVisible()
    assert j.mostrar_quadro_niveis() and j.nivel.isVisible()
    j.quadro_niveis.hide()
    j.usar("Linha")
    j.vista.clicar_ponto((0.0, 1.0))
    j.vista.clicar_ponto((1.0, 1.0))
    j.vista.concluir_ferramenta()
    assert j.vista.doc.nivel(j.vista.doc.objetos[-1].nivel).nome == "Desenho do usuário"
