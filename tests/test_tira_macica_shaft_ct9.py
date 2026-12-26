"""CT.9 (D-2545): a tira maciça ao lado do shaft da treliçada na grelha, como no .GRE do TQS, e a armadura dela."""
from __future__ import annotations

import math
from types import SimpleNamespace as N

import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.lajes import aberturas as ab
from estructo.lajes import dimensionamento as dm
from estructo.lajes import processamento as pl
from estructo.lajes import tiras_do_shaft as ts
from estructo.lajes import trelicada as tl
from estructo.lajes.faixas import Faixa
from tests.test_trelicada_junto_do_shaft_ct7 import _processar

# Medido no FOR0003M.GRE do EST-OP-TRE-SHAFT (TQS V26.8.42, 23/12/2026): laje → [(y, b em cm, [(x0, x1)])], m. Sem as fatias de 0,5 cm
# nem as vigotas que o TQS estreita.
TQS = {"L2": [(1.611, 12.2, [(6.34, 6.98), (8.02, 8.66)]), (1.734, 12.2, [(6.34, 6.98), (8.02, 8.66)]),
              (1.870, 15.0, [(6.34, 8.66)]), (3.110, 19.0, [(6.34, 8.66)]), (3.308, 20.5, [(6.34, 6.98), (8.02, 8.66)])],
       "L3": [(1.611, 12.2, [(13.08, 13.75)]), (1.734, 12.2, [(13.08, 13.75)]), (1.870, 15.0, [(13.08, 15.0)]),
              (3.110, 19.0, [(13.08, 15.0)]), (3.308, 20.5, [(13.08, 13.75)])],
       "L4": [(6.611, 12.2, [(1.34, 1.92)]), (6.734, 12.2, [(1.34, 1.92)]), (6.870, 15.0, [(0.76, 1.92)]),
              (8.110, 19.0, [(0.76, 1.92)]), (8.307, 20.5, [(1.34, 1.92)])],
       "L5": [(7.117, 16.5, [(6.92, 8.08)]), (7.862, 12.5, [(6.92, 8.08)])],
       "L6": [(5.624, 11.8, [(11.34, 13.66)]), (5.741, 11.8, [(11.34, 13.66)]), (5.883, 16.5, [(11.34, 11.98), (13.02, 13.66)]),
              (6.572, 5.5, [(11.34, 11.98), (13.02, 13.66)]), (6.686, 17.2, [(11.34, 13.66)]), (6.859, 17.2, [(11.34, 13.66)])]}


@pytest.fixture(scope="module")
def cinco():
    """As cinco lajes com shaft do modelo que foi ao TQS."""
    from tools import sonda_trelicada_shaft_tqs as so
    proj = so.projeto()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    return pl.processar_pavimento(proj, ed, pav.id)


def _linhas(res, lp):
    """{y: (b, [(x0, x1)])} das linhas em x da laje, os trechos seguidos juntos."""
    snap, saida = res.grelha.snapshot, {}
    secoes = {s.id: dict(s.dimensoes) for s in snap.secoes}
    for b in snap.barras:
        if b.tipo != "grelha_laje" or b.origem[0].elemento_id != lp.laje_id:
            continue
        p, q = snap.no(b.no_i), snap.no(b.no_j)
        if abs(p.y - q.y) < 1e-3:
            saida.setdefault(round(p.y, 3), []).append((min(p.x, q.x), max(p.x, q.x), secoes[b.secao_id].get("b")))
    juntas = {}
    for y, ts_ in saida.items():
        tr = []
        for a, z, _b in sorted(ts_):
            if tr and a - tr[-1][1] < 1e-3:
                tr[-1][1] = z
            else:
                tr.append([a, z])
        juntas[y] = (ts_[0][2], tr)
    return juntas


