"""Pedidos do Eng. Rodrigo no editor de armaduras (24/11/2026, 22h38 a 22h44 Cuiabá).

1. «As capturas (snaps) devem ficar sempre habilitadas para todos os objetos do desenho: ao mover a ponta de um
   ferro, inserir uma linha, polilinha, faixa, estribo». O grip arrastado usa os mesmos modos que as ferramentas
   (meio, perpendicular, mais próximo) e a linha da cota/faixa de distribuição dá snap.
2. «A ordem de utilização de um comando não importa»: com o ferro já selecionado o botão o usa; sem seleção, o botão
   pede o ferro.
3. «Selecionar dois ferros, clicar com o direito: duplicar, juntar, agrupar, apagar».
4. «Mover uma ponta de um ferro faz com que uma cota auxiliar surja em relação à face mais próxima».
5. «O botão de adicionar faixa deve criar uma faixa igual à de estribos, mas vazia».
6. «Ao mover um elemento, a prévia deve ficar junto ao cursor».

Oráculos à mão (documento a 1:50, 1 mm de papel = 0,05 m):
- Cota auxiliar: apoios pilar de 0,00 a 0,20 e de 4,00 a 4,20 m, viga apoiada de 2,00 a 2,20 m; barra em y = 1,0.
  Ponta em x = 3,20: faces 4,00 (0,80) e 0,20 (atravessa a viga do meio, fora) → 80 cm. Ponta em x = 1,00: 0,20 dá
  0,80 → 80 cm (4,00 atravessa a viga). Ponta em 0,03 (a menos de 5 cm da extremidade): amarrada, sem cota. Linha de
  cota a 4 mm = 0,20 m acima da barra (y = 1,20), de 3,20 − 1,8 mm (0,09) = 3,11 a 4,00 + 0,09 = 4,09.
- Faixa vazia na viga: traço perpendicular de meio comprimento 2 mm = 0,10 m: de (0; 1,9) a (0; 2,1).
- Mover com base em (0; 0) e cursor em (1; 0,5): a prévia do ferro de (0; 0)-(2; 0) vai a (1; 0,5)-(3; 0,5).
"""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPointF, Qt

from estructo.desenho import comandos_documento as cd
from estructo.desenho import cota_auxiliar as ca
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_documento as fd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.ferro_desenho import Ferro
from estructo.modelo.elementos import DesenhoPlanta


def _doc(**aplicacao):
    objs = [dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], marca=1), id="F1"),
            dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, -1.0), (2.0, -1.0)], marca=2), id="F2"),
            dd.ObjetoDesenho(221, primitiva=Primitiva("Linha", [(5.0, -3.0), (5.0, 3.0)]), id="L")]
    doc = dd.DocumentoDesenho(tipo="armadura_viga", nome="V1", escala=50, objetos=objs,
                              niveis=[dd.NivelDesenho(220, "Armaduras"), dd.NivelDesenho(221, "Textos")])
    doc.aplicacao = dict(aplicacao)
    return doc


@pytest.fixture
def vista(qtbot):
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    v = VistaDocumento(_doc())
    qtbot.addWidget(v)
    v.resize(800, 600)
    v.show()
    v.enquadrar()
    return v


def _pixel(v, x, y):
    return QPointF(v.canvas.mapFromScene(QPointF(x, y)))


# --- 1. capturas -------------------------------------------------------------------------------------------------
def test_grip_arrastado_usa_as_capturas_das_formas(vista):
    vista.definir_snaps(set())                                   # nenhuma captura ligada na barra
    assert "Perpendicular" not in vista.snaps_ativos()
    vista._arrasto_vertice = ("F1", 1, QPointF(0, 0))
    assert vista.SNAPS_NAS_FORMAS <= vista.snaps_ativos()
    # perto da linha vertical em x = 5: o grip para sobre ela (mais próximo/perpendicular) e o símbolo aparece
    ponto, snap = vista.ponto_do_cursor(_pixel(vista, 5.02, 0.0))
    assert snap is not None and ponto[0] == pytest.approx(5.0, abs=1e-6)
    assert vista.item_marcador_snap is not None and vista.item_marcador_snap.isVisible()
    vista._arrasto_vertice = None


