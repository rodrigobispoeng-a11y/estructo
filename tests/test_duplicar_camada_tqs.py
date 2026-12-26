"""«Duplicar» no ritual do TQS V26 (VIFD, levantamento de 28/11/2026, capturas 19 e 20 do editor de vigas): escolhe o
ferro, «Selecione região para ferro» mostra as camadas acima e abaixo e o clique numa delas cria a cópia, com a MESMA
posição, nessa camada, começando no x clicado. Oráculos à mão no próprio teste."""
from __future__ import annotations

import pytest

from estructo.desenho import ferramentas_documento as fd
from estructo.vigas import armacao as am
from estructo.vigas import juncao


def test_copia_comeca_no_x_clicado_e_fica_dentro_da_viga():
    """N2 = 2 ø 10 em cima. Cópia com x0 = s0 + 0,40: mesmo trecho reto deslocado 0,40 (s0 + 0,40 a s1 + 0,40), mas a
    ponta não passa da maior ponta das barras da viga (a borda); com x0 antes da menor ponta, começa nela."""
    from test_juntar_ferros import _processado
    vp = _processado()
    arm = vp.armacao
    n2 = next(b for b in arm.barras if b.face == am.SUPERIOR and b.phi == 10)
    fim = max(b.s1 for b in arm.barras)
    ini = min(b.s0 for b in arm.barras)
    novo = juncao.duplicar(arm, n2, x0=n2.s0 + 0.40)
    copias = [b for b in novo.barras if b.face == am.SUPERIOR and b.phi == 10]
    assert len(copias) == 2 and len({novo.marca(b) for b in copias}) == 1          # mesma posição (N repetido)
    (c,) = [b for b in copias if abs(b.s1 - n2.s1) > 1e-9]                      # a cópia deslocada
    comprimento = n2.s1 - n2.s0
    s1_esperado = min(n2.s1 + 0.40, fim)
    assert c.s1 == pytest.approx(s1_esperado) and c.s0 == pytest.approx(s1_esperado - comprimento)
    antes = juncao.duplicar(arm, n2, x0=ini - 5.0)
    c2 = [b for b in antes.barras if b.face == am.SUPERIOR and b.phi == 10 and b.s0 == pytest.approx(ini)]
    assert len(c2) == 1 and c2[0].s1 == pytest.approx(ini + comprimento)
    e = juncao.especificacao_duplicar(am.SUPERIOR, (n2.s0, n2.s1, 10.0), x0=n2.s0 + 0.40)
    assert e["x0"] == pytest.approx(n2.s0 + 0.40, abs=1e-4)          # gravada a 0,1 mm, como o trecho
    assert "x0" not in juncao.especificacao_duplicar(am.SUPERIOR, (n2.s0, n2.s1, 10.0))   # o duplicar de antes


def test_ferramenta_mostra_a_camada_e_entrega_o_ponto():
    """Ferro reto de x = 0 a 2 em y = 0, filas a 0,45 (9 mm de papel em 1:50). Cursor em (1,0; −0,30): a prévia é o
    ferro na camada de baixo (y = −0,45) começando em x = 1,0 até 3,0; cursor em (0,5; 0,10): camada de cima
    (y = +0,45), nunca a do próprio ferro. O clique entrega o ponto a quem grava na viga."""
    pontos = []
    t = fd.FERRAMENTAS["Duplicar na camada"](ao_concluir=lambda p: pontos.append(p) or True,
                                             trecho=(0.0, 2.0, 0.0), passo=0.45)
    assert t.pedido == "Selecione região para ferro"
    linha, *faixas = t.previa((1.0, -0.30))
    assert [v for q in linha.pontos for v in q] == pytest.approx([1.0, -0.45, 3.0, -0.45])
    # as camadas (faixas tracejadas do TQS): 2 acima e 2 abaixo, ao longo do ferro
    assert sorted(f.pontos[0][1] for f in faixas) == pytest.approx([-0.90, -0.45, 0.45, 0.90])
    assert all([f.pontos[0][0], f.pontos[1][0]] == pytest.approx([0.0, 2.0]) for f in faixas)
    linha = t.previa((0.5, 0.10))[0]
    assert [v for q in linha.pontos for v in q] == pytest.approx([0.5, 0.45, 2.5, 0.45])
    assert t.clicar(None, [], (1.0, -0.30)) is None and t.terminou
    assert pontos == [(1.0, -0.30)]


def test_editor_da_viga_duplica_na_camada_clicada(qtbot):
    """No editor da V1: Duplicar com N2 (2 ø 10 em cima) escolhido pede «Selecione região para ferro»; o clique 0,40 m
    à direita do começo do N2 grava a cópia na viga com x0 = esse x, e o detalhe refeito tem 4 barras ø 10 em cima."""
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from test_juntar_ferros import caso
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    proj, ed, _ter, v = caso(q=20.0)
    janela.definir_projeto(proj)
    janela.detalhar_elementos(("vigas",))
    doc = next(d for d in ed.documentos if d.tipo == "armadura_viga")
    ed_j = JanelaDocumentoProjeto(doc, janela, projeto=proj, edificio=ed)
    qtbot.addWidget(ed_j)
    topo = doc.aplicacao["elevacao_topo"]
    n2 = next(o for o in ed_j.vista.doc.objetos if o.ferro is not None and o.ferro.tipo == "reto"
              and o.ferro.bitola == 10 and min(p[1] for p in o.ferro.pontos) > topo)
    xs = [p[0] for p in n2.ferro.pontos]
    ed_j.vista.selecionar([n2.id])
    assert ed_j.duplicar_ferro_selecionado()
    f = ed_j.vista.ferramenta
    assert f is not None and f.nome == "Duplicar na camada" and f.pedido == "Selecione região para ferro"
    y = max(p[1] for p in n2.ferro.pontos)
    ed_j.vista.clicar_ponto((min(xs) + 0.40, y + f.passo))
    pedido = ed_j.juntar_pedido
    assert pedido["modo"] == "duplicar" and pedido["x0"] == pytest.approx(min(xs) + 0.40, abs=1e-3)
    janela.confirmar_detalhar = lambda texto: True
    assert janela.aplicar_edicao_armadura(ed, doc, pedido)
    n_phi10 = sum(o.ferro.quantidade for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "reto"
                  and o.ferro.bitola == 10 and min(p[1] for p in o.ferro.pontos) > topo)
    assert n_phi10 == 4
