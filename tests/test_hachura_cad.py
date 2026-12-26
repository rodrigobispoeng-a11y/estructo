"""Hachura no modelador (pedidos do Eng. Rodrigo, 22/11/2026 20h44 a 20h49 Cuiabá): «o comando adicionar hachura não
estava funcionando»; «retângulo, clicando no ponto inicial, o ponto final fica grudado no cursor até ser clicado»;
«faces de viga, pilar, linhas e qualquer elemento na tela são capturáveis»; «vários padrões: sólida, linhas inclinadas,
concreto, areia, madeira (iguais às hachuras do CAD)».

Oráculo das linhas inclinadas (cálculo à mão): o ANSI31 do acadiso.pat tem uma família de linhas a 45° com 3,175 mm
entre elas na escala 1 (1/8"). Na escala 1:50, no modelo em m: 3,175 × 50 / 1000 = 0,15875 m entre linhas. Num quadrado
de 1,00 m, as linhas a 45° cortam o quadrado se a distância perpendicular da linha à origem, d = (y − x)/√2, estiver entre
−1/√2 e 1/√2: dentro de 1,4142 m cabem 1,4142 / 0,15875 = 8,9 intervalos, logo 8 ou 9 linhas, e a distância entre
duas linhas vizinhas é exatamente 0,15875 m.
"""
import math

import pytest
from PySide6.QtCore import QPointF

from estructo.desenho import padroes_hachura as ph
from estructo.modelo.elementos import PADROES_HACHURA
from tests.test_cortes_edicao import _janela, _pixel

QUADRADO = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]


def test_todo_padrao_tem_o_do_cad_e_o_pedido_esta_na_lista():
    assert set(PADROES_HACHURA) == set(ph.PADROES_CAD) == set(ph.ORDEM)
    assert [ph.PADROES_CAD[n][0] for n in ("Sólida", "Diagonal", "Concreto", "Areia", "Madeira")] == \
        ["SOLID", "ANSI31", "AR-CONC", "AR-SAND", "WOOD1"]
    assert ph.rotulo("Diagonal") == "Linhas inclinadas (ANSI31)"
    assert ph.segmentos(QUADRADO, "Sólida", 50) == []


def test_linhas_inclinadas_a_45_graus_com_o_espacamento_do_ansi31():
    linhas = ph.segmentos(QUADRADO, "Diagonal", 50)
    assert len(linhas) in (8, 9)
    for (ax, ay), (bx, by) in linhas:
        assert math.degrees(math.atan2(by - ay, bx - ax)) % 180 == pytest.approx(45.0, abs=1e-6)
    d = sorted((ay - ax) / math.sqrt(2) for (ax, ay), _b in linhas)
    assert all(b - a == pytest.approx(0.15875, abs=1e-6) for a, b in zip(d, d[1:]))


@pytest.mark.parametrize("nome", ["Concreto", "Areia", "Madeira", "Terra", "Brita"])
def test_padroes_de_material_ficam_dentro_da_regiao(nome):
    linhas = ph.segmentos(QUADRADO, nome, 50)
    assert linhas
    for a, b in linhas:
        for x, y in (a, b):
            assert -0.01 <= x <= 1.01 and -0.01 <= y <= 1.01


def test_dxf_grava_o_padrao_do_cad_com_a_escala():
    from estructo.desenho import documento as dd
    from estructo.desenho import dxf_documento as dx
    from estructo.modelo.elementos import DesenhoPlanta
    doc = dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(anotacao=DesenhoPlanta(
        tipo="Hachura", pontos=QUADRADO, padrao_hachura=n), id=n) for n in ("Concreto", "Madeira", "Terra")])
    dxf, _ = dx.exportar(doc, unidade="cm")
    hachuras = {h.dxf.pattern_name: h.dxf.pattern_scale for h in dxf.modelspace().query("HATCH")}
    k = 100.0                                            # cm por m
    assert hachuras["AR-CONC"] == pytest.approx(0.04 * doc.escala * k / 1000)
    assert hachuras["WOOD1"] == pytest.approx(0.25 * doc.escala * k / 1000)
    assert hachuras["EARTH"] == pytest.approx(0.0005 * doc.escala * k)   # a Terra de antes (Q.9g2)