def test_linha_da_cota_da_um_snap():
    from estructo_ui.desenho2d import documento_vista as dv
    cota = dd.ObjetoDesenho(221, anotacao=DesenhoPlanta(tipo="Cota linear", pontos=[(0.0, 0.0), (2.0, 0.0),
                                                                                      (1.0, 1.0)]))
    refs = dv.referencias_dos_objetos([cota], 50)
    pts = [tuple(round(c, 6) for c in p) for p in refs.pontos]
    # a linha de cota passa em y = 1 e, no estilo de cota dos detalhes (06/12/2026), 1,8 mm além das chamadas: 0,09 m a
    # 1:50 de cada lado
    assert (-0.09, 1.0) in pts and (2.09, 1.0) in pts
    assert any(tuple(tuple(round(c, 6) for c in q) for q in s) == ((-0.09, 1.0), (2.09, 1.0)) for s in refs.segmentos)


# --- 2. ordem do comando -----------------------------------------------------------------------------------------
def test_mover_sem_selecao_pede_o_objeto_e_segue(vista, qtbot):
    assert vista.iniciar_ferramenta("Mover") and vista._escolha is not None
    vista.clique_esquerdo(_pixel(vista, 1.0, 0.0))               # clica no ferro F1
    assert vista.selecionados == ["F1"] and vista._escolha is not None   # Mover junta vários até o Enter
    vista.concluir_ferramenta()                                   # Enter: termina a escolha
    assert vista._escolha is None and vista.ferramenta is not None
    vista.clicar_ponto((0.0, 0.0))
    vista.clicar_ponto((0.0, 1.0))
    f1 = next(o for o in vista.doc.objetos if o.id == "F1").ferro
    assert [tuple(p) for p in f1.pontos] == [(0.0, 1.0), (2.0, 1.0)]


def test_juntar_com_os_dois_ferros_ja_selecionados_conclui_na_hora():
    doc = _doc()
    t = fd.nova("Juntar ferros")
    dif = t.com_selecao(doc, ["F1", "F2"])
    assert t.terminou and dif is not None
    um = fd.nova("Juntar ferros")
    assert um.com_selecao(doc, ["F1"]) is None and um.ids == ["F1"] and not um.terminou


def test_duplicar_ferro_sem_selecao_pede_o_ferro(vista):
    assert vista.iniciar_ferramenta("Duplicar ferro") and vista._escolha is not None
    vista.clique_esquerdo(_pixel(vista, 1.0, 0.0))
    assert vista.selecionados == ["F1"] and vista._escolha is None         # um ferro só: segue direto
    vista.clicar_ponto((0.0, 0.0))
    vista.clicar_ponto((0.0, 2.0))
    assert len([o for o in vista.doc.objetos if o.ferro is not None]) == 3


def test_botao_do_editor_pede_o_ferro_quando_nada_esta_selecionado(vista):
    chamadas = []
    vista.escolher_antes("Editar ferro: clique no ferro", lambda: chamadas.append(list(vista.selecionados)),
                         so_ferro=True)
    vista.clique_esquerdo(_pixel(vista, 5.0, 0.0))               # a linha não é ferro: recusa e continua esperando
    assert chamadas == [] and vista._escolha is not None
    vista.clique_esquerdo(_pixel(vista, 1.0, -1.0))
    assert chamadas == [["F2"]] and vista._escolha is None


