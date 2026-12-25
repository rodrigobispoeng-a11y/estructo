"""VI.11e3o1 (D-2640): a nervura da bidirecional junto da viga é a faixa maciça b × h até a primeira cubeta, como o TQS V25.

Oráculo: faixas positivas «nervura retangular» dos FOR0003.FAP (Piso 1) de dois modelos-padrão, b (cm) e As (cm²):
- EST-OP-LAJES: 37,2 cm e 1,674 cm² nas 24 faixas de borda das seis lajes;
- EST-OP-GEOMETRIA-2 (laje lisa com capitéis): 21,5 cm e 0,968 cm² em x; 16,75 cm e 0,754 cm² em y.
À mão: ρmín = 0,15 % (C30) × b × 30 cm. A largura média sai da fôrma: nervura de 12,55 cm embaixo e 19,55 em cima (média 16,05); 1ª cubeta
de 48,45 cm com centro em 0,6715 m e face da viga em 0,075 m: 0,6715 − 0,24225 − 0,075 = 0,35425 m embaixo; na média, mais (16,05 − 12,55)/2
= 1,75 cm: 37,2 cm.
"""
from __future__ import annotations

import math
from collections import Counter

import pytest

import tools.obra_padrao_lajes_tqs as op
from estructo.lajes import armadura_grelha as ag
from estructo.lajes import dimensionamento as dm
from estructo.lajes import memoria_memorial as mm
from estructo.lajes import nervurada as nv
from estructo.lajes import processamento as pl
from estructo.lajes import trelicada as tl
from estructo.modelo import Criterio
from estructo.vigas import processamento as vp
from tests.test_fatia_laje_nervurada import caso


def _lajes(proj):
    ed = proj.edificios[0]
    return {lp.nome: lp for lp in pl.processar_pavimento(proj, ed, ed.pavimentos[1].id).lajes.values()}


@pytest.fixture(scope="module")
def lajes():
    return _lajes(op.projeto_lajes())


def _bordas(lp):
    return [(d, n) for d in "xy" for n in lp.nervurada.nervuras[d] if n.eixo is not None]


def test_as_24_faixas_do_modelo_de_lajes_como_o_fap(lajes):
    achadas = [(lp, d, n) for lp in lajes.values() for d, n in _bordas(lp)]
    assert len(achadas) == 24 and Counter(lp.nome for lp, _d, _n in achadas) == dict.fromkeys(lajes, 4)
    for lp, _d, n in achadas:
        assert n.faixa * 100 == pytest.approx(37.2, abs=0.05) and n.b_barras == pytest.approx(0.35425, abs=1e-4)
        assert n.as_necessaria == pytest.approx(1.674, rel=0.002) and n.arranjo.area >= n.as_necessaria
        assert n.ok and not n.estribos, lp.nome


def test_laje_lisa_com_capiteis_como_o_fap(monkeypatch):
    from tools.obra_padrao_geo_tqs import projeto_geometria
    # o negativo das bordas não cabe com os critérios padrão e pararia a laje (o mesmo do `cisalhamento_lajes_tqs.py`)
    negativo = tl.negativo
    monkeypatch.setattr(tl, "negativo", lambda painel, lado, d, m, *r, **k: negativo(painel, lado, d, min(m, 1.0), *r, **k))
    achadas = _bordas(_lajes(projeto_geometria())["L1"])
    assert [d for d, _n in achadas] == ["x", "x", "y", "y"]
    for d, n in achadas:
        b, as_ = {"x": (21.5, 0.968), "y": (16.75, 0.754)}[d]
        assert n.faixa * 100 == pytest.approx(b, abs=0.05) and n.as_min == pytest.approx(as_, rel=0.002)


def test_barras_dentro_do_concreto_macico(lajes):
    """L1, y de baixo: maciço de 0,075 a 0,42925 m; com 2,5 cm de cobrimento as barras ø 8 ficam de 0,104 a 0,40025, a 8 cm ou mais."""
    lp = lajes["L1"]
    (n,) = [n for d, n in _bordas(lp) if d == "x" and n.coord < 1]
    faixa = next(f for p in lp.armacao.posicoes if p.face == dm.INFERIOR and p.direcao == "x" and not p.por_nervura
                 for f in p.faixas if f.inicio[1] < 1)
    assert faixa.quantidade == n.arranjo.n
    assert 0.104 - 1e-6 <= faixa.inicio[1] < faixa.fim[1] <= 0.40025 + 1e-6
    assert (faixa.fim[1] - faixa.inicio[1]) / (faixa.quantidade - 1) >= 0.08


def test_barras_de_lajes_vizinhas_nao_ficam_na_mesma_linha(lajes):
    """L1 e L2 têm a faixa de baixo na mesma altura: a barra desenhada é uma em cada linha, a um espaçamento, e é uma das barras."""
    linhas = [next((f.eixo[0][1], f.inicio[1], p.espacamento) for p in lajes[nome].armacao.posicoes
                   if p.face == dm.INFERIOR and p.direcao == "x" and not p.por_nervura for f in p.faixas if f.inicio[1] < 1)
              for nome in ("L1", "L2")]
    (y1, t1, s1), (y2, _t2, _s2) = linhas
    assert abs(y1 - y2) == pytest.approx(s1) and (y1 - t1) / s1 == pytest.approx(round((y1 - t1) / s1))