def test_janela_lista_os_padroes_com_amostra(qtbot):
    from estructo_ui.janelas.hachura import JanelaHachura
    j = JanelaHachura("Concreto")
    qtbot.addWidget(j)
    assert j.padrao.currentText() == "Concreto (AR-CONC)" and j.valores()[0] == "Concreto"
    assert not j.padrao.itemIcon(j.padrao.findData("Madeira")).isNull()
    assert j.padrao.count() == len(PADROES_HACHURA)


def test_hachura_retangular_canto_no_cursor_sem_enter(qtbot, monkeypatch):
    janela, planta, ed, tipo = _janela(qtbot)
    monkeypatch.setattr(janela, "perguntar_hachura", lambda: ("Concreto", "", 1.0))
    assert not planta.modo_plotagem
    janela.registro.executar("desenho.hachura_retangulo")       # fora do modo fôrmas: entra nele e segue
    assert planta.modo_plotagem and planta.comando == "hachura_retangulo"
    n = len(tipo.desenhos)
    planta.ponto_escolhido((1.0, 1.0))
    planta.ponto_cursor = (3.0, 2.5)                             # o canto oposto acompanha o cursor
    planta._desenhar_previa()
    r = planta.previa.path().boundingRect()
    assert (r.left(), r.top(), r.right(), r.bottom()) == pytest.approx((1.0, 1.0, 3.0, 2.5))
    planta.ponto_escolhido((3.0, 2.5))                           # o segundo clique já cria
    assert len(tipo.desenhos) == n + 1
    h = tipo.desenhos[-1]
    assert h.pontos == [(1.0, 1.0), (3.0, 1.0), (3.0, 2.5), (1.0, 2.5)] and h.padrao_hachura == "Concreto"
    assert planta.comando != "hachura_retangulo"
    itens = planta.itens_desenho[h.id]
    assert any(f.data(1) == "padrao_hachura" for i in itens for f in i.childItems())   # linhas do AR-CONC na tela


def test_hachura_por_contorno_fecha_com_c_e_captura_a_face_do_pilar(qtbot, monkeypatch):
    janela, planta, ed, tipo = _janela(qtbot)
    monkeypatch.setattr(janela, "perguntar_hachura", lambda: ("Madeira", "", 1.0))
    janela.registro.executar("desenho.hachura")
    assert planta.comando == "hachura"
    pilar = next(f for f in planta.figuras if f.tipo == "Pilar" and f.camada == "ativo")
    canto = pilar.contornos[0][0]
    planta.restaurar_vista((400.0, canto))                       # zoom de perto (400 px por m) no canto do pilar
    planta.mover_cursor(QPointF(_pixel(planta, canto[0] + 0.01, canto[1] + 0.01)))   # perto do canto do pilar
    assert planta.ultimo_snap is not None
    assert planta.ponto_cursor == pytest.approx(canto, abs=1e-6)
    n = len(tipo.desenhos)
    for q in (canto, (canto[0] + 2.0, canto[1]), (canto[0] + 1.0, canto[1] + 1.5)):
        planta.ponto_escolhido(q)
    assert planta.fechar_poligonal()                             # C fecha
    assert len(tipo.desenhos) == n + 1 and tipo.desenhos[-1].pontos[0] == pytest.approx(canto)


