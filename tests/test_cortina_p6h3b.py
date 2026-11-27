"""P.6h3b: detalhes típicos e método executivo da cortina de estacas, «exatamente como no modelo» do escritório (pedido do
Eng. Rodrigo de 27/11/2026), pelo detalhe típico paramétrico (`desenho.tipico_parametrico`).

O modelo do escritório não vai para o repositório: os testes usam um DXF sintético com o mesmo arranjo (título com a
tipologia, item com a faixa de estacas, tabela de trechos com 2 linhas de dados de 45 cm a 1:50, item abaixo da tabela,
moldura cruzando a região). Oráculos à mão:
- a tabela com n linhas de dados termina em y_dados − n·45 cm; o que estava abaixo dela anda (2 − n)·45 cm;
- caso do P.6h2 (`test_cortina_p6h2._caso`, justaposta C/60 em 6 m, topo 0,00, viga 80×75, H = 6,00): 11 estacas →
  «E1 ATÉ E11»; linha da tabela: escavação para executar a viga = 0,00 − 0,75 = −0,75, execução = +0,00.
"""
import ezdxf
import pytest

from estructo.aplicacoes import cortina_tipicos as ct
from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import tipico_parametrico as tp
from estructo.fundacoes.cortinas import dimensionamento as dc
from test_cortina_p6h2 import _caso, _gama_na_ficha

COLS = [0.0, 300.0, 600.0, 900.0, 1200.0]
Y_DADOS, H = -100.0, 45.0


def _dxf(caminho):
    doc = ezdxf.new()
    msp = doc.modelspace()
    msp.add_text("MÉTODO EXECUTIVO - CORTINA EM ESTACAS ESPAÇADAS", height=22.5).set_placement((0, 100))
    msp.add_text("2 - EXECUÇÃO DAS ESTACAS E1 ATÉ E169 DE CONTENÇÃO", height=12.5).set_placement((0, 50))
    for y in (0.0, Y_DADOS, Y_DADOS - H, Y_DADOS - 2 * H):                 # cabeçalho e 2 linhas de dados
        msp.add_line((COLS[0], y), (COLS[-1], y))
    for x in COLS:
        msp.add_line((x, 0.0), (x, Y_DADOS - 2 * H))
    msp.add_text("TRECHO", height=15).set_placement((50, -50))
    msp.add_text("E1 À E169", height=15).set_placement((350, Y_DADOS - 30))
    msp.add_text("E1 À E169", height=15).set_placement((350, Y_DADOS - 75))
    msp.add_text("5 - PREENCHIMENTO", height=12.5).set_placement((0, -300))
    msp.add_text("ARRASAMENTO", height=12.5).set_placement((1500, -300))  # outra coluna: não anda
    msp.add_lwpolyline([(-50, -500), (2000, -500), (2000, 300), (-50, 300)], close=True)   # moldura: cruza
    doc.saveas(caminho)


def _modelo(tmp_path):
    caminho = tmp_path / "modelo.dxf"
    _dxf(caminho)
    return tp.de_regiao_dxf(
        caminho, (-10, -400, 1800, 200), ct.NOME_MODELO, ct.CATEGORIA, 50, "cm",
        [("CORTINA EM ESTACAS ESPAÇADAS", "CORTINA EM ESTACAS {TIPOLOGIA}"), ("E1 ATÉ E169", "{ESTACAS}")],
        [{"nome": "trechos", "colunas": COLS, "y_dados": Y_DADOS, "linhas_modelo": 2, "altura_linha": H,
          "altura_texto_mm": 3.0, "mesclar_primeira": True, "x_desloca": (-10, 1300)}])


def _textos(doc):
    return {o.anotacao.texto: o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto}


def test_importacao_da_regiao_com_campos(tmp_path):
    m = _modelo(tmp_path)
    assert tp.campos_do_detalhe(m) == {"TIPOLOGIA", "ESTACAS"}
    assert not any(p.fechada for p in m.primitivas)                        # a moldura que cruza a região ficou fora
    # a origem é o canto de baixo à esquerda da região: (−10, −400) cm → (0, 0)
    assert m.parametros["tabelas"][0]["y_dados"] == pytest.approx((Y_DADOS + 400) / 100)
    with pytest.raises(ValueError, match="não achados"):
        tp.de_regiao_dxf(tmp_path / "modelo.dxf", (-10, -400, 1800, 200), "x", "Gerais", 50, "cm",
                         [("TEXTO QUE NÃO EXISTE", "{X}")])


