"""D-1622: inércia própria do trecho de viga («INE a b c d e [INF f] [CPT]» do LDF) na importação e na ida ao TQS.

Achado da OBRA-9 (LDF da original × reconstrução pela ponte, 10/12/2026): as vigas fundas da Cobertura (V304, V305,
V306, V309, V311, V314, V315) têm o divisor à torção 6 só nos trechos com DFS −70 («INE 0.0 6.00 0.00 1 1») e a V221 da
Superior a mesa até 20 cm num trecho; a ponte não lia nem gravava isso. Rodada EST-OBRA9-R3B: com a inércia por trecho a
mediana do erro de |M| dos pilares cai de 9 % para 6 %.

Oráculo: o formato medido na rodada EST-D1621-INE (TQS V26.8.42), gravando pela API valores conhecidos em 3 trechos:
- mesa sim, máxima 33, fixa 44, torção dos critérios → «INE 33.0 0.00 0.00 1 2 INF 44.0»;
- mesa não, torção própria 7, flexão 0,3 → «INE 0.0 7.00 0.30 2 1»;
- mesa sim, máxima 55, torção própria 8, adaptação plástica → «INE 55.0 8.00 0.00 1 1 … CPT».
O trecho com a inércia geral não escreve «INE»."""
import sys
from pathlib import Path
from types import SimpleNamespace

from estructo.tqs import ida
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import inercia_trecho, ler_ldf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte"))
import montar_no_tqs as mt  # noqa: E402

TF = 9.80665
LDF = """GEOMETRIA
 1 0.0, 0.0
 2 400.0, 0.0
 3 800.0, 0.0
 4 1200.0, 0.0
  V1 EIXO 1P1 2P2 3P3 4P4
  P1 1 NAS
  P2 2 NAS
  P3 3 NAS
  P4 4 NAS
FIM
DIMENSOES
  V1 S1 14.0/30.0 S2 14.0/100.0 DFS -70.00 INE 0.0 6.00 0.00 1 1 S3 14.0/100.0 DFS -70.00 INE 20.0 6.00 0.00 1 2 -
     TOR 5.00 VOL 1.0 2.0
  P1 R 20.000/20.000 BASE 10.000000,10.000000
  P2 R 20.000/20.000 BASE 10.000000,10.000000
  P3 R 20.000/20.000 BASE 10.000000,10.000000
  P4 R 20.000/20.000 BASE 10.000000,10.000000
FIM
"""


def test_formato_medido_do_ine():
    assert inercia_trecho("S2 14.0/50.0 INE 33.0 0.00 0.00 1 2 INF 44.0") == {
        "mesa": True, "mesa_max": 33.0, "mesa_fixa": 44.0, "torcao_propria": False, "divisor_torcao": 0.0,
        "divisor_flexao": 0.0, "cpt": False}
    assert inercia_trecho("S3 14.0/50.0 INE 0.0 7.00 0.30 2 1") == {
        "mesa": False, "mesa_max": 0.0, "mesa_fixa": 0.0, "torcao_propria": True, "divisor_torcao": 7.0,
        "divisor_flexao": 0.3, "cpt": False}
    assert inercia_trecho("S4 14.0/50.0 INE 55.0 8.00 0.00 1 1 CPT VOL 1 2")["cpt"] is True
    assert inercia_trecho("S1 14.0/30.0") is None


def test_ldf_le_o_ine_por_trecho_e_mantem_o_tor_da_viga():
    v = ler_ldf(LDF, TF).vigas[0]
    assert [x and x["divisor_torcao"] for x in v.inercia_secoes] == [None, 6.0, 6.0]
    assert v.inercia_secoes[2]["mesa_max"] == 20.0 and v.inercia_secoes[2]["torcao_propria"] is False
    assert v.torcao == 5.0 and "INE" not in v.extras


def _edificio():
    e, _ = edificio_de_ldf("T", [PlantaTQS("Baixo", "Outro", 0.0, 3.0, ler_ldf(LDF, TF))], 30.0)
    return e


def test_importacao_ida_e_plano_levam_a_inercia_do_trecho():
    v = _edificio().pavimentos[0].vigas[0]
    por = {t["trecho"]: t for t in v.secoes_trecho}
    assert "inercia" not in por.get(0, {})
    assert por[1]["inercia"]["divisor_torcao"] == 6.0 and por[1]["inercia"]["torcao_propria"] is True
    assert por[2]["inercia"]["mesa_max"] == 20.0
    pac = ida.pacote(_edificio())
    tr = {t["trecho"]: t for t in pac["plantas"][0]["vigas"][0]["trechos"]}
    assert "inercia" not in tr[0] and tr[1]["inercia"]["divisor_torcao"] == 6.0
    ops, _ = mt.plano(pac)
    op = next(o for o in ops if o[0] == "viga_inercia_trechos")
    assert [i for i, _ in op[4]] == [1, 2]


def test_casamento_pelo_meio_e_gravacao_na_api():
    pontos = ((0.0, 0.0), (400.0, 0.0), (800.0, 0.0), (1200.0, 0.0))
    # o TQS guardou a viga ao contrário e com um nó a mais (interseção em x = 600)
    nos = [(1200.0, 0.0), (800.0, 0.0), (600.0, 0.0), (400.0, 0.0), (0.0, 0.0)]
    ines = mt.inercia_por_no(pontos, ((1, (("divisor_torcao", 6.0),)),), nos)
    assert [k for k, _ in ines] == [1, 2]
    ine = SimpleNamespace()
    mt.gravar_inercia(ine, {"mesa": False, "mesa_max": 0.0, "mesa_fixa": 0.0, "torcao_propria": True,
                            "divisor_torcao": 7.0, "divisor_flexao": 0.3})
    assert (ine.effectiveFlange, ine.torsionalMomentMode, ine.torsionalMomentDivider, ine.inertiaMomentDivider) == \
        (0, 1, 7.0, 0.3)