def test_hachura_captura_qualquer_ponto_da_face_da_viga(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.registro.executar("desenho.hachura_retangulo")
    viga = next(f for f in planta.figuras if f.tipo == "Viga" and f.camada == "ativo")
    (ax, ay), (bx, by) = viga.contornos[0][0], viga.contornos[0][1]
    m = (ax * 0.3 + bx * 0.7, ay * 0.3 + by * 0.7)               # um ponto qualquer da face, longe dos vértices
    planta.restaurar_vista((400.0, m))
    planta.mover_cursor(QPointF(_pixel(planta, m[0], m[1] + 0.012)))   # 5 px fora da face
    assert planta.ultimo_snap is not None
    x, y = planta.ponto_cursor                                   # caiu sobre a face (a reta de a a b)
    assert abs((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / math.dist((ax, ay), (bx, by)) < 1e-6


# ---- personalização (pedidos de 22/11/2026 21h01 e 21h03) ------------------------------------------------------------
# Oráculo: escala 2 dobra o espaçamento do ANSI31 (0,15875 → 0,3175 m na 1:50); ângulo +45° deixa as linhas do ANSI31
# (45°) a 90°, verticais.

def test_escala_e_angulo_do_padrao():
    linhas = ph.segmentos(QUADRADO, "Diagonal", 50, escala=2.0)
    d = sorted((ay - ax) / math.sqrt(2) for (ax, ay), _b in linhas)
    assert all(b - a == pytest.approx(0.3175, abs=1e-6) for a, b in zip(d, d[1:]))
    for (ax, ay), (bx, by) in ph.segmentos(QUADRADO, "Diagonal", 50, angulo=45.0):
        assert abs(bx - ax) < 1e-9                                   # verticais


def test_dxf_com_fundo_solido_e_escala_propria():
    from estructo.desenho import documento as dd
    from estructo.desenho import dxf_documento as dx
    from estructo.modelo.elementos import DesenhoPlanta
    h = DesenhoPlanta(tipo="Hachura", pontos=QUADRADO, padrao_hachura="Concreto", cor="#000000", escala_hachura=2.0,
                      angulo_hachura=30.0, fundo_hachura="#D9D9D9", opacidade_fundo=0.5)
    dxf, _ = dx.exportar(dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(anotacao=h, id="H")]), unidade="cm")
    fundo, padrao = dxf.modelspace().query("HATCH")
    assert fundo.dxf.solid_fill == 1 and fundo.rgb == (0xD9, 0xD9, 0xD9) and fundo.transparency == pytest.approx(0.5,
                                                                                                                  abs=0.01)
    assert padrao.dxf.pattern_name == "AR-CONC" and padrao.dxf.pattern_angle == pytest.approx(30.0)


def test_concreto_preto_com_fundo_cinza_pela_janela_e_pelo_painel(qtbot, monkeypatch):
    from estructo_ui.janelas import elementos as jel
    janela, planta, ed, tipo = _janela(qtbot)
    monkeypatch.setattr(janela, "perguntar_hachura",
                        lambda: ("Concreto", "#000000", 1.0, 1.0, 0.0, "#D9D9D9", 0.5))
    janela.registro.executar("desenho.hachura_retangulo")
    planta.ponto_escolhido((1.0, 1.0))
    planta.ponto_escolhido((3.0, 2.0))
    h = tipo.desenhos[-1]
    assert (h.fundo_hachura, h.opacidade_fundo, h.cor) == ("#D9D9D9", 0.5, "#000000")
    filhos = {f.data(1): f for i in planta.itens_desenho[h.id] for f in i.childItems()}
    assert filhos["fundo_hachura"].brush().color().alphaF() == pytest.approx(0.5, abs=0.01)
    assert "padrao_hachura" in filhos
    # o painel edita tudo: escala, ângulo, transparência, cor, vértices
    a = jel.AtributosDesenho(h, tipo)
    a["escala_hachura"] = 1.5
    a["angulo_hachura"] = math.radians(30.0)
    a["transparencia"] = 25
    a["cor"] = "#ff0000"
    a["cor"] = "vermelho"                                    # não se lê: fica a anterior
    a["vertices"] = "1;1 | 3;1 | 3;2 | 2;3 | 1;2"
    assert (h.escala_hachura, h.angulo_hachura, h.opacidade, h.cor) == (1.5, pytest.approx(30.0), 0.75, "#FF0000")
    assert h.pontos == [(1.0, 1.0), (3.0, 1.0), (3.0, 2.0), (2.0, 3.0), (1.0, 2.0)]
    a["vertices"] = "1;1 | 3;3 | 3;1 | 1;3"                  # lados cruzados: fica o anterior
    assert len(h.pontos) == 5 and a["vertices"].count("|") == 4
    assert "Hachura" in jel.DESCRICOES_DESENHO


def test_grips_movem_e_inserem_vertice_da_hachura(qtbot, monkeypatch):
    from estructo.modelo import comandos as cm
    janela, planta, ed, tipo = _janela(qtbot)
    monkeypatch.setattr(janela, "perguntar_hachura", lambda: ("Diagonal", "", 1.0))
    janela.registro.executar("desenho.hachura_retangulo")
    planta.ponto_escolhido((1.0, 1.0))
    planta.ponto_escolhido((3.0, 2.0))
    h = tipo.desenhos[-1]
    planta.selecao = {h.id}
    ident, grips = planta.vertices_do_grip()
    assert ident == h.id and len(grips) == 8 and grips[4] == (2.0, 1.0)         # 4 vértices e 4 meios de lado
    assert janela._mover_vertice(planta, h.id, 2, (3.5, 2.5))                     # vértice
    assert tipo.desenhos[-1].pontos[2] == (3.5, 2.5)
    assert janela._mover_vertice(planta, h.id, 4, (2.0, 0.5))                     # meio do 1º lado: vértice novo
    assert tipo.desenhos[-1].pontos == [(1.0, 1.0), (2.0, 0.5), (3.0, 1.0), (3.5, 2.5), (1.0, 2.0)]
    with pytest.raises(cm.ComandoRecusado):
        cm.mover_vertice(ed, h.id, 0, (4.0, 0.0), tipo.id)                       # cruzaria os lados
    janela.pilha_desfazer.undo()
    assert len(tipo.desenhos[-1].pontos) == 4


# ---- borda, só no modo de plotagem e hachuras do usuário (pedidos de 21h04 a 21h07) --------------------------------

def test_borda_da_hachura_na_tela_e_no_dxf(qtbot, monkeypatch):
    from PySide6.QtCore import Qt
    from estructo.desenho import documento as dd
    from estructo.desenho import dxf_documento as dx
    from estructo.modelo.elementos import DesenhoPlanta
    janela, planta, ed, tipo = _janela(qtbot)
    monkeypatch.setattr(janela, "perguntar_hachura", lambda: {"padrao_hachura": "Areia", "borda_hachura": "Sem borda"})
    janela.registro.executar("desenho.hachura_retangulo")
    planta.ponto_escolhido((1.0, 1.0))
    planta.ponto_escolhido((3.0, 2.0))
    h = tipo.desenhos[-1]
    assert planta.itens_desenho[h.id][0].pen().style() == Qt.PenStyle.NoPen
    h.borda_hachura, h.espessura_borda_hachura, h.cor_borda = "Tracejada", 0.5, "#0000FF"
    planta.redesenhar()
    caneta = planta.itens_desenho[h.id][0].pen()
    assert caneta.color().name() == "#0000ff" and not caneta.isCosmetic() and caneta.dashPattern()
    assert caneta.widthF() == pytest.approx(0.5 * planta.escala_vista / 1000)          # 0,5 mm de papel
    dxf, _ = dx.exportar(dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(anotacao=h, id="H")]), unidade="cm")
    borda, = dxf.modelspace().query("LWPOLYLINE")
    assert borda.dxf.lineweight == 50 and borda.dxf.linetype == "DASHED" and borda.rgb == (0, 0, 255)
    sem = DesenhoPlanta(tipo="Hachura", pontos=QUADRADO)                                 # a borda padrão: sem linha
    dxf, _ = dx.exportar(dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(anotacao=sem, id="S")]), unidade="cm")
    assert not dxf.modelspace().query("LWPOLYLINE")


