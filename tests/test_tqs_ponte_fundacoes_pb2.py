"""PB.2: fundações na ida ao TQS (pedido do Eng. Rodrigo de 05/12/2026: «ponte completa nos dois sentidos, sem perda
de dados e informações»).

Oráculos à mão (cm, graus), no edifício do `test_tqs_ida.edificio_exemplo`:
- P1 «Canto 1» em (1,0; 2,0), 20 × 40: centro da seção em (1,10; 2,20).
- Sapata S1 sob o P1: origem (1,20; 2,20), ângulo 0, base ±0,75 × ±0,60 → 150 × 120; folga 5 cm → topo 30 × 50 cm.
  Pilar no sistema local: centro em (−0,10; 0) → o topo (ponto de inserção no TQS) fica em (110; 220) cm. A base fica
  em (0; 0) local, então a excentricidade do topo à base é base − topo = (+10; 0) cm (convenção da leitura do LDF,
  T.1d/D-790: base = centro do colar + excentricidade). Altura 50, rodapé 25, DFS 10 cm.
- Bloco B1 sob o P2 (circular ø30, centro (5,0; 0,0)): origem (5,0; 0,0), girado 90°, contorno local ±0,80 × ±0,30 →
  caixa 160 × 60; duas estacas ø30 em x = ±0,45 → espaçamento 90 em x e 0 em y; da estaca à face mais próxima:
  min(80 − 45, 30 − 0) = 30 cm; embutimento 5 cm; comprimento 8 m = 800 cm; altura 60 cm.
- Viga alavanca VA1 da S1 ao P2: do topo da S1 (110; 220) ao centro do P2 (500; 0), 20 × 60, DFS 10 cm.
"""
from __future__ import annotations

import dataclasses
import importlib.util
import math
from pathlib import Path
from types import SimpleNamespace

import pytest

from estructo.fundacoes.blocos.contrato import Estaca
from estructo.modelo.elementos import BlocoEstacas, Sapata, VigaAlavanca
from estructo.tqs import ida
from tests.test_tqs_ida import edificio_exemplo
from tests.test_tqs_ponte_sem_perda_pb1 import _Registro

RAIZ = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("montar_no_tqs", RAIZ / "tools" / "tqs_ponte" / "montar_no_tqs.py")
mt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mt)


def _edificio():
    e = edificio_exemplo()
    fund = e.pavimentos[0]
    p1, p2 = e.pilares
    s1 = Sapata("S1", tipo="Divisa", origem=(1.20, 2.20), contorno=[(-0.75, -0.60), (0.75, -0.60), (0.75, 0.60),
                                                                     (-0.75, 0.60)],
                altura=0.50, altura_borda=0.25, desnivel_topo=0.10, folga=0.05, pilares=[p1.id])
    b1 = BlocoEstacas("B1", origem=(5.0, 0.0), angulo=math.pi / 2,
                      contorno=[(-0.80, -0.30), (0.80, -0.30), (0.80, 0.30), (-0.80, 0.30)], altura=0.60,
                      embutimento=0.05, estacas=[Estaca("E1", -0.45, 0.0, 0.30, comprimento=8.0),
                                                 Estaca("E2", 0.45, 0.0, 0.30, comprimento=8.0)],
                      pilares=[p2.id], arranjo="2")
    fund.sapatas.append(s1)
    fund.blocos.append(b1)
    fund.vigas_alavanca.append(VigaAlavanca("VA1", sapata_divisa=s1.id, equilibrio=p2.id, b=0.20, h=0.60,
                                            desnivel_topo=0.10))
    return e


def _fundacoes():
    return ida.pacote(_edificio())["plantas"][0]["fundacoes"]


def test_sapata_vai_com_base_topo_excentricidade_e_alturas():
    s = _fundacoes()[0]
    assert s["tipo"] == "sapata" and s["pilares"] == ["P1"]
    assert s["centro"] == [pytest.approx(110.0), pytest.approx(220.0)]
    assert s["pilar"] == [pytest.approx(20.0), pytest.approx(40.0)]
    assert s["base"] == [150.0, 120.0]
    assert s["topo"] == [pytest.approx(30.0), pytest.approx(50.0)]
    # D-790 (T.10j): excentricidade do TQS = colar em relação ao centro da sapata; a base está 10 cm a +x do colar
    assert s["excentricidade"] == [pytest.approx(-10.0), pytest.approx(0.0)]
    assert (s["altura"], s["rodape"], s["dfs"], s["folga"]) == (50.0, 25.0, 10.0, 5.0)