# --- 3. botão direito com dois ferros -----------------------------------------------------------------------------
def test_menu_com_dois_ferros_selecionados(vista):
    vista.selecionar(["F1", "F2"])
    assert [t for t, _a in vista.acoes_de_contexto("F1")] == ["Duplicar", "Juntar", "Agrupar", "Apagar"]
    feitos = []
    vista.ao_menu = lambda acao, ids: feitos.append((acao, ids)) or True
    dict(vista.acoes_de_contexto("F2"))["Juntar"]()
    assert feitos == [("juntar", ["F1", "F2"])] and vista.selecionados == ["F1", "F2"]
    vista.ao_menu = None
    dict(vista.acoes_de_contexto("F1"))["Apagar"]()
    assert not any(o.id in ("F1", "F2") for o in vista.doc.objetos)


# --- 4. cota auxiliar ---------------------------------------------------------------------------------------------
APOIOS = [{"s0": 0.0, "s1": 0.2, "pilar": True}, {"s0": 2.0, "s1": 2.2, "pilar": False},
          {"s0": 4.0, "s1": 4.2, "pilar": True}]


def test_cota_auxiliar_ate_a_face_mais_perto_pelas_regras():
    doc = _doc(apoios_elevacao=APOIOS, comprimento_elevacao=4.2)
    c = ca.cota_da_ponta_movida(doc, Ferro(pontos=[(2.5, 1.0), (3.2, 1.0)]), (3.2, 1.0))
    assert c.valor == 80 and c.face == pytest.approx(4.0)
    (a, b) = c.linhas[0].pontos
    assert a == pytest.approx((3.11, 1.2)) and b == pytest.approx((4.09, 1.2))
    # no padrão da cota da ponta do detalhe (24/11 23h11), no estilo de cota dos detalhes (06/12/2026): a linha
    # tracejada no nível 236 (Eng. Rodrigo 06/12 23h48: «mantenha tracejado»), o resto no nível das cotas; chamada de 1 mm da barra (1,05) a 1,8 mm além da linha (1,29); o valor «80» 1 mm acima da LINHA
    # (1,20 + 0,05 = 1,25, do lado de fora), centrado entre 3,20 e 4,00 pela largura real na Romans
    from estructo.desenho import estilos_cota as ec
    from estructo.desenho.fonte_romans import largura_do_texto
    assert c.objetos[0].nivel == 236 and {o.nivel for o in c.objetos[1:]} == {ec.NIVEL_COTAS}
    chamadas = [o.primitiva.pontos for o in c.objetos[1:] if o.primitiva is not None
                and abs(o.primitiva.pontos[0][0] - o.primitiva.pontos[1][0]) < 1e-9]
    assert sorted(round(p[0][0], 6) for p in chamadas) == [3.2, 4.0]
    assert all(p[0][1] == pytest.approx(1.05) and p[1][1] == pytest.approx(1.29) for p in chamadas)
    meia = largura_do_texto("80", 2.0) * 0.05 / 2                   # mm de papel × 0,05 m/mm a 1:50
    assert c.texto[0] == "80" and c.texto[1] == pytest.approx((3.6 - meia, 1.25)) and c.texto[2] == pytest.approx(2.0)
    c = ca.cota_da_ponta_movida(doc, Ferro(pontos=[(1.0, 1.0), (1.8, 1.0)]), (1.0, 1.0))
    assert c.valor == 80 and c.face == pytest.approx(0.2)
    assert ca.cota_da_ponta_movida(doc, Ferro(pontos=[(0.03, 1.0), (1.8, 1.0)]), (0.03, 1.0)) is None


def test_arrasto_do_grip_mostra_a_cota_auxiliar(qtbot):
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    doc = _doc(apoios_elevacao=APOIOS, comprimento_elevacao=4.2)
    doc.objetos[0].ferro.pontos = [(2.5, 1.0), (3.0, 1.0)]
    v = VistaDocumento(doc)
    qtbot.addWidget(v)
    v.resize(800, 600)
    v.show()
    v.enquadrar()
    v.definir_snaps(set())
    v._arrasto_vertice = ("F1", 1, QPointF(_pixel(v, 3.0, 1.0)))
    v._mostrar_arrasto(_pixel(v, 3.2, 1.0))
    assert v.cota_auxiliar is not None and v.cota_auxiliar.face == pytest.approx(4.0)
    assert 70 <= v.cota_auxiliar.valor <= 90                     # o cursor, sem captura, perto de 3,20


