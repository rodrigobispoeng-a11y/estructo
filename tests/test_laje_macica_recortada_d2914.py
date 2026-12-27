"""VI.10e5 (24/12/2026, D-2914 e D-2915): armadura da laje maciça de contorno recortado. Oráculos à mão, sem o código do
Estructo. Vigas 20 × 50 com cobrimento de 3 cm: a ponta da barra passa do eixo da viga 10 − 3 = 7 cm.

1. TRAPÉZIO (0; 0) (4; 0) (4; 3) (0; 2), quatro vigas. A viga de cima sobe 1 m em 4 m: tg θ = 0,25, cos θ = 4/√17 = 0,97014.
   - barra em y na linha x: do eixo de baixo − 0,07 ao eixo de cima (2 + x/4) + 0,07/0,97014 = + 0,07216: comprimento
     2,14216 + x/4;
   - s = 12,5 cm entre as faces 0,10 e 3,90 (3,80 m): 1.ª em 0,1625, última em 3,8375, (3,675)/0,125 = 29,4 → 30 vãos, 31 barras;
     comprimentos 2,14216 + 0,040625 = 2,1828 → 219 cm e 2,14216 + 0,959375 = 3,1015 → 311 cm, em progressão (2,966 cm
     por barra);
   - em x: a tira de y = 0 a 2 tem as pontas paralelas: 4,00 + 2 × 0,07 = 4,14 m; na de cima, de y = 2 a 3, a barra vai da
     viga inclinada (x = 4·(y − 2)) à viga da direita; com sen θ = 0,2425 a ponta entra na viga até a largura dela, 20 cm:
     em y = 2,5, de 2,00 − 0,20 a 4,07: 2,27 m.

2. L: (0; 0) (6; 0) (6; 2) (3; 2) (3; 5) (0; 5), seis vigas. Barras em x: a tira de baixo (y de 0 a 2) com 6,14 m e a de cima
   (y de 2 a 5) com 3,14 m. Em y: x de 0 a 3 com 5,14 m e x de 3 a 6 com 2,14 m. Menor vão livre de contorno: em x o maior vão
   das tiras é 6,00 e em y é 5,00 → lx = 5,00 m.

3. JUNTA SEM VIGA da rampa (1,00 m de largura) com o patamar mais largo (2,00 m): o lado do patamar é continuidade na
   largura da rampa e borda livre no resto; a barra corrida passa da junta ℓb = (ø/4)·fyd/fbd. Com fck 20: fctd = 0,7 × 0,3 ×
   20^(2/3)/1,4 = 1,1052 MPa, fbd = 2,25 × 1,1052 = 2,4868 MPa, fyd = 434,78 MPa → ℓb = 43,71 ø; ø 6,3: 27,54 cm.

4. FAIXA biapoiada com um lado livre inclinado: (0; 0) (3; −0,10) (3; 1,20) (0; 1,20), vigas em x = 0 e x = 3, os outros lados
   livres: por equilíbrio, o momento da seção do meio (largura 1,25 m) é q·ℓ²/8 vezes a largura média, com ℓ = 3,00 m entre
   eixos. PP = 25 × 0,12 = 3,00 + 3,00 (revestimento) = 6,00 kN/m²; Md = 1,4 × 6,00 × 9/8 = 9,45 kN·m/m.
"""
from __future__ import annotations

import math
from dataclasses import replace
from types import SimpleNamespace

import pytest

from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as dm
from estructo.lajes import macica_recortada as mr
from estructo.lajes import painel as pn
from estructo.lajes import processamento as lpr
from estructo.modelo import Criterio, Edificio, NivelAuxiliar, Pavimento, Projeto
from estructo.modelo import elementos as el
from tests.test_grelha_pavimento import _pilar

TRAPEZIO = [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 2.0)]
EM_L = [(0.0, 0.0), (6.0, 0.0), (6.0, 2.0), (3.0, 2.0), (3.0, 5.0), (0.0, 5.0)]


