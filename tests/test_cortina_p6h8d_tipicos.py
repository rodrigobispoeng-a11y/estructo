"""P.6h8d: notas e detalhes gerais da cortina atirantada pelo modelo do escritório (DET-TIRANTES, enviado pelo Eng.
Rodrigo em 28/11/2026: «o exemplo na verdade são das notas gerais, iguais ao da cortina em balanço»).

O modelo do escritório não vai para o repositório: os testes usam DXF sintéticos com o mesmo arranjo (parágrafo da
«solução para o trecho», mesmo texto em dois lugares, cota viva que mede o desenho do modelo, tabela com moldura
fechada e célula de duas linhas). Oráculos à mão abaixo; o caso C12 é o de `test_cortina_p6h8._caso_com_lajes`
(linhas a 2,00 m provisória e 5,00 m permanente, s_t 2,50 m, livre 8,00 m, bulbo 6,00 m, A_s 804 mm², P0 200 kN,
trecho de 6,00 m, topo 0,00, escavação 8,00 m, lajes Subsolo 01 a −3,00, Subsolo 02 a −6,00, Subsolo 03 no fundo).
"""
import math

import ezdxf
import pytest

from estructo.aplicacoes import cortina_tipicos as ct
from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import tipico_parametrico as tp
from estructo.fundacoes.cortinas import dimensionamento as dc

from tests.test_cortina_p6h8 import _caso_com_lajes

COLS = [0.0, 300.0, 600.0]
Y_DADOS, H = -100.0, 45.0


def _dxf(caminho):
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 5
    msp = doc.modelspace()
    # «solução para o trecho»: um MTEXT de três linhas com entrelinha 25 cm para letra de 25 cm (como no modelo)
    msp.add_mtext("SOLUÇÃO PARA O TRECHO:\\Pa. Ficha adotada: 4,60 metros\\P1ª linha: 58 tf",
                  dxfattribs={"insert": (1000, 500), "char_height": 25, "width": 2000, "line_spacing_factor": 0.6})
    # o mesmo texto nas duas linhas de tirantes
    msp.add_text("CARGA DE TRABALHO= 58 tf", height=20).set_placement((1500, 300))
    msp.add_text("CARGA DE TRABALHO= 58 tf", height=20).set_placement((1500, 100))
    # cota viva (mede o desenho do modelo) e cota com texto próprio
    msp.add_linear_dim(base=(-50, 0), p1=(0, 400), p2=(0, 220), angle=90).render()
    msp.add_linear_dim(base=(100, -20), p1=(0, 0), p2=(50, 0), text="50").render()
    # tabela: cabeçalho, 2 linhas de dados de 45 cm, moldura fechada
    msp.add_lwpolyline([(COLS[0], Y_DADOS - 2 * H), (COLS[-1], Y_DADOS - 2 * H), (COLS[-1], 0.0), (COLS[0], 0.0)],
                       close=True)
    msp.add_line((COLS[0], Y_DADOS), (COLS[-1], Y_DADOS))
    msp.add_line((COLS[1], 0.0), (COLS[1], Y_DADOS - 2 * H))
    msp.add_text("TIR-01 ATÉ TIR-54", height=15).set_placement((350, Y_DADOS - 30))
    msp.add_text("ABAIXO", height=15).set_placement((10, -400))
    doc.saveas(caminho)


def _modelo(tmp_path):
    caminho = tmp_path / "modelo.dxf"
    _dxf(caminho)
    return tp.de_regiao_dxf(
        caminho, (-200, -500, 3200, 700), "Cortina atirantada - cortes e vigas de ancoragem", ct.CATEGORIA, 75, "cm",
        [("=CARGA DE TRABALHO= 58 tf", "{CARGA_1}", (1400, 250, 2200, 350)),
         ("=CARGA DE TRABALHO= 58 tf", "{CARGA_2}", (1400, 50, 2200, 150)),
         ("=<>", "{COTA_Z1}", (-10, 390, 10, 410)), ("=50", "{COTA_D}")],
        [{"nome": "tirantes", "colunas": COLS, "y_dados": Y_DADOS, "linhas_modelo": 2, "altura_linha": H,
          "altura_texto_mm": 3.0, "mesclar_primeira": True, "x_desloca": (-200, 700)}],
        blocos=[{"campo": "SOLUCAO", "caixa": (990, 400, 3000, 520)}])


def _textos(doc):
    return {o.anotacao.texto: o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto}


