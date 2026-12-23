"""CT.6 (D-2544): cada nervura transversal dos blocos com calha com a própria armadura, e a grelha com todas elas junto do
shaft. Edifício da CT.3/CT.4 (seis lajes de 5 × 5 m, blocos a cada 58 cm, nervura 9 × 13); shaft de 1 × 1 m no meio da L1.

À mão, a grelha: as sete nervuras ficam em 0,76 + 0,58 · i. A 1,34 e a 3,66 passam ao lado do shaft, de viga a viga. A 1,92 e a
3,08 encostam nas nervuras transversais dele (1,90 a 2,00 e 3,00 a 3,10, y de 1,545 a 3,415) e param nas vigotas
de y = 1,50 e 3,46. A 2,50 entra no shaft e para nas bordas, 2,00 e 3,00.
Flexão (17.2.2): retângulo 9 × 13, d' = cobrimento + 0,5 cm; x = d/0,8 · (1 − √(1 − 2·Md/(0,85·fcd·b·d²)));
As = Md/((d − 0,4·x)·fyd); duas barras por nervura. Com x > 0,45·d (14.6.4.3), a mesma conta com a mesa de 58 cm:
0,10 · 0,60 · 500 = 30 > (58 − 9)/2 = 24,5 cm de cada lado (14.6.2.2). M+ = 7,80 kN·m, C30, d = 10 cm: x = 0,72 cm e
As = 7,80/((0,10 − 0,0029) · 43,48) = 1,85 cm², 2 ø 12,5 (2,45).
"""
import math

import pytest

from estructo.analitico import combinacoes as cb_
from estructo.fundacoes.blocos import cargas as cb
from estructo.lajes import dimensionamento as dm
from estructo.lajes import processamento as pl
from estructo.lajes import trelicada as tl
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import enchimentos as en
from tests.test_calha_trelicada_ct3 import _edificio, _item

SHAFT = [(2.0, 2.0), (3.0, 2.0), (3.0, 3.0), (2.0, 3.0)]


@pytest.fixture(scope="module", params=[0.0, 90.0])
def com_shaft(request):
    proj, ed, pav, _l2 = _edificio(_item(), request.param)
    l1 = next(x for x in pav.lajes if x.nome == "L1")
    pav.aberturas.append(el.Abertura("A1", laje_id=l1.id, contorno=SHAFT))
    cm.Historico(proj).executar(en.distribuir_nas_lajes(ed, [l1.id], _item(), 0.04, request.param,
                                                        en.CriteriosDistribuicao()))
    res = pl.processar_pavimento(proj, ed, pav.id)
    lajes = {q.nome: q for q in res.lajes.values()}
    assert not any(q.erro for q in lajes.values())
    return res.grelha, lajes, ed.fck_do_pavimento(pav), 1 if request.param == 0.0 else 0


def _barras(proc, lp, k):
    """[(coordenada, início, fim, Md+, Md−)] das barras T de 13 cm da laje, com a envoltória de ELU somada aqui."""
    s = proc.snapshot
    secoes = {x.id for x in s.secoes if x.forma == "T_nervura" and abs(dict(x.dimensoes)["h"] - 0.13) < 1e-6}
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    saida = []
    for b in s.barras:
        if b.secao_id not in secoes or b.origem[0].elemento_id != lp.laje_id:
            continue
        p, q = ((n.x, n.y) for n in (s.no(b.no_i), s.no(b.no_j)))
        ms = [-sum(f * float(cb_.esforcos_na_estacao(s, proc.resultados[caso], e)[4]) for caso, f in c.parcelas)
              for e in cb_.estacoes(s, b.id) for c in elu]
        saida.append((round(p[1 - k], 3), min(p[k], q[k]), max(p[k], q[k]), max(0.0, *ms), max(0.0, *(-m for m in ms))))
    return saida


