"""Estilo de plotagem, pedidos do Eng. Rodrigo de 05/12/2026 (thread «ESTILO DE PLOTAGEM»):
1. o bloco de EPS da treliçada na plotagem: cantos vivos (sem arredondar), cor 9 e pena de 0,1 mm; só na treliçada
   (14h13/14h14 Cuiabá): o EPS da nervurada fica com pena fina na cor 8 e os cantos arredondados como antes;
2. a hachura do pilar que continua mais grossa na plotagem (pena impressa do nível, 0,18 mm, em vez do 1 px da tela);
3. o título e a dimensão da viga um pouco mais afastados da face (folga de 1,0 para 2,0 unidades de anotação);
4. o círculo do desnível em linha fina (1 px cosmético, não engrossa com o texto).
Oráculo: os valores pedidos, conferidos direto no esquema padrão e nos itens desenhados."""
import pytest
from PySide6.QtGui import QPainterPath

from estructo.desenho import esquema_plotagem as ep
from tests.test_enchimentos_lajes import ITEM
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def _curvas(caminho: QPainterPath) -> int:
    return sum(1 for k in range(caminho.elementCount())
               if caminho.elementAt(k).type == QPainterPath.ElementType.CurveToElement)


def test_eps_cor_9_pena_01_mm():
    e = ep.padrao()
    eps = e.propriedades("Cubeta", "enchimento_trelicada", "formas")
    assert (eps.nivel, eps.estilo_linha) == (9, "Contínua")
    assert e.pena_impressa(9).espessura_mm == pytest.approx(0.10)
    nervurada = e.propriedades("Cubeta", "enchimento", "formas")
    assert nervurada.nivel == 8 and e.pena_impressa(8).espessura_mm == pytest.approx(0.13)


def test_hachura_do_pilar_que_continua_mais_grossa():
    e = ep.padrao()
    h = e.propriedades("Pilar", "hachura_continua", "formas")
    assert e.pena_impressa(h.nivel).espessura_mm == pytest.approx(0.18)       # antes nível 8, 0,13 mm
    assert e.pena_impressa(h.nivel).cor != "#000000"                           # continua cinza


def test_folga_do_titulo_da_viga():
    from estructo_ui.planta.comum import FOLGA_TITULO_VIGA
    assert FOLGA_TITULO_VIGA == pytest.approx(2.0)


def _eps_na_plotagem(janela, planta, tipo, tipo_laje):
    from PySide6.QtCore import QPointF

    from estructo_ui import enchimentos_planta as ench
    from estructo.geometria import poligonos as pg
    laje = max(tipo.lajes, key=lambda x: pg.area(x.contorno) if len(x.contorno) >= 3 else 0)
    janela._enchimento = (ITEM, 0.05, 0.0)
    janela._selecionar_do_3d(frozenset({laje.id}))
    assert ench.iniciar_distribuir(janela) and planta.botao_direito(QPointF(10, 10))
    laje.nervura.peso_enchimento = 0.1                 # o vazio fica cheio: bloco de EPS (tipo_do_enchimento)
    laje.tipo = tipo_laje
    planta.definir_estado_plotagem("formas")
    return [f for f in planta.figuras if f.tipo == "Cubeta"]


def test_eps_da_trelicada_sem_cantos_arredondados(janela_planta):
    janela, planta, _ed, tipo = janela_planta
    eps = _eps_na_plotagem(janela, planta, tipo, "Treliçada")
    assert eps and all(f.situacao == "enchimento_trelicada" for f in eps)
    assert all(_curvas(planta.itens[f.elemento_id][0].path()) == 0 for f in eps)


def test_eps_da_nervurada_continua_arredondado(janela_planta):
    janela, planta, _ed, tipo = janela_planta
    eps = _eps_na_plotagem(janela, planta, tipo, "Nervurada")
    assert eps and all(f.situacao == "enchimento" for f in eps)
    assert all(_curvas(planta.itens[f.elemento_id][0].path()) == 4 for f in eps)


def test_hachura_do_pilar_com_a_pena_na_plotagem(janela_planta):
    _janela, planta, _ed, _tipo = janela_planta
    planta.definir_estado_plotagem("formas")
    pilar = next(f for f in planta.figuras if f.tipo == "Pilar" and f.preenchimento == "hachura"
                 and f.camada == "ativo")
    filhos = [i for i in planta.itens[pilar.elemento_id][0].childItems() if i.data(1) == "detalhe"]
    assert filhos and all(not i.pen().isCosmetic() for i in filhos)
    planta.definir_estado_plotagem("modelador")
    filhos = [i for i in planta.itens[pilar.elemento_id][0].childItems() if i.data(1) == "detalhe"]
    assert all(i.pen().isCosmetic() for i in filhos)


def test_circulo_do_desnivel_fino(janela_planta):
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QGraphicsSimpleTextItem
    _janela, planta, _ed, _tipo = janela_planta
    pai = QGraphicsSimpleTextItem("V1")
    planta._circulo_desnivel(pai, 0.30, QFont(), 0.0, 0.0)
    circulo = next(i for i in pai.childItems() if i.data(1) == "circulo_desnivel")
    assert circulo.pen().isCosmetic() and circulo.pen().widthF() == pytest.approx(1.0)
