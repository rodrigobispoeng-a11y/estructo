"""PB.8d (ponte TQS sem perda, D-1255): treliçada de contorno não retangular, numeração das fundações e nó de
amarração do bloco de vários pilares. Edifícios inventados; oráculos à mão em cada teste."""
import json
from types import SimpleNamespace

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo.elementos import Laje, NervuraLaje, VazioLaje
from estructo.modelo.formas_nervura import FormaNervura
from estructo.tqs import ida

# treliçada TR12 h 12, intereixo 42, bloco de 33 × 120 (o enchimento conferido no ENCHTRE.DAT, S.5d)
FORMA = FormaNervura("TR12 h 12 i 42", "teste", "unidirecional", 0.12, 0.42, 0.33, 0.33, comprimento=1.20)
TRAPEZIO = [(0.0, 0.0), (5.0, 0.0), (4.0, 3.0), (0.0, 3.0)]


def _edificio(vazios):
    fund, tipo = Pavimento("Fundação", 0.0, 0.0, "Fundação"), Pavimento("Tipo", 3.0, 3.0, "Tipo")
    laje = Laje("L1", tipo="Treliçada", contorno=TRAPEZIO, espessura=0.16)
    laje.nervura = NervuraLaje(FORMA, 0.04, 0.0, 0.0, vazios)
    tipo.lajes.append(laje)
    return Edificio("N", pavimentos=[fund, tipo])


def test_trelicada_nao_retangular_vai_com_os_blocos_da_laje():
    """Trapézio (0;0)–(5;0)–(4;3)–(0;3) com três blocos: dois inteiros (medidas 0 = as da fôrma: 120 ao longo da
    vigota e 33 de largura) e um cortado junto da borda inclinada com 60 cm ao longo da vigota. Vão os três VNERV, pelo
    centro em cm, com as medidas: (100; 50) 120 × 33, (220; 50) 120 × 33, (340; 92) 60 × 33. Nervura LNX = 42 − 33 = 9;
    a laje não sai maciça."""
    e = _edificio([VazioLaje((1.0, 0.5)), VazioLaje((2.2, 0.5)), VazioLaje((3.4, 0.92), 0.60, 0.0)])
    pac = json.loads(json.dumps(ida.pacote(e)))
    n = pac["plantas"][1]["lajes"][0]["nervura"]
    assert n["trelicada"] and n["catalogo_tqs"] == ["EPS LEV Unidirecional", "H12/33/120"]
    assert n["x"] == pytest.approx([9.0, 33.0, 0.0])
    assert [(v["centro"], v["dx"], v["dy"]) for v in n["vazios"]] == [
        ([100.0, 50.0], 120.0, 33.0), ([220.0, 50.0], 120.0, 33.0), ([340.0, 92.0], 60.0, 33.0)]
    assert not any("maciça" in a or "não retangular" in a for a in pac["avisos"])


def test_trelicada_nao_retangular_sem_blocos_sai_macica_com_aviso():
    """Sem blocos lançados o TQS não discretiza a treliçada em grelha (S.5d): sai maciça, com o aviso de distribuir."""
    pac = ida.pacote(_edificio([]))
    assert "nervura" not in pac["plantas"][1]["lajes"][0]
    assert any("não retangular sem os blocos" in a for a in pac["avisos"])
    assert any("treliçada sai como maciça" in a for a in pac["avisos"])