def test_a_grelha_tem_todas_as_nervuras_junto_do_shaft(com_shaft):
    proc, lajes, _fck, k = com_shaft
    trechos = {}
    for c, i, f, *_m in _barras(proc, lajes["L1"], k):
        lista = trechos.setdefault(c, [])
        lista.append((i, f))
    juntos = {}
    for c, lista in trechos.items():
        unidos = []
        for i, f in sorted(lista):
            if unidos and abs(unidos[-1][1] - i) < 1e-3:
                unidos[-1][1] = f
            else:
                unidos.append([i, f])
        juntos[c] = unidos
    assert set(juntos) == {0.76, 1.34, 1.92, 2.5, 3.08, 3.66, 4.24}
    for c in (0.76, 1.34, 3.66, 4.24):
        assert juntos[c] == [pytest.approx([0.0, 5.0])]
    # vigotas dos dois lados do shaft: em x, y = 1,50 e 3,46; em y, a fileira começa 4 cm adiante (1,54 e 3,50)
    v0, v1 = (1.5, 3.46) if k == 1 else (1.54, 3.5)
    for c in (1.92, 3.08):
        assert juntos[c] == [pytest.approx([0.0, v0], abs=0.011), pytest.approx([v1, 5.0], abs=0.011)]
    assert juntos[2.5] == [pytest.approx([0.0, 2.0]), pytest.approx([3.0, 5.0])]


def test_cada_nervura_com_o_proprio_momento(com_shaft):
    proc, lajes, fck, k = com_shaft
    for nome in ("L1", "L4"):
        lp = lajes[nome]
        barras = _barras(proc, lp, k)
        d = 0.13 - lp.dimensionamento.parametros.cobrimento - 0.005
        fcd, fyd = fck / 1.4 * 1000, 500 / 1.15 * 0.1
        assert len(lp.nervuras_do_bloco) >= 7
        for n in lp.nervuras_do_bloco:
            md = max(m for c, i, f, m, _neg in barras if abs(c - n.coord) < 0.01 and n.inicio < (i + f) / 2 < n.fim)
            a = n.armadura
            assert a.md_pos == pytest.approx(md, abs=1e-9)
            mu = 2 * md / (0.85 * fcd * 0.09 * d * d)
            x = d / 0.8 * (1 - math.sqrt(1 - mu)) if mu < 1 else d
            if x > 0.45 * d:                             # 14.6.4.3: além do limite do retângulo, a seção T (mesa de até 58 × 4)
                # 14.6.2.2: bf = bw + 2 · 0,1·a, a = 0,60·ℓ; no trecho cortado pelo shaft a mesa é mais estreita que 58
                bf = min(0.58, 0.09 + 2 * 0.1 * 0.6 * (n.fim - n.inicio))
                x = d / 0.8 * (1 - math.sqrt(1 - 2 * md / (0.85 * fcd * bf * d * d)))
                assert 0.8 * x < 0.04                    # a mesa sozinha resolve
                assert not any("dupla" in t for t in a.avisos)
            as_calc = md / ((d - 0.4 * x) * fyd)
            if as_calc > 0.2:                            # acima da mínima
                assert a.as_inf == pytest.approx(as_calc, rel=0.01)
            assert 2 * math.pi * (a.phi_inf / 10) ** 2 / 4 >= a.as_inf - 1e-9


def test_so_as_nervuras_ao_lado_do_shaft_engrossam(com_shaft):
    _proc, lajes, _fck, k = com_shaft
    bitolas = {}
    for n in lajes["L1"].nervuras_do_bloco:
        bitolas[n.coord] = max(bitolas.get(n.coord, 0.0), n.armadura.phi_inf)
    # CT.9: com as tiras maciças na grelha, a nervura cortada pelo shaft (2,50) também engrossa e as duas ao lado dele aliviam
    assert bitolas == {0.76: 8.0, 1.92: 8.0, 3.08: 8.0, 4.24: 8.0, 1.34: 10.0, 2.5: 10.0, 3.66: 10.0}
    assert {n.armadura.phi_inf for n in lajes["L4"].nervuras_do_bloco} == {8.0}


def test_as_barras_do_desenho_sao_as_da_nervura(com_shaft):
    _proc, lajes, _fck, k = com_shaft
    for lp in lajes.values():
        vistas = set()
        for q in lp.transversais:
            if q.face != dm.INFERIOR:
                continue
            for f in q.faixas:
                meio = (f.eixo[0][k] + f.eixo[1][k]) / 2
                for j in range(f.quantidade):
                    c = f.inicio[1 - k] + (f.fim[1 - k] - f.inicio[1 - k]) * j / max(f.quantidade - 1, 1)
                    (n,) = [n for n in lp.nervuras_do_bloco if abs(n.coord - c) < 0.01 and n.inicio < meio < n.fim]
                    assert q.bitola == n.armadura.phi_inf
                    assert id(n) not in vistas
                    vistas.add(id(n))
        assert len(vistas) == len(lp.nervuras_do_bloco)


