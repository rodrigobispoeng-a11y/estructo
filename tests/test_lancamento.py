"""J.2 (PLA-39, PLA-46, MOD-18 a MOD-20, MOD-22): lançar pilar e viga com cliques na planta."""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest
from PySide6.QtCore import Qt

from estructo import planta as pl
from estructo.geometria.solidos import retangulo_pilar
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
    assert len(tipo.vigas) == n + 1 and planta.comando == "viga" and planta.pontos_viga == []
    assert tipo.vigas[-1].pontos == [(30.0, 40.0), (34.0, 40.0), (34.0, 44.0)]
    planta.ponto_escolhido((40.0, 40.0))
    assert not planta.concluir_viga() and len(tipo.vigas) == n + 1      # um ponto só: nada
    planta.ponto_escolhido((40.0, 40.0))
    planta.ponto_escolhido((40.0, 45.0))
    qtbot.keyClick(planta.canvas, Qt.Key.Key_Return)
    assert len(tipo.vigas) == n + 2 and tipo.vigas[-1].pontos == [(40.0, 40.0), (40.0, 45.0)]
    planta.teclaLancamento.emit("F2")                       # alinhamento: eixo → face inferior
    planta.ponto_escolhido((50.0, 40.0))
    planta.ponto_escolhido((55.0, 40.0))
    planta.concluir_viga()
    assert tipo.vigas[-1].alinhamento == "Face inferior"
    planta.ponto_escolhido((60.0, 40.0))
    planta.cancelar()                                       # Esc larga os pontos e fica no comando
    assert planta.pontos_viga == [] and planta.comando == "viga"
    planta.cancelar()
    assert planta.comando is None and not janela.barra_opcoes.ativo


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
