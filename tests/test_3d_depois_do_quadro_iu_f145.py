"""IU.F145 (20/12/2026, comandos ≤ 50 ms com o 3D à vista): com a planta do comando em duas etapas (IU.F105), as vistas
3D do modelador recebem a diferença logo depois do quadro da planta, e a seleção que o Delete limpa chega à árvore e ao
3D também depois dele. Oráculos: sem as duas etapas (o de sempre) a cena 3D muda na hora do comando; com elas, antes do
quadro a cena ainda é a de antes, e depois do quadro é a mesma do caminho de sempre (os mesmos elementos e os mesmos
prismas recortados); o desfazer volta à cena de antes; a vista fora das duas etapas e a desligada
(`adiar_para_depois_do_quadro`) aplicam na hora."""
from __future__ import annotations

from tests.test_cortes_edicao import _pav
from tests.test_laje_sem_contorno import _viga


def _janela_com_3d(qtbot):
    from estructo.modelo import Obra, Projeto
    from tools.exemplo_3d import edificio_exemplo
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    janela.definir_arranjo("Planta e 3D")
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    editor = janela.abas_centrais.currentWidget()
    planta = editor.plantas["Planta"]
    vista = editor.vistas3d["3D"]
    tipo = _pav(ed, "Tipo")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(tipo.id))
    janela.show()
    qtbot.waitExposed(janela)
    return janela, planta, vista, ed, tipo


def _cena(vista) -> dict:
    """Os elementos da cena 3D e, por elemento, os contornos e cotas dos prismas recortados (o que o renderer desenha)."""
    vista.em_dia()
    return {k: sorted((tuple(map(tuple, p.contorno)), round(p.z0, 9), round(p.z1, 9)) for p in v)
            for k, v in vista.cena.por_elemento.items()}


def _quieto(qtbot, janela, planta, vista):
    qtbot.waitUntil(lambda: not planta._etapa2_pendente and not getattr(janela, "_apos_alteracao_pendente", False)
                    and not vista._difs_escondida and getattr(janela, "_selecao_pendente", None) is None,
                    timeout=3000)


def test_3d_depois_do_quadro_chega_a_mesma_cena(qtbot, monkeypatch):
    janela, planta, vista, ed, tipo = _janela_com_3d(qtbot)
    v1 = _viga(tipo, "V1")
    antes = _cena(vista)
    assert v1.id in antes
    # o de sempre: sem as duas etapas, a cena muda na hora do comando
    janela._selecionar_do_3d(frozenset({v1.id}))
    assert janela.apagar_selecao()
    assert not planta._etapa2_pendente and not vista._difs_escondida
    sempre = _cena(vista)
    assert v1.id not in sempre
    janela.pilha_desfazer.undo()
    _quieto(qtbot, janela, planta, vista)
    assert _cena(vista) == antes

    monkeypatch.setattr(type(planta), "redesenho_em_duas_etapas", True)
    janela._selecionar_do_3d(frozenset({v1.id}))
    assert janela.apagar_selecao()
    assert planta._etapa2_pendente
    assert len(vista._difs_escondida) == 1                 # antes do quadro: a diferença espera
    assert v1.id in vista.cena.por_elemento                 # e a cena ainda é a de antes
    assert janela._selecao_3d == frozenset() and planta.selecao == frozenset()   # a planta já sem a seleção
    _quieto(qtbot, janela, planta, vista)
    assert not vista._difs_escondida
    assert _cena(vista) == sempre                           # depois: a mesma cena do caminho de sempre
    assert janela._selecao_3d == frozenset()
    janela.pilha_desfazer.undo()
    _quieto(qtbot, janela, planta, vista)
    assert _cena(vista) == antes


def test_desligado_aplica_na_hora(qtbot, monkeypatch):
    janela, planta, vista, ed, tipo = _janela_com_3d(qtbot)
    monkeypatch.setattr(type(planta), "redesenho_em_duas_etapas", True)
    monkeypatch.setattr(type(vista), "adiar_para_depois_do_quadro", False)
    v1 = _viga(tipo, "V1")
    janela._selecionar_do_3d(frozenset({v1.id}))
    assert janela.apagar_selecao()
    assert planta._etapa2_pendente
    assert not vista._difs_escondida and v1.id not in vista.cena.por_elemento
    _quieto(qtbot, janela, planta, vista)


def test_novo_comando_antes_do_quadro_aplica_na_ordem(qtbot, monkeypatch):
    """Dois Delete no mesmo quadro: as duas diferenças entram na cena, na ordem, e o desfazer das duas volta ao início."""
    janela, planta, vista, ed, tipo = _janela_com_3d(qtbot)
    antes = _cena(vista)
    monkeypatch.setattr(type(planta), "redesenho_em_duas_etapas", True)
    v1, v3 = _viga(tipo, "V1"), _viga(tipo, "V3")
    janela._selecionar_do_3d(frozenset({v1.id}))
    assert janela.apagar_selecao()
    janela._selecionar_do_3d(frozenset({v3.id}))
    assert janela.apagar_selecao()
    _quieto(qtbot, janela, planta, vista)
    cena = _cena(vista)
    assert v1.id not in cena and v3.id not in cena
    janela.pilha_desfazer.undo()
    janela.pilha_desfazer.undo()
    _quieto(qtbot, janela, planta, vista)
    assert _cena(vista) == antes


def test_3d_espera_a_2a_etapa_da_planta_iu_f148(qtbot, monkeypatch):
    """IU.F148: o 3D se põe em dia só depois da 2ª etapa da planta (noutra volta da tela), e chega à mesma cena."""
    janela, planta, vista, ed, tipo = _janela_com_3d(qtbot)
    monkeypatch.setattr(type(planta), "redesenho_em_duas_etapas", True)
    monkeypatch.setattr(type(planta), "etapa2_fatiada", True)
    v1 = _viga(tipo, "V1")
    vistas = []
    original = type(vista).em_dia

    def em_dia(self):
        if self._difs_escondida:
            vistas.append(planta._etapa2_pendente)
        return original(self)
    monkeypatch.setattr(type(vista), "em_dia", em_dia)
    janela._selecionar_do_3d(frozenset({v1.id}))
    assert janela.apagar_selecao()
    assert planta._etapa2_pendente and vista._difs_escondida
    _quieto(qtbot, janela, planta, vista)
    assert vistas and vistas[0] is False                    # a planta terminou antes do 3D
    assert v1.id not in vista.cena.por_elemento