def test_barra_de_cima_pelo_momento_do_proprio_apoio(com_shaft):
    """A barra sobre a viga comum resiste ao maior M− das duas lajes naquela nervura; a de borda, ao da borda."""
    proc, lajes, fck, k = com_shaft
    d = 0.13 - lajes["L1"].dimensionamento.parametros.cobrimento - 0.005
    fcd, fyd = fck / 1.4 * 1000, 500 / 1.15 * 0.1
    achadas = set()
    for lp in lajes.values():
        todas = [b for q in lajes.values() for b in _barras(proc, q, k)]
        for q in lp.transversais:
            if q.face != dm.SUPERIOR:
                continue
            for f in q.faixas:
                a, b = f.eixo[0][k], f.eixo[1][k]
                for j in range(f.quantidade):
                    c = f.inicio[1 - k] + (f.fim[1 - k] - f.inicio[1 - k]) * j / max(f.quantidade - 1, 1)
                    md = max((neg for cc, i, ff, _p, neg in todas if abs(cc - c) < 0.01 and i > a - 0.05 and ff < b + 0.05),
                             default=0.0)
                    x = d / 0.8 * (1 - math.sqrt(1 - 2 * md / (0.85 * fcd * 0.09 * d * d)))
                    assert 2 * math.pi * (q.bitola / 10) ** 2 / 4 >= md / ((d - 0.4 * x) * fyd) - 1e-6
                    achadas.add((q.papel, q.bitola))
    assert {p for p, _b in achadas} == {dm.NEGATIVA_CONTINUIDADE, dm.NEGATIVA_BORDA}
    assert (dm.NEGATIVA_BORDA, 8.0) not in achadas              # o M− da viga comum não engrossa a barra de borda


def test_nervuras_da_calha_a_mao():
    """Vigotas em x a cada 0,5 m; buraco de x 1,3 a 2,0 na fileira de y 1,5 a 2,0; nervura do shaft de x 1,9 a 2,0 e y 1,55 a
    3,4. A nervura de 1,34 segue inteira e toma o lugar da transversal do maciço na faixa dela; a de 1,92 para nas vigotas de
    1,5 e 3,5; a de 2,5 não é tocada; o travamento de 20 cm não é nervura da calha."""
    trav = [(1.34, 0.09, None), (1.92, 0.09, None), (2.5, 0.09, None), (0.4, 0.20, None)]
    m = {"buraco": (1.3, 2.0, 1.5, 2.0), "limite": (1.385, 1.915),
         "transversais": [(1.385, 0.17, (1.5, 2.0)), (1.65, 0.36, (1.5, 2.0)), (1.915, 0.17, (1.5, 2.0))]}
    nerv, transv = tl.nervuras_da_calha(trav, [m], [[(1.9, 1.55), (2.0, 1.55), (2.0, 3.4), (1.9, 3.4)]], "x", 0.09,
                                        [0.5 * i for i in range(1, 10)])
    assert nerv == [(1.34, 0.09, None), (1.92, 0.09, (-math.inf, 1.5)), (1.92, 0.09, (3.5, math.inf)), (2.5, 0.09, None)]
    assert transv == [(1.65, 0.36, (1.5, 2.0)), (1.915, 0.17, (1.5, 2.0))]
    assert m["limite"] == (1.34, 1.915)


