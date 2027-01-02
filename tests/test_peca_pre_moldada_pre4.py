"""PRE.4a (24/12/2026): a peça pré-moldada, o que a fábrica produz (comprimento real, folgas, volume e peso).

Oráculo à mão (NBR 9062:2017, 3.1: comprimento da peça = vão livre − folgas; NBR 6118 8.2.2: 25 kN/m³). Pórtico plano com
pilares 40 × 40 nos eixos x = 0, 8 e 16 m e viga 20 × 60 de (0; 0) a (16; 0), folga de 2 cm por ponta (padrão, D-2786):
- vão livre = 8 − 0,20 − 0,20 = 7,60 m; peça = 7,60 − 2 × 0,02 = 7,56 m;
- volume = 0,20 × 0,60 × 7,56 = 0,9072 m³; peso = 25 × 0,9072 = 22,68 kN;
- pilar da fundação (0,00) à cobertura (4,00), embutido 0,60 m: 4,60 m; 0,16 × 4,60 = 0,736 m³; 18,40 kN.
"""
import pytest

from estructo import avisos as av
from estructo import processamento as prc
from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto, adicionar_edificio
from estructo.modelo import elementos as el
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo import pre_moldado as pm
from estructo.modelo import revisoes


def portico(tipo=pm.PRE_MOLDADA, embutido=0.60, repeticoes=1, pontos=((0.0, 0.0), (16.0, 0.0)), xs=(0.0, 8.0, 16.0),
            b=0.20, h=0.60):
    e = Edificio("Galpão", pavimentos=[Pavimento("Fundação", 0.0, 4.0, "Fundação"),
                                       Pavimento("Cobertura", 4.0, 4.0, "Cobertura", repeticoes=repeticoes)],
                 tipo_estrutura=tipo)
    p = Projeto(obra=Obra("X", autores=["A"]))
    adicionar_edificio(p, e)
    fund, cob = e.pavimentos
    for i, x in enumerate(xs, 1):
        q = el.Pilar(f"P{i}", x=x, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id,
                     insercao=el.INSERCOES_PILAR[0], altura_fundacao=embutido)
        el.sincronizar_lances(e, q)
        for lc in q.lances:
            lc.b = lc.h = 0.40
        e.pilares.append(q)
    cob.vigas.append(el.Viga("V1", b=b, h=h, pontos=list(pontos)))
    return p, e


def _vigas(e, crit=()):
    return [x for x in pc.pecas(e, crit) if x.elemento == "viga"]


def _pilares(e, crit=()):
    return [x for x in pc.pecas(e, crit) if x.elemento == "pilar"]


def test_viga_continua_vira_uma_peca_por_vao():
    _p, e = portico()
    a, b = _vigas(e)
    assert (a.nome, b.nome) == ("V1-1", "V1-2")
    for x in (a, b):
        assert x.vao_livre == pytest.approx(7.60)
        assert x.folgas == pytest.approx((0.02, 0.02))
        assert x.comprimento == pytest.approx(7.56)
        assert x.volume == pytest.approx(0.9072)
        assert x.peso == pytest.approx(22.68)
        assert x.quantidade == 1


def test_viga_de_um_vao_so_leva_o_nome_da_viga():
    _p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0))
    assert [x.nome for x in _vigas(e)] == ["V1"]


def test_folga_pelo_criterio():
    _p, e = portico()
    crit = [Criterio("pre_moldados_folga_viga", 0.03, "edifício", e.id)]
    assert _vigas(e, crit)[0].comprimento == pytest.approx(7.54)


