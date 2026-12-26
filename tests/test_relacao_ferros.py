"""P.3g1: tabela de ferros, resumo de aço e conferência tirados dos ferros do documento (oráculos à mão)."""
import math

import pytest

from estructo.desenho import documento as dd
from estructo.desenho import relacao_ferros as rf
from estructo.desenho.ferro_desenho import Ferro

# massa linear nominal (NBR 7480): 7850 kg/m³ × π·ø²/4, calculada à mão
ML_10 = 7850 * math.pi * 0.010 ** 2 / 4      # 0,616538 kg/m
ML_5 = 7850 * math.pi * 0.005 ** 2 / 4       # 0,154134 kg/m


def _reto(marca=1, qtd=1, comp=2.0, bitola=10.0, aco="50A"):
    return Ferro(pontos=[(0.0, 0.0), (comp, 0.0)], bitola=bitola, aco=aco, marca=marca, quantidade=qtd, tipo="reto")


def _estribo(marca=2, ganchos=False):
    # contorno 0,20 × 0,40 m, 60A ø5, faixa de 1,80 m a cada 0,20 m
    return Ferro(pontos=[(0.0, 0.0), (0.2, 0.0), (0.2, 0.4), (0.0, 0.4)], bitola=5.0, aco="60A", uso="estribo",
                 fechada=True, marca=marca, faixa=[(0.0, -0.1), (1.8, -0.1), 0.2], tipo="estribo",
                 ganchos_no_eixo=ganchos)


def _doc(*ferros):
    return dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(ferro=f) for f in ferros])


def test_posicoes_somam_os_ferros_da_mesma_marca():
    doc = _doc(_reto(qtd=3), _reto(qtd=2), _estribo())
    pos = rf.posicoes(doc, "V1")
    assert [(p.marca, p.aco, p.bitola_mm, p.total_barras, p.comprimento_cm) for p in pos] == [
        (1, "50A", 10.0, 5, 200),
        # faixa: ceil(1,80/0,20) + 1 = 10 estribos; comprimento pelas externas (D-139):
        # perímetro 120 cm + 4 dobras de 90° × ø·tan 45° = 4 × 0,5 cm = 122 cm
        (2, "60A", 5.0, 10, 122)]
    assert pos[1].espacamento_cm == 20


def test_tabela_e_resumo_do_documento():
    doc = _doc(_reto(qtd=3), _reto(qtd=2), _estribo())
    tab = rf.tabela(doc, "V1")
    assert [(l.aco, l.pos, l.bitola, l.quantidade, l.comprimento_unit_cm, l.comprimento_total_cm) for l in tab] == [
        ("50A", 1, "10", 5, 200, 1000), ("60A", 2, "5", 10, 122, 1220)]
    r = rf.resumo(doc, "V1", perdas=0.0)
    assert [(l.aco, l.bitola) for l in r.linhas] == [("50A", "10"), ("60A", "5")]
    assert r.linhas[0].comprimento_m == pytest.approx(10.0)
    assert r.linhas[0].peso_kgf == pytest.approx(10.0 * ML_10)          # 6,165 kg
    assert r.linhas[1].peso_kgf == pytest.approx(12.2 * ML_5)           # 1,880 kg
    r = rf.resumo(doc, "V1")                                            # perdas de 7,5 % (D-06)
    assert r.total_por_aco["50A"] == pytest.approx(10.0 * ML_10 * 1.075)


def test_documento_sem_ferros_da_tabela_vazia():
    doc = dd.DocumentoDesenho()
    assert rf.tabela(doc) == [] and rf.resumo(doc).linhas == () and rf.conferir(doc) == []


def test_marca_com_ferros_diferentes_avisa_e_fica_com_o_maior():
    a, b = _reto(qtd=3), _reto(qtd=2, comp=3.0)
    doc = _doc(a, b)
    avisos = rf.conferir(doc)
    div = [x for x in avisos if x.codigo == "MARCA-DIVERGENTE"]
    assert len(div) == 1 and set(div[0].ids) == {doc.objetos[0].id, doc.objetos[1].id}
    # hipótese conservadora (D-146): a tabela não esconde ferro; soma as quantidades e usa o maior comprimento
    (p,) = rf.posicoes(doc)
    assert (p.total_barras, p.comprimento_cm) == (5, 300)


def test_mesma_forma_com_marcas_diferentes_avisa():
    doc = _doc(_reto(marca=1), _reto(marca=3))
    (av,) = [x for x in rf.conferir(doc) if x.codigo == "MESMA-FORMA"]
    assert set(av.ids) == {o.id for o in doc.objetos}
    assert "renumer" in av.mensagem.lower()


def test_estribo_sem_ganchos_avisa():
    doc = _doc(_estribo(ganchos=False), _estribo(marca=5, ganchos=True))
    avisos = [x for x in rf.conferir(doc) if x.codigo == "ESTRIBO-SEM-GANCHOS"]
    assert [x.ids for x in avisos] == [(doc.objetos[0].id,)]


