"""Painel «Armadura longitudinal» do editor de blocos como o TQS V26 (Eng. Rodrigo, 28/11/2026; D-720).

Oráculo 1: o B3 do Mod-Padrão no editor de blocos do TQS V26 (capturas 01 e 05 de 28/11, 09h39–09h40, lidas da tela):
- Corte A-A inferior: As,calc 4,64 cm²; 4 ø12,5 C/15 com As,efet 4,91; a bitola trocada para 10 pelo seletor dá na
  hora 6 ø10 C/10 com As,efet 4,71;
- Corte A-A superior: As,calc 0,90 cm²; 3 ø6,3 C/20 com As,efet 0,94.
Larguras do B3 (60 cm de largura, estribo transversal N4 com 52 cm): inferior 52 − 2·0,63 = 50,74 cm (a largura livre
dentro do estribo); superior 60 − 2·3 = 54 cm.

Oráculo 2: o BE25 da prancha 007 (o mesmo de `test_blocos_duas_estacas`) com a bitola imposta, à mão (D-429):
- tirante ø10: perna = 70 − 5 − 3 − 2,5 − 1,0 = 58,5 → 59 (meio para cima);
- superior ø8: reto = ⌈170 − 6 − 2·0,63 − 0,8⌉ = ⌈161,94⌉ = 162; perna = 8·0,8 + 5·0,8/2 + 0,8 = 9,2 → 9.
"""
import pytest

from estructo.fundacoes.blocos import armacao as ar
from estructo.fundacoes.blocos import painel_longitudinal as pl
from estructo.fundacoes.blocos.contrato import Bloco, Estaca, PilarNoBloco, retangulo


def _b3_inferior():
    return pl.CampoLongitudinal(pl.INFERIOR, 4, 12.5, 15, 0.0, 4.64, 52 - 2 * 0.63)


def _b3_superior():
    return pl.CampoLongitudinal(pl.SUPERIOR, 3, 6.3, 20, 0.0, 0.90, 54.0, 20)


def test_b3_do_tqs_trocar_bitola_recalcula_quantidade_e_espacamento():
    c = _b3_inferior()
    assert round(c.as_efet, 2) == 4.91
    assert pl.espacamento(c.largura_cm, 4) == 15
    novo = pl.trocar_bitola(c, 10.0)
    assert (novo.quantidade, novo.bitola, novo.espacamento_cm) == (6, 10.0, 10)
    assert round(novo.as_efet, 2) == 4.71 and novo.atende
    volta = pl.trocar_bitola(novo, 12.5)
    assert (volta.quantidade, volta.espacamento_cm, round(volta.as_efet, 2)) == (4, 15, 4.91)


def test_b3_do_tqs_superior_em_malha_c20():
    c = pl.trocar_bitola(_b3_superior(), 6.3)
    assert (c.quantidade, c.espacamento_cm, round(c.as_efet, 2)) == (3, 20, 0.94)


def test_quantidade_e_espacamento_se_refazem_um_pelo_outro():
    c = pl.trocar_quantidade(_b3_inferior(), 3)
    assert (c.quantidade, c.espacamento_cm) == (3, 25)        # 50,74/2 = 25,4 → 25
    assert not c.atende                                       # 3 ø12,5 = 3,68 < 4,64: o painel avisa
    s = pl.trocar_espacamento(_b3_superior(), 10)
    assert (s.quantidade, s.espacamento_cm) == (6, 10)        # ⌊54/10⌋ + 1
    assert pl.trocar_espacamento(_b3_superior(), 30).espacamento_cm == 20      # malha: no máximo C/20
    assert pl.trocar_quantidade(_b3_inferior(), 1).quantidade == 2             # uma em cada canto do estribo
    # à mão: 59,74/6 = 9,96 → 10 cm (ao cm antes do múltiplo de 5; sem isso daria 5)
    assert pl.espacamento(59.74, 7) == 10


def test_seletor_de_bitola_anda_na_lista():
    bit = ar.Parametros().bitolas
    assert pl.bitola_vizinha(bit, 12.5, -1) == 10.0
    assert pl.bitola_vizinha(bit, 12.5, +1) == 16.0
    assert pl.bitola_vizinha(bit, 6.3, -1) == 6.3


