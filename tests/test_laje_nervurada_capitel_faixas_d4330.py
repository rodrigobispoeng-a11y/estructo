"""VI.11l4 (D-4330, 26/12/2026): o negativo do capitel da nervurada em faixas, uma por linha da grelha com o pico dela, como as FAN do TQS.
Oráculos à mão, sem o código do Estructo:

1. Linha entre o capitel e a cubeta: a tira tem b = 0,45 m e a linha, largura tributária de 0,61 m com m− = 60 kN·m/m. O momento da barra é
   60·0,61 = 36,6 kN·m e, na tira, 36,6/0,45 = 81,333 kN·m/m. A linha da nervura não conta (tem o negativo na face, D-503 item 4).
2. Faixas de 1,00 m com 10,0, 9,5 e 5,0 cm²/m (soma 24,5 cm²; limite de 10 %: 26,95):
   - uma faixa só: 3·10 = 30 > 26,95; duas: (10 + 10) + 5 = 25, que serve, e 10 + (9,5 + 9,5) = 29, que não serve;
   - sem economia admitida (0 %), ficam as três.
3. Aço de cada faixa: seção retangular por metro (17.2.2, λ = 0,8 e αc = 0,85): μ = Md/(0,85·fcd·d²), As = Md/(fyd·(1 + √(1 − 2μ))/2·d).
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from estructo.lajes import faixas as fx
from estructo.lajes import lisa as ls
from estructo.lajes import memoria as mem
from estructo.lajes import nervurada as nv
from estructo.lajes import processamento as lpr
from tests.test_laje_lisa_nervurada import lisa

# C30 e CA-50 como no TQS (D-2430): 300 e 5.000 kgf/cm², em MPa
FCK, FYK = 300.0 * 0.0980665, 5000.0 * 0.0980665


def test_linha_da_tira_com_a_largura_dela_e_a_da_nervura_fora(monkeypatch):
    linhas = [fx.Faixa("x", 5.0, 0.61, 100.0), fx.Faixa("x", 6.0, 0.61, 60.0), fx.Faixa("x", 6.3, 0.61, 40.0)]
    monkeypatch.setattr(ls, "picos_na_linha", lambda *a, **k: list(linhas))
    nervuras = {"x": [SimpleNamespace(coord=6.3, tira_do_pilar=False), SimpleNamespace(coord=6.0, tira_do_pilar=True)]}
    tiras = [SimpleNamespace(coord=6.0, b=0.45, direcao="x"), SimpleNamespace(coord=5.0, b=0.10, direcao="y")]
    r = nv.picos_do_capitel(None, None, "x", (4.0, 4.0, 5.8, 5.8), (3.7, 3.7, 6.4, 6.4), nervuras, tiras)
    assert [(f.coord, f.largura) for f in r] == [(5.0, 0.61), (6.0, 0.45)]
    assert [f.m for f in r] == pytest.approx([100.0, 60.0 * 0.61 / 0.45])


def test_junta_as_faixas_de_arranjo_proximo():
    def cam(a):
        return SimpleNamespace(as_efetiva=a, as_necessaria=a, as_calc=a, md=a)
    tres = [(0.0, 1.0, cam(10.0), ["a"]), (1.0, 2.0, cam(9.5), ["b"]), (2.0, 3.0, cam(5.0), ["c"])]
    r = nv.juntar_faixas(tres, 0.10)
    assert [(t0, t1, c.as_efetiva, q) for t0, t1, c, q in r] == [(0.0, 2.0, 10.0, ["a", "b"]), (2.0, 3.0, 5.0, ["c"])]
    assert len(nv.juntar_faixas(tres, 0.0)) == 3
    assert len(nv.juntar_faixas(tres, 0.25)) == 1                 # 30 ≤ 1,25·24,5 = 30,6


@pytest.fixture(scope="module")
def as_duas(capitel_pelo_medio):
    saida = []
    for medio in (False, True):
        proj, ed, cob = lisa(cap=1.2)
        if medio:
            capitel_pelo_medio(proj, ed)
        saida.append(lpr.processar_pavimento(proj, ed, cob.id).lajes[cob.lajes[0].id])
    return saida


def _as_a_mao(md, fck, fyk, d):
    """cm²/m; md em kN·m/m, d em m, resistências em MPa (γc = 1,4 e γs = 1,15)."""
    mu = md / (0.85 * fck / 1.4 * 1000.0 * d ** 2)
    return md / (fyk / 1.15 * 1000.0 * (1.0 + math.sqrt(1.0 - 2.0 * mu)) / 2.0 * d) * 1e4


@pytest.mark.parametrize("d", ["x", "y"])
def test_faixas_cobrem_o_capitel_com_o_pico_de_cada_uma(as_duas, d):
    faixas, medio = as_duas
    reg, r = faixas.nervurada.regioes[0], faixas.nervurada.regioes[0].direcoes[d]
    antes = medio.nervurada.regioes[0].direcoes[d]
    ns = r.negativos_pilar
    assert r.negativo is None and len(ns) >= 2 and antes.negativo is not None and not antes.negativos_pilar
    m = reg.caixa_macica
    t0, t1 = (m[1], m[3]) if d == "x" else (m[0], m[2])
    assert ns[0].faixa[0] == pytest.approx(t0) and ns[-1].faixa[1] == pytest.approx(t1)
    assert all(a.faixa[1] == pytest.approx(b.faixa[0]) for a, b in zip(ns, ns[1:]))                 # sem vão entre elas
    assert max(n.m_neg for n in ns) > antes.m_neg                                                  # o pico que a média escondia
    assert len({n.de for n in ns}) == 1                                                            # as pontas alinhadas
    for n in ns:
        c = n.negativo
        if r.as_nervura_face <= c.as_calc - 1e-9:                                                  # o pico governa, e não a nervura
            assert c.as_calc == pytest.approx(_as_a_mao(n.m_neg, FCK, FYK, c.d), rel=0.002)
        assert c.as_efetiva >= c.as_necessaria - 1e-9


def test_memoria_lista_as_faixas(as_duas):
    assert ["negativo em faixas" in mem.texto(mem.memoria_laje(lp)) for lp in as_duas] == [True, False]


def test_planta_vale_para_o_dxf(tmp_path):
    """O nome do pilar deslocado (a faixa mais estreita que ele) continua um texto válido no DXF."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import dxf_documento as dx
    proj, ed, _cob = lisa(cap=1.2)
    for k, doc in enumerate(ld.documentos(proj, ed)[0]):
        dx.exportar(doc, tmp_path / f"{k}.dxf")
    assert (tmp_path / "1.dxf").exists()