def test_secao_variavel_soma_os_trechos():
    """Eixo com vértice em x = 4,00 e o 2º trecho 20 × 80: a peça começa em 0,22; trechos de 3,78 e 7,56 − 3,78 = 3,78 m.
    V = 0,12 × 3,78 + 0,16 × 3,78 = 1,0584 m³."""
    _p, e = portico(pontos=((0.0, 0.0), (4.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0))
    e.pavimentos[1].vigas[0].secoes_trecho = [{"trecho": 1, "b": 0.20, "h": 0.80}]
    x, = _vigas(e)
    assert [(round(t.s0, 6), round(t.s1, 6), t.h) for t in x.trechos] == [(0.0, 3.78, 0.6), (3.78, 7.56, 0.8)]
    assert x.volume == pytest.approx(1.0584)


def test_balanco_acaba_na_ponta_livre_com_uma_folga_so():
    """Balanço de x = 8,20 (face do P2) a 10,00: 1,80 − 0,02 = 1,78 m."""
    _p, e = portico(pontos=((0.0, 0.0), (10.0, 0.0)), xs=(0.0, 8.0))
    a, b = _vigas(e)
    assert not a.balanco and b.balanco
    assert b.folgas == pytest.approx((0.02, 0.0)) and b.comprimento == pytest.approx(1.78)


def test_viga_sobre_o_topo_dos_pilares_passa_por_cima():
    """Topo dos pilares 60 cm abaixo (fundo da viga): a peça vai de face externa a face externa, −0,20 a 16,20 = 16,40 m."""
    _p, e = portico()
    for q in e.pilares:
        q.desnivel_topo = 0.60
    x, = _vigas(e)
    assert x.comprimento == pytest.approx(16.40) and x.folgas == (0.0, 0.0)


def test_viga_sobre_o_topo_e_cortada_no_no_de_definicao():
    """Com um vértice do eixo em x = 8: duas peças com uma folga só entre elas: 8,20 − 0,01 = 8,19 m cada."""
    _p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0), (16.0, 0.0)))
    for q in e.pilares:
        q.desnivel_topo = 0.60
    a, b = _vigas(e)
    assert a.comprimento == pytest.approx(8.19) and b.comprimento == pytest.approx(8.19)
    assert a.folgas == pytest.approx((0.0, 0.01)) and b.folgas == pytest.approx((0.01, 0.0))


def test_viga_do_mezanino_nao_passa_sobre_o_pilar_que_continua():
    """Topo rebaixado só vale onde o pilar termina: no Mezanino o pilar passa e a viga é cortada nas faces, 7,56 m."""
    _p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0))
    e.pavimentos.insert(1, Pavimento("Mezanino", 2.0, 2.0, "Tipo"))
    e.pavimentos[1].vigas.append(el.Viga("V9", b=0.20, h=0.60, pontos=[(0.0, 0.0), (8.0, 0.0)]))
    for q in e.pilares:
        el.sincronizar_lances(e, q)
        q.desnivel_topo = 0.60
        for lc in q.lances:
            lc.b = lc.h = 0.40
    assert {x.nome: round(x.comprimento, 6) for x in _vigas(e)} == {"V9": 7.56, "V1": 8.40}


def test_repeticao_so_a_ultima_passa_sobre_o_topo():
    """Cobertura 3×: nas duas primeiras o pilar continua (7,56 m); na última a viga passa por cima (8,40 m)."""
    _p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0), repeticoes=3)
    for q in e.pilares:
        q.desnivel_topo = 0.60
    assert [(x.nome, x.quantidade, round(x.comprimento, 6)) for x in _vigas(e)] == [("V1", 2, 7.56), ("V1 B", 1, 8.40)]


