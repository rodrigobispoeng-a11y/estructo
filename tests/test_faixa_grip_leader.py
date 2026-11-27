"""Pedido do Eng. Rodrigo (23/11/2026) no editor de armaduras: «o grip da cota move a leader também; a cota da faixa de
estribos só se desloca no alinhamento em que ela está distribuída».

Oráculo feito à mão (escala 1:50 do documento padrão, 1 mm de papel = 0,05 m):
- faixa horizontal de (0; 2) a (4; 2), forma do estribo embaixo; o grip da ponta direita (índice n + 1) arrastado para
  (5; 2,7) vai para (5; 2): a projeção no alinhamento da faixa (y = 2 fica);
- o traço de chamada da ponta direita, vertical de (4; 1,8) a (4; 2,2), passa pela ponta: anda 1,0 em x,
  (5; 1,8)–(5; 2,2); o da ponta esquerda, em x = 0, fica; uma linha vertical que não passa pela ponta (x = 4,5) fica;
- o texto da faixa centrado no meio (2; 2,15) passa a centrado em (2,5; 2,15)."""
from __future__ import annotations

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import Ferro
from estructo.modelo.elementos import DesenhoPlanta


def _doc():
    from estructo.desenho.fonte_romans import largura_do_texto
    estribo = Ferro(pontos=[(0.0, 0.0), (0.2, 0.0), (0.2, 0.4), (0.0, 0.4)], fechada=True, bitola=5, aco="60A", uso="estribo",
                    marca=8, tipo="estribo", faixa=[(0.0, 2.0), (4.0, 2.0), 0.2, 21])
    doc = dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(1, ferro=estribo, id="E")])
    doc.escala = 50
    w = largura_do_texto("N8 C/20", 2.5) * doc.escala / 1000.0
    doc.objetos += [
        dd.ObjetoDesenho(1, primitiva=Primitiva("Linha", [(4.0, 1.8), (4.0, 2.2)]), id="LD"),
        dd.ObjetoDesenho(1, primitiva=Primitiva("Linha", [(0.0, 1.8), (0.0, 2.2)]), id="LE"),
        dd.ObjetoDesenho(1, primitiva=Primitiva("Linha", [(4.5, 1.8), (4.5, 2.2)]), id="LX"),
        dd.ObjetoDesenho(1, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(2.0 - w / 2, 2.15)], texto="N8 C/20",
                                                   altura_texto=2.5), id="T")]
    return doc, w


def test_grip_da_faixa_no_alinhamento_leva_a_chamada_e_o_texto():
    doc, w = _doc()
    n = len(doc.objetos[0].ferro.pontos)
    cd.aplicar(doc, cd.mover_vertice(doc, "E", n + 1, (5.0, 2.7), alinhado=True))
    o = {x.id: x for x in doc.objetos}
    fx = o["E"].ferro.faixa
    assert [*fx[0], *fx[1]] == pytest.approx([0.0, 2.0, 5.0, 2.0])
    assert [v for p in o["LD"].primitiva.pontos for v in p] == pytest.approx([5.0, 1.8, 5.0, 2.2])
    assert [v for p in o["LE"].primitiva.pontos for v in p] == pytest.approx([0.0, 1.8, 0.0, 2.2])
    assert [v for p in o["LX"].primitiva.pontos for v in p] == pytest.approx([4.5, 1.8, 4.5, 2.2])
    assert o["T"].anotacao.pontos[0][0] + w / 2 == pytest.approx(2.5)
    assert o["T"].anotacao.pontos[0][1] == pytest.approx(2.15)


def test_vista_mostra_a_chamada_da_faixa_no_arrasto(qtbot):
    from PySide6.QtCore import QPointF
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    doc, _w = _doc()
    vista = VistaDocumento(doc)
    qtbot.addWidget(vista)
    vista.grips_alinhados = True
    n = len(doc.objetos[0].ferro.pontos)
    vista._arrasto_vertice = ("E", n + 1, QPointF(0, 0))
    vista.ponto_do_cursor = lambda pos: ((5.0, 2.7), None)
    vista._mostrar_arrasto(QPointF(100, 100))
    assert len(vista._itens_previa) == 3                  # o estribo, o traço da ponta e o texto
    vista._limpar_previa()