def test_m_da_faixa_e_o_pico_mesmo_com_a_armadura_minima(monkeypatch):
    """Linhas com o mesmo arranjo mínimo: o m− da faixa é o maior delas (5, 26 e 9 kN·m/m), e não o da primeira."""
    from estructo.lajes import dimensionamento as dm
    par = dm.ParametrosLaje(30.0, 0.025)
    painel = SimpleNamespace(h=0.30, faces=lambda d: (0.1, 9.9), eixos=lambda d: (0.0, 10.0), lados_da_direcao=lambda d: ("a", "b"),
                             apoios={k: SimpleNamespace(b=0.2, cobrimento=0.025) for k in "ab"})
    picos = [fx.Faixa("x", 4.5 + 0.5 * k, 0.5, m) for k, m in enumerate((5.0, 26.0, 9.0))]
    r = SimpleNamespace(direcao="x", encosta=False, as_nervura_face=0.0, md_nervura_face=0.0, zona=(3.0, 7.0))
    cx = (4.0, 4.25, 6.0, 5.75)
    f, = nv.negativo_em_faixas(r, painel, cx, cx, picos, par, "P1", 0.0)
    assert f.m_neg == f.negativo.md == 26.0 and f.faixa == pytest.approx((4.25, 5.75)) and len(f.linhas) == 3
    assert f.negativo.as_calc == pytest.approx(_as_a_mao(26.0, 30.0, 500.0, f.negativo.d), rel=0.001) and f.negativo.as_min > f.negativo.as_calc


def test_relatorio_de_lajes_traz_as_faixas(as_duas):
    from estructo import resumos_lajes_contencoes as rl
    faixas, medio = as_duas
    n = sum(len(r.negativos_pilar) for r in faixas.nervurada.regioes[0].direcoes.values())
    linhas = [[a.rotulo for a in rl.resumo_da_laje(lp, "p").armaduras if "negativo em" in a.rotulo] for lp in as_duas]
    assert len(linhas[0]) == n >= 4 and len(linhas[1]) == 2