def _edificio():
    ed = Edificio("M", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    return Projeto(edificios=[ed]), ed, *ed.pavimentos


def _caso(contorno, com_viga=None, h=0.12, carga=3.0):
    """A laje `contorno` com viga nos lados `com_viga` (índices; None = todos) e pilar em cada vértice com viga."""
    proj, ed, fund, cob = _edificio()
    n = len(contorno)
    lados = list(range(n)) if com_viga is None else com_viga
    vertices = sorted({k for i in lados for k in (i, (i + 1) % n)})
    for k in vertices:
        _pilar(ed, f"P{k + 1}", *contorno[k], fund, fund)
    for i in lados:
        cob.vigas.append(el.Viga(f"V{i + 1}", b=0.20, h=0.50, pontos=[contorno[i], contorno[(i + 1) % n]]))
    laje = el.Laje("L1", tipo="Maciça", contorno=[tuple(p) for p in contorno], espessura=h)
    laje.cargas.append(el.CargaAplicada(valor=carga, descricao="revestimento"))
    cob.lajes.append(laje)
    return proj, ed, cob


def _processar(proj, ed, cob, nome="L1"):
    res = lpr.processar_pavimento(proj, ed, cob.id)
    return next(lp for lp in res.lajes.values() if lp.nome == nome)


def _contorno(pts, com_viga=None):
    vigas = [el.Viga(f"V{i + 1}", b=0.20, h=0.50, pontos=[p, q]) for i, (p, q) in enumerate(zip(pts, pts[1:] + pts[:1]))
             if com_viga is None or i in com_viga]
    laje = el.Laje("L1", tipo="Maciça", contorno=pts, espessura=0.12)
    return mr.contorno(SimpleNamespace(vigas=vigas), laje, lambda v: 0.03, 0.025)


def _corrida(tira, s=0.125):
    cam = dm.Camada("positivo", tira.d, dm.INFERIOR, bitola=6.3, espacamento=s)
    return mr._corridas(tira, cam, lambda ap: 0, 0.0, 0.2, 0.25, tira.d, False)


def test_trapezio_barras_de_comprimento_variavel_junto_da_viga_inclinada():
    c = _contorno(TRAPEZIO)
    assert len(c.tiras["y"]) == 1
    pos = _corrida(c.tiras["y"][0])
    f = pos.faixas[0]
    assert f.variavel and f.quantidade == 31
    comprimentos = [am._cm(b - a) for _t, a, b in f.barras]
    assert (comprimentos[0], comprimentos[-1]) == (219, 311)
    assert f.barras[0][0] == pytest.approx(0.1625) and f.barras[-1][0] == pytest.approx(3.8375)
    assert all(b > a for a, b in zip(comprimentos, comprimentos[1:]))
    assert pos.trechos[1] == math.ceil(sum(comprimentos) / 31 - 1e-9)       # a tabela leva o comprimento médio


def test_trapezio_barras_paralelas_aos_eixos():
    c = _contorno(TRAPEZIO)
    baixo, cima = c.tiras["x"]
    assert (baixo.t0, baixo.t1, cima.t0, cima.t1) == pytest.approx((0.0, 2.0, 2.0, 3.0))
    pos = _corrida(baixo)
    assert not pos.faixas[0].variavel and pos.comprimento_cm == 414
    t, a, b = min(_corrida(cima, 0.10).faixas[0].barras, key=lambda q: abs(q[0] - 2.5))
    assert a == pytest.approx(4 * (t - 2) - 0.20) and b == pytest.approx(4.07)


def test_l_uma_faixa_por_tira_do_contorno():
    c = _contorno(EM_L)
    assert [_corrida(q).comprimento_cm for q in c.tiras["x"]] == [614, 314]
    assert [_corrida(q).comprimento_cm for q in c.tiras["y"]] == [514, 214]
    laje = el.Laje("L1", tipo="Maciça", contorno=EM_L, espessura=0.12)
    p = mr.painel_da_laje(laje, c, 2.0)
    assert p.lx == pytest.approx(5.0) and not p.uma_direcao


@pytest.fixture(scope="module")
def em_l():
    proj, ed, cob = _caso(EM_L)
    return ed, cob, _processar(proj, ed, cob)


def test_l_sai_com_positivos_e_negativo_em_cada_viga(em_l):
    lp = em_l[2]
    assert lp.erro is None
    x = {p.comprimento_cm for p in lp.armacao.posicoes if p.face == dm.INFERIOR and p.direcao == "x"}
    dobras = next(p.trechos[0] + p.trechos[2] for p in lp.armacao.posicoes if p.face == dm.INFERIOR and p.direcao == "x")
    assert x == {614 + dobras, 314 + dobras}
    bordas = [f for p in lp.armacao.posicoes if p.papel == dm.NEGATIVA_BORDA for f in p.faixas]
    assert len(bordas) == 6                                                  # uma faixa por lado do L
    assert lp.dimensionamento.ok


def test_l_nenhuma_barra_sai_da_laje(em_l):
    from shapely.geometry import LineString, Polygon
    fora = Polygon(EM_L).buffer(0.10 - 0.03 + 1e-3, join_style=2)            # a face de fora das vigas menos o cobrimento
    for p in em_l[2].armacao.posicoes:
        for f in p.faixas:
            k = 1 if f.direcao == "x" else 0
            for q in f.barras or [(f.eixo[0][k], f.eixo[0][1 - k], f.eixo[1][1 - k])]:
                linha = [(q[1], q[0]), (q[2], q[0])] if f.direcao == "x" else [(q[0], q[1]), (q[0], q[2])]
                assert fora.covers(LineString(linha)), (p.papel, linha)


def test_retangulo_pela_recortada_igual_ao_painel(monkeypatch):
    """O retângulo passado pela solução recortada dá a mesma armadura do painel, que tem os oráculos dele (sem separar as
    demais faixas, o que a recortada só faz entre tiras)."""
    pts = [(0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0)]
    parametros = lpr.parametros
    monkeypatch.setattr(lpr, "parametros", lambda *a: replace(parametros(*a), faixas_economia_minima=1.0))

    def resumo(lp):
        assert lp.erro is None
        cams = sorted((c.papel, c.direcao, c.lado, round(c.md, 6), c.bitola, c.espacamento) for c in lp.dimensionamento.camadas)
        return cams, sorted((p.papel, f.direcao, p.bitola, p.espacamento, p.comprimento_cm, f.quantidade)
                            for p in lp.armacao.posicoes for f in p.faixas)
    direto = resumo(_processar(*_caso(pts)))
    original = pn.painel

    def recusar(*a, **k):
        if a[0] is None:                                                     # só a triagem de `_macicas_recortadas`
            raise pn.ErroContorno("teste")
        return original(*a, **k)
    monkeypatch.setattr(pn, "painel", recusar)
    assert resumo(_processar(*_caso(pts))) == direto


def test_faixa_biapoiada_com_o_lado_livre_inclinado():
    proj, ed, cob = _caso([(0.0, 0.0), (3.0, -0.10), (3.0, 1.20), (0.0, 1.20)], com_viga=[1, 3])
    # D-4172: com 70 % do contorno livre a regra do TQS a trata como balanço (12 cm, γn = 1,35); o oráculo é o da biapoiada, sem o γn
    proj.criterios.append(Criterio("lajes_balanco_fracao_livre", 1.0, "edifício", ed.id))
    lp = _processar(proj, ed, cob)
    assert lp.erro is None and lp.gama_n == 1.0
    # menos que a barra biapoiada pelo giro que a viga de borda prende; o pico da linha, até 15 % acima da média
    assert 0.80 * 9.45 <= lp.momentos.positivo["x"] <= 1.15 * 9.45
    papeis = {p.papel for p in lp.armacao.posicoes}
    assert am.PAPEL_U_BORDA_LIVRE in papeis and am.PAPEL_BORDA_LIVRE in papeis
    inclinada = [p for p in lp.armacao.posicoes if p.papel == am.PAPEL_BORDA_LIVRE
                 and abs(p.faixas[0].eixo[0][1] - p.faixas[0].eixo[1][1]) > 0.05]
    assert len(inclinada) == 1                                               # as barras do U seguem o lado inclinado


def test_lado_em_parte_sobre_viga():
    """Retângulo 4 × 3 m com a viga do lado de cima só até x = 2,50: o resto dele é borda livre."""
    proj, ed, cob = _caso([(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)], com_viga=[0, 1, 3])
    _pilar(ed, "P9", 2.5, 3.0, ed.pavimentos[0], ed.pavimentos[0])
    cob.vigas.append(el.Viga("V9", b=0.20, h=0.50, pontos=[(0.0, 3.0), (2.5, 3.0)]))
    lp = _processar(proj, ed, cob)
    assert lp.erro is None
    de_cima = [q for q in lp.partes if q.trecho is not None and abs(q.trecho.normal[1] - 1) < 1e-9]
    assert [q.trecho.apoio.viga for q in de_cima] == ["V9"]
    u = [f for p in lp.armacao.posicoes if p.papel == am.PAPEL_U_BORDA_LIVRE for f in p.faixas]
    assert len(u) == 1 and 2.5 < u[0].inicio[0] < u[0].fim[0] < 4.0


def _rampa_e_patamar():
    """Rampa R1 (x de 0 a 4, y de 0 a 1) que chega no patamar L1 (x de 4 a 5, y de 0 a 2), como na D-2910."""
    proj, ed, fund, tipo = _edificio()
    for nome, y in (("P1", -0.5), ("P2", 2.5)):
        _pilar(ed, nome, 5.0, y, fund, fund)
    tipo.niveis_auxiliares = [NivelAuxiliar(1, 1.20, "Patamar")]
    tipo.vigas.append(el.Viga("VP", b=0.20, h=0.40, pontos=[(5.0, -0.5), (5.0, 2.5)], nivel_auxiliar=1))
    tipo.lajes += [
        el.Laje("R1", contorno=[(0.0, 0.0), (4.0, 0.0), (4.0, 1.0), (0.0, 1.0)], espessura=0.12,
                rampa=[2.40, 1.20, 1.20, 2.40], rampa_apoiada=[True, False]),
        el.Laje("L1", contorno=[(4.0, 0.0), (5.0, 0.0), (5.0, 2.0), (4.0, 2.0)], espessura=0.12, nivel_auxiliar=1)]
    return proj, ed, tipo


def test_junta_da_rampa_com_o_patamar_sem_viga():
    proj, ed, tipo = _rampa_e_patamar()
    res = lpr.processar_pavimento(proj, ed, tipo.id)
    rampa, patamar = (next(lp for lp in res.lajes.values() if lp.nome == n) for n in ("R1", "L1"))
    assert rampa.erro is None and patamar.erro is None
    assert rampa.painel.apoios["x1"].vizinha == "L1" and not rampa.painel.apoios["x1"].livre
    # um negativo só, contínuo sobre a junta, na largura da rampa
    neg = [(p, f) for lp in (rampa, patamar) for p in lp.armacao.posicoes if p.papel == dm.NEGATIVA_CONTINUIDADE for f in p.faixas]
    assert len(neg) == 1
    (x0, _), (x1, _) = neg[0][1].eixo
    assert x0 < 4.0 < x1 <= 5.0 + 0.07 + 1e-6 and 0.0 < neg[0][1].inicio[1] < neg[0][1].fim[1] < 1.0
    # o U da borda livre do patamar só fora da largura da rampa, e nenhum da rampa na junta
    us = [f for p in patamar.armacao.posicoes if p.papel == am.PAPEL_U_BORDA_LIVRE for f in p.faixas if f.lado == "x0"]
    assert len(us) == 1 and 1.0 < us[0].inicio[1] < us[0].fim[1] < 2.0
    assert not [f for p in rampa.armacao.posicoes if p.papel == am.PAPEL_U_BORDA_LIVRE for f in p.faixas if f.lado == "x1"]
    # os positivos passam da junta a ancoragem reta inteira
    fck = rampa.dimensionamento.parametros.fck
    fbd = 2.25 * 0.7 * 0.3 * fck ** (2 / 3) / 1.4
    p = next(p for p in rampa.armacao.posicoes if p.face == dm.INFERIOR and p.direcao == "x")
    assert max(q[0] for q in p.faixas[0].eixo) == pytest.approx(4.0 + p.bitola / 4000 * (500 / 1.15) / fbd, abs=0.011)
    p, f = next((p, f) for p in patamar.armacao.posicoes if p.face == dm.INFERIOR and p.direcao == "x" for f in p.faixas
                if f.inicio[1] < 1.0)
    assert min(q[0] for q in f.eixo) == pytest.approx(4.0 - p.bitola / 4000 * (500 / 1.15) / fbd, abs=0.011)


def test_continuidade_da_recortada_com_a_retangular():
    """O L e uma retangular do outro lado da viga x = 0: um negativo sobre a viga, sem o de borda dela nas duas."""
    proj, ed, cob = _caso(EM_L)
    fund = ed.pavimentos[0]
    for nome, y in (("P11", 0.0), ("P12", 5.0)):
        _pilar(ed, nome, -3.0, y, fund, fund)
    for nome, pts in (("V11", [(-3, 0), (0, 0)]), ("V12", [(-3, 5), (0, 5)]), ("V13", [(-3, 0), (-3, 5)])):
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=[tuple(map(float, q)) for q in pts]))
    cob.lajes.append(el.Laje("L2", tipo="Maciça", contorno=[(-3.0, 0.0), (0.0, 0.0), (0.0, 5.0), (-3.0, 5.0)], espessura=0.12))
    res = lpr.processar_pavimento(proj, ed, cob.id)
    lajes = {lp.nome: lp for lp in res.lajes.values()}
    assert [lp.erro for lp in lajes.values()] == [None, None]
    cont = [f for lp in lajes.values() for p in lp.armacao.posicoes if p.papel == dm.NEGATIVA_CONTINUIDADE for f in p.faixas]
    assert len(cont) == 1 and cont[0].eixo[0][0] < 0.0 < cont[0].eixo[1][0]
    assert not [f for lp, lado in ((lajes["L1"], "x0"), (lajes["L2"], "x1")) for p in lp.armacao.posicoes
                if p.papel == dm.NEGATIVA_BORDA for f in p.faixas if f.lado == lado]


