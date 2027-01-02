"""Placar VI.10 (11/12/2026): pórtico do TQS no caso «- VTN» (FOR*.POR/_BAR.LST/RSX), γz do PORALF e faixas do Q.3f.

Oráculos à mão: arquivos sintéticos montados aqui, com os valores conhecidos e a conversão tf → kN (D-17, 9,80665)
feita no próprio teste.
"""
import struct

import pytest

from estructo.tqs import comparar_estabilidade as ce
from estructo.tqs import placar as pl
from estructo.tqs import portico_rsx as pr
from estructo.tqs.comparar_vigas import FORA, INFO, OK, ComparacaoViga, Linha

G = 9.80665

POR = """MAXIMOS       4    3    0    0    0
ESPAC
NOS                4
    1         1.0000    2.0000    0.0000
    2         1.0000    2.0000    3.0000
    3         1.0000    2.0000    6.0000
    4         5.0000    2.0000    3.0000
MATERIAIS          1
    1     CONCR      .2500E+01 .2952E+07 .1230E+07 .2000E+00 .1000E-04
BARRAS             3
    1    1    2    1    4    1  000000      0    0    0
    2    3    2    1    4    1  000000      0    0    0
    3    2    4    1    5    1  000000      0    0    0
GERAIS            14    0     TF        M                   *
CASO               1               .0000     .0000     .0000         0   10.0000   10.0000    1.0000
    1   Todas permanentes e acidentais dos pavimentos
CARREG             0
CASO               2               .0000     .0000     .0000         0    3.0000     .0000
    1   Todas permanentes e acidentais dos pavimentos - VTN
CARREG             0
"""

BAR = "4\n3\n0\n0\n2\n0\n1   P   0   1   1\n2   P   0   1   2\n3   G   2   1   1\n"


def _rsx(casos):
    """RSX de pórtico com 4 nós, 3 barras e 0 apoios; casos = [[12 valores por barra] × 3]."""
    nn, nb, na = 4, 3, 0
    h = [100000, nn, nb, 0, na, 0, 60, 48, 96, 48, 96, nn * 48, nb * 96, na * 48, 0]
    d = struct.pack("<15i", *h)
    for barras in casos:
        d += struct.pack("<24d", *([0.0] * 24))
        for v in barras:
            d += struct.pack("<12d", *v)
    return d


# caso 1 (MULETR): valores que NÃO devem ser usados; caso 2 (VTN): os do oráculo
_C1 = [[-99.0] * 12, [-99.0] * 12, [0.0] * 12]
#           N     Vy   Vz   T    My    Mz   |  N     Vy   Vz   T    My    Mz
_B1 = [-20.0, 0, 0, 0, 1.0, -3.0, 19.5, 0, 0, 0, -0.5, 2.0]   # barra 1: nó 1 (z 0, pé) → nó 2 (z 3)
_B2 = [8.0, 0, 0, 0, 0.2, 0.4, -10.0, 0, 0, 0, 0.6, -1.5]     # barra 2: nó 3 (z 6, topo) → nó 2 (z 3): invertida
_C2 = [_B1, _B2, [0.0] * 12]


@pytest.fixture
def pasta(tmp_path):
    esp = tmp_path / "ESPACIAL"
    esp.mkdir()
    (esp / "FOR0001.POR").write_text(POR, encoding="latin-1")
    (esp / "FOR0001_BAR.LST").write_text(BAR, encoding="latin-1")
    (esp / "FOR0001.RSX").write_bytes(_rsx([_C1, _C2]))
    return tmp_path


def test_le_por_e_escolhe_o_caso_vtn():
    por = pr.ler_por(POR)
    assert por.nos[4] == (5.0, 2.0, 3.0)
    assert por.barras == {1: (1, 2), 2: (3, 2), 3: (2, 4)}
    assert pr.caso_vertical(por.titulos) == (1, "Todas permanentes e acidentais dos pavimentos - VTN", True)
    # sem VTN, o caso 1 entra
    assert pr.caso_vertical(por.titulos[:1]) == (0, "Todas permanentes e acidentais dos pavimentos", False)
    assert pr.ler_tipos(BAR) == {1: "P", 2: "P", 3: "G"}


def test_por_da_v26_com_a_linha_a_mais_da_barra():
    """U.11d3: na V26, a barra de faixa do pilar-parede («…SE.POR») vem seguida de uma linha só com um número."""
    linhas = POR.split("\n")
    k = next(i for i, ln in enumerate(linhas) if ln.startswith("BARRAS"))
    assert pr.ler_por("\n".join([*linhas[:k + 2], "   25", *linhas[k + 2:]])) == pr.ler_por(POR)