def test_bloco_vai_com_caixa_estacas_e_distancia_a_face():
    b = _fundacoes()[1]
    assert b["tipo"] == "bloco" and b["pilares"] == ["P2"]
    assert b["centro"] == [pytest.approx(500.0), pytest.approx(0.0)]
    assert b["angulo"] == pytest.approx(90.0)
    assert b["dim"] == [pytest.approx(160.0), pytest.approx(60.0)]
    assert (b["estacas"], b["diametro"], b["embutimento"], b["comprimento"]) == (2, 30.0, 5.0, 800.0)
    assert b["espacamento"] == [pytest.approx(90.0), 0.0]
    # bloco girado 90° sob pilar circular: o TQS não gira seção circular → quadrado 30 × 30 a 90°, com aviso
    assert b["secao"] == ["R", 30.0, 30.0, pytest.approx(90.0)]
    assert b["face"] == pytest.approx(30.0)
    assert b["altura"] == 60.0


def test_viga_alavanca_vai_como_viga_da_fundacao():
    vigas = ida.pacote(_edificio())["plantas"][0]["vigas"]
    va = next(v for v in vigas if v["nome"] == "VA1")
    assert va["pontos"] == [[pytest.approx(110.0), pytest.approx(220.0)], [pytest.approx(500.0), pytest.approx(0.0)]]
    assert (va["b"], va["h"], va["dfs"], va["alavanca"]) == (20.0, 60.0, 10.0, True)


def test_fundacoes_saem_do_aviso_de_fora_da_fatia():
    avisos = ida.pacote(_edificio())["avisos"]
    assert not [a for a in avisos if "fora desta fatia" in a and ("sapatas" in a or "blocos" in a
                                                                    or "alavanca" in a)]


def test_sapata_corrida_e_base_nao_retangular_ficam_no_aviso():
    e = _edificio()
    fund = e.pavimentos[0]
    fund.sapatas.append(Sapata("S2", tipo="Corrida", contorno=[(-1, -0.3), (1, -0.3), (1, 0.3), (-1, 0.3)]))
    fund.sapatas.append(Sapata("S3", contorno=[(0, 0), (1, 0), (0, 1)], pilares=[e.pilares[0].id]))
    d = ida.pacote(e)
    assert [f["nome"] for f in d["plantas"][0]["fundacoes"]] == ["S1", "B1"]
    assert any("sapata S2" in a and "fora da ida" in a for a in d["avisos"])
    assert any("sapata S3" in a and "não retangular" in a for a in d["avisos"])


def test_plano_leva_os_dados_do_foundationdata_depois_dos_pilares():
    ops, _ = mt.plano(ida.pacote(_edificio()))
    tipos = [op[0] for op in ops]
    assert max(i for i, t in enumerate(tipos) if t == "pilar") < tipos.index("fundacao")
    s, b = [op for op in ops if op[0] == "fundacao"]
    assert s[1:4] == ("Fundação", "S1", "sapata") and s[6:9] == (0, 10.0, 5.0)
    assert s[5] == ("R", 20.0, 40.0, 0.0)                 # a seção do P1, não a caixa
    assert dict(s[9]) == {"footingXDim": 150.0, "footingYDim": 120.0, "footingTopXDim": pytest.approx(30.0),
                           "footingTopYDim": pytest.approx(50.0), "footingTopXExc": pytest.approx(-10.0),
                           "footingTopYExc": pytest.approx(0.0), "footingHeight": 50.0, "footingXBaseBoard": 25.0,
                           "footingYBaseBoard": 25.0,
                           # PB.8c: o pilar fictício vai com o B × H do P1 nos eixos dele (como o LDF do original)
                           "ficticiousColumnXDim": 20.0, "ficticiousColumnYDim": 40.0}
    assert b[5] == ("R", 30.0, 30.0, pytest.approx(90.0))  # P2 circular sob bloco girado: quadrado no ângulo do bloco
    dados = dict(b[9])
    assert (dados["pileCapPiles"], dados["pileCapDiameter"], dados["pileCapPileHeight"]) == (2, 30.0, 800.0)
    assert dados["pileCapPileXDist"] == pytest.approx(90.0) and dados["pileCapPileFaceDist"] == pytest.approx(30.0)
    assert b[8] is None                                   # bloco não tem colarinho
    va = next(op for op in ops if op[0] == "viga" and op[2] == "VA1")
    # PB.2b: número 0 parou o FXEXTME na rodada PB.2; vai o próximo número livre da planta, VA1 como título
    assert va[3:5] == (1, "VA1")