@pytest.mark.usefixtures("nervuras_sem_faixas_antes_d2641")
def test_so_a_nervura_da_borda_muda():
    com, sem = (_lajes(p)["L1"] for p in (op.projeto_lajes(), _sem_a_regra(op.projeto_lajes())))
    assert not _bordas(sem)
    for d in "xy":
        dentro, antes = com.nervurada.nervuras[d][1:-1], sem.nervurada.nervuras[d][1:-1]
        assert [(n.coord, n.md, n.as_necessaria, n.arranjo) for n in dentro] == [(n.coord, n.md, n.as_necessaria, n.arranjo) for n in antes]
        for n, a in zip(com.nervurada.nervuras[d][::9], sem.nervurada.nervuras[d][::9]):
            assert (n.md, n.v, n.largura) == (a.md, a.v, a.largura) and n.eixo == a.coord


@pytest.mark.usefixtures("negativo_do_lado_antes_d2643")
def test_negativo_nao_muda():
    """A faixa junto da viga só troca o aço de baixo: as posições de cima são as mesmas sem a regra, sem barras a mais nela."""
    def de_cima(lps):
        return [(nome, p.papel, p.direcao, p.bitola, p.espacamento, len(p.faixas)) for nome, lp in sorted(lps.items()) if lp.armacao
                for p in lp.armacao.posicoes if p.papel.startswith("negativo")]
    assert de_cima(_lajes(op.projeto_lajes())) == de_cima(_lajes(_sem_a_regra(op.projeto_lajes())))


def _sem_a_regra(proj):
    from estructo.modelo import Criterio
    proj.criterios.append(Criterio("lajes_nervurada_borda_retangular", False, "edifício", proj.edificios[0].id))
    return proj


def test_quando_nao_ha_faixa_da_borda(lajes):
    """Nervura de dentro e viga a mais de um intereixo (fileira de cubetas retirada): a seção T."""
    from estructo.modelo.elementos import NervuraLaje
    proj = op.projeto_lajes()
    laje = next(x for x in proj.edificios[0].pavimentos[1].lajes if x.nome == "L1")
    n, painel = laje.nervura, lajes["L1"].painel
    assert nv.faixa_da_borda(n, painel, "x", 0.36675).b == pytest.approx(0.372, abs=5e-4)
    assert nv.faixa_da_borda(n, painel, "x", 0.97625) is None
    menor = min(v.centro[1] for v in n.vazios)
    sem_fileira = NervuraLaje(n.forma, n.capa, n.angulo, 0.0, [v for v in n.vazios if v.centro[1] > menor + 0.01])
    assert nv.faixa_da_borda(sem_fileira, painel, "x", 0.97625) is None


def test_sem_espaco_para_as_barras_fica_a_nervura_com_a_mesma_minima(monkeypatch):
    def nao_cabe(*_a, **_k):
        raise nv.ErroNervurada("barras a menos de 8 cm")
    monkeypatch.setattr(nv, "_faixa_macica", nao_cabe)
    lp = _lajes(op.projeto_lajes())["L1"]
    n = lp.nervurada.nervuras["x"][0]
    assert not n.faixa and n.as_min == pytest.approx(1.674, rel=0.002) and n.arranjo.area >= n.as_min


def test_flecha_conta_so_o_aco_que_existe():
    """A linha da grelha junto da viga pode ter largura tributária maior que a das barras: o aço dela é o das barras, n·π·ø²/4."""
    proj, ed, pav = caso()
    proc = vp.resolver_grelha(proj, ed, pav.id)
    res = pl.processar_pavimento(proj, ed, pav.id, proc=proc)
    lp = next(iter(res.lajes.values()))
    arm, _avisos = ag.armaduras_das_lajes(res, proc.snapshot)
    for d, n in _bordas(lp):
        k = "xy".index(d)
        barras = [b for b in proc.snapshot.barras if b.id in arm and b.tipo == "grelha_laje" and b.origem[0].motivo.startswith(f"malha_{d}")
                  and all(min(abs((q.x, q.y)[1 - k] - c) for c in (n.coord, n.eixo)) < 0.02
                          for q in (proc.snapshot.no(b.no_i), proc.snapshot.no(b.no_j)))]
        assert barras
        existe = n.arranjo.n * math.pi * (n.arranjo.phi / 1000) ** 2 / 4
        assert all(0 < arm[b.id].as_inf <= existe * (1 + 1e-9) for b in barras)