def test_trechos_pe_e_topo_pela_cota_do_no():
    por = pr.ler_por(POR)
    por = pr.PorticoTQS(por.nos, por.barras, por.titulos, pr.ler_tipos(BAR))
    casos = pr.ler_rsx(_rsx([_C1, _C2]), 3)
    t = sorted(pr.trechos_de_pilar(por, casos[1]), key=lambda t: t.z_base)
    assert [x.barra for x in t] == [1, 2]                       # a viga (barra 3) fica fora
    assert (t[0].n_base, t[0].n_topo, t[0].my, t[0].mz) == (20.0, 19.5, (1.0, 0.5), (3.0, 2.0))
    # barra 2 vai de cima (nó 3) para baixo (nó 2): o pé é a ponta final
    assert (t[1].z_base, t[1].z_topo, t[1].n_base, t[1].n_topo) == (3.0, 6.0, 10.0, 8.0)
    assert t[1].my == (0.6, 0.2) and t[1].mz == (1.5, 0.4)


def test_compara_lance_com_o_caso_vtn(pasta):
    lances = [pr.LanceXY("P1", 1, 1.02, 2.0, 0.0, 3.0, 20.0 * G * 1.015, 19.5 * G, 3.0 * G, 0.5 * G, 0.3),
              pr.LanceXY("P1", 2, 1.0, 2.0, 3.0, 6.0, 10.0 * G * 0.80, 8.0 * G, 1.5 * G, 0.6 * G, 0.3)]
    comps, avisos = pr.comparar_pasta(pasta, lances)
    assert avisos == []
    (c,) = comps
    lin = {(ln.vao, ln.grandeza): ln for ln in c.linhas}
    assert lin[(1, "N no pé")].tqs == pytest.approx(20.0 * G)
    assert lin[(1, "N no pé")].situacao == OK                     # 1,5 % < 2 % + 1 % do maior N
    # lance 2: 20 % abaixo; limite = 2 %·98,07 + 1 %·196,13 = 3,92 kN, diferença 19,6 kN
    assert lin[(2, "N no pé")].tqs == pytest.approx(10.0 * G)
    assert lin[(2, "N no pé")].situacao == FORA
    # momentos pelo valor: maior das pontas do eixo z (3,0) e do eixo y (1,0) no lance 1
    assert lin[(1, "|M| maior das pontas")].tqs == pytest.approx(3.0 * G)
    assert lin[(1, "|M| menor das pontas")].tqs == pytest.approx(1.0 * G)


def test_lance_sem_prumada_no_tqs_fica_sem_par(pasta):
    comps, _ = pr.comparar_pasta(pasta, [pr.LanceXY("P9", 1, 9.0, 9.0, 0.0, 3.0, 10.0, 10.0, 1.0, 1.0)])
    assert [ln.situacao for ln in comps[0].linhas] == ["sem par"]


PORALF = """Parâmetro de estabilidade (GamaZ) para os carregamentos simples de vento
========================================================================
Caso   Ang     CTot       M2     CHor       M1      Mig   GamaZ   Alfa  Obs
   8   90.  12260.8    581.4    109.1   3332.7    371.2   1.285 1.494   B
  10    0.  12260.8    720.8    116.4   3505.1    371.2   1.355 1.439  AB  E

Parâmetro de estabilidade (FAVt ) para combinações de ELU - vigas e lajes
=========================================================================
Caso   Ang     CTot       M2     CHor       M1    MultH   FAVt   Alfa  Obs
  20   90.  12260.8    190.5     65.5   1999.6    1.221   1.285 0.972   B D
"""


def test_gama_z_do_poralf_e_comparacao():
    t = ce.ler_poralf(PORALF)
    assert t == [ce.GamaZTQS(8, 90.0, 1.285), ce.GamaZTQS(10, 0.0, 1.355)]   # só a tabela dos casos simples
    comps = ce.comparar(t, {"V1": (90.4, 1.292), "V3": (359.6, 1.370), "V2": (270.0, 1.30)})
    lin = {c.nome: c.linhas[0] for c in comps}
    assert lin["Vento 90° (caso 8)"].situacao == OK               # 0,007 ≤ 0,01
    assert lin["Vento 0° (caso 10)"].situacao == FORA              # 0,015 > 0,01; 359,6° pareia com 0°
    assert lin["Estructo · V2"].situacao == INFO
    assert ce.ler_poralf("Parâmetro de estabilidade (GamaZ) para os carregamentos simples de vento\n===\nCaso Ang\n\n") == []