@pytest.mark.parametrize("caso", ["excecao", "titulo"])
def test_formas_diferentes_nunca_tem_o_mesmo_nome(caso):
    """Com o nome repetido uma prancha se perdia na segunda geração: 0,9072 m³ (20 × 60) e 1,3608 m³ (30 × 60)."""
    from estructo.desenho import etapas_detalhamento as ed
    from estructo.modelo import comandos as cm
    from estructo.modelo import pavimento_tipo as pt
    p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0), repeticoes=3 if caso == "excecao" else 1)
    cob = e.pavimentos[1]
    if caso == "excecao":
        cob.vigas[0].excecoes = {pt.chave(cob.id, 2): {"b": 0.30}}
    else:
        for y in (0.0, 5.0):
            if y:
                for i, x in enumerate((0.0, 8.0), 3):
                    q = el.Pilar(f"P{i}", x=x, y=y, nasce_pavimento_id=e.pavimentos[0].id, morre_pavimento_id=cob.id,
                                 insercao=el.INSERCOES_PILAR[0], altura_fundacao=0.60)
                    el.sincronizar_lances(e, q)
                    for lc in q.lances:
                        lc.b = lc.h = 0.40
                    e.pilares.append(q)
                cob.vigas.append(el.Viga("V2", b=0.30, h=0.60, pontos=[(0.0, y), (8.0, y)]))
        for v in cob.vigas:
            v.titulo_tqs = "VIGA"
    vigas = _vigas(e)
    assert len({x.nome for x in vigas}) == 2 and sorted(round(x.volume, 4) for x in vigas) == [0.9072, 1.3608]
    cm.aplicar(e, ed.pecas_pre_moldadas(p, e).diferenca)
    r = ed.pecas_pre_moldadas(p, e)
    assert r.diferenca.vazia and not r.avisos


def test_viga_com_dobra_nao_se_junta_a_reta_e_avisa():
    """Em L, (0; 0) → (8; 0) → (8; 6) sem apoio no canto: 14 − 0,20 − 0,20 − 0,04 = 13,56 m pelo eixo, como a reta de
    14 m; a dobra de 90° à esquerda fica a 8 − 0,22 = 7,78 m da ponta. São duas fôrmas."""
    _p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0), (8.0, 6.0)), xs=(0.0,))
    fund, cob = e.pavimentos
    for i, (x, y) in enumerate(((8.0, 6.0), (0.0, 20.0), (14.0, 20.0)), 2):
        q = el.Pilar(f"P{i}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id,
                     insercao=el.INSERCOES_PILAR[0], altura_fundacao=0.60)
        el.sincronizar_lances(e, q)
        for lc in q.lances:
            lc.b = lc.h = 0.40
        e.pilares.append(q)
    cob.vigas.append(el.Viga("V2", b=0.20, h=0.60, pontos=[(0.0, 20.0), (14.0, 20.0)]))
    dobrada, reta = _vigas(e)
    assert dobrada.comprimento == pytest.approx(13.56) and reta.comprimento == pytest.approx(13.56)
    (s, giro), = dobrada.dobras
    assert (s, giro) == pytest.approx((7.78, 90.0)) and not reta.dobras
    assert len([g for g in pc.grupos(_vigas(e))]) == 2
    assert [m for c, m in pc.avisos(e) if c == "PRE-09" and "V1" in m and "V2" not in m]
    textos = " ".join(o.anotacao.texto for d in _documentos(e) if d.nome == "V1" for o in d.objetos if o.anotacao)
    assert "778 cm" in textos and "90,0°" in textos


def test_excentricidade_do_trecho_faz_o_degrau_lateral():
    """2º trecho deslocado 10 cm para a esquerda: faces de −0,10 a 0,10 e de 0,00 a 0,20; na peça, 0 a 0,20 e 0,10 a 0,30."""
    _p, e = portico(pontos=((0.0, 0.0), (4.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0))
    e.pavimentos[1].vigas[0].secoes_trecho = [{"trecho": 1, "b": 0.20, "h": 0.60, "exc": 0.10}]
    x, = _vigas(e)
    assert [(t.u0, t.u1) for t in x.trechos] == [pytest.approx((0.0, 0.20)), pytest.approx((0.10, 0.30))]
    assert x.volume == pytest.approx(0.9072)


def test_apoio_dentro_do_outro_vale_a_face_mais_afastada():
    """Pilar de 100 cm e pilar de 40 cm no mesmo ponto (x = 0): 8 − 0,50 − 0,20 − 0,04 = 7,26 m."""
    _p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0, 0.0))
    for lc in e.pilares[2].lances:
        lc.b = lc.h = 1.00
    assert [round(x.comprimento, 6) for x in _vigas(e)] == [7.26]