def test_tabela_cresce_e_o_que_esta_abaixo_desce(tmp_path):
    m = _modelo(tmp_path)
    linhas = [["CE1", "E1 À E11", "-0,75", "+0,00 m"], ["CE1", "E1 À E11", "-3,86", "-3,06 m"],
              ["CE2", "E12 À E20", "-0,75", "+0,00 m"]]
    doc = tp.preencher(m, {"TIPOLOGIA": "JUSTAPOSTAS", "ESTACAS": "E1 ATÉ E20"}, {"trechos": linhas})
    tx = _textos(doc)
    assert "MÉTODO EXECUTIVO - CORTINA EM ESTACAS JUSTAPOSTAS" in tx and "2 - EXECUÇÃO DAS ESTACAS E1 ATÉ E20 DE CONTENÇÃO" in tx
    assert "E1 À E169" not in tx and "TRECHO" in tx                         # os dados do modelo saem, o cabeçalho fica
    assert {"CE1", "CE2", "E12 À E20", "-3,86", "-3,06 m"} <= set(tx)
    yd, h = (Y_DADOS + 400) / 100, H / 100
    fim = yd - 3 * h
    # as verticais da grade descem até o novo fim; a linha de baixo é inteira
    verticais = [o.primitiva for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Linha"
                 and abs(o.primitiva.pontos[0][0] - o.primitiva.pontos[1][0]) < 1e-9]
    assert len(verticais) == 5 and all(min(y for _, y in p.pontos) == pytest.approx(fim) for p in verticais)
    horiz = sorted((round(p.pontos[0][1], 6), round(min(x for x, _ in p.pontos), 6))
                   for o in doc.objetos for p in [o.primitiva] if p is not None and p.tipo == "Linha"
                   and abs(p.pontos[0][1] - p.pontos[1][1]) < 1e-9)
    assert (round(fim, 6), 0.1) in horiz
    # CE1 mesclada: a linha entre as duas linhas de CE1 começa na 2ª coluna
    assert (round(yd - h, 6), round((COLS[1] + 10) / 100, 6)) in horiz
    # o item 5 desceu uma linha (3 − 2); o arrasamento, em outra coluna, não
    assert tx["5 - PREENCHIMENTO"].pontos[0][1] == pytest.approx((-300 + 400) / 100 - h)
    assert tx["ARRASAMENTO"].pontos[0][1] == pytest.approx((-300 + 400) / 100)


def _resultado(**k):
    proj, ed, c = _caso(**k)
    _gama_na_ficha(proj, ed)
    return proj, ed, c, dc.dimensionar_cortina(ed, c, proj)


def test_valores_da_cortina():
    proj, ed, c, r = _resultado()
    campos, tabelas = ct.valores(ed, c, r, 0.0)
    t = r.trechos[0]
    assert campos["TIPOLOGIA"] == "JUSTAPOSTAS" and campos["ESTACAS"] == "E1 ATÉ E11"
    assert campos["ESCAVACAO"] == "6,00m" and campos["FICHA"] == f"{t.ficha:.2f} m".replace(".", ",")
    assert campos["NIVEL_TERRENO"] == "+0,00m" and campos["NIVEL_TOPO_NOME"] == "NÍVEL FUNDAÇÃO"
    assert campos["NIVEL_TOPO"] == "+0,00m" and campos["COTA_PONTA"] == f"{t.cota_pe:+.2f}m".replace(".", ",")
    # pedido de 27/11/2026: o nível de baixo dos cortes é o fundo da escavação; o do meio, o pavimento intermediário
    # (em branco sem pavimento, D-601)
    assert (campos["NIVEL_2_NOME"], campos["NIVEL_2"], campos["COTA_VIGAS_2"]) == ("FUNDO DA\nESCAVAÇÃO", "-6,00m",
                                                                                   "-6,00m")
    assert (campos["NIVEL_1_NOME"], campos["NIVEL_1"], campos["COTA_VIGAS_1"]) == ("", "", "")
    assert tabelas == {"trechos": [["CE1", "E1 À E11", "-0,75", "+0,00 m"]]}
    # D-601 (a), 27/11/2026: em balanço saem os itens do travamento pelos subsolos; na justaposta sai também o item 5,
    # então a execução das fundações vem logo depois do item 4 (5) e o critério de projeto em seguida (6)
    assert (campos["TRAVAMENTO"], campos["N_FUNDACOES"], campos["N_CRITERIO"]) == ("BALANÇO", "5", "6")


