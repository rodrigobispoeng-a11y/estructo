"""REV.4 (26/12/2026): o modo de leitura e emissão (D-920) vale também para o que não passa pelos comandos de domínio: o
painel Propriedades, os cortes, o tipo do vazio e a origem compartilhada. E a elipse com os dois primeiros cliques no
mesmo ponto não derruba a distância digitada."""
from __future__ import annotations

import pytest


@pytest.fixture
def cena(qtbot, monkeypatch):
    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    monkeypatch.setattr(type(janela), "modo_leitura", property(lambda self: self.em_leitura))
    janela.em_leitura = False
    return janela, planta, ed, tipo


def test_painel_propriedades_nao_edita_em_leitura(cena):
    janela, _planta, ed, _tipo = cena
    pilar = ed.pilares[0]
    antes = pilar.fck
    janela._selecionar_do_3d(frozenset({pilar.id}))
    assert janela.inspector.objetos
    janela.em_leitura = True
    n = janela.pilha_desfazer.count()
    janela._aplicar_propriedades({"fck": 45.0})
    assert pilar.fck == antes and janela.pilha_desfazer.count() == n
    assert "Arquivo › Licença" in janela.statusBar().currentMessage()
    janela.em_leitura = False
    janela._aplicar_propriedades({"fck": 45.0})                    # com a licença, o mesmo pedido grava
    assert pilar.fck == 45.0


def test_cortes_e_origem_nao_mudam_em_leitura(cena):
    from types import SimpleNamespace
    janela, planta, _ed, tipo = cena
    janela._criar_corte(planta, (0.0, 0.0), (5.0, 0.0), "local", 0.0)
    corte = tipo.cortes[-1]
    janela.em_leitura = True
    quantos, origem = len(tipo.cortes), janela.projeto.origem_x
    janela._criar_corte(planta, (0.0, 1.0), (5.0, 1.0), "local", 0.0)
    assert janela._editar_corte(corte.id, (1.0, 0.0), (6.0, 0.0), 0.0) is False
    assert janela._apagar_cortes([corte.id], []) is False
    assert len(tipo.cortes) == quantos and tipo.cortes[-1] == corte
    assert janela.definir_origem_compartilhada(SimpleNamespace(x0=origem + 10.0, y0=0.0, rotacao=0.0)) is False
    assert janela.projeto.origem_x == origem


def test_elipse_sem_eixo_avisa(cena):
    janela, planta, _ed, _tipo = cena
    avisos = []
    planta.cursorMudou.connect(avisos.append)
    janela.registro.executar("desenho.elipse")
    planta.ponto_escolhido((30.0, 10.0))
    planta.ponto_escolhido((30.0, 10.0))
    planta.ponto_cursor = (35.0, 13.0)
    assert planta.digitar("150") is False
    assert any("fim do eixo" in a for a in avisos)
