"""CT.4 (D-2543): barras das nervuras transversais dos blocos com calha nas plantas da treliçada. O edifício é o da CT.3
(seis lajes de 5 × 5 m entre eixos, vigas de 15 cm com cobrimento de 3 cm, h 16, vigotas em x, blocos a cada 58 cm).

À mão (cm): oito blocos por fileira de 0,225 a cada 58 (`test_distribuicao_a_cada_58`), logo 7 nervuras transversais, no
meio dos vãos de 9: 22,5 + 49 + 4,5 = 76,0; 134,0; ... 424,0.
Barra de baixo da L1 (y 0 a 5): na viga de borda, até a face de fora menos o cobrimento, −7,5 + 3 = −4,5; na viga comum,
4 cm além do eixo (D-552: máx(4; 10 · 0,8 − 7,5) = 4 < 4,5) = 504; reta 508,5, para cima 509. Dobra só na borda: altura da
nervura menos dois cobrimentos, 13 − 2 · 2,5 = 8. C = 8 + 509 = 517.
Barra de cima: borda como a N1 das vigotas (15 + 105 = 120) e continuidade 2 · 0,25 · 500 + 15 = 265, submúltiplo de
12 m = 300: os 35 que faltam, 17 para um lado e 18 para o outro (cm inteiros), de 367,5 − 17 = 350,5 a 650,5.
"""
import math

import pytest

from estructo.aplicacoes import laje_desenho as ld
from estructo.lajes import dimensionamento as dm
from estructo.lajes import processamento as pl
from estructo.lajes import transversais_bloco as tb
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import enchimentos as en
from tests.test_calha_trelicada_ct3 import _edificio, _item

NERVURAS = [0.76 + 0.58 * i for i in range(7)]


@pytest.fixture(scope="module")
def caso():
    proj, ed, pav, _l2 = _edificio(_item())
    calculadas = {}
    docs, avisos = ld.documentos(proj, ed, pavimentos={pav.id}, calculadas=calculadas)
    return {lp.nome: lp for lp in calculadas[pav.id].lajes.values()}, docs, avisos


def _doc(docs, formato, face):
    return next(d for d in docs if d.aplicacao.get("formato") == formato and d.aplicacao.get("face") == face)


def _resumo(p):
    f = p.faixas[0]
    k = 0 if p.direcao == "x" else 1
    return (p.por_nervura, f.quantidade, p.bitola, p.trechos, round(f.eixo[0][k], 3), round(f.eixo[1][k], 3),
            round(f.inicio[1 - k], 3), round(f.fim[1 - k], 3))


def test_onde_passam_as_nervuras(caso):
    l1 = caso[0]["L1"]
    assert sorted({c for c, _a, _b in l1.transversais_do_bloco}) == pytest.approx(NERVURAS)
    assert l1.passo_transversais == pytest.approx(0.58)


def test_barras_de_baixo_de_viga_a_viga(caso):
    lajes, *_r = caso
    (p,) = [q for q in lajes["L1"].transversais if q.face == dm.INFERIOR]
    assert _resumo(p) == (2, 7, 8.0, [8, 509, 0], -0.045, 5.045, 0.76, 4.24)
    (p,) = [q for q in lajes["L4"].transversais if q.face == dm.INFERIOR]       # y 5 a 10: a borda do outro lado
    assert _resumo(p) == (2, 7, 8.0, [0, 509, 8], 4.955, 10.045, 0.76, 4.24)
    a = lajes["L1"].nervura_do_bloco
    assert 2 * math.pi * 0.8 ** 2 / 4 >= a.as_inf


def test_barras_de_cima_so_nos_apoios(caso):
    lajes, *_r = caso
    borda, comum = sorted((q for q in lajes["L1"].transversais if q.face == dm.SUPERIOR), key=lambda q: q.trechos[1])
    assert _resumo(borda) == (2, 7, 6.3, [15, 105, 0], -0.045, 1.005, 0.76, 4.24)
    assert _resumo(comum) == (2, 7, 6.3, [0, 300, 0], 3.505, 6.505, 0.76, 4.24)
    # a viga comum tem uma barra só para as duas lajes: a L4 fica com a da borda dela
    assert [q.papel for q in lajes["L4"].transversais if q.face == dm.SUPERIOR] == [dm.NEGATIVA_BORDA]


