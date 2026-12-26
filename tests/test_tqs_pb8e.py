"""PB.8e (ponte TQS sem perda, D-1256): ângulo das fôrmas (VNERV) lido do TQS. Levantamento de 10/12/2026: na OBRA-2
283 VNERV a 270° em lajes treliçadas de ANG 90 voltavam a 90° (a ida não mandava o ângulo e o TQS grava a fôrma no
ANG da laje). Laje inventada; oráculos à mão."""
import json
from types import SimpleNamespace

from estructo.tqs import ida
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import chave_vazio, ler_ldf
from tests.test_tqs_montar import _Gravador, mt
from tests.test_tqs_trelicada_t10l import BASE, FATOR, TOPO


def _edificio(topo):
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(BASE, FATOR, tolerante=True)),
               PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(topo, FATOR, tolerante=True))]
    e, _ = edificio_de_ldf("T", plantas, 25.0)
    return e


def test_chave_do_vazio_em_cm_com_uma_casa():
    assert chave_vazio((35.92404426, 24.64774904)) == "3592.4;2464.8"


def test_vnerv_girado_volta_com_o_angulo_lido():
    """L1 de ANG 0 com três VNERV; o do meio, em (−4700; −100) cm, a 180° (o bloco de 100 × 40 gira em torno do centro
    e ocupa o mesmo lugar). Oráculo: só ele guarda o ângulo («-4700.0;-100.0»: 180), vai com «ang» 180 e a montagem
    grava `rotationAngle` 180 nele; os outros dois não levam ângulo (ficam no da laje, como o TQS faz sozinho)."""
    topo = TOPO.replace("VNERV-4700.000000, -100.000000 ANG   0.00000", "VNERV-4700.000000, -100.000000 ANG 180.00000")
    e = _edificio(topo)
    n = e.pavimentos[1].lajes[0].nervura
    assert n.dados_tqs["ang_vazios"] == {"-4700.0;-100.0": 180.0}
    pac = json.loads(json.dumps(ida.pacote(e)))
    vazios = pac["plantas"][1]["lajes"][0]["nervura"]["vazios"]
    assert [v.get("ang") for v in vazios] == [None, 180.0, None]
    ops, _ = mt.plano(pac)
    log: list = []
    M = SimpleNamespace(Model=lambda: _Gravador(log, "mod"), Polygon=lambda mod: _Gravador(log, "pol"),
                        SLABTYPE_MACICA=0, SLABTYPE_NERVUR=1, SLABTYPE_TRELIC=2, TPLOAD_CARLAJ=1)
    mt.Montador(None, M, log=lambda s: None).modelo([op for op in ops if op[0] == "laje"])
    giros = [c for c in log if c[0].endswith("CreateSlabMould.rotationAngle")]
    assert giros == [(giros[0][0], "=", 180.0)]


def test_vnerv_no_angulo_da_laje_nao_guarda_angulo():
    """A laje do T.10l (ANG 0, VNERV a 0°): nada a guardar; ângulos que diferem por 360° também são iguais."""
    e = _edificio(TOPO.replace("VNERV-4800.000000, -100.000000 ANG   0.00000", "VNERV-4800.000000, -100.000000 ANG 360.00000"))
    assert "ang_vazios" not in e.pavimentos[1].lajes[0].nervura.dados_tqs
