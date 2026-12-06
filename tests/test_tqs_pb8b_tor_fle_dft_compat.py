"""PB.8b (D-1252): «TOR»/«FLE» da viga, «COMPAT» de viga e pilar e «DFT» do pilar, do LDF ao Estructo, na ida ao TQS
(montagem pela API do tqs-3.0.23) e na volta pela fusão de três vias.

Oráculos à mão, nas linhas das 3 obras do aceite T.10 (formato copiado, sem os nomes):
- «V1 S1 30.0/30.0 TOR 1.00 FLE 0.50 COMPAT» → divisor à torção 1,0, à flexão 0,5 e viga de compatibilização;
- «P2 2 MOR COMPAT» e «P2 R 20/20 … DFT 120.000» → pilar de compatibilização, desnível do topo 1,20 m (para baixo);
- o P1, sem DFT, segue o topo pelas vigas (T.10h): sem viga com DFS, 0, e não leva «dft» na ida.
API (leitura do pacote em 06/12): BeamInertia.torsionalMomentMode 1 + torsionalMomentDivider, inertiaMomentDivider,
BeamDetailing.detailable 2, ColumnData.columnModel 2 (COLUMNUSE_COMPAT), ColumnDetailing.topRecess (cm)."""
import copy
import sys
from pathlib import Path
from types import SimpleNamespace

from estructo.tqs import atualizar_original as ao
from estructo.tqs import ida
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte"))
import montar_no_tqs as mt  # noqa: E402

TF = 9.80665
BAIXO = """GEOMETRIA
 1 0.0, 0.0
 2 400.0, 0.0
  V1 EIXO 1P1 2P2
  P1 1 NAS
  P2 2 NAS COMPAT
FIM
DIMENSOES
  V1 S1 30.0/30.0 TOR 1.00 FLE 0.50 COMPAT
  P1 R 20.000/20.000 BASE 10.000000,10.000000
  P2 R 20.000/20.000 BASE 10.000000,10.000000
FIM
"""
CIMA = (BAIXO.replace("P1 1 NAS", "P1 1 MOR").replace("P2 2 NAS COMPAT", "P2 2 MOR COMPAT")
        .replace("  P2 R 20.000/20.000 BASE 10.000000,10.000000\nFIM", "  P2 R 20.000/20.000 BASE 10.000000,10.000000 "
                 "DFT 120.000\nFIM"))


def _edificio():
    e, _ = edificio_de_ldf("T", [PlantaTQS("Baixo", "Outro", 0.0, 3.0, ler_ldf(BAIXO, TF)),
                                 PlantaTQS("Cima", "Outro", 3.0, 3.0, ler_ldf(CIMA, TF))], 30.0)
    return e


def test_ldf_le_tor_fle_compat_e_dft():
    pl = ler_ldf(CIMA, TF)
    v = pl.vigas[0]
    assert (v.torcao, v.flexao) == (1.0, 0.5) and "COMPAT" in v.extras.split() and "FLE" not in v.extras
    e = _edificio()
    v1 = e.pavimentos[0].vigas[0]
    assert (v1.divisor_torcao, v1.divisor_flexao, v1.detalhar) == (1.0, 0.5, "Como viga de compatibilização")
    p1, p2 = sorted(e.pilares, key=lambda p: p.nome)
    assert p2.trabalho == "Compatibilização" and abs(p2.desnivel_topo - 1.20) < 1e-9
    assert p1.trabalho == "Compressão" and p1.desnivel_topo == 0.0


def test_ida_leva_os_campos_e_o_plano_os_grava():
    pac = ida.pacote(_edificio())
    v = pac["plantas"][0]["vigas"][0]
    assert (v["divisor_torcao"], v["divisor_flexao"], v["compat"]) == (1.0, 0.5, True)
    pils = {p["nome"]: p for p in pac["pilares"]}
    assert pils["P2"]["dft"] == 120.0 and pils["P2"]["trabalho"] == "Compatibilização"
    assert "dft" not in pils["P1"]
    ops, _ = mt.plano(pac)
    assert ("pilar_topo", "P2", 120.0) in ops
    assert sum(1 for op in ops if op[0] == "viga_inercia" and op[3:] == (1.0, 0.5, True)) == 2   # nas duas plantas


def test_montador_grava_inercia_compat_e_topo():
    ine = SimpleNamespace(torsionalMomentMode=0, torsionalMomentDivider=0.0, inertiaMomentDivider=0.0)
    viga = SimpleNamespace(GetBeamInertia=lambda: ine, beamDetailing=SimpleNamespace(detailable=0))
    m = mt.Montador.__new__(mt.Montador)
    m.log = lambda *_: None
    m._viga_inercia(viga, ("viga_inercia", "Cima", "V1", 1.0, 0.5, True))
    assert (ine.torsionalMomentMode, ine.torsionalMomentDivider, ine.inertiaMomentDivider) == (1, 1.0, 0.5)
    assert viga.beamDetailing.detailable == 2


def test_volta_traz_o_que_o_tqs_mudou_e_fica_vazia_sem_mudanca():
    e = _edificio()
    base = ida.pacote(e)
    assert ao.planejar(e, base, copy.deepcopy(base), e).vazia
    tqs = copy.deepcopy(base)
    tqs["plantas"][0]["vigas"][0]["divisor_torcao"] = 4.0
    next(p for p in tqs["pilares"] if p["nome"] == "P2")["dft"] = 80.0
    at = ao.planejar(e, base, tqs, e)
    depois = {getattr(x.depois, "nome", ""): x.depois for x in at.diferenca.alterados}
    assert depois["V1"].divisor_torcao == 4.0
    assert abs(depois["P2"].desnivel_topo - 0.80) < 1e-9