def test_furo_e_pilar_solto_ficam_recusados():
    proj, ed, cob = _caso(EM_L)
    cob.lajes[0].furos = [[(1.0, 1.0), (1.5, 1.0), (1.5, 1.5), (1.0, 1.5)]]
    assert "furo em laje de contorno recortado" in _processar(proj, ed, cob).erro


@pytest.fixture(scope="module")
def trapezio():
    """As plantas e a laje processada do trapézio do oráculo 1."""
    from estructo.aplicacoes import laje_desenho as ld
    proj, ed, cob = _caso(TRAPEZIO)
    calculadas = {}
    docs, _av = ld.documentos(proj, ed, calculadas=calculadas)
    return docs, next(iter(calculadas[cob.id].lajes.values())), ed


def test_planta_traz_a_barra_de_comprimento_variavel(trapezio):
    docs, lp, _ed = trapezio
    da_laje = [o.ferro for o in docs[0].objetos if o.ferro is not None]
    variaveis = [f for f in da_laje if f.comprimento_variavel]
    assert variaveis and len(da_laje) == sum(len(p.faixas) for p in lp.armacao.da_face(dm.INFERIOR))
    # desenhadas paralelas aos eixos, e a em y chega à viga inclinada na posição em que está: 2,14216 + x/4 (oráculo 1)
    f = next(f for f in variaveis if abs(f.pontos[1][0] - f.pontos[2][0]) < 1e-9)
    x, y0, y1 = f.pontos[1][0], *sorted((f.pontos[1][1], f.pontos[2][1]))
    assert y1 - y0 == pytest.approx(2.14216 + x / 4, abs=0.011)


