"""Pedido de 10/11/2026: a marca de nível da laje é independente do título; apagar tira só a marca; o comando Nível da
laje põe marcas onde se clica; o grip arrasta a marca."""
import pytest

from estructo import planta as pl
from estructo.geometria import poligonos as pg
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def _l1(tipo):
    return next(lj for lj in tipo.lajes if lj.nome == "L1")


def test_marca_automatica_e_separada_do_titulo(janela_planta):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    l1 = _l1(tipo)
    ident = pl.id_da_marca_nivel(l1.id, 0)
    assert ident in planta.marcas_nivel_itens and (planta.marcas_nivel_itens[ident].topLevelItem() is planta.marcas_nivel_itens[ident])
    titulo = planta.rotulos[l1.id]
    assert not [f for f in titulo.childItems() if f.data(1) == "nivel"]          # o título não leva o nível
    # automática: 9 mm de papel abaixo do ponto do título, na escala da vista
    fig = next(f for f in planta.figuras if f.elemento_id == l1.id and f.camada == "ativo")
    x, y = fig.posicao_rotulo
    esperado = (x, y - pl.altura_no_modelo(pl.MARCA_NIVEL_ABAIXO_MM, planta.escala_vista))
    marca = planta.marcas_nivel_itens[ident]
    assert (marca.pos().x(), marca.pos().y()) == pytest.approx(esperado)
    assert planta.elemento_em(planta.canvas.mapFromScene(marca.pos())) == ident


def test_apagar_so_a_marca_e_adicionar_outra(janela_planta):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    l1 = _l1(tipo)
    n = len(tipo.lajes)
    ident = pl.id_da_marca_nivel(l1.id, 0)
    janela._selecionar_do_3d(frozenset({ident}))
    assert janela.apagar_selecao()
    assert len(tipo.lajes) == n and l1.marcas_nivel == [] and ident not in planta.marcas_nivel_itens
    janela.pilha_desfazer.undo()
    assert l1.marcas_nivel is None and ident in planta.marcas_nivel_itens
    # Nível da laje: clique em (1; 1), dentro da L1 (0..4,5 × 0..5, centroide (2,25; 2,5)) → deslocamento (−1,25; −1,5)
    assert janela.registro.executar("lajes.nivel") is not False and planta.comando == "nivel_laje"
    planta.ponto_escolhido((1.0, 1.0))
    c = pg.centroide(l1.contorno)
    assert len(l1.marcas_nivel) == 2 and l1.marcas_nivel[1] == pytest.approx((1.0 - c[0], 1.0 - c[1]))
    assert c == pytest.approx((2.25, 2.5))
    segunda = planta.marcas_nivel_itens[pl.id_da_marca_nivel(l1.id, 1)]
    assert (segunda.pos().x(), segunda.pos().y()) == pytest.approx((1.0, 1.0))
    planta.ponto_escolhido((30.0, 30.0))                      # fora de laje: nada
    assert len(l1.marcas_nivel) == 2
    planta.cancelar()


def test_grip_arrasta_a_marca(janela_planta):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    l1 = _l1(tipo)
    ident = pl.id_da_marca_nivel(l1.id, 0)
    janela._selecionar_do_3d(frozenset({ident}))
    assert planta.elemento_do_grip() == ident and planta.grip.isVisible()
    antes = planta.marcas_nivel_itens[ident].pos()
    planta.rotuloMovido.emit(ident, (0.5, -0.25))
    depois = planta.marcas_nivel_itens[ident].pos()
    assert (depois.x() - antes.x(), depois.y() - antes.y()) == pytest.approx((0.5, -0.25))
    assert l1.marcas_nivel is not None and len(l1.marcas_nivel) == 1


def test_apagar_marcas_de_varias_lajes_desfaz_de_uma_vez(janela_planta):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    lajes = [lj for lj in tipo.lajes][:2]
    assert len(lajes) == 2
    marcas = frozenset(pl.id_da_marca_nivel(lj.id, 0) for lj in lajes)
    janela._selecionar_do_3d(marcas)
    assert janela.apagar_selecao()
    assert all(lj.marcas_nivel == [] for lj in lajes)
    janela.pilha_desfazer.undo()                              # um Ctrl+Z volta as duas
    assert all(lj.marcas_nivel is None for lj in lajes)
    janela._selecionar_do_3d(marcas)
    assert janela._ids_do_modelo() == []                      # Mover/Copiar não levam marcas


def test_marca_de_nivel_com_1px_na_tela(qtbot):
    """22/11/2026 (Eng. Rodrigo): o símbolo de cota de nível na planta com 1 px, cosmético (não engrossa com o zoom)."""
    from tests.test_lancamento import janela_planta as _jp
    janela, planta, ed, tipo = _jp.__wrapped__(qtbot)
    marcas = [i for i in planta.cena.items() if i.data(1) == "marca_nivel"]
    assert marcas and all(m.pen().isCosmetic() and m.pen().widthF() == 1.0 for m in marcas)
