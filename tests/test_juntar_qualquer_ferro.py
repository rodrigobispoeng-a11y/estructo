"""Pedidos do Eng. Rodrigo (23/11/2026) no editor de armaduras:
- «Juntar ferros» e «Agrupar» valem para qualquer ferro (com dobras, fora do mesmo alinhamento), desde que da mesma
  categoria (negativo com negativo, positivo com positivo); os ferros escolhidos ficam realçados;
- ao esticar ou encurtar um ferro, o texto da descrição continua centralizado, em tempo real.

Oráculos feitos à mão:
- A = gancho para baixo à esquerda, reto em y = 1,00 de 0 a 2: [(0; 1,5), (0; 1,0), (2; 1,0)];
  B = reto em y = 1,20 de 1,5 a 4, gancho para baixo à direita: [(1,5; 1,2), (4; 1,2), (4; 0,7)].
  Junto, no alinhamento de A (y = 1,00): começo de A, fim de B descido 0,20: [(0; 1,5), (0; 1,0), (4; 1,0), (4; 0,5)];
- barra reta de 0 a 2 esticada até 3 pelo grip da ponta: meio do trecho de 1,0 para 1,5; o texto centrado em x = 1,0
  passa a centrado em x = 1,5 (anda 0,5); o texto de outra barra, centrado mais perto dela, fica."""
from __future__ import annotations

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import Ferro
from estructo.desenho.ferramentas_ferro import juntar_formas, juntar_no_documento
from estructo.modelo.elementos import DesenhoPlanta

A = [(0.0, 1.5), (0.0, 1.0), (2.0, 1.0)]
B = [(1.5, 1.2), (4.0, 1.2), (4.0, 0.7)]
JUNTO = [(0.0, 1.5), (0.0, 1.0), (4.0, 1.0), (4.0, 0.5)]


def _plano(pts):
    return [float(v) for p in pts for v in p]


def test_junta_ferros_com_dobras_em_alinhamentos_diferentes():
    pts, _pontas = juntar_formas(Ferro(pontos=A), Ferro(pontos=B))
    assert _plano(pts) == pytest.approx(_plano(JUNTO))
    pts, _pontas = juntar_formas(Ferro(pontos=A), Ferro(pontos=B[::-1]))       # desenhado ao contrário
    assert _plano(pts) == pytest.approx(_plano(JUNTO))
    with pytest.raises(ValueError):
        juntar_formas(Ferro(pontos=A), Ferro(pontos=[(5.0, 0.0), (5.0, 3.0)]))   # direções diferentes


def _doc_viga():
    doc = dd.DocumentoDesenho(objetos=[
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=A, bitola=10, quantidade=3, marca=1), id="A"),
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=B, bitola=12.5, quantidade=2, marca=2), id="B"),
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, -1.0), (4.0, -1.0)], bitola=10, marca=3), id="P")])
    doc.aplicacao = {"elevacao_topo": 0.0}            # acima do topo: negativos; abaixo: positivos
    return doc


def test_juntar_e_agrupar_no_documento_pela_categoria():
    from estructo.desenho import ferramentas_documento as fd
    doc = _doc_viga()
    dif = juntar_no_documento(doc, "A", "B", True)
    (alt,) = dif.alterados
    assert _plano(alt.depois.ferro.pontos) == pytest.approx(_plano(JUNTO))
    assert (alt.depois.ferro.bitola, alt.depois.ferro.quantidade) == (12.5, 5)
    assert juntar_no_documento(doc, "A", "B", False).alterados[0].depois.ferro.quantidade == 3
    with pytest.raises(cd.ComandoRecusado, match="categoria"):
        juntar_no_documento(doc, "A", "P", True)                    # negativo com positivo
    f = fd.nova("Juntar ferros")
    f.raio_face = 0.05
    f.clicar(doc, [], (1.0, 1.01))
    with pytest.raises(cd.ComandoRecusado, match="categoria"):
        f.clicar(doc, [], (2.0, -1.0))                              # o segundo clique já recusa
    f.clicar(doc, [], (3.0, 1.2))
    assert f.ids == ["A", "B"]
    realce = f.destacados(doc)                                      # os dois escolhidos, para a vista realçar
    assert [_plano(p.pontos) for p in realce] == [_plano(A), _plano(B)]


def _texto_centrado(doc, x, y, texto="2 N1 ø 10 C=200"):
    from estructo.desenho.fonte_romans import largura_do_texto
    w = largura_do_texto(texto, 2.5) * doc.escala / 1000.0
    return dd.ObjetoDesenho(1, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(x - w / 2, y)], texto=texto,
                                                      altura_texto=2.5))


def _centro(doc, o):
    from estructo.desenho.fonte_romans import largura_do_texto
    w = largura_do_texto(o.anotacao.texto, 2.5) * doc.escala / 1000.0
    return o.anotacao.pontos[0][0] + w / 2


def test_texto_acompanha_o_meio_do_ferro_esticado():
    doc = dd.DocumentoDesenho(objetos=[
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], marca=1), id="F"),
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, -0.6), (2.0, -0.6)], marca=2), id="G")])
    t1 = _texto_centrado(doc, 1.0, -0.3)                            # chamada de F, logo abaixo dele
    t2 = _texto_centrado(doc, 1.0, -0.9, "2 N2 ø 10 C=200")          # chamada de G, mais perto de G
    doc.objetos += [t1, t2]
    dif = cd.mover_vertice(doc, "F", 1, (3.0, 0.0), alinhado=True)
    cd.aplicar(doc, dif)
    novo = {o.id: o for o in doc.objetos}
    assert novo["F"].ferro.pontos[-1] == pytest.approx((3.0, 0.0))
    assert _centro(doc, novo[t1.id]) == pytest.approx(1.5)
    assert _centro(doc, novo[t2.id]) == pytest.approx(1.0)
    f = Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], meio_chamada=[1.0, 0.0])
    doc2 = dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(1, ferro=f, id="H")])
    cd.aplicar(doc2, cd.mover_vertice(doc2, "H", 1, (3.0, 0.0), alinhado=True))
    assert doc2.objetos[0].ferro.meio_chamada == pytest.approx([1.5, 0.0])


def test_vista_realca_e_mostra_o_arrasto(qtbot):
    from PySide6.QtCore import QPointF
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    doc = _doc_viga()
    doc.niveis = [dd.NivelDesenho(1, "Ferros")]
    v = VistaDocumento(doc)
    qtbot.addWidget(v)
    v.iniciar_ferramenta("Juntar ferros")
    antes = len(v._itens_previa)
    v.clicar_ponto((1.0, 1.0))
    assert len(v._itens_previa) == antes + 1                        # o primeiro ferro realçado
    v.clicar_ponto((3.0, 1.2))
    assert len(v._itens_previa) == antes + 2
    v.ativar_selecionar()
    v.selecionar(["P"])
    v._arrasto_vertice = ("P", 1, QPointF(0, 0))
    v._mostrar_arrasto(QPointF(400, 0))                             # longe do pressionar: há prévia
    assert v._itens_previa and not v.itens["P"].isVisible()
    v._limpar_previa()
    assert v.itens["P"].isVisible()