def test_memorial_separa_as_faixas_das_nervuras(lajes):
    m = mm.memoria_da_laje(lajes["L1"], "p", "Piso 1", {lp.laje_id: lp for lp in lajes.values()})
    titulos = [s.titulo for s in m.secoes]
    assert [t for t in titulos if t.startswith("Faixas maciças")] == [f"Faixas maciças em {d} (b = 37,2 cm, h = 30 cm)"
                                                                     for d in lajes["L1"].nervurada.ordem]


def _x_das_barras_em_y(lp, y):
    """x (m) das barras de baixo em y que passam pela linha y."""
    return sorted(f.inicio[0] + i / max(f.quantidade - 1, 1) * (f.fim[0] - f.inicio[0])
                  for p in lp.armacao.posicoes if p.face == dm.INFERIOR and p.direcao == "y" for f in p.faixas
                  if min(f.eixo[0][1], f.eixo[-1][1]) < y < max(f.eixo[0][1], f.eixo[-1][1]) for i in range(f.quantidade))


@pytest.mark.parametrize("x0, x1, y1, de, ate, md", [(5.1, 5.9, 8.0, 8.025, None, 10.16), (5.45, 6.0, 7.6, None, None, 14.33)])
def test_furo_junto_da_viga_nao_perde_a_faixa(monkeypatch, x0, x1, y1, de, ate, md):
    """Furo que tira também a cubeta ao lado: a linha maciça entre a faixa e a 1ª nervura (x = 5,67) é outra barra, e a faixa junto da viga
    guarda o comprimento e o momento dela (antes ficava uma barra de 45 cm). Momentos com a mesa da viga pelo meio da barra: a D-2734, que a
    corta no furo a 2,5 cm da face, muda a rigidez da viga e não é o que se confere aqui; a malha é a das células, a de antes da D-2934."""
    monkeypatch.setattr(op, "FURO_NERVURADA", (op.FURO_NERVURADA[0], [(x0, 7.0), (x1, 7.0), (x1, y1), (x0, y1)]))
    proj = op.projeto_lajes()
    proj.criterios += [Criterio(c, 0.0, "edifício", proj.edificios[0].id)
                       for c in ("portico_mesa_ate_o_furo", "grelha_nervurada_bi_particao_furos")]
    lp = _lajes(proj)["L5"]
    borda = [n for d, n in _bordas(lp) if d == "y" and n.coord < 6]
    assert any(n.pontas == (de and pytest.approx(de), ate) and n.md == pytest.approx(md, rel=0.01) for n in borda)
    assert any(n.faixa and abs(n.coord - 5.6715) < 0.002 for n in lp.nervurada.nervuras["y"])


@pytest.mark.parametrize("x0", [5.30, 5.42])
def test_furo_que_estreita_a_faixa_nao_sobrepoe_barras(monkeypatch, x0):
    monkeypatch.setattr(op, "FURO_NERVURADA", (op.FURO_NERVURADA[0], [(x0, 7.0), (6.0, 7.0), (6.0, 8.0), (x0, 8.0)]))
    xs = _x_das_barras_em_y(_lajes(op.projeto_lajes())["L5"], 6.8)
    assert min(b - a for a, b in zip(xs, xs[1:])) > 0.02 + 0.008


def test_viga_excentrica_a_face_real(lajes):
    """V de 40 cm com a face de dentro em 0,075 (12,5 cm para fora do eixo): 35,4 cm de maciço, e não os 22,9 cm até a face centrada."""
    from dataclasses import replace
    proj = op.projeto_lajes()
    n = next(x for x in proj.edificios[0].pavimentos[1].lajes if x.nome == "L1").nervura
    pa = lajes["L1"].painel
    larga = replace(pa, apoios={**pa.apoios, "y0": replace(pa.apoios["y0"], b=0.40)})
    viga = [(-0.1, -0.325), (5.1, -0.325), (5.1, 0.075), (-0.1, 0.075)]
    assert nv.faixa_da_borda(n, larga, "x", 0.36675, [viga]).b_barras == pytest.approx(0.35425, abs=1e-4)
    assert nv.faixa_da_borda(n, larga, "x", 0.36675).b_barras == pytest.approx(0.22925, abs=1e-4)


def test_estribo_da_faixa_segue_o_criterio_do_trecho():
    """V de 90 kN em 0,5 m a 10 kN em 2,5 m, VRd1 de 50: V passa até 1,5 m. «Do apoio...» começa na face (0,1 m); o outro, em 0,5 m."""
    perfil = [(0.5, 90.0), (2.5, 10.0), (4.5, 10.0)]
    for trecho, inicio in ((nv.TRECHO_V, 0.5), (nv.TRECHO_APOIO, 0.1)):
        n = nv.NervuraDim("x", 0.25, 0.4, 5.0, "ELU1", 90.0, 0.27, 1.0, 1.0, nv.Arranjo(4, 8.0), vrd1=50.0, faixa=0.35, b_barras=0.35)
        nv.estribos_da_faixa(n, 0.30, perfil, (0.1, 4.9), 0.025, 30.0, trecho=trecho)
        (e,) = n.estribos
        assert (e.inicio, e.fim) == (pytest.approx(inicio), pytest.approx(1.5))