def test_rebaixo_da_base_nao_conta_como_calice():
    """Rebaixo de 0,50 m sem altura da fundação: a peça tem 4,50 m, sem embutimento, e a Central avisa."""
    _p, e = portico(embutido=0.0)
    for q in e.pilares:
        q.rebaixo_base = 0.50
    assert all(x.comprimento == pytest.approx(4.50) and x.embutimento == 0.0 for x in _pilares(e))
    assert "PRE-08" in [c for c, _m in pc.avisos(e)]


def test_pilar_girado_corta_a_viga_na_face_dele():
    """P1 40 × 40 girado 30° no eixo: a semi-largura na direção da viga é 0,20/cos 30° = 0,2309; 7,56 − 0,0309 = 7,5291 m."""
    import math
    _p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0))
    e.pilares[0].angulo = math.radians(30.0)
    assert _vigas(e)[0].comprimento == pytest.approx(7.80 - 0.20 / math.cos(math.radians(30.0)) - 0.04, abs=2e-3)


def _inclinado(e, q):
    from estructo.modelo import pilar_inclinado as pi
    q.inclinado, q.topo_dx = True, 3.0
    pi.atualizar(e, q)


@pytest.mark.parametrize("forma, h, area", [("Circular", 0.40, 0.125664), ("Retangular", 0.30, 0.12)])
def test_pilar_inclinado_sai_com_a_secao_transversal(forma, h, area):
    """Topo a 3 m para o lado em 4 m de altura: 1/cos α = 5/4. Comprimento (4,00 + 0,60) × 1,25 = 5,75 m; a fôrma tem a
    seção do pilar (40 de largura), e não o corte horizontal dele (50). π·0,20² = 0,125664 m²."""
    _p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0))
    q = e.pilares[0]
    q.forma = forma
    for lc in q.lances:
        lc.h = h
    _inclinado(e, q)
    x = next(p for p in _pilares(e) if p.nome == "P1")
    t, = x.trechos
    assert x.comprimento == pytest.approx(5.75) and x.volume == pytest.approx(area * 5.75, rel=1e-4)
    # o círculo é um polígono de 48 lados de mesma área, um pouco maior que o diâmetro
    assert (t.b, t.h) == pytest.approx((0.40, h), abs=2e-3)


def test_pilar_inclinado_de_dois_lances_nao_tem_degrau_e_le_a_excecao():
    from estructo.modelo import pavimento_tipo as pt
    _p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0), repeticoes=2)
    q = e.pilares[0]
    e.pavimentos.insert(1, Pavimento("Mezanino", 2.0, 2.0, "Tipo"))
    el.sincronizar_lances(e, q)
    for lc in q.lances:
        lc.b = lc.h = 0.40
    _inclinado(e, q)
    x = next(p for p in _pilares(e) if p.nome == "P1")
    assert len(x.trechos) == 3 and all((t.u0, t.u1) == pytest.approx((0.0, 0.40)) for t in x.trechos)
    cob = e.pavimentos[2]
    q.excecoes = {pt.chave(cob.id, 2): {"b": 0.60}}
    x = next(p for p in _pilares(e) if p.nome == "P1")
    assert [round(t.b, 6) for t in x.trechos] == [0.40, 0.40, 0.60]


def test_pilar_inclinado_quebrado_entre_os_lances_avisa():
    _p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0))
    _inclinado(e, e.pilares[0])
    assert "PRE-10" not in [c for c, _m in pc.avisos(e)]
    e.pilares[0].eixo_por_lance = True
    assert [m for c, m in pc.avisos(e) if c == "PRE-10" and "P1" in m and "P2" not in m]


def test_viga_invertida_apoiada_no_topo_do_pilar_passa_por_cima():
    """Viga 60 cm acima do nível: o fundo dela encosta no topo do pilar que termina ali; −0,20 a 8,20 = 8,40 m."""
    _p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0))
    e.pavimentos[1].vigas[0].dfs = -0.60
    assert [round(x.comprimento, 6) for x in _vigas(e)] == [8.40]


