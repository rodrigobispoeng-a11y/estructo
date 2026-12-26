"""J.2 (PLA-39, PLA-46, MOD-18 a MOD-20, MOD-22): lançar pilar e viga com cliques na planta."""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt

from estructo import planta as pl
from estructo.geometria.solidos import retangulo_pilar
from tests.apoios_de_teste import pilares_em
from tests.test_vista_planta import _pav, _pixel
from tools.exemplo_3d import edificio_exemplo


def test_captura_magnetica_no_vertice_ou_no_meio_da_face():
    """Pilar 20×40 com o canto em (0;0). Oráculo à mão:
    - cursor (0,21; 0,02), raio 5 cm: vértice mais perto (0,20; 0,00), a 2,24 cm; as faces têm o meio em (0,10; 0),
      (0,20; 0,20), (0,10; 0,40) e (0; 0,20), o mais perto a 11,2 cm: fora do raio, sem captura;
    - cursor (0,19; 0,21): meio da face direita (0,20; 0,20), a 1,41 cm; vértice mais perto a 19 cm: sem captura."""
    f = SimpleNamespace(tipo="Pilar", camada="ativo", contornos=[((0.0, 0.0), (0.2, 0.0), (0.2, 0.4), (0.0, 0.4))])
    vizinho = SimpleNamespace(tipo="Pilar", camada="abaixo", contornos=[((0.21, 0.02), (0.3, 0.0), (0.3, 0.1))])
    s = pl.captura_no_pilar([f, vizinho], (0.21, 0.02), 0.05, "Vértice")
    assert s.tipo == "Vértice do pilar" and s.ponto == pytest.approx((0.2, 0.0))
    assert pl.captura_no_pilar([f], (0.21, 0.02), 0.05, "Meio da face") is None
    s = pl.captura_no_pilar([f], (0.19, 0.21), 0.05, "Meio da face")
    assert s.tipo == "Meio da face" and s.ponto == pytest.approx((0.2, 0.2))
    assert pl.captura_no_pilar([f], (0.19, 0.21), 0.05, "Vértice") is None
    assert pl.captura_no_pilar([f], (0.2, 0.0), 0.05, "Desligada") is None


@pytest.fixture
def janela_planta(qtbot):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    janela.definir_arranjo("Só planta")
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    planta = janela.abas_centrais.currentWidget().plantas["Planta"]
    tipo = _pav(ed, "Tipo")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(tipo.id))
    planta.resize(900, 650)
    planta.enquadrar()
    return janela, planta, ed, tipo


def test_pilar_por_clique_com_f2_e_f4(janela_planta):
    """Comando Pilar: cada clique lança um pilar no ponto com as opções da barra; F2 passa ao próximo ponto de
    inserção, F4 gira 90°; a prévia acompanha o cursor; o comando continua até o Esc; Ctrl+Z desfaz."""
    janela, planta, ed, tipo = janela_planta
    n = len(ed.pilares)
    janela.iniciar_comando("modelagem.pilar")
    assert planta.comando == "pilar" and not planta.botao_selecionar.isChecked()
    planta.teclaLancamento.emit("F2")                     # Centro → Canto 1
    planta.teclaLancamento.emit("F4")                     # 0° → 90°
    assert janela.barra_opcoes.campos["insercao"].valor() == "Canto 1"
    assert janela.barra_opcoes.campos["angulo"].valor() == pytest.approx(math.pi / 2)    # 90°, interno em rad
    planta.ponto_cursor = (30.0, 40.0)
    planta._atualizar_marcador()
    assert planta.previa.isVisible()
    # prévia = seção 20×40 (padrão sem seção no catálogo) com o canto 1 no cursor e girada 90° anti-horário: o b
    # (x local) vai para +y e o h (y local) para −x. À mão: (30; 40), (30; 40,2), (29,6; 40,2), (29,6; 40)
    esperado = [(30.0, 40.0), (30.0, 40.2), (29.6, 40.2), (29.6, 40.0)]
    poligono = planta.previa.path().toFillPolygon()
    vertices = {(round(q.x(), 6), round(q.y(), 6)) for q in poligono}
    assert {(round(x, 6), round(y, 6)) for x, y in esperado} <= vertices
    planta.ponto_escolhido((30.0, 40.0))
    planta.ponto_escolhido((32.0, 40.0))
    assert len(ed.pilares) == n + 2 and planta.comando == "pilar"     # segue no comando
    novo = ed.pilares[-2]
    assert (novo.x, novo.y) == (30.0, 40.0) and novo.insercao == "Canto 1" and novo.angulo == pytest.approx(math.pi / 2)
    assert len({p.nome for p in ed.pilares}) == len(ed.pilares)        # título novo, sem repetir
    janela.pilha_desfazer.undo()
    assert len(ed.pilares) == n + 1
    planta.cancelar()                                     # nada pendente: sai do comando e fecha a barra
    assert planta.comando is None and not janela.barra_opcoes.ativo and planta.botao_selecionar.isChecked()


