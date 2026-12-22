"""IU.F158 (21/12/2026, desenho do 3D por comando): com a diferença do comando esperando o quadro da planta (IU.F145),
os pedidos de quadro do 3D que chegam nesse meio tempo (a seleção sincronizada pelo comando) saem junto com o da
diferença: um Render por comando, não dois. Oráculos: o desligado (`um_quadro_com_a_diferenca` falso, o de antes) pede
dois quadros no Delete; o ligado pede um só e chega à mesma cena, à mesma seleção do renderer e aos mesmos lotes
(elementos de cada lote desenhado) que o desligado; sem diferença à espera, a seleção pede o quadro como sempre."""
from __future__ import annotations

from tests.test_3d_depois_do_quadro_iu_f145 import _cena, _janela_com_3d, _quieto
from tests.test_laje_sem_contorno import _viga


def _contar_quadros(monkeypatch, vista) -> list:
    quadros = []
    original = type(vista.renderer).desenhar

    def desenhar(self):
        if self is vista.renderer:
            quadros.append(1)
        return original(self)
    monkeypatch.setattr(type(vista.renderer), "desenhar", desenhar)
    return quadros


def _lotes(vista) -> dict:
    """O que o renderer desenha: os elementos de cada lote (na ordem) e a seleção."""
    r = vista.renderer
    return {"lotes": {k: list(l.elementos) for k, l in r.lotes.items() if l.solido is not None},
            "selecao": sorted(r.selecao), "lote da selecao": sorted(r.lote_selecao.elementos)}


def _apagar(qtbot, janela, planta, vista, tipo, nome, quadros):
    v = _viga(tipo, nome)
    janela._selecionar_do_3d(frozenset({v.id}))
    _quieto(qtbot, janela, planta, vista)
    qtbot.wait(30)
    quadros.clear()
    assert janela.apagar_selecao()
    _quieto(qtbot, janela, planta, vista)
    qtbot.waitUntil(lambda: not vista._quadro_pendente, timeout=3000)
    qtbot.wait(30)
    return v


def test_um_quadro_no_delete_e_a_mesma_cena(qtbot, monkeypatch):
    janela, planta, vista, ed, tipo = _janela_com_3d(qtbot)
    monkeypatch.setattr(type(planta), "redesenho_em_duas_etapas", True)
    quadros = _contar_quadros(monkeypatch, vista)
    antes = _cena(vista)

    monkeypatch.setattr(type(vista), "um_quadro_com_a_diferenca", False)    # o de antes
    v1 = _apagar(qtbot, janela, planta, vista, tipo, "V1", quadros)
    assert len(quadros) == 2
    cena_antes, lotes_antes = _cena(vista), _lotes(vista)
    assert v1.id not in cena_antes and lotes_antes["selecao"] == []
    janela.pilha_desfazer.undo()
    _quieto(qtbot, janela, planta, vista)
    assert _cena(vista) == antes

    monkeypatch.setattr(type(vista), "um_quadro_com_a_diferenca", True)
    _apagar(qtbot, janela, planta, vista, tipo, "V1", quadros)
    assert len(quadros) == 1
    assert _cena(vista) == cena_antes
    assert _lotes(vista) == lotes_antes
    janela.pilha_desfazer.undo()
    _quieto(qtbot, janela, planta, vista)
    assert _cena(vista) == antes


def test_sem_diferenca_a_espera_a_selecao_pede_o_quadro(qtbot, monkeypatch):
    janela, planta, vista, ed, tipo = _janela_com_3d(qtbot)
    quadros = _contar_quadros(monkeypatch, vista)
    _quieto(qtbot, janela, planta, vista)
    qtbot.waitUntil(lambda: not vista._quadro_pendente, timeout=3000)
    quadros.clear()
    v1 = _viga(tipo, "V1")
    janela._selecionar_do_3d(frozenset({v1.id}))
    qtbot.waitUntil(lambda: bool(quadros), timeout=3000)
    assert vista.renderer.selecao == frozenset({v1.id})


def test_quadro_espera_o_fundo_ate_o_prazo(qtbot, monkeypatch):
    """Malhas noutra linha (MS.4): o pedido de quadro espera que cheguem (`_colher_malhas` pede o quadro) e, passado o
    prazo `ESPERA_DO_FUNDO_S`, sai com o que já chegou; o quadro esperado sai antes de uma escolha no pixel."""
    janela, planta, vista, ed, tipo = _janela_com_3d(qtbot)
    _quieto(qtbot, janela, planta, vista)
    qtbot.waitUntil(lambda: not vista._quadro_pendente, timeout=3000)
    quadros = _contar_quadros(monkeypatch, vista)
    pendentes = [1]
    monkeypatch.setattr(vista.renderer, "malhas_pendentes", lambda: pendentes[0])
    monkeypatch.setattr(vista.renderer, "colher_malhas", lambda esperar=False: 0)
    vista._fundo_desde = None
    monkeypatch.setattr(type(vista), "ESPERA_DO_FUNDO_S", 10.0)
    vista.desenhar()
    assert not vista._quadro_pendente and vista._quadro_no_fundo        # espera o fundo
    vista._colher_malhas()
    assert not vista._quadro_pendente and vista._quadro_no_fundo        # ainda no prazo e sem malha: segue esperando
    pendentes[0] = 0
    vista._colher_malhas()                                              # chegaram: o quadro sai
    assert vista._quadro_pendente and not vista._quadro_no_fundo
    qtbot.waitUntil(lambda: bool(quadros), timeout=3000)

    # passado o prazo, sai com o que já chegou
    quadros.clear()
    pendentes[0] = 1
    vista._fundo_desde = None
    monkeypatch.setattr(type(vista), "ESPERA_DO_FUNDO_S", 0.05)
    vista.desenhar()
    assert vista._quadro_no_fundo and not quadros
    qtbot.waitUntil(lambda: bool(quadros), timeout=3000)     # o relógio das malhas passa do prazo e pede o quadro
    assert pendentes[0] == 1

    # escolha no pixel com o quadro esperando o fundo: ele sai antes (a escolha vê a cena atual)
    quadros.clear()
    vista._fundo_desde = None
    monkeypatch.setattr(type(vista), "ESPERA_DO_FUNDO_S", 10.0)
    vista.desenhar()
    assert vista._quadro_no_fundo and not quadros
    vista._descarregar_quadro()
    assert quadros and not vista._quadro_no_fundo