def test_trelicada_lida_do_tqs_volta_com_os_vnerv_o_enchimento_e_a_linha_trelicada():
    """As treliçadas das OBRA-1/2/3 saíam maciças na ida (enchimento «EPS Unidirecional» «H12/40/100» fora da tabela
    conferida no S.5d). A laje do LDF do T.10l (L1, NERV LNX 9 DNX 40, «TRELICADA 'EPS Unidirecional' 'H12/40/100'
    3 10.0 3.0 13.0 3.0 0», três VNERV de 100, 100 e 60 × 40) volta com o enchimento da obra, a linha TRELICADA como
    estava e os três VNERV nos mesmos centros (cm) e tamanhos: (−4800; −100) 100 × 40, (−4700; −100) 100 × 40,
    (−4600; −100) 60 × 40. Nervura LNX = 49 − 40 = 9 (intereixo = DNX + LNX/2·2 = 49)."""
    from types import SimpleNamespace

    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    from estructo.tqs.ldf import ler_ldf
    from tests.test_tqs_montar import _Gravador, mt
    from tests.test_tqs_trelicada_t10l import BASE, FATOR, TOPO
    topo = TOPO.replace("'H12/40/100' 1 0.0 3.0", "'H12/40/100' 3 10.0 3.0")
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(BASE, FATOR, tolerante=True)),
               PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(topo, FATOR, tolerante=True))]
    e, _ = edificio_de_ldf("T", plantas, 25.0)
    laje = e.pavimentos[1].lajes[0]
    assert laje.nervura.dados_tqs == {"trelicada": ["EPS Unidirecional", "H12/40/100"],
                                      "numeros": [3.0, 10.0, 3.0, 13.0, 3.0, 0.0]}
    pac = json.loads(json.dumps(ida.pacote(e)))
    n = pac["plantas"][1]["lajes"][0]["nervura"]
    assert n["catalogo_tqs"] == ["EPS Unidirecional", "H12/40/100"]
    assert n["x"] == pytest.approx([9.0, 40.0, 0.0]) and n["intereixo"] == pytest.approx(49.0)
    assert n["linha_trelicada"] == [3.0, 10.0, 3.0, 13.0, 3.0, 0.0]
    assert [(v["centro"], v["dx"], v["dy"]) for v in n["vazios"]] == [
        ([pytest.approx(-4800.0), pytest.approx(-100.0)], 100.0, 40.0),
        ([pytest.approx(-4700.0), pytest.approx(-100.0)], 100.0, 40.0),
        ([pytest.approx(-4600.0), pytest.approx(-100.0)], 60.0, 40.0)]
    assert not any(laje.nome in a and "maciça" in a for a in pac["avisos"])
    ops, _ = mt.plano(pac)
    log: list = []
    M = SimpleNamespace(Model=lambda: _Gravador(log, "mod"), Polygon=lambda mod: _Gravador(log, "pol"),
                        SLABTYPE_MACICA=0, SLABTYPE_NERVUR=1, SLABTYPE_TRELIC=2, TPLOAD_CARLAJ=1)
    mt.Montador(None, M, log=lambda s: None).modelo([op for op in ops if op[0] == "laje"])
    geo = "mod.floors.GetFloor.current.floorSlabData.slabGeometry"
    assert (f"{geo}.mouldID", "=", "H12/40/100") in log
    assert [c for c in log if c[0] == f"{geo}.latticeTraverseRibEvery"][-1][2] == 3
    assert [c for c in log if c[0] == f"{geo}.latticeTraverseWidth"][-1][2] == 10.0
    assert len([c for c in log if len(c) == 2 and c[0].endswith("create.CreateSlabMould")]) == 3


def test_vigota_a_89_999_graus_e_a_de_90():
    """OBRA-2 L104/L105: ANG 89,999 no LDF; a vigota é a de 90° (tolerância 0,01°), não sai maciça por isso."""
    e = _edificio([VazioLaje((1.0, 0.5))])
    e.pavimentos[1].lajes[0].nervura.angulo = 89.999
    pac = ida.pacote(e)
    n = pac["plantas"][1]["lajes"][0]["nervura"]
    assert n["angulo"] == 90.0 and len(n["vazios"]) == 1


