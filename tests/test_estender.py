"""Estender (stretch, pedido de 10/11/2026 00h00): com a caixa de cruzamento, os pilares cruzados andam inteiros; nas
vigas, lajes, eixos, bordos, aberturas e desenhos só andam os vértices dentro da caixa. Oráculos à mão."""
import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import comandos as cm
from estructo.modelo.elementos import Abertura, DesenhoPlanta, Eixo, FechamentoBordo, LancePilar, Laje, Pilar, Viga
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
    dif = cm.estender(ed, ids, (4.0, -2.0, 6.0, 5.0), 1.0, 0.5, pav.id)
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



def test_pilar_fora_da_caixa_fica_e_pilar_cruzado_na_borda_leva_as_pontas_das_vigas():
    """Revisão: o pilar só anda se a seção (nesta planta) cruza a caixa. P1 (0; 0) na seleção com a caixa em x ∈ [4; 6]
    não anda. Caixa x ∈ [5,05; 6], y ∈ [−1; 1] pega só a borda da seção do P2 (x de 4,9 a 5,1): o P2 anda (1; 0) inteiro
    e a ponta (5; 0) da V1, dentro da seção do P2, anda junto, embora fora da caixa: (5; 0) → (6; 0)."""
    ed, pav, p1, p2, v1, v2, l1, eixo, cota = _edificio()
    dif = cm.estender(ed, [p1.id], (4.0, -2.0, 6.0, 5.0), 1.0, 0.0, pav.id)
    assert dif.alterados == ()
    dif = cm.estender(ed, [p2.id, v1.id], (5.05, -1.0, 6.0, 1.0), 1.0, 0.0, pav.id)
    p = _depois(dif, p2.id)
    assert (p.x, p.y) == pytest.approx((6.0, 0.0))
    assert _plano(_depois(dif, v1.id).pontos) == pytest.approx(_plano([(0.0, 0.0), (6.0, 0.0)]))
    # a laje da seleção com o canto (5; 0) no P2 também leva o canto: (5; 0) → (6; 0); (5; 4) fica
    dif = cm.estender(ed, [p2.id, l1.id], (5.05, -1.0, 6.0, 1.0), 1.0, 0.0, pav.id)
    assert _plano(_depois(dif, l1.id).contorno) == pytest.approx(_plano([(0.0, 0.0), (6.0, 0.0), (5.0, 4.0), (0.0, 4.0)]))
    # V1 fora da seleção (a caixa só pegou o P2): a ponta apoiada no P2 anda junto mesmo assim
    dif = cm.estender(ed, [p2.id], (5.05, -1.0, 6.0, 1.0), 1.0, 0.0, pav.id)
    assert _plano(_depois(dif, v1.id).pontos) == pytest.approx(_plano([(0.0, 0.0), (6.0, 0.0)]))
    assert _plano(_depois(dif, v2.id).pontos) == pytest.approx(_plano([(6.0, 0.0), (5.0, 4.0)]))


def test_furo_abertura_bordo_e_laje_so_com_titulo():
    """Caixa x ∈ [2; 4], y ∈ [−1; 5], vetor (0,5; 0):
    furo (1; 1)–(3; 1)–(3; 2)–(1; 2) da L1: (3; 1) → (3,5; 1) e (3; 2) → (3,5; 2).
    abertura (3; 3)–(3,5; 3)–(3,5; 3,5)–(3; 3,5): toda dentro, anda inteira (+0,5 em x).
    bordo (1; 4)–(3; 4): (3; 4) → (3,5; 4). Laje só com o título em (3; 0,5): o ponto vai a (3,5; 0,5)."""
    ed, pav, p1, p2, v1, v2, l1, eixo, cota = _edificio()
    l1.furos = [[(1.0, 1.0), (3.0, 1.0), (3.0, 2.0), (1.0, 2.0)]]
    ab = Abertura(nome="A1", contorno=[(3.0, 3.0), (3.5, 3.0), (3.5, 3.5), (3.0, 3.5)])
    bordo = FechamentoBordo(nome="B1", pontos=[(1.0, 4.0), (3.0, 4.0)])
    solta = Laje(nome="L2", contorno=[], ponto_titulo=(3.0, 0.5))
    pav.aberturas.append(ab)
    pav.bordos.append(bordo)
    pav.lajes.append(solta)
    dif = cm.estender(ed, [l1.id, ab.id, bordo.id, solta.id], (2.0, -1.0, 4.0, 5.0), 0.5, 0.0, pav.id)
    assert _plano(_depois(dif, l1.id).furos[0]) == pytest.approx(_plano([(1.0, 1.0), (3.5, 1.0), (3.5, 2.0), (1.0, 2.0)]))
    assert _plano(_depois(dif, ab.id).contorno) == pytest.approx(_plano([(3.5, 3.0), (4.0, 3.0), (4.0, 3.5), (3.5, 3.5)]))
    assert _plano(_depois(dif, bordo.id).pontos) == pytest.approx(_plano([(1.0, 4.0), (3.5, 4.0)]))
    assert _depois(dif, solta.id).ponto_titulo == pytest.approx((3.5, 0.5))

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
    assert not janela.estender_selecao()                    # repetir pede outra caixa
    janela.pilha_desfazer.undo()
    assert tuple(v1.pontos[-1]) == pytest.approx(fim)
    # caixa feita, mas a seleção mudou por outra via (árvore, 3D): o F12 recusa
    planta._caixa = (QPointF(a), False, "")
    planta.soltar_caixa(QPointF(b))
    outra = next(v for v in tipo.vigas if v.id not in planta.ids_da_caixa)
    janela._selecionar_do_3d(frozenset({outra.id}))
    assert not janela.estender_selecao()