def test_ferro_esticado_sobre_outro_vai_para_a_fila_de_fora():
    """Pedido de 23/11/2026: «arrastar um ferro sobre o alinhamento de outros deve rearranjar a posição dele na
    vertical». Oráculo à mão, escala 1:50: fila = 9 mm de papel = 0,45 m. Negativos (acima do topo y = 0): N1 de 0 a 2
    e N3 de 3 a 6 em y = 1,0; N5 de 3 a 6 em y = 1,45 (a fila de fora já ocupada). N1 esticado até 4 cruza N3 e vai
    para y = 1,45; ali cruza N5 e vai para y = 1,90. O texto de N1 centrado em (1; 0,8) vai para (2; 1,7).
    Positivo (abaixo do topo): P1 de 0 a 2 e P2 de 3 a 6 em y = −1; P1 esticado até 4 desce para −1,45."""
    from estructo.desenho.fonte_romans import largura_do_texto
    doc = dd.DocumentoDesenho(objetos=[
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, 1.0), (2.0, 1.0)], marca=1), id="N1"),
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(3.0, 1.0), (6.0, 1.0)], marca=3), id="N3"),
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(3.0, 1.45), (6.0, 1.45)], marca=5), id="N5"),
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, -1.0), (2.0, -1.0)], marca=6), id="P1"),
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(3.0, -1.0), (6.0, -1.0)], marca=7), id="P2")])
    doc.aplicacao = {"elevacao_topo": 0.0}
    doc.escala = 50
    w = largura_do_texto("2 N1 ø 10", 2.5) * doc.escala / 1000.0
    doc.objetos.append(dd.ObjetoDesenho(1, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(1.0 - w / 2, 0.8)],
                                                                  texto="2 N1 ø 10", altura_texto=2.5), id="T"))
    cd.aplicar(doc, cd.mover_vertice(doc, "N1", 1, (4.0, 1.0), alinhado=True))
    o = {x.id: x for x in doc.objetos}
    assert [v for p in o["N1"].ferro.pontos for v in p] == pytest.approx([0.0, 1.9, 4.0, 1.9])
    assert (o["T"].anotacao.pontos[0][0] + w / 2, o["T"].anotacao.pontos[0][1]) == pytest.approx((2.0, 1.7))
    cd.aplicar(doc, cd.mover_vertice(doc, "P1", 1, (4.0, -1.0), alinhado=True))
    o = {x.id: x for x in doc.objetos}
    assert [v for p in o["P1"].ferro.pontos for v in p] == pytest.approx([0.0, -1.45, 4.0, -1.45])
    cd.aplicar(doc, cd.mover_vertice(doc, "N3", 1, (7.0, 1.0), alinhado=True))     # fila livre: fica
    o = {x.id: x for x in doc.objetos}
    assert [v for p in o["N3"].ferro.pontos for v in p] == pytest.approx([3.0, 1.0, 7.0, 1.0])


def test_niveis_travados_por_padrao_menos_ferros_e_distribuicao():
    """Pedido de 23/11/2026: no editor, todos os níveis travados, menos os dos ferros e o da faixa (221)."""
    doc = dd.DocumentoDesenho(niveis=[dd.NivelDesenho(220, "Ferros"), dd.NivelDesenho(221, "Distribuição"),
                                      dd.NivelDesenho(222, "Título"), dd.NivelDesenho(223, "Elevação")],
                              objetos=[dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 0.0), (1.0, 0.0)]), id="F"),
                                       dd.ObjetoDesenho(222, primitiva=Primitiva("Linha", [(0, 1), (1, 1)]))])
    cd.aplicar(doc, cd.travar_niveis_do_editor(doc))
    assert {n.numero: n.travado for n in doc.niveis} == {220: False, 221: False, 222: True, 223: True, 255: False}
    assert cd.nivel_do_usuario(doc) == 255                                     # «Desenho do usuário»
    vazio = dd.DocumentoDesenho(niveis=[dd.NivelDesenho(0, "Geral")])           # desenho à mão sem ferro: fica
    assert not cd.travar_niveis_do_editor(vazio).propriedades


