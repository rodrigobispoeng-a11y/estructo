"""PB.8c (ponte TQS sem perda): as linhas FUNDACAO do LDF da ida iguais às do original.

Comparação linha a linha das rodadas EST-PB8B (OBRA-1, OBRA-2, OBRA-3) com os originais (07/12/2026): a ida perdia o
ANG dos blocos simétricos (360/270/180 → 0, 270 → 90), o pilar fictício (números 1 a 3 depois de FUNDACAO: flag e
B × H da seção do pilar nos eixos dele, às vezes desatualizado no próprio TQS), o SY do bloco triangular e o EMCONTSOL.
LDF inventados com o mesmo formato (coordenadas e nomes fictícios). Oráculos à mão em cada teste.
"""
import dataclasses
import importlib.util
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

from estructo.fundacoes.blocos.contrato import Estaca
from estructo.modelo.elementos import BlocoEstacas
from estructo.tqs import ida
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf
from tests.test_tqs_ida import edificio_exemplo

RAIZ = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("montar_no_tqs", RAIZ / "tools" / "tqs_ponte" / "montar_no_tqs.py")
mt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mt)

# bloco de 1 estaca 70 × 70 a 360°, sob o P2 R 19/30 a 270°; fictício «0 19.0 30.0» (B × H do P2, sem girar)
BLOCO = ("P8002 R 70.000/70.000 ANG {ang} BASE 35.000000,35.000000 EMCONTSOL FUNDACAO 1 {fict} {fx} {fy} 1 70.00 "
         "70.00 60.00 1 0 40.00 5.00 0.00 0.00 35.00 400.00 {ang} 1.680 0.294")


def _ldf(linha_bloco, pilar="P2 R 19.000/30.000 ANG 270.000 BASE 9.500000,15.000000 HFUN 55.000"):
    base = f"""GEOMETRIA
 1 100.0, 200.0
  P2 1 NAS AP8002
  P8002 'B2' 1 FUNDACAO RP2 SVENTO
FIM
DIMENSOES
  {pilar}
  {linha_bloco}
FIM
"""
    topo = f"""GEOMETRIA
 1 100.0, 200.0
  P2 1 MOR
FIM
DIMENSOES
  {pilar.split(' HFUN')[0]}
FIM
"""
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(base, 9.80665)),
               PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(topo, 9.80665))]
    return edificio_de_ldf("T", plantas, 25.0)[0]


def _fund(e, nome="B2"):
    return next(f for p in ida.pacote(e)["plantas"] for f in p.get("fundacoes", ()) if f["nome"] == nome)


def test_bloco_de_uma_estaca_volta_com_o_ang_e_o_ficticio_do_original():
    """B2 «ANG 360 … FUNDACAO 1 0 19.0 30.0 …»: a ida devolve 360° (o ângulo da seção do «pilar» da fundação, que o
    TQS grava como ANG e como 17º número) e o fictício 0, 19 × 30 (a OBRA-1Q gravava 30 × 19, a caixa girada)."""
    e = _ldf(BLOCO.format(ang="360.000", fict=0, fx="19.0", fy="30.0"))
    b = e.pavimentos[0].blocos[0]
    # PB.8d (D-1255): no Estructo o bloco fica a 0° (o detalhe não gira); o ANG do TQS fica em `dados_tqs`
    assert math.degrees(b.angulo) == pytest.approx(0.0) and b.dados_tqs["ang"] == pytest.approx(360.0)
    assert b.dados_tqs["ficticio"] == [0, 19.0, 30.0]
    f = _fund(e)
    assert f["angulo"] == pytest.approx(360.0) and f["ficticio_tqs"] == [0, 19.0, 30.0]
    op = mt.fundacao("Fundação", f)
    dados = dict(op[9])
    assert op[5][3] == pytest.approx(360.0) and op[6] == 0
    assert (dados["ficticiousColumnXDim"], dados["ficticiousColumnYDim"]) == (19.0, 30.0)
    assert f["centro"] == [pytest.approx(100.0), pytest.approx(200.0)]


def test_ficticio_desatualizado_no_tqs_volta_como_estava():
    """O TQS não refaz o fictício quando o pilar muda (OBRA-1 B8: «14.0 39.0» com o pilar 14/30). A ida devolve o
    lido, não o B × H atual (19 × 30)."""
    e = _ldf(BLOCO.format(ang="90.000", fict=0, fx="14.0", fy="39.0"))
    f = _fund(e)
    assert f["angulo"] == pytest.approx(90.0) and f["ficticio_tqs"] == [0, 14.0, 39.0]