def test_a_barra_de_cima_cobre_o_momento_negativo():
    """Na grelha, o M− de ELU das transversais acaba antes da ponta da barra menos ℓb (ø 6,3: 25 cm)."""
    from estructo.analitico import combinacoes as cb_
    from estructo.fundacoes.blocos import cargas as cb
    proj, ed, pav, l2 = _edificio(_item())
    res = pl.processar_pavimento(proj, ed, pav.id)
    lp = res.lajes[l2.id]
    (comum,) = [q for q in lp.transversais if q.papel == dm.NEGATIVA_CONTINUIDADE]
    ponta = comum.faixas[0].eixo[0][1]
    proc = res.grelha
    s = proc.snapshot
    secoes = {x.id for x in s.secoes if x.forma == "T_nervura" and abs(dict(x.dimensoes)["h"] - 0.13) < 1e-6}
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    menores = {}
    for b in s.barras:
        if b.secao_id not in secoes or b.origem[0].elemento_id != l2.id:
            continue
        for e in cb_.estacoes(s, b.id):
            y = cb_.ponto_da_estacao(s, e)[1]
            for c in elu:
                m = -sum(f * float(cb_.esforcos_na_estacao(s, proc.resultados[k], e)[4]) for k, f in c.parcelas)
                menores[y] = min(menores.get(y, 0.0), m)
    assert min(menores.values()) < -1.5                         # há M− sobre a viga comum
    assert all(m > -1e-6 for y, m in menores.items() if 1.0 < y < ponta + 0.25)


def test_planta_positiva(caso):
    _l, docs, avisos = caso
    doc = _doc(docs, "montagem", "inferior")
    ferros = [o.ferro for o in doc.objetos if o.ferro is not None]
    assert [(f.marca, f.grupos, f.faixa[3], f.bitola, f.comprimento_cm) for f in ferros] == [(1, 2, 7, 8.0, 517)] * 6
    assert not [t for t in avisos if "acrescentar na prancha" in t]
    # a chamada numa linha só, paralela ao ferro e ao lado dele
    from estructo.desenho import ferro_desenho as fd
    for f in ferros:
        textos = {t.texto: t for t in fd.representacao(f, 50, formato=fd.FORMATO_LAJE).textos}
        assert {"2x7 N1 ø 8 C/NERV C=517", "509", "8", "(348)"} == set(textos)
        cham, x = textos["2x7 N1 ø 8 C/NERV C=517"], f.pontos[1][0]
        assert cham.angulo == pytest.approx(math.pi / 2) and abs(cham.pontos[0][0] - x) < 0.20
        meio = (f.pontos[0][1] + f.pontos[-1][1]) / 2 if len(f.pontos) == 2 else (
            min(q[1] for q in f.pontos) + max(q[1] for q in f.pontos)) / 2
        for t in (cham, textos["509"]):                # centradas no ferro (Eng. Rodrigo, 22/12/2026)
            assert t.pontos[0][1] == pytest.approx(meio, abs=1e-6)


def test_planta_negativa(caso):
    _l, docs, _a = caso
    ferros = [o.ferro for o in _doc(docs, ld.FORMATO_LAJE, "superior").objetos if o.ferro is not None]
    por_nerv = sorted((f.comprimento_cm, f.grupos, f.faixa[3], f.bitola) for f in ferros if f.por_nervura)
    assert por_nerv == [(120, 2, 7, 6.3)] * 6 + [(300, 2, 7, 6.3)] * 3


def test_chamada_numa_linha_quando_o_ferro_e_maior_que_o_texto(caso):
    """Eng. Rodrigo, 22/12/2026: o texto fica sempre numa linha se o ferro é mais comprido que ele: as C=300 e as C=517
    numa linha; as de borda (reta de 105, texto de mais de 2 m) em duas."""
    from estructo.desenho import ferro_desenho as fd
    from estructo.desenho.fonte_romans import largura_do_texto
    _l, docs, _a = caso
    vistos = set()
    for doc in (_doc(docs, "montagem", "inferior"), _doc(docs, ld.FORMATO_LAJE, "superior")):
        for f in (o.ferro for o in doc.objetos if o.ferro is not None):
            textos = [t.texto for t in fd.representacao(f, 50, formato=fd.FORMATO_LAJE).textos]
            inteira = fd.texto_chamada(f, formato=fd.FORMATO_LAJE) in textos
            assert inteira == (f.comprimento_cm >= 300), textos
            # centrada no ferro, também a de duas linhas (Eng. Rodrigo, 22/12/2026: mesmo que cause sobreposição)
            a, b = ld._reta(f)
            k = 0 if abs(a[1] - b[1]) < 1e-9 else 1
            cham = [t for t in fd.representacao(f, 50, formato=fd.FORMATO_LAJE).textos if " N" in t.texto or "C=" in t.texto]
            assert cham and all(t.pontos[0][k] == pytest.approx((a[k] + b[k]) / 2, abs=1e-6) for t in cham)
            if inteira:                                 # e com a linha da faixa fora do texto
                assert abs(f.faixa[0][k] - cham[0].pontos[0][k]) > largura_do_texto(cham[0].texto, 2.0) * 0.025
            vistos.add(f.comprimento_cm)
    assert vistos == {120, 300, 517}