# --- 5. faixa vazia como a dos estribos ---------------------------------------------------------------------------
def test_faixa_vazia_na_viga_igual_a_dos_estribos():
    from estructo.desenho.ferro_desenho import FORMATO_TQS
    doc = _doc(formato=FORMATO_TQS, tipo="viga")
    t = fd.nova("Faixa")
    t.clicar(doc, [], (0.0, 2.0))
    dif = t.clicar(doc, [], (3.0, 2.0))
    p = dif.criados[0].objeto.primitiva
    assert p.pontos[0] == pytest.approx((0.0, 1.9)) and p.pontos[1] == pytest.approx((0.0, 2.1))
    assert cd.pontas_da_faixa_vazia(dif.criados[0].objeto) == ((0.0, 2.0), (3.0, 2.0))   # continua recebendo ferro
    # os dois círculos concêntricos em cada ponta (24/11 23h12), 0,25 e 0,12 mm de papel = 0,0125 e 0,006 m a 1:50, no
    # conjunto da polilinha: a seleção da faixa leva os círculos
    circ = [c.objeto for c in dif.criados[1:5]]
    assert [(tuple(o.primitiva.pontos[0]), round(o.primitiva.raio, 6)) for o in circ] == \
        [((0.0, 2.0), 0.0125), ((0.0, 2.0), 0.006), ((3.0, 2.0), 0.0125), ((3.0, 2.0), 0.006)]
    assert {o.conjunto for o in circ} == {dif.criados[0].objeto.conjunto}
    doc.objetos += [c.objeto for c in dif.criados]
    # e passa 1,8 mm (0,09 m) além das pontas, como a linha da faixa dos estribos
    alem = [tuple(round(v, 9) for q in c.objeto.primitiva.pontos for v in q) for c in dif.criados[5:]]
    assert alem == [(0.0, 2.0, -0.09, 2.0), (3.0, 2.0, 3.09, 2.0)]
    assert len(cd.da_mesma_faixa_vazia(doc, [dif.criados[0].objeto.id])) == 7


# --- 6. prévia presa ao cursor ------------------------------------------------------------------------------------
def test_previa_do_mover_acompanha_o_cursor(vista):
    vista.selecionar(["F1"])
    assert vista.iniciar_ferramenta("Mover")
    vista.clicar_ponto((0.0, 0.0))
    vista._mostrar_previa((1.0, 0.5))
    # o ferro movido é o 1º item da prévia; a caixa inclui a pena cosmética, então se confere o centro: (2; 0,5)
    original = vista.itens["F1"].sceneBoundingRect().center()
    centro = vista._itens_previa[0].sceneBoundingRect().center()
    assert (centro.x() - original.x(), centro.y() - original.y()) == pytest.approx((1.0, 0.5), abs=1e-6)


