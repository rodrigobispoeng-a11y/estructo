"""«Adicionar faixa de estribos» no editor de armaduras da viga (pedido do Eng. Rodrigo, 23/11/2026).

Caso: a viga biapoiada da fatia 1 (V1 20 × 50, 5 m): uma faixa de 30 estribos ø5 c/16,5 de 0,10 a 4,90 m
(⌈480 / 16,5⌉ = ⌈29,09⌉ = 30). Quantidade de cada pedaço = ⌈trecho / s⌉, como no resto da armação. À mão:
- faixa entre 1,0 e 2,0: [0,1; 1,0] ⌈90/16,5⌉ = ⌈5,45⌉ = 6; [1,0; 2,0] ⌈100/16,5⌉ = ⌈6,06⌉ = 7;
  [2,0; 4,9] ⌈290/16,5⌉ = ⌈17,58⌉ = 18;
- um ponto em 2,5 e Enter: [0,1; 2,5] ⌈240/16,5⌉ = ⌈14,55⌉ = 15 e [2,5; 4,9] também 15;
- editar a faixa do meio para ø8 c/10 (nominal do CA-60, NBR 7480): ⌈100/10⌉ = 10 estribos.
"""
from __future__ import annotations

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import juncao

from test_juntar_ferros import _processado

# D-379: oráculos e armaduras com os esforços das vigas pela grelha (critério «Grelha do pavimento»)
pytestmark = pytest.mark.usefixtures("vigas_pela_grelha")


def _faixas(arm):
    return [(round(e.s0, 4), round(e.s1, 4), e.qtd, e.phi, e.s) for e in arm.estribos if not e.suspensao]


def test_faixa_entre_dois_pontos_segmenta_a_existente():
    vp = _processado()
    arm, avisos = juncao.aplicar(vp.armacao, vp.dimensionamento, [{"modo": "faixa_estribo", "s0": 1.0, "s1": 2.0}])
    assert avisos == []
    assert _faixas(arm) == [(0.1, 1.0, 6, 5.0, 16.5), (1.0, 2.0, 7, 5.0, 16.5), (2.0, 4.9, 18, 5.0, 16.5)]


def test_um_ponto_e_enter_divide_a_faixa():
    vp = _processado()
    arm, _ = juncao.aplicar(vp.armacao, vp.dimensionamento, [{"modo": "dividir_estribo", "s": 2.5}])
    assert _faixas(arm) == [(0.1, 2.5, 15, 5.0, 16.5), (2.5, 4.9, 15, 5.0, 16.5)]


def test_editar_a_faixa_nova_e_gravar_na_viga_pelo_processamento():
    edicoes = [{"modo": "faixa_estribo", "s0": 1.0, "s1": 2.0},
               {"modo": "editar_estribo", "s": 1.5, "phi": 8.0, "espacamento": 10.0}]
    vp = _processado(edicoes)
    assert _faixas(vp.armacao) == [(0.1, 1.0, 6, 5.0, 16.5), (1.0, 2.0, 10, 8.0, 10.0), (2.0, 4.9, 18, 5.0, 16.5)]
    meio = vp.armacao.estribos[1]
    assert meio.gancho == pytest.approx(am.gancho_estribo(8.0))
    assert len({vp.armacao.marca(e) for e in vp.armacao.estribos}) == 2       # ø8 tem posição própria


def test_ponto_fora_das_faixas_vira_aviso():
    vp = _processado()
    arm, avisos = juncao.aplicar(vp.armacao, vp.dimensionamento,
                                 [{"modo": "editar_estribo", "s": 9.0, "phi": 6.3, "espacamento": 10.0}])
    assert _faixas(arm) == _faixas(vp.armacao) and len(avisos) == 1 and "faixa de estribos" in avisos[0]