def _com_shaft(contorno):
    proj, ed, pav, _l2 = _edificio(_item())
    l1 = next(x for x in pav.lajes if x.nome == "L1")
    pav.aberturas.append(el.Abertura("A1", laje_id=l1.id, contorno=contorno))
    cm.Historico(proj).executar(en.distribuir_nas_lajes(ed, [l1.id], _item(), 0.04, 0.0, en.CriteriosDistribuicao()))
    lp = pl.processar_pavimento(proj, ed, pav.id).lajes[l1.id]
    assert lp.erro is None
    return lp


def test_shaft_corta_as_barras():
    lp = _com_shaft([(2.0, 2.0), (3.0, 2.0), (3.0, 3.0), (2.0, 3.0)])
    pos = [q for q in lp.transversais if q.face == dm.INFERIOR]
    for q in pos:
        for f in q.faixas:
            y0, y1 = f.eixo[0][1], f.eixo[1][1]
            xs = [f.inicio[0] + (f.fim[0] - f.inicio[0]) * j / max(f.quantidade - 1, 1) for j in range(f.quantidade)]
            for x in xs:
                if 2.0 < x < 3.0:                     # um cobrimento antes do shaft
                    assert y1 <= 2.0 - 0.025 + 1e-9 or y0 >= 3.0 + 0.025 - 1e-9
            assert round((y1 - y0) * 100, 3) == q.trechos[1]
    inteiras = [q for q in pos if q.trechos == [8, 509, 0]]
    cortadas = [q for q in pos if q.trechos[1] < 300]
    assert inteiras and {bool(q.trechos[0]) for q in cortadas} == {True, False}     # a dobra só na ponta da viga


def _no_vao(q):
    """[(x da nervura, y0, y1)] das barras da posição `q` (nervuras em y)."""
    return [(f.inicio[0] + (f.fim[0] - f.inicio[0]) * j / max(f.quantidade - 1, 1), f.eixo[0][1], f.eixo[1][1])
            for f in q.faixas for j in range(f.quantidade)]


def _negativas_com_shaft(laje, contorno):
    proj, ed, pav, _l2 = _edificio(_item())
    alvo = next(x for x in pav.lajes if x.nome == laje)
    pav.aberturas.append(el.Abertura("A1", laje_id=alvo.id, contorno=contorno))
    cm.Historico(proj).executar(en.distribuir_nas_lajes(ed, [alvo.id], _item(), 0.04, 0.0, en.CriteriosDistribuicao()))
    lajes = {q.nome: q for q in pl.processar_pavimento(proj, ed, pav.id).lajes.values()}
    assert not any(q.erro for q in lajes.values())
    return [(n, q.papel, q.trechos, *b) for n in ("L1", "L4") for q in lajes[n].transversais if q.face == dm.SUPERIOR
            for b in _no_vao(q)]


def test_shaft_perto_da_borda_corta_a_barra_de_cima():
    """Shaft na L1 de y = 0,60 a 1,40: a barra de borda (de −0,045 a 1,005) para um cobrimento antes, em 0,575: reta
    de 57,5 + 4,5 = 62 cm. As nervuras fora do shaft ficam com os 105."""
    barras = [b for b in _negativas_com_shaft("L1", [(2.0, 0.6), (3.0, 0.6), (3.0, 1.4), (2.0, 1.4)])
              if b[0] == "L1" and b[1] == dm.NEGATIVA_BORDA]
    no_shaft = [b for b in barras if 2.0 < b[3] < 3.0]
    assert no_shaft and all(b[5] <= 0.575 + 1e-9 and b[2][0] == 15 and b[2][1] in (61, 62) for b in no_shaft)
    assert [b for b in barras if b[2][1] == 105]