def test_cota_auxiliar_na_posicao_livre_da_v1(qtbot):
    """Caso real (pedido de 24/11 23h20): V1 calculada de `test_juntar_ferros`, N2 ø 10 de cima em y = 2,475 com a
    chamada «2 N1 ø 16 / C=154» logo acima. Arrastada a ponta direita a 4,55, a cota (35 cm até a face 4,90) não fica
    4 mm acima da barra (bateria no «C=154»): vai à 1ª posição livre, abaixo da chamada do N2, y − (0,65 + 0,20) cm de
    papel = 2,475 − 0,425 = 2,05, a mesma altura da cota fixa «69» da outra ponta."""
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    from estructo_ui.janela_principal import JanelaPrincipal

    from test_juntar_ferros import caso
    proj, ed, _ter, _v = caso(q=20.0)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(proj)
    j.detalhar_elementos(("vigas",))
    doc = next(d for d in ed.documentos if d.tipo == "armadura_viga")
    n2 = next(o for o in doc.objetos if o.ferro is not None and o.ferro.marca == 2)
    ferro = n2.ferro.__class__(**{**n2.ferro.__dict__, "pontos": [(0.7943, 2.475), (4.55, 2.475)]})
    c = ca.cota_da_ponta_movida(doc, ferro, (4.55, 2.475), n2.id)
    assert c.valor == 35 and c.face == pytest.approx(4.9)
    assert c.linhas[0].pontos[0][1] == pytest.approx(2.05)
    from estructo.desenho import estilos_cota as ec
    from estructo.aplicacoes import viga_desenho as vd
    fixa = [o.primitiva.pontos[0][1] for o in doc.objetos if o.nivel == vd.N_COTA_PONTA and o.primitiva is not None
            and o.primitiva.pontos[0][0] < 1.0 and o.primitiva.pontos[0][1] > 1.0
            and o.primitiva.pontos[0][1] == o.primitiva.pontos[1][1]]   # a linha da cota do N2, na ponta esquerda
    assert fixa == [pytest.approx(2.05)]


# --- 7. valor digitado no grip preso (24/11 23h23) ------------------------------------------------------------------
def _prender_e_digitar(v, qtbot, ident, k, mouse, valor):
    v._arrasto_vertice, v._grip_preso = (ident, k, QPointF(0, 0)), True
    v._ultimo_ponto = mouse
    v.setFocus()
    qtbot.keyClicks(v, valor)
    assert v._valor_no_grip == valor
    qtbot.keyClick(v, Qt.Key.Key_Return)


def test_valor_digitado_estende_a_ponta_na_direcao_do_mouse(vista, qtbot):
    """F1 (0; 0)-(2; 0): ponta 1 presa, mouse em (3; 0,1) e «100» (cm) → a ponta vai a 3,00 no alinhamento da barra; com
    o mouse antes da ponta (1,5; 0), «50» encurta de 3,00 para 2,50."""
    _prender_e_digitar(vista, qtbot, "F1", 1, (3.0, 0.1), "100")
    f1 = next(o for o in vista.doc.objetos if o.id == "F1").ferro
    assert [tuple(p) for p in f1.pontos] == [(0.0, 0.0), pytest.approx((3.0, 0.0))]
    assert not vista._grip_preso
    _prender_e_digitar(vista, qtbot, "F1", 1, (1.5, 0.0), "50")
    f1 = next(o for o in vista.doc.objetos if o.id == "F1").ferro
    assert tuple(f1.pontos[1]) == pytest.approx((2.5, 0.0))


def test_valor_digitado_na_ponta_da_faixa_de_estribos(qtbot):
    """Estribo com faixa de (0; 2) a (3; 2): a ponta final da faixa (grip n + 1) presa, mouse em (4; 2,3) e «50» → a
    faixa vai até 3,50."""
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    doc = _doc()
    est = Ferro(pontos=[(0.0, 0.0), (0.0, 0.5), (0.2, 0.5), (0.2, 0.0)], marca=3, tipo="estribo", fechada=True,
                bitola=5.0, aco="60A", faixa=[(0.0, 2.0), (3.0, 2.0), 0.15])
    doc.objetos.append(dd.ObjetoDesenho(220, ferro=est, id="E1"))
    v = VistaDocumento(doc)
    qtbot.addWidget(v)
    v.show()
    _prender_e_digitar(v, qtbot, "E1", len(est.pontos) + 1, (4.0, 2.3), "50")
    fx = next(o for o in v.doc.objetos if o.id == "E1").ferro.faixa
    assert tuple(fx[0]) == pytest.approx((0.0, 2.0)) and tuple(fx[1]) == pytest.approx((3.5, 2.0))
