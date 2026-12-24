"""TR.2 (08/12/2026, D-1392): treliçada de contorno não retangular (degraus), como as das obras reais (OBRA-10 L202,
OBRA-12 L109, OBRA-3 L304/L309). O TQS detalha cada vigota com o comprimento da laje na linha dela.

Oráculos à mão no próprio teste: a decomposição do contorno em retângulos ao longo das vigotas, o vão livre de face a
face e, na grelha com vigas rígidas, a vigota como viga biapoiada (M = q·i·l²/8, como em
`test_fatia_laje_trelicada.test_vigotas_da_grelha_contra_viga_biapoiada`).
"""
from __future__ import annotations

import pytest

from estructo.lajes import painel as pn
from estructo.lajes import recorte as rc
from estructo.modelo import elementos as el


def test_contorno_fora_do_esquadro_em_centimetros_vira_ortogonal():
    # OBRA-3 L111: o lado x0 vai de -4,7388 a -4,7230 (1,6 cm): junta pela média; o vértice colinear sai
    pts = [(-4.7388, -11.6395), (-3.0424, -11.6395), (-3.0424, -10.6995), (-3.0424, -6.3045), (-4.7230, -6.3045),
           (-4.7368, -10.9745)]
    q = rc.contorno_ortogonal(pts)
    assert q is not None and len(q) == 4
    x0 = (-4.7388 - 4.7230 - 4.7368) / 3
    assert {round(p[0], 4) for p in q} == {round(x0, 4), -3.0424}


def test_chanfro_continua_inclinado():
    # OBRA-10 L205: chanfro de 1,45 m a 45°: não vira ortogonal (TR.2b: vira degraus por vigota, `recorte.escalonar`)
    pts = [(15.2274, 22.0743), (18.0793, 22.0743), (19.5343, 20.6193), (36.8367, 20.6193), (37.9662, 21.7478),
           (37.9662, 23.9593), (15.2274, 23.9593)]
    assert rc.contorno_ortogonal(pts) is None


def test_retangulos_ao_longo_das_vigotas():
    # L de 6 × 4 sem o canto 4..6 × 3..4; vigotas em x: dois retângulos (y 0..3 de 0 a 6; y 3..4 de 0 a 4)
    pts = [(0, 0), (6, 0), (6, 3), (4, 3), (4, 4), (0, 4)]
    assert rc.retangulos(pts, "x") == [(0, 6, 0, 3), (0, 4, 3, 4)]
    # vigotas em y: x 0..4 de 0 a 4 e x 4..6 de 0 a 3
    assert rc.retangulos(pts, "y") == [(0, 4, 0, 4), (0, 3, 4, 6)]
    # U (laje com reentrância no meio do lado): na faixa de cima dois vãos separados
    u = [(0, 0), (6, 0), (6, 4), (4, 4), (4, 2), (2, 2), (2, 4), (0, 4)]
    assert rc.retangulos(u, "x") == [(0, 6, 0, 2), (0, 2, 2, 4), (4, 6, 2, 4)]


