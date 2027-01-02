"""«Escolher alojamento» do editor de armaduras do pilar (pedido do Eng. Rodrigo, 23/11/2026): os arranjos que
atendem ao lance pela verificação completa (não só a área de aço) e a escolha que fica no pilar.

Caso da fatia 1 de pilares (`test_fatia_pilar`): P1 50 × 20 (x × y), lance de 3,00 m, C30, CA-50. Cada alternativa é
conferida à mão, sem o código (oráculo independente):
- As ≥ As,mín = máx(0,15·Nd/fyd; 0,4 %·Ac) (NBR 6118:2023, 17.3.5.3.1);
- espaçamento livre na face de 50 cm ≥ máx(20 mm; φ; 1,2·dmáx = 22,8 mm) (18.4.2.2);
- direção x sem 2ª ordem (λ = 20,8 < 35): MRd(Nd) ≥ Md pelo diagrama retangular (17.2.2), como em `test_fatia_pilar`.
"""
from __future__ import annotations

import math

import pytest

from estructo.pilares import alojamento as al
from estructo.pilares.arranjos import ArranjoRetangular

from test_fatia_pilar import B, FCD, FYD, H, N_BASE, N_TOPO, _elu1, caso

# D-2433: escritos com o N de cada seção (o Nd da base no lance inteiro tem o próprio teste)
pytestmark = pytest.mark.usefixtures("pilares_n_topo_antes_d2433")


@pytest.fixture(scope="module")
def processado():
    from estructo.pilares import processamento as pp
    proj, ed = caso()
    return proj, ed, pp.processar(proj, ed)


def _mrd(arr: ArranjoRetangular, c: float, phi_t: float) -> float:
    phi = arr.bitola_mm / 1000
    a_barra = math.pi * phi ** 2 / 4
    xs = [-(B / 2 - c - phi_t - phi / 2) + i * (B - 2 * (c + phi_t + phi / 2)) / (arr.nx - 1) for i in range(arr.nx)]
    camadas = [(x, (arr.ny if i in (0, arr.nx - 1) else 2) * a_barra) for i, x in enumerate(xs)]

    def esforcos(x_ln):
        y = min(0.8 * x_ln, B)
        n = m = 0.85 * FCD * H * y
        m *= B / 2 - y / 2
        for xi, a in camadas:
            s = max(-FYD, min(FYD, 210e6 * 0.0035 * (x_ln - (B / 2 - xi)) / x_ln))
            n, m = n + s * a, m + s * a * xi
        return n, m
    lo, hi = 1e-3, 2.0
    for _ in range(200):
        meio = (lo + hi) / 2
        lo, hi = (lo, meio) if esforcos(meio)[0] > N_TOPO else (meio, hi)
    return esforcos(lo)[1]


def test_alternativas_atendem_pela_conta_a_mao_e_a_escolha_fica_no_pilar(processado):
    from estructo.pilares.dimensionamento import cobrimento_do_pilar, dimensionar_lance_do_modelo
    _proj, ed, proc = processado
    p = ed.pilares[0]
    la = proc.pilares[p.id].lances[0]
    alts = al.alternativas(ed, p, la.lance_id, proc.esforcos, maximo=4)
    assert len(alts) == 4
    assert alts[0].arranjo == la.resultado.escolha.arranjo            # o mais leve é o do dimensionamento
    assert [a.area_cm2 for a in alts] == sorted(a.area_cm2 for a in alts)
    c = cobrimento_do_pilar(ed, p)
    md_x = abs(_elu1(la, "topo").My)
    for a in alts:
        arr, phi_t = a.arranjo, a.resultado.transversal.phi_t / 1000
        assert arr.area >= max(0.15 * N_BASE / FYD, 0.004 * B * H) - 1e-12
        phi = arr.bitola_mm / 1000
        livre = (B - 2 * (c + phi_t + phi / 2)) / (arr.nx - 1) - phi
        assert livre >= max(0.020, phi, 1.2 * 0.019) - 1e-9
        assert _mrd(arr, c, phi_t) >= md_x
        assert a.aproveitamento <= 1.0 + 1e-9
    # a escolha (a 2ª da lista) fica no pilar e o dimensionamento passa a usá-la
    p.alojamentos = {la.lance_id: al.como_dict(alts[1].arranjo)}
    r = dimensionar_lance_do_modelo(ed, p, la.lance_id, la.esforcos)
    assert r.escolha.arranjo == alts[1].arranjo
    # D-4539: o critério do espaçamento máximo orienta a busca; o arranjo escolhido fica só com o limite da 18.4.2.2
    from estructo.pilares.opcoes import OpcoesPilar
    op, vao = OpcoesPilar(espacamento_maximo_mm=100.0), (B - 2 * (c + 0.005 + 0.005)) / (alts[1].arranjo.nx - 1)
    assert vao > 0.10
    assert dimensionar_lance_do_modelo(ed, p, la.lance_id, la.esforcos, opcoes=op).escolha.arranjo == alts[1].arranjo
    p.alojamentos = {}
    livre = dimensionar_lance_do_modelo(ed, p, la.lance_id, la.esforcos, opcoes=op).escolha.arranjo
    assert (B - 2 * (c + 0.005 + 0.005)) / (livre.nx - 1) <= 0.103
    # um arranjo que não atende (4 ø10 só nos cantos): o lance não dimensiona
    p.alojamentos = {la.lance_id: al.como_dict(ArranjoRetangular(2, 2, 10.0))}
    with pytest.raises(ValueError):
        dimensionar_lance_do_modelo(ed, p, la.lance_id, la.esforcos)
    p.alojamentos = {}


def test_editor_escolhe_o_alojamento_e_refaz(qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    proj, ed = caso()
    j.definir_projeto(proj)
    assert j.dimensionar_pilares(mostrar=False) is not None
    j.confirmar_detalhar = lambda texto: True
    j.detalhar_elementos(("pilares",))
    p = ed.pilares[0]
    doc = next(d for d in ed.documentos if d.tipo == "armadura_pilar" and d.nome.startswith(p.nome))
    ed_j = JanelaDocumentoProjeto(doc, j, projeto=proj, edificio=ed)
    qtbot.addWidget(ed_j)
    assert ed_j.pilar_do_detalhe() is p
    lances = j.lances_do_pilar(ed, p)
    (lid, _rot, atual), = lances
    escolhido = {"nx": 5, "ny": 2, "bitola": 10.0, "bitola_canto": None}       # 10 ø10, da lista do teste acima
    vistos = []

    def perguntar(pilar, lances_, alternativas):
        vistos.extend(alternativas(lid)[:2])
        return lid, escolhido
    ed_j.perguntar_alojamento = perguntar
    j.alternativas_de_alojamento = lambda e, pil, l: al.alternativas(e, pil, l, j.processamentos_pilares[e.id].esforcos,
                                                                    maximo=2)
    ed_j.ribbon.botoes["editor.escolher_alojamento"].click()
    assert vistos[0].arranjo == atual
    assert ed_j.alojamento_pedido == (p.id, lid, escolhido) and ed_j.result() == ed_j.DialogCode.Accepted
    assert j.aplicar_alojamento(ed, *ed_j.alojamento_pedido)
    assert p.alojamentos == {lid: escolhido}
    la = j.processamentos_pilares[ed.id].pilares[p.id].lances[0]
    assert la.resultado.escolha.arranjo == ArranjoRetangular(5, 2, 10.0)
    bitolas = {o.ferro.bitola for o in doc.objetos if o.ferro is not None and o.ferro.uso == "longitudinal"}
    assert bitolas == {10.0}                              # o detalhe refeito com as barras de 10 mm