def test_hachura_so_aparece_e_se_edita_no_modo_de_plotagem(qtbot, monkeypatch):
    janela, planta, ed, tipo = _janela(qtbot)
    monkeypatch.setattr(janela, "perguntar_hachura", lambda: ("Diagonal", "", 1.0))
    janela.registro.executar("desenho.hachura_retangulo")
    planta.ponto_escolhido((1.0, 1.0))
    planta.ponto_escolhido((3.0, 2.0))
    h = tipo.desenhos[-1]
    assert h.id in planta.itens_desenho
    janela.registro.executar("ver.plotagem")                       # de volta ao modelador
    assert not planta.modo_plotagem and h.id not in planta.itens_desenho
    planta.selecao = {h.id}
    assert planta.vertices_do_grip() is None                        # sem grips fora do modo de plotagem


def test_hachuras_do_usuario_gravar_apagar_arquivo_e_template(tmp_path):
    from estructo.desenho import biblioteca_hachuras as bh
    from estructo.modelo import template_edificio as te
    from tools.exemplo_3d import edificio_exemplo
    lista = bh.FABRICA
    assert lista[0] == bh.Predefinida("Concreto em corte", "Concreto", cor="#000000", fundo_hachura="#D9D9D9",
                                      opacidade_fundo=0.5)                               # o exemplo do pedido de 21h03
    minha = bh.Predefinida("Aterro", "Terra", escala_hachura=2.0, cor="#7F6000", borda_hachura="Sem borda")
    lista = bh.gravar(lista, "Aterro", minha)
    lista = bh.gravar(lista, "Aterro", bh.Predefinida("Aterro", "Solo"))                 # mesmo nome: troca
    assert [p.nome for p in lista].count("Aterro") == 1 and lista[-1].padrao_hachura == "Solo"
    with pytest.raises(bh.BibliotecaInvalida):
        bh.gravar(lista, "Ruim", bh.Predefinida("Ruim", cor="azul"))
    lista = bh.apagar(lista, "Areia")
    bh.exportar(lista, tmp_path / f"h{bh.EXTENSAO}")
    assert bh.importar(tmp_path / f"h{bh.EXTENSAO}") == lista
    e = edificio_exemplo()
    e.hachuras = bh.para_edificio(lista)
    t = te.do_projeto(None, e)
    caminho = te.salvar(t, tmp_path / "t.estedf")
    novo = te.novo_edificio(te.ler(caminho))
    assert bh.do_edificio(novo) == lista                                                # vai junto no template


