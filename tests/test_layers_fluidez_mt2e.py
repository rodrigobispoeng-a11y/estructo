"""MT.2e: ligar e desligar layers refaz na planta só o que muda, com o mesmo desenho da planta refeita inteira."""
from __future__ import annotations

from pathlib import Path

import pytest

from estructo.modelo import layers_modelo as lm
from estructo.modelo.arquivo import abrir

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture
def janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.resize(1300, 800)
    j.show()
    j.definir_projeto(abrir(RAIZ / "exemplos" / "Edificio-exemplo-completo.estr"))
    j.abrir_editor(j.vista_principal.alvo)
    return j


def _itens(planta):
    from estructo_ui.desenho2d.texto_romans import TracosDoTexto
    return [(type(i).__name__, i.opacity(), i.isVisible(), i.zValue(), i.data(0), i.data(1)) for i in planta.cena.items()
            if not isinstance(i, TracosDoTexto)]


def test_layers_refazem_so_o_que_muda_com_o_mesmo_desenho(janela, qtbot):
    from estructo_ui.planta import VistaPlanta
    planta = next(p for p in janela.findChildren(VistaPlanta) if p.isVisible())
    e = janela.projeto.edificios[0]
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(max(e.pavimentos, key=lambda p: len(p.vigas)).id))
    qtbot.wait(20)
    layers = janela.layers
    usados = [c for c, n in lm.contagem(e, layers.do(e).mapa).items() if n]
    assert {"vigas", "lajes", "pilares"} <= set(usados)
    planta.redesenhar()
    for acao, chaves in (("bloquear", ["lajes", "vigas"]), ("ocultar", ["vigas"]), ("isolar", ["pilares"]), ("anterior", None), ("desbloquear", ["lajes"]),
                         ("congelar", ["lajes"]), ("reexibir", None), ("descongelar", None), ("desbloquear", None)):
        antes = {id(i): i for i in planta.cena.items()}
        assert layers.aplicar(acao, chaves), acao
        qtbot.wait(5)
        parcial, tela = _itens(planta), planta.canvas.grab().toImage()
        assert any(id(i) in antes for i in planta.cena.items())
        planta._partes = None  # noqa: SLF001
        planta.redesenhar()
        qtbot.wait(5)
        assert parcial == _itens(planta), acao
        assert tela == planta.canvas.grab().toImage(), acao


def test_caixa_de_layers_troca_so_o_icone_que_mudou(janela, monkeypatch):
    from estructo_ui.janelas import caixa_layers as cx
    janela.registro.executar("modelo.layers")
    pedidos = []
    original = cx.icone
    monkeypatch.setattr(cx, "icone", lambda nome, *a: pedidos.append(nome) or original(nome, *a))
    janela.layers.aplicar("ocultar", ["vigas"])
    assert 1 <= len(pedidos) <= 2                    # o da viga e, se todos do grupo saem, o do grupo
    janela.layers.caixa.close()