def test_montador_preenche_o_foundationdata_e_cria_a_fundacao():
    log: list = []
    mod = _Registro(log, "mod")
    f = _Registro(log, "f")
    M = SimpleNamespace(COLUMNTYPE_R=0, COLUMNTYPE_C=1, COLUMNTYPE_P=2, COLUMNSTART_NASCEDIRT=0,
                        FOUNDATION_ITIPOFUNDAC_SAPATA=0, FOUNDATION_ITIPOFUNDAC_BLOCO=1)
    m = mt.Montador(None, M, log=lambda s: None)
    ops, _ = mt.plano(ida.pacote(_edificio()))
    s = next(op for op in ops if op[0] == "fundacao")
    m._fundacao(mod, f, s)
    g = "mod.current.globalColumnData"
    assert (f"{g}.foundationData.type", "=", 0) in log
    assert (f"{g}.foundationData.beamSupport", "=", 1) in log
    assert (f"{g}.foundationData.footingTopXExc", "=", pytest.approx(-10.0)) in log
    assert (f"{g}.foundationsTopFaceRecess", "=", 10.0) in log
    assert (f"{g}.spreadFootingSideWalls", "=", 5.0) in log
    assert (f"{g}.foundationColumnData.columnGeometry.sectionB1", "=", pytest.approx(20.0)) in log
    assert ("f.create.CreateFoundation", (pytest.approx(110.0), pytest.approx(220.0))) in log


def test_pilar_sobre_sapata_ou_bloco_nasce_na_fundacao():
    """TSTMODEL1/TSTMODEL2 do TQS: o pilar sobre fundação nasce em «pilar ou fundação» (COLUMNSTART_NASCEPIFU)."""
    d = ida.pacote(_edificio())
    assert {p["nome"]: p["nasce_em"] for p in d["pilares"]} == {
        "P1": "Pilar, sapata, bloco, tubulão ou cortina", "P2": "Pilar, sapata, bloco, tubulão ou cortina"}
    ops, _ = mt.plano(d)
    assert {op[2]: op[16] for op in ops if op[0] == "pilar"}["P1"] == "Pilar, sapata, bloco, tubulão ou cortina"
    assert mt.NASCE_TQS["Pilar, sapata, bloco, tubulão ou cortina"] == "COLUMNSTART_NASCEPIFU"
    # sem fundação o pilar continua como estava
    assert {p["nome"]: p["nasce_em"] for p in ida.pacote(edificio_exemplo())["pilares"]}["P1"] == "Vinculado no solo"