def test_janela_e_painel_usam_as_hachuras_do_usuario(qtbot, monkeypatch):
    from estructo.desenho import biblioteca_hachuras as bh
    from estructo_ui.janelas import elementos as jel
    from estructo_ui.janelas.hachura import JanelaHachura
    j = JanelaHachura({}, bh.FABRICA)
    qtbot.addWidget(j)
    assert j.usar_predefinida("Concreto em corte")
    c = j.campos()
    assert (c["padrao_hachura"], c["cor"], c["fundo_hachura"], c["opacidade_fundo"]) == ("Concreto", "#000000",
                                                                                        "#D9D9D9", 0.5)
    j.escala.setValue(1.5)
    j.borda.setCurrentText("Sem borda")
    assert j.gravar_predefinida("Concreto meu")
    p = next(x for x in j.biblioteca if x.nome == "Concreto meu")
    assert (p.escala_hachura, p.borda_hachura) == (1.5, "Sem borda")
    janela, planta, ed, tipo = _janela(qtbot)
    monkeypatch.setattr(janela, "perguntar_hachura", lambda: ("Diagonal", "", 1.0))
    janela.registro.executar("desenho.hachura_retangulo")
    planta.ponto_escolhido((1.0, 1.0))
    planta.ponto_escolhido((3.0, 2.0))
    h = tipo.desenhos[-1]
    a = jel.AtributosDesenho(h, tipo, j.biblioteca)
    a["predefinida"] = "Concreto meu"
    assert (h.padrao_hachura, h.escala_hachura, h.fundo_hachura, h.borda_hachura) == ("Concreto", 1.5, "#D9D9D9",
                                                                                      "Sem borda")
    assert h.pontos == [(1.0, 1.0), (3.0, 1.0), (3.0, 2.0), (1.0, 2.0)]                 # os vértices ficam


def test_f4_move_a_hachura_presa_ao_cursor_com_o_contorno(qtbot, monkeypatch):
    # pergunta de 22/11/2026 21h20: selecionar a hachura e F4 arrasta como objeto
    janela, planta, ed, tipo = _janela(qtbot)
    monkeypatch.setattr(janela, "perguntar_hachura", lambda: ("Concreto", "#000000", 1.0))
    janela.registro.executar("desenho.hachura_retangulo")
    planta.ponto_escolhido((1.0, 1.0))
    planta.ponto_escolhido((3.0, 2.0))
    h = tipo.desenhos[-1]
    janela._selecionar_do_3d(frozenset({h.id}))                    # selecionada
    janela.registro.executar("editar.mover")                       # F4
    assert planta.comando == "mover" and planta.moveis == [[(1.0, 1.0), (3.0, 1.0), (3.0, 2.0), (1.0, 2.0)]]
    assert planta.base == (2.0, 1.5)                                # sem cursor: presa pelo centro
    planta.ponto_escolhido((5.0, 4.5))                              # o clique é a posição final
    assert tipo.desenhos[-1].pontos == [(4.0, 4.0), (6.0, 4.0), (6.0, 5.0), (4.0, 5.0)]


def test_editor_hachura_retangular_mostra_o_retangulo_na_previa():
    """Pedido do Eng. Rodrigo (23/11/2026 19h45): no editor, a prévia da hachura retangular é o retângulo inteiro do
    primeiro canto ao cursor, como no modelador, e não a diagonal."""
    from estructo.desenho.ferramentas_anotacao import HachuraRetangular
    h = HachuraRetangular()
    h.pontos = [(0.0, 0.0)]
    (p,) = h.previa((2.0, 1.0))
    assert p.tipo == "Polilinha" and p.fechada
    assert p.pontos == [(0.0, 0.0), (2.0, 0.0), (2.0, 1.0), (0.0, 1.0)]