def test_faixa_de_laje_nao_se_inclina_salvo_marcada():
    """Pedido de 23/11/2026: «ao arrastar uma faixa, ela não deve se inclinar; deve deslocar na direção de sua
    distribuição; a não ser que o ferro seja marcado como inclinado». Oráculo à mão: barra horizontal de (0; 0) a (4; 0);
    faixa de (2; −1) a (2,2; 1). O grip do fim arrastado a (2,5; 1,5) vai para (2; 1,5), na perpendicular à barra
    pela outra ponta. Marcada inclinada: projeção na reta da faixa, t = (0,5·0,2 + 2,5·2)/(0,2² + 2²) = 5,1/4,04 =
    1,262376 → (2 + 0,2t; −1 + 2t) = (2,252475; 1,524752)."""
    def doc_com(inclinada):
        f = Ferro(pontos=[(0.0, 0.0), (4.0, 0.0)], marca=1, faixa=[(2.0, -1.0), (2.2, 1.0), 0.15],
                  faixa_inclinada=inclinada)
        return dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(1, ferro=f, id="L")])
    for inclinada, esperado in ((False, (2.0, 1.5)), (True, (2.252475, 1.524752))):
        doc = doc_com(inclinada)
        cd.aplicar(doc, cd.mover_vertice(doc, "L", 3, (2.5, 1.5), alinhado=True))
        assert tuple(doc.objetos[0].ferro.faixa[1]) == pytest.approx(esperado, abs=1e-6)


def test_grip_do_meio_desliza_o_ferro_e_o_texto_ao_longo_da_faixa():
    """Pedido de 23/11/2026: «adicione grips para deslocar o ferro e o texto como um todo, ao longo da faixa».
    Oráculo à mão: barra de (0; 0) a (4; 0), faixa de (2; −1) a (2; 1); o grip do meio (2; 0), arrastado a (3; 0,5),
    leva a barra 0,5 para cima na direção da faixa (o x do cursor não conta): (0; 0,5)–(4; 0,5); a faixa fica; o texto
    centrado em (2; 0,2) vai para (2; 0,7); meio_chamada (2; 0) → (2; 0,5)."""
    from estructo.desenho.ferro_desenho import pontos_do_grip
    from estructo.desenho.fonte_romans import largura_do_texto
    f = Ferro(pontos=[(0.0, 0.0), (4.0, 0.0)], marca=1, faixa=[(2.0, -1.0), (2.0, 1.0), 0.15], meio_chamada=[2.0, 0.0])
    doc = dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(1, ferro=f, id="L")])
    doc.escala = 50
    w = largura_do_texto("N1", 2.5) * doc.escala / 1000.0
    doc.objetos.append(dd.ObjetoDesenho(1, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(2.0 - w / 2, 0.2)],
                                                                  texto="N1", altura_texto=2.5), id="T"))
    grips = pontos_do_grip(f)
    assert len(grips) == 5 and grips[4] == pytest.approx((2.0, 0.0))
    cd.aplicar(doc, cd.mover_vertice(doc, "L", 4, (3.0, 0.5), alinhado=True))
    o = {x.id: x for x in doc.objetos}
    assert [v for p in o["L"].ferro.pontos for v in p] == pytest.approx([0.0, 0.5, 4.0, 0.5])
    assert [v for p in o["L"].ferro.faixa[:2] for v in p] == pytest.approx([2.0, -1.0, 2.0, 1.0])
    assert o["L"].ferro.meio_chamada == pytest.approx([2.0, 0.5])
    assert (o["T"].anotacao.pontos[0][0] + w / 2, o["T"].anotacao.pontos[0][1]) == pytest.approx((2.0, 0.7))
    estribo = Ferro(pontos=[(0, 0), (1, 0), (1, 1), (0, 1)], fechada=True, uso="estribo", aco="60A", bitola=5,
                    faixa=[(0, 2), (4, 2), 0.2])
    assert len(pontos_do_grip(estribo)) == 6                      # estribo: sem o grip do meio