QUATRO_BASE = """GEOMETRIA
 1 100.0, 200.0
 2 250.0, 200.0
 3 250.0, 339.0
 4 100.0, 339.0
  P20 4 NAS AP8020
  P21 3 NAS AP8020
  P25 1 NAS AP8020
  P26 2 NAS AP8020
  P8020 '0003' 1 FUNDACAO RP25 RP26 RP21 RP20 SVENTO
FIM
DIMENSOES
  P20 R 14.000/30.000 BASE 7.000000,15.000000 HFUN 55.000
  P21 R 14.000/30.000 BASE 7.000000,15.000000 HFUN 55.000
  P25 R 14.000/30.000 BASE 7.000000,15.000000 HFUN 55.000
  P26 R 14.000/30.000 BASE 7.000000,15.000000 HFUN 55.000
  P8020 R 180.000/180.000 BASE 15.000000,20.500000 EMCONTSOL FUNDACAO 1 1 25.0 60.0 1 180.00 180.00 60.00 4 0 40.00 5.00 110.00 110.00 35.00 800.00 0.000 1.680 0.294
FIM
"""
QUATRO_TOPO = """GEOMETRIA
 1 100.0, 200.0
 2 250.0, 200.0
 3 250.0, 339.0
 4 100.0, 339.0
  P20 4 MOR
  P21 3 MOR
  P25 1 MOR
  P26 2 MOR
FIM
DIMENSOES
  P20 R 14.000/30.000 BASE 7.000000,15.000000
  P21 R 14.000/30.000 BASE 7.000000,15.000000
  P25 R 14.000/30.000 BASE 7.000000,15.000000
  P26 R 14.000/30.000 BASE 7.000000,15.000000
FIM
"""


def _quatro():
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    from estructo.tqs.ldf import ler_ldf
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(QUATRO_BASE, 9.80665)),
               PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(QUATRO_TOPO, 9.80665))]
    return edificio_de_ldf("T", plantas, 25.0)[0]


def test_bloco_de_quatro_pilares_guarda_o_numero_e_a_ordem_dos_rp():
    """OBRA-1, bloco «P8020 '0003' 6 FUNDACAO RP25 RP26 RP21 RP20» (P20, P21 em cima, P25, P26 embaixo, 150 × 139 cm):
    na rodada EST-PB8C2 a ida saiu «P8020 … 20 FUNDACAO RP20 RP21 RP25 RP26» (nó do P20, BASE 139 cm acima). A
    importação guarda o número 8020 e a ordem 25, 26, 21, 20; a ida os devolve e a montagem cria os quatro pilares
    nessa ordem, no lugar do primeiro deles (os outros pilares ficam como vieram)."""
    from tests.test_tqs_montar import mt
    e = _quatro()
    b = e.pavimentos[0].blocos[0]
    assert b.dados_tqs["numero"] == 8020 and b.dados_tqs["rp"] == ["P25", "P26", "P21", "P20"]
    pac = json.loads(json.dumps(ida.pacote(e)))
    f = pac["plantas"][0]["fundacoes"][0]
    assert f["numero_tqs"] == 8020 and f["ordem_rp"] == ["P25", "P26", "P21", "P20"]
    pac["pilares"] = [{"nome": "P1"}] + pac["pilares"] + [{"nome": "P30"}]
    assert [p["nome"] for p in mt.ordem_de_criacao(pac)] == ["P1", "P25", "P26", "P21", "P20", "P30"]
    assert mt.fundacao("Fundação", f)[10] == 8020


def test_numero_da_fundacao_do_estructo_e_8000_mais_o_pilar():
    """Regra dos originais (OBRA-1 P8020 sob P20…P26; OBRA-3 P8901 'SB1' sob o P901): 8000 + o menor número dos
    pilares que nascem nela. Sem o lido (fundação do Estructo), a ida manda 8020 para o bloco dos quatro pilares; o
    lido diferente da regra (OBRA-2 «P8116 'BB5'» sob o P905) volta como estava; pilar sem número («PA») não dá número."""
    e = _quatro()
    b = e.pavimentos[0].blocos[0]
    b.dados_tqs = {k: v for k, v in b.dados_tqs.items() if k not in ("numero", "rp")}
    f = ida.pacote(e)["plantas"][0]["fundacoes"][0]
    assert f["numero_tqs"] == 8020 and "ordem_rp" not in f
    assert ida._ident_fundacao(SimpleNamespace(dados_tqs={"numero": 8116}), ["P905"]) == {"numero_tqs": 8116}
    assert ida._ident_fundacao(SimpleNamespace(dados_tqs={}), ["P905"]) == {"numero_tqs": 8905}
    assert ida._ident_fundacao(SimpleNamespace(dados_tqs={}), ["PA"]) == {}