def test_curva_de_muitos_pontos_nao_passa_por_reta():
    """Arco de 90° em 3000 segmentos, 0,03° cada um: o giro se soma até 90°, menos o que fica fora da peça nas pontas."""
    import math
    r, n = 10.0, 3000
    pontos = [(r * math.sin(math.pi / 2 * k / n), r - r * math.cos(math.pi / 2 * k / n)) for k in range(n + 1)]
    _p, e = portico(pontos=pontos, xs=(0.0,))
    x, = _vigas(e)
    assert sum(g for _s, g in x.dobras) == pytest.approx(90.0, abs=2.0)


def test_viga_apoiada_em_viga_folga_na_face_dela():
    """V2 (20 × 40) de V1 (eixo y = 0) a V3 (eixo y = 5): 5 − 0,10 − 0,10 = 4,80 livres; peça 4,76 m."""
    _p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0))
    e.pavimentos[1].vigas += [el.Viga("V2", b=0.20, h=0.40, pontos=[(4.0, 0.0), (4.0, 5.0)]),
                              el.Viga("V3", b=0.20, h=0.60, pontos=[(0.0, 5.0), (8.0, 5.0)])]
    x = next(x for x in _vigas(e) if x.nome == "V2")
    assert x.vao_livre == pytest.approx(4.80) and x.comprimento == pytest.approx(4.76)


def test_pilar_vai_do_calice_ao_topo():
    _p, e = portico()
    x = _pilares(e)[0]
    assert (x.nome, x.quantidade) == ("P1", 1)
    assert x.comprimento == pytest.approx(4.60) and x.embutimento == pytest.approx(0.60)
    assert x.volume == pytest.approx(0.736) and x.peso == pytest.approx(18.40)


def test_repeticao_do_pavimento_conta_as_vigas_e_alonga_o_pilar():
    """Cobertura repetida 3 vezes, a cada 4 m: 3 vigas iguais por vão; pilar 12,00 + 0,60 = 12,60 m, em 3 lances."""
    _p, e = portico(repeticoes=3)
    assert [x.quantidade for x in _vigas(e)] == [3, 3]
    x = _pilares(e)[0]
    assert x.comprimento == pytest.approx(12.60) and len(x.trechos) == 3


def test_moldada_no_local_e_edificio_comum_ficam_de_fora():
    _p, e = portico()
    e.pavimentos[1].vigas[0].moldada_no_local = True
    e.pilares[0].moldada_no_local = True
    assert [x.nome for x in pc.pecas(e)] == ["P2", "P3"]
    assert pc.pecas(portico(pm.MOLDADA_NO_LOCAL)[1]) == []


def test_pecas_iguais_num_grupo_so():
    _p, e = portico(repeticoes=3)
    grupos = pc.grupos(pc.pecas(e))
    assert [(g.nome, g.quantidade, g.nomes) for g in grupos] == [
        ("P1", 3, ["P1", "P2", "P3"]), ("V1-1", 6, ["V1-1", "V1-2"])]
    e.pilares[1].lances[0].b = 0.50
    assert [g.nome for g in pc.grupos(pc.pecas(e)) if g.peca.elemento == "pilar"] == ["P1", "P2"]


def test_avisos_de_comprimento_peso_balanco_e_embutimento():
    p, e = portico(pontos=((0.0, 0.0), (18.0, 0.0), (19.0, 0.0)), xs=(0.0, 18.0), b=0.60, h=0.90, embutido=None)
    # peça de 18 − 0,40 − 0,04 = 17,56 m (> 16) com 0,54 × 17,56 × 25 = 237,06 kN = 24,17 tf (> 24)
    codigos = [c for c, _m in pc.avisos(e, p.criterios)]
    assert codigos == ["PRE-05", "PRE-06", "PRE-07", "PRE-08"]
    textos = dict(pc.avisos(e, p.criterios))
    assert "V1-1 (17,56 m)" in textos["PRE-05"] and "V1-1 (24,17 tf)" in textos["PRE-06"]
    assert "V1-2" in textos["PRE-07"] and "P1" in textos["PRE-08"] and "P2" in textos["PRE-08"]
    central = {a.codigo for a in av.montar_central(p, e).avisos(origem=av.PRE_MOLDADOS)}
    assert set(codigos) <= central
    assert pc.avisos(portico()[1]) == []