def test_viga_por_cliques_poligonal_u_e_conclusao(janela_planta, qtbot):
    """Comando Viga: cliques são os vértices do eixo; U tira o último; o botão direito conclui (três pontos: uma
    viga contínua poligonal só) e o Enter também (dois pontos: viga reta); o comando continua."""
    janela, planta, ed, tipo = janela_planta
    pilares_em(ed, (30.0, 40.0), (40.0, 40.0), (50.0, 40.0))      # apoio das vigas (C-04, 10/11/2026)
    n = len(tipo.vigas)
    janela.iniciar_comando("modelagem.viga")
    assert planta.comando == "viga"
    for p in ((30.0, 40.0), (34.0, 40.0), (36.0, 41.0)):
        planta.ponto_escolhido(p)
    assert planta.desfazer_ponto() and planta.pontos_viga == [(30.0, 40.0), (34.0, 40.0)]
    planta.ponto_escolhido((34.0, 44.0))
    planta.ponto_cursor = (35.0, 44.0)
    planta._atualizar_marcador()
    assert planta.previa.isVisible()
    assert planta.botao_direito(_pixel(planta, 35.0, 44.0))
    # 11/11/2026: o botão direito conclui e volta ao Selecionar
    assert len(tipo.vigas) == n + 1 and planta.comando is None and planta.pontos_viga == []
    assert tipo.vigas[-1].pontos == [(30.0, 40.0), (34.0, 40.0), (34.0, 44.0)]
    janela.iniciar_comando("modelagem.viga")
    planta.ponto_escolhido((40.0, 40.0))
    assert not planta.concluir_viga() and len(tipo.vigas) == n + 1      # um ponto só: nada
    planta.ponto_escolhido((40.0, 40.0))
    planta.ponto_escolhido((40.0, 45.0))
    qtbot.keyClick(planta.canvas, Qt.Key.Key_Return)
    assert len(tipo.vigas) == n + 2 and tipo.vigas[-1].pontos == [(40.0, 40.0), (40.0, 45.0)]
    assert planta.comando is None                          # Enter também volta ao Selecionar (11/11/2026)
    janela.iniciar_comando("modelagem.viga")
    planta.teclaLancamento.emit("F2")                       # alinhamento: eixo → face inferior
    planta.ponto_escolhido((50.0, 40.0))
    planta.ponto_escolhido((55.0, 40.0))
    planta.concluir_viga()
    # 22/11/2026 21h25: lançada pela face inferior, o eixo e os pontos de vinculação ficam no CG. Oráculo: a face
    # inferior é a da direita do sentido 50→55 (y = 40), a viga fica à esquerda (+y), o CG em y = 40 + b/2
    v = tipo.vigas[-1]
    assert v.alinhamento == "Eixo" and v.excentricidade == 0.0
    assert v.pontos == [(50.0, 40.0 + v.b / 2), (55.0, 40.0 + v.b / 2)]
    planta.ponto_escolhido((60.0, 40.0))
    planta.cancelar()                                       # 21/11/2026: um Esc só larga os pontos e sai do comando
    assert planta.pontos_viga == [] and planta.comando is None and not janela.barra_opcoes.ativo


def test_comando_sem_planta_aberta_so_abre_a_barra(qtbot):
    """Sem modelador aberto, o comando Pilar só mostra a barra de opções (nada é lançado nem quebra)."""
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    n = len(ed.pilares)
    janela.iniciar_comando("modelagem.pilar")
    assert janela.barra_opcoes.ativo and janela._plantas() == [] and len(ed.pilares) == n
    janela.barra_opcoes.cancelar()
    assert not janela.barra_opcoes.ativo


def test_viga_captura_magnetica_no_pilar(janela_planta):
    """PLA-46: no comando Viga, o cursor perto do canto de um pilar cola no vértice; com "Meio da face", no ponto
    médio da face mais perto."""
    janela, planta, ed, tipo = janela_planta
    p0 = ed.pilares[0]
    lance = p0.lance(tipo.id)
    cantos = retangulo_pilar(p0.x, p0.y, lance.b, lance.h, p0.angulo, p0.insercao)
    planta.zoom_em(_pixel(planta, p0.x, p0.y), 2000.0 / planta._escala)    # 1 px = 0,5 mm; o ímã pega até 14 px (7 mm)
    assert planta._escala > 500
    janela.iniciar_comando("modelagem.viga")
    janela.barra_opcoes.campos["captura"].definir_valor("Vértice")
    perto = _pixel(planta, cantos[2][0] + 0.004, cantos[2][1] + 0.002)
    ponto, snap = planta.resolver_ponto(perto)
    assert snap.tipo == "Vértice do pilar" and ponto == pytest.approx(cantos[2], abs=1e-9)
    janela.barra_opcoes.campos["captura"].definir_valor("Meio da face")
    meio = ((cantos[1][0] + cantos[2][0]) / 2, (cantos[1][1] + cantos[2][1]) / 2)
    ponto, snap = planta.resolver_ponto(_pixel(planta, meio[0] + 0.004, meio[1]))
    assert snap.tipo == "Meio da face" and ponto == pytest.approx(meio)


