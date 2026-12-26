"""VI.11e3p (D-2618): na nervurada sem viga, a linha da grelha do pilar é uma tira maciça onde faltam cubetas, e o cortante dela não vai
para as nervuras vizinhas. Oráculos: contas à mão e o FOR0003.FAT do TQS no modelo-padrão de geometria especial."""
from __future__ import annotations

import pytest

from estructo.lajes import nervurada as nv
from estructo.lajes import processamento as pl
from tests.test_laje_nervurada_estribo_regiao_macica_d2613 import lisa  # noqa: F401  (a laje, processada uma vez)
from tools.obra_padrao_geo_tqs import projeto_geometria

# os oráculos são com as nervuras de antes da D-2641, como a `lisa`; assim cada teste passa também sozinho, em outro processo da suíte
pytestmark = pytest.mark.usefixtures("nervuras_sem_faixas_antes_d2641_modulo")


def _cubetas(sem=(), girar=False):
    """Fôrma retangular: vazios de 0,48 × 0,68 a cada 0,60 (x) e 0,80 (y), 6 × 5, a partir de (0,16; 0,16)."""
    cs = [(0.16 + 0.6 * i, 0.16 + 0.8 * j, 0.64 + 0.6 * i, 0.84 + 0.8 * j) for i in range(6) for j in range(5) if (i, j) not in sem]
    return [(b, a, d, c) for a, b, c, d in cs] if girar else cs


@pytest.mark.parametrize("d,girar", [("x", False), ("y", True)])
def test_onde_faltam_cubetas(d, girar):
    """Linha no meio da 3ª fileira (y de 1,76 a 2,44). Sem as cubetas 2 e 3 (x de 1,36 a 2,44): maciço da face da cubeta 1, 1,24, à da
    cubeta 4, 2,56. Sem a 0: da viga, 0,10, até 0,76. Com todas, só nervuras de 0,12: nada. Em y, os eixos trocados."""
    def f(sem):
        return nv.trechos_sem_cubeta(_cubetas(sem, girar), d, 1.80, 2.40, (0.10, 3.70), 0.60)
    assert f(()) == []
    assert f({(2, 2), (3, 2)}) == [(pytest.approx(1.24), pytest.approx(2.56))]
    assert f({(0, 2)}) == [(0.10, pytest.approx(0.76))]
    assert f({(2, 1), (2, 3)}) == []                    # a cubeta que falta é de outra fileira
    # um furo no maciço conta como cubeta: sobram 0,36 e 0,56 m, menos que o intereixo
    furo = (1.6, 1.9, 2.0, 2.3) if not girar else (1.9, 1.6, 2.3, 2.0)
    assert nv.trechos_sem_cubeta([*_cubetas({(2, 2), (3, 2)}, girar), furo], d, 1.80, 2.40, (0.10, 3.70), 0.60) == []


def test_perfil_da_tira_e_o_que_segue_para_as_nervuras():
    """V de 10 a 30 kN em 0 a 2 m, maciço de 1 a 2: no limite, 20 kN dos dois lados, sem rampa entre estações."""
    dentro, fora = nv.separar_perfil([(0.0, 10.0), (2.0, 30.0)], [(1.0, 3.0)])
    assert [v for _u, v in dentro] == [0.0, 0.0, pytest.approx(20.0, abs=1e-3), 30.0]
    assert [v for _u, v in fora] == [10.0, pytest.approx(20.0, abs=1e-3), 0.0, 0.0]
    assert nv.separar_perfil([(0.0, 10.0)], []) == ([], [(0.0, 10.0)])


def test_sem_barra_nao_ha_cortante(lisa):  # noqa: F811
    """A linha em x = 5,952 tem barras de 0,117 a 0,819 e de 5,086 em diante: entre elas o V é zero. Antes, a interpolação entre as duas
    pontas (13 e 22 kN) punha até 11 kN em cada nervura vizinha, e o VSd da y = 5,648 dava 37,0 kN, contra 25,8 do TQS."""
    perfil = next(p for t, p in lisa[2]["y"].items() if abs(t - 5.9525) < 1e-3)
    assert [v for u, v in perfil if 0.8193 < u < 5.0857] == [0.0, 0.0]
    n = next(n for n in lisa[0].nervuras["y"] if abs(n.coord - 5.648) < 0.01)
    assert max(e.vsd for e in n.estribos if 4.4 < min(e.inicio, e.fim) < 5.1) == pytest.approx(25.80, rel=0.015)