def test_marca_de_moldada_no_local_nao_muda_o_que_ja_estava_gravado():
    """O campo no padrão não entra na assinatura nem no hash (o processamento gravado antes da PRE.4 continua valendo)."""
    p, e = portico(pm.MOLDADA_NO_LOCAL)
    dados = prc._sem(e.pavimentos[1].vigas[0])
    assert "moldada_no_local" not in dados and "moldada_no_local" not in prc._sem(e.pilares[0])
    antes = revisoes.calcular_hash(p, e)
    e.pavimentos[1].vigas[0].moldada_no_local = True
    depois = revisoes.calcular_hash(p, e)
    assert antes != depois and "moldada_no_local" in prc._sem(e.pavimentos[1].vigas[0])


# --- norma e prancha -----------------------------------------------------------------------------
@pytest.mark.parametrize("comprimento, tolerancia", [(3.0, 10), (5.0, 10), (5.01, 15), (10.0, 15), (10.01, 20), (16.0, 20)])
def test_tolerancia_de_comprimento_da_nbr_9062(comprimento, tolerancia):
    """NBR 9062:2017, tabela 2: ±10 mm até 5 m, ±15 mm até 10 m, ±20 mm acima."""
    from estructo.normas.pre_moldados_9062 import tolerancia_comprimento
    assert tolerancia_comprimento(comprimento) == tolerancia


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]


def _documentos(e, crit=()):
    from estructo.aplicacoes import peca_pre_moldada_desenho as pd
    return pd.documentos(e, crit)


def test_prancha_da_viga_no_formato_do_tqs():
    _p, e = portico()
    pilar, viga = _documentos(e)
    assert (pilar.nome, viga.nome) == ("P1", "V1-1")
    assert viga.tipo == "forma_pre_moldado" and viga.pasta == "pre_moldados" and viga.escala == 50
    t = _textos(viga)
    assert {"FV1", "2X", "(ESCALA 1:50, SEÇÕES 1:25)", "V1-1", "V1-2", "ELEVAÇÃO", "PLANTA", "SEÇÃO"} <= set(t)
    assert t.count("Alça de içamento") == 2 and "APOIOS NO ESTOQUE/TRANSPORTE" in t
    assert {"756", "60", "20"} <= set(t)                              # comprimento, altura e largura cotados (cm)
    # alças a 20 % do comprimento de cada ponta: 0,20 · 756 = 151,2 e o meio 756 − 2 · 151,2 = 453,6
    assert t.count("151.2") == 6 and t.count("453.6") == 3        # alças na elevação, apoios e planta
    # quadro: 0,20 · 0,60 · 7,56 = 0,907 m³ e 22,68 kN = 2,31 tf por peça; duas peças: 1,81 m³ e 4,63 tf
    for texto in ("Pavimento", "Quant.", "2", "0,91", "1,81", "2,31", "4,63", "Total"):
        assert texto in t, texto


def test_quadro_da_viga_tem_uma_linha_por_pavimento():
    _p, e = portico(repeticoes=3)
    viga = _documentos(e)[1]
    nome = e.pavimentos[1].nome
    assert f"{nome} (3×)" in _textos(viga) and _textos(viga).count("6") == 2       # 2 vãos × 3 repetições, linha e total