# --- J.2d: mover, copiar e colar (PLA-16, PLA-41) -------------------------------------------------------------
def test_mover_por_ponto_base_e_destino(janela_planta):
    """F4 (ou M+Enter) com seleção (pedido de 11/11/2026): a seleção descola e segue o mouse, presa pelo ponto do
    cursor; o clique é a posição final (o pilar anda destino − cursor). F + Enter: volta ao lugar e pede ponto inicial
    e final; o pilar anda pela reta entre os dois. Ctrl+Z volta. No lançamento do pilar o F4 continua girando 90°."""
    janela, planta, ed, tipo = janela_planta
    p0 = ed.pilares[0]
    x0, y0 = p0.x, p0.y
    assert not janela.mover_selecao()                     # sem seleção: nada
    janela._selecionar_do_3d(frozenset({p0.id}))
    # sem o mouse na planta (Mover pelo ribbon ou pelo 3D): presa pelo centro da seleção (revisor J.11)
    planta.ponto_cursor, planta.cursor_na_planta = (x0 + 9.0, y0 + 9.0), False
    assert janela.executar_linha("m")
    xs = [x for c in planta.moveis for x, _y in c]
    ys = [y for c in planta.moveis for _x, y in c]
    assert planta.base == pytest.approx(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2))
    planta.cancelar()
    janela._selecionar_do_3d(frozenset({p0.id}))
    planta.ponto_cursor, planta.cursor_na_planta = (x0 + 0.05, y0 + 0.05), True   # o mouse em cima do pilar
    assert janela.executar_linha("m") and planta.comando == "mover"      # M+Enter
    assert planta.mover_flutuante and planta.base == pytest.approx((x0 + 0.05, y0 + 0.05))
    assert janela.nome_comando.text().startswith("Mover") and "F + Enter" in janela.dica_comando.text()
    planta.ponto_cursor = (x0 + 2.05, y0 + 1.05)
    planta._atualizar_marcador()
    # a seleção acompanha o cursor desde o F4 (IU.F87, como o TQS: a cópia idêntica dos itens no lugar dos contornos)
    copia = planta._copia_mover
    assert planta.previa.isVisible() or (copia is not None and copia.isVisible()
                                         and copia.pos().x() == pytest.approx(2.0) and copia.pos().y() == pytest.approx(1.0))
    planta.ponto_escolhido((x0 + 2.05, y0 + 1.05))        # um clique: a posição final
    assert (p0.x, p0.y) == pytest.approx((x0 + 2.0, y0 + 1.0)) and planta.comando is None
    janela.pilha_desfazer.undo()
    assert (p0.x, p0.y) == pytest.approx((x0, y0))
    # F + Enter: de volta ao lugar, ponto inicial e final
    assert janela.executar_linha("m") and planta.mover_flutuante
    assert janela.executar_linha("f") and not planta.mover_flutuante and planta.base is None
    planta.ponto_cursor = (5.0, 5.0)
    planta._atualizar_marcador()
    assert not planta.previa.isVisible() or planta.previa.path().isEmpty()   # a seleção não segue sem ponto inicial
    planta.ponto_escolhido((1.0, 1.0))
    planta.ponto_escolhido((3.0, 2.0))
    assert (p0.x, p0.y) == pytest.approx((x0 + 2.0, y0 + 1.0)) and planta.comando is None
    janela.pilha_desfazer.undo()
    # Esc no Mover flutuante: sai sem mover
    janela.executar_linha("m")
    planta.cancelar()
    assert planta.comando is None and (p0.x, p0.y) == pytest.approx((x0, y0))
    janela.iniciar_comando("modelagem.pilar")
    janela.mover_selecao()                                # F4 no lançamento: gira, não move
    assert planta.comando == "pilar"
    assert janela.barra_opcoes.campos["angulo"].valor() == pytest.approx(math.pi / 2)