def test_pino_abaixo_do_minimo_avisa():
    f = Ferro(pontos=[(0.0, 0.0), (1.0, 0.0), (1.0, 0.5)], bitola=10.0, aco="50A", marca=1, pino=30.0)
    doc = _doc(f)
    (av,) = [x for x in rf.conferir(doc) if x.codigo == "BARRA"]
    assert av.ids == (doc.objetos[0].id,) and "abaixo do mínimo" in av.mensagem      # 30 mm < 5ø = 50 mm


def test_ferro_sem_problema_nao_avisa():
    assert rf.conferir(_doc(_reto(), _estribo(ganchos=True))) == []


# --- desenho da tabela, em Romans -----------------------------------------------------------------------------------
def test_desenho_da_tabela_textos_em_romans_e_alturas_do_modelo():
    from estructo.desenho import tabela_aco as ta
    doc = _doc(_reto(qtd=3), _estribo())
    rep = ta.desenho_tabela([("V1", rf.tabela(doc, "V1"))], (0.0, 0.0), escala=50)
    assert all(t.fonte == "Romans" for t in rep.textos)
    mm = 50 / 1000.0
    textos = [t.texto for t in rep.textos]
    assert textos[:11] == ["AÇO", "POS", "BIT", "QUANT", "COMPRIMENTO", "UNIT", "TOTAL", "mm", "cm", "cm", "V1"]
    assert [t.altura_texto for t in rep.textos[:11]] == [2.5] * 7 + [2.0] * 3 + [2.5]   # modelo: 2,5 e 2,0 mm
    assert textos[11:] == ["50A", "1", "10", "3", "200", "600", "60A", "2", "5", "10", "122", "1220"]
    assert all(t.altura_texto == 2.0 for t in rep.textos[11:])
    # a grade: 110 mm de largura; cabeçalho 13,12 + título 4,38 + 2 × 3,5 = 24,5 mm de altura
    x = [p[0] for pr in rep.linhas for p in pr.pontos]
    y = [p[1] for pr in rep.linhas for p in pr.pontos]
    assert max(x) - min(x) == pytest.approx(110.0 * mm) and min(y) == pytest.approx(-24.5 * mm)
    assert min(x) == pytest.approx(0.0) and max(y) == pytest.approx(0.0)


def test_desenho_do_resumo_fecha_com_os_totais_por_aco():
    from estructo.desenho import tabela_aco as ta
    doc = _doc(_reto(qtd=3), _estribo())
    rep = ta.desenho_resumo(rf.resumo(doc, "V1"), (0.0, 0.0), escala=50)
    textos = [t.texto for t in rep.textos]
    # 50A ø10: 6,00 m × 0,6165 × 1,075 = 3,98 kgf → 4; 60A ø5: 12,20 m × 0,1541 × 1,075 = 2,02 → 2. Bitola
    # crescente (ø5 antes de ø10) e os totais na ordem em que os aços aparecem, como no modelo
    assert textos[8:] == ["60A", "5", "12", "2", "50A", "10", "6", "4", "Peso Total        60A =", "2 kgf",
                          "Peso Total        50A =", "4 kgf"]
    assert all(t.fonte == "Romans" for t in rep.textos)


def test_marca_com_bitolas_diferentes_pesa_cada_ferro_na_sua_bitola():
    # N1: 10 ø10 de 3,00 m e 10 ø16 de 2,50 m (revisão do P.3g1). À mão, sem perdas:
    # 30 m × 0,6165 = 18,50 kg (ø10) e 25 m × 7850·π·0,016²/4 = 25 × 1,5783 = 39,46 kg (ø16): 57,96 kg no total
    doc = _doc(_reto(qtd=10, comp=3.0), _reto(qtd=10, comp=2.5, bitola=16.0))
    r = rf.resumo(doc, perdas=0.0)
    assert [(l.bitola, l.comprimento_m) for l in r.linhas] == [("10", pytest.approx(30.0)), ("16", pytest.approx(25.0))]
    assert r.total_por_aco["50A"] == pytest.approx(30 * ML_10 + 25 * 7850 * math.pi * 0.016 ** 2 / 4)
    # a linha da tabela é a do ferro de maior massa por barra: ø16 de 250 cm (3,95 kg) contra ø10 de 300 cm (1,85 kg)
    (p,) = rf.posicoes(doc)
    assert (p.bitola_mm, p.comprimento_cm, p.total_barras) == (16.0, 250, 20)


def test_espacamento_da_chamada_e_o_nominal_da_faixa():
    f = _estribo()
    f.faixa = [(0.0, -0.1), (1.5, -0.1), 0.18]            # 1,50 m c/18: 10 barras, real 150/9 = 16,7 cm; nominal 18
    (p,) = rf.posicoes(_doc(f))
    assert p.espacamento_cm == 18


def test_espacamentos_diferentes_na_mesma_marca_avisam():
    a, b = _estribo(ganchos=True), _estribo(ganchos=True)
    b.faixa = [(0.0, -0.1), (1.8, -0.1), 0.15]
    doc = _doc(a, b)
    assert [x.codigo for x in rf.conferir(doc)] == ["ESPACAMENTO-DIVERGENTE"]
    assert rf.posicoes(doc)[0].espacamento_cm is None