def test_shaft_longe_da_viga_nao_divide_a_faixa():
    """Shaft no meio da L1 (y 2 a 3), fora do alcance das barras de cima (1,005 e 3,505): uma faixa só, com as 7 nervuras."""
    barras = _negativas_com_shaft("L1", [(2.0, 2.0), (3.0, 2.0), (3.0, 3.0), (2.0, 3.0)])
    assert len([b for b in barras if b[0] == "L1" and b[1] == dm.NEGATIVA_BORDA and b[2] == [15, 105, 0]]) == 7
    lp = _com_shaft([(2.0, 2.0), (3.0, 2.0), (3.0, 3.0), (2.0, 3.0)])
    assert [q.faixas[0].quantidade for q in lp.transversais if q.papel == dm.NEGATIVA_BORDA] == [7]


@pytest.mark.parametrize("laje, y0, y1", [("L4", 5.08, 6.0), ("L1", 4.0, 4.92)])
def test_shaft_encostado_na_viga_comum(laje, y0, y1):
    """Shaft encostado na V5 (eixo em y = 5): nenhuma barra de cima o cruza, e a laje do outro lado leva a barra de borda,
    com a dobra na viga."""
    barras = _negativas_com_shaft(laje, [(2.0, y0), (3.0, y0), (3.0, y1), (2.0, y1)])
    outra = "L1" if laje == "L4" else "L4"
    no_shaft = [b for b in barras if 2.0 < b[3] < 3.0]
    assert not [b for b in no_shaft if b[4] < y1 - 0.01 and b[5] > y0 + 0.01]
    na_viga = [b for b in no_shaft if b[4] < 5.0 < b[5]]
    assert na_viga and all(b[0] == outra and b[1] == dm.NEGATIVA_BORDA for b in na_viga)
    assert [b for b in barras if b[1] == dm.NEGATIVA_CONTINUIDADE and b[2] == [0, 300, 0]]


def test_negativa_sai_so_com_as_transversais(monkeypatch):
    """Sem barra de cima da laje, a planta negativa sai com as das nervuras transversais."""
    original = pl.processar_pavimento

    def so_transversais(*a, **k):
        res = original(*a, **k)
        for lp in res.lajes.values():
            lp.armacao.posicoes = [q for q in lp.armacao.posicoes if q.face != dm.SUPERIOR]
        return res
    monkeypatch.setattr(pl, "processar_pavimento", so_transversais)
    proj, ed, pav, _l2 = _edificio(_item())
    docs, _avisos = ld.documentos(proj, ed, pavimentos={pav.id})
    d = _doc(docs, ld.FORMATO_LAJE, dm.SUPERIOR)
    ferros = [o.ferro for o in d.objetos if o.ferro is not None]
    assert ferros and all(f.por_nervura for f in ferros)


def test_marcas_da_macica_continuam_as_da_montagem():
    """L4 maciça ao lado das treliçadas: na planta positiva cada marca tem uma bitola e um comprimento só."""
    proj, ed, pav, _l2 = _edificio(_item())
    l4 = next(x for x in pav.lajes if x.nome == "L4")
    l4.tipo, l4.nervura = "Maciça", None
    docs, _avisos = ld.documentos(proj, ed, pavimentos={pav.id})
    d = _doc(docs, "montagem", dm.INFERIOR)
    marcas: dict = {}
    for o in d.objetos:
        if o.ferro is not None:
            marcas.setdefault(o.ferro.marca, set()).add((o.ferro.bitola, o.ferro.comprimento_cm))
    assert len(marcas) >= 3 and all(len(q) == 1 for q in marcas.values()), marcas