def test_bloco_de_tres_estacas_em_triangulo():
    """Triângulo equilátero de lado 90 cm (s = 3d, ø30): estacas em (−45; −26), (45; −26) e (0; 52) cm. Não é malha
    retangular → formato 1 do TQS (PB.2b: com o formato 0 e espaçamento 90 × 0 a rodada PB.2 pôs as 3 em linha) com
    90 cm entre eixos nas duas direções e aviso de conferir as posições (D-1117)."""
    e = _edificio()
    b1 = e.pavimentos[0].blocos[0]
    h = 0.9 * math.sqrt(3) / 2
    b1.estacas = [Estaca("E1", -0.45, -h / 3, 0.30, comprimento=8.0), Estaca("E2", 0.45, -h / 3, 0.30, comprimento=8.0),
                  Estaca("E3", 0.0, 2 * h / 3, 0.30, comprimento=8.0)]
    b1.contorno = [(-0.80, -0.60), (0.80, -0.60), (0.80, 0.80), (-0.80, 0.80)]
    d = ida.pacote(e)
    b = d["plantas"][0]["fundacoes"][1]
    assert b["espacamento"] == [pytest.approx(90.0), pytest.approx(90.0)] and b["estacas"] == 3
    assert b["formato"] == 1
    dados = dict(next(op for op in mt.plano(d)[0] if op[0] == "fundacao" and op[2] == "B1")[9])
    assert (dados["pileCapFormat"], dados["pileCapPiles"]) == (1, 3)
    assert dados["pileCapPileXDist"] == dados["pileCapPileYDist"] == pytest.approx(90.0)
    assert any("bloco B1: estacas fora de malha retangular" in a and "formato 1" in a for a in d["avisos"])
    # o centro das estacas é o do pilar (0; 0): sem aviso de excentricidade, inserido no pilar
    assert not [a for a in d["avisos"] if "bloco B1: centro dos pilares" in a]
    assert b["centro"] == [pytest.approx(500.0), pytest.approx(0.0)]
    # estacas deslocadas 10 cm em relação ao pilar → aviso
    b1.estacas = [dataclasses.replace(est, y=est.y + 0.10) for est in b1.estacas]
    d = ida.pacote(e)
    assert any("bloco B1: centro das estacas a 10 cm do centro dos pilares; vai inserido no centro das estacas" in a
               for a in d["avisos"])
    # PB.8c (D-1254, B18 da OBRA-1): inserido no centro das estacas, (0; 0,10) local a 90° → (490; 0) cm, com fictício
    b = d["plantas"][0]["fundacoes"][1]
    assert b["centro"] == [pytest.approx(490.0), pytest.approx(0.0, abs=1e-9)] and b.get("ficticio") is True


def test_bloco_de_uma_estaca_e_dados_que_ficam_so_no_estructo():
    e = _edificio()
    b1 = e.pavimentos[0].blocos[0]
    b1.estacas = [Estaca("E1", 0.0, 0.0, 0.40)]
    b1.contorno = [(-0.35, -0.35), (0.35, -0.35), (0.35, 0.35), (-0.35, 0.35)]
    b1.fck = 40.0
    e.pavimentos[0].sapatas[0].tensao_admissivel = 300.0
    d = ida.pacote(e)
    b = d["plantas"][0]["fundacoes"][1]
    assert (b["estacas"], b["espacamento"], b["face"], b["comprimento"]) == (1, [0.0, 0.0], 35.0, 0.0)
    assert any("bloco B1: comprimento das estacas não informado" in a for a in d["avisos"])
    assert any("bloco B1: fck C40 fica só no Estructo" in a for a in d["avisos"])
    assert any("sapata S1: tensão admissível fica só no Estructo" in a for a in d["avisos"])
    ops, _ = mt.plano(d)
    assert dict(next(op for op in ops if op[0] == "fundacao" and op[2] == "B1")[9])["pileCapPileHeight"] == 0.0


def test_sapata_girada_e_associada():
    """S1 girada de 90° sob o P1 (20 × 40, ângulo 0): no sistema local o pilar fica 40 × 20, topo 50 × 30. O
    `FoundationData` não tem ângulo; a fundação gira com a seção do «pilar» dela, então a seção vai 40 × 20 a 90° (o
    mesmo retângulo do P1 em planta) e a base e o topo ficam no sistema da sapata. Associada S9 com P1 e P2: pilar
    fictício na envoltória. Bloco a 0° sob pilar circular: seção circular."""
    e = _edificio()
    s1 = e.pavimentos[0].sapatas[0]
    s1.angulo, s1.origem = math.pi / 2, (1.10, 2.20)
    d = ida.pacote(e)
    s = d["plantas"][0]["fundacoes"][0]
    assert s["topo"] == [pytest.approx(50.0), pytest.approx(30.0)]
    assert s["secao"] == ["R", pytest.approx(40.0), pytest.approx(20.0), pytest.approx(90.0)]
    assert not [a for a in d["avisos"] if "sapata S1: pilar" in a]          # retangular alinhado a 90°: sem aviso
    e.pavimentos[0].blocos[0].angulo = 0.0
    e.pavimentos[0].blocos[0].contorno = [(-0.30, -0.80), (0.30, -0.80), (0.30, 0.80), (-0.30, 0.80)]
    assert ida.pacote(e)["plantas"][0]["fundacoes"][1]["secao"] == ["C", 30.0, 30.0, 0.0]
    e.pilares[0].angulo = math.radians(30.0)
    assert any("sapata S1: pilar P1 não alinhado" in a for a in ida.pacote(e)["avisos"])
    e.pilares[0].angulo = 0.0
    assert s["centro"] == [pytest.approx(110.0), pytest.approx(220.0)]
    e.pavimentos[0].sapatas.append(Sapata("S9", tipo="Associada", origem=(3.0, 1.0),
                                          contorno=[(-3, -2), (3, -2), (3, 2), (-3, 2)], pilares=[p.id for p in e.pilares]))
    d = ida.pacote(e)
    s9 = d["plantas"][0]["fundacoes"][1]
    assert s9["nome"] == "S9" and s9["secao"][0] == "R" and s9["pilares"] == ["P1", "P2"]
    assert any("sapata S9: associada vai com um pilar fictício" in a for a in d["avisos"])
    ops, _ = mt.plano(d)
    assert next(op for op in ops if op[0] == "fundacao" and op[2] == "S9")[6] == 1