def test_so_ferros_e_textos_de_ferro_selecionaveis_no_editor():
    """Pedido de 23/11/2026: «somente o ferro e textos de ferros e faixas são selecionáveis»; a forma não se seleciona.
    Escala 1:50, 3 mm de papel = 0,15 m: o texto a 0,05 do ferro é dele; o «P1» a 1 m, não; a linha da forma, não; o
    texto do nível 229 (textos de armação), sim; o objeto desenhado à mão (fora dos gerados), sim."""
    doc = dd.DocumentoDesenho(objetos=[
        dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 0.0), (4.0, 0.0)]), id="F"),
        dd.ObjetoDesenho(221, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(1.0, 0.05)], texto="167",
                                                     altura_texto=2.0), id="V"),
        dd.ObjetoDesenho(221, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(1.0, -1.0)], texto="P1",
                                                     altura_texto=2.5), id="P"),
        dd.ObjetoDesenho(221, primitiva=Primitiva("Linha", [(0, -0.5), (4, -0.5)]), id="C"),
        dd.ObjetoDesenho(229, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(9.0, 9.0)], texto="N8",
                                                     altura_texto=2.0), id="A"),
        dd.ObjetoDesenho(221, primitiva=Primitiva("Linha", [(0, 5), (4, 5)]), id="M")])
    doc.escala = 50
    doc.aplicacao = {"objetos": ["F", "V", "P", "C", "A"]}
    sel = {o.id for o in doc.objetos if cd.selecionavel_no_editor(doc, o)}
    assert sel == {"F", "V", "A", "M"}


def test_ponto_do_meio_na_romans_nao_sai_interrogacao():
    """Pedido de 23/11/2026: «0,05tf·m/m» saía «0,05tf?m/m». O «·» é o ponto final a 0,4 da altura das maiúsculas:
    mesma largura que «.», traços do «.» subidos 0,4."""
    from estructo.desenho.fonte_romans import tracos_do_texto
    meio, largura = tracos_do_texto("·")
    ponto, largura_ponto = tracos_do_texto(".")
    assert largura == pytest.approx(largura_ponto)
    assert [y for pl in meio for _x, y in pl] == pytest.approx([y + 0.4 for pl in ponto for _x, y in pl])


def test_so_o_desenho_a_mao_troca_de_nivel():
    """Pedido de 23/11/2026: as layers padrão do detalhe gerado não se modificam; a linha desenhada à mão troca."""
    doc = dd.DocumentoDesenho(niveis=[dd.NivelDesenho(220, "Ferros"), dd.NivelDesenho(222, "Título"),
                                      dd.NivelDesenho(255, "Desenho do usuário")],
                              objetos=[dd.ObjetoDesenho(222, primitiva=Primitiva("Linha", [(0, 0), (1, 0)]), id="G"),
                                       dd.ObjetoDesenho(255, primitiva=Primitiva("Linha", [(0, 1), (1, 1)]), id="M")])
    doc.aplicacao = {"objetos": ["G"]}
    cd.aplicar(doc, cd.trocar_nivel(doc, ["M"], 220))
    assert next(o for o in doc.objetos if o.id == "M").nivel == 220
    with pytest.raises(cd.ComandoRecusado, match="nível padrão"):
        cd.trocar_nivel(doc, ["G"], 220)


def test_face_da_viga_e_traco_de_outro_ferro_ficam():
    """Pedido do Eng. Rodrigo (23/11/2026 19h29, laje): «ao arrastar a faixa da laje, a linha da viga está
    acompanhando». A face da viga passa pela ponta da faixa, mas é longa (6 m = 120 mm de papel a 1:50, mais que os
    20 mm de um traço de chamada): fica. Um traço curto de outro ferro (conjunto N9) também fica; o do próprio (N8) anda."""
    doc, _w = _doc()
    doc.objetos[0].conjunto = "N8"
    o = {x.id: x for x in doc.objetos}
    o["LD"].conjunto = "N8"
    doc.objetos += [
        dd.ObjetoDesenho(1, primitiva=Primitiva("Linha", [(4.0, -1.0), (4.0, 5.0)]), id="VIGA"),
        dd.ObjetoDesenho(1, primitiva=Primitiva("Linha", [(4.0, 1.9), (4.0, 2.1)]), id="N9", conjunto="N9"),
    ]
    n = len(doc.objetos[0].ferro.pontos)
    cd.aplicar(doc, cd.mover_vertice(doc, "E", n + 1, (5.0, 2.0), alinhado=True))
    o = {x.id: x for x in doc.objetos}
    assert [v for p in o["LD"].primitiva.pontos for v in p] == pytest.approx([5.0, 1.8, 5.0, 2.2])
    assert [v for p in o["VIGA"].primitiva.pontos for v in p] == pytest.approx([4.0, -1.0, 4.0, 5.0])
    assert [v for p in o["N9"].primitiva.pontos for v in p] == pytest.approx([4.0, 1.9, 4.0, 2.1])
