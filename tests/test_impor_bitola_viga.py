"""«Impor bitola» do editor de armaduras da viga (janela «Imposição de bitolas» do TQS V26, levantamento de 28/11/2026;
D-726). A viga se reprocessa com a φ imposta na seção («Vão k» o positivo, «Apoio X» o negativo).

Caso: a V1 20 × 50 biapoiada de 5 m da fatia 1 (q = 20 kN/m), positivo do Vão 1 com As = 4,522 cm² (do V.5, entrada
deste teste) e Md = 84,55 kN·m. Áreas à mão, A = π·φ²/4:
- φ 10: 0,7854 cm² → ⌈4,522 / 0,7854⌉ = ⌈5,76⌉ = 6 barras (2 até os apoios + 4);
- φ 12,5: 1,2272 cm² → ⌈3,68⌉ = 4 barras;
- φ 20: 3,1416 cm² → ⌈1,44⌉ = 2 barras (o mínimo de 2), sem reforço em φ 16.
Cobertura (D-726): barras de outra bitola contam pela área como barras φ_long: 4 φ 12,5 = 4·1,2272/2,0106 = 2,441 φ 16;
o MRd de 2,441 barras é a reta entre o de 2 e o de 3 (MRd côncavo na área, a reta fica abaixo: a favor da segurança).
"""
from __future__ import annotations

import math

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import processamento as pr

from test_juntar_ferros import caso

pytestmark = pytest.mark.usefixtures("vigas_materiais_classe_antes_d2429", "vigas_positivo_cg_antes_d2495")   # D-2429, D-2495


def _inferiores(bitolas=None):
    proj, ed, ter, v = caso(q=20.0)
    if bitolas:
        v.bitolas_impostas = bitolas
    vp = pr.processar_pavimento(proj, ed, ter.id, servico=False).vigas[v.id]
    assert vp.ok, vp.erro
    sf = next(s for s in vp.dimensionamento.flexao if s.rotulo == "Vão 1")
    return [b for b in vp.armacao.barras if b.face == am.INFERIOR], sf, vp


@pytest.mark.parametrize("phi, n", [(10.0, 6), (12.5, 4), (20.0, 2)])
def test_bitola_imposta_no_positivo(phi, n):
    barras, sf, vp = _inferiores({"Vão 1": phi})
    assert sf.resultado.as_adotada == pytest.approx(4.522, abs=1e-3)
    assert {b.phi for b in barras} == {phi}                            # nada de φ 16 (nem de reforço)
    assert sum(b.qtd for b in barras) == n == max(2, math.ceil(sf.resultado.as_adotada / (math.pi * (phi / 10) ** 2 / 4)))
    assert sum(b.mrd_barra * b.qtd for b in barras if b.s0 < 2.5 < b.s1) >= sf.md      # o arranjo real resiste a Md
    assert am.cobertura(vp.armacao.barras, vp.dimensionamento) == []


def test_sem_imposicao_fica_como_antes():
    barras, _sf, _vp = _inferiores()
    assert [(b.qtd, b.phi) for b in barras] == [(2, 16.0), (1, 16.0)]


def test_contagem_equivalente_e_capacidade_interpolada():
    b = am.BarraViga(am.INFERIOR, 4, 12.5, 0.0, 5.0, 0.0, 0.0, "x", 1.0)
    assert am._n_equivalente([b], am.INFERIOR, 2.5, 16.0) == pytest.approx(4 * 1.2272 / 2.0106, abs=1e-3)
    assert am._n_equivalente([b], am.INFERIOR, 2.5, 12.5) == 4
    caps = {2: 70.0, 3: 100.0}
    cap = lambda face, n, outros: caps.get(n)                          # noqa: E731
    assert am._cap_equivalente(cap, am.INFERIOR, 2.441, (0, 0.0)) == pytest.approx(70.0 + 0.441 * 30.0)
    assert am._cap_equivalente(cap, am.INFERIOR, 3.0, (0, 0.0)) == 100.0
    assert am._cap_equivalente(cap, am.INFERIOR, 3.5, (0, 0.0)) == 100.0          # 4 não cabe: vale o de 3