def test_contorno_do_bloco_fora_do_centro_do_pilar_e_avisado():
    e = _edificio()
    b1 = e.pavimentos[0].blocos[0]
    b1.contorno = [(x, y + 0.10) for x, y in b1.contorno]
    b1.estacas = [dataclasses.replace(s, y=s.y + 0.10) for s in b1.estacas]
    d = ida.pacote(e)
    assert any("bloco B1: centro das estacas a 10 cm do centro dos pilares; vai inserido no centro das estacas" in a
               for a in d["avisos"])
    # PB.8c (D-1254, OBRA-1 B4/B12/B19/B30): bloco de malha excêntrico vai inserido no centro do bloco, com fictício.
    # Cálculo à mão: origem (5,0; 0,0) a 90°, centro local (0; 0,10) → planta (5,0 − 0,10; 0) = (490; 0) cm
    b = next(f for f in d["plantas"][0]["fundacoes"] if f["nome"] == "B1")
    assert b["centro"] == [pytest.approx(490.0), pytest.approx(0.0, abs=1e-9)]
    assert b.get("ficticio") is True and b["ficticio_tqs"][0] == 1
    assert mt.fundacao("P0", b)[6] == 1


def test_pilar_sobre_fundacao_marcado_em_viga_e_avisado():
    e = _edificio()
    e.pilares[0].nasce_em = "Viga"
    d = ida.pacote(e)
    assert any("P1: nasce em «Viga»" in a for a in d["avisos"])
    assert d["pilares"][0]["nasce_em"] == "Pilar, sapata, bloco, tubulão ou cortina"


def test_raiz_dos_edificios_absoluta():
    m = mt.Montador(SimpleNamespace(BuildingRoot=lambda: ""), None, log=lambda s: None)
    assert m.raiz() == mt.Montador.RAIZ_PADRAO
    m = mt.Montador(SimpleNamespace(BuildingRoot=lambda: "relativa"), None, log=lambda s: None)
    assert m.raiz().is_absolute() and m.raiz().name == "relativa"


def _p2_em_l(e):
    p2 = e.pilares[1]
    p2.forma = "Poligonal"
    p2.lances[0].poligono = [(-0.3, -0.3), (0.3, -0.3), (0.3, -0.1), (-0.1, -0.1), (-0.1, 0.3), (-0.3, 0.3)]
    return e


def test_bloco_girado_sob_pilar_poligonal_fica_no_estructo():
    """PB.8 (rodada EST-PB8-OBRA-1 R7, D-1178): bloco B18 girado 30° sob o L do P18 derrubou o FXEXTME; sai da ida."""
    e = _p2_em_l(_edificio())
    e.pavimentos[0].blocos[0].angulo = math.radians(30)
    d = ida.pacote(e)
    assert [f["nome"] for f in d["plantas"][0]["fundacoes"]] == ["S1"]
    assert any("bloco B1: pilar poligonal P2" in a and "fica no Estructo" in a for a in d["avisos"])


def test_bloco_a_90_graus_sob_pilar_poligonal_continua_indo():
    d = ida.pacote(_p2_em_l(_edificio()))
    assert [f["nome"] for f in d["plantas"][0]["fundacoes"]] == ["S1", "B1"]