def test_copiar_com_ponto_base_e_colar_no_clique_ou_na_coordenada(janela_planta):
    """Ctrl+Shift+C pede o ponto base (clique ou x;y); Ctrl+V: a cópia acompanha o cursor e o clique fixa onde fica o
    ponto base; digitando x;y, a cópia vai para a coordenada. Títulos novos, cópias selecionadas, Ctrl+Z desfaz."""
    janela, planta, ed, tipo = janela_planta
    p0, v0 = ed.pilares[0], tipo.vigas[0]
    n_p, n_v = len(ed.pilares), len(tipo.vigas)
    assert janela.registro.atalho("editar.copiar") == "Ctrl+Shift+C" and janela.registro.atalho("editar.colar") == "Ctrl+V"
    assert not janela.colar()                             # nada copiado ainda
    janela._selecionar_do_3d(frozenset({p0.id, v0.id}))
    assert janela.copiar_selecao() and planta.comando == "copiar"
    assert planta.digitar("0;0")                          # ponto base digitado
    assert planta.comando is None and janela._area_copia[2] == (0.0, 0.0)
    # colar com clique
    assert janela.colar() and planta.comando == "colar"
    # 5 m abaixo (não 5 m à direita: a cópia da V1 ficaria sobre a própria V1, C-02 de 10/11/2026)
    planta.ponto_cursor = (0.0, -5.0)
    planta._atualizar_marcador()
    assert planta.previa.isVisible()
    planta.ponto_escolhido((0.0, -5.0))
    assert len(ed.pilares) == n_p + 1 and len(tipo.vigas) == n_v + 1
    copia = ed.pilares[-1]
    assert (copia.x, copia.y) == pytest.approx((p0.x, p0.y - 5.0)) and copia.id != p0.id
    assert [c for q in tipo.vigas[-1].pontos for c in q] == pytest.approx([c for x, y in v0.pontos for c in (x, y - 5.0)])
    assert len({p.nome for p in ed.pilares}) == len(ed.pilares) and "'" not in copia.nome
    assert janela._selecao_3d == {copia.id, tipo.vigas[-1].id}
    # colar na coordenada digitada (x;y = onde fica o ponto base)
    janela.colar()
    assert planta.digitar("1000;2000")                    # cm na tela (10/11/2026)
    assert (ed.pilares[-1].x, ed.pilares[-1].y) == pytest.approx((p0.x + 10.0, p0.y + 20.0))
    janela.pilha_desfazer.undo()
    janela.pilha_desfazer.undo()
    assert len(ed.pilares) == n_p and len(tipo.vigas) == n_v


def test_letra_na_planta_vai_para_a_linha_de_comando(janela_planta, qtbot):
    janela, planta, ed, tipo = janela_planta
    qtbot.keyClicks(planta.canvas, "m")
    assert janela.linha_comando.text() == "m"
    janela.linha_comando.clear()


# --- J.2e: laje pelo vazio (PLA-27) ---------------------------------------------------------------------------
def test_vigas_do_painel():
    """Painel 4×3 com canto na origem. À mão: V1 (−1;0)–(5;0) cobre o lado de baixo; V2 (4;−1)–(4;1) cobre 1 m do
    lado direito; V3 corta o painel no meio (não é lado); V4 está na reta do lado de cima mas fora dele; V5 só toca o
    canto (4;3), sobreposição nula; V6 é de outra camada."""
    def viga(i, eixo, camada="ativo"):
        return SimpleNamespace(elemento_id=i, tipo="Viga", camada=camada, eixo=eixo)
    figuras = [viga("V1", ((-1, 0), (5, 0))), viga("V2", ((4, -1), (4, 1))), viga("V3", ((2, 1), (2, 5))),
               viga("V4", ((5, 3), (7, 3))), viga("V5", ((4, 3), (6, 3))), viga("V6", ((0, 0), (0, 3)), "abaixo")]
    painel = ((0, 0), (4, 0), (4, 3), (0, 3))
    assert pl.vigas_do_painel(figuras, painel) == ["V1", "V2"]


