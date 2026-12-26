"""Do modelador no editor de armaduras (pedido do Eng. Rodrigo, 24/11/2026): Estender, Apagar, Selecionar semelhantes
e Detalhe típico na aba Modificar.

Oráculo (regras das ferramentas, à mão):
- Estender: só os vértices da seleção dentro da janela andam; linha de (0; 0) a (2; 0), janela de (1,5; −1) a
  (3; 1), do ponto (0; 0) ao (1; 0): a linha vai de (0; 0) a (3; 0);
- semelhantes: os ferros da mesma bitola e do mesmo aço do escolhido (os de outra bitola ficam de fora);
- detalhe típico desenhado a 1:25, inserido num documento a 1:50: fator 50/25 = 2 (mesmo tamanho no papel); a linha
  de (0; 0) a (1; 0) do detalhe, no ponto (5; 5), vai de (5; 5) a (7; 5);
- Apagar na ribbon: o ferro sai inteiro, como o Delete.
"""
from __future__ import annotations

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import documento as dd
from estructo.desenho import editor_modificar as em
from estructo.desenho import ferramentas_documento as fdo
from estructo.desenho.ferro_desenho import Ferro


def _doc():
    return dd.DocumentoDesenho(tipo="armadura_viga", nome="V1", escala=50, objetos=[
        dd.ObjetoDesenho(1, primitiva=dt.Primitiva("Linha", [(0.0, 0.0), (2.0, 0.0)]), id="L"),
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, 2.0), (2.0, 2.0)], bitola=10.0, marca=1), id="A"),
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, 3.0), (2.0, 3.0)], bitola=10.0, marca=2), id="B"),
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, 4.0), (2.0, 4.0)], bitola=12.5, marca=3), id="C")])


def test_estender_so_os_vertices_na_janela():
    doc = _doc()
    f = fdo.nova("Estender")
    for p in ((1.5, -1.0), (3.0, 1.0), (0.0, 0.0)):
        assert f.clicar(doc, ["L"], p) is None
    dif = f.clicar(doc, ["L"], (1.0, 0.0))
    cd.aplicar(doc, dif)
    linha = next(o for o in doc.objetos if o.id == "L").primitiva
    assert linha.pontos == [(0.0, 0.0), (3.0, 0.0)]
    assert f.terminou


def test_estender_pede_selecao_e_janela_com_area():
    doc = _doc()
    with pytest.raises(cd.ComandoRecusado):
        fdo.nova("Estender").clicar(doc, [], (0.0, 0.0))
    f = fdo.nova("Estender")
    f.clicar(doc, ["L"], (1.0, -1.0))
    f.clicar(doc, ["L"], (1.0, 1.0))
    f.clicar(doc, ["L"], (0.0, 0.0))
    with pytest.raises(cd.ComandoRecusado, match="largura"):
        f.clicar(doc, ["L"], (1.0, 0.0))


def test_semelhantes_mesma_bitola_e_aco():
    doc = _doc()
    assert em.semelhantes(doc, ["A"]) == ["A", "B"]
    assert em.semelhantes(doc, ["C"]) == ["C"]
    assert em.semelhantes(doc, ["L"]) == ["L"]
    with pytest.raises(cd.ComandoRecusado):
        em.semelhantes(doc, [])


def test_detalhe_tipico_no_tamanho_do_papel():
    doc = _doc()
    det = dt.DetalheTipico(nome="Gancho", escala=25, primitivas=[dt.Primitiva("Linha", [(0.0, 0.0), (1.0, 0.0)])])
    f = fdo.nova("Detalhe típico", detalhe=det, nivel=1)
    dif = f.clicar(doc, [], (5.0, 5.0))
    cd.aplicar(doc, dif)
    novos = [o for o in doc.objetos if o.id not in {"L", "A", "B", "C"}]
    assert len(novos) == 1 and novos[0].nivel == 1
    assert novos[0].primitiva.pontos == [pytest.approx((5.0, 5.0)), pytest.approx((7.0, 5.0))]
    assert not dd.validar(doc)
    with pytest.raises(cd.ComandoRecusado):
        fdo.nova("Detalhe típico", nivel=1)


# --- no editor -------------------------------------------------------------------------------------------------------
def test_botoes_na_aba_modificar_e_apagar(qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    doc = _doc()
    j = JanelaDocumentoProjeto(doc, None)
    qtbot.addWidget(j)
    for nome in ("estender", "apagar", "semelhantes", "detalhe_tipico"):
        assert f"editor.{nome}" in j.ribbon.botoes
    j.vista.selecionar(["A"])
    assert j.selecionar_semelhantes()
    assert set(j.vista.selecionados) == {"A", "B"}
    j.vista.selecionar(["C"])
    assert j.apagar_selecao()
    assert all(o.id != "C" for o in j.vista.doc.objetos)
    j.vista.selecionar([])
    assert j.apagar_selecao() and j.vista._escolha is not None   # sem seleção, pede o objeto (pedido 24/11)
