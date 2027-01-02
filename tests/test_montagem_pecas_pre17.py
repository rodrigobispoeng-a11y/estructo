"""PRE.17 (02/01/2027, D-4542): a etapa em que cada peça é montada, a planta de montagem, a lista e a planilha.

Oráculo: contagem à mão no prédio da PRE.9 (pisos 0 a 5; P1 a P3; V1 e V2 em quatro repetições do Tipo e na Cobertura).
"""
from estructo.modelo import etapas_montagem as em
from estructo.modelo import montagem_pecas as mp
from estructo.modelo import pecas_pre_moldadas as pc
from tests.test_etapas_montagem_pre9 import predio


def _com_etapas(regioes=("A",)):
    """A: pisos 2, 4 e 5; B: uma etapa atrás, 0, 2 e 4, e o resto dela depois da tabela."""
    p, e = predio(regioes)
    e.pre_moldado.etapas = [em.EtapaMontagem(f"Etapa {k + 1}", f"e{k}", montada={"A": a, "B": b}, solidarizada={"A": 0, "B": 0})
                            for k, (a, b) in enumerate(((2, 0), (4, 2), (5, 4)))]
    return p, e


def _montadas(e):
    return mp.pecas_montadas(e, pc.pecas(e))


def test_uma_peca_por_repeticao_com_a_letra_e_a_etapa():
    _p, e = _com_etapas()
    vigas = {(x.peca.nome, x.piso.numero): (x.nome, x.etapa) for x in _montadas(e) if x.peca.elemento == pc.VIGA}
    assert {k: v[1] for k, v in vigas.items() if k[0].startswith("V1")} == {("V1 (Tipo)", 1): 0, ("V1 (Tipo)", 2): 0, ("V1 (Tipo)", 3): 1,
                                                                          ("V1 (Tipo)", 4): 1, ("V1 (Cobertura)", 5): 2}
    assert [vigas["V1 (Tipo)", k][0] for k in (1, 2, 3, 4)] == ["FV1-a", "FV1-b", "FV1-c", "FV1-d"]
    assert len({v[0] for v in vigas.values()}) == 10
    assert [(x.nome, x.etapa) for x in _montadas(e) if x.peca.elemento == pc.PILAR] == [("FP1-a", 0), ("FP1-b", 0), ("FP1-c", 0)]


def test_regiao_que_sobe_depois():
    """A B só sai da base na Etapa 2 (o P3), e a V2 da Cobertura, no piso 5, fica para depois da última."""
    _p, e = _com_etapas(("A", "B"))
    etapas = mp.Etapas(e)
    todas = {(x.peca.nome, x.piso.numero): x for x in _montadas(e)}
    assert {n: todas[n, 0].etapa for n in ("P1", "P2", "P3")} == {"P1": 0, "P2": 0, "P3": 1}
    assert [todas["V2 (Tipo)", k].etapa for k in (1, 2, 3, 4)] == [1, 1, 2, 2]
    ultima = todas["V2 (Cobertura)", 5]
    assert (ultima.etapa, etapas.nome(ultima.etapa), ultima.regiao) == (3, "Depois da Etapa 3", "B")


def test_sem_regiao_sobe_na_primeira_e_sem_etapas_nao_ha_etapa():
    _p, e = _com_etapas()
    e.pavimentos[1].vigas[0].regiao = ""
    assert {x.etapa for x in _montadas(e) if x.peca.elemento_id == e.pavimentos[1].vigas[0].id} == {0}
    e.pre_moldado.etapas = []
    assert {x.etapa for x in _montadas(e)} == {None}


def test_nome_com_varias_letras():
    assert mp.nome_das_letras("FV1", ["a"]) == "FV1-a"
    assert mp.nome_das_letras("FV1", ["b", "a", "c"]) == "FV1-a/b/c"
    assert mp.nome_das_letras("FV1", ["a", "b", "c", "d", "f"]) == "FV1-a..d/f"
    assert mp.resumo_das_letras(["y", "z", "aa", "ab"]) == "y..ab"


def _documentos(e):
    from estructo.aplicacoes import montagem_pecas_desenho as mpd
    return mpd.documentos(e, (), pc.pecas(e))


def test_planta_por_pavimento_e_etapa():
    """Os pilares na Fundação; o Tipo em duas plantas, das repetições 1 e 2 e das 3 e 4; e a Cobertura."""
    _p, e = _com_etapas()
    docs = _documentos(e)
    assert [d.nome for d in docs] == ["Fundação - Montagem das peças, Etapa 1", "Tipo - Montagem das peças, Etapa 1 (repetições 1 e 2)",
                                      "Tipo - Montagem das peças, Etapa 2 (repetições 3 e 4)", "Cobertura - Montagem das peças, Etapa 3"]
    montadas = [x.nome for x in _montadas(e)]
    assert sorted(n for d in docs for n in d.aplicacao["nomes"]) == sorted(montadas)          # cada peça numa planta, e numa só
    assert len({d.escala for d in docs}) == 1
    textos = [o.anotacao.texto for o in docs[1].objetos if o.anotacao is not None and o.anotacao.texto]
    assert "FV1-a/b" in textos and any("Tipo 1 e Tipo 2" in t for t in textos)
    e.pre_moldado.etapas = []
    assert [d.nome for d in _documentos(e)] == ["Fundação - Montagem das peças", "Tipo - Montagem das peças", "Cobertura - Montagem das peças"]