def test_prancha_do_pilar_em_duas_vistas_com_os_niveis():
    _p, e = portico()
    pilar = _documentos(e)[0]
    t = _textos(pilar)
    assert {"FP1", "3X", "P1-P2-P3", "460", "60", "400", "40", "Corte A-A"} <= set(t)
    assert t.count("Vista 1") == t.count("Vista 2") == 2               # nas vistas e no corte
    e.pavimentos[0].cota += 1.0                           # os níveis contam da base da peça, não do pavimento
    for doc in (pilar, _documentos(e)[0]):
        soltos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
        assert "0" in soltos and "60" in soltos and not any(x.startswith("-") for x in soltos)
    # em pé: a peça de 4,60 m sobe no papel
    from estructo.aplicacoes import peca_pre_moldada_desenho as pd
    fechadas = [o.primitiva.pontos for o in pilar.objetos if o.primitiva is not None and o.nivel == pd.N_SECAO
                and o.primitiva.fechada]
    assert max(y for q in fechadas for _x, y in q) == pytest.approx(4.60)
    assert any(o.nivel == pd.N_CALICE for o in pilar.objetos)


def test_secao_sai_no_dobro_da_escala_com_a_medida_real():
    """Viga 20 × 60 em 1:50 e a seção em 1:25: 0,40 × 1,20 no desenho, com as cotas 20 e 60."""
    from estructo.aplicacoes import peca_pre_moldada_desenho as pd
    _p, e = portico()
    viga = _documentos(e)[1]
    ultima = min((o.primitiva.pontos for o in viga.objetos if o.primitiva is not None and o.nivel == pd.N_SECAO
                  and o.primitiva.fechada), key=lambda q: q[0][1])                  # a seção fica embaixo
    xs, ys = zip(*ultima)
    assert (max(xs) - min(xs), max(ys) - min(ys)) == (pytest.approx(0.40), pytest.approx(1.20))


def test_linhas_da_vista_lateral_batem_com_a_peca():
    """O contorno da viga vai de 0 a 7,56 m na elevação, com 0,60 m de altura."""
    from estructo.aplicacoes import peca_pre_moldada_desenho as pd
    _p, e = portico()
    viga = _documentos(e)[1]
    caixas = [(min(x for x, _y in o.primitiva.pontos), min(y for _x, y in o.primitiva.pontos),
               max(x for x, _y in o.primitiva.pontos), max(y for _x, y in o.primitiva.pontos))
              for o in viga.objetos if o.primitiva is not None and o.nivel == pd.N_SECAO and o.primitiva.fechada]
    assert any(c == pytest.approx((0.0, 0.0, 7.56, 0.60)) for c in caixas)
    assert any(c[2] - c[0] == pytest.approx(7.56) and c[3] - c[1] == pytest.approx(0.20) for c in caixas)


def _caixas(doc):
    """(texto, caixa em m) de cada texto, inclusive o número das cotas, no meio da linha e do lado de fora do objeto."""
    mm, saida = doc.escala / 1000, []
    for o in doc.objetos:
        a = o.anotacao
        if a is None:
            continue
        h, w = a.altura_texto * mm, 0.8 * a.altura_texto * mm * len(a.texto)
        if a.tipo == "Texto":
            (x, y), em_pe = a.pontos[0], abs(a.angulo) > 1e-6
        else:
            (x1, y1), (x2, _y2), (mx, my) = a.pontos
            em_pe = abs(x1 - x2) < 1e-9
            x, y = ((mx - 0.5 * mm if mx < x1 else mx + 0.5 * mm + h, my - w / 2) if em_pe
                    else (mx - w / 2, my + 0.5 * mm if my > y1 else my - 0.5 * mm - h))
        saida.append((a.texto, (x - h, y, x, y + w) if em_pe else (x, y, x + w, y + h)))
    return saida