def test_faixas_do_q3f_e_piso():
    assert [pl.faixa(x) for x in (0.0, 0.01, 0.0101, 0.05, 0.07, 0.10, 0.11)] == [0, 0, 1, 1, 2, 2, 3]
    # |T| = 2 com maior 100: base = 5 % de 100 = 5; |E − T| = 0,5 → 10 %
    assert pl.diferenca_relativa(2.5, 2.0, 100.0) == pytest.approx(0.10)
    assert pl.diferenca_relativa(105.0, 100.0, 100.0) == pytest.approx(0.05)
    p = pl.PlacarGrandeza("Esforços", 0.05, [3, 2, 4, 1])
    assert (p.n, p.dentro_meta, p.fora_meta) == (10, 5, 5)
    assert pl.PlacarGrandeza("Aço necessário", 0.10, [3, 2, 4, 1]).dentro_meta == 9
    assert pl.PlacarGrandeza("γz", 0.01, [3, 2, 4, 1]).dentro_meta == 3


def test_calcular_placar_por_grandeza():
    c = ComparacaoViga("V1")
    c.linhas = [Linha("V1", 1, "Reações", "R esq.", "kN", 100.0, 100.5, situacao=OK),       # 0,5 %
                Linha("V1", 1, "Reações", "R dir.", "kN", 80.0, 86.0, situacao=FORA),       # 7,5 %
                Linha("V1", 1, "Flexão", "As vão (+)", "cm²", 10.0, 10.8, situacao=FORA),  # D-1883: 8 %
                Linha("V1", 1, "Cisalhamento", "Asw calc. (cis. + torção)", "cm²/m", 4.0, 4.0, situacao=OK),  # 0 %
                Linha("V1", 1, "Cisalhamento", "Asw mín.", "cm²/m", 2.0, 3.0, situacao=FORA),  # fora do placar
                Linha("V1", 1, "Reações", "R x", "kN", 10.0, None, situacao="sem par")]     # sem valor
    a = ComparacaoViga("P1")
    # D-1883: o peso detalhado não entra no placar (detalhamento entregue tem edição à mão)
    a.linhas = [Linha("P1", None, "Peso de aço", "Peso total", "kgf", 50.0, 80.0, situacao=FORA)]
    placar, fora = pl.calcular({"Vigas": [c], "Aço por elemento": [a]})
    d = {p.grandeza: p for p in placar}
    assert d["Reações"].faixas == [1, 0, 1, 0] and d["Reações"].dentro_meta == 1
    # As vão: |10,8 − 10| / 10 = 8 % (faixa 5–10 %, dentro da meta de 10 %); Asw calc.: 0 %
    assert d["Aço necessário"].faixas == [1, 0, 1, 0] and d["Aço necessário"].dentro_meta == 2
    assert d["Esforços"].n == 0
    assert [(f.elemento, round(f.diferenca, 3)) for f in fora] == [("V1", 0.075)]


def test_gama_z_com_dois_casos_no_mesmo_angulo_pareado_pelo_valor():
    """VI.11i: com a excentricidade nos dois sentidos há dois casos por ângulo e o PORALF não dá o sinal de cada um: menor com menor. O caso
    sozinho no ângulo segue como antes, e o que sobra no TQS fica sem par."""
    tqs = [ce.GamaZTQS(6, 90.0, 1.036), ce.GamaZTQS(7, 90.0, 1.043), ce.GamaZTQS(8, 0.0, 1.031), ce.GamaZTQS(9, 180.0, 1.030)]
    est = {"Vento 90° +e": (90.0, 1.0431), "Vento 90° −e": (90.0, 1.0362), "Vento 0°": (359.99, 1.0313)}
    linhas = [c.linhas[0] for c in ce.comparar(tqs, est)]
    assert [li.estructo for li in linhas] == [1.0362, 1.0431, 1.0313, None]


def test_gama_z_com_mais_casos_no_tqs_que_no_estructo():
    tqs = [ce.GamaZTQS(6, 90.0, 1.036), ce.GamaZTQS(7, 90.0, 1.043)]
    assert [c.linhas[0].estructo for c in ce.comparar(tqs, {"Vento 90°": (90.0, 1.0396)})] == [1.0396, None]