def test_planta_separa_o_que_sobe_do_que_ja_esta_de_pe():
    """Na Etapa 2, na repetição 1 do Tipo, a V2 (região B) sobe; a V1 já está lá, só no contorno, e o nome é só da V2."""
    _p, e = _com_etapas(("A", "B"))
    doc = next(d for d in _documentos(e) if d.nome == "Tipo - Montagem das peças, Etapa 2 (repetições 1 e 2)")
    v2 = next(v for v in e.pavimentos[1].vigas if v.nome == "V2")
    assert doc.aplicacao["elementos"] == [v2.id]
    cheios = [o for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Hachura" and o.nivel == 247]
    ja = [o for o in doc.objetos if o.nivel == 240 and o.primitiva is not None and o.primitiva.tipo == "Polilinha"]
    assert (len(cheios), len(ja)) == (1, 4)                                                   # a V1 e os três pilares, já montados


def _contexto(p, e):
    from types import SimpleNamespace
    return SimpleNamespace(projeto=p, edificio=e, resultado=SimpleNamespace(vigas={}, lajes={}, diafragmas=None))


def test_relatorio_separa_por_etapa():
    from estructo import relatorio_pecas as rp
    p, e = _com_etapas()
    html = rp.pagina(_contexto(p, e))
    grupos = pc.grupos(pc.pecas(e))
    linhas = [x for x in rp._na_montagem(e, list(zip(grupos, pc.marcas(grupos)))) if x[1].startswith("V1 (Tipo)")]
    assert [x[:4] for x in linhas] == [["FV1-a a FV1-b", "V1 (Tipo)", "Tipo, repetições 1, 2", "Etapa 1"],
                                       ["FV1-c a FV1-d", "V1 (Tipo)", "Tipo, repetições 3, 4", "Etapa 2"]]
    assert "Etapa 3" in html and "acao:planilha_pecas" in html
    e.pre_moldado.etapas = []
    assert "Etapa" not in rp.pagina(_contexto(p, e))


def test_planilha_soma_o_mesmo_nas_tres_folhas(tmp_path):
    """13 peças: três pilares e as duas vigas nos cinco pisos. Os totais batem com a soma das peças."""
    import openpyxl

    from estructo.aplicacoes import planilha_pecas as pp
    from estructo.unidades import KN_POR_TF
    p, e = _com_etapas()
    destino = pp.gravar(_contexto(p, e), tmp_path / "lista", "Obra")
    livro = openpyxl.load_workbook(destino, data_only=True)
    assert livro.sheetnames == ["Resumo", "Peças", "Fôrmas"]
    peso = sum(x.peso * x.quantidade for x in pc.pecas(e)) / KN_POR_TF
    for folha, quantas in (("Resumo", "Peças"), ("Peças", "Quant."), ("Fôrmas", "Peças")):
        linhas = list(livro[folha].iter_rows(min_row=5, values_only=True))
        total = dict(zip(linhas[0], linhas[-1]))
        assert total[quantas] == 13 and abs(total["Peso (tf)"] - peso) < 1e-6, folha
    das_pecas = {x[0]: x for x in livro["Peças"].iter_rows(min_row=6, values_only=True)}
    assert das_pecas["FV1-c"][2:5] == ("V1 (Tipo)", "Tipo 3", "Etapa 2")


def test_apagar_a_viga_desatualiza_so_as_plantas_dela():
    from types import SimpleNamespace

    from estructo.modelo import invalidacao as iv
    _p, e = _com_etapas()
    docs = _documentos(e)
    v1 = e.pavimentos[1].vigas[0].id
    entrada = SimpleNamespace(id=v1, tipo="Viga", pavimento_id=e.pavimentos[1].id)
    assert [iv._detalha(d, entrada, "V1") for d in docs] == [False, True, True, False]


def _textos(doc):
    from shapely.geometry import box

    from estructo.desenho.fonte_romans import largura_do_texto
    mm = doc.escala / 1000
    saida = {}
    for o in doc.objetos:
        a = o.anotacao
        if a is not None and a.texto and (a.texto.startswith(("FV", "FP")) or a.texto.endswith(" tf")) and not a.angulo:
            (x, y), w = a.pontos[0], largura_do_texto(a.texto, a.altura_texto) * mm
            saida.setdefault(a.texto, box(x, y, x + w, y + a.altura_texto * mm))
    return saida


def _vigas(doc):
    from shapely.geometry import Polygon
    return [Polygon(o.primitiva.pontos) for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Polilinha" and len(o.primitiva.pontos) == 4
            and o.nivel in (240, 245)]


def test_nome_nao_cai_sobre_outra_viga():
    """Uma secundária chega no meio do vão da V1, e as vigas são mais largas que os pilares."""
    from estructo.modelo import elementos as el
    _p, e = _com_etapas()
    tipo = e.pavimentos[1]
    for v in tipo.vigas:
        v.b = 0.60
    tipo.vigas.append(el.Viga("V9", b=0.20, h=0.40, pontos=[(4.0, 0.0), (4.0, 6.0)], regiao="A"))
    doc = next(d for d in _documentos(e) if d.nome.startswith("Tipo"))
    textos, vigas = _textos(doc), _vigas(doc)
    assert sum(t.startswith("FV") for t in textos) >= 2 and len(vigas) == 6          # três vigas e três pilares
    assert not [t for t, caixa in textos.items() for v in vigas if caixa.distance(v) < 0.4 * doc.escala / 1000]


def test_viga_moldada_no_local_numa_repeticao_sai_tracejada():
    from estructo.modelo import pavimento_tipo as pt
    _p, e = _com_etapas()
    v1 = e.pavimentos[1].vigas[0]
    v1.excecoes = {pt.chave(e.pavimentos[1].id, 3): {"moldada_no_local": True}}
    doc = next(d for d in _documentos(e) if "(repetição 3)" in d.nome)
    assert doc.aplicacao["elementos"] == [e.pavimentos[1].vigas[1].id]
    assert any(o.anotacao is not None and o.anotacao.texto == "Tracejado: moldado no local." for o in doc.objetos)


def _quantas(ctx, tmp_path) -> dict:
    import openpyxl

    from estructo.aplicacoes import planilha_pecas as pp
    livro = openpyxl.load_workbook(pp.gravar(ctx, tmp_path / "p.xlsx"), data_only=True)
    saida: dict = {"alerta": livro["Resumo"]["A4"].value or ""}
    for x in livro["Resumo"].iter_rows(min_row=6, values_only=True):
        if x[1]:
            saida[x[1]] = saida.get(x[1], 0) + x[2]
    return saida


def test_planilha_com_paineis_e_vigotas(tmp_path):
    """Painéis e vigotas saem com a quantidade das posições e da laje calculada; sem o cálculo da laje, a planilha avisa que faltam as vigotas."""
    from estructo.lajes import paineis_pi as lpi
    from estructo.lajes import processamento as lpr
    from estructo.lajes import vigota_montagem as vm
    from estructo.modelo import pecas_alveolares as pa
    from tests.test_laje_trelicada_pre_moldada_pre8e import montar
    from tests.test_tabela_alveolar_pre8b import com_tabela
    p, e, _pav = com_tabela()
    quantos = sum(x.quantidade for x in pa.posicoes(e))
    assert quantos > 0 and not lpi.pecas(e)
    assert _quantas(_contexto(p, e), tmp_path)["Painel alveolar"] == quantos
    p, e = montar()[:2]
    piso = e.pavimentos[1]
    ctx = _contexto(p, e)
    vazia = _quantas(ctx, tmp_path)
    assert "Vigota treliçada" not in vazia and "sem as vigotas" in vazia["alerta"]
    ctx.resultado.lajes = {piso.id: lpr.processar_pavimento(p, e, piso.id)}
    cheia = _quantas(ctx, tmp_path)
    assert cheia["Vigota treliçada"] == sum(v.quantidade for v in vm.pecas(e, ctx.resultado.lajes)) and "sem as vigotas" not in cheia["alerta"]


def test_planta_igual_em_todas_as_etapas():
    """Os círculos dos eixos no mesmo lugar em cada etapa, fora do pavimento inteiro; os de dois eixos juntos não se cruzam."""
    import math

    from estructo.modelo import elementos as el
    _p, e = _com_etapas(("A", "B"))
    e.eixos = [el.Eixo(n, pontos=[(x, -1.0), (x, 1.0)]) for n, x in (("A", 0.0), ("A'", 0.6), ("B", 8.0), ("C", 16.0))]
    e.eixos.append(el.Eixo("X", pontos=[(0.0, -1.0), (16.0, 2.0)]))
    circulos = [[tuple(o.primitiva.pontos[0]) for o in d.objetos if o.primitiva is not None and o.primitiva.tipo == "Círculo"] for d in _documentos(e)]
    assert all(c == circulos[0] and len(c) == 5 for c in circulos)
    raio = 8.0 * _documentos(e)[0].escala / 1000
    assert math.dist(circulos[0][0], circulos[0][1]) > 2 * raio and min(y for _x, y in circulos[0][:4]) > 0.2 + raio