def test_3d_cada_barra_com_o_comprimento_dela_e_dentro_do_concreto(trapezio):
    """No 3D as barras em y vão de 2,14216 + x/4 (eixo da dobra: ø a menos no reto) e nenhuma sai da laje com as vigas. O cálculo
    escolheu c/15: a 1.ª em 0,10 + 0,075 = 0,175, a última em 3,825; 3,65/0,15 = 24,3 → 25 vãos, 26 barras."""
    from shapely.geometry import Point, Polygon
    from estructo.colisao import colocacao as cc
    docs, _lp, _ed = trapezio
    barras, hospedeiros = cc.barras_laje(docs[0])[:2]
    em_y = [b for b in barras if len({round(p[0], 6) for p in b.pontos}) == 1]
    assert len(em_y) == 26
    for b in em_y:
        ys = [p[1] for p in b.pontos]
        assert max(ys) - min(ys) == pytest.approx(2.14216 + b.pontos[0][0] / 4 - b.bitola / 1000, abs=0.011)
    lajes = [h for h in hospedeiros if h.papel == "laje"]
    vigas = [h for h in hospedeiros if h.papel == "viga"]
    assert len(lajes) == 1 and len(vigas) == 4
    fora = Polygon(lajes[0].contorno).buffer(1e-6)
    # à mão, da face de fora das vigas de 20 cm: área do trapézio 10 m² + 0,10 × perímetro (4 + 3 + √17 + 2), a menos dos cantos
    assert 10.0 + 0.1 * (9 + math.sqrt(17)) - 0.02 < fora.area < 10.0 + 0.1 * (9 + math.sqrt(17)) + 0.06
    assert all(fora.contains(Point(p[:2])) and -0.12 < p[2] < 0.0 for b in barras for p in b.pontos)


