"""Pedidos do Eng. Rodrigo de 11/11/2026: (10h01) a linha clara sobre a face da viga na plotagem era o contorno da
laje desenhado por cima da face; a laje passa a desenhar só as arestas que não estão sobre viga ou pilar. (10h02) no
modo de plotagem, os Parâmetros de visualização (10h16, modelo TQS) escolhem item a item o que aparece, inclusive o que
é do modelador e da verificação (eixo da viga, nós)."""
import pytest

from estructo import planta as pl
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def _fig(contorno, tipo="Laje", ident="X"):
    return pl.Figura(ident, tipo, ident, (tuple(contorno),))


def test_arestas_livres_da_laje_oraculo_manual():
    """Laje 4 × 3 com canto na origem; viga de 0,15 sob a aresta de baixo (faixa y de −0,15 a 0, a face em y = 0) e
    pilar no canto de cima à direita (3,8 a 4,2 × 2,8 a 3,2). Aresta de baixo: sobre a face → sai. Direita (x = 4, de
    y = 0 a 3): só o trecho de 2,8 a 3 cai no pilar → fica. Cima e esquerda: livres → ficam. Com a face 2 mm abaixo
    (y = −0,002, dentro da tolerância de 3 mm), a aresta de baixo continua saindo; a 5 mm, volta."""
    laje = _fig([(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)])
    viga = _fig([(-0.2, -0.15), (4.2, -0.15), (4.2, 0.0), (-0.2, 0.0)], "Viga", "V")
    pilar = _fig([(3.8, 2.8), (4.2, 2.8), (4.2, 3.2), (3.8, 3.2)], "Pilar", "P")
    livres = pl.arestas_livres_da_laje(laje, [viga, pilar])
    # direita: de (4; 0) até a face do pilar em y = 2,8 (o trecho de 2,8 a 3 é do pilar); cima: de x = 3,8 (face do
    # pilar) até 0; esquerda inteira
    esperado = [((4.0, 0.0), (4.0, 2.8)), ((3.8, 3.0), (0.0, 3.0)), ((0.0, 3.0), (0.0, 0.0))]
    assert len(livres) == 3
    for (a, b), (ea, eb) in zip(livres, esperado):
        assert a == pytest.approx(ea, abs=1e-9) and b == pytest.approx(eb, abs=1e-9)
    perto = _fig([(-0.2, -0.15), (4.2, -0.15), (4.2, -0.002), (-0.2, -0.002)], "Viga", "V")
    assert len(pl.arestas_livres_da_laje(laje, [perto])) == 3
    longe = _fig([(-0.2, -0.15), (4.2, -0.15), (4.2, -0.005), (-0.2, -0.005)], "Viga", "V")
    assert len(pl.arestas_livres_da_laje(laje, [longe])) == 4


def test_trecho_livre_da_borda_fica():
    """Revisão de 11/11/2026: viga mais curta que a borda (cobre x de 0 a 3,5 na aresta de baixo) → fica o trecho de
    3,5 a 4; vão entre duas vigas (0 a 2,1 e 2,4 a 4) → fica o trecho de 2,1 a 2,4."""
    laje = _fig([(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)])
    curta = _fig([(-0.2, -0.15), (3.5, -0.15), (3.5, 0.0), (-0.2, 0.0)], "Viga", "V")
    baixo = [s for s in pl.arestas_livres_da_laje(laje, [curta]) if abs(s[0][1]) < 1e-9 and abs(s[1][1]) < 1e-9]
    assert len(baixo) == 1 and baixo[0][0] == pytest.approx((3.5, 0.0)) and baixo[0][1] == pytest.approx((4.0, 0.0))
    v1 = _fig([(-0.2, -0.15), (2.1, -0.15), (2.1, 0.0), (-0.2, 0.0)], "Viga", "V1")
    v2 = _fig([(2.4, -0.15), (4.2, -0.15), (4.2, 0.0), (2.4, 0.0)], "Viga", "V2")
    baixo = [s for s in pl.arestas_livres_da_laje(laje, [v1, v2]) if abs(s[0][1]) < 1e-9 and abs(s[1][1]) < 1e-9]
    assert len(baixo) == 1 and baixo[0][0] == pytest.approx((2.1, 0.0)) and baixo[0][1] == pytest.approx((2.4, 0.0))


def test_laje_sem_contorno_sobre_a_viga_e_eixos_na_plotagem(janela_planta, monkeypatch):  # noqa: F811
    from PySide6.QtCore import Qt
    from estructo_ui.janelas.parametros_planta import JanelaParametrosPlanta
    janela, planta, ed, tipo = janela_planta
    planta.definir_estado_plotagem("formas")
    laje = next(f for f in planta.figuras if f.tipo == "Laje" and f.camada == "ativo")
    item = planta.itens[laje.elemento_id][0]
    assert item.pen().style() == Qt.PenStyle.NoPen                      # o contorno inteiro não é traçado
    filho = next(c for c in item.childItems() if c.data(1) == "linhas_laje")
    assert filho.path().elementCount() < 2 * sum(len(c) for c in laje.contornos)   # só parte das arestas
    eixos = lambda: [i for i in planta.cena.items() if i.data(1) == "eixo"]      # noqa: E731
    assert not eixos()                                                  # nas fôrmas o eixo da viga some
    assert planta.parametros_efetivos()["viga.eixos"] is False

    def marcar_eixos(self):
        self.caixas["viga.eixos"].setChecked(True)
        return True
    monkeypatch.setattr(JanelaParametrosPlanta, "exec", marcar_eixos)
    planta.botao_parametros.trigger()                                   # Exibir › Parâmetros de visualização…
    assert eixos()                                                      # marcado, aparece nas fôrmas
    assert planta.parametros_efetivos()["viga.eixos"] is True
    planta.definir_estado_plotagem("formas")                            # trocar o modo volta aos itens do modo
    assert not eixos()
    planta.definir_estado_plotagem("modelador")
    assert eixos()


def test_desmarcar_esconde_e_cancelar_nao_muda(janela_planta, monkeypatch):  # noqa: F811
    from estructo_ui.janelas.parametros_planta import JanelaParametrosPlanta
    janela, planta, ed, tipo = janela_planta
    visiveis = lambda: [i for i in planta.cena.items() if i.data(1) == "eixo"]  # noqa: E731
    antes = len(visiveis())
    assert antes

    def cancelar(self):
        self.limpar()
        return False
    monkeypatch.setattr(JanelaParametrosPlanta, "exec", cancelar)
    janela.registro.executar("modelo.parametros_visualizacao")
    assert len(visiveis()) == antes and planta.parametros_visualizacao is None

    def limpar(self):
        self.limpar()
        return True
    monkeypatch.setattr(JanelaParametrosPlanta, "exec", limpar)
    janela.registro.executar("modelo.parametros_visualizacao")
    assert not visiveis()