def test_modelo_com_campos_por_posicao_bloco_e_cotas(tmp_path):
    m = _modelo(tmp_path)
    assert tp.campos_do_detalhe(m) == {"CARGA_1", "CARGA_2", "COTA_Z1", "COTA_D", "SOLUCAO"}
    # o parágrafo vira um campo só, no lugar da 1ª linha; entrelinha do modelo: a distância das duas primeiras
    blocos = [a for a in m.anotacoes if a.tipo == "Texto" and a.texto == "{SOLUCAO}"]
    assert len(blocos) == 1 and not any("Ficha" in (a.texto or "") for a in m.anotacoes)
    desce = m.parametros["descem"]["SOLUCAO"]
    assert desce["linhas"] == 3 and desce["passo"] > 0
    # a letra cabe na entrelinha: altura = passo / 1,6 (em mm de papel a 1:75)
    assert blocos[0].altura_texto == pytest.approx(desce["passo"] / tp.ENTRELINHA * 1000.0 / 75)


def test_preencher_desce_o_bloco_com_recuo_e_tabela_cresce(tmp_path):
    m = _modelo(tmp_path)
    desce = m.parametros["descem"]["SOLUCAO"]
    campos = {"CARGA_1": "CARGA DE TRABALHO= 24 tf", "CARGA_2": "CARGA DE TRABALHO= 28 tf", "COTA_Z1": "200",
              "COTA_D": "60", "SOLUCAO": "SOLUÇÃO PARA O TRECHO:\n\tA\nB"}
    linhas = [["CE1\nTIR-01 ATÉ TIR-06", "TIR-01 ATÉ TIR-03"], ["CE1\nTIR-01 ATÉ TIR-06", "TIR-04 ATÉ TIR-06"],
              ["CE2\nTIR-07 ATÉ TIR-08", "TIR-07 ATÉ TIR-08"]]
    doc = tp.preencher(m, campos, {"tirantes": linhas})
    tx = _textos(doc)
    # cada carga no seu lugar (a de cima é a da 1ª linha)
    assert tx["CARGA DE TRABALHO= 24 tf"].pontos[0][1] > tx["CARGA DE TRABALHO= 28 tf"].pontos[0][1]
    # bloco: 1ª linha no lugar, as seguintes descem um passo cada; «\t» recua 4 alturas de letra
    y0 = tx["SOLUÇÃO PARA O TRECHO:"].pontos[0][1]
    x0 = tx["SOLUÇÃO PARA O TRECHO:"].pontos[0][0]
    assert tx["A"].pontos[0][1] == pytest.approx(y0 - desce["passo"])
    assert tx["B"].pontos[0][1] == pytest.approx(y0 - 2 * desce["passo"]) and tx["B"].pontos[0][0] == pytest.approx(x0)
    h_m = tx["A"].altura_texto * 75 / 1000.0
    assert tx["A"].pontos[0][0] == pytest.approx(x0 + tp.TAB * h_m)
    # cotas: a viva do modelo leva o valor do projeto; a de texto próprio também
    cotas = sorted(o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Cota linear")
    assert cotas == ["200", "60"]
    # tabela de 3 linhas: a moldura fechada desce até y_dados − 3·45 cm; a célula de 2 linhas vira 2 textos
    yd, h = (Y_DADOS + 500) / 100, H / 100
    moldura = [o.primitiva for o in doc.objetos if o.primitiva is not None and o.primitiva.fechada]
    assert len(moldura) == 1 and min(y for _, y in moldura[0].pontos) == pytest.approx(yd - 3 * h)
    assert {"CE1", "TIR-01 ATÉ TIR-06", "CE2", "TIR-07 ATÉ TIR-08"} <= set(tx)
    assert tx["CE1"].pontos[0][1] > tx["TIR-01 ATÉ TIR-06"].pontos[0][1]
    assert "TIR-01 ATÉ TIR-54" not in tx
    assert tx["ABAIXO"].pontos[0][1] == pytest.approx((-400 + 500) / 100 - h)          # desceu uma linha (3 − 2)


def test_bloco_com_mais_linhas_que_o_modelo_tira_as_vazias(tmp_path):
    m = _modelo(tmp_path)
    passo = m.parametros["descem"]["SOLUCAO"]["passo"]
    doc = tp.preencher(m, {"SOLUCAO": "L1\n\nL2\n\nL3"}, {})
    tx = _textos(doc)
    assert tx["L3"].pontos[0][1] == pytest.approx(tx["L1"].pontos[0][1] - 2 * passo)   # 5 > 3 linhas: sem as vazias


@pytest.fixture(scope="module")
def c12():
    proj, ed, c = _caso_com_lajes()
    r = dc.dimensionar_cortina(ed, c, proj)
    assert r.erro is None
    return proj, ed, c, r


def test_valores_da_atirantada_a_mao(c12):
    _proj, ed, c, r = c12
    campos, tabelas = ct.valores_atirantada(ed, c, r, 0.0)
    # ⌈6,00/2,50⌉ = 3 tirantes por linha, numerados por trecho e linha
    assert (campos["TIR_1"], campos["TIR_2"], campos["N_TIRANTES"]) == ("TIR-01 À TIR-03", "TIR-04 À TIR-06", "6")
    # item 4: execução na cota da linha; escavação 0,50 m abaixo (folga do critério, a da fase do cálculo)
    assert tabelas == {"tirantes": [["CE1\nTIR-01 ATÉ TIR-06", "TIR-01 ATÉ TIR-03", "-2,50", "-2,00"],
                                    ["CE1\nTIR-01 ATÉ TIR-06", "TIR-04 ATÉ TIR-06", "-5,50", "-5,00"]]}
    # carga de trabalho: a maior T característica das fases (motor), em tf (÷ 9,80665), inteira
    t = r.trechos[0]
    for j in (1, 2):
        T = max(x["T"] for f in t.analise["resumo"]["reacoes_fases"] for x in f["reacoes"] if x["linha"] == j)
        assert campos[f"CARGA_{j}"] == f"CARGA DE TRABALHO= {T / 9.80665:.0f} tf"
    assert (campos["CARATER_1"], campos["CARATER_2"]) == ("TIRANTE PROVISÓRIO", "TIRANTE PERMANENTE")
    # corte AA: o pavimento entre as linhas (Subsolo 01, −3,00); cotas em cm: 200, 500, 300 − 200 = 100,
    # 500 − 300 = 200, 800 − 500 = 300; ficha 3,70 m; D 0,60 m
    assert (campos["NIVEL_1_NOME"], campos["NIVEL_1"]) == ("NÍVEL SUBSOLO 01", "-3,00")
    assert [campos[k] for k in ("COTA_Z1", "COTA_Z2", "COTA_Z1_N1", "COTA_N1_Z2", "COTA_Z2_FUNDO", "COTA_FICHA",
                                "COTA_D")] == ["200", "500", "100", "200", "300", "370", "60"]
    assert (campos["LL_1"], campos["LA_1"]) == ("8,00", "6,00")
    assert campos[tp.CAMPO_PASSO_ESTACAS] == pytest.approx(1.0)                         # justaposta: s = D = 0,60
    # solução: P0 = 200 kN = 20,4 tf → «20 tf»; monobarra √(4·804/π) = 32,0 mm
    sol = campos["SOLUCAO"].split("\n")
    assert sol[:2] == ["SOLUÇÃO PARA O TRECHO:", "a. Ficha adotada: 3,70 metros"]
    assert "\t1ª linha: 2,00 m (cota -2,00m)" in sol and "\t2ª linha: 20 tf" in sol
    assert "\t1ª linha: Ø 32 mm (A = 804 mm², fyk = 1050 MPa)" in sol
    # sequência: 8–9 linha 1, 10–11 linha 2, 12 fundações, 13 e 14 as lajes de baixo para cima (Subsolo 02 e 01;
    # o 03 é o fundo); 15 a laje do topo, 16 o desligamento (há linha provisória), 17 a nota final
    seq = [x for x in campos["SEQUENCIA"].split("\n") if x]
    assert seq[0] == "8 - ESCAVAÇÃO DO TERRENO ATÉ A COTA DE EXECUÇÃO DA 1ª LINHA DE TIRANTES (-2,50m)."
    assert seq[1] == "\t8.1 EXECUÇÃO DA VIGA DE ANCORAGEM DA 1ª LINHA DE TIRANTES"
    assert [x.split(" - ")[0] for x in seq if not x.startswith("\t")] == ["8", "9", "10", "11", "12", "13", "14"]
    assert "SUBSOLO 02" in seq[-2] and "SUBSOLO 01" in seq[-1]
    assert (campos["ITEM_TOPO"], campos["PAV_TOPO"]) == ("15", "TÉRREO")
    assert campos["ITEM_DESLIGAMENTO"] == "16 - DESLIGAMENTO DOS TIRANTES PROVISÓRIOS." and campos["ITEM_FINAL"] == "17"


def test_detalhar_a_atirantada_com_e_sem_o_modelo(tmp_path, c12, monkeypatch):
    from estructo.aplicacoes import detalhar as dtl
    from estructo.aplicacoes import impossivel_dimensionar as imp
    proj, ed, _c, _r = c12
    # o caso não atende no ELU (arrancamento do tirante da linha 2): sem o crivo da ID.2 (D-1291), fora deste teste
    monkeypatch.setattr(imp, "recusa_cortina", lambda res: None)
    dt.definir_biblioteca_do_escritorio(None)
    try:
        docs, avisos = dtl.gerar(proj, ed, ("cortinas",))
        assert not any("CORTES" in d.nome for d in docs)
        assert any(ct.AVISO_SEM_MODELO_ATIRANTADA in a for a in avisos)
        bib = dt.BibliotecaDetalhes()
        dt.criar_categoria(bib, ct.CATEGORIA)
        dt.adicionar(bib, _modelo(tmp_path))
        caminho = tmp_path / "bib.estructo-detalhes.json"
        dt.gravar(bib, caminho)
        dt.definir_biblioteca_do_escritorio(caminho)
        docs, avisos = dtl.gerar(proj, ed, ("cortinas",))
        tip = [d for d in docs if d.nome == "CE1 CORTES E VIGAS DE ANCORAGEM"]
        assert len(tip) == 1 and not any("modelo" in a for a in avisos)
        assert "CARGA DE TRABALHO= 24 tf" in _textos(tip[0])
    finally:
        dt.definir_biblioteca_do_escritorio(None)


def test_estacas_em_planta_no_passo_do_projeto_e_cabecalho_em_3mm(tmp_path):
    """Pedidos de 28/11/2026: «ajuste a indicação das estacas em planta» (justaposta: encostadas, a manta nas juntas)
    e «sobre o cabeçalho, deixe a letra com 3 mm». Croqui sintético como o do modelo: estacas de raio 40 cm em y = 0,
    espaçadas 240 cm (x = 0, 240, 480) e a cortada no fim (arco em x = 720); chamada para o centro da do meio; seta
    «SOLO» logo acima da linha. Oráculo à mão: passo 1 (justaposta) → centros 720 − 80k ≥ 0: 640, 560, …, 0 (9);
    a chamada vai ao centro novo mais próximo de (240, 0): (240, 0); a seta sobe até ficar a 15 cm das estacas."""
    caminho = tmp_path / "croqui.dxf"
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 5
    msp = doc.modelspace()
    for x in (0, 240, 480):
        msp.add_circle((x, 0), 40)
    msp.add_arc((720, 0), 40, 31, 310)
    msp.add_line((240, 0), (300, 200))                                   # chamada «ESTACAS»
    msp.add_line((640, 45), (690, 100))                                  # seta «SOLO», ponta 5 cm acima da estaca
    msp.add_text("Nível de escavação", height=30).set_placement((0, 400))
    doc.saveas(caminho)
    m = tp.de_regiao_dxf(caminho, (-100, -100, 900, 500), "Croqui", ct.CATEGORIA, 75, "cm",
                         estacas_planta=[{"caixa": (-60, -60, 800, 60), "y": 0, "x0": 0, "x1": 720, "raio": 40,
                                          "afasta": [(630, 41, 700, 110)], "folga": 15}],
                         alturas=[{"caixa": (-10, 390, 10, 410), "altura_mm": 3.0}])
    cab = next(a for a in m.anotacoes if a.tipo == "Texto")
    assert cab.altura_texto == pytest.approx(3.0)
    # 30 cm a 1:75 = 4 mm → 3 mm: o texto encolhe pelo centro (largura estimada 0,8·h por letra)
    assert cab.pontos[0][0] == pytest.approx(1.0 + tp.LARGURA_LETRA * (4.0 - 3.0) * 75 / 1000 * len(cab.texto) / 2)
    doc_p = tp.preencher(m, {tp.CAMPO_PASSO_ESTACAS: 1.0}, {})
    centros = sorted(round(o.primitiva.pontos[0][0] - 1.0, 6) for o in doc_p.objetos
                     if o.primitiva is not None and o.primitiva.tipo == "Círculo")
    assert centros == pytest.approx([0.8 * k for k in range(9)])
    linhas = [o.primitiva.pontos for o in doc_p.objetos if o.primitiva is not None and o.primitiva.tipo == "Linha"]
    assert any(p[0] == pytest.approx((3.4, 1.0)) for p in linhas)                        # (240, 0) + origem (100, 100)
    seta = next(p for p in linhas if p[1][0] == pytest.approx(7.9))
    # ponta (640, 45) a 45 cm do centro novo (640, 0), menos que 40 + 15 = 55: sobe 10 cm (y 55 → 1,55 m com a origem)
    assert seta[0][1] == pytest.approx(1.55)
    # espaçada como no modelo (passo 3): os círculos voltam a 0, 240, 480
    doc_e = tp.preencher(m, {tp.CAMPO_PASSO_ESTACAS: 3.0}, {})
    assert sorted(round(o.primitiva.pontos[0][0] - 1.0, 6) for o in doc_e.objetos
                  if o.primitiva is not None and o.primitiva.tipo == "Círculo") == pytest.approx([0.0, 2.4, 4.8])
