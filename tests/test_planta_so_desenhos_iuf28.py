"""IU.F28 (fluidez, 11/12/2026): a diferença só de anotações (título automático, texto, cota) refaz na planta só os
desenhos, sem recalcular as figuras; a cena sai igual à da planta refeita inteira, na mesma ordem de empilhamento. E o
X dos vazios usa uma união das faces só para todos os vazios, com o mesmo resultado de antes."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGraphicsPathItem, QGraphicsSimpleTextItem

from estructo import planta as pl
from estructo.modelo import DesenhoPlanta
from estructo.modelo import comandos as cm
from tests.test_cortes_edicao import _janela


def _assinatura(planta):
    """Os itens da cena de cima para baixo, com o que se vê de cada um (sem a marca invisível dos desenhos)."""
    saida = []
    for item in planta.cena.items(Qt.SortOrder.DescendingOrder):
        if item.data(1) == "marca":
            continue
        r = item.sceneBoundingRect()
        linha = (type(item).__name__, item.zValue(), item.isVisible(), item.data(1), item.data(4), item.data(6),
                 tuple(round(v, 9) for v in (r.x(), r.y(), r.width(), r.height())))
        if isinstance(item, QGraphicsSimpleTextItem):
            linha += (item.text(), item.brush().color().name())
        if isinstance(item, QGraphicsPathItem):
            linha += (item.path().elementCount(), item.pen().color().name(), item.pen().widthF())
        saida.append(linha)
    return saida


def _fechar(janela):
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def _sem_refazer_tudo(planta, monkeypatch):
    chamadas = []
    original = type(planta)._redesenhar_cena
    monkeypatch.setattr(type(planta), "_redesenhar_cena",
                        lambda self, figuras: (chamadas.append(1), original(self, figuras))[1])
    return chamadas


def test_titulo_automatico_e_desfazer_refazem_so_os_desenhos(qtbot, monkeypatch):
    janela, planta, ed, tipo = _janela(qtbot)
    planta.definir_escala(50)
    tipo.desenhos.append(DesenhoPlanta("Texto", "TX1", pontos=[(1.0, 1.0)], texto="ANTES"))
    planta.redesenhar()
    chamadas = _sem_refazer_tudo(planta, monkeypatch)
    janela.registro.executar("desenho.titulo_automatico")
    assert chamadas == []                                   # o caminho curto
    curto = _assinatura(planta)
    assert any(x[-3:-2] == ("PLANTA DE FÔRMAS DO PAVIMENTO TIPO",) or "PLANTA DE FÔRMAS DO PAVIMENTO TIPO" in x
               for x in curto)
    planta.redesenhar()
    assert _assinatura(planta) == curto
    janela.pilha_desfazer.undo()
    curto = _assinatura(planta)
    planta.redesenhar()
    assert _assinatura(planta) == curto
    _fechar(janela)


def test_mover_texto_com_selecao_igual_a_planta_inteira(qtbot, monkeypatch):
    janela, planta, ed, tipo = _janela(qtbot)
    t = DesenhoPlanta("Texto", "TX2", pontos=[(2.0, 3.0)], texto="MOVER")
    tipo.desenhos.append(t)
    planta.redesenhar()
    planta.selecao = frozenset({t.id})
    planta._estilo_selecao()
    chamadas = _sem_refazer_tudo(planta, monkeypatch)
    assert janela._executar_dominio(cm.mover(ed, [t.id], 0.5, 0.25))
    assert chamadas == []
    selecao = planta.selecao
    curto = _assinatura(planta)
    planta.redesenhar()
    assert planta.selecao == selecao
    assert _assinatura(planta) == curto
    _fechar(janela)


def test_uniao_unica_das_faces_da_o_mesmo_vazio():
    def ret(x0, y0, x1, y1):
        return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
    figs = [pl.Figura("V1", "Viga", "V1", (ret(-0.1, -0.1, 4.1, 0.1),)),
            pl.Figura("V2", "Viga", "V2", (ret(-0.1, 2.9, 4.1, 3.1),)),
            pl.Figura("P1", "Pilar", "P1", (ret(-0.1, -0.1, 0.2, 0.3),)),
            pl.Figura("L9", "Laje", "L9", (ret(5.0, 0.0, 7.0, 3.0),), camada="abaixo")]
    painel = ret(0.0, 0.0, 4.0, 3.0)
    uniao = pl.uniao_das_faces(figs)
    assert pl.vazio_nas_faces(painel, figs, uniao) == pl.vazio_nas_faces(painel, figs)
    assert pl.uniao_das_faces([]) is None
    assert pl.vazio_nas_faces(painel, [], None) == pl.vazio_nas_faces(painel, [])


def test_ponto_do_titulo_da_laje_guardado_igual_a_conta():
    import random
    rnd = random.Random(28)
    pl._TITULOS_LAJE.clear()
    for _ in range(60):
        w, h = rnd.uniform(1, 8), rnd.uniform(1, 8)
        x, y = rnd.uniform(-20, 20), rnd.uniform(-20, 20)
        cx, cy = rnd.uniform(0.2, 0.8) * w, rnd.uniform(0.2, 0.8) * h    # um «L»: o centróide pode cair fora
        contorno = [(x, y), (x + w, y), (x + w, y + cy), (x + cx, y + cy), (x + cx, y + h), (x, y + h)]
        esperado = pl._ponto_do_titulo_da_laje(contorno)
        assert pl.ponto_do_titulo_da_laje(contorno) == esperado
        assert pl.ponto_do_titulo_da_laje(list(contorno)) == esperado          # da memória
    a = [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0)]
    b = [(-0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (-0.0, 2.0)]
    pl.ponto_do_titulo_da_laje(a)
    assert repr(pl.ponto_do_titulo_da_laje(b)) == repr(pl._ponto_do_titulo_da_laje(b))