def test_numeracao_dos_itens_que_ficam():
    """Espaçada em balanço: 1 a 5 ficam, fundações = 6, critério = 7; travada pelos subsolos: os do modelo (10 e 13)."""
    assert ct._numeros("ESPAÇADAS", ct.BALANCO) == ("6", "7")
    assert ct._numeros("JUSTAPOSTAS", ct.BALANCO) == ("5", "6")
    assert ct._numeros("ESPAÇADAS", ct.SUBSOLOS) == ("10", "13")


def test_duas_regioes_condicionais_na_mesma_coluna(tmp_path):
    """Como na sequência de escavação do modelo: duas caixas tiradas na mesma coluna, a de baixo primeiro (as caixas
    estão nas coordenadas do modelo). Oráculo à mão, 1:50 em cm: tira (6, 8) entre y 60 e 110 e sobe 50 cm; tira (11)
    entre y −110 e −40 e sobe 100 cm. Com a origem da região em y −400: o item 13, em y −150, sobe 100 + 50 →
    (−150 + 150 + 400)/100 = 4,00 m; o item 10, em y 10, sobe só 50 → (10 + 50 + 400)/100 = 4,60 m; travada, o 13 fica
    em (−150 + 400)/100 = 2,50 m."""
    caminho = tmp_path / "seq.dxf"
    doc = ezdxf.new()
    msp = doc.modelspace()
    for y, t in ((100, "6 - ESCAVAÇÃO SUBSOLO"), (70, "8 - ESCAVAÇÃO SUBSOLO 02"), (10, "10 - EXECUÇÃO DAS FUNDAÇÕES."),
                 (-50, "11 - LAJE TRAVANDO"), (-150, "13 - CONSIDERA-SE")):
        msp.add_text(t, height=12.5).set_placement((0, y))
    msp.add_circle((100, -90), 15)                                           # croqui do item 11
    doc.saveas(caminho)
    m = tp.de_regiao_dxf(caminho, (-10, -400, 800, 200), "x", "Gerais", 50, "cm",
                         [("10 - EXECUÇÃO", "{N_FUNDACOES} - EXECUÇÃO"), ("13 - CONSIDERA", "{N_CRITERIO} - CONSIDERA")],
                         condicionais=[{"campo": "TRAVAMENTO", "valores": ["SUBSOLOS"], "caixa": (-10, -110, 800, -40),
                                        "sobe": 100},
                                       {"campo": "TRAVAMENTO", "valores": ["SUBSOLOS"], "caixa": (-10, 60, 800, 120),
                                        "sobe": 50}])
    bal = _textos(tp.preencher(m, {"TRAVAMENTO": "BALANÇO", "N_FUNDACOES": "6", "N_CRITERIO": "7"}))
    assert not any("SUBSOLO" in t or "TRAVANDO" in t for t in bal)
    assert bal["6 - EXECUÇÃO DAS FUNDAÇÕES."].pontos[0][1] == pytest.approx(4.60)
    assert bal["7 - CONSIDERA-SE"].pontos[0][1] == pytest.approx(4.00)
    sub = _textos(tp.preencher(m, {"TRAVAMENTO": "SUBSOLOS", "N_FUNDACOES": "10", "N_CRITERIO": "13"}))
    assert {"6 - ESCAVAÇÃO SUBSOLO", "11 - LAJE TRAVANDO", "10 - EXECUÇÃO DAS FUNDAÇÕES."} <= set(sub)
    assert sub["13 - CONSIDERA-SE"].pontos[0][1] == pytest.approx(2.50)