def _l_trelicada(carga=4.0):
    """Treliçada em L (vigotas em x) sobre vigas rígidas de 20 cm: y 0..3 com vão 0..6 e y 3..4 com vão 0..4."""
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo.formas_nervura import FormaNervura
    from test_grelha_pavimento import _pilar
    ed = Edificio("Recortada", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                           Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, tipo = ed.pavimentos
    for i, (x, y) in enumerate(((0, 0), (6, 0), (6, 3), (4, 3), (4, 4), (0, 4)), start=1):
        _pilar(ed, f"P{i}", float(x), float(y), fund, fund)
    for nome, pts in (("V1", [(0.0, 0.0), (6.0, 0.0)]), ("V2", [(0.0, 4.0), (4.0, 4.0)]),
                      ("V3", [(4.0, 3.0), (6.0, 3.0)]), ("V4", [(0.0, 0.0), (0.0, 4.0)]),
                      ("V5", [(6.0, 0.0), (6.0, 3.0)]), ("V6", [(4.0, 3.0), (4.0, 4.0)])):
        tipo.vigas.append(el.Viga(nome, b=0.20, h=3.0, pontos=pts, sem_peso_proprio=True))
    forma = FormaNervura("TR12", "Teste", "unidirecional", 0.12, 0.42, 0.30, 0.33)
    laje = el.Laje("L1", tipo="Treliçada", contorno=[(0, 0), (6, 0), (6, 3), (4, 3), (4, 4), (0, 4)],
                   espessura=0.16, nervura=el.NervuraLaje(forma, 0.04, 0.0, 0.0))
    laje.cargas.append(el.CargaAplicada(valor=carga, descricao="revestimento"))
    tipo.lajes.append(laje)
    return proj, ed, tipo, laje


def test_trechos_de_apoio_juntam_a_mesma_viga():
    proj, ed, tipo, laje = _l_trelicada()
    pts = rc.contorno_ortogonal(laje.contorno)
    subs = [rc.painel_do_retangulo(tipo, laje, r, "x", lambda v: 0.03, 2.0, exige=("x0", "x1"))
            for r in rc.retangulos(pts, "x")]
    # vigota no retângulo de baixo: de face a face de V4 e V5 (0,1 a 5,9); no de cima de V4 a V6 (0,1 a 3,9)
    tr = rc.trechos_do_contorno(subs, "x", [1.5, 3.5, 4.5])
    assert tr == {1.5: [(0.1, 5.9, 10, 10)], 3.5: [(0.1, 3.9, 10, 10)]}       # 4,5 fora da laje
    segs = rc.segmentos_de_apoio(tipo, laje, subs, "x", lambda v: 0.03, 2.0, 4.0)
    vistos = sorted((lado, p.apoios[lado].viga, round(p.y0, 3), round(p.y1, 3)) for p, lado in segs)
    # V4 inteira (os dois retângulos apoiam nela) vira um trecho só; V5 e V6 um cada
    assert vistos == [("x0", "V4", 0.0, 4.0), ("x1", "V5", 0.0, 3.0), ("x1", "V6", 3.0, 4.0)]
    assert all(p.lx == 4.0 for p, _l in segs)              # o lx da laje inteira (comprimento do negativo)


def test_lado_de_apoio_sem_viga_recusa_com_o_lugar():
    proj, ed, tipo, laje = _l_trelicada()
    tipo.vigas[:] = [v for v in tipo.vigas if v.nome != "V6"]
    with pytest.raises(pn.ErroPainel, match=r"\(4\.00; 3\.00\) a \(4\.00; 4\.00\)"):
        rc.painel_do_retangulo(tipo, laje, (0, 4, 3, 4), "x", lambda v: 0.03, 2.0, exige=("x0", "x1"))


def test_trelicada_em_l_dimensionada_com_vigotas_de_dois_comprimentos():
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.lajes import processamento as lpr
    from estructo.vigas import processamento as vp
    q = 4.0
    proj, ed, tipo, laje = _l_trelicada(q)
    proc = vp.resolver_grelha(proj, ed, tipo.id)
    proc.combinacoes = [cm.CombinacaoAnalise("PERM", cb.ELU, (("Permanente", 1.0),), "teste")]
    res = lpr.processar_pavimento(proj, ed, tipo.id, proc=proc)
    lp = res.lajes[laje.id]
    assert lp.ok, lp.erro
    t = lp.trelicada
    # dois tipos de vigota: 10 + 580 + 10 (y < 3) e 10 + 380 + 10 (y > 3)
    comprimentos = {(tp.lap_e, tp.liv, tp.lap_d) for tp in t.tipos}
    assert comprimentos == {(10, 580, 10), (10, 380, 10)}
    longa = min((v for v in t.vigotas if v.coord < 3.0), key=lambda v: abs(v.coord - 1.5))
    curta = min((v for v in t.vigotas if v.coord > 3.0), key=lambda v: abs(v.coord - 3.5))
    assert longa.trecho[:2] == (0.1, 5.9) and curta.trecho[:2] == (0.1, 3.9)
    # oráculo: vigota biapoiada nas vigas rígidas, M = q·i·l²/8 por vigota com l entre eixos (a grelha da treliçada
    # quase não distribui na transversal); combinação única com fator 1
    i = 0.42
    assert longa.md == pytest.approx(q * i * 6.0 ** 2 / 8, rel=0.10)
    assert curta.md < 0.6 * longa.md          # a de 4 m: (4/6)² = 0,44 da de 6 m (a agrupada fica abaixo de 0,6)
    # um negativo de borda por trecho de apoio (V4 inteira, V5, V6), todos posicionados na armação
    assert sorted(c.lado for c in t.negativos) == ["x0", "x1", "x1"]
    assert lp.contorno_recortado


def test_apoio_da_vigota_de_10_cm_como_o_tqs():
    # D-1393: OBRA-3 Cobertura, TREFER.LST × vão livre de face a face: VT309A 651 + 10 + 10 = 671 (viga de 14 cm de
    # um lado e de 19 do outro), VT310A 327 + 20 = 347 (14 e 14), VT302A 254 + 20 = 274; a tabela de vigotas da
    # entrega dá LapE = LapD = 10
    from estructo.lajes import trelicada as tl
    assert tl.apoio_na_viga(0.14, 0.10) == 10 and tl.apoio_na_viga(0.19, 0.10) == 10
    assert 651 + tl.apoio_na_viga(0.14, 0.10) + tl.apoio_na_viga(0.19, 0.10) == 671
    assert tl.apoio_na_viga(0.08, 0.10) == 8           # nunca além da face de fora da viga
    assert tl.apoio_na_viga(0.14, 0.0) == 7             # 0: metade da largura (regra antiga)


def test_vao_livre_meio_centimetro_para_cima():
    # D-1393: OBRA-3 L305, eixos 2,5105 e 6,9555 com vigas de 19 cm: 4,445 − 0,19 = 4,255 m → 426 cm (TQS 446 = 426
    # + 20); o round do Python dava 425
    from estructo.lajes import trelicada as tl
    assert tl._cm_acima_do_meio(6.9555 - 0.095 - (2.5105 + 0.095)) == 426
    assert tl._cm_acima_do_meio(6.51) == 651


def test_vigota_da_faixa_estreita_do_degrau_de_eixo_a_eixo():
    # D-1393: OBRA-3 L304, faixa do degrau de 32,5 cm (menor que o intereixo): o TQS mede a vigota de eixo a eixo
    # (VT304A 178 = 7 + 164 + 7 nas vigas de 14 cm); nas faixas largas o apoio é de 10 cm
    proj, ed, tipo, laje = _l_trelicada()
    pts = rc.contorno_ortogonal(laje.contorno)
    subs = [rc.painel_do_retangulo(tipo, laje, r, "x", lambda v: 0.03, 2.0, exige=("x0", "x1"))
            for r in rc.retangulos(pts, "x")]
    tr = rc.trechos_do_contorno(subs, "x", [1.5, 3.5], 0.10, 0.42)
    assert tr[1.5] == [(0.1, 5.9, 10, 10)]
    assert tr[3.5] == [(0.1, 3.9, 10, 10)]                # faixa de 1 m: larga, 10 cm
    tr = rc.trechos_do_contorno(subs, "x", [3.5], 0.10, 1.20)
    assert tr[3.5] == [(0.1, 3.9, 10, 10)]                # b/2 das vigas de 20 = 10 também (eixo a eixo)


def _u_trelicada(carga=1.0):
    """Treliçada em U (vigotas em x), vigas rígidas de 20 cm: y 0..2 com vão 0..9 e, em y 2..5, duas pernas, x 0..3 e x 5..9."""
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo.formas_nervura import FormaNervura
    from test_grelha_pavimento import _pilar
    ed = Edificio("Recortada", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                           Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund, tipo = ed.pavimentos
    pts = [(0.0, 0.0), (9.0, 0.0), (9.0, 5.0), (5.0, 5.0), (5.0, 2.0), (3.0, 2.0), (3.0, 5.0), (0.0, 5.0)]
    for i, p in enumerate(pts, start=1):
        _pilar(ed, f"P{i}", *p, fund, fund)
    for i, par in enumerate(zip(pts, pts[1:] + pts[:1]), start=1):
        tipo.vigas.append(el.Viga(f"V{i}", b=0.20, h=3.0, pontos=sorted(par), sem_peso_proprio=True))
    forma = FormaNervura("TR12", "Teste", "unidirecional", 0.12, 0.42, 0.30, 0.33)
    laje = el.Laje("L1", tipo="Treliçada", contorno=pts, espessura=0.16, nervura=el.NervuraLaje(forma, 0.04, 0.0, 0.0))
    laje.cargas.append(el.CargaAplicada(valor=carga, descricao="revestimento"))
    tipo.lajes.append(laje)
    return Projeto(edificios=[ed]), ed, tipo, laje


def test_trechos_da_laje_em_u_tem_as_duas_pernas():
    _proj, _ed, tipo, laje = _u_trelicada()
    subs = [rc.painel_do_retangulo(tipo, laje, r, "x", lambda v: 0.03, 2.0, exige=("x0", "x1"))
            for r in rc.retangulos(rc.contorno_ortogonal(laje.contorno), "x")]
    tr = rc.trechos_do_contorno(subs, "x", [1.0, 2.0, 4.0])
    assert tr[1.0] == [(0.1, 8.9, 10, 10)]
    assert tr[2.0] == [(0.1, 8.9, 10, 10)]                          # na divisa, só o primeiro retângulo
    assert sorted(tr[4.0]) == [(0.1, 2.9, 10, 10), (5.1, 8.9, 10, 10)]


def test_trelicada_em_u_tem_vigota_nas_duas_pernas():
    """AUD (24/12/2026): a perna da direita ficava sem vigota nem aviso. Oráculo: vigota biapoiada, M = q·i·l²/8 com l entre
    eixos (3 e 4 m), cada perna com o momento do próprio vão."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.lajes import esforcos as es
    from estructo.lajes import processamento as lpr
    from estructo.vigas import processamento as vp
    q, i = 1.0, 0.42
    proj, ed, tipo, laje = _u_trelicada(q)
    proc = vp.resolver_grelha(proj, ed, tipo.id)
    proc.combinacoes = [cm.CombinacaoAnalise("PERM", cb.ELU, (("Permanente", 1.0),), "teste")]
    lp = lpr.processar_pavimento(proj, ed, tipo.id, proc=proc).lajes[laje.id]
    assert lp.ok, lp.erro
    vs = lp.trelicada.vigotas
    acima = sorted({v.coord for v in vs if v.coord > 2.0})
    assert acima
    for c in acima:
        assert sorted(v.trecho[:2] for v in vs if v.coord == c) == [(0.1, 2.9), (5.1, 8.9)]
    assert all(v.trecho[:2] == (0.1, 8.9) for v in vs if v.coord < 2.0)
    # a linha a uma distância das vigotas de 9 m, que carregam as vizinhas pela capa: a barra da grelha sozinha
    subs = [rc.painel_do_retangulo(tipo, laje, r, "x", lambda v: 0.03, 2.0, exige=("x0", "x1"))
            for r in rc.retangulos(rc.contorno_ortogonal(laje.contorno), "x")]
    for perna in subs[1:]:
        linhas = {round(f.coord, 2): f.m_linha for f in es.momentos(proc, perna, 0.40).faixas["x"]}
        vao = perna.x1 - perna.x0
        assert linhas[4.41] == pytest.approx(q * i * vao ** 2 / 8, rel=0.10)
    # o Md agrupado também é só da própria perna: a de 4 m pede mais que a de 3 m
    esq, dir_ = sorted((v for v in vs if v.coord == acima[-2]), key=lambda v: v.trecho[0])
    assert esq.md < 0.95 * dir_.md
    assert sum(t.quantidade for t in lp.trelicada.tipos) == len(vs)