def test_bitola_imposta_invalida_e_erro_de_validacao():
    from estructo.modelo.elementos import validar_viga
    _proj, _ed, _ter, v = caso(q=20.0)
    v.bitolas_impostas = {"Vão 1": -10.0}
    assert any("bitola imposta" in p.mensagem for p in validar_viga(v, "v"))


def test_janela_impor_bitola_no_editor(qtbot):
    """O botão abre a janela com as seções do detalhe; «Processar» grava na viga e o detalhe se refaz com φ 12,5."""
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.impor_bitolas import JanelaImporBitolas
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    proj, ed, _ter, v = caso(q=20.0)
    j.definir_projeto(proj)
    j.detalhar_elementos(("vigas",))
    doc = next(d for d in ed.documentos if d.tipo == "armadura_viga")
    ed_j = JanelaDocumentoProjeto(doc, j, projeto=proj, edificio=ed)
    qtbot.addWidget(ed_j)
    assert "editor.impor_bitola" in ed_j.ribbon.botoes
    vistas = []

    def perguntar(nome, secoes, impostas):
        jan = JanelaImporBitolas(nome, secoes, impostas)
        qtbot.addWidget(jan)
        vistas.append([s["rotulo"] for s in secoes])
        k = next(i for i, s in enumerate(secoes) if s["rotulo"] == "Vão 1")
        jan.combos[k].setCurrentIndex(jan.combos[k].findData(12.5))
        return jan.valores()
    ed_j.perguntar_bitolas = perguntar
    assert ed_j.impor_bitola()
    assert "Vão 1" in vistas[0] and ed_j.bitolas_pedido == {"Vão 1": 12.5}
    j.confirmar_detalhar = lambda texto: True
    assert j.aplicar_bitolas_impostas(ed, doc, ed_j.bitolas_pedido)
    assert v.bitolas_impostas == {"Vão 1": 12.5}
    phis = {o.ferro.bitola for o in doc.objetos if o.ferro is not None and o.ferro.tipo != "estribo"}
    assert 12.5 in phis


def test_reforco_de_cobertura_segue_a_bitola_imposta():
    """D-726 (decisão do Eng. Rodrigo, 28/11/2026: seguir a imposta). O pico de sinal trocado do V.6b (dois vãos de 5 m,
    gravidade e vento, −70,3 kN·m em cima a 3L/8, `test_vigas_v6_armacao`) pede reforço em cima. Com φ 10 imposta no
    apoio mais perto (o da esquerda), o reforço desse trecho sai em φ 10, e a cobertura fecha; o do vão 2 (mais perto do
    apoio da direita, sem imposição) fica na φ do cálculo."""
    import test_vigas_v6_armacao as t6
    from estructo.vigas import dimensionamento as dm
    L = 5.0
    res = dm.dimensionar_viga(t6._viga([0.0, L, 2 * L]), t6._gravidade_e_vento(40.0, L), t6._par())
    esq = min(res.entrada.apoios, key=lambda a: a.s0).nome
    arm = am.armar_viga(res, am.ParametrosArmacao(bitolas_impostas=((f"Apoio {esq}", 10.0),)))
    ref = [b for b in arm.barras if b.descricao.startswith("reforço superior")]
    no_vao1 = [b for b in ref if b.s0 <= 3 * L / 8 <= b.s1]
    no_vao2 = [b for b in ref if b.s0 <= 2 * L - 3 * L / 8 <= b.s1]
    assert no_vao1 and {b.phi for b in no_vao1} == {10.0}
    assert no_vao2 and {b.phi for b in no_vao2} == {res.parametros.phi_long}
    assert not am.descobertos(arm.barras, res)