def test_valores_com_subsolos():
    """Subsolo 1 no nível do meio; o subsolo 2, no fundo da escavação (−6,00), no de baixo com o nome dele.
    Oráculo manual: cota das vigas = nível − maior h das vigas da planta (−3,06 − 0,80 = −3,86, como no modelo)."""
    from estructo.modelo import Pavimento, Viga
    proj, ed, c = _caso()
    _gama_na_ficha(proj, ed)
    s1 = Pavimento("Subsolo 01", -3.06, 3.06, "Subsolo")
    s1.vigas.append(Viga(nome="V1", b=0.20, h=0.80))
    ed.pavimentos += [s1, Pavimento("Subsolo 02", -6.00, 2.94, "Subsolo")]
    r = dc.dimensionar_cortina(ed, c, proj)
    campos, tabelas = ct.valores(ed, c, r, 0.0)
    assert (campos["NIVEL_1_NOME"], campos["NIVEL_1"], campos["COTA_VIGAS_1"]) == ("NÍVEL SUBSOLO 01", "-3,06m",
                                                                                   "-3,86m")
    assert (campos["NIVEL_2_NOME"], campos["NIVEL_2"]) == ("NÍVEL SUBSOLO 02", "-6,00m")
    assert ["CE1", "E1 À E11", "-3,86", "-3,06 m"] in tabelas["trechos"]


def test_detalhar_com_e_sem_o_modelo_na_biblioteca(tmp_path):
    from estructo.aplicacoes import detalhar as dtl
    proj, ed, c = _caso()
    _gama_na_ficha(proj, ed)
    dt.definir_biblioteca_do_escritorio(None)
    docs, avisos = dtl.gerar(proj, ed, ("cortinas",))
    assert [d.nome for d in docs] == ["CE1 ESTACAS", "CE1 VIGA DE COROAMENTO"]
    assert any(ct.AVISO_SEM_MODELO in a for a in avisos)
    bib = dt.BibliotecaDetalhes()
    dt.criar_categoria(bib, ct.CATEGORIA)
    dt.adicionar(bib, _modelo(tmp_path))
    dt.gravar(bib, tmp_path / ("detalhes-tipicos" + dt.EXTENSAO))
    try:
        dt.definir_biblioteca_do_escritorio(tmp_path / ("detalhes-tipicos" + dt.EXTENSAO))
        docs, avisos = dtl.gerar(proj, ed, ("cortinas",))
        tip = next(d for d in docs if d.aplicacao.get("parte") == "tipicos")
        assert tip.nome == "CE1 DETALHES TÍPICOS" and tip.aplicacao["tipo"] == "cortina"
        assert "MÉTODO EXECUTIVO - CORTINA EM ESTACAS JUSTAPOSTAS" in _textos(tip)
        assert not any(ct.AVISO_SEM_MODELO in a for a in avisos)
        # refazer sem mudança: iguais
        from estructo.modelo import comandos as cm
        cm.aplicar(ed, dtl.detalhar(proj, ed, ("cortinas",)).diferenca)
        de_novo = dtl.detalhar(proj, ed, ("cortinas",))
        assert "CE1 DETALHES TÍPICOS" in de_novo.iguais and not de_novo.novos
    finally:
        dt.definir_biblioteca_do_escritorio(None)


def test_detalhe_maior_que_a_folha_vai_para_folha_a0():
    """«Se preciso, crie mais pranchas ou coloque em A0» (27/11/2026): o desenho que não cabe na A1 vazia vai para uma
    folha de continuação A0. Oráculo: um retângulo de 900 × 600 mm de papel não cabe na A1 (841 × 594), cabe na A0 (1189 × 841)."""
    from estructo.desenho import arvore_detalhes as ar
    from estructo.desenho import documento as dd
    from estructo.modelo import comandos as cm
    from estructo.modelo import emissao as em
    proj, ed, c = _caso()
    grande = dd.DocumentoDesenho(tipo="detalhe_tipico", nome="GRANDE", escala=50, objetos=[dd.ObjetoDesenho(
        1, primitiva=dt.Primitiva("Polilinha", [(0, 0), (45, 0), (45, 30), (0, 30)], fechada=True))])
    grande.pavimento_id = ed.pavimentos[0].id
    ed.documentos.append(grande)
    f = em.Folha("Cortina CE1", "Armação de fundações", "A1", ed.pavimentos[0].id)
    ed.folhas.append(f)
    r = ar.puxar_com_continuacao(ed, f.id, [grande.id])
    assert r.nao_couberam == [] and [(n.titulo, n.formato) for n in r.novas] == [("Cortina CE1 2", "A0")]
    ed.folhas += r.novas
    cm.aplicar(ed, r.diferenca)
    assert [v.folha_id for v in ed.vistas_folha] == [r.novas[0].id]


