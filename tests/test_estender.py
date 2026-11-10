"""Estender (stretch, pedido de 10/11/2026 00h00): com a caixa de cruzamento, os pilares cruzados andam inteiros; nas
vigas, lajes, eixos, bordos, aberturas e desenhos só andam os vértices dentro da caixa. Oráculos à mão."""
import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import comandos as cm
from estructo.modelo.elementos import DesenhoPlanta, Eixo, LancePilar, Laje, Pilar, Viga
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)


def _edificio():
    pav = Pavimento(nome="Tipo", cota=3.0)
    p1 = Pilar(nome="P1", x=0.0, y=0.0, lances=[LancePilar(pavimento_id=pav.id, b=0.2, h=0.2)])
    p2 = Pilar(nome="P2", x=5.0, y=0.0, lances=[LancePilar(pavimento_id=pav.id, b=0.2, h=0.2)])
    v1 = Viga(nome="V1", pontos=[(0.0, 0.0), (5.0, 0.0)], b=0.15, h=0.5)
    v2 = Viga(nome="V2", pontos=[(5.0, 0.0), (5.0, 4.0)], b=0.15, h=0.5)
    l1 = Laje(nome="L1", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0)], espessura=0.1)
    eixo = Eixo(nome="A", pontos=[(-1.0, -1.0), (6.0, -1.0)])
    cota = DesenhoPlanta(tipo="Inclinação", pontos=[(1.0, 2.0), (5.0, 2.0)])
    pav.vigas += [v1, v2]
    pav.lajes.append(l1)
    pav.desenhos.append(cota)
    ed = Edificio(nome="E", pilares=[p1, p2], pavimentos=[pav], eixos=[eixo])
    return ed, pav, p1, p2, v1, v2, l1, eixo, cota


def _plano(pontos):
    return [c for p in pontos for c in p]


def _depois(dif, ident):
    return next(e.depois for e in dif.alterados if e.id == ident)


def test_estender_para_a_direita():
    """Caixa x ∈ [4; 6], y ∈ [−2; 5] e vetor (1; 0,5):
    P2 (5; 0) → (6; 0,5) inteiro; P1 fora da caixa, não está na seleção.
    V1: (0; 0) fica, (5; 0) → (6; 0,5). V2: as duas pontas dentro → (6; 0,5) e (6; 4,5) (a viga toda anda).
    L1: (5; 0) → (6; 0,5) e (5; 4) → (6; 4,5); (0; 0) e (0; 4) ficam.
    Eixo A: (6; −1) → (7; −0,5); (−1; −1) fica. Inclinação: (5; 2) → (6; 2,5); (1; 2) fica."""
    ed, pav, p1, p2, v1, v2, l1, eixo, cota = _edificio()
    ids = [p2.id, v1.id, v2.id, l1.id, eixo.id, cota.id]
    dif = cm.estender(ed, ids, (4.0, -2.0, 6.0, 5.0), 1.0, 0.5)
    p = _depois(dif, p2.id)
    assert (p.x, p.y) == pytest.approx((6.0, 0.5))
    assert _plano(_depois(dif, v1.id).pontos) == pytest.approx(_plano([(0.0, 0.0), (6.0, 0.5)]))
    assert _plano(_depois(dif, v2.id).pontos) == pytest.approx(_plano([(6.0, 0.5), (6.0, 4.5)]))
    assert _plano(_depois(dif, l1.id).contorno) == pytest.approx(_plano([(0.0, 0.0), (6.0, 0.5), (6.0, 4.5), (0.0, 4.0)]))
    assert _plano(_depois(dif, eixo.id).pontos) == pytest.approx(_plano([(-1.0, -1.0), (7.0, -0.5)]))
    assert _plano(_depois(dif, cota.id).pontos) == pytest.approx(_plano([(1.0, 2.0), (6.0, 2.5)]))
    assert p1.id not in {e.id for e in dif.alterados}
    assert (p2.x, p2.y) == (5.0, 0.0)                 # a diferença não mexe no modelo antes de executada


def test_elemento_so_cruzado_por_um_lado_fica_e_viga_sem_comprimento_recusa():
    ed, pav, p1, p2, v1, v2, l1, eixo, cota = _edificio()
    # caixa no meio da V1 (x ∈ [2; 3]): nenhum vértice dentro, nada muda
    dif = cm.estender(ed, [v1.id], (2.0, -1.0, 3.0, 1.0), 1.0, 0.0)
    assert dif.alterados == ()
    # levar a ponta (5; 0) da V1 até (0; 0) deixaria a viga sem comprimento
    with pytest.raises(cm.ComandoRecusado):
        cm.estender(ed, [v1.id], (4.0, -1.0, 6.0, 1.0), -5.0, 0.0)


def test_estender_pela_planta_com_caixa_de_cruzamento_e_f12(janela_planta):  # noqa: F811
    """Caixa da direita para a esquerda em volta da ponta direita da V1 do exemplo (y = 0), F12, base e destino com
    +1 m em x: a ponta da V1 anda 1 m; a outra fica. Seleção por clique: o F12 recusa (pede a caixa)."""
    from PySide6.QtCore import QPointF
    janela, planta, ed, tipo = janela_planta
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    fim = tuple(v1.pontos[-1])
    ini = tuple(v1.pontos[0])
    janela._selecionar_do_3d(frozenset({v1.id}))
    planta.caixa_cruzamento = None
    assert not janela.estender_selecao()                    # sem a caixa de cruzamento
    x, y = fim
    a = planta.canvas.mapFromScene(QPointF(x + 0.3, y + 0.3))
    b = planta.canvas.mapFromScene(QPointF(x - 0.3, y - 0.3))
    planta._caixa = (QPointF(a), False, "")
    planta.soltar_caixa(QPointF(b))                          # da direita para a esquerda: cruzamento
    assert v1.id in planta.selecao and planta.caixa_cruzamento is not None
    assert janela.estender_selecao() and planta.comando == "estender"
    planta.ponto_escolhido((x, y))
    planta.ponto_escolhido((x + 1.0, y))
    assert tuple(v1.pontos[0]) == pytest.approx(ini) and tuple(v1.pontos[-1]) == pytest.approx((x + 1.0, y))
    janela.pilha_desfazer.undo()
    assert tuple(v1.pontos[-1]) == pytest.approx(fim)