@pytest.mark.parametrize("nome", sorted(TQS))
def test_tiras_da_grelha_onde_o_tqs_as_poe(cinco, nome):
    """Eixo a 5 mm, largura a 1 cm (os blocos do modelo têm 5 mm a mais) e pontas a 1 cm; e nenhuma tira além das do TQS."""
    lp = next(x for x in cinco.lajes.values() if x.nome == nome)
    linhas = _linhas(cinco, lp)
    achadas = set()
    for y, b, trechos in TQS[nome]:
        c = min(linhas, key=lambda q: abs(q - y))
        assert abs(c - y) <= 0.005, (y, c)
        achadas.add(c)
        assert linhas[c][0] * 100 == pytest.approx(b, abs=1.0)
        assert len(linhas[c][1]) == len(trechos)
        for (a, z), (ta, tz) in zip(linhas[c][1], trechos):
            assert a == pytest.approx(ta, abs=0.01) and z == pytest.approx(tz, abs=0.015)
    vigotas = {round(v.linha_grelha, 3) for v in lp.trelicada.vigotas}
    perto = {c for c in linhas if any(abs(c - y) < 0.4 for y, _b, _t in TQS[nome])}
    assert perto - vigotas == achadas


def _md(res, lp, ys, x0, x1):
    """Maior M+ de ELU (kN·m), somado aqui da grelha, em cada uma das linhas `ys`, de x0 a x1."""
    snap = res.grelha.snapshot
    elu = [c for c in res.grelha.combinacoes if c.finalidade == cb.ELU]
    m = dict.fromkeys(ys, 0.0)
    for b in snap.barras:
        p, q = snap.no(b.no_i), snap.no(b.no_j)
        y = next((y for y in ys if max(abs(p.y - y), abs(q.y - y)) < 2e-3), None)
        if b.tipo != "grelha_laje" or b.origem[0].elemento_id != lp.laje_id or y is None or not x0 < (p.x + q.x) / 2 < x1:
            continue
        for e in cm.estacoes(snap, b.id):
            for c in elu:
                m[y] = max(m[y], -sum(k * float(cm.esforcos_na_estacao(snap, res.grelha.resultados[n], e)[4]) for n, k in c.parcelas))
    return m


def test_armadura_da_tira_resiste_ao_momento_das_barras(cinco):
    """A mão, NBR 6118 17.2.2 com fck 25: T = As·fyd, x = T/(0,8·b·0,85·fcd), MRd = T·(d − 0,4x), com d do cobrimento de 2,5 cm
    e a bitola adotada. A tira de duas barras na grelha leva duas vezes a pior; e a mínima de 0,15 % (17.3.5.2.1)."""
    fcd, fyd = 25e3 / 1.4, 50.0 / 1.15
    conferidas = 0
    for lp in cinco.lajes.values():
        for t in lp.tiras_do_shaft:
            a = t.armadura
            ys = [y for y, _b, _t in TQS[lp.nome] if t.tira[0] < y < t.tira[1]]
            linhas = [min(_linhas(cinco, lp), key=lambda q, y=y: abs(q - y)) for y in ys]
            m = _md(cinco, lp, linhas, t.vao[0] - 0.05, t.vao[1] + 0.05)
            assert a.md_pos == pytest.approx(len(ys) * max(m.values()), rel=1e-6)
            area = a.n_inf * math.pi * (a.phi_inf / 10) ** 2 / 4
            d = 0.16 - 0.025 - a.phi_inf / 2000
            forca = area * fyd
            mrd = forca * (d - 0.4 * forca / (0.8 * a.b * 0.85 * fcd))
            assert mrd >= a.md_pos and area >= 0.0015 * a.b * 0.16 * 1e4
            conferidas += 1
    # os 28 trechos do TQS são 22 tiras: em cada par de linhas vizinhas de 12 cm (L2 duas vezes, L3, L4) e nos dois da L6, uma só
    assert conferidas == sum(len(tr) for q in TQS.values() for _y, _b, tr in q) - 6 == 22