# FOR0003.FAT: as faixas das nervuras ao lado das linhas dos pilares (direção, linha, de, até, VSd), m e kN
VIZINHAS = [("x", 5.086, 5.038, 5.343, 29.94), ("x", 5.086, 6.562, 6.867, 53.45), ("x", 5.086, 7.171, 7.476, 35.99),
            ("x", 5.086, 10.524, 10.829, 27.75), ("x", 5.086, 11.133, 11.438, 42.68), ("x", 5.086, 11.743, 12.352, 42.77),
            ("x", 6.914, 6.257, 6.867, 27.87), ("x", 6.914, 7.171, 7.476, 48.71), ("x", 6.914, 10.524, 10.829, 45.55),
            ("x", 6.914, 11.133, 11.743, 27.97), ("x", 6.305, 6.947, 7.171, 30.93), ("x", 11.181, 12.047, 12.352, 32.85),
            ("y", 5.038, 6.609, 7.524, 29.79), ("y", 5.648, 0.514, 0.819, 26.65), ("y", 6.257, 0.0, 0.182, 70.98),
            ("y", 6.257, 0.514, 0.819, 49.13), ("y", 11.743, 11.181, 12.0, 133.78), ("y", 12.352, 11.818, 12.0, 32.29)]


@pytest.mark.parametrize("d,linha,de,ate,vsd", VIZINHAS)
def test_vizinhas_do_pilar_como_o_fat(lisa, d, linha, de, ate, vsd):  # noqa: F811
    """VSd dos estribos a até 1,5 % do TQS, e o trecho dele nem um décimo de metro maior de cada lado."""
    n = next(n for n in lisa[0].nervuras[d] if abs(n.coord - linha) < 0.01 and not n.faixa)
    e = next(e for e in n.estribos if min(e.inicio, e.fim) < ate - 0.02 and max(e.inicio, e.fim) > de + 0.02)
    a, b = sorted((e.inicio, e.fim))
    assert e.vsd == pytest.approx(vsd, rel=0.015) and a > de - 0.10 and b < ate + 0.10


def test_tiras_como_o_tqs(lisa):  # noqa: F811
    """O TQS verifica a linha com a seção de 44,9 × 30 cm e só lista a de x = 5,952, de 0,182 a 0,514 m: 74,5 kN. As de 53 a 66 kN ele não
    lista. VRd1 à mão, em y: d = 0,30 − 0,025 − 0,010 (barra
    de 20 mm) = 0,265; τRd·k·1,2·b·d = 362 · 1,335 · 1,2 · 0,449 · 0,265 = 69,0 kN. Em x, sobre barras de 20 mm: d = 0,245; 362 · 1,355 · 1,2 ·
    0,449 · 0,245 = 64,8 kN."""
    nd = lisa[0]
    assert all(t.b == pytest.approx(0.449, abs=1e-3) for t in nd.tiras) and len(nd.tiras) == 13
    assert [(t.direcao, round(t.coord, 3)) for t in nd.tiras if not t.ok] == [("y", 5.952)]
    assert all(t.vrd1 == pytest.approx({"x": 64.8, "y": 69.0}[t.direcao], rel=0.003) for t in nd.tiras)
    v = {(t.direcao, round(t.coord, 2)): t.v for t in nd.tiras}
    # RSX do TQS, fora do capitel: 65,4 em x = 7,171; 59,3 em 10,829; 59,7 em 12,047; 32,5 em y = 6,609
    for chave, tqs in {("y", 7.17): 65.4, ("y", 10.83): 59.3, ("y", 12.05): 59.7, ("x", 6.61): 32.5}.items():
        assert v[chave] == pytest.approx(tqs, rel=0.015)
    (n,) = [n for d in "xy" for n in nd.nervuras[d] if n.tira_do_pilar]    # as outras faixas são as junto da viga (D-2640)
    (e,) = n.estribos
    assert (n.direcao, round(n.coord, 3)) == ("y", 5.952) and e.vsd == pytest.approx(74.49, rel=0.015)
    assert (e.inicio, e.fim) == (pytest.approx(0.182, abs=0.01), pytest.approx(0.514, abs=0.01)) and e.ok and n.ok
    assert n.pontas == (None, pytest.approx(0.882 - 0.025, abs=2e-3)) and n.arranjo.area >= n.as_min
    # a faixa dela não separa a das nervuras vizinhas nem entra como nervura nas regiões maciças
    assert [f.faixa > 0 and f.coords == [n.coord] for f in nd.faixas_estribos].count(True) == 1