@pytest.mark.parametrize("caso", ["simples", "variavel", "furo", "topo", "alto"])
def test_textos_da_prancha_nao_se_tocam(caso):
    _p, e = portico(repeticoes=3 if caso == "alto" else 1,
                    pontos=((0.0, 0.0), (4.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0))
    v = e.pavimentos[1].vigas[0]
    if caso in ("variavel", "topo"):
        v.secoes_trecho = [{"trecho": 1, "b": 0.30, "h": 0.80, **({"dfs": 0.10} if caso == "topo" else {})}]
    if caso == "furo":
        e.pavimentos[1].furos_viga.append(el.FuroViga("F1", viga_id=v.id, posicao=2.0, largura=0.30, altura=0.15))
    for doc in _documentos(e):
        caixas = _caixas(doc)
        for i, (ta, a) in enumerate(caixas):
            for tb, b in caixas[i + 1:]:
                assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (doc.nome, ta, tb)


# --- Gerar detalhamento ----------------------------------------------------------------------------
def test_etapa_cria_os_desenhos_e_a_folha_das_pecas():
    from estructo.desenho import etapas_detalhamento as ed
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo import comandos as cm
    from estructo.modelo import emissao as em
    p, e = portico()
    cm.aplicar(e, ed.pecas_pre_moldadas(p, e).diferenca)
    assert sorted(d.nome for d in e.documentos) == ["Cobertura - Montagem das peças", "Fundação - Montagem das peças", "P1", "V1-1"]
    r = gf.gerar(e, {gf.PRE_MOLDADOS}, None, p.criterios_pranchas)
    f, = r.novas
    assert f.conteudo == em.CONTEUDO_PECAS and not f.pavimento_id and len(r.diferenca.criados) == 4
    assert not r.nao_couberam
    # refeita sem mudança: nada a fazer; o pilar mais comprido muda só o desenho dele; a peça que sai leva o desenho
    assert ed.pecas_pre_moldadas(p, e).diferenca.vazia
    for q in e.pilares:
        q.altura_fundacao = 0.80
    dif = ed.pecas_pre_moldadas(p, e).diferenca
    # PRE.17: a planta em que o pilar sobe traz o peso dele
    assert sorted(x.depois.nome for x in dif.alterados) == ["Fundação - Montagem das peças", "P1"]
    e.pavimentos[1].vigas[0].moldada_no_local = True
    da_viga = {d.id for d in e.documentos if d.nome in ("V1-1", "Cobertura - Montagem das peças")}      # sem peça que suba, a planta sai
    assert {x.id for x in ed.pecas_pre_moldadas(p, e).diferenca.apagados} == da_viga


def test_nome_repetido_entre_pavimentos_leva_o_pavimento():
    """A V1 da Cobertura e a V1 do Mezanino são peças diferentes: a etiqueta da fábrica precisa dizer qual é."""
    p, e = portico(pontos=((0.0, 0.0), (8.0, 0.0)), xs=(0.0, 8.0))
    e.pavimentos.insert(1, Pavimento("Mezanino", 2.0, 2.0, "Tipo"))
    e.pavimentos[1].vigas.append(el.Viga("V1", b=0.20, h=0.80, pontos=[(0.0, 0.0), (8.0, 0.0)]))
    for q in e.pilares:
        el.sincronizar_lances(e, q)
        for lc in q.lances:
            lc.b = lc.h = 0.40
    assert [x.nome for x in _vigas(e)] == ["V1 (Mezanino)", "V1 (Cobertura)"]
    assert [d.nome for d in _documentos(e)] == ["P1", "V1 (Mezanino)", "V1 (Cobertura)"]


def test_edificio_comum_nao_tem_a_etapa():
    from estructo.desenho import gerar_folhas as gf
    p, e = portico(pm.MOLDADA_NO_LOCAL)
    assert gf.PRE_MOLDADOS not in dict(gf.categorias_do_edificio(e))
    e.tipo_estrutura = pm.PRE_MOLDADA
    assert gf.PRE_MOLDADOS in dict(gf.categorias_do_edificio(e))


# --- relatório ----------------------------------------------------------------------------------------
def test_relatorio_das_pecas():
    from estructo import relatorios_resultados as rr
    p, e = portico()
    html = rr.pagina("pecas", rr.Contexto(e, None, projeto=p))
    # total: 3 pilares × 0,736 + 2 vigas × 0,9072 = 4,0224 m³; 100,56 kN = 10,25 tf
    for trecho in ("V1-1, V1-2", "7,56", "4,60", "4,02", "10,25"):
        assert trecho in html, trecho
