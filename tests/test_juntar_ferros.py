"""«Juntar ferros» e «Agrupar» no editor de armaduras (pedido do Eng. Rodrigo, 23/11/2026).

Caso: a viga biapoiada da fatia 1 (V1 20 × 50, 5 m, C30, CA-50, c = 3 cm). Em cima: N1 = 2 ø16 de −0,07 a 1,2709 m
(gancho de 19 à esquerda) e o porta-estribos N2 = 2 ø10 de 0,7943 a 4,2057 m (reto).

Juntar N2 (1º clique) com o N1 da esquerda: a ponta esquerda é do N1 (ø16, a bitola maior): fica −0,07 com o gancho
de 19. A ponta direita era do ø10 e passa a ø16: o trecho reto avança ℓb(16) − ℓb(10), com má aderência
(hipótese conservadora, D-518). À mão (NBR 6118:2023, 9.4.2.4 e 9.3.2.1):
  fctd = 0,7 · 0,3 · 30^(2/3) / 1,4 = 1,44824 MPa;  fbd = 2,25 · 0,7 · 1,0 · 1,44824 = 2,28098 MPa;
  fyd = 500 / 1,15 = 434,783 MPa;  ℓb = φ/4 · fyd/fbd = 47,653 φ  →  Δ = 47,653 · (16 − 10) = 285,9 mm.
  s1 = 4,2057 + 0,2859 = 4,4916 m. Juntar: 2 + 2 = 4 barras; agrupar: as 2 do 1º clicado.
"""
from __future__ import annotations

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import juncao
from estructo.vigas import processamento as pr

from estructo.modelo import Criterio

from test_fatia_viga_grelha import caso as _caso_grelha


def caso(**kw):
    """O caso da fatia 1 com o detalhamento de antes da CAL.6 (porta-estribo ø10 e bitolas de flexão a partir de ø10,
    D-1825/D-1826), que é o desta conta à mão."""
    proj, ed, ter, v = _caso_grelha(**kw)
    proj.criterios = list(proj.criterios or []) + [
        Criterio("vigas_bitola_porta_estribos", 10.0, "escritório"),
        Criterio("vigas_bitolas_flexao", (10.0, 12.5, 16.0, 20.0, 25.0), "escritório")]
    return proj, ed, ter, v


def _processado(v_edit=None):
    proj, ed, ter, v = caso(q=20.0)
    if v_edit:
        v.edicoes_armadura = v_edit
    vp = pr.processar_pavimento(proj, ed, ter.id, servico=False).vigas[v.id]
    assert vp.ok, vp.erro
    return vp


def _n1_n2(arm):
    sup = [b for b in arm.barras if b.face == am.SUPERIOR]
    n1 = min((b for b in sup if b.phi == 16), key=lambda b: b.s0)
    n2 = next(b for b in sup if b.phi == 10)
    return n1, n2


@pytest.mark.parametrize("modo, qtd", [("juntar", 4), ("agrupar", 2)])
def test_juntar_e_agrupar_contra_a_conta_a_mao(modo, qtd):
    vp = _processado()
    n1, n2 = _n1_n2(vp.armacao)
    arm = juncao.juntar(vp.armacao, vp.dimensionamento, n2, n1, modo)
    nova = [b for b in arm.barras if b.face == am.SUPERIOR and b.s0 < 0 and b.s1 > 4]
    assert len(nova) == 1
    b = nova[0]
    assert (b.qtd, b.phi, b.gancho_e, b.gancho_d) == (qtd, 16, 19, 0)
    assert b.s0 == pytest.approx(-0.07, abs=1e-4)
    assert b.s1 == pytest.approx(4.2057 + 0.2859, abs=2e-4)
    assert n1 not in arm.barras and n2 not in arm.barras and len(arm.barras) == len(vp.armacao.barras) - 1
    assert arm.marca(b) >= 1                                   # renumerada


def test_gancho_da_bitola_menor_cresce_na_razao():
    """Ponta com gancho de 15 cm em ø12,5 passa a ø16: perna = ⌈15 · 16/12,5⌉ = ⌈19,2⌉ = 20 cm (≤ h − 2c = 44)."""
    vp = _processado()
    a = am.BarraViga(am.INFERIOR, 2, 12.5, -0.07, 2.0, 15, 0, "a")
    b = am.BarraViga(am.INFERIOR, 1, 16.0, 1.0, 5.07, 0, 19, "b")
    arm = juncao.juntar(am.ArmacaoViga("V", [a, b], [], [], [], [], "50A", "50A"), vp.dimensionamento, a, b, "juntar")
    (j,) = arm.barras
    assert (j.qtd, j.phi, j.s0, j.s1, j.gancho_e, j.gancho_d) == (3, 16, -0.07, 5.07, 20, 19)


def test_recusas():
    vp = _processado()
    n1, n2 = _n1_n2(vp.armacao)
    inf = next(b for b in vp.armacao.barras if b.face == am.INFERIOR)
    with pytest.raises(ValueError, match="mesma face"):
        juncao.juntar(vp.armacao, vp.dimensionamento, n1, inf, "juntar")
    with pytest.raises(ValueError, match="diferentes"):
        juncao.juntar(vp.armacao, vp.dimensionamento, n1, n1, "juntar")


