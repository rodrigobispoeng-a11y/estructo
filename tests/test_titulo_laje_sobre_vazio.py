"""J.15p (pedido do Eng. Rodrigo, 11/11/2026 01h09): o título da laje é o ponto de inserção que faz a laje existir; ele
não pode ficar sobre uma abertura (shaft) nem sobre um furo. Nessa posição é erro C-08: título vermelho e a laje não
fecha."""
import pytest
from PySide6.QtGui import QColor

from estructo.modelo import elementos as el
from estructo.modelo import consistencia_planta as cp
from estructo_ui.tema import CORES
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def _pav(laje, aberturas=()):
    from estructo.modelo import Pavimento
    pav = Pavimento("Tipo", 3.0)
    pav.lajes.append(laje)
    pav.aberturas.extend(aberturas)
    return pav


def test_titulo_sobre_abertura_ou_furo_e_c08():
    """Oráculo manual. Laje 4 × 3 com canto na origem: centroide (2; 1,5). Abertura de (1,5; 1) a (2,5; 2).
    - sem deslocamento, o título fica em (2; 1,5), dentro da abertura → C-08;
    - deslocamento (1; 0) → (3; 1,5), fora → nada;
    - deslocamento (0,5; 0) → (2,5; 1,5), na borda da abertura → C-08 (hipótese conservadora, D-69);
    - furo da laje de (0,5; 0,5) a (1; 1), deslocamento (−1,25; −0,75) → (0,75; 0,75), dentro do furo → C-08."""
    contorno = [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)]
    ab = el.Abertura("A1", contorno=[(1.5, 1.0), (2.5, 1.0), (2.5, 2.0), (1.5, 2.0)])
    laje = el.Laje("L1", contorno=contorno, espessura=0.12)
    assert cp.titulos_sobre_vazio(_pav(laje, [ab])) == [(laje.id, pytest.approx((2.0, 1.5)))]
    laje.deslocamento_titulo = (1.0, 0.0)
    assert cp.titulos_sobre_vazio(_pav(laje, [ab])) == []
    laje.deslocamento_titulo = (0.5, 0.0)
    assert [i for i, _p in cp.titulos_sobre_vazio(_pav(laje, [ab]))] == [laje.id]
    laje.furos = [[(0.5, 0.5), (1.0, 0.5), (1.0, 1.0), (0.5, 1.0)]]
    laje.deslocamento_titulo = (-1.25, -0.75)
    assert [i for i, _p in cp.titulos_sobre_vazio(_pav(laje))] == [laje.id]


def test_laje_nao_fecha_com_o_titulo_sobre_o_shaft(janela_planta):  # noqa: F811
    """Comando Laje no vazio com um shaft no meio: com o cursor no shaft o h= fica vermelho e o clique não cria a laje
    (continua no título); o clique fora do shaft cria. Depois, o título levado para o shaft fica lançado (Ctrl+Z
    volta), mas é erro C-08 e fica vermelho na planta."""
    from estructo.geometria import poligonos as pg
    from estructo.modelo import comandos as cm
    janela, planta, ed, tipo = janela_planta
    removida = tipo.lajes.pop(0)
    c = pg.centroide(removida.contorno)
    shaft = [(c[0] - 0.3, c[1] - 0.3), (c[0] + 0.3, c[1] - 0.3), (c[0] + 0.3, c[1] + 0.3), (c[0] - 0.3, c[1] + 0.3)]
    tipo.aberturas.append(el.Abertura("A9", laje_id="", contorno=shaft))
    planta.redesenhar()
    n = len(tipo.lajes)
    janela.iniciar_comando("modelagem.laje")
    janela.barra_opcoes.campos["h"].definir_valor(0.12)
    planta.ponto_escolhido(c)
    assert planta.confirmar_vazio() is not False and planta.fase_laje == "titulo"
    planta.ponto_cursor = c
    planta._atualizar_marcador()
    assert planta.previa_texto.brush().color() == QColor(CORES.vermelho)
    planta.ponto_escolhido(c)                              # sobre o shaft: não fecha
    assert len(tipo.lajes) == n and planta.fase_laje == "titulo"
    assert "abertura" in janela.statusBar().currentMessage()
    alvo = (c[0] + 1.0, c[1])
    planta.ponto_cursor = alvo
    planta._atualizar_marcador()
    assert planta.previa_texto.brush().color() != QColor(CORES.vermelho)
    planta.ponto_escolhido(alvo)
    assert len(tipo.lajes) == n + 1 and planta.comando is None
    nova = tipo.lajes[-1]
    assert janela._executar_dominio(cm.alterar(ed, nova.id, deslocamento_titulo=(0.0, 0.0)))
    from estructo.modelo import ERRO, validar
    assert [p for p in validar(janela.projeto) if p.severidade == ERRO and p.mensagem.startswith("C-08")]
    assert next(f for f in planta.figuras if f.elemento_id == nova.id).titulo_sobre_vazio
    rotulo = planta.rotulos[nova.id]
    from PySide6.QtWidgets import QGraphicsSimpleTextItem
    textos = [p for p in (rotulo, *rotulo.childItems()) if isinstance(p, QGraphicsSimpleTextItem)]
    assert textos and all(t.brush().color() == QColor(CORES.vermelho) for t in textos)
    janela.pilha_desfazer.undo()
    assert not [p for p in validar(janela.projeto) if p.mensagem.startswith("C-08")]