def test_ficticio_do_estructo_vai_com_b_por_h_do_pilar_sem_girar():
    """Bloco do Estructo (sem dados do TQS) a 0° sob um pilar R 20 × 40 girado 90°: o fictício vai 20 × 40 (B × H do
    pilar, como o TQS guarda), não 40 × 20 (a caixa no sistema do bloco)."""
    e = edificio_exemplo()
    p1 = e.pilares[0]
    p1.angulo = math.pi / 2
    cont = ida.solidos.contorno_do_pilar(p1, p1.lances[0])
    centro = (sum(x for x, _ in cont) / len(cont), sum(y for _, y in cont) / len(cont))
    b = BlocoEstacas("B9", origem=centro, angulo=0.0,
                     contorno=[(-0.35, -0.35), (0.35, -0.35), (0.35, 0.35), (-0.35, 0.35)], altura=0.6,
                     embutimento=0.05, estacas=[Estaca("E1", 0.0, 0.0, 0.40, comprimento=8.0)], pilares=[p1.id],
                     arranjo="1")
    e.pavimentos[0].blocos.append(b)
    f = _fund(e, "B9")
    assert f["ficticio_tqs"] == [0, pytest.approx(p1.lances[0].b * 100), pytest.approx(p1.lances[0].h * 100)]
    assert f["secao"][1:3] == [pytest.approx(p1.lances[0].h * 100), pytest.approx(p1.lances[0].b * 100)]


def test_bloco_excentrico_vai_no_centro_dele_com_ficticio_do_original():
    """OBRA-1 B4 (BASE 23,126/36,735 no bloco 70 × 70 a 180°, fictício «1 14.0 30.0»): o nó é o pilar, e o bloco tem o
    centro fora dele. Cálculo à mão: canto do bloco no sistema local = nó − BASE = (−23,126; −36,735); centro local =
    canto + (35; 35) = (11,874; −1,735) cm; a 180° → planta = nó − (11,874; −1,735) = (88,126; 201,735). A ida insere o
    bloco no centro dele (D-1254) e devolve o fictício lido."""
    e = _ldf(BLOCO.format(ang="180.000", fict=1, fx="14.0", fy="30.0").replace(
        "BASE 35.000000,35.000000", "BASE 23.126051,36.734744"))
    b = e.pavimentos[0].blocos[0]
    assert b.origem == pytest.approx((0.88126, 2.01735), abs=1e-5)
    f = _fund(e)
    assert f["centro"] == [pytest.approx(88.126, abs=1e-3), pytest.approx(201.735, abs=1e-3)]
    assert f.get("excentrico") is True and f["ficticio_tqs"] == [1, 14.0, 30.0]
    assert mt.fundacao("Fundação", f)[6] == 1


DADOS_TRI = "FUNDACAO 1 0 14.0 50.0 1 144.28 124.95 50.00 3 1 25.00 5.00 75.00 60.00 30.00 800.00 0.000 2.164 0.615"
TRI = ("-793.649046,592.319443; -793.649046,482.678427; -763.649046,465.357919; -668.697141,520.178427; "
       "-668.697141,554.819443; -763.649046,609.639951;")


def _triangulo():
    base = f"""GEOMETRIA
 1 -724.498412, 537.498935
  PB 1 NAS AP9004
  P9004 'B4' 1 FUNDACAO RPB
FIM
DIMENSOES
  PB R 14.000/50.000 BASE 7.000000,25.000000 HFUN 45.000
  P9004 G {TRI} BASE -724.498412,537.498935 {DADOS_TRI}
FIM
"""
    topo = """GEOMETRIA
 1 -724.498412, 537.498935
  PB 1 MOR
FIM
DIMENSOES
  PB R 14.000/50.000 BASE 7.000000,25.000000
FIM
"""
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(base, 9.80665)),
               PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(topo, 9.80665))]
    return edificio_de_ldf("T", plantas, 25.0)[0]


def test_sy_do_triangulo_volta_como_estava():
    """OBRA-1 B11/B18: SX 100,17 e SY 86,60 no original; a ida mandava o lado nos dois. Aqui (formato do Mod-Padrão,
    test_tqs_blocos_ldf): SX 75 e SY 60, as estacas a 75 cm (o lado fecha com a DisF 30 pelo SX). A ida devolve SX 75 e
    SY 60; com o espaçamento mudado no Estructo, o SY volta a ser o lado."""
    e = _triangulo()
    b = e.pavimentos[0].blocos[0]
    assert b.dados_tqs == {"ficticio": [0, 14.0, 50.0], "sy": 60.0, "lado": pytest.approx(75.0), "ang": 0.0,
                           "numero": 9004}
    f = _fund(e, "B4")
    dados = dict(mt.fundacao("Fundação", f)[9])
    assert dados["pileCapPileXDist"] == pytest.approx(75.0) and dados["pileCapPileYDist"] == pytest.approx(60.0)
    b.estacas = [dataclasses.replace(s, x=s.x * 1.2, y=s.y * 1.2) for s in b.estacas]
    f = _fund(e, "B4")
    assert "sy_tqs" not in f
    dados = dict(mt.fundacao("Fundação", f)[9])
    assert dados["pileCapPileYDist"] == pytest.approx(90.0)