def test_as_das_tiras_nao_fica_abaixo_do_fap(cinco):
    """As do FAP do TQS por tira (cm²): L2 0,97 e 1,32; L5 0,90 e 0,77. O modelo daqui fica
    acima (de 9 a 42 %; o importado do TQS, de 2 a 16 %, D-2545); o teste segura só o lado da segurança."""
    for nome, esperadas in (("L2", {1.87: 0.970, 3.11: 1.321}), ("L5", {7.117: 0.904, 7.862: 0.766})):
        lp = next(x for x in cinco.lajes.values() if x.nome == nome)
        for y, as_tqs in esperadas.items():
            (t,) = [t for t in lp.tiras_do_shaft if t.tira[0] < y < t.tira[1]]
            assert as_tqs * 0.98 <= t.armadura.as_inf


def test_vigota_junto_do_shaft_leva_pelo_menos_a_barra_dela(cinco):
    """Como no FAP. Com o agrupamento (0,8 do máximo), a cortada da L3 em y = 2,48 saía com 5,16 kN·m para 6,4 da barra, e a L4 em
    6,50 com 5,43 para 6,66. Os momentos somados aqui da grelha."""
    conferidas = set()
    for lp in cinco.lajes.values():
        if not lp.vazios_laje:
            continue
        ys = [q[1] for v in lp.vazios_laje for q in v]
        junto = [v for v in lp.trelicada.vigotas if min(ys) - 0.51 < v.coord < max(ys) + 0.51]
        linhas = {v.coord: min(_linhas(cinco, lp), key=lambda q, c=v.coord: abs(q - c)) for v in junto}
        m = _md(cinco, lp, list(linhas.values()), lp.painel.x0, lp.painel.x1)
        for v in junto:
            assert v.md >= m[linhas[v.coord]] * (1 - 1e-6), (lp.nome, v.coord)
            conferidas.add((lp.nome, round(v.coord, 2)))
    assert {("L3", 2.48), ("L4", 6.50), ("L4", 7.48), ("L4", 8.46)} <= conferidas


