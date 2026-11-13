"""P.13: distribuição de enchimentos (cubetas e blocos de treliçada) nas lajes.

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
    com_furo = en.distribuir(laje_l, CUBETA, 0.0, en.CriteriosDistribuicao(), furos=[furo])
    assert (1.3, 0.4) not in _centros(com_furo) and len(com_furo) == len(vazios) - 1


def test_trelicada_blocos_ao_longo_das_vigotas():
    # bloco 0,30 embaixo, 0,25 em cima, 1,00 de comprimento, altura 0,08; vigota de base 0,12 → intereixo 0,42.
    # Laje 4 × 3, sem afastamento: em x, n = floor((4 − 1)/1) + 1 = 4 (malha 4,0, sobra 0) → 0,5; 1,5; 2,5; 3,5.
    # Em y: n = floor((3 − 0,3)/0,42) + 1 = 7, malha 6·0,42 + 0,3 = 2,82, sobra 0,18 → primeiro 0,09 + 0,15 = 0,24.
    from estructo.tqs.catalogo_lajes import Enchimento
    item = en.item_de_enchimento_tqs(Enchimento("teste", "EPS 8", 0.08, 0.30, 0.25, 1.00, 0.0, 0.15), 0.12)
    assert item.tipo_laje == "Treliçada" and math.isclose(item.forma.intereixo_x, 0.42)
    vazios = en.distribuir([(0, 0), (4, 0), (4, 3), (0, 3)], item.forma, 0.0, en.CriteriosDistribuicao())
    assert len(vazios) == 28
    assert min(_centros(vazios)) == (0.5, 0.24)
    assert max(_centros(vazios)) == (3.5, round(0.24 + 6 * 0.42, 4))


def test_trelicada_folga_entre_blocos():
    # com folga 0,05 o passo em x vira 1,05: n = floor(3/1,05) + 1 = 3 por fileira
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
    # recortado de 0,30 (centro 4,15); em y, 7 fileiras (até 2,82) e a sobra de 0,06 < 0,10 (recorte mínimo) fica
    # maciça. Total 7 · 5 = 35, 7 recortados.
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


# --- P.13d: nervuras transversais das lajes unidirecionais (Eng. Rodrigo, 13/11/2026 12h56 e 12h58: a primeira no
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
    # Em y, 7 fileiras (intereixo 0,42). Só inteiros: 4 · 7 = 28.
    crit = en.CriteriosDistribuicao(blocos_transversal=2, largura_transversal=0.10)
    laje = [(0, 0), (6.1, 0), (6.1, 3.0), (0, 3.0)]
    vazios = en.distribuir(laje, _eps().forma, 0.0, crit)
    assert len(vazios) == 28
    assert sorted({round(v.centro[0], 4) for v in vazios}) == [1.5, 2.5, 3.6, 4.6]
    # EPS com recorte livre: as pontas de 0,90 (≥ 0,10) ganham um bloco cortado cada (centros 0,45 e 5,65); a sobra
    # de 0,09 em cada lado em y fica maciça (< 0,10). Total 6 · 7 = 42.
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