def test_fundacao_vai_em_contato_com_o_solo():
    """EMCONTSOL em todas as fundações dos originais: o pilar-fundação vai com columnExposure 1 (ICONTSOLO)."""
    def ns(**k):
        return SimpleNamespace(**k)
    geo = ns(sectionType=None, sectionAngle=None, xDimension=None, yDimension=None)
    dc = ns(columnGeometry=geo, columnInsertion=ns(insertionType=None), columnStarts=None, columnExposure=0)
    fd = ns()
    g = ns(foundationColumnData=dc, foundationData=fd, foundationsTopFaceRecess=None, spreadFootingSideWalls=None)
    criada = ns(columnIdent=ns(objectTitle=""), foundationData=fd)
    f = ns(create=ns(CreateFoundation=lambda x, y: criada))
    M = ns(COLUMNSTART_NASCEDIRT=0, FOUNDATION_ITIPOFUNDAC_SAPATA=0, FOUNDATION_ITIPOFUNDAC_BLOCO=1, COLUMNTYPE_C=1,
           COLUMNTYPE_R=0, COLUMNTYPE_P=2)
    m = mt.Montador.__new__(mt.Montador)
    m.M, m.log = M, lambda s: None
    e = _ldf(BLOCO.format(ang="360.000", fict=0, fx="19.0", fy="30.0"))
    m._fundacao(ns(current=ns(globalColumnData=g)), f, mt.fundacao("Fundação", _fund(e)))
    assert dc.columnExposure == 1
    assert (fd.ficticiousColumn, fd.ficticiousColumnXDim, fd.ficticiousColumnYDim) == (0, 19.0, 30.0)


def test_titulo_proprio_do_pilar_volta_ao_tqs():
    """OBRA-3 «P901 'PB1' 24 NAS AP8901»: a ida perdia o título. A importação guarda 'PB1' e a montagem cria o pilar
    901 com o título 'PB1'."""
    e = _ldf(BLOCO.format(ang="360.000", fict=0, fx="19.0", fy="30.0"))
    p2 = next(p for p in e.pilares if p.nome == "P2")
    assert p2.titulo_tqs == ""
    base = """GEOMETRIA
 1 100.0, 200.0
  P901 'PB1' 1 NAS AP8901
  P8901 'SB1' 1 FUNDACAO RP901 SVENTO
FIM
DIMENSOES
  P901 R 14.000/26.000 ANG 270.000 BASE 7.000000,13.000000 HFUN 40.000
  P8901 R 24.000/36.000 ANG 270.000 BASE 12.000000,18.000000 EMCONTSOL FUNDACAO 0 0 14.0 26.0 1 80.00 80.00 24.00 36.00 0.00 0.00 40.00 30.00 30.00 270.000 0.960 0.224
FIM
"""
    topo = """GEOMETRIA
 1 100.0, 200.0
  P901 'PB1' 1 MOR
FIM
DIMENSOES
  P901 R 14.000/26.000 ANG 270.000 BASE 7.000000,13.000000
FIM
"""
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(base, 9.80665)),
               PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(topo, 9.80665))]
    e = edificio_de_ldf("T", plantas, 25.0)[0]
    p = next(p for p in e.pilares if p.nome == "P901")
    assert p.titulo_tqs == "PB1"
    d = ida.pacote(e)
    assert next(x for x in d["pilares"] if x["nome"] == "P901")["titulo"] == "PB1"
    op = next(o for o in mt.plano(d)[0] if o[0] == "pilar" and o[2] == "P901")
    assert op[3:5] == (901, "PB1")
    s = e.pavimentos[0].sapatas[0]
    assert s.dados_tqs == {"ficticio": [0, 14.0, 26.0], "numero": 8901}
    assert _fund(e, "SB1")["ficticio_tqs"] == [0, 14.0, 26.0]


def test_bloco_de_uma_estaca_a_270_nao_gira_o_detalhe_e_volta_a_270():
    """PB.8d (D-1255): com o PB.8c o bloco de 1 estaca a ANG 270 entrava no Estructo a 270° e a planta do detalhe girava
    90° (o P2 R 19/30 a 270°, que na fôrma tem 30 cm em x, aparecia com 19 cm em x). Agora o bloco fica a 0° e o pilar
    no sistema dele tem a caixa 30 × 19 cm (x × y), como na planta; a ida devolve ANG 270 e a seção do pilar nos eixos
    do bloco a 270° (19 × 30: o x do bloco a 270° é o −y da planta, onde o pilar mede 19)."""
    from estructo.modelo.blocos import para_contrato
    e = _ldf(BLOCO.format(ang="270.000", fict=0, fx="19.0", fy="30.0"))
    pav = e.pavimentos[0]
    b = pav.blocos[0]
    assert math.degrees(b.angulo) == pytest.approx(0.0) and b.dados_tqs["ang"] == pytest.approx(270.0)
    pol = para_contrato(e, pav.id, b).pilares[0].poligono
    assert max(x for x, _ in pol) - min(x for x, _ in pol) == pytest.approx(0.30)
    assert max(y for _, y in pol) - min(y for _, y in pol) == pytest.approx(0.19)
    f = _fund(e)
    assert f["angulo"] == pytest.approx(270.0)
    assert f["pilar"] == [pytest.approx(19.0), pytest.approx(30.0)]
    assert f["centro"] == [pytest.approx(100.0), pytest.approx(200.0)]