def test_montador_regrava_a_secao_do_pilar_da_fundacao_sem_ficticio():
    """Os dados atuais do TQS passam de uma fundação à outra: sem regravar, a caixa fictícia de um bloco ia às
    seguintes. PB.8b (OBRA-1P): o original grava a seção do pilar também sem fictício («1 0 14.0 50.0»)."""
    log: list = []
    M = SimpleNamespace(COLUMNTYPE_R=0, COLUMNTYPE_C=1, COLUMNTYPE_P=2, COLUMNSTART_NASCEDIRT=0,
                        FOUNDATION_ITIPOFUNDAC_SAPATA=0, FOUNDATION_ITIPOFUNDAC_BLOCO=1)
    m = mt.Montador(None, M, log=lambda s: None)
    ops, _ = mt.plano(ida.pacote(_edificio()))
    s = next(op for op in ops if op[0] == "fundacao")
    m._fundacao(_Registro(log, "mod"), _Registro(log, "f"), s)
    g = "mod.current.globalColumnData.foundationData"
    _, _, _, _, _, (_, pb, ph, _), fict, *_ = s
    assert fict == 0 and (f"{g}.ficticiousColumn", "=", 0) in log
    assert (f"{g}.ficticiousColumnXDim", "=", pb) in log and (f"{g}.ficticiousColumnYDim", "=", ph) in log


def _bloco_3_estacas(e, graus):
    """3 estacas ø30 a 0,50 m do centro, nos ângulos locais 90°, 210° e 330°; contorno hexagonal regular de raio 0,80
    nos ângulos 30° + 60°·k. Os dois conjuntos se repetem a cada 120°."""
    b = e.pavimentos[0].blocos[0]
    b.angulo = math.radians(graus)
    b.estacas = [Estaca(f"E{k + 1}", 0.5 * math.cos(math.radians(a)), 0.5 * math.sin(math.radians(a)), 0.30,
                        comprimento=8.0) for k, a in enumerate((90, 210, 330))]
    b.contorno = [(0.8 * math.cos(math.radians(30 + 60 * k)), 0.8 * math.sin(math.radians(30 + 60 * k)))
                  for k in range(6)]
    b.arranjo = "3"
    return e


def test_bloco_de_3_estacas_a_30_graus_sob_pilar_poligonal_vai_a_270():
    """PB.8b (OBRA-1 B18, D-1251). Cálculo à mão: a 30°, as estacas ficam na planta nos ângulos 120°, 240° e 0° em torno
    do centro (5,0; 0,0). A 270°, os ângulos locais seriam 120 − 270 = −150 ≡ 210°, 240 − 270 = −30 ≡ 330° e
    0 − 270 = −270 ≡ 90°: o mesmo arranjo. 90° e 180° não repetem (90: 30, 150, 270; 180: 300, 60, 180) e 0° também
    não (120, 240, 0). O ângulo escolhido é 270°, o centro na planta não muda (c = origem) e o pilar em L 60 × 60 vai
    pela caixa no sistema do bloco, 60 × 60."""
    e = _bloco_3_estacas(_p2_em_l(_edificio()), 30)
    d = ida.pacote(e)
    b = next(f for f in d["plantas"][0]["fundacoes"] if f["nome"] == "B1")
    assert b["angulo"] == pytest.approx(270.0)
    assert b["centro"] == pytest.approx([500.0, 0.0], abs=1e-6)
    assert b["pilar"] == pytest.approx([60.0, 60.0])
    assert any("bloco B1: girado 30° sob o pilar poligonal P2; vai como o mesmo bloco a 270°" in a for a in d["avisos"])
    assert not any("bloco B1" in a and "fica no Estructo" in a for a in d["avisos"])