def test_recortada_a_tira_acaba_na_viga_do_trecho_dela():
    """Laje em L (6 × 3 embaixo, 4 × 3 em cima) com o shaft em x 2,80–3,85 e y 4,3–5,3: ali a laje acaba na V6, eixo em x = 4,00, e não
    na V5 em 6,00. A barra vai até 4,00 + 0,10 − cobrimento da viga; e o toco de 15 cm entre o shaft e a V6 não leva barra."""
    from estructo.modelo import Edificio, Pavimento, Projeto, comandos, elementos as el, enchimentos as en
    from tests.test_calha_trelicada_ct3 import _item
    from tests.test_grelha_pavimento import _pilar
    ed = Edificio("R", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                 Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj, (fund, pav) = Projeto(edificios=[ed]), ed.pavimentos
    contorno = [(0.0, 0.0), (6.0, 0.0), (6.0, 3.0), (4.0, 3.0), (4.0, 6.0), (0.0, 6.0)]
    for i, (x, y) in enumerate(contorno, 1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    for i, p in enumerate(zip(contorno, contorno[1:] + contorno[:1]), 1):
        pav.vigas.append(el.Viga(f"V{i}", b=0.20, h=0.6, pontos=list(p)))
    laje = el.Laje("L1", tipo="Treliçada", contorno=contorno, espessura=0.16, nervura=el.NervuraLaje(_item().forma, 0.04, 0.0, 0.0))
    laje.cargas.append(el.CargaAplicada(valor=4.0, descricao="teste"))
    pav.lajes.append(laje)
    pav.aberturas.append(el.Abertura("A1", laje_id=laje.id, contorno=[(2.8, 4.3), (3.85, 4.3), (3.85, 5.3), (2.8, 5.3)]))
    comandos.Historico(proj).executar(en.distribuir_nas_lajes(ed, [laje.id], _item(), 0.04, 0.0, en.CriteriosDistribuicao()))
    lp = pl.processar_pavimento(proj, ed, pav.id).lajes[laje.id]
    assert lp.erro is None and len([t for t in lp.tiras_do_shaft if t.ao_lado]) == 2
    for t in lp.tiras_do_shaft:
        fim = max(q[0] for q in t.posicao.faixas[0].eixo)
        assert fim <= (4.10 - 0.02 if t.ao_lado else 2.80 - 0.024)
        assert not t.ao_lado or fim > 4.0


def test_trecho_da_laje_a_mao():
    em_u = [(0, 0), (9, 0), (9, 4), (6, 4), (6, 2), (3, 2), (3, 4), (0, 4)]
    inf = math.inf
    assert tl.trecho_da_laje(em_u, 0, 1.0, (2, inf)) == (0, 9)
    assert tl.trecho_da_laje(em_u, 0, 3.0, (2, inf)) == (0, 3) and tl.trecho_da_laje(em_u, 0, 3.0, (-inf, 7)) == (6, 9)
    assert tl.trecho_da_laje([(y, x) for x, y in em_u], 1, 3.0, (7, 8)) == (6, 9)


def test_barras_da_tira_vao_de_bloco_a_bloco_ou_a_viga(cinco):
    """L2: a tira de 1,80 a 1,945 vai do bloco em x = 6,295 ao de x = 8,705: 2,41 − 2 · 2,5 cm = 2,36 m e dobras de 16 − 5 = 11 cm.
    L3: do bloco em 13,035 à face de fora da V4 (15,075) menos o cobrimento dela."""
    l2, l3 = (next(x for x in cinco.lajes.values() if x.nome == n) for n in ("L2", "L3"))
    (t,) = [t for t in l2.tiras_do_shaft if t.tira[0] < 1.87 < t.tira[1]]
    assert t.posicao.trechos == [11, 236, 11] and t.posicao.comprimento_cm == 258 and t.ao_lado
    (t,) = [t for t in l3.tiras_do_shaft if t.tira[0] < 1.87 < t.tira[1]]
    ap = l3.painel.apoios["x1"]
    fim = max(q[0] for q in t.posicao.faixas[0].eixo)
    assert 0.0 <= l3.painel.x1 + ap.b / 2 - ap.cobrimento - fim <= 0.01
    for lp in cinco.lajes.values():
        for t in lp.tiras_do_shaft:                 # nenhuma barra entra no shaft nem passa do cobrimento dele
            (x0, y), (x1, _y) = t.posicao.faixas[0].eixo
            for v in lp.vazios_laje:
                vx, vy = [q[0] for q in v], [q[1] for q in v]
                assert not (min(vy) < y < max(vy)) or x1 <= min(vx) - 0.024 or x0 >= max(vx) + 0.024


@pytest.mark.parametrize("nome", sorted(TQS))
def test_d2947_sem_barra_na_sobra_de_4_cm_ate_a_viga(cinco, nome):
    """FOR0003M.GRE: a última linha antes da viga de cima é a da fileira ou da vigota; nas sobras de 4 cm (y = 4,905 e 9,905) não há."""
    linhas = _linhas(cinco, next(x for x in cinco.lajes.values() if x.nome == nome))
    assert linhas and not any(abs(y - c) <= 0.01 for y in linhas for c in (4.905, 9.905))


def test_criterio_desligado_volta_ao_macico_que_para_no_shaft():
    from estructo.criterios import POR_CHAVE
    from estructo.modelo import Criterio
    from tools import sonda_trelicada_shaft_tqs as so
    assert POR_CHAVE["grelha_trelicada_tira_do_shaft"].padrao == 1.0
    proj = so.projeto()
    ed = proj.edificios[0]
    proj.criterios.append(Criterio("grelha_trelicada_tira_do_shaft", 0.0, "edifício", ed.id))
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    res = pl.processar_pavimento(proj, ed, pav.id)
    lp = next(x for x in res.lajes.values() if x.nome == "L2")
    assert not any(a < 7.5 < z for y, (_b, tr) in _linhas(res, lp).items() for a, z in tr if abs(y - 1.87) < 0.03)


def _bloco(s0, s1, t0, t1):
    return N(contorno=[(s0, t0), (s1, t0), (s1, t1), (s0, t1)])


def test_tiras_e_limites_a_mao():
    """Uma fileira de blocos de 0,40 (y 0–0,4) com o shaft em x 2–3 e y 0,2–1,2: sobram 20 cm (y 0–0,2) ao lado dele, uma barra no
    meio (0,1), e antes e depois a metade de cima (0,2–0,4), que para nele. As transversais do vão: 1,55; 1,95; 3,05; 3,45."""
    blocos = [_bloco(0.5, 1.0, 0, 0.4), _bloco(1.0, 1.5, 0, 0.4), _bloco(3.5, 4.0, 0, 0.4)]
    shaft = [(2, 0.2), (3, 0.2), (3, 1.2), (2, 1.2)]
    tiras = tl.tiras_dos_shafts(blocos, "x", [shaft], 0.13)
    assert [(t["eixo"], round(t["b"], 3), t["vao"], t["ao_lado"]) for t in tiras] == [
        (0.1, 0.2, (1.5, 3.5), True), (0.3, 0.2, (1.5, 2), False), (0.3, 0.2, (3, 3.5), False)]
    lim = tl.limites_das_tiras(tiras, [(c, None) for c in (1.0, 1.55, 1.95, 3.05, 3.45)], (0.0, 5.0))
    assert [t["limite"] for t in lim] == [(1.55, 3.45), (1.55, 1.95), (3.05, 3.45)]
    # virada para y, a mesma coisa
    virar = [N(contorno=[(y, x) for x, y in b.contorno]) for b in blocos]
    assert [t["eixo"] for t in tl.tiras_dos_shafts(virar, "y", [[(y, x) for x, y in shaft]], 0.13)] == [0.1, 0.3, 0.3]
    # sem bloco depois do shaft, vai à viga; o toco de menos de 30 cm até ela não entra
    ate = tl.tiras_dos_shafts(blocos[:2], "x", [shaft], 0.13)
    assert [t["vao"][1] for t in ate] == [math.inf, 2, math.inf]
    lim = tl.limites_das_tiras(ate, [(1.55, None), (1.95, None), (3.05, None)], (0.0, 3.2))
    assert [(t["eixo"], t["limite"]) for t in lim] == [(0.1, (1.55, math.inf)), (0.3, (1.55, 1.95))]
    assert tl.tiras_dos_shafts(blocos, "x", [], 0.13) == []
    # a fileira inteira dentro do shaft não tem tira
    assert tl.tiras_dos_shafts(blocos, "x", [[(2, -0.1), (3, -0.1), (3, 1), (2, 1)]], 0.13) == []


def test_negativo_da_tira_junto_com_a_vigota_espremida():
    """A mão: a tira (4,2 kN·m em 0,185 m) e a vigota de 0,07 m (2,8 kN·m) encostada nela: 7,0 kN·m em 0,255 m, 27,45 por metro; a
    vigota corrente fica como está."""
    def f(coord, momento, largura):
        return Faixa("x", coord, largura, momento / largura)
    juntas = tl._juntar_na_tira([f(1.0, 1.75, 0.49), f(2.0, 2.8, 0.07), f(1.87, 4.2, 0.185)], [(1.80, 1.945), (1.80, 1.945)])
    assert [(round(q.largura, 3), round(q.m, 2)) for q in juntas] == [(0.49, 3.57), (0.255, 27.45)]


def test_tira_nao_encarece_o_negativo_da_viga_inteira():
    """Shaft de 3,80 a 4,85 encostado na V6: sem juntar a tira com a vigota espremida, os 40,8 kN·m/m dela (em
    7 cm) punham ø 10 a cada 10 cm nos 4,85 m da viga (7,85 cm²/m). Com o maior momento de cada uma na largura das duas, 5,03;
    CT.10, com a nervura do shaft ligada às vigotas, 4,19 (ø 8 a cada 12)."""
    _res, lp = _processar(3.8, 4.85)
    assert {(p.bitola, p.espacamento) for p in lp.armacao.posicoes if p.papel == dm.NEGATIVA_CONTINUIDADE} == {(8.0, 0.12)}


def test_reforco_com_tres_barras_quando_duas_nao_bastam():
    """2 φ16 = 4,02 cm²; 4,62 pede 3 φ16 (6,03) ou 3 φ... a menor que chega: 3 φ16, porque 3 φ12,5 dão 3,68."""
    assert ab.barras_do_reforco(4.0, 12.5) == (2, 16.0)
    assert ab.barras_do_reforco(4.62, 12.5) == (3, 16.0)
    assert ab.barras_do_reforco(0.3, 12.5) == (2, 12.5)


def test_momento_em_cima_da_tira_vai_para_o_reforco_mais_perto():
    r = [ab.ReforcoAbertura(f, "x", ((0, y), (2, y)), 2, 12.5, 1.0, 200) for f, y in (("y0", 1.96), ("y1", 3.04))]
    tira = N(direcao="x", tira=(1.8, 1.945), vao=(0.5, 1.5), armadura=N(as_sup=2.0, b=0.145, md_neg=-3.0))
    assert ts.repor_em_cima([tira, tira], r, 0.61, 12.5) == []
    # 1,0 + 2,0 − 0,61 · 0,145 = 2,91 cm²: 2 φ16; a outra face não muda, e as duas tiras (antes e depois) não se somam
    assert (r[0].as_nec, r[0].n, r[0].phi) == (pytest.approx(2.9116, abs=1e-3), 2, 16.0) and r[1].as_nec == 1.0
    # dois shafts em fila na mesma altura: o aço vai para o reforço que passa pela tira, não para o primeiro da lista
    r = [ab.ReforcoAbertura("y0", "x", ((a, 1.96), (z, 1.96)), 2, 12.5, 1.0, 200) for a, z in ((0.1, 1.4), (1.5, 3.5))]
    depois = N(direcao="x", tira=(1.8, 1.945), vao=(3.0, 3.7), armadura=N(as_sup=2.0, b=0.145, md_neg=-3.0))
    assert ts.repor_em_cima([depois], r, 0.61, 12.5) == []
    assert r[0].as_nec == 1.0 and r[1].as_nec == pytest.approx(2.9116, abs=1e-3)
    # nenhum reforço passa por ela: sai aviso com o que falta, 1,91 cm²
    (aviso,) = ts.repor_em_cima([depois], r[:1], 0.61, 12.5)
    assert "1.91 cm²" in aviso and r[0].as_nec == 1.0


def test_planta_positiva_com_as_tiras_e_o_detalhe():
    from estructo.aplicacoes import trelicada_desenho as td
    from estructo.modelo import comandos, enchimentos as en, elementos as el
    from tests.test_calha_trelicada_ct3 import _edificio, _item
    proj, ed, pav, _l2 = _edificio(_item(), 0.0)
    l1 = next(x for x in pav.lajes if x.nome == "L1")
    pav.aberturas.append(el.Abertura("A1", laje_id=l1.id, contorno=[(2, 2), (3, 2), (3, 3), (2, 3)]))
    comandos.Historico(proj).executar(en.distribuir_nas_lajes(ed, [l1.id], _item(), 0.04, 0.0, en.CriteriosDistribuicao()))
    res = pl.processar_pavimento(proj, ed, pav.id)
    lps = [x for x in res.lajes.values() if x.trelicada is not None]
    tiras = res.lajes[l1.id].tiras_do_shaft
    doc = td.documento_montagem(ed, pav, lps)
    ferros = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.chamada_so_marca]
    assert sorted((f.quantidade, f.bitola, f.comprimento_cm) for f in ferros) == sorted(
        (t.armadura.n_inf, t.armadura.phi_inf, t.posicao.comprimento_cm) for t in tiras) and len(tiras) == 6
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
    assert "TIRAS MACIÇAS DO SHAFT A1" in textos
    for f in ferros:
        assert f"{f.quantidade} N{f.marca} ø {f.bitola:g} C={f.comprimento_cm}" in textos
    assert textos.count("11") == 12                 # duas dobras por barra