def test_memoria_resumo_e_incendio_usam_a_tira_de_cada_camada(em_l):
    from estructo.lajes.memoria import memoria_laje
    lp = em_l[2]
    itens = memoria_laje(lp)
    assert "contorno recortado (D-2914)" in itens[0].linhas[0]
    tiras = [i.titulo for i in itens if ", tira de " in i.titulo]
    assert len(tiras) == len([c for c in lp.dimensionamento.camadas if c.face == dm.INFERIOR])
    assert any("tira de y = 0,00 a 2,00 m" in t for t in tiras) and any("tira de y = 2,00 a 5,00 m" in t for t in tiras)
    apoios = mr.apoios_da_laje(lp)
    assert sorted(a.viga for a in apoios) == [f"V{i}" for i in range(1, 7)]


def test_pilar_parede_ao_lado_de_viga_curta_e_um_trecho_proprio():
    """Lado de 5,00 m: viga de 0 a 0,40 com laje do outro lado, pilar-parede de 0,40 a 4,60 sem laje além, viga igual até 5,00.
    O trecho do pilar não herda a continuidade da viga. Com um pilar de 0,20 m entre as vigas, ele é só o nó delas e o lado é um só."""
    from estructo.lajes.macica_recortada import _do_lado
    vigas = [el.Viga("VA", b=0.20, h=0.50, pontos=[(0.0, 0.0), (0.4, 0.0)]), el.Viga("VB", b=0.20, h=0.50, pontos=[(4.6, 0.0), (5.0, 0.0)])]
    outra = SimpleNamespace(id="o", nome="LX")
    vizinhos = [((0.4, 0.0), (0.0, 0.0), outra), ((5.0, 0.0), (4.6, 0.0), outra)]
    parede = [("p", "P1", [(0.4, -0.2), (4.6, -0.2), (4.6, 0.0), (0.4, 0.0)])]

    def cob(_v):
        return 0.025
    lado = _do_lado((0.0, 0.0), (5.0, 0.0), vigas, parede, vizinhos, ("l", ()), cob, 0.025)
    assert [(round(a, 2), round(b, 2), ap.viga, ap.vizinha) for a, b, ap in lado] == [
        (0.0, 0.4, "VA", "LX"), (0.4, 4.6, "P1", ""), (4.6, 5.0, "VB", "LX")]
    vigas = [el.Viga("VA", b=0.20, h=0.50, pontos=[(0.0, 0.0), (2.4, 0.0)]), el.Viga("VB", b=0.20, h=0.50, pontos=[(2.6, 0.0), (5.0, 0.0)])]
    curto = [("p", "P1", [(2.4, -0.2), (2.6, -0.2), (2.6, 0.0), (2.4, 0.0)])]
    lado = _do_lado((0.0, 0.0), (5.0, 0.0), vigas, curto, [((5.0, 0.0), (0.0, 0.0), outra)], ("l", ()), cob, 0.025)
    assert [(a, b, ap.viga, ap.vizinha) for a, b, ap in lado] == [(0.0, 5.0, "VA", "LX")]     # vigas iguais em linha: um trecho