def test_laje_pelo_clique_no_vazio(janela_planta, qtbot):
    """Comando Laje: clique no vazio (X), confirmação (Enter ou botão direito), o título segue o cursor e o clique
    dentro do contorno cria a laje com o h da barra e o título onde se clicou; fora do contorno nada acontece; Esc
    volta um passo; Ctrl+Z desfaz."""
    from estructo.geometria import poligonos as pg
    janela, planta, ed, tipo = janela_planta
    removida = tipo.lajes.pop(0)                          # abre um vazio onde ela estava
    planta.redesenhar()
    c = pg.centroide(removida.contorno)
    vazio = next(v for v in planta.vazios if pg.ponto_no_poligono(c, v) == pg.DENTRO)
    n = len(tipo.lajes)
    janela.iniciar_comando("modelagem.laje")
    assert planta.comando == "laje"
    janela.barra_opcoes.campos["h"].definir_valor(0.12)
    assert not planta.confirmar_vazio()                   # nada escolhido ainda
    planta.ponto_escolhido(c)
    assert planta.vazio_escolhido == vazio and planta.previa.isVisible()
    planta.cancelar()                                     # 21/11/2026: um Esc só larga o vazio e sai do comando
    assert planta.vazio_escolhido is None and planta.comando is None
    janela.iniciar_comando("modelagem.laje")
    janela.barra_opcoes.campos["h"].definir_valor(0.12)
    planta.ponto_escolhido(c)
    qtbot.keyClick(planta.canvas, Qt.Key.Key_Return)      # confirma
    assert planta.fase_laje == "titulo"
    planta.ponto_cursor = c
    planta._atualizar_marcador()
    assert planta.previa_texto.isVisible() and planta.previa_texto.text() == "h=12"   # 0,12 m → 12 cm
    xs = [p[0] for p in vazio]
    planta.ponto_escolhido((max(xs) + 5.0, c[1]))         # fora do contorno: não cria
    assert len(tipo.lajes) == n
    alvo = (c[0] + 0.5, c[1] - 0.3)
    janela.barra_opcoes.campos["h"].definir_valor(None)
    planta.ponto_escolhido(alvo)                          # sem h: recusa e continua no título, com o vazio
    assert len(tipo.lajes) == n and planta.fase_laje == "titulo" and planta.vazio_escolhido == vazio
    janela.barra_opcoes.campos["h"].definir_valor(0.12)
    planta.ponto_escolhido(alvo)
    assert len(tipo.lajes) == n + 1 and planta.comando is None   # concluída: volta ao Selecionar (11/11/2026)
    nova = tipo.lajes[-1]
    assert nova.espessura == pytest.approx(0.12) and len({lj.nome for lj in tipo.lajes}) == len(tipo.lajes)
    cn = pg.centroide(nova.contorno)
    assert (cn[0] + nova.deslocamento_titulo[0], cn[1] + nova.deslocamento_titulo[1]) == pytest.approx(alvo)
    assert len(nova.vigas_contorno) >= 3                  # painel fechado por vigas
    assert not any(pg.ponto_no_poligono(c, v) == pg.DENTRO for v in planta.vazios)   # o X some
    janela.pilha_desfazer.undo()
    assert len(tipo.lajes) == n
    planta.cancelar()
    assert planta.comando is None and not janela.barra_opcoes.ativo


# --- J.2f: fechamento de bordo (PLA-27) -----------------------------------------------------------------------
def test_bordo_fecha_o_painel_para_o_vazio():
    """Três vigas em U (0;0)–(4;0), (4;0)–(4;3), (0;0)–(0;3) não fecham painel; o fechamento de bordo (0;3)–(4;3)
    fecha o retângulo 4×3: um vazio de área 12 m² (à mão), e o bordo conta como lado em vigas_do_painel."""
    from estructo.geometria import poligonos as pg

    def fig(i, tipo, eixo):
        return SimpleNamespace(elemento_id=i, tipo=tipo, camada="ativo", eixo=eixo, contornos=())
    u = [fig("V1", "Viga", ((0, 0), (4, 0))), fig("V2", "Viga", ((4, 0), (4, 3))), fig("V3", "Viga", ((0, 0), (0, 3)))]
    assert pl.vazios(u) == []
    com_bordo = u + [fig("B1", "Bordo", ((0, 3), (4, 3)))]
    vazios = pl.vazios(com_bordo)
    assert len(vazios) == 1 and abs(pg.area(vazios[0])) == pytest.approx(12.0)
    assert sorted(pl.vigas_do_painel(com_bordo, vazios[0])) == ["B1", "V1", "V2", "V3"]


def test_bordo_por_cliques_salva_e_apaga(janela_planta, tmp_path):
    """Comando Fechamento de bordo: cliques como na viga, Enter conclui; a planta desenha a linha tracejada; o bordo
    vai e volta pelo arquivo; selecionar e Delete apaga; Ctrl+Z desfaz."""
    from estructo.modelo import arquivo
    janela, planta, ed, tipo = janela_planta
    assert janela.iniciar_bordo() and planta.comando == "bordo"
    planta.ponto_escolhido((30.0, 40.0))
    planta.ponto_escolhido((34.0, 40.0))
    planta.ponto_escolhido((34.0, 43.0))
    assert planta.concluir_viga()
    assert len(tipo.bordos) == 1 and tipo.bordos[0].pontos == [(30.0, 40.0), (34.0, 40.0), (34.0, 43.0)]
    bordo = tipo.bordos[0]
    assert bordo.nome == "B1" and planta.comando == "bordo"
    assert any(f.tipo == "Bordo" and f.elemento_id == bordo.id for f in planta.figuras)
    assert [i for i in planta.cena.items() if i.data(1) == "linha_bordo"]
    caminho = arquivo.salvar(janela.projeto, tmp_path / "b.estr")
    lido = arquivo.abrir(caminho)
    pav = next(p for p in lido.edificios[0].pavimentos if p.id == tipo.id)
    assert [(b.id, b.nome, b.pontos) for b in pav.bordos] == [(bordo.id, "B1", bordo.pontos)]
    planta.cancelar()
    janela._selecionar_do_3d(frozenset({bordo.id}))
    assert janela.apagar_selecao() and tipo.bordos == []
    janela.pilha_desfazer.undo()
    assert [b.id for b in tipo.bordos] == [bordo.id]