def test_laje_em_l():
    """A L1 sem o canto de cima à direita (x 3 a 5, y 3 a 5), com vigas no recorte: as nervuras de x > 3 acabam na viga
    de y = 3 e as outras vão até y = 5."""
    proj, ed, pav, _l2 = _edificio(_item())
    l1 = next(x for x in pav.lajes if x.nome == "L1")
    modelo = pav.vigas[0]
    for nome, pts in (("V90", [(3.0, 3.0), (5.0, 3.0)]), ("V91", [(3.0, 3.0), (3.0, 5.0)])):
        pav.vigas.append(el.Viga(nome, b=modelo.b, h=modelo.h, pontos=pts))
    l1.contorno = [(0, 0), (5, 0), (5, 3), (3, 3), (3, 5), (0, 5)]
    cm.Historico(proj).executar(en.distribuir_nas_lajes(ed, [l1.id], _item(), 0.04, 0.0, en.CriteriosDistribuicao()))
    lp = pl.processar_pavimento(proj, ed, pav.id).lajes[l1.id]
    assert lp.erro is None
    pos = [q for q in lp.transversais if q.face == dm.INFERIOR]
    fins = {}
    for q in pos:
        for f in q.faixas:
            for j in range(f.quantidade):
                x = f.inicio[0] + (f.fim[0] - f.inicio[0]) * j / max(f.quantidade - 1, 1)
                fins[round(x, 2)] = f.eixo[1][1]
    assert len(fins) >= 5 and any(x > 3.1 for x in fins)
    for x, y in fins.items():
        assert y == pytest.approx(3.045 if x > 3.0 else 5.045, abs=0.011)


def test_vizinha_nao_processada_avisa():
    proj, ed, pav, l2 = _edificio(_item())
    lp = pl.processar_pavimento(proj, ed, pav.id, lajes=[l2.id]).lajes[l2.id]
    assert any("sem a barra de cima" in t for t in lp.avisos)
    assert not [q for q in lp.transversais if q.papel == dm.NEGATIVA_CONTINUIDADE]


def test_vigotas_a_90_graus():
    proj, ed, pav, _l2 = _edificio(_item(), 90.0)
    calculadas = {}
    docs, _a = ld.documentos(proj, ed, pavimentos={pav.id}, calculadas=calculadas)
    l1 = next(x for x in calculadas[pav.id].lajes.values() if x.nome == "L1")
    (p,) = [q for q in l1.transversais if q.face == dm.INFERIOR]
    assert p.direcao == "x" and p.trechos == [8, 509, 0]
    doc = _doc(docs, "montagem", "inferior")
    from estructo.desenho import ferro_desenho as fd
    chamadas = [t for o in doc.objetos if o.ferro is not None
                for t in fd.representacao(o.ferro, 50, formato=fd.FORMATO_LAJE).textos if "C/NERV" in t.texto]
    assert len(chamadas) == 6 and all(t.texto.startswith("2x7") and abs(t.angulo) < 1e-9 for t in chamadas)


def test_coordenadas_so_nos_vaos_de_duas_calhas():
    """Dois blocos com vão de 9 cm fazem nervura; o vão maior (faixa maciça) não."""
    class C:
        def __init__(self, x0, x1, y0=0.0, y1=0.4):
            self.contorno = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    assert [c for c, _a, _b in tb.coordenadas([C(0, 0.49), C(0.58, 1.07), C(1.30, 1.79)], "x", 0.045)] == [0.535]


def test_no_3d_as_barras_ficam_na_nervura(caso):
    """Fundo da laje em z = −16: a nervura começa na aba de 3; eixo da barra de baixo a 3 + 2,5 + 0,4 = 5,9 do fundo; as
    duas lado a lado a 0,8 + 2,28 (1,2 · 19 mm) entre eixos. A de cima apoia no banzo superior, como as outras."""
    from estructo.colisao import colocacao as co
    _l, docs, _a = caso
    barras, hosp, _c, _g = co.barras_laje(_doc(docs, "montagem", "inferior"))
    n1 = [b for b in barras if b.id.startswith("N1#") and b.elemento == "L1"]
    assert len(n1) == 14
    assert {round(min(p[2] for p in b.pontos), 4) for b in n1} == {-0.101}
    xs = sorted({round(b.pontos[-1][0], 4) for b in n1})
    assert xs[1] - xs[0] == pytest.approx(0.0308) and (xs[0] + xs[1]) / 2 == pytest.approx(0.76)
    assert len([h for h in hosp if h.id.startswith("L1-transversal-")]) == 7
    barras, *_r = co.barras_laje(_doc(docs, ld.FORMATO_LAJE, "superior"))
    assert len([b for b in barras if b.id.startswith("N")]) == sum(
        o.ferro.faixa[3] * o.ferro.grupos for o in _doc(docs, ld.FORMATO_LAJE, "superior").objetos if o.ferro is not None)