def test_regiao_condicional_e_texto_inteiro(tmp_path):
    """«Isso varia se é estaca espaçada, justaposta ou secante» (27/11/2026): o item 5 só na espaçada; sem ele, o que está
    abaixo na mesma coluna sobe o tanto pedido (oráculo: 100 cm a 1:50 → 1,00 m). «=VAR» troca só o texto «VAR» inteiro."""
    caminho = tmp_path / "cond.dxf"
    doc = ezdxf.new()
    msp = doc.modelspace()
    msp.add_text("5.3 - CROQUI DAS ESTACAS ESPAÇADAS", height=12.5).set_placement((0, 150))
    msp.add_circle((50, 120), 20)
    msp.add_text("OBS.: ALINHAMENTO", height=12.5).set_placement((0, 0))
    msp.add_text("VAR", height=10).set_placement((500, 150))
    msp.add_text("VARIAÇÃO", height=10).set_placement((500, 100))
    doc.saveas(caminho)
    m = tp.de_regiao_dxf(caminho, (-10, -50, 800, 200), "x", "Gerais", 50, "cm", [("=VAR", "{NIVEL_TERRENO}")],
                         condicionais=[{"campo": "TIPOLOGIA", "valores": ["ESPAÇADAS"], "caixa": (-10, 90, 300, 200),
                                        "sobe": 100}])
    esp = _textos(tp.preencher(m, {"TIPOLOGIA": "ESPAÇADAS", "NIVEL_TERRENO": "+0,00m"}))
    assert "5.3 - CROQUI DAS ESTACAS ESPAÇADAS" in esp and "+0,00m" in esp and "VARIAÇÃO" in esp
    jus = tp.preencher(m, {"TIPOLOGIA": "JUSTAPOSTAS"})
    tj = _textos(jus)
    assert "5.3 - CROQUI DAS ESTACAS ESPAÇADAS" not in tj
    assert not any(o.primitiva is not None and o.primitiva.tipo == "Círculo" for o in jus.objetos)
    assert tj["OBS.: ALINHAMENTO"].pontos[0][1] == pytest.approx(esp["OBS.: ALINHAMENTO"].pontos[0][1] + 1.0)
    assert tj["{NIVEL_TERRENO}"].pontos[0][1] == pytest.approx(2.0)          # fora da faixa da caixa: não sobe


def test_arrasamento_em_cinza_claro(tmp_path):
    """«Deixe hachura cinza clara» (27/11/2026): a hachura sólida na caixa pedida vai a cinza claro, num nível da
    categoria dos enchimentos (cor 9 no DXF, cinza claro no PDF); a de fora continua como estava."""
    from estructo.desenho import saida_folha as sf
    caminho = tmp_path / "solido.dxf"
    doc = ezdxf.new()
    msp = doc.modelspace()
    msp.add_solid([(0, 0), (40, 0), (0, 40), (40, 40)])
    msp.add_solid([(200, 0), (210, 0), (200, 10), (210, 10)])
    doc.saveas(caminho)
    m = tp.de_regiao_dxf(caminho, (-10, -10, 300, 100), "x", "Gerais", 50, "cm", cinza_claro=[(-5, -5, 50, 50)])
    hach = [(a.cor, n) for a, n in zip(m.anotacoes, m.nivel_objetos[len(m.primitivas):])]
    nomes = dict((n, nome) for n, nome in m.niveis)
    assert sorted(c for c, _ in hach) == ["", tp.COR_CINZA_CLARO]
    claro = next(n for c, n in hach if c)
    assert sf.categoria_do_nivel(nomes[claro]) == "enchimentos"