def test_limites_da_tira():
    """Nervuras em 1,0 e 1,6 (alma 0,16): de 1,08 a 1,52 com a linha no meio. Linha em 1,2: meia largura 0,22, e a nervura de antes corta
    em 1,08. Com outra linha em 1,3, só até o meio, 1,25: o concreto não conta duas vezes. As de fora das nervuras não valem."""
    f = nv.limites_da_tira
    assert f(1.3, 1.0, 1.6, [], 0.16, 0.60) == (pytest.approx(1.08), pytest.approx(1.52))
    assert f(1.2, 1.0, 1.6, [], 0.16, 0.60) == (pytest.approx(1.08), pytest.approx(1.42))
    assert f(1.2, 1.0, 1.6, [1.3, 0.9, 1.7], 0.16, 0.60) == (pytest.approx(1.08), pytest.approx(1.25))
    assert f(1.3, 1.0, 1.6, [1.2], 0.16, 0.60) == (pytest.approx(1.25), pytest.approx(1.52))


def test_onde_ha_cubetas_metade_para_cada_vizinha(nervuras_sem_faixas_antes_d2641, monkeypatch):
    """D-503 mantida: sem trecho maciço, a linha em y = 5,391 (31,8 kN em x = 7,02) dá metade a cada vizinha. Na y = 5,086, com 16,2 kN
    dela: 16,2 + 15,9 = 32,1 kN > VRd1 = 23,1. A y = 5,391 é a única linha entre a 5,086 e a 5,695."""
    monkeypatch.setattr(nv, "trechos_sem_cubeta", lambda *a: [])
    negativo = nv.tl.negativo
    monkeypatch.setattr(nv.tl, "negativo", lambda p, l, d, m, *a, **k: negativo(p, l, d, min(m, 1.0), *a, **k))
    barras, das_barras, somas = {}, nv.cortantes_das_barras, []

    def cortantes_das_barras(proc, p, d, **k):
        lidas = das_barras(proc, p, d, **k)
        barras.setdefault(d, nv.perfil_cortante(lidas))
        return lidas
    monkeypatch.setattr(nv, "cortantes_das_barras", cortantes_das_barras)
    somar = nv.somar_perfis
    monkeypatch.setattr(nv, "somar_perfis", lambda ps, *a: somas.append((ps, somar(ps, *a))) or somas[-1][1])
    ed = (proj := projeto_geometria()).edificios[0]
    (lp,) = pl.processar_pavimento(proj, ed, ed.pavimentos[1].id).lajes.values()
    nd = lp.nervurada
    assert not nd.tiras and not any(n.tira_do_pilar for d in "xy" for n in nd.nervuras[d])

    def v(coord, u):
        p = next(p for t, p in barras["x"].items() if abs(t - coord) < 1e-3)
        return float(nv.np.interp(u, [q[0] for q in p], [q[1] for q in p]))
    assert (v(5.0857, 7.02), v(5.3905, 7.02)) == (pytest.approx(16.2, abs=0.1), pytest.approx(31.8, abs=0.1))
    total = next(r for ps, r in somas if len(ps) == 2 and ps[0][1] == next(p for t, p in barras["x"].items() if abs(t - 5.0857) < 1e-3))
    assert float(nv.np.interp(7.02, [q[0] for q in total], [q[1] for q in total])) == pytest.approx(16.2 + 31.8 / 2, abs=0.15)
    n = next(n for n in nd.nervuras["x"] if abs(n.coord - 5.086) < 0.01)
    assert any(min(e.inicio, e.fim) <= 7.02 <= max(e.inicio, e.fim) and e.vsd >= 32.0 for e in n.estribos)


def test_tira_nao_leva_negativo_de_faixa_da_unidirecional(lisa):  # noqa: F811
    """A tira em x = 5,952 encosta na viga de y = 0; o negativo ali é o das nervuras."""
    nd = lisa[0]
    (n,) = [n for n in nd.faixas_macicas("y") if n.tira_do_pilar]
    assert n.pontas[0] is None and n not in nd.faixas_no_apoio("y0")


def test_tira_sem_armadura_possivel_avisa(nervuras_sem_faixas_antes_d2641, monkeypatch):
    """Bitola fina: a tira que não cabe avisa e não atende, sem derrubar a laje."""
    def nao_cabe(*_a, **_k):
        raise nv.ErroNervurada("não cabe")
    monkeypatch.setattr(nv, "_arranjo_da_faixa", nao_cabe)
    negativo = nv.tl.negativo
    monkeypatch.setattr(nv.tl, "negativo", lambda p, l, d, m, *a, **k: negativo(p, l, d, min(m, 1.0), *a, **k))
    ed = (proj := projeto_geometria()).edificios[0]
    (lp,) = pl.processar_pavimento(proj, ed, ed.pavimentos[1].id).lajes.values()
    assert lp.erro is None and any("estribos não foram calculados" in a for a in lp.nervurada.avisos)
    assert [t.armada for t in lp.nervurada.tiras if not t.ok] == [False] and not lp.nervurada.ok