@pytest.fixture
def janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def _editor(janela, qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto

    from test_fatia_viga_grelha import caso
    proj, ed, ter, v = caso(q=20.0)
    janela.definir_projeto(proj)
    janela.detalhar_elementos(("vigas",))
    doc = next(d for d in ed.documentos if d.tipo == "armadura_viga")
    ed_j = JanelaDocumentoProjeto(doc, janela, projeto=proj, edificio=ed)
    qtbot.addWidget(ed_j)
    return ed, v, doc, ed_j


def test_ferramenta_dois_pontos_e_um_ponto_com_enter(janela, qtbot):
    ed, v, doc, ed_j = _editor(janela, qtbot)
    assert {"Faixa de estribos", "Editar faixa de estribos"} <= set(ed_j.botoes)
    topo = doc.aplicacao["elevacao_topo"]
    ed_j.usar("Faixa de estribos")
    ed_j.vista.clicar_ponto((2.0, topo - 0.25))
    ed_j.vista.clicar_ponto((1.0, topo - 0.25))            # a ordem dos cliques não importa
    assert ed_j.juntar_pedido == {"modo": "faixa_estribo", "s0": 1.0, "s1": 2.0}
    ed_j.juntar_pedido = None
    ed_j.usar("Faixa de estribos")
    ed_j.vista.clicar_ponto((2.5, topo - 0.25))
    ed_j.vista.concluir_ferramenta()                        # Enter: divide no ponto
    assert ed_j.juntar_pedido == {"modo": "dividir_estribo", "s": 2.5}
    janela.confirmar_detalhar = lambda texto: True
    assert janela.aplicar_edicao_armadura(ed, doc, ed_j.juntar_pedido)
    assert v.edicoes_armadura == [{"modo": "dividir_estribo", "s": 2.5}]
    faixas = [(f["s0"], f["s1"]) for f in doc.aplicacao["estribos"]]
    assert faixas == [pytest.approx((0.1, 2.5)), pytest.approx((2.5, 4.9))]


def test_editar_faixa_pela_janela(janela, qtbot):
    ed, v, doc, ed_j = _editor(janela, qtbot)
    topo = doc.aplicacao["elevacao_topo"]
    vistas = []
    ed_j.perguntar_faixa = lambda f: vistas.append((f["phi"], f["s"])) or (8.0, 10.0)
    ed_j.usar("Editar faixa de estribos")
    ed_j.vista.clicar_ponto((9.0, topo - 0.25))            # fora das faixas: recusa
    assert ed_j.juntar_pedido is None
    ed_j.vista.clicar_ponto((1.5, topo - 0.25))
    assert vistas == [(5.0, 16.5)]
    assert ed_j.juntar_pedido == {"modo": "editar_estribo", "s": 1.5, "phi": 8.0, "espacamento": 10.0}


def test_faixa_com_a_mesma_forma_so_ganha_a_chamada_embaixo(janela, qtbot):
    """Pedido do Eng. Rodrigo (22/11/2026): o estribo da faixa nova tem as mesmas medidas (14 × 44), então não ganha
    croqui próprio; a chamada dele («10 N6 ø 8») entra embaixo da do N5 («24 N5 ø 5», 6 + 18)."""
    ed, v, doc, ed_j = _editor(janela, qtbot)
    janela.confirmar_detalhar = lambda texto: True
    assert janela.aplicar_edicao_armadura(ed, doc, {"modo": "faixa_estribo", "s0": 1.0, "s1": 2.0})
    assert janela.aplicar_edicao_armadura(ed, doc, {"modo": "editar_estribo", "s": 1.5, "phi": 8.0,
                                                    "espacamento": 10.0})
    t = [(o.anotacao.texto, o.anotacao.pontos[0]) for o in doc.objetos
         if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    y_n5 = next(p[1] for x, p in t if x == "N5" and any(z == "24" and abs(q[1] - p[1]) < 1e-6 for z, q in t))
    y_n6 = next(p[1] for x, p in t if x == "N6" and any(z == "10" and abs(q[1] - p[1]) < 1e-6 for z, q in t))
    assert y_n6 < y_n5
    formas = [o for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "estribo"
              and getattr(o.ferro, "forma_desenhada", True)]
    assert len(formas) == 1                                  # um croqui só


# --- «Mover fronteira» (VIEMF do TQS V26, pedido do Eng. Rodrigo, 28/11/2026) -------------------------------------
# À mão, sobre a mesma faixa ø5 c/16,5:
# - dividir em 2,5 e mover a fronteira para 2,0: [0,1; 2,0] ⌈190/16,5⌉ = ⌈11,52⌉ = 12 e [2,0; 4,9] ⌈290/16,5⌉ =
#   ⌈17,58⌉ = 18 (bitola e espaçamento ficam);
# - faixa ø8 c/10 de 1,0 a 2,0 e a fronteira da direita para 2,4: [1,0; 2,4] ⌈140/10⌉ = 14 ø8 e [2,4; 4,9]
#   ⌈250/16,5⌉ = ⌈15,15⌉ = 16 ø5;
# - para 4,88 a faixa da direita ficaria com 2 cm (< 5 cm): recusa, vira aviso.

def test_mover_fronteira_refaz_as_quantidades():
    vp = _processado()
    arm, avisos = juncao.aplicar(vp.armacao, vp.dimensionamento, [{"modo": "dividir_estribo", "s": 2.5},
                                                                  {"modo": "mover_fronteira_estribo", "s": 2.5,
                                                                   "para": 2.0}])
    assert avisos == []
    assert _faixas(arm) == [(0.1, 2.0, 12, 5.0, 16.5), (2.0, 4.9, 18, 5.0, 16.5)]
    assert juncao.fronteiras(arm) == [2.0]


def test_mover_fronteira_da_faixa_editada():
    edicoes = [{"modo": "faixa_estribo", "s0": 1.0, "s1": 2.0},
               {"modo": "editar_estribo", "s": 1.5, "phi": 8.0, "espacamento": 10.0},
               {"modo": "mover_fronteira_estribo", "s": 2.0, "para": 2.4}]
    vp = _processado(edicoes)
    assert _faixas(vp.armacao) == [(0.1, 1.0, 6, 5.0, 16.5), (1.0, 2.4, 14, 8.0, 10.0), (2.4, 4.9, 16, 5.0, 16.5)]


def test_mover_fronteira_alem_da_vizinha_vira_aviso():
    vp = _processado()
    base = [{"modo": "dividir_estribo", "s": 2.5}]
    antes, _ = juncao.aplicar(vp.armacao, vp.dimensionamento, base)
    arm, avisos = juncao.aplicar(vp.armacao, vp.dimensionamento,
                                 [*base, {"modo": "mover_fronteira_estribo", "s": 2.5, "para": 4.88}])
    assert _faixas(arm) == _faixas(antes) and len(avisos) == 1 and "vizinha" in avisos[0]
    arm, avisos = juncao.aplicar(vp.armacao, vp.dimensionamento,          # sem fronteira em 1,0 (faixa única)
                                 [{"modo": "mover_fronteira_estribo", "s": 1.0, "para": 1.2}])
    assert len(avisos) == 1 and "fronteira" in avisos[0]


def _reaberto(janela, qtbot, ed, doc):
    """O editor aberto de novo depois da edição (como no fluxo: o pedido fecha o editor e o detalhe se refaz)."""
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    ed_j = JanelaDocumentoProjeto(doc, janela, projeto=janela.projeto, edificio=ed)
    qtbot.addWidget(ed_j)
    return ed_j


def test_ferramenta_mover_fronteira_por_ponto_e_por_distancia(janela, qtbot):
    ed, v, doc, ed_j = _editor(janela, qtbot)
    janela.confirmar_detalhar = lambda texto: True
    assert janela.aplicar_edicao_armadura(ed, doc, {"modo": "dividir_estribo", "s": 2.5})
    ed_j = _reaberto(janela, qtbot, ed, doc)
    assert "Mover fronteira" in ed_j.botoes
    topo = doc.aplicacao["elevacao_topo"]
    ed_j.usar("Mover fronteira")
    ed_j.vista.clicar_ponto((2.2, topo - 0.25))             # na faixa da esquerda, perto da fronteira 2,5
    assert ed_j.vista.ferramenta.fronteira == pytest.approx(2.5)
    ed_j.vista.clicar_ponto((4.89, topo - 0.25))            # a da direita ficaria com 1 cm: recusa, segue no comando
    assert ed_j.juntar_pedido is None and ed_j.vista.ferramenta is not None
    ed_j.vista.clicar_ponto((2.0, topo - 0.25))
    assert ed_j.juntar_pedido == {"modo": "mover_fronteira_estribo", "s": 2.5, "para": 2.0}
    # a distância digitada (cm) depois do clique: −30 leva a fronteira de 2,5 a 2,2
    ed_j.juntar_pedido = None
    ed_j.usar("Mover fronteira")
    ed_j.vista.clicar_ponto((3.0, topo - 0.25))
    ed_j.vista._passo(lambda f: f.valor(ed_j.vista.doc, ed_j.vista.selecionados, -30.0))
    assert ed_j.juntar_pedido == {"modo": "mover_fronteira_estribo", "s": 2.5, "para": 2.2}
    assert janela.aplicar_edicao_armadura(ed, doc, ed_j.juntar_pedido)
    assert [(f["s0"], f["s1"]) for f in doc.aplicacao["estribos"]] == [pytest.approx((0.1, 2.2)),
                                                                       pytest.approx((2.2, 4.9))]


def test_faixa_curta_leva_o_texto_para_cima_da_linha(janela, qtbot):
    """Faixa de 1,0 a 1,1 (10 cm a 1:50 = 0,2 cm de papel): «N6 C/16.5» não cabe e sobe acima da linha da faixa; a
    faixa larga vizinha guarda o «posições ø (comprimento)» embaixo da linha."""
    ed, v, doc, ed_j = _editor(janela, qtbot)
    janela.confirmar_detalhar = lambda texto: True
    assert janela.aplicar_edicao_armadura(ed, doc, {"modo": "faixa_estribo", "s0": 1.0, "s1": 1.1})
    t = [(o.anotacao.texto, o.anotacao.pontos[0]) for o in doc.objetos
         if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    comprimentos = {x: p for x, p in t if x.startswith("(") and x.endswith(")")}
    assert "(10)" in comprimentos and "(480)" not in comprimentos and "(90)" in comprimentos
    assert comprimentos["(10)"][1] > comprimentos["(90)"][1] + 0.3      # o curto sobe acima da linha
