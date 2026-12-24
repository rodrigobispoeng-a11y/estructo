"""VI.11e3s (D-2644, D-2645): na laje lisa nervurada, o positivo da linha do pilar fica na faixa maciça dela e não nas nervuras vizinhas; o
capitel com a mínima inteira; as barras em x embaixo.

Oráculo: FOR0003.FAP do TQS V25 (Piso 1 do modelo-padrão EST-OP-GEOMETRIA-2), em kN·m = Mk (tf·m/m) × b × 1,4 × 9,80665, e contas à mão:
- linha do pilar x = 5,952, no apoio: 0,6236 · 0,449 · 13,729 = 3,84 kN·m; mínima 0,15 % · 44,9 · 30 = 2,02 cm²;
- nervuras em y: 0,80 · 19,271 = 15,417 kN·m; em x: 0,80 · 20,600 = 16,480 e 0,80 · 20,785 = 16,628;
- capitel: 0,15 % · 100 · 30 = 4,50 cm²/m."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from estructo.lajes import dimensionamento as dm
from estructo.lajes import nervurada as nv
from estructo.lajes import processamento as pl
from estructo.modelo import Criterio
from tools.obra_padrao_geo_tqs import projeto_geometria

# Md próprio de cada nervura no FAP, kN·m, em ordem de coordenada
EM_Y = [7.07, 6.22, 6.16, 7.07, 9.04, 11.90, 15.10, 17.80, 19.27, 19.13, 17.42, 14.69, 11.86, 9.69, 9.22, 10.35, 12.50, 15.52, 17.55, 17.78,
        16.17, 13.19, 9.84, 7.63, 6.29, 5.77, 6.09, 7.09]
EM_X = [7.68, 7.29, 7.55, 8.66, 10.84, 13.95, 17.48, 20.60, 22.45, 22.53, 20.79, 17.67, 14.00, 11.04, 9.03, 7.92, 7.53, 7.66]


def _lisa(**criterios):
    proj = projeto_geometria()
    ed = proj.edificios[0]
    # os padrões do app, que o conftest volta aos de antes da D-2463
    criterios = {"lajes_altura_util_camadas_tqs": True, "lajes_minima_md_min_tqs": True, **criterios}
    proj.criterios += [Criterio(k, v, "edifício", ed.id) for k, v in criterios.items()]
    return next(lp for lp in pl.processar_pavimento(proj, ed, ed.pavimentos[1].id).lajes.values() if lp.nome == "L1")


@pytest.fixture(scope="module")
def lisa():
    lp = _lisa()
    assert lp.erro is None
    return lp


def _nervuras(lp, d):
    return [n for n in lp.nervurada.nervuras[d] if not n.faixa]


def _tiras(lp):
    return {(d, round(n.coord, 2)): n for d in "xy" for n in lp.nervurada.nervuras[d] if n.tira_do_pilar}


def test_momento_de_cada_nervura_como_o_fap(lisa):
    """Inclui a y = 11,743 (17,55), que passa no pilar girado: o maior por metro está no trecho estreito dele e dava 14,13 kN·m."""
    assert [n.md_proprio for n in _nervuras(lisa, "y")] == pytest.approx(EM_Y, rel=0.015)
    assert [n.md_proprio for n in _nervuras(lisa, "x")] == pytest.approx(EM_X, rel=0.015)


def test_faixas_de_nervuras_como_o_fap(lisa):
    assert {round(n.md, 6) for n in _nervuras(lisa, "y")} == {round(_nervuras(lisa, "y")[0].md, 6)}
    assert _nervuras(lisa, "y")[0].md == pytest.approx(15.417, rel=0.01)
    em_x = _nervuras(lisa, "x")
    assert [n.md for n in em_x] == pytest.approx([16.480] * 8 + [22.489] * 2 + [16.628] * 8, rel=0.01)
    # o aço da faixa, cm² por nervura
    assert _nervuras(lisa, "y")[0].as_necessaria == pytest.approx(1.4055, rel=0.02)
    assert [n.as_necessaria for n in em_x] == pytest.approx([1.4467] * 8 + [2.0050] * 2 + [1.4598] * 8, rel=0.02)


def test_linha_do_pilar_junto_dos_apoios_com_as_barras_dela(lisa):
    tiras = _tiras(lisa)
    assert set(tiras) == {("y", 5.95), ("y", 12.05), ("x", 0.51), ("x", 11.49)}
    assert tiras["y", 5.95].md == pytest.approx(3.84, rel=0.025)
    for n in tiras.values():
        assert n.as_necessaria == pytest.approx(2.0205, rel=0.001) and n.arranjo.area >= n.as_necessaria
    # do apoio até a primeira cubeta (FAP: até 82,0 cm do eixo; a barra para um cobrimento antes da cubeta, em 0,88 m)
    assert tiras["y", 5.95].pontas == (None, pytest.approx(0.851, abs=0.01))


def test_capitel_com_a_minima_inteira_e_o_momento_da_tira(lisa):
    for r in lisa.nervurada.regioes:
        for x in r.direcoes.values():
            assert x.as_necessaria == pytest.approx(4.50, rel=1e-3) and x.as_efetiva >= 4.50 - 1e-9
    # em x o maior está na linha y = 6,609, entre o capitel e a cubeta: 0,7239 tf·m/m · 13,729 = 9,94 kN·m/m
    assert lisa.nervurada.regioes[0].direcoes["x"].m_pos == pytest.approx(9.94, rel=0.015)


def test_nenhum_momento_se_perde(lisa):
    """Cada linha da grelha com momento positivo está numa nervura, numa tira com barras próprias ou na região do capitel."""
    for d in "xy":
        donas = [(n.coord, n.md_proprio if not n.tira_do_pilar else n.md) for n in lisa.nervurada.nervuras[d]
                 if not n.faixa or n.tira_do_pilar]
        for f in lisa.momentos.faixas[d]:
            if f.m_linha < 0.05 or f.coord < 0.4 or f.coord > lisa.nervurada.nervuras[d][-1].coord - 0.05:
                continue
            na_linha = [m for c, m in donas if abs(c - f.coord) < 0.02]
            na_regiao = [r.direcoes[d].m_pos * 0.449 for r in lisa.nervurada.regioes]
            assert max(na_linha + na_regiao) >= f.m_linha * 0.999, (d, f.coord)


def test_barras_da_tira_no_desenho(lisa):
    pos = nv.armar_positivos(lisa.nervurada, 0.025)
    da_tira = [(q, f) for q in pos for f in q.faixas if q.direcao == "y" and not q.por_nervura and abs(f.eixo[0][0] - 5.9525) < 0.3]
    assert len(da_tira) == 1
    q, f = da_tira[0]
    assert f.quantidade * dm.area_barra(q.bitola) >= 2.02
    assert max(p[1] for p in f.eixo) == pytest.approx(0.851, abs=0.01)


def test_criterio_desligado_soma_nas_vizinhas():
    antes = _lisa(lajes_nervurada_linha_do_pilar_tqs=False)
    por_y = {round(n.coord, 2): n.md_proprio for n in _nervuras(antes, "y")}
    # metade de 3,92 kN·m em cada vizinha
    assert por_y[5.65] == pytest.approx(19.44 + 1.96, rel=0.005) and por_y[6.26] == pytest.approx(19.30 + 1.96, rel=0.005)


def test_altura_util_por_direcao(lisa):
    """D-2645: x embaixo, d = 30 − 2,5 − φ/2; y em cima, sobre a maior das barras de x, com pelo menos 1 cm (a folga do TQS)."""
    nd = lisa.nervurada
    assert nd.ordem == ("x", "y") and lisa.painel.direcao_principal == "y"
    phi_x = max(n.arranjo.phi for n in _nervuras(lisa, "x"))
    for n in _nervuras(lisa, "x"):
        assert n.d == pytest.approx(0.275 - n.arranjo.phi / 2000, abs=1e-6)
    for n in _nervuras(lisa, "y"):
        assert n.d == pytest.approx(0.275 - max(phi_x, 10.0) / 1000 - n.arranjo.phi / 2000, abs=1e-6)
    antes = _lisa(lajes_altura_util_camadas_tqs=False)
    assert antes.nervurada.ordem == ("y", "x")


def test_minima_da_regiao_acompanha_o_criterio_das_macicas():
    """À mão, h = 30, fck 30: 0,15 % · 3000 = 4,50 cm²/m; desligado, 0,67 · 4,50 = 3,015."""
    for ligado, esperado in ((True, 4.50), (False, 3.015)):
        par = dm.ParametrosLaje(fck=30.0, cobrimento=0.025, minima_md_min_tqs=ligado)
        r = nv.dimensionar_direcao_macico("x", 5.0, 0.0, 0.0, 0.30, 0.27, 2.0, 2.0, par)
        assert r.as_min == pytest.approx(esperado, rel=1e-3)
        assert r.as_efetiva >= esperado - 1e-9


def test_caixa_dentro_da_regiao():
    assert nv._caixa_dentro((1.0, 1.0, 2.0, 2.0), (0.995, 1.005, 2.0, 2.0))
    assert not nv._caixa_dentro((1.0, 1.0, 2.0, 2.0), (1.0, 1.0, 1.9, 2.0))
    laje = SimpleNamespace(capiteis=[], vazios=[], angulo=0.0)
    assert nv.caixas_das_regioes(laje, None, "x") == []


def test_planta_chamadas_da_tira_sem_encostar(lisa):
    """As barras curtas das duas direções se cruzam no espaço de uma cubeta: a chamada de cada uma fica ao lado, numa linha, sem tocar nenhum
    outro texto de barra, e a faixa não leva a largura «(38)»."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import ferro_desenho as fd
    ed = projeto_geometria().edificios[0]
    doc = ld.documento(ed, ed.pavimentos[1], [lisa], dm.INFERIOR)
    ferros = [o.ferro for o in doc.objetos if o.ferro is not None]
    da_tira = [f for f in ferros if getattr(f, "chamada_externa", None) is not None]
    assert len(da_tira) == 4                       # P2 e P11, nas duas direções
    caixas = [(f, t.texto, ld._caixa_do_texto(t, 0.05)) for f in ferros for t in fd.representacao(f, 50, fd.FORMATO_LAJE).textos]
    for f, texto, a in caixas:
        if any(f is g for g in da_tira):
            assert not texto.startswith("(")
            assert not [u for g, u, b in caixas if g is not f and ld._caixas_se_tocam(a, b)], texto
            # nem a linha da distribuição da barra da outra direção
            assert not [g for g in da_tira if g is not f and ld._segmento_corta_caixa(tuple(g.faixa[0]), tuple(g.faixa[1]), a)], texto
    # a linha da distribuição da barra em x na ponta esquerda dela: à direita da barra em y fica o título do pilar (P11)
    em_x = [f for f in da_tira if f.faixa[0][0] == f.faixa[1][0]]
    assert len(em_x) == 2
    for f in em_x:
        xs = [q[0] for q in f.pontos]
        assert f.faixa[0][0] == pytest.approx(min(xs) + 0.1 * (max(xs) - min(xs)), abs=1e-6)
