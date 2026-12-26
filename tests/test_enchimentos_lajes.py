"""P.14: distribuição de enchimentos (cubetas e blocos de treliçada) nas lajes.

Oráculo independente: contagem e posições pela conta à mão em cada teste (malha no intereixo, só enchimentos inteiros
na região útil, D-320). Fôrmas de teste com medidas redondas, não de fabricante (D-95).
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.modelo import comandos as cm
from estructo.modelo import enchimentos as en
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo.elementos import Laje, VazioLaje
from estructo.modelo.formas_nervura import FormaNervura

# cubeta de teste: intereixo 0,80 nas duas direções, vazio 0,70 embaixo e 0,60 em cima (pegada 0,70 × 0,70)
CUBETA = FormaNervura("T80", "teste", "bidirecional", 0.20, 0.80, 0.70, 0.60, 0.80, 0.70, 0.60)
ITEM = en.ItemEnchimento("T80", "teste", "Nervurada", CUBETA, capa=0.05)
RET = [(0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0)]


def _centros(vazios):
    return sorted((round(v.centro[0], 4), round(v.centro[1], 4)) for v in vazios)


def test_pegada_e_passo():
    assert en.pegada(CUBETA) == (0.70, 0.70)
    assert en.passo(CUBETA) == (0.80, 0.80)


def test_retangulo_centralizado():
    # região útil 4,8 × 3,8 (afastamento 0,10). Em x: n = floor((4,8 − 0,7)/0,8) + 1 = 6; largura da malha
    # 5·0,8 + 0,7 = 4,7, sobra 0,1 → primeiro centro 0,10 + 0,05 + 0,35 = 0,50. Em y: n = floor((3,8 − 0,7)/0,8) + 1 = 4;
    # malha 3,1, sobra 0,7 → primeiro centro 0,10 + 0,35 + 0,35 = 0,80.
    crit = en.CriteriosDistribuicao(afastamento_borda=0.10)
    vazios = en.distribuir(RET, CUBETA, 0.0, crit)
    xs = [0.5 + 0.8 * i for i in range(6)]
    ys = [0.8 + 0.8 * j for j in range(4)]
    assert _centros(vazios) == sorted((round(x, 4), round(y, 4)) for x in xs for y in ys)


def test_retangulo_a_partir_do_canto():
    crit = en.CriteriosDistribuicao(afastamento_borda=0.10, alinhamento="a partir do canto")
    vazios = en.distribuir(RET, CUBETA, 0.0, crit)
    assert len(vazios) == 24
    assert min(_centros(vazios)) == (0.45, 0.45)          # 0,10 + 0,70/2


def test_giro_leva_a_mesma_malha():
    # a laje e a fôrma giradas de 30° em torno da origem: os centros são os de 0° girados (mesmo alinhamento)
    a = math.radians(30)
    gira = lambda p: (p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a))  # noqa: E731
    crit = en.CriteriosDistribuicao(afastamento_borda=0.10)
    base = en.distribuir(RET, CUBETA, 0.0, crit)
    girados = en.distribuir([gira(p) for p in RET], CUBETA, 30.0, crit)
    assert _centros(girados) == sorted((round(gira(v.centro)[0], 4), round(gira(v.centro)[1], 4)) for v in base)


def test_pilar_no_meio_tira_as_cubetas_proximas():
    # pilar 0,2 × 0,2 com centro (2,5; 2,0) e afastamento 0,5: fica livre só fora de [1,9; 3,1] × [1,4; 2,6].
    # Centros em x 0,5; 1,3; 2,1; 2,9; 3,7; 4,5 (pegada ± 0,35): 2,1 (1,75–2,45) e 2,9 (2,55–3,25) cruzam; 1,3 para em
    # 1,65 e 3,7 começa em 3,35. Em y 0,8; 1,6; 2,4; 3,2: 1,6 (1,25–1,95) e 2,4 (2,05–2,75) cruzam. Saem 2 × 2 = 4.
    pilar = [(2.4, 1.9), (2.6, 1.9), (2.6, 2.1), (2.4, 2.1)]
    crit = en.CriteriosDistribuicao(afastamento_borda=0.10, afastamento_pilar=0.5)
    vazios = en.distribuir(RET, CUBETA, 0.0, crit, pilares=[pilar])
    assert len(vazios) == 20
    for x in (2.1, 2.9):
        for y in (1.6, 2.4):
            assert (x, y) not in _centros(vazios)
    assert (1.3, 1.6) in _centros(vazios) and (3.7, 2.4) in _centros(vazios)


def test_laje_em_l_e_furo():
    # L: o retângulo 5 × 4 sem o quadrante [2,5; 5] × [2; 4]. Sem afastamento, centralizado na caixa 5 × 4:
    # x: n = floor(4,3/0,8) + 1 = 6, malha 4,7, primeiro 0,15 + 0,35 = 0,50; y: n = 5 (malha 3,9), primeiro 0,40.
    # Na parte de cima (y ≥ 2 − folga) só cabem as de x + 0,35 ≤ 2,5: x = 0,5; 1,3; 2,1 (2,45 ≤ 2,5).
    # Fileiras y = 0,4; 1,2 inteiras (6 cada); y = 2,0 (1,65–2,35) cruza o recorte → só 3; 2,8 e 3,6 → 3 cada.
    laje_l = [(0, 0), (5, 0), (5, 2), (2.5, 2), (2.5, 4), (0, 4)]
    vazios = en.distribuir(laje_l, CUBETA, 0.0, en.CriteriosDistribuicao())
    assert len(vazios) == 6 + 6 + 3 + 3 + 3
    # furo [0,9; 1,7] × [0; 0,8] tira só a cubeta de centro (1,3; 0,4) (0,95–1,65 × 0,05–0,75); as vizinhas param em
    # 0,85 (x), 1,75 (x) e 0,85 (y), fora dele
    furo = [(0.9, 0.0), (1.7, 0.0), (1.7, 0.8), (0.9, 0.8)]
    sem_faixa = en.CriteriosDistribuicao(faixa_abertura=0.0)
    com_furo = en.distribuir(laje_l, CUBETA, 0.0, sem_faixa, furos=[furo])
    assert (1.3, 0.4) not in _centros(com_furo) and len(com_furo) == len(vazios) - 1
    # faixa maciça de 0,10 em volta do furo (pedido de 13/11/2026 14h27): zona [0,8; 1,8] × [−0,1; 0,9]; saem também
    # (0,5; 0,4) (vai até 0,85 > 0,8), (2,1; 0,4) (começa em 1,75 < 1,8) e (1,3; 1,2) (começa em 0,85 < 0,9)
    com_faixa = _centros(en.distribuir(laje_l, CUBETA, 0.0, en.CriteriosDistribuicao(faixa_abertura=0.10),
                                       furos=[furo]))
    assert not {(1.3, 0.4), (0.5, 0.4), (2.1, 0.4), (1.3, 1.2)} & set(com_faixa)
    assert {(2.9, 0.4), (0.5, 2.0)} <= set(com_faixa)


def test_trelicada_blocos_ao_longo_das_vigotas():
    # bloco 0,30 embaixo, 0,25 em cima, 1,00 de comprimento, altura 0,08; vigota de base 0,12 → intereixo 0,42.
    # Laje 4 × 3, sem afastamento: em x, n = floor((4 − 1)/1) + 1 = 4 (malha 4,0, sobra 0) → 0,5; 1,5; 2,5; 3,5.
    # Em y (pedido de 22/11/2026 10h33: sem a vigota obrigatória junto da borda, o bloco encosta na viga, prancha 015):
    # livre 3,0; n blocos com n − 1 vigotas entre eles: n = floor((3,0 + 0,12)/0,42) = 7, o primeiro em 0,15, o último
    # em 0,15 + 6 · 0,42 = 2,67; sobra 3,0 − (7 · 0,30 + 6 · 0,12) = 0,18: vigota e corte de 0,06 < 0,10, fica maciço.
    from estructo.tqs.catalogo_lajes import Enchimento
    item = en.item_de_enchimento_tqs(Enchimento("teste", "EPS 8", 0.08, 0.30, 0.25, 1.00, 0.0, 0.15), 0.12)
    assert item.tipo_laje == "Treliçada" and math.isclose(item.forma.intereixo_x, 0.42)
    vazios = en.distribuir([(0, 0), (4, 0), (4, 3), (0, 3)], item.forma, 0.0, en.CriteriosDistribuicao())
    assert len(vazios) == 28
    assert min(_centros(vazios)) == (0.5, 0.15)
    assert max(_centros(vazios)) == (3.5, round(0.15 + 6 * 0.42, 4))


def test_trelicada_folga_entre_blocos():
    # com folga 0,05 o passo em x vira 1,05: n = floor(3/1,05) + 1 = 3 por fileira; 7 fileiras (teste anterior)
    from estructo.tqs.catalogo_lajes import Enchimento
    item = en.item_de_enchimento_tqs(Enchimento("teste", "EPS 8", 0.08, 0.30, 0.25, 1.00, 0.0, 0.15), 0.12)
    vazios = en.distribuir([(0, 0), (4, 0), (4, 3), (0, 3)], item.forma, 0.0, en.CriteriosDistribuicao(folga=0.05))
    assert len(vazios) == 3 * 7


def test_contorno_da_cubeta_girada():
    c = en.contorno_da_cubeta(CUBETA, 90.0, VazioLaje((1.0, 1.0)), "inferior")
    assert all(math.isclose(abs(x - 1.0), 0.35, abs_tol=1e-9) and math.isclose(abs(y - 1.0), 0.35, abs_tol=1e-9)
               for x, y in c)
    sup = en.contorno_da_cubeta(CUBETA, 0.0, VazioLaje((0.0, 0.0)), "superior")
    assert max(x for x, _ in sup) == pytest.approx(0.30)


def test_ids_de_cubeta():
    assert en.cubeta_do_id(en.id_da_cubeta("L-1", 7)) == ("L-1", 7)
    assert en.cubeta_do_id("L-1") is None
    assert en.separar(["a#cubeta:1", "b", "a#cubeta:2"]) == (["a#cubeta:1", "a#cubeta:2"], ["b"])


def _projeto():
    from tests.test_elementos_fisicos import _edificio, _pav
    projeto = Projeto(obra=Obra("Obra", autores=["A"]))
    ed = adicionar_edificio(projeto, _edificio())
    pav = _pav(ed, "Tipo")
    pav.lajes.append(Laje(nome="L9", contorno=list(RET), espessura=0.12))
    return projeto, ed, pav.lajes[-1]


def test_comandos_distribuir_mover_apagar_com_desfazer():
    projeto, ed, laje = _projeto()
    hist = cm.Historico(projeto)
    crit = en.CriteriosDistribuicao(afastamento_borda=0.10)
    hist.executar(en.distribuir_nas_lajes(ed, [laje.id], ITEM, 0.05, 0.0, crit))
    assert laje.tipo == "Nervurada" and laje.espessura == pytest.approx(0.25)
    assert len(laje.nervura.vazios) == 24
    # mover duas cubetas pelo Mover comum (IDs de cubeta)
    ids = [en.id_da_cubeta(laje.id, 0), en.id_da_cubeta(laje.id, 1)]
    antes = [tuple(laje.nervura.vazios[k].centro) for k in (0, 1)]
    hist.executar(cm.mover(ed, ids, 0.1, -0.2))
    assert [tuple(laje.nervura.vazios[k].centro) for k in (0, 1)] == [
        (round(x + 0.1, 6), round(y - 0.2, 6)) for x, y in antes]
    # apagar uma pelo Apagar comum
    hist.executar(cm.apagar(ed, [en.id_da_cubeta(laje.id, 5)]))
    assert len(laje.nervura.vazios) == 23 and laje in _pav_de(ed, laje)
    hist.desfazer()
    assert len(laje.nervura.vazios) == 24
    # inserir uma só
    hist.executar(en.inserir_cubeta(ed, laje.id, (9.0, 9.0)))
    assert laje.nervura.vazios[-1].centro == (9.0, 9.0)
    # apagar todas
    hist.executar(en.apagar_todas(ed, [laje.id]))
    assert laje.nervura.vazios == [] and laje.tipo == "Nervurada"
    for _ in range(4):
        hist.desfazer()
    assert laje.tipo == "Maciça" and laje.nervura is None and laje.espessura == 0.12


def test_inserir_cubeta_em_laje_macica_pede_o_item():
    projeto, ed, laje = _projeto()
    with pytest.raises(cm.ComandoRecusado):
        en.inserir_cubeta(ed, laje.id, (1.0, 1.0))
    dif = en.inserir_cubeta(ed, laje.id, (1.0, 1.0), ITEM)
    cm.Historico(projeto).executar(dif)
    assert laje.tipo == "Nervurada" and len(laje.nervura.vazios) == 1 and laje.nervura.capa == 0.05


def test_mover_a_laje_leva_as_cubetas():
    projeto, ed, laje = _projeto()
    hist = cm.Historico(projeto)
    hist.executar(en.distribuir_nas_lajes(ed, [laje.id], ITEM, 0.05, 0.0, en.CriteriosDistribuicao()))
    c0 = tuple(laje.nervura.vazios[0].centro)
    hist.executar(cm.mover(ed, [laje.id, en.id_da_cubeta(laje.id, 0)], 1.0, 0.0))
    assert tuple(laje.nervura.vazios[0].centro) == (c0[0] + 1.0, c0[1])      # anda uma vez só, com a laje


def test_cubetas_da_laje_para_a_planta():
    _projeto_, _ed, laje = _projeto()
    from estructo.modelo.elementos import NervuraLaje
    laje.tipo = "Nervurada"
    laje.nervura = NervuraLaje(CUBETA, 0.05, 0.0, 0.0, [VazioLaje((1.0, 1.0))])
    (c,) = en.cubetas_da_laje(laje)
    assert c.ident == en.id_da_cubeta(laje.id, 0) and len(c.contorno) == 4 and len(c.interno) == 4


def test_item_do_usuario_ida_e_volta():
    assert en.item_dos_dados(en.item_para_dados(ITEM)) == ITEM
    with pytest.raises(ValueError):
        en.item_dos_dados({**en.item_para_dados(ITEM), "tipo_laje": "Maciça"})


def _pav_de(ed, laje):
    return next(p.lajes for p in ed.pavimentos if laje in p.lajes)


def test_item_proprio_pela_planta():
    # cubeta 0,70 (x) × 0,50 (y) embaixo, passos 0,80 e 0,60: pegada (0,70; 0,50) e passo (0,80; 0,60)
    item = en.item_proprio("R", "eu", "Nervurada", 0.2, 0.70, 0.60, 0.50, 0.40, 0.80, 0.60)
    assert en.pegada(item.forma) == (0.70, 0.50) and en.passo(item.forma) == (0.80, 0.60)
    bloco = en.item_proprio("B", "eu", "Treliçada", 0.08, 1.0, 1.0, 0.30, 0.25, 0.0, 0.42)
    assert en.pegada(bloco.forma) == (1.0, 0.30) and en.passo(bloco.forma) == (1.0, 0.42)
    with pytest.raises(ValueError):
        en.item_proprio("X", "eu", "Nervurada", 0.2, 0.9, 0.9, 0.5, 0.4, 0.8, 0.6)    # vazio maior que o passo


# --- tela -----------------------------------------------------------------------------------------------------------
from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def test_planta_distribuir_selecionar_mover_apagar(janela_planta):
    """Ribbon › Lajes › Distribuir enchimentos com a laje já selecionada: o botão direito distribui e a planta volta ao
    Selecionar; cada cubeta é objeto da planta (seleção, Mover, Delete) e o Ctrl+Z desfaz cada passo."""
    from PySide6.QtCore import QPointF
    from estructo_ui import enchimentos_planta as ench
    janela, planta, ed, tipo = janela_planta
    laje = max(tipo.lajes, key=lambda x: abs(__import__("estructo.geometria.poligonos", fromlist=["area"]).area(
        x.contorno)) if len(x.contorno) >= 3 else 0)
    janela._enchimento = (ITEM, 0.05, 0.0)
    janela._selecionar_do_3d(frozenset({laje.id}))
    assert ench.iniciar_distribuir(janela) and planta.comando == "enchimento"
    assert planta.lajes_enchimento == [laje.id]
    assert planta.botao_direito(QPointF(10, 10))
    assert planta.comando is None and laje.tipo == "Nervurada" and laje.nervura.vazios
    n = len(laje.nervura.vazios)
    cubetas = [f for f in planta.figuras if f.tipo == "Cubeta"]
    assert len(cubetas) == n and [i for i in planta.cena.items() if i.data(1) == "linhas_cubeta"]
    alvo = cubetas[0].elemento_id
    c0 = tuple(laje.nervura.vazios[0].centro)
    janela._selecionar_do_3d(frozenset({alvo}))
    assert janela._mover(planta, (0.0, 0.0), (0.1, 0.0))
    assert tuple(laje.nervura.vazios[0].centro) == (round(c0[0] + 0.1, 6), c0[1])
    janela._selecionar_do_3d(frozenset({alvo}))
    assert janela.apagar_selecao() and len(laje.nervura.vazios) == n - 1
    janela.pilha_desfazer.undo()
    janela.pilha_desfazer.undo()
    assert len(laje.nervura.vazios) == n and tuple(laje.nervura.vazios[0].centro) == c0
    # Inserir cubeta: cada clique dentro da laje insere uma; Enter conclui
    assert ench.iniciar_cubeta(janela) and planta.comando == "cubeta"
    dentro = tuple(laje.nervura.vazios[0].centro)
    planta.ponto_escolhido(dentro)
    assert len(laje.nervura.vazios) == n + 1
    planta.concluir_e_selecionar()
    assert planta.comando is None
    # apagar todos os enchimentos da laje
    janela._selecionar_do_3d(frozenset({laje.id}))
    assert ench.apagar_todos(janela) and laje.nervura.vazios == []
    janela.pilha_desfazer.undo()
    assert len(laje.nervura.vazios) == n + 1


def test_planta_vigotas_justapostas(janela_planta):
    """P.14e: Ribbon › Lajes › Vigotas justapostas: dois cliques na linha (paralela às vigotas) põem o grupo e os
    blocos se redistribuem; o grupo é objeto da planta (seleção, Delete) e o Ctrl+Z desfaz."""
    from estructo.geometria import poligonos as pg
    from estructo_ui import enchimentos_planta as ench
    janela, planta, ed, tipo = janela_planta
    laje = max((x for x in tipo.lajes if len(x.contorno) >= 3), key=lambda x: abs(pg.area(x.contorno)))
    janela._enchimento = (_eps(), 0.04, 0.0)
    assert ench.distribuir(janela, planta, [laje.id])
    n = len(laje.nervura.vazios)
    xs = [x for x, _ in laje.contorno]
    ys = [y for _, y in laje.contorno]
    ym = (min(ys) + max(ys)) / 2
    assert ench.iniciar_justapostas(janela, 3) and planta.comando == "justapostas"
    planta.ponto_escolhido((min(xs) + 0.2, ym))
    assert not laje.nervura.justapostas                        # só o primeiro ponto
    planta.ponto_escolhido((max(xs) - 0.2, ym))
    assert len(laje.nervura.justapostas) == 1 and laje.nervura.justapostas[0].quantidade == 3
    assert len(laje.nervura.vazios) != n or any(abs(v.centro[1] - ym) > 0.3 for v in laje.nervura.vazios)
    assert all(abs(v.centro[1] - ym) >= 0.18 + 0.15 - 1e-6 for v in laje.nervura.vazios)  # faixa 3 · 0,12 livre
    planta.concluir_e_selecionar()
    assert planta.comando is None
    gid = en.id_da_justaposta(laje.id, 0)
    assert any(f.elemento_id == gid for f in planta.figuras)
    janela._selecionar_do_3d(frozenset({gid}))
    assert janela.apagar_selecao() and laje.nervura.justapostas == []
    janela.pilha_desfazer.undo()
    assert len(laje.nervura.justapostas) == 1


def test_catalogo_lista_itens_proprios_e_do_tqs(qtbot, tmp_path):
    from estructo_ui.janelas.enchimentos import JanelaEnchimentos
    from estructo.tqs.catalogo_lajes import Enchimento
    bloco = en.item_de_enchimento_tqs(Enchimento("teste", "EPS 8", 0.08, 0.30, 0.25, 1.00, 0.0, 0.15), 0.12)
    j = JanelaEnchimentos([bloco], [ITEM], ["FABNER.DAT não encontrado"], {"Nervurada": 0.05, "Treliçada": 0.04})
    qtbot.addWidget(j)
    assert [i.nome for i in j.visiveis()] == ["T80"] and j.item_escolhido() == ITEM
    assert j.capa.valor() == pytest.approx(0.05)
    j.tipo.setCurrentText("Treliçada")
    assert j.item_escolhido() == bloco and j.capa.valor() == pytest.approx(0.04)
    assert not j.botao_apagar.isEnabled()                          # item do TQS não se apaga
    novo = j.novo_item(en.item_proprio("R", "eu", "Treliçada", 0.08, 1.0, 1.0, 0.3, 0.25, 0.0, 0.42))
    assert j.item_escolhido() == novo and j.botao_apagar.isEnabled()
    assert j.fracionamento.currentText() == "recorte livre"        # EPS: recorte em qualquer medida (D-320)
    j._sair("distribuir")
    assert j.acao == "distribuir" and j.escolha()[0] == novo
    j.fracionamento.setCurrentText("só inteiras")
    assert j.escolha()[0].fracionamento == "só inteiras" and j.escolha()[0].chave == novo.chave


def test_meia_cubeta_fecha_a_sobra_em_uma_direcao():
    # D-320 (Atex tem meia cubeta). Laje 5,2 × 4,0, a partir do canto, sem afastamento.
    # x: n = floor((5,2 − 0,7)/0,8) + 1 = 6 inteiras, a última até 4,70; a célula seguinte (4,80–5,50) só tem 0,40 dentro
    # da laje; a meia peça (0,70 − 0,80/2 = 0,30) cabe, encostada no lado de dentro: 4,80–5,10, centro 4,95.
    # y: 5 fileiras, a última até 3,90; a célula de cima (4,00–4,70) não tem nada dentro. Total 6·5 + 5 meias = 35.
    laje = [(0, 0), (5.2, 0), (5.2, 4.0), (0, 4.0)]
    canto = en.CriteriosDistribuicao(alinhamento="a partir do canto")
    assert len(en.distribuir(laje, CUBETA, 0.0, canto)) == 30
    vazios = en.distribuir(laje, CUBETA, 0.0, en.CriteriosDistribuicao(alinhamento="a partir do canto",
                                                                       fracionamento="meia peça"))
    meias = [v for v in vazios if v.medida_x]
    assert len(vazios) == 35 and len(meias) == 5
    assert all(math.isclose(v.centro[0], 4.95, abs_tol=1e-6) for v in meias)
    # a medida guardada dá a pegada de 0,30 pelo corte vertical da D-99
    c = en.contorno_da_cubeta(CUBETA, 0.0, meias[0], "pegada")
    assert max(x for x, _ in c) - min(x for x, _ in c) == pytest.approx(0.30)


def test_eps_recortado_em_qualquer_medida():
    # Treliçada com EPS (recorte livre). Laje 4,3 × 3,0, a partir do canto: em x, 4 blocos inteiros (até 4,00) e um
    # recortado de 0,30 (centro 4,15); em y, vigota nas bordas: 6 fileiras inteiras e uma de blocos cortados em 0,24
    # (2,64 a 2,88). Total 7 · 5 = 35; 7 recortados no comprimento.
    from estructo.tqs.catalogo_lajes import Enchimento
    item = en.item_de_enchimento_tqs(Enchimento("teste", "EPS 8", 0.08, 0.30, 0.25, 1.00, 0.0, 0.15), 0.12)
    assert item.fracionamento == "recorte livre"
    crit = en.CriteriosDistribuicao(alinhamento="a partir do canto", fracionamento=item.fracionamento)
    vazios = en.distribuir([(0, 0), (4.3, 0), (4.3, 3.0), (0, 3.0)], item.forma, 0.0, crit)
    cortados = [v for v in vazios if v.medida_x]
    assert len(vazios) == 35 and len(cortados) == 7
    assert all(v.medida_x == pytest.approx(0.30) and v.centro[0] == pytest.approx(4.15) for v in cortados)


def test_fabricante_com_meia_cubeta_pelo_criterio():
    from estructo.tqs.catalogo_lajes import FormaCatalogo
    fc = FormaCatalogo("Atex", CUBETA, 0.05, 0.0, (0.0, 0.0), 0.0)
    assert en.item_de_forma_tqs(fc, ("atex",)).fracionamento == "meia peça"
    assert en.item_de_forma_tqs(replace_fab(fc, "Impacto"), ("Atex",)).fracionamento == "só inteiras"


def replace_fab(fc, fabricante):
    from dataclasses import replace
    return replace(fc, fabricante=fabricante)


# --- P.14d: nervuras transversais das lajes unidirecionais (Eng. Rodrigo, 13/11/2026 12h56 e 12h58: a primeira no
# meio da laje, depois a cada N blocos) -----------------------------------------------------------------------------
def _eps():
    from estructo.tqs.catalogo_lajes import Enchimento
    return en.item_de_enchimento_tqs(Enchimento("teste", "EPS 8", 0.08, 0.30, 0.25, 1.00, 0.0, 0.15), 0.12)


def test_eixos_das_nervuras_transversais():
    # Vão 0 a 9,0, a cada 2 blocos de 1,00 (ocupam 2,00), nervura de 0,10: passo entre eixos 2,10. Meio 4,5;
    # 4,5 ± 2,1 = 2,4 e 6,6; 4,5 ± 4,2 = 0,3 e 8,7 (faixa 0,25 a 0,35, cabe); 4,5 ± 6,3 sai do vão.
    crit = en.CriteriosDistribuicao(blocos_transversal=2, largura_transversal=0.10)
    assert en.nervuras_transversais(0.0, 9.0, 2.0, crit) == pytest.approx([0.3, 2.4, 4.5, 6.6, 8.7])
    assert en.nervuras_transversais(0.0, 9.0, 2.0, en.CriteriosDistribuicao()) == []


def test_trelicada_com_nervura_transversal_a_cada_dois_blocos():
    # Laje 6,1 × 3,0, blocos de 1,00, a cada 2 blocos, nervura de 0,10. Meio 3,05, passo 2,10: eixos 0,95; 3,05; 5,15
    # (faixas maciças 0,90–1,00; 3,00–3,10; 5,10–5,20). Trechos: [0; 0,9] sem bloco inteiro; [1,0; 3,0] com 2 blocos
    # encostados na nervura do meio (centros 2,5 e 1,5); [3,1; 5,1] com 3,6 e 4,6; [5,2; 6,1] sem bloco inteiro.
    # Em y, 7 fileiras (bloco encostado nas bordas, teste acima). Só inteiros: 4 · 7 = 28.
    crit = en.CriteriosDistribuicao(blocos_transversal=2, largura_transversal=0.10)
    laje = [(0, 0), (6.1, 0), (6.1, 3.0), (0, 3.0)]
    vazios = en.distribuir(laje, _eps().forma, 0.0, crit)
    assert len(vazios) == 28
    assert sorted({round(v.centro[0], 4) for v in vazios}) == [1.5, 2.5, 3.6, 4.6]
    # EPS com recorte livre: as pontas de 0,90 (≥ 0,10) ganham um bloco cortado cada (centros 0,45 e 5,65). Em y,
    # sobra 3,0 − (7 · 0,30 + 6 · 0,12) = 0,18: vigota e corte de 0,06 < 0,10, maciço (bloco encostado nas bordas,
    # 22/11/2026). 6 posições · 7 fileiras = 42.
    eps = en.distribuir(laje, _eps().forma, 0.0, replace(crit, fracionamento="recorte livre"))
    assert len(eps) == 42
    assert sorted({round(v.centro[0], 4) for v in eps}) == [0.45, 1.5, 2.5, 3.6, 4.6, 5.65]


def test_nervura_transversal_nao_mexe_na_bidirecional():
    crit = en.CriteriosDistribuicao(blocos_transversal=2)
    assert _centros(en.distribuir(RET, CUBETA, 0.0, crit)) == _centros(en.distribuir(RET, CUBETA, 0.0))


def test_criterios_padrao_da_vigota_e_das_nervuras_transversais():
    from estructo import criterios as cr
    assert cr.POR_CHAVE["lajes_enchimento_base_vigota"].padrao == pytest.approx(0.13)       # Eng. Rodrigo: 13 × 3 cm
    assert cr.POR_CHAVE["lajes_enchimento_altura_vigota"].padrao == pytest.approx(0.03)
    c = en.criterios_do_tipo("Treliçada", lambda k: cr.POR_CHAVE[k].padrao)
    assert c.blocos_transversal == 0 and c.largura_transversal == pytest.approx(0.10)


# --- P.14e: vigotas justapostas (pedido de 13/11/2026 13h01 Cuiabá) -------------------------------------------------
def _grupo(y0, quantidade, x0=0.0, x1=4.0):
    from estructo.modelo.elementos import VigotasJustapostas
    return VigotasJustapostas((x0, y0), (x1, y0), quantidade)


def _fileiras(vazios):
    return sorted({round(v.centro[1], 4) for v in vazios})


def test_um_grupo_de_vigotas_justapostas():
    # Bloco 0,30 (pegada em y), base da vigota 0,12, intereixo 0,42. Laje 4 × 3, só inteiros. Duas vigotas
    # justapostas no eixo y = 1,5: faixa de 2 · 0,12 = 0,24, de 1,38 a 1,62. Abaixo, a malha parte do grupo:
    # 1,38 − 0,15 = 1,23; 0,81; 0,39 (borda do último em 0,24, a vigota da borda de 0 a 0,12 cabe; um quarto bloco
    # não). Acima: 1,62 + 0,15 = 1,77; 2,19; 2,61 (até 2,76; a vigota da borda vai de 2,88 a 3,0).
    # 6 fileiras · 4 blocos = 24.
    vazios = en.distribuir([(0, 0), (4, 0), (4, 3), (0, 3)], _eps().forma, 0.0, en.CriteriosDistribuicao(),
                           justapostas=[_grupo(1.5, 2)])
    assert _fileiras(vazios) == [0.39, 0.81, 1.23, 1.77, 2.19, 2.61]
    assert len(vazios) == 24 and all(v.medida_y == 0 for v in vazios)


def test_dois_grupos_com_bloco_cortado_entre_eles():
    # Grupos: 2 vigotas em y = 1,0 (faixa 0,88–1,12) e 3 vigotas em y = 2,3 (0,36: faixa 2,12–2,48). Entre eles,
    # 1,00 livre: blocos a partir do de baixo, 1,27 e 1,69 (2 · 0,42 = 0,84); sobra 1,00 − 0,84 = 0,16 < 0,30, bloco
    # cortado de 0,16 encostado no grupo de cima (centro 2,12 − 0,08 = 2,04), para o grupo ficar no eixo. Largura
    # média que fica do bloco de 0,30 embaixo e 0,25 em cima cortado na vertical (D-99): 0,16 − 0,15 + 0,275/2 =
    # 0,1475. Abaixo do primeiro grupo: 0,73 e 0,31 (vigota da borda de 0 a 0,12 cabe); acima do segundo: 2,63 (livre
    # 2,48 a 2,88, um bloco). 6 fileiras · 4 = 24.
    vazios = en.distribuir([(0, 0), (4, 0), (4, 3), (0, 3)], _eps().forma, 0.0, en.CriteriosDistribuicao(),
                           justapostas=[_grupo(2.3, 3), _grupo(1.0, 2)])
    assert _fileiras(vazios) == [0.31, 0.73, 1.27, 1.69, 2.04, 2.63]
    cortados = [v for v in vazios if v.medida_y]
    assert len(vazios) == 24 and len(cortados) == 4
    assert all(v.medida_y == pytest.approx(0.1475) and v.centro[1] == pytest.approx(2.04) for v in cortados)
    # corte menor que o recorte mínimo (0,10) fica maciço: grupo de cima em 2,2 (faixa 2,02–2,38), sobra 0,06
    vazios = en.distribuir([(0, 0), (4, 0), (4, 3), (0, 3)], _eps().forma, 0.0, en.CriteriosDistribuicao(),
                           justapostas=[_grupo(2.2, 3), _grupo(1.0, 2)])
    assert 1.96 not in _fileiras(vazios) and not any(v.medida_y for v in vazios)


def test_comando_vigotas_justapostas_redistribui_move_e_apaga():
    # Laje 5 × 4 (RET), blocos de 1,00 centralizados: 5 por fileira; em y (bloco encostado nas bordas, 22/11/2026):
    # n = floor(4,12/0,42) = 9 inteiros, sobra 4 − (2,7 + 0,96) = 0,34: vigota e bloco cortado de 0,22 → 10 fileiras.
    projeto, ed, laje = _projeto()
    hist = cm.Historico(projeto)
    hist.executar(en.distribuir_nas_lajes(ed, [laje.id], _eps(), 0.04, 0.0, en.CriteriosDistribuicao()))
    assert len(_fileiras(laje.nervura.vazios)) == 10
    with pytest.raises(cm.ComandoRecusado):                       # linha perpendicular às vigotas
        en.definir_justapostas(ed, laje.id, (2.0, 0.5), (2.0, 3.5), 2)
    with pytest.raises(cm.ComandoRecusado):
        en.definir_justapostas(ed, laje.id, (0.5, 2.0), (4.5, 2.0), 5)
    hist.executar(en.definir_justapostas(ed, laje.id, (0.5, 2.0), (4.5, 2.0), 2))
    # faixa 1,88–2,12: abaixo, livre 0 a 1,88: n = floor(2,0/0,42) = 4, a partir do grupo 1,73; 1,31; 0,89; 0,47;
    # sobra 1,88 − (4 · 0,30 + 3 · 0,12) = 0,32: vigota e corte de 0,20 junto da borda (0 a 0,20, centro 0,10). Acima,
    # o mesmo: 2,27; 2,69; 3,11; 3,53 e o corte em 3,90. 10 fileiras · 5 = 50
    assert _fileiras(laje.nervura.vazios) == [0.1, 0.47, 0.89, 1.31, 1.73, 2.27, 2.69, 3.11, 3.53, 3.9]
    assert len(laje.nervura.vazios) == 50
    gid = en.id_da_justaposta(laje.id, 0)
    assert en.objeto_da_laje(gid) == (laje.id, 0) and en.separar([gid, "x"]) == ([gid], ["x"])
    # mover o grupo 0,5 para cima pelo Mover comum: faixa 2,38–2,62. Abaixo, livre 0 a 2,38: n = floor(2,50/0,42) = 5
    # a partir do grupo (2,23 … 0,55); sobra 2,38 − (1,5 + 0,48) = 0,40, vigota de 0,12 e bloco cortado de 0,28 junto
    # da borda (0 a 0,28, centro 0,14). Acima, livre 2,62 a 4,0 = 1,38: 3 inteiros (2,77; 3,19; 3,61), sobra 0,24:
    # vigota e corte de 0,12 (3,88 a 4,0, centro 3,94).
    hist.executar(cm.mover(ed, [gid], 0.0, 0.5))
    assert laje.nervura.justapostas[0].inicio == (0.5, 2.5)
    assert _fileiras(laje.nervura.vazios) == [0.14, 0.55, 0.97, 1.39, 1.81, 2.23, 2.77, 3.19, 3.61, 3.94]
    # o Delete tira o grupo e os blocos voltam à malha centralizada
    hist.executar(cm.apagar(ed, [gid]))
    assert laje.nervura.justapostas == [] and len(_fileiras(laje.nervura.vazios)) == 10
    hist.desfazer()
    hist.desfazer()
    assert laje.nervura.justapostas[0].inicio == (0.5, 2.0) and len(laje.nervura.vazios) == 50
    # a planta mostra o grupo como objeto da laje (faixa de 0,24 ao longo da laje, uma divisa entre as vigotas)
    g = en.justapostas_da_laje(laje)[0]
    assert g.ident == gid and len(g.interno) == 2
    ys = sorted({round(y, 4) for _, y in g.contorno})
    assert ys == [1.88, 2.12]


def test_vigotas_justapostas_no_arquivo():
    from estructo.modelo.elementos import NervuraLaje, nervura_do_dicionario
    from dataclasses import asdict
    n = NervuraLaje(_eps().forma, 0.04, 0.0, justapostas=[_grupo(1.0, 3)], distribuicao={"folga": 0.0})
    lido = nervura_do_dicionario(asdict(n))
    assert lido.justapostas == n.justapostas and lido.distribuicao == {"folga": 0.0}


# --- P.14f: nervuras transversais junto das aberturas (pedido de 13/11/2026 13h06 Cuiabá) ---------------------------
def test_nervuras_transversais_nas_faces_da_abertura():
    # Laje 4 × 3, blocos de 1,00 (x: 0,5; 1,5; 2,5; 3,5), fileiras 0,15; 0,57; 0,99; 1,41; 1,83; 2,25; 2,67 (± 0,15,
    # bloco encostado nas bordas, 22/11/2026), só inteiros: 28. Abertura 1,6–2,4 × 1,2–1,8. Sem nervura: saem os
    # blocos de x 1,5 e 2,5 nas fileiras que cruzam 1,2–1,8 (1,41: 1,26–1,56; 1,83: 1,68–1,98) → 24 (a de 0,99,
    # 0,84–1,14, não chega). Com nervuras de 0,10 nas faces (x 1,5–1,6 e 2,4–2,5), indo das fileiras cortadas (1,41 e
    # 1,83) a uma fileira além de cada lado (0,99 e 2,25), até a face do bloco: y 0,84 a 2,40. Saem também 0,99 e
    # 2,25 nesses dois blocos → 20.
    laje = [(0, 0), (4, 0), (4, 3), (0, 3)]
    furo = [(1.6, 1.2), (2.4, 1.2), (2.4, 1.8), (1.6, 1.8)]
    # (faixa maciça em volta da abertura zerada aqui: este teste é o das nervuras; a faixa tem teste próprio)
    sem = en.distribuir(laje, _eps().forma, 0.0, en.CriteriosDistribuicao(nervura_abertura=False, faixa_abertura=0.0),
                        furos=[furo])
    com = en.distribuir(laje, _eps().forma, 0.0, en.CriteriosDistribuicao(faixa_abertura=0.0), furos=[furo])
    assert len(sem) == 24 and len(com) == 20
    tirados = set(_centros(sem)) - set(_centros(com))
    assert tirados == {(1.5, 0.99), (2.5, 0.99), (1.5, 2.25), (2.5, 2.25)}
    fileiras = [(0.15 + 0.42 * k, 0.30) for k in range(7)]
    retangulos = en.nervuras_das_aberturas([furo], (0, 0, 4, 3), _eps().forma, en.CriteriosDistribuicao(), fileiras)
    assert [(min(x for x, _ in r), max(x for x, _ in r)) for r in retangulos] == [(1.5, 1.6), (2.4, 2.5)]
    assert all(min(y for _, y in r) == pytest.approx(0.84) and max(y for _, y in r) == pytest.approx(2.40)
               for r in retangulos)
    # EPS (recorte livre): o bloco partido pela nervura vira duas peças. Fileiras 0,99 e 2,25: [1; 2] − [1,5; 1,6] =
    # 0,5 e 0,4; [2; 3] − [2,4; 2,5] = 0,4 e 0,5 → 8 peças. Fileiras 1,41 e 1,83: [1; 1,5] e [2,5; 3] → 4 peças;
    # na de 1,83 (1,68–1,98) sobra ainda, entre as nervuras e acima da abertura, 1,80–1,98 nos trechos [1,6; 2] e
    # [2; 2,4]: 2 peças de 0,4 × 0,18 (largura média que fica 0,18 − 0,15 + 0,275/2 = 0,1675, centro 1,89); na de 1,41
    # a abertura cobre a altura toda. Inteiros que ficam: 20 (fileiras 0,15, 0,57 e 2,67 inteiras e x 0,5 e 3,5 nas
    # outras quatro). Total 8 + 4 + 2 + 20 = 34.
    eps = en.distribuir(laje, _eps().forma, 0.0, en.CriteriosDistribuicao(fracionamento="recorte livre",
                                                                          faixa_abertura=0.0,
                                                                          fracao_minima_abertura=0.0), furos=[furo])
    assert len(eps) == 34
    assert sorted(round(v.centro[0], 4) for v in eps if round(v.centro[1], 4) == 1.89) == [1.8, 2.2]
    assert all(v.medida_y == pytest.approx(0.1675) for v in eps if round(v.centro[1], 4) == 1.89)
    linha = sorted(round(v.medida_x, 4) for v in eps if round(v.centro[1], 4) == 0.99 and v.medida_x)
    assert linha == [0.4, 0.4, 0.5, 0.5]



def test_enchimento_na_faixa_da_abertura_e_erro_de_consistencia():
    # Pedido de 13/11/2026 14h27: EPS ao lado da abertura acusa erro. Laje 5 × 4 distribuída (sem abertura), depois
    # um furo [2,0; 3,0] × [1,6; 2,4]: com a faixa de 0,10, a zona [1,9; 3,1] × [1,5; 2,5] pega blocos; o erro aponta
    # cada um e some quando o usuário redistribui (a distribuição já respeita a faixa).
    from estructo.auditoria import consistencia
    projeto, ed, laje = _projeto()
    hist = cm.Historico(projeto)
    hist.executar(en.distribuir_nas_lajes(ed, [laje.id], _eps(), 0.04, 0.0, en.CriteriosDistribuicao()))
    pav_id = en._laje(ed, laje.id)[0]
    assert en.enchimentos_na_faixa_das_aberturas(ed, pav_id) == []
    laje.furos = [[(2.0, 1.6), (3.0, 1.6), (3.0, 2.4), (2.0, 2.4)]]
    invasores = en.enchimentos_na_faixa_das_aberturas(ed, pav_id)
    assert invasores and all(c[0] == laje.id for c in invasores)
    impedimentos, _obs = consistencia(projeto)
    assert {p.chave for p in impedimentos if "faixa maciça" in p.mensagem} == {c[2] for c in invasores}
    hist.executar(en.distribuir_nas_lajes(ed, [laje.id], _eps(), 0.04, 0.0, en.CriteriosDistribuicao()))
    assert en.enchimentos_na_faixa_das_aberturas(ed, pav_id) == []



def test_bloco_curto_junto_da_abertura_sai():
    # Pedido de 13/11/2026 14h35: bloco cortado junto da abertura com menos da metade do comprimento sai. Laje 4 × 3,
    # EPS recorte livre, sem faixa nem nervura (isolando a regra), abertura 1,3–2,7 × 1,2–1,8. Fileira 1,53
    # (1,38–1,68) toda dentro da abertura em y: as células [1; 2] e [2; 3] ficam com [1; 1,3] e [2,7; 3], 0,30 < 0,50
    # do bloco de 1,00: saem. Fileira 1,41 (1,26–1,56) desde 22/11/2026 (bloco encostado nas bordas): centros 1,15 e
    # 2,85. Com a fração 0 elas ficam.
    laje = [(0, 0), (4, 0), (4, 3), (0, 3)]
    furo = [(1.3, 1.2), (2.7, 1.2), (2.7, 1.8), (1.3, 1.8)]
    base = dict(fracionamento="recorte livre", faixa_abertura=0.0, nervura_abertura=False)
    com = _centros(en.distribuir(laje, _eps().forma, 0.0, en.CriteriosDistribuicao(**base), furos=[furo]))
    sem = _centros(en.distribuir(laje, _eps().forma, 0.0,
                                 en.CriteriosDistribuicao(**base, fracao_minima_abertura=0.0), furos=[furo]))
    assert set(sem) - set(com) == {(1.15, 1.41), (2.85, 1.41)}


def test_abertura_criada_ou_apagada_redistribui_os_enchimentos():
    # Pedido de 13/11/2026 14h36: apagar a abertura devolve os EPS ao espaço; criar (ou mover) uma abertura tira os
    # que caem nela e na faixa. Um Ctrl+Z desfaz a abertura e a redistribuição juntas.
    from estructo.modelo.elementos import Abertura
    projeto, ed, laje = _projeto()
    hist = cm.Historico(projeto)
    hist.executar(en.distribuir_nas_lajes(ed, [laje.id], _eps(), 0.04, 0.0, en.CriteriosDistribuicao()))
    pav_id = en._laje(ed, laje.id)[0]
    original = _centros(laje.nervura.vazios)
    abertura = Abertura("A1", laje_id=laje.id, contorno=[(2.0, 1.5), (3.0, 1.5), (3.0, 2.5), (2.0, 2.5)])
    hist.executar(cm.criar(ed, abertura, pav_id))
    assert len(laje.nervura.vazios) < len(original)
    assert en.enchimentos_na_faixa_das_aberturas(ed, pav_id) == []
    hist.executar(cm.mover(ed, [abertura.id], 1.0, 0.0))
    assert en.enchimentos_na_faixa_das_aberturas(ed, pav_id) == []
    hist.executar(cm.apagar(ed, [abertura.id]))
    assert _centros(laje.nervura.vazios) == original
    hist.desfazer()
    assert len(laje.nervura.vazios) < len(original)
    hist.desfazer()
    hist.desfazer()
    assert _centros(laje.nervura.vazios) == original


def test_furo_em_laje_nao_interfere_nos_enchimentos():
    # Pedido de 13/11/2026 14h37: dois tipos de abertura; o "Furo em laje" não mexe na distribuição; trocar o tipo
    # para "Shaft" pelo Alterar comum redistribui.
    from estructo.modelo.elementos import Abertura, TIPOS_ABERTURA
    assert TIPOS_ABERTURA == ("Shaft", "Furo em laje")
    projeto, ed, laje = _projeto()
    hist = cm.Historico(projeto)
    hist.executar(en.distribuir_nas_lajes(ed, [laje.id], _eps(), 0.04, 0.0, en.CriteriosDistribuicao()))
    pav_id = en._laje(ed, laje.id)[0]
    original = _centros(laje.nervura.vazios)
    furo = Abertura("A1", laje_id=laje.id, contorno=[(2.0, 1.5), (2.2, 1.5), (2.2, 1.7), (2.0, 1.7)],
                    tipo="Furo em laje")
    hist.executar(cm.criar(ed, furo, pav_id))
    assert _centros(laje.nervura.vazios) == original
    assert en.enchimentos_na_faixa_das_aberturas(ed, pav_id) == []
    hist.executar(cm.alterar(ed, furo.id, tipo="Shaft"))
    assert len(laje.nervura.vazios) < len(original)


def test_trocar_para_macica_tira_os_blocos():
    # Pedido de 13/11/2026 14h45: trocar o tipo da laje para maciça tira a fôrma, os blocos e as vigotas justapostas;
    # o Ctrl+Z devolve tudo.
    projeto, ed, laje = _projeto()
    hist = cm.Historico(projeto)
    hist.executar(en.distribuir_nas_lajes(ed, [laje.id], _eps(), 0.04, 0.0, en.CriteriosDistribuicao()))
    hist.executar(en.definir_justapostas(ed, laje.id, (0.5, 2.0), (4.5, 2.0), 2))
    n = len(laje.nervura.vazios)
    hist.executar(cm.alterar(ed, laje.id, tipo="Maciça"))
    assert laje.tipo == "Maciça" and laje.nervura is None
    hist.desfazer()
    assert laje.tipo == "Treliçada" and len(laje.nervura.vazios) == n and len(laje.nervura.justapostas) == 1


def test_nervurada_cubeta_curta_junto_do_shaft_sai():
    # Pedido de 13/11/2026 14h45 (as regras do shaft também na nervurada). Cubeta T80 (vazio 0,70 embaixo e 0,60 em
    # cima, pegada 0,70, média 0,65), laje 5 × 4 centralizada (x 0,5 … 4,5; y 0,8 … 3,2), recorte livre, sem faixa.
    # Shaft 1,0–1,6 × 1,0–3,0: a coluna x = 1,3 (0,95–1,65) perde [1,0; 1,6] e fica com 0,95–1,0 (0,05 < 0,10 do
    # recorte mínimo: maciço) e 1,6–1,65 (idem). Coluna x = 0,5 (0,15–0,85): não encosta (zona até 0,99). Coluna 2,1
    # (1,75–2,45): não encosta (zona a partir de 1,61). Shaft 1,0–1,5: sobra 1,5–1,65 = 0,15 de pegada, largura média
    # que fica 0,15 − 0,35 + 0,325 = 0,125 < 0,5 · 0,65: sai com a fração 0,5 e fica com a fração 0.
    base = dict(fracionamento="recorte livre", faixa_abertura=0.0)
    shaft = [(1.0, 1.0), (1.5, 1.0), (1.5, 3.0), (1.0, 3.0)]
    com = _centros(en.distribuir(RET, CUBETA, 0.0, en.CriteriosDistribuicao(**base), furos=[shaft]))
    sem = _centros(en.distribuir(RET, CUBETA, 0.0, en.CriteriosDistribuicao(**base, fracao_minima_abertura=0.0),
                                 furos=[shaft]))
    # (nas fileiras y = 1,2 e 2,8 a sobra não é retângulo: maciço; só a da fileira 2,0 aparece)
    assert set(sem) - set(com) == {(1.575, 2.0)}
