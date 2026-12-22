"""«Verificar seção» no editor de armaduras do pilar (pedido do Eng. Rodrigo, 22/11/2026): as barras como estão no
desenho contra as solicitações do lance. Caso da fatia de pilares (P1 50 × 20, C30, CA-50, Nd,topo = 105 kN).

Oráculos à mão (sem o código):
- 6 φ12,5: As = 6·π·1,25²/4 = 7,363 cm²; As,mín (17.3.5.3.1) = máx(0,15·Nd/fyd; 0,004·Ac) = máx(0,15·115,5/43,48;
  0,004·1000) cm² = 4,00 cm² (o mesmo 4,00 cm² do relatório do TQS para 50 × 20);
- Sd/Rd no topo da ELU1 = My / MRd(Nd), MRd pelo diagrama retangular da 17.2.2 (0,8x; 0,85fcd), εcu = 3,5 ‰, aço
  elastoplástico, bisseção na linha neutra (a mesma conta de `test_fatia_pilar`); o motor usa a parábola-retângulo,
  tolerância 0,03 como lá;
- sem as 2 barras do meio (4 φ12,5): As = 4,909 cm² e o Sd/Rd do topo pela mesma conta com 2 barras por face.
"""
from __future__ import annotations

import math

import pytest

from estructo.aplicacoes import detalhar as dt
from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.pilares import verificar_secao as vs

from test_fatia_pilar import B, FCD, FYD, H, caso

# D-2238: oráculos à mão com a carga da viga também no trecho rígido (comportamento anterior)
pytestmark = pytest.mark.usefixtures("carga_viga_no_rigido_antes_d2238", "pilares_n_topo_antes_d2433")

N_TOPO = 1.4 * 30.0 * 5.0 / 2


@pytest.fixture(scope="module")
def pronto():
    from estructo.pilares import processamento as pp
    proj, ed = caso()
    proc = pp.processar(proj, ed)
    la = proc.ordenados()[0].lances[0]
    return proj, ed, proc, la


def _doc(pronto):
    proj, ed, proc, la = pronto
    doc = next(d for d in dt.gerar(proj, ed, ("pilares",), proc)[0] if d.nome == "P1")
    return doc, la


def _mrd(xs_areas, n):
    def esforcos(x_ln):
        y = min(0.8 * x_ln, B)
        nn = m = 0.85 * FCD * H * y
        m *= B / 2 - y / 2
        for xi, a in xs_areas:
            eps = 0.0035 * (x_ln - (B / 2 - xi)) / x_ln
            s = max(-FYD, min(FYD, 210e6 * eps))
            nn, m = nn + s * a, m + s * a * xi
        return nn, m
    lo, hi = 1e-3, 2.0
    for _ in range(200):
        meio = (lo + hi) / 2
        lo, hi = (lo, meio) if esforcos(meio)[0] > n else (meio, hi)
    return esforcos(lo)[1]


def _topo(r):
    return next(c for c in r.casos if c.nome == "topo (ELU1)")


def test_barras_do_desenho_sao_as_do_dimensionamento(pronto):
    doc, la = _doc(pronto)
    lance = next(iter({v["lance"] for v in doc.aplicacao["barras_secao"].values()}))
    barras = vs.barras_do_desenho(doc, lance, pdt.N_BARRA_CORTE)
    calc = sorted((b.x, b.y, b.bitola_mm) for b in la.resultado.escolha.secao.barras)
    assert len(barras) == len(calc) == 6
    for a, b in zip(sorted(barras), calc):
        assert a == pytest.approx(b, abs=5e-4)