def test_montagem_grava_o_numero_da_fundacao_sem_renumerar():
    """Rodada EST-PB8C2: «P8901 'SB1'» do original saía «P8027 'SB1'» (o TQS numera em sequência). A montagem grava o
    número, o título e renumerable 0 no columnIdent da fundação criada, como nos pilares. Rodada EST-PB8D-MODELO: o
    TQS soma 8000 ao objectNumber (8001 enviado saiu P16001); para P8002 no LDF vai objectNumber 2."""
    from tests.test_tqs_montar import mt
    from tests.test_tqs_pb8c_fundacoes_ldf import BLOCO, _fund, _ldf

    def ns(**k):
        return SimpleNamespace(**k)
    geo = ns(sectionType=None, sectionAngle=None, xDimension=None, yDimension=None)
    dc = ns(columnGeometry=geo, columnInsertion=ns(insertionType=None), columnStarts=None, columnExposure=0)
    fd = ns()
    g = ns(foundationColumnData=dc, foundationData=fd, foundationsTopFaceRecess=None, spreadFootingSideWalls=None)
    ident = ns(objectTitle="", objectNumber=0, renumerable=1)
    criada = ns(columnIdent=ident, foundationData=fd)
    f = ns(create=ns(CreateFoundation=lambda x, y: criada))
    M = ns(COLUMNSTART_NASCEDIRT=0, FOUNDATION_ITIPOFUNDAC_SAPATA=0, FOUNDATION_ITIPOFUNDAC_BLOCO=1, COLUMNTYPE_C=1,
           COLUMNTYPE_R=0, COLUMNTYPE_P=2)
    m = mt.Montador.__new__(mt.Montador)
    m.M, m.log = M, lambda s: None
    e = _ldf(BLOCO.format(ang="360.000", fict=0, fx="19.0", fy="30.0"))
    m._fundacao(ns(current=ns(globalColumnData=g)), f, mt.fundacao("Fundação", _fund(e)))
    assert (ident.objectNumber, ident.objectTitle, ident.renumerable) == (2, "B2", 0)


def test_fundacao_sob_pilar_que_recebe_pilar_vai_sem_numero():
    """Rodadas EST-PB8D-O3-* (OBRA-3): com o número fixo na sapata S2, sob o P2 onde nasce o P103, e treliçadas na obra,
    o FXEXTME da 03-COBERTURA parava (a V304 perdia o nó no P103); sem o número só nela, o lote foi até o fim e o TQS deu
    o mesmo P8002 do original. Aqui: bloco B2 (P8002) sob o P2, que morre no Tipo, onde nasce o P103 «NAS AP2» com o
    centro dentro do P2: a ida manda o B2 sem número (o TQS numera); o bloco de um pilar sem pilar em cima manda o lido."""
    from tests.test_tqs_pb8c_fundacoes_ldf import BLOCO, _fund
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    from estructo.tqs.ldf import ler_ldf
    pilar = "P2 R 19.000/30.000 ANG 270.000 BASE 9.500000,15.000000"
    base = f"""GEOMETRIA
 1 100.0, 200.0
  P2 1 NAS AP8002
  P8002 'B2' 1 FUNDACAO RP2 SVENTO
FIM
DIMENSOES
  {pilar} HFUN 55.000
  {BLOCO.format(ang="360.000", fict=0, fx="19.0", fy="30.0")}
FIM
"""
    tipo = f"""GEOMETRIA
 1 100.0, 200.0
  P2 1 MOR
  P103 1 NAS AP2
FIM
DIMENSOES
  {pilar}
  P103 R 14.000/30.000 BASE 7.000000,15.000000
FIM
"""
    cob = """GEOMETRIA
 1 100.0, 200.0
  P103 1 MOR
FIM
DIMENSOES
  P103 R 14.000/30.000 BASE 7.000000,15.000000
FIM
"""
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(base, 9.80665)),
               PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(tipo, 9.80665)),
               PlantaTQS("Cobertura", "Cobertura", 6.0, 3.0, ler_ldf(cob, 9.80665))]
    e = edificio_de_ldf("T", plantas, 25.0)[0]
    assert e.pavimentos[0].blocos[0].dados_tqs["numero"] == 8002
    assert "numero_tqs" not in _fund(e)
    p103 = next(p for p in e.pilares if p.nome == "P103")
    p103.nasce_em = "Vinculado no solo"
    assert _fund(e)["numero_tqs"] == 8002