def test_nome_da_laje_afastado_dos_textos_nao_sai_do_contorno():
    """A caixa do nome com um texto por cima: o ponto livre mais perto é 0,30 m abaixo, fora da laje; dentro dela só há lugar mais longe."""
    from estructo.aplicacoes import laje_desenho as ld
    contorno = [(0.0, 0.0), (3.0, 0.0), (3.0, 1.0), (0.0, 1.0)]
    nome = [(0.2, 0.1, 0.6, 0.3)]
    ocupado = [(0.0, 0.05, 0.7, 1.0)]

    def bate(r, outros):
        return any(r[0] < q[2] and q[0] < r[2] and r[1] < q[3] and q[1] < r[3] for q in outros)

    def dentro(dx, dy):
        return ld._cabe_no_contorno((0.2 + dx, 0.1 + dy, 0.6 + dx, 0.3 + dy), contorno)
    livre = ld._posicao_livre_mais_perto(nome, ocupado, [], 0.0, bate)
    assert livre[2] == pytest.approx(-0.25)
    livre = ld._posicao_livre_mais_perto(nome, ocupado, [], 0.0, bate, dentro=dentro)
    assert livre[1:] == pytest.approx((0.5, 0.0))


ABA_CURTA = [(0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (3.0, 4.0), (3.0, 5.2), (0.0, 5.2)]      # o negativo do topo alcança o canto
EM_Z = [(0.0, 0.0), (4.0, 0.0), (4.0, 2.0), (7.0, 2.0), (7.0, 6.0), (3.0, 6.0), (3.0, 4.0), (0.0, 4.0)]


@pytest.mark.parametrize("pts, com_viga, h", [
    (EM_L, None, 0.12), (EM_L, [0, 1, 3, 4, 5], 0.12), (EM_L, [0, 1, 2, 4, 5], 0.12), (ABA_CURTA, None, 0.15), (EM_Z, None, 0.15),
    ([(0.0, 0.0), (5.0, 0.0), (3.0, 4.0), (0.0, 4.0)], [0, 2, 3], 0.12)],
    ids=["L", "L sem V3", "L sem V4", "L de aba curta", "Z", "lado livre inclinado"])
def test_todo_momento_negativo_da_grelha_tem_aco_em_cima(pts, com_viga, h):
    """No canto reentrante e junto da borda livre inclinada o negativo passa dos lados. Aqui a envoltória é lida ponto a ponto, sem o
    código das zonas, e todo ponto de momento acima do que o concreto de 12 cm resiste sozinho tem de estar sobre barras de cima com o As dele: flexão simples no bloco retangular de 17.2.2, As = b·0,8x·0,85·fcd/fyd, com
    d = h − 2,5 cm − 0,63/2 e Md = 0,85·fcd·0,8x·(d − 0,4x).
    À mão, com fck 30 (NBR 6118 24.5): fctk,inf = 0,7 × 0,3 × 30^(2/3) = 2,0275 MPa; σ = 0,85 × 2,0275/1,68 = 1,0258 MPa;
    W = 0,12²/6 = 0,0024 m³ → 2,462 kN·m/m (com 15 cm, (15/12)² vezes)."""
    from estructo.lajes import esforcos as es
    from estructo.vigas import processamento as vpr
    proj, ed, cob = _caso(pts, com_viga, h=h)
    proc = vpr.resolver_grelha(proj, ed, cob.id)
    lp = next(iter(lpr.processar_pavimento(proj, ed, cob.id, proc=proc).lajes.values()))
    assert lp.erro is None
    par = lp.dimensionamento.parametros
    assert par.fck == 30 and mr.momento_sem_armadura(0.12, 30.0) == pytest.approx(2.462, abs=0.001)
    barras = []
    for p in lp.armacao.posicoes:
        for f in p.faixas if p.face == dm.SUPERIOR else ():
            k, n = (0 if f.direcao == "x" else 1), f.quantidade
            iguais = [(f.inicio[1 - k] + (f.fim[1 - k] - f.inicio[1 - k]) * i / max(n - 1, 1), *sorted((f.eixo[0][k], f.eixo[1][k])))
                      for i in range(n)]
            barras += [(f.direcao, *q, p, id(f)) for q in f.barras or iguais]
    elu = [c for c in proc.combinacoes if c.finalidade == es.cb.ELU]
    maior, sigma, d_util, limite = 0.0, 0.85 * 30000.0 / 1.4, h - 0.025 - 0.0063 / 2, 2.462 * (h / 0.12) ** 2

    def as_a_mao(m):
        y = d_util - math.sqrt(d_util ** 2 - 2 * m / sigma)                 # 0,8x
        return y * sigma / (500000.0 / 1.15) * 1e4
    for b in proc.snapshot.barras:
        d = es._direcao(b) if b.tipo == "grelha_laje" else None
        if d is None or not b.largura_tributaria:
            continue
        ests = es.cm.estacoes(proc.snapshot, b.id)
        my = es.cm.esforco_nas_combinacoes(proc.snapshot, proc.resultados, elu, [(b.id, ests)], 4)
        for k, q in enumerate(es.cm.pontos_da_barra(proc.snapshot, b.id, ests)):
            m = max(my[c][k] for c in range(len(elu))) / b.largura_tributaria
            borda = min(math.dist(q[:2], [v + max(0.0, min(1.0, ((q[0] - s.a[0]) * (s.b[0] - s.a[0]) + (q[1] - s.a[1]) * (s.b[1] - s.a[1]))
                                                           / s.comprimento ** 2)) * (w - v) for v, w in zip(s.a, s.b)])
                        for s in lp.partes[0].contorno.lados)
            if m <= limite or borda < 0.101:                     # dentro da viga de 20 cm: vale o momento da face
                continue
            maior = max(maior, m)
            u, t = (q[0], q[1]) if d == "x" else (q[1], q[0])
            ha = {i: math.pi * p.bitola ** 2 / 400 / p.espacamento for d_, t_, a, e, p, i in barras
                  if d == d_ and abs(t - t_) <= p.espacamento / 2 + 0.012 and a - 0.01 <= u <= e + 0.01}
            assert sum(ha.values()) >= 0.98 * as_a_mao(m), (d, q[:2], m, ha)
    assert maior > 5.0
    internas = [c for c in lp.dimensionamento.camadas if c.papel == dm.NEGATIVA_INTERNA]
    assert internas and all(c.ok and c.as_efetiva >= c.as_calc for c in internas)


def test_momento_que_nao_cabe_recusa_a_laje_inteira():
    """Na mesma laje com 12 cm o momento do canto não cabe com armadura simples: sai a recusa, sem armadura pela metade."""
    lp = _processar(*_caso(ABA_CURTA, h=0.12))
    assert "não cabe" in lp.erro and lp.armacao is None and not lp.partes


def _perna(b):
    return [(0.0, 0.0), (6.0, 0.0), (6.0, b), (b, b), (b, 5.0), (0.0, 5.0)]


LADO_CURTO = [(0.0, 0.0), (6.0, 0.0), (6.0, 0.8), (1.6, 0.8), (1.6, 5.0), (0.6, 5.0), (0.6, 0.5), (0.0, 0.5)]      # y1 do canto só até x = 0,60


@pytest.mark.parametrize("d2463", [False, True], ids=["padrão antigo", "padrão do produto"])
@pytest.mark.parametrize("contorno", [_perna(0.7), _perna(0.8), _perna(0.9), LADO_CURTO], ids=["0,70", "0,80", "0,90", "lado curto"])
def test_barra_de_canto_fica_dentro_da_perna_estreita(contorno, d2463):
    """D-4176: a região do canto (ℓx/5 = 1,00 m, com o ℓx da laje inteira) é maior que a perna de 0,80 m, e a barra de canto passava do
    contorno. Toda barra de cima fica no contorno até a face de fora das vigas."""
    from shapely.geometry import LineString, Polygon
    from estructo import criterios as cr
    proj, ed, cob = _caso(contorno, h=0.12)
    if d2463:
        proj.criterios += [Criterio(chave, d.padrao, "edifício", ed.id) for chave, d in cr.PADROES_NOVOS_D2463.items()]
    proj.criterios += [Criterio(chave, valor, "edifício", ed.id) for chave, valor in (
        ("lajes_canto_armadura", True), ("lajes_negativo_de_borda", False))]     # sem o negativo de borda, o canto precisa de barras
    lp = _processar(proj, ed, cob)
    assert lp.erro is None, lp.erro
    fora = Polygon(mr.contorno_externo(lp)).buffer(-0.020)      # as barras param a um cobrimento da face
    de_canto = [f for p in lp.armacao.posicoes if p.papel == "armadura de canto" for f in p.faixas]
    assert de_canto
    for f in de_canto:
        k = 0 if f.direcao == "x" else 1
        a, b = sorted((f.eixo[0][k], f.eixo[-1][k]))
        n = f.quantidade
        for t, u0, u1 in f.barras or [(f.inicio[1 - k] + (f.fim[1 - k] - f.inicio[1 - k]) * i / max(n - 1, 1), a, b) for i in range(n)]:
            pts = [(u0, t), (u1, t)] if k == 0 else [(t, u0), (t, u1)]
            assert LineString(pts).within(fora), (f.chave, f.direcao, pts)


ANEL_COM_CORTE = [(0.0, 0.0), (6.0, 0.0), (6.0, 6.0), (0.0, 6.0), (0.0, 0.0), (0.8, 0.8), (0.8, 5.2), (5.2, 5.2), (5.2, 0.8), (0.8, 0.8)]


def test_o_canto_no_corte_do_anel_nao_perde_a_regiao():
    """D-4176: a laje em anel vem com um corte que liga o contorno de fora ao de dentro (o mesmo segmento nos dois sentidos). Ali o concreto
    é contínuo: a barra que sai do lado de baixo na linha x = 0,40 cruza o corte e vai até o lado de cima, e não até o corte."""
    proj, ed, cob = _caso(ANEL_COM_CORTE, h=0.12)
    laje = cob.lajes[0]
    c = mr.contorno(cob, laje, lambda v: 0.03, 0.025)
    baixo = next(q for q in c.lados if q.a[1] == q.b[1] == 0.0)
    assert mr._limites_do_lado(c, baixo, "y", 0.0)(0.40)[2] < 0.8      # para junto do corte
    assert mr._sem_o_corte(c, baixo, "y")(0.40)[2] > 5.9
    assert mr._sem_o_corte(c, baixo, "y")(3.0)[2] < 0.95        # fora do corte, a perna acaba no lado de dentro


def test_com_uma_barra_na_regiao_a_distribuicao_tambem_para_na_perna():
    """D-4176: com uma só barra de negativo de borda cruzando a região, a faixa própria do canto também fica dentro dela. Perna de 32 cm entre
    eixos (face de fora em x = 4,58): nenhuma barra em y a menos de 3 cm da face."""
    from estructo import criterios as cr
    proj, ed, cob = _caso([(0.0, 0.0), (5.0, 0.0), (5.0, 4.5), (4.68, 4.5), (4.68, 3.0), (0.0, 3.0)], h=0.15, carga=10.0)
    proj.criterios += [Criterio(chave, d.padrao, "edifício", ed.id) for chave, d in cr.PADROES_NOVOS_D2463.items()]
    proj.criterios += [Criterio(chave, True, "edifício", ed.id) for chave in ("lajes_canto_armadura", "lajes_negativo_de_borda")]
    lp = _processar(proj, ed, cob)
    assert lp.erro is None, lp.erro
    ts = [t for p in lp.armacao.posicoes if p.papel == "armadura de canto" for f in p.faixas if f.direcao == "y" and f.chave == "canto x1y1"
          for t in ([q[0] for q in f.barras] or [f.inicio[0], f.fim[0]])]
    assert ts and min(ts) >= 4.58 + 0.03