def test_relatorio_contra_a_conta_a_mao(pronto):
    doc, la = _doc(pronto)
    lance = next(iter({v["lance"] for v in doc.aplicacao["barras_secao"].values()}))
    barras = vs.barras_do_desenho(doc, lance, pdt.N_BARRA_CORTE)
    r = vs.verificar(la.resultado.escolha.secao, barras, la.resultado.solicitacoes)
    a1 = math.pi * 0.0125 ** 2 / 4
    assert r.n_barras == 6 and r.as_ == pytest.approx(6 * a1, rel=1e-9)
    assert r.as_min * 1e4 == pytest.approx(4.00, abs=1e-9) and r.ac == pytest.approx(B * H)
    assert r.ok
    xs = sorted({round(x, 6) for x, _y, _p in barras})
    camadas = [(x, 2 * a1) for x in xs]
    t = _topo(r)
    assert t.n == pytest.approx(N_TOPO, rel=0.02)
    assert t.sd_rd == pytest.approx(abs(t.my) / _mrd(camadas, t.n), abs=0.03)
    texto = "\n".join(vs.linhas(r))
    assert "4,00 cm²" in texto and "7,36 cm²" in texto and "Sd/Rd" in texto


def test_apagar_as_barras_do_meio_refaz_a_verificacao(pronto):
    doc, la = _doc(pronto)
    mapa = doc.aplicacao["barras_secao"]
    meio = [k for k, v in mapa.items() if abs(v["x"]) < 1e-6]
    assert len(meio) == 2
    cd.aplicar(doc, cd.DiferencaDocumento("apagar", doc.id, apagados=tuple(
        cd.EntradaDocumento(o.id, antes=o) for o in doc.objetos if o.id in meio)))
    lance = next(iter({v["lance"] for v in mapa.values()}))
    barras = vs.barras_do_desenho(doc, lance, pdt.N_BARRA_CORTE)
    r = vs.verificar(la.resultado.escolha.secao, barras, la.resultado.solicitacoes)
    a1 = math.pi * 0.0125 ** 2 / 4
    assert r.n_barras == 4 and r.as_ * 1e4 == pytest.approx(4 * a1 * 1e4)
    xs = sorted({round(x, 6) for x, _y, _p in barras})
    t = _topo(r)
    assert t.sd_rd == pytest.approx(abs(t.my) / _mrd([(x, 2 * a1) for x in xs], t.n), abs=0.03)


def test_ferro_em_corte_acrescentado_entra_na_verificacao(pronto):
    from estructo.desenho import ferramentas_documento as fd
    doc, la = _doc(pronto)
    mapa = doc.aplicacao["barras_secao"]
    pts = [dd.geometria(o).pontos[0] for o in doc.objetos if o.id in mapa]
    centro = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    cd.aplicar(doc, fd.nova("Ferro em corte").clicar(doc, [], centro))
    lance = next(iter({v["lance"] for v in mapa.values()}))
    barras = vs.barras_do_desenho(doc, lance, pdt.N_BARRA_CORTE)
    assert len(barras) == 7
    extra = min(barras, key=lambda b: math.hypot(b[0], b[1]))
    assert extra == pytest.approx((0.0, 0.0, 12.5), abs=2e-3)


def test_botoes_do_grupo_pilar_no_editor(qtbot):
    """Os dois botões no grupo Pilar: «Verificar seção» mostra o relatório (OK, 6 barras, 4,00 cm²) e «Efeitos
    locais» abre o visualizador com a seção do desenho e as solicitações do lance."""
    from estructo_ui.janela_principal import JanelaPrincipal

    from test_grampo_editor_pilar import _editor
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    _ed, _p, _doc, ed_j = _editor(j, qtbot)
    assert any(k.endswith(".verificar_secao") for k in ed_j.ribbon.botoes)
    assert any(k.endswith(".efeitos_locais") for k in ed_j.ribbon.botoes)
    vistos = []
    ed_j.mostrar_verificacao_secao = lambda t, ok, linhas: vistos.append((t, ok, linhas))
    assert ed_j.verificar_secao()
    titulo, ok, linhas = vistos[0]
    texto = "\n".join(linhas)
    assert ok and titulo.startswith("Verificar seção · P1") and "Número de barras .................. 6" in texto
    assert "4,00 cm²" in texto
    abertos = []
    ed_j.abrir_visualizador_pilar = lambda t, s, sol: abertos.append((t, len(s.barras), len(sol)))
    assert ed_j.efeitos_locais() and abertos[0][1] == 6 and abertos[0][2] > 0