def _be25():
    est = (Estaca("E1", -0.50, 0.0, 0.30), Estaca("E2", 0.50, 0.0, 0.30))
    cont = ((-0.85, -0.35), (0.85, -0.35), (0.85, 0.35), (-0.85, 0.35))
    return Bloco("BE25", cont, 0.70, est, (PilarNoBloco("P1", 0.0, 0.0, retangulo(0.40, 0.19)),),
                 embutimento=0.05, cobrimento=0.03)


NEC = ar.Necessidades(as_face=1.5, faixas=(ar.Faixa("x", 0.0, 8.0),))


def test_campos_do_be25_e_impor_regera_pernas_e_retos():
    par = ar.Parametros(bitola_min_inferior=16)
    arm = ar.armar_duas_estacas(_be25(), NEC, par)
    inf, sup = pl.campos_duas_estacas(_be25(), arm, NEC)
    assert (inf.quantidade, inf.bitola, inf.as_calc) == (4, 16.0, 8.0)
    assert inf.largura_cm == pytest.approx(61 - 2 * 0.63)
    assert (sup.quantidade, sup.bitola, sup.espacamento_cm, sup.s_max) == (4, 6.3, 20, 20)
    assert sup.as_calc == pytest.approx(1.5 * 64 / 100)
    impostas = {"inferior": pl.trocar_bitola(inf, 10.0).para_impor(), "superior": {"bitola": 8.0, "quantidade": 4,
                                                                                  "espacamento": 20}}
    novo = ar.impor_longitudinal_duas(_be25(), arm, impostas, par)
    got = {p.familia: (p.marca, p.quantidade, p.bitola, tuple(p.trechos)) for p in novo.pecas}
    assert got["faixa x"] == (2, 11, 10.0, (59, 163, 59))      # ⌈8/0,785⌉ = 11 barras
    assert got["superior x"] == (3, 4, 8.0, (9, 162, 9))
    assert got["anel pele"][0] == 1 and got["estribo transversal"][0] == 4
    assert ar.impor_longitudinal_duas(_be25(), arm, {}, par) is arm


def test_editor_do_bloco_aba_armadura_longitudinal(qtbot):
    """No editor do B1 do edifício-exemplo (2 estacas): a aba «Armadura longitudinal» abre com os dois cortes; o ▼ da
    bitola inferior troca a bitola, refaz a quantidade pela área e o pedido vai ao bloco; o detalhe refeito tem o
    tirante na bitola nova e o painel mostra os campos impostos."""
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from tools.exemplo_3d import projeto_exemplo
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    projeto = projeto_exemplo()
    janela.definir_projeto(projeto)
    janela.confirmar_detalhar = lambda t: True
    ed = projeto.edificios[0]
    janela.detalhar_elementos(("blocos",))
    doc = next(d for d in ed.documentos if d.tipo == "armadura_fundacao" and d.nome == "B1")
    campos = [pl.de_dict(c) for c in doc.aplicacao["longitudinal"]]
    assert [c.chave for c in campos] == [pl.INFERIOR, pl.SUPERIOR]
    ed_j = JanelaDocumentoProjeto(doc, janela, projeto=projeto, edificio=ed)
    qtbot.addWidget(ed_j)
    assert ed_j.ribbon.tabText(ed_j.ribbon.currentIndex()) == "Armadura longitudinal"
    inf = ed_j.painel_bloco.grupos[pl.INFERIOR]
    antes = inf.campo
    esperado = pl.trocar_bitola(antes, pl.bitola_vizinha(ar.Parametros().bitolas, antes.bitola, +1))
    inf.subir.click()
    bloco_id, impostas = ed_j.bloco_armadura_pedido
    assert impostas[pl.INFERIOR] == esperado.para_impor()
    assert janela.aplicar_armadura_bloco(ed, bloco_id, impostas)
    bloco = next(b for p in ed.pavimentos for b in p.blocos if b.id == bloco_id)
    assert bloco.armadura_editor[pl.INFERIOR]["bitola"] == esperado.bitola
    novo = next(d for d in ed.documentos if d.tipo == "armadura_fundacao" and d.nome == "B1")
    tirante = next(p for p in novo.aplicacao["pecas"] if p["familia"] == "faixa x")
    assert (tirante["bitola"], tirante["quantidade"]) == (esperado.bitola, esperado.quantidade)
    assert pl.de_dict(novo.aplicacao["longitudinal"][0]).bitola == esperado.bitola