def test_angulo_simetrico_guarda_a_posicao_das_estacas_com_centro_fora_da_origem():
    """Origem do bloco fora do centro das estacas: as estacas na planta são as mesmas antes e depois."""
    e = _bloco_3_estacas(_edificio(), 30)
    b = e.pavimentos[0].blocos[0]
    b.estacas = [dataclasses.replace(s, x=s.x + 0.2, y=s.y - 0.1) for s in b.estacas]
    b.contorno = [(x + 0.2, y - 0.1) for x, y in b.contorno]
    alt = ida._angulo_simetrico(b)

    def planta(bl):
        ca, sa = math.cos(bl.angulo), math.sin(bl.angulo)
        return sorted((round(bl.origem[0] + ca * s.x - sa * s.y, 6), round(bl.origem[1] + sa * s.x + ca * s.y, 6))
                      for s in bl.estacas)
    assert alt is not None and math.degrees(alt.angulo) == pytest.approx(270.0)
    assert planta(alt) == planta(b)


def test_bloco_sob_pilar_pela_caixa_vai_com_pilar_ficticio():
    """PB.8b (rodada EST-PB8B-OBRA-1N): o original guarda o B18 como «FUNDACAO 1 1 40.0 30.0» (fictício com a caixa do
    L no sistema do bloco); sem o fictício o FXEXTME parou na fundação. O L 60 × 60 do teste vai com fictício 60 × 60;
    o bloco sob pilar retangular alinhado não leva fictício."""
    d = ida.pacote(_bloco_3_estacas(_p2_em_l(_edificio()), 30))
    b = next(f for f in d["plantas"][0]["fundacoes"] if f["nome"] == "B1")
    assert b.get("ficticio") is True
    op = mt.fundacao("P0", b)
    assert op[6] == 1 and op[5][1:3] == (60.0, 60.0)
    d2 = ida.pacote(_edificio())
    b2 = next(f for f in d2["plantas"][0]["fundacoes"] if f["nome"] == "B1")
    assert "ficticio" not in b2 and mt.fundacao("P0", b2)[6] == 0


def test_distancia_da_estaca_a_face_pelo_contorno_e_nao_pela_caixa():
    """PB.8b (B18 triangular: caixa dava 38,92 cm, o original DisF 35). Cálculo à mão: contorno triangular
    (−1; −1), (1; −1), (−1; 1) e estaca em (−0,2; −0,2): base e lado esquerdo a 0,8; hipotenusa x + y = 0 a
    |−0,2 − 0,2| / √2 = 0,28284. A caixa daria 0,8."""
    est = [Estaca("E1", -0.2, -0.2, 0.3)]
    assert ida._face(est, [(-1.0, -1.0), (1.0, -1.0), (-1.0, 1.0)]) == pytest.approx(0.4 / math.sqrt(2))
    assert ida._face(est, [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]) == pytest.approx(0.8)


def test_bloco_fora_da_malha_vai_com_distancias_fornecidas():
    """PB.8b (rodada EST-PB8B-OBRA-1O): o triângulo (formato 1) vai no modo 1 do TQS (distâncias fornecidas), com a
    DisF pelo contorno. Cálculo à mão do hexágono regular de raio 0,80 (apótema 0,8·cos 30° = 0,69282) com as estacas a
    0,50 do centro nos ângulos 90°, 210° e 330°: a face mais próxima tem a normal a 30° da estaca, então
    0,69282 − 0,50·cos 30° = 0,25981 m. A malha retangular continua no modo 0 (caixa fornecida)."""
    d = ida.pacote(_bloco_3_estacas(_edificio(), 0))
    b = next(f for f in d["plantas"][0]["fundacoes"] if f["nome"] == "B1")
    assert b["formato"] == 1 and b["face"] == pytest.approx(25.981, abs=1e-3)
    assert dict(mt.fundacao("P0", b)[9])["pileCapDistMode"] == 1
    d2 = ida.pacote(_edificio())
    b2 = next(f for f in d2["plantas"][0]["fundacoes"] if f["nome"] == "B1")
    assert b2["formato"] == 0 and dict(mt.fundacao("P0", b2)[9])["pileCapDistMode"] == 0


def test_sapata_de_altura_constante_vai_com_o_topo_igual_a_base():
    """D-2943: medido no LDF da OBRA-10 (220 × 220 na base e no topo, altura e rodapé 40)."""
    e = _edificio()
    s = e.pavimentos[0].sapatas[0]
    s.altura_borda = s.altura
    f = ida.pacote(e)["plantas"][0]["fundacoes"][0]
    assert f["rodape"] == f["altura"] and f["topo"] == f["base"] == [150.0, 120.0]