def test_laje_no_painel_fechado_por_bordo_e_template_sem_bordos(janela_planta):
    """Ponta a ponta (revisão J.2f M1): três vigas em U lançadas por cliques e o fechamento de bordo no quarto lado
    formam um vazio; a laje lançada nele é aceita, tem o bordo entre os lados do contorno e o projeto valida sem
    erro. O template do edifício não leva os bordos (M2)."""
    from estructo.geometria import poligonos as pg
    from estructo.modelo import ERRO, validar
    from estructo.modelo import template_edificio as te
    janela, planta, ed, tipo = janela_planta
    pilares_em(ed, (50.0, 40.0), (54.0, 40.0))                    # apoio das vigas (C-04, 10/11/2026)
    janela.iniciar_comando("modelagem.viga")
    for a, b in (((50.0, 40.0), (54.0, 40.0)), ((54.0, 40.0), (54.0, 43.0)), ((50.0, 40.0), (50.0, 43.0))):
        planta.ponto_escolhido(a)
        planta.ponto_escolhido(b)
        planta.concluir_viga()
    planta.cancelar()
    assert not any(pg.ponto_no_poligono((52.0, 41.5), v) == pg.DENTRO for v in planta.vazios)   # U aberto
    janela.iniciar_bordo()
    planta.ponto_escolhido((50.0, 43.0))
    planta.ponto_escolhido((54.0, 43.0))
    planta.concluir_viga()
    planta.cancelar()
    bordo = tipo.bordos[-1]
    vazio = next(v for v in planta.vazios if pg.ponto_no_poligono((52.0, 41.5), v) == pg.DENTRO)
    assert abs(pg.area(vazio)) == pytest.approx(12.0)
    n = len(tipo.lajes)
    janela.iniciar_comando("modelagem.laje")
    janela.barra_opcoes.campos["h"].definir_valor(0.10)
    planta.ponto_escolhido((52.0, 41.5))
    planta.confirmar_vazio()
    planta.ponto_escolhido((52.0, 41.5))
    assert len(tipo.lajes) == n + 1
    laje = tipo.lajes[-1]
    assert bordo.id in laje.vigas_contorno and len(laje.vigas_contorno) == 4
    assert not [p for p in validar(janela.projeto) if p.severidade == ERRO]
    modelo = te.do_projeto(janela.projeto, ed)
    assert all(p.bordos == [] for p in modelo.edificio.pavimentos)


def test_laje_com_contorno_desenhado(janela_planta, qtbot):
    """J.3: no comando Laje, clicar fora de qualquer vazio começa um contorno por cliques; U desfaz o vértice, Esc
    larga o contorno; Enter fecha (três vértices ou mais) e segue como o vazio: o título acompanha o cursor e o clique
    dentro cria a laje. Oráculo: retângulo 4 × 3 m em (20; 0) a (24; 3), área 12 m², fora do edifício (sem vigas);
    um pilar no meio dela é o apoio (C-03, 10/11/2026)."""
    from estructo.geometria import poligonos as pg
    janela, planta, ed, tipo = janela_planta
    pilares_em(ed, (22.0, 1.0))
    n = len(tipo.lajes)
    janela.iniciar_comando("modelagem.laje")
    janela.barra_opcoes.campos["h"].definir_valor(0.10)
    for p in ((20.0, 0.0), (24.0, 0.0)):
        planta.ponto_escolhido(p)
    assert not planta.confirmar_vazio()                   # dois pontos não fecham
    planta.ponto_escolhido((30.0, 9.0))
    qtbot.keyClick(planta.canvas, Qt.Key.Key_U)          # desfaz o vértice errado
    assert planta.pontos_viga == [(20.0, 0.0), (24.0, 0.0)]
    for p in ((24.0, 3.0), (20.0, 3.0)):
        planta.ponto_escolhido(p)
    planta.ponto_cursor = (21.0, 1.0)
    planta._atualizar_marcador()
    assert planta.previa.isVisible()
    qtbot.keyClick(planta.canvas, Qt.Key.Key_Return)
    assert planta.fase_laje == "titulo" and len(planta.vazio_escolhido) == 4
    planta.ponto_escolhido((22.0, 1.5))
    assert len(tipo.lajes) == n + 1
    nova = tipo.lajes[-1]
    assert abs(pg.area_assinada(nova.contorno)) == pytest.approx(12.0) and nova.espessura == pytest.approx(0.10)
    assert nova.vigas_contorno == []
    assert planta.comando is None                         # concluída: volta ao Selecionar (11/11/2026)
    # 21/11/2026: Esc com contorno pela metade larga o contorno e sai do comando
    janela.iniciar_comando("modelagem.laje")
    planta.ponto_escolhido((30.0, 0.0))
    planta.cancelar()
    assert planta.pontos_viga == [] and planta.comando is None
    janela.pilha_desfazer.undo()
    assert len(tipo.lajes) == n
    planta.cancelar()