def test_planta_positiva_sem_barras_em_sequencia_na_mesma_linha():
    """CT.5: a barra da L4 não continua na linha de uma da L1 (todas as nervuras dela estão desenhadas); e as chamadas das
    barras do shaft correm ao longo delas, sem encostar em outro texto de ferro."""
    from estructo.aplicacoes import laje_desenho as ld
    proj, ed, pav, _l2 = _edificio(_item())
    l1 = next(x for x in pav.lajes if x.nome == "L1")
    pav.aberturas.append(el.Abertura("A1", laje_id=l1.id, contorno=SHAFT))
    cm.Historico(proj).executar(en.distribuir_nas_lajes(ed, [l1.id], _item(), 0.04, 0.0, en.CriteriosDistribuicao()))
    docs, _avisos = ld.documentos(proj, ed, pavimentos={pav.id})
    doc = next(d for d in docs if d.aplicacao.get("formato") == "montagem" and d.aplicacao.get("face") == dm.INFERIOR)
    obs = [o for o in doc.objetos if o.ferro is not None]
    retas = [ld._reta(o.ferro) for o in obs if o.ferro.por_nervura]
    assert len(retas) == 10 + 5
    for i, (a, b) in enumerate(retas):
        for c, d in retas[i + 1:]:
            if abs(a[0] - c[0]) < 0.02:
                vao = max(min(a[1], b[1]), min(c[1], d[1])) - min(max(a[1], b[1]), max(c[1], d[1]))
                assert vao > 0.25
    caixas = [(o.id, c) for o in obs for c in ld.caixas_dos_textos([o], 50)]
    for i, (oi, c) in enumerate(caixas):
        assert not [1 for oj, q in caixas[i + 1:] if oi != oj and ld._caixas_se_tocam(c, q)]


@pytest.mark.parametrize("y0, y1", [(0.8, 1.6), (0.08, 1.0)])
def test_shaft_perto_da_viga_sem_macico(y0, y1):
    """Sem fileira de blocos dos dois lados do buraco não há maciço (D-1413), e as nervuras que encostam na nervura do shaft
    também seguem na grelha até a viga do outro lado."""
    proj, ed, pav, _l2 = _edificio(_item())
    l1 = next(x for x in pav.lajes if x.nome == "L1")
    pav.aberturas.append(el.Abertura("A1", laje_id=l1.id, contorno=[(2.0, y0), (3.0, y0), (3.0, y1), (2.0, y1)]))
    cm.Historico(proj).executar(en.distribuir_nas_lajes(ed, [l1.id], _item(), 0.04, 0.0, en.CriteriosDistribuicao()))
    res = pl.processar_pavimento(proj, ed, pav.id)
    lp = res.lajes[l1.id]
    assert lp.erro is None
    barras = _barras(res.grelha, lp, 1)
    for c in (0.76, 1.34, 1.92, 2.5, 3.08, 3.66, 4.24):
        assert max(f for cc, _i, f, *_m in barras if cc == c) == pytest.approx(5.0)
    for n in lp.nervuras_do_bloco:                          # todo trecho desenhado tem barra na grelha
        assert [1 for c, i, f, *_m in barras if abs(c - n.coord) < 0.01 and n.inicio < (i + f) / 2 < n.fim], n


def test_travamentos_desligados_avisam():
    from estructo.modelo import Criterio
    proj, ed, pav, l2 = _edificio(_item())
    proj.criterios.append(Criterio("grelha_trelicada_travamentos", 0.0))
    lp = pl.processar_pavimento(proj, ed, pav.id, lajes=[l2.id]).lajes[l2.id]
    assert not lp.transversais and any("saem sem armadura" in t for t in lp.avisos)


def test_negativo_do_grupo_junto_da_viga_desenha_a_nervura_de_dentro():
    """A barra desenhada de um grupo ao lado da viga fica na nervura mais perto do meio da laje: na de fora, a linha da
    distribuição do negativo da outra direção ia parar sobre a viga."""
    from types import SimpleNamespace
    from estructo.lajes import armacao as am
    from estructo.lajes import dimensionamento as dm
    from estructo.lajes import transversais_bloco as tb
    faixa = am.Faixa([(0.0, -1.5), (0.0, 1.5)], (0.0, 0.0), (0.0, 0.0), 1, "", "y", "")
    p = am.PosicaoLaje(0, dm.NEGATIVA_CONTINUIDADE, dm.SUPERIOR, "y", 6.3, 0.58, [0, 300, 0], [faixa])
    lp = SimpleNamespace(passo_transversais=0.58)
    grupos = tb._cortadas(lp, p, [0.76, 1.34, 3.66, 4.24], 1, 1, lambda _c: None, lambda _c: None, 0.02, 2, 0.3, 2.5)
    assert [q.faixas[0].eixo[0][0] for q in grupos] == [1.34, 3.66]