def test_edicao_gravada_na_viga_refeita_no_calculo_e_cortes_rearranjados():
    """A edição na viga volta em cada processamento; no corte do meio do vão, em cima, as 4 ø16 entram no arranjo."""
    base = _processado()
    n1, n2 = _n1_n2(base.armacao)
    e = juncao.especificacao("juntar", am.SUPERIOR, (n2.s0, n2.s1, n2.phi), (n1.s0, n1.s1, n1.phi))
    vp = _processado([e])
    sup = [b for b in vp.armacao.barras if b.face == am.SUPERIOR]
    assert sorted((b.qtd, b.phi) for b in sup) == [(2, 16), (4, 16)]
    corte = next(c for c in am.cortes(vp.armacao, vp.dimensionamento) if c.secao.startswith("Vão"))
    em_cima = [p for p in corte.barras if p.y > corte.h / 2]
    assert len(em_cima) == 4 and all(p.phi == 16 for p in em_cima)
    velho = juncao.especificacao("juntar", am.SUPERIOR, (9, 10, 10), (n1.s0, n1.s1, n1.phi))
    vp = _processado([velho])
    assert any("não existem mais" in a for a in vp.avisos)


def test_documento_sem_calculo_junta_ferros_retos_alinhados():
    from estructo.desenho import documento as dd
    from estructo.desenho import ferramentas_documento as fd
    from estructo.desenho.ferro_desenho import Ferro
    doc = dd.DocumentoDesenho(objetos=[
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], bitola=10, quantidade=3, marca=1), id="A"),
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(1.5, 0.0), (4.0, 0.0)], bitola=12.5, quantidade=2, marca=2), id="B")])
    for nome, qtd in (("Juntar ferros", 5), ("Agrupar ferros", 3)):
        f = fd.nova(nome)
        f.raio_face = 0.05
        f.clicar(doc, [], (0.5, 0.01))
        f.clicar(doc, [], (3.0, -0.01))
        dif = f.concluir(doc)
        (alt,) = dif.alterados
        fe = alt.depois.ferro
        assert (fe.pontos, fe.bitola, fe.quantidade) == ([(0.0, 0.0), (4.0, 0.0)], 12.5, qtd)
        assert [e.id for e in dif.apagados] == ["B"]


@pytest.fixture
def janela(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def test_editor_juntar_refaz_o_detalhe(janela, qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    proj, ed, ter, v = caso(q=20.0)
    janela.definir_projeto(proj)
    janela.detalhar_elementos(("vigas",))
    doc = next(d for d in ed.documentos if d.tipo == "armadura_viga")
    ed_j = JanelaDocumentoProjeto(doc, janela, projeto=proj, edificio=ed)
    qtbot.addWidget(ed_j)
    assert {"Juntar ferros", "Agrupar ferros"} <= set(ed_j.botoes)
    topo = doc.aplicacao["elevacao_topo"]
    ferros = [o for o in ed_j.vista.doc.objetos if o.ferro is not None and o.ferro.tipo == "reto"
              and min(p[1] for p in o.ferro.pontos) > topo]
    n2 = next(o for o in ferros if o.ferro.bitola == 10)
    n1 = min((o for o in ferros if o.ferro.bitola == 16), key=lambda o: min(p[0] for p in o.ferro.pontos))
    ed_j.usar("Juntar ferros")
    f = ed_j.vista.ferramenta
    f.raio_face = 0.02
    for o in (n2, n1):
        (xa, ya), (xb, yb) = o.ferro.pontos[-2:] if o is n2 else o.ferro.pontos[1:3]
        ed_j.vista.clicar_ponto(((xa + xb) / 2, (ya + yb) / 2))
    assert f.ids == [n2.id, n1.id]
    ed_j.vista.concluir_ferramenta()
    assert ed_j.juntar_pedido["modo"] == "juntar" and ed_j.result() == ed_j.DialogCode.Accepted
    janela.confirmar_detalhar = lambda texto: True
    assert janela.aplicar_edicao_armadura(ed, doc, ed_j.juntar_pedido)
    assert len(v.edicoes_armadura) == 1
    qtds = sorted(o.ferro.quantidade for o in doc.objetos if o.ferro is not None and o.ferro.tipo == "reto"
                  and min(p[1] for p in o.ferro.pontos) > topo)
    assert qtds == [2, 4]


def test_ler_ferro_passa_bitola_e_espacamento_ao_proximo(qtbot):
    """«Ler ferro» (23/11/2026): clicar num ferro ø12,5 com faixa c/20 e criar um ferro reto: sai ø12,5 c/20."""
    from estructo.desenho import documento as dd
    from estructo.desenho.ferro_desenho import Ferro
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    f = Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)], bitola=12.5, aco="50A", marca=1, faixa=[(0, 0), (0, 1), 0.20])
    doc = dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(1, ferro=f, id="A")])
    ed_j = JanelaDocumentoProjeto(doc)
    qtbot.addWidget(ed_j)
    assert "Ler ferro" in ed_j.botoes
    ed_j.usar("Ler ferro")
    ed_j.vista.ferramenta.raio_face = 0.05
    ed_j.vista.clicar_ponto((5.0, 5.0))
    assert "clique sobre um ferro" in ed_j.mensagem.text()
    ed_j.vista.clicar_ponto((1.0, 0.01))
    assert ed_j.opcoes_ferro["bitola"] == 12.5 and ed_j.opcoes_ferro["espacamento"] == 0.20
    assert "Ferro lido: ø 12,5 c/20" in ed_j.mensagem.text()
    ed_j.usar("Ferro reto")
    ed_j.vista.clicar_ponto((0.0, 1.0))
    ed_j.vista.clicar_ponto((1.0, 1.0))
    novo = [o.ferro for o in ed_j.vista.doc.objetos if o.ferro is not None and o.id != "A"]
    assert novo and novo[-1].bitola == 12.5
    assert ed_j.vista.ferramenta is None or ed_j.vista.ferramenta.nome != "Ler ferro"