def test_abertura_desenhada_na_laje(janela_planta, qtbot):
    """J.3: comando Abertura (Lajes › Criar): polígono por cliques, Enter ou botão direito fecha; a abertura fica
    hospedada na laje que contém os vértices; fora de laje é recusada. Oráculo: quadrado de 0,6 m centrado no centroide
    da primeira laje, área 0,36 m²."""
    from estructo.geometria import poligonos as pg
    janela, planta, ed, tipo = janela_planta
    laje = tipo.lajes[0]
    cx, cy = pg.centroide(laje.contorno)
    n = len(tipo.aberturas)
    assert janela.registro.executar("modelagem.abertura") is not False
    assert planta.comando == "abertura"
    for p in ((cx - 0.3, cy - 0.3), (cx + 0.3, cy - 0.3)):
        planta.ponto_escolhido(p)
    assert not planta.concluir_viga()                    # dois pontos não fecham a abertura
    planta.ponto_escolhido((cx + 0.3, cy + 0.3))
    planta.ponto_escolhido((cx - 0.3, cy + 0.3))
    qtbot.keyClick(planta.canvas, Qt.Key.Key_Return)
    assert len(tipo.aberturas) == n + 1
    ab = tipo.aberturas[-1]
    assert ab.laje_id == laje.id and abs(pg.area_assinada(ab.contorno)) == pytest.approx(0.36)
    assert planta.comando == "abertura"                  # segue no comando
    for p in ((40.0, 40.0), (41.0, 40.0), (41.0, 41.0)):  # fora de qualquer laje: recusa
        planta.ponto_escolhido(p)
    planta.concluir_viga()
    assert len(tipo.aberturas) == n + 1
    janela.pilha_desfazer.undo()
    assert len(tipo.aberturas) == n
    planta.cancelar()


def test_propriedades_da_laje_e_da_abertura_no_painel(janela_planta, qtbot):
    """J.3: laje escolhida na planta mostra Nome, Tipo, Altura e Rebaixo no painel; a abertura, Nome e a laje
    hospedeira. Alterar o h e o rebaixo é ação do modelo (Ctrl+Z) e refaz o 3D da laje: oráculo, a laje de h 0,12 com
    rebaixo 0,05 tem a face de cima em cota − 0,05 e a de baixo em cota − 0,17."""
    from estructo.geometria.solidos import solidos_da_laje
    from estructo_ui.janelas import elementos as jel
    janela, planta, ed, tipo = janela_planta
    laje = tipo.lajes[0]
    antes = (laje.espessura, laje.rebaixo)
    janela._ao_clicar_no_3d(laje.id, False)
    # J.9: a laje de planta que se repete ganha também o grupo Ocorrência; os campos da laje são os mesmos
    chaves = [p.chave for p in janela.inspector.descricao.propriedades]
    assert janela.inspector.descricao.tipo == "Laje"
    assert [c for c in chaves if c not in ("ocorrencia", "excecoes_ocorrencia")] == \
        [p.chave for p in jel.DESCRICAO_LAJE.propriedades]
    assert janela.inspector.titulo.text() == laje.nome
    janela._aplicar_propriedades({"espessura": 0.12, "rebaixo": 0.05})
    assert (laje.espessura, laje.rebaixo) == (pytest.approx(0.12), pytest.approx(0.05))
    cota = ed.instancias_de(tipo.id)[0].cota
    (s,) = [x for x in solidos_da_laje(ed, laje, tipo.id, tipo.aberturas) if x.ocorrencia == 1][:1]
    assert (s.z0, s.z1) == (pytest.approx(cota - 0.17), pytest.approx(cota - 0.05))
    janela.pilha_desfazer.undo()
    assert (laje.espessura, laje.rebaixo) == antes
    # abertura
    from estructo.geometria import poligonos as pg
    from estructo.modelo import Abertura
    cx, cy = pg.centroide(laje.contorno)
    ab = Abertura("A1", laje_id=laje.id, contorno=[(cx, cy), (cx + 0.5, cy), (cx + 0.5, cy + 0.5), (cx, cy + 0.5)])
    tipo.aberturas.append(ab)
    planta.redesenhar()
    janela._ao_clicar_no_3d(ab.id, False)
    assert janela.inspector.descricao is jel.DESCRICAO_ABERTURA
    assert janela.inspector.objetos[0].get("laje") == laje.nome