def test_campo_em_duas_linhas(tmp_path):
    """«FUNDO DA\\nESCAVAÇÃO» (Eng. Rodrigo, 27/11/2026: «quebre o texto em duas linhas»): a 2ª linha fica no lugar do
    texto do modelo e a 1ª sobe 1,6 × altura. Oráculo: texto de 12,5 cm a 1:50 = 2,5 mm → passo 1,6·2,5·50/1000 = 0,20 m."""
    m = _modelo(tmp_path)
    doc = tp.preencher(m, {"TIPOLOGIA": "ESPAÇADAS", "ESTACAS": "FUNDO DA\nESCAVAÇÃO"})
    t = _textos(doc)
    a, b = t["2 - EXECUÇÃO DAS ESTACAS FUNDO DA"], t["ESCAVAÇÃO DE CONTENÇÃO"]
    assert a.pontos[0][0] == pytest.approx(b.pontos[0][0])
    assert a.pontos[0][1] - b.pontos[0][1] == pytest.approx(1.6 * b.altura_texto * 50 / 1000)
    assert b.altura_texto == pytest.approx(2.5, abs=0.05)


def test_regiao_tirada_acima_leva_junto_a_tabela_e_as_caixas_de_baixo(tmp_path):
    """D-601 (a), 27/11/2026: o detalhe da ligação das vigas sai na balanço e o que está abaixo, na mesma coluna, sobe,
    com a tabela dos trechos e a caixa condicional do item 5 (as caixas estão nas coordenadas do modelo). Oráculo à mão,
    1:50 em cm, origem da região em (−10, −400): sem o título e o item 2 (y 40 a 200) e subindo 100 cm, a tabela de 1
    linha (y_dados −100, 45 cm) é preenchida a partir de −100 + 100 = 0 cm, abaixo do cabeçalho «TRECHO» (y −50 →
    (−50 + 100 + 400)/100 = 4,50 m); o item 5 (y −300) sai pela caixa dele mesmo depois de subir."""
    caminho = tmp_path / "modelo.dxf"
    _dxf(caminho)
    m = tp.de_regiao_dxf(
        caminho, (-10, -400, 1800, 200), ct.NOME_MODELO, ct.CATEGORIA, 50, "cm",
        [("CORTINA EM ESTACAS ESPAÇADAS", "CORTINA EM ESTACAS {TIPOLOGIA}"), ("E1 ATÉ E169", "{ESTACAS}")],
        [{"nome": "trechos", "colunas": COLS, "y_dados": Y_DADOS, "linhas_modelo": 2, "altura_linha": H,
          "altura_texto_mm": 3.0, "mesclar_primeira": True, "x_desloca": (-10, 1300)}],
        condicionais=[{"campo": "TIPOLOGIA", "valores": ["ESPAÇADAS"], "caixa": (-10, -320, 1300, -280), "sobe": 0},
                      {"campo": "TRAVAMENTO", "valores": ["SUBSOLOS"], "caixa": (-10, 40, 1300, 200), "sobe": 100}])
    doc = tp.preencher(m, {"TIPOLOGIA": "JUSTAPOSTAS", "ESTACAS": "E1 ATÉ E11", "TRAVAMENTO": "BALANÇO"},
                       {"trechos": [["CE1", "E1 À E11", "-0,75", "+0,00 m"]]})
    tx = _textos(doc)
    assert not any("MÉTODO" in t or "EXECUÇÃO DAS ESTACAS" in t or "PREENCHIMENTO" in t for t in tx)
    assert "E1 À E169" not in tx and {"CE1", "E1 À E11", "-0,75"} <= set(tx)
    assert tx["TRECHO"].pontos[0][1] == pytest.approx((-50 + 100 + 400) / 100)
    assert tx["E1 À E11"].pontos[0][1] < tx["TRECHO"].pontos[0][1] - 0.30
    assert tx["ARRASAMENTO"].pontos[0][1] == pytest.approx((-300 + 400) / 100)        # outra coluna: não sobe
