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
    assert s["excentricidade"] == [pytest.approx(10.0), pytest.approx(0.0)]
    assert (s["altura"], s["rodape"], s["dfs"], s["folga"]) == (50.0, 25.0, 10.0, 5.0)


def test_bloco_vai_com_caixa_estacas_e_distancia_a_face():
    b = _fundacoes()[1]
    assert b["tipo"] == "bloco" and b["pilares"] == ["P2"]
    assert b["centro"] == [pytest.approx(500.0), pytest.approx(0.0)]
    assert b["angulo"] == pytest.approx(90.0)
    assert b["dim"] == [pytest.approx(160.0), pytest.approx(60.0)]
    assert (b["estacas"], b["diametro"], b["embutimento"], b["comprimento"]) == (2, 30.0, 5.0, 800.0)
    assert b["espacamento"] == [pytest.approx(90.0), 0.0]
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
    assert s[1:4] == ("Fundação", "S1", "sapata") and s[7:10] == (0, 10.0, 5.0)
    assert dict(s[10]) == {"footingXDim": 150.0, "footingYDim": 120.0, "footingTopXDim": pytest.approx(30.0),
                           "footingTopYDim": pytest.approx(50.0), "footingTopXExc": pytest.approx(10.0),
                           "footingTopYExc": pytest.approx(0.0), "footingHeight": 50.0, "footingXBaseBoard": 25.0,
                           "footingYBaseBoard": 25.0}
    dados = dict(b[10])
    assert (dados["pileCapPiles"], dados["pileCapDiameter"], dados["pileCapPileHeight"]) == (2, 30.0, 800.0)
    assert dados["pileCapPileXDist"] == pytest.approx(90.0) and dados["pileCapPileFaceDist"] == pytest.approx(30.0)
    assert b[9] is None                                   # bloco não tem colarinho
    va = next(op for op in ops if op[0] == "viga" and op[2] == "VA1")
    assert va[3:5] == (0, "VA1")                          # o TQS numera; VA1 vai como título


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
    assert (f"{g}.foundationData.footingTopXExc", "=", pytest.approx(10.0)) in log
    assert (f"{g}.foundationsTopFaceRecess", "=", 10.0) in log
    assert (f"{g}.spreadFootingSideWalls", "=", 5.0) in log
    assert (f"{g}.foundationColumnData.columnGeometry.sectionB1", "=", pytest.approx(20.0)) in log
    assert ("f.create.CreateFoundation", (pytest.approx(110.0), pytest.approx(220.0))) in log