def test_area_em_comum_e_laje_sobreposta_recusada(janela_planta):
    """J.3. Oráculo manual: quadrados 2 × 2 em (0; 0) e (1; 1) têm 1 m² em comum; encostados por um lado, 0. A laje
    desenhada que entra noutra é recusada; a que só encosta (pela viga) é aceita."""
    from estructo.geometria.encontros import area_em_comum
    q = [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0)]
    assert area_em_comum(q, [(x + 1, y + 1) for x, y in q]) == pytest.approx(1.0)
    assert area_em_comum(q, [(x + 2, y) for x, y in q]) == pytest.approx(0.0)
    janela, planta, ed, tipo = janela_planta
    laje = tipo.lajes[0]
    n = len(tipo.lajes)
    xs, ys = [p[0] for p in laje.contorno], [p[1] for p in laje.contorno]
    dentro = [(min(xs) + 0.5, min(ys) + 0.5), (min(xs) + 1.5, min(ys) + 0.5), (min(xs) + 1.5, min(ys) + 1.5)]
    janela.iniciar_comando("modelagem.laje")
    janela.barra_opcoes.campos["h"].definir_valor(0.10)
    assert not janela._lancar_laje(planta, dentro, dentro[0])
    assert len(tipo.lajes) == n
    planta.cancelar()


def test_contorno_desenhado_comeca_no_canto_de_um_vazio(janela_planta, qtbot):
    """Revisão J.3 (M1): o primeiro vértice no canto de um vazio (eixo das vigas, snap no vértice) começa o contorno
    em vez de escolher o vazio; só o clique dentro escolhe. Sacada de 1,5 m encostada na viga do lado de baixo do
    vazio: retângulo de (x0; y0) a (x0 + 2; y0 − 1,5), área 3 m² à mão, sem área em comum com as lajes."""
    from estructo.geometria import poligonos as pg
    janela, planta, ed, tipo = janela_planta
    removida = tipo.lajes.pop(0)                          # abre um vazio
    planta.redesenhar()
    c = pg.centroide(removida.contorno)
    vazio = next(v for v in planta.vazios if pg.ponto_no_poligono(c, v) == pg.DENTRO)
    x0 = min(p[0] for p in vazio)
    y0 = min(p[1] for p in vazio)
    canto = next(p for p in vazio if abs(p[0] - x0) < 1e-6 and abs(p[1] - y0) < 1e-6)
    n = len(tipo.lajes)
    janela.iniciar_comando("modelagem.laje")
    janela.barra_opcoes.campos["h"].definir_valor(0.10)
    planta.ponto_escolhido(canto)
    assert planta.vazio_escolhido is None and planta.pontos_viga == [canto]
    for p in ((x0 + 2.0, y0), (x0 + 2.0, y0 - 1.5), (x0, y0 - 1.5)):
        planta.ponto_escolhido(p)
    assert planta.confirmar_vazio()
    planta.ponto_escolhido((x0 + 1.0, y0 - 0.75))
    assert len(tipo.lajes) == n + 1
    assert abs(pg.area_assinada(tipo.lajes[-1].contorno)) == pytest.approx(3.0)
    planta.cancelar()


def test_viga_lancada_liga_na_viga_perpendicular(janela_planta, qtbot):
    """09/11/2026 22h19: a ponta final perto do eixo de uma viga perpendicular vai para o eixo dela. V1 do exemplo
    vai de (0; 0) a (14; 0); a viga nova vertical de (7; 4) a (7; 0,15) termina a 0,15 m do eixo (≤ b/2 + 0,20):
    oráculo, a reta x = 7 corta y = 0 em (7; 0)."""
    janela, planta, ed, tipo = janela_planta
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    janela.iniciar_comando("modelagem.viga")
    planta.ponto_escolhido((7.0, 4.0))
    planta.ponto_escolhido((7.0, 0.15))
    assert planta.concluir_viga()
    assert tipo.vigas[-1].pontos == [(7.0, 4.0), (7.0, 0.0)]
    assert v1.nome in janela.statusBar().currentMessage()


def test_previa_da_viga_mostra_a_faixa_na_referencia(janela_planta):
    """Pedido de 10/11/2026 01h08: no lançamento, a viga mostra a faixa transparente com a largura b na posição da
    referência. Oráculo à mão: b = 20 cm, cliques (30; 40) e cursor (34; 40). Eixo: faixa de y = 39,9 a 40,1; Face
    inferior (os pontos na face de baixo): y = 40,0 a 40,2."""
    janela, planta, ed, tipo = janela_planta
    janela.iniciar_comando("modelagem.viga")
    janela.barra_opcoes.campos["b"].definir_valor(0.20)
    janela.barra_opcoes.campos["h"].definir_valor(0.50)
    planta.ponto_escolhido((30.0, 40.0))
    planta.ponto_cursor = (34.0, 40.0)
    planta._atualizar_marcador()
    assert planta.previa_faixa.isVisible() and planta.previa_faixa.brush().color().alpha() < 255
    r = planta.previa_faixa.path().boundingRect()
    assert (r.left(), r.right(), r.top(), r.bottom()) == pytest.approx((30.0, 34.0, 39.9, 40.1))
    planta.teclaLancamento.emit("F2")                       # eixo → face inferior
    planta._atualizar_marcador()
    r = planta.previa_faixa.path().boundingRect()
    assert (r.top(), r.bottom()) == pytest.approx((40.0, 40.2))
    planta.cancelar()
    assert not planta.previa_faixa.isVisible()
