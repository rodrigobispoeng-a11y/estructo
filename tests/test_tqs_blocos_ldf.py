"""T.1c — blocos de fundação do TQS (elementos FUNDACAO do LDF) viram `BlocoEstacas` (`importar_ldf._blocos`).

LDF inventados com os números do Mod-Padrão (B1 e B4, conferidos com a BLOCO.LST e a planta de fôrmas do TQS).
Oráculo à mão:
- B1: R 135/60 com BASE 67,5/30 no nó (0; 0) → contorno centrado no nó; 2 estacas ø25 a 75 cm → x = ±0,375 m;
  espaçamento 75/25 = 3,0 D; folga da face da estaca à borda = 135/2 − 37,5 − 12,5 = 17,5 cm; altura 50; DFS 35;
  (oráculo corrigido com o ok do Eng. Rodrigo, 06/12/2026 04h32 UTC: o diâmetro é o 11º número depois de FUNDACAO,
  «25.00»; o 15º, «30.00», é a DisF da BLOCO.LST, distância do eixo da estaca à face = 135/2 − 37,5 = 30 cm, que
  coincidia com o ø30 lido antes. Conferido na BLOCO.LST de quatro edifícios. Folga do B4: 30 − 12,5 = 17,5 cm.)
- B4: polígono de 6 vértices do TQS (triângulo de cantos cortados, lado reto em x = −793,649): 3 estacas a 75 cm, as
  duas do lado reto a 15 + 15 = 30 cm dele (x = −763,649) e a terceira na ponta, a 75·√3/2 = 64,95 cm delas.
"""
import math

import pytest

from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

DADOS_B1 = "FUNDACAO 1 0 0.0 0.0 0 135.00 60.00 50.00 2 0 25.00 5.00 75.00 0.00 30.00 800.00 0.000 1.950 0.405"
DADOS_B4 = "FUNDACAO 1 0 0.0 0.0 0 144.28 124.95 50.00 3 1 25.00 5.00 75.00 0.00 30.00 800.00 270.000 2.164 0.615"
B4 = ("-793.649046,592.319443; -793.649046,482.678427; -763.649046,465.357919; -668.697141,520.178427; "
      "-668.697141,554.819443; -763.649046,609.639951;")

BASE = f"""GEOMETRIA
 1 0.0, 0.0
 2 -724.498412, 537.498935
  PA 1 NAS AP9001
  P9001 'B1' 1 FUNDACAO RPA
  PB 2 NAS AP9004
  P9004 'B4' 2 FUNDACAO RPB
FIM
DIMENSOES
  PA R 50.000/20.000 BASE 25.000000,10.000000 HFUN 45.000 DFS 35.000
  P9001 R 135.000/60.000 BASE 67.500000,30.000000 DFS 35.000 {DADOS_B1}
  PB R 35.000/14.000 BASE 17.500000,7.000000 HFUN 45.000 DFS 35.000
  P9004 G {B4} BASE -724.498412,537.498935 DFS 35.000 {DADOS_B4}
FIM
"""
TOPO = """GEOMETRIA
 1 0.0, 0.0
 2 -724.498412, 537.498935
  PA 1 MOR
  PB 2 MOR
FIM
DIMENSOES
  PA R 50.000/20.000 BASE 25.000000,10.000000
  PB R 35.000/14.000 BASE 17.500000,7.000000
FIM
"""


def _edificio():
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(BASE, 9.80665)),
               PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(TOPO, 9.80665))]
    return edificio_de_ldf("T", plantas, 25.0)


def test_bloco_de_2_estacas_retangular():
    e, avisos = _edificio()
    b1 = next(b for b in e.pavimentos[0].blocos if b.nome == "B1")
    assert b1.origem == pytest.approx((0.0, 0.0), abs=1e-9)
    assert sorted((round(s.x, 4), round(s.y, 4)) for s in b1.estacas) == [(-0.375, 0.0), (0.375, 0.0)]
    assert b1.angulo == 0.0
    assert sorted((round(x, 6), round(y, 6)) for x, y in b1.contorno) == [(-0.675, -0.3), (-0.675, 0.3), (0.675, -0.3),
                                                                         (0.675, 0.3)]
    assert [s.diametro for s in b1.estacas] == pytest.approx([0.25, 0.25])
    assert b1.altura == pytest.approx(0.50) and b1.desnivel_topo == pytest.approx(0.35) and b1.arranjo == "2 em linha"
    assert b1.espacamento_d == pytest.approx(3.0) and b1.folga_borda == pytest.approx(0.175)
    pa = next(p for p in e.pilares if p.nome == "PA")
    assert b1.pilares == [pa.id]
    assert not any("B1" in a for a in avisos)


def test_bloco_de_2_estacas_em_y_gira_o_sistema_local():
    """B2 do Mod-Padrão: R 135/60 com ANG 90 → as estacas ficam ao longo do x local, com o bloco girado de 90°."""
    texto = BASE.replace("P9001 R 135.000/60.000 BASE", "P9001 R 135.000/60.000 ANG 90.000 BASE")
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(texto, 9.80665)),
               PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(TOPO, 9.80665))]
    e, _ = edificio_de_ldf("T", plantas, 25.0)
    b1 = next(b for b in e.pavimentos[0].blocos if b.nome == "B1")
    assert b1.angulo == pytest.approx(math.pi / 2)
    assert sorted((round(s.x, 4), round(s.y, 4)) for s in b1.estacas) == [(-0.375, 0.0), (0.375, 0.0)]
    assert max(x for x, _ in b1.contorno) == pytest.approx(0.675)


def test_bloco_triangular_pelo_poligono_do_tqs():
    e, _avisos = _edificio()
    b4 = next(b for b in e.pavimentos[0].blocos if b.nome == "B4")
    assert b4.arranjo == "Triangular"
    c, s_ = math.cos(b4.angulo), math.sin(b4.angulo)
    pts = sorted((b4.origem[0] + c * e.x - s_ * e.y, b4.origem[1] + s_ * e.x + c * e.y) for e in b4.estacas)
    assert [round(x, 4) for x, _y in pts[:2]] == [-7.6365, -7.6365]           # 30 cm do lado reto
    assert pts[2][0] == pytest.approx(-7.63649 + 0.75 * math.sqrt(3) / 2, abs=1e-4)
    assert all(math.dist(a, b) == pytest.approx(0.75, abs=1e-6) for a in pts for b in pts if a != b)
    assert b4.folga_borda == pytest.approx(0.175, abs=1e-3)


def test_embutimento_e_comprimento_das_estacas_do_ldf():
    """D-1171 (rodada PB.4b): o 12º número do FUNDACAO é o embutimento (cm) e o 16º o comprimento da estaca (cm). No
    B1 do Mod-Padrão: 5 cm e 800 cm."""
    e, _ = _edificio()
    b1 = next(b for b in e.pavimentos[0].blocos if b.nome == "B1")
    assert b1.embutimento == pytest.approx(0.05)
    assert [s.comprimento for s in b1.estacas] == pytest.approx([8.0, 8.0])


def test_bloco_triangular_usa_o_espacamento_do_sy():
    """D-1171 (rodada PB.4b, EST-PB4B): no formato 1 o TQS refez o SX (80,72) e guardou os 90 cm enviados no SY; com
    SY 0 (Mod-Padrão, B4) vale o SX. Oráculo: estacas a 90 cm entre eixos (lado do triângulo)."""
    texto = BASE.replace(DADOS_B4, DADOS_B4.replace("3 1 25.00 5.00 75.00 0.00 30.00 800.00",
                                                    "3 1 30.00 5.00 80.72 90.00 30.00 1000.00"))
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(texto, 9.80665)),
               PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(TOPO, 9.80665))]
    e, _ = edificio_de_ldf("T", plantas, 25.0)
    b4 = next(b for b in e.pavimentos[0].blocos if b.nome == "B4")
    ests = b4.estacas
    lados = sorted(math.dist((p.x, p.y), (q.x, q.y)) for i, p in enumerate(ests) for q in ests[i + 1:])
    assert lados == pytest.approx([0.90, 0.90, 0.90])
    assert all(s.comprimento == pytest.approx(10.0) for s in ests)


def test_bloco_triangular_usa_o_espacamento_que_fecha_com_a_disf():
    """PB.8b (rodada EST-PB8B-OBRA-1P, B11/B18 da OBRA-1: SX 100,17, SY 86,60, DisF 35, contorno 181 × 156,75): o lado
    do triângulo pode estar no SX. Cálculo à mão do contorno do B4 (caixa 144,28 × 124,95, DisF 30): com lado L, a
    altura é L·√3/2 + 2·30 = 124,95 → L = 75. Com SX 75 e SY 60, as estacas ficam a 75 cm (o SY 60 deixaria a
    estaca a mais de 30 cm da face)."""
    texto = BASE.replace(DADOS_B4, DADOS_B4.replace("3 1 25.00 5.00 75.00 0.00 30.00 800.00",
                                                    "3 1 25.00 5.00 75.00 60.00 30.00 800.00"))
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(texto, 9.80665)),
               PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(TOPO, 9.80665))]
    e, _ = edificio_de_ldf("T", plantas, 25.0)
    b4 = next(b for b in e.pavimentos[0].blocos if b.nome == "B4")
    ests = b4.estacas
    lados = sorted(math.dist((p.x, p.y), (q.x, q.y)) for i, p in enumerate(ests) for q in ests[i + 1:])
    assert lados == pytest.approx([0.75, 0.75, 0.75])
    assert b4.folga_borda + 0.125 == pytest.approx(0.30, abs=1e-3)


@pytest.mark.parametrize("ang", [90.0, 180.0, 270.0, 360.0])
def test_bloco_simetrico_guarda_o_ang_do_ldf(ang):
    """PB.8c (LDF da ida × original): o bloco retangular de 2 estacas a ANG 180/270/360 tem a mesma geometria a 0/90°,
    mas o TQS grava o ANG e a seção do pilar nos eixos do bloco. A importação guarda o ângulo do LDF quando o arranjo
    cabe nele com a mesma folga (17,5 cm, oráculo do B1 acima), para a ida devolver o mesmo ANG. Estacas a ±37,5 cm ao
    longo do x local e contorno ±67,5 × ±30 no sistema local, em qualquer dos quatro ângulos."""
    texto = BASE.replace("P9001 R 135.000/60.000 BASE", f"P9001 R 135.000/60.000 ANG {ang:.3f} BASE")
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(texto, 9.80665)),
               PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(TOPO, 9.80665))]
    e, _ = edificio_de_ldf("T", plantas, 25.0)
    b1 = next(b for b in e.pavimentos[0].blocos if b.nome == "B1")
    # PB.8d (D-1255): no Estructo o bloco fica no ângulo da busca (0° ou 90°, a planta do detalhe não gira) e o ANG do
    # LDF fica em `dados_tqs`; a ida o devolve ao TQS
    assert math.degrees(b1.angulo) == pytest.approx(ang % 180.0) and b1.dados_tqs["ang"] == pytest.approx(ang)
    from estructo.tqs import ida
    f = next(f for p in ida.pacote(e)["plantas"] for f in p.get("fundacoes", ()) if f["nome"] == "B1")
    assert f["angulo"] == pytest.approx(ang)
    assert sorted((round(s.x, 4), round(s.y, 4)) for s in b1.estacas) == [(-0.375, 0.0), (0.375, 0.0)]
    assert sorted((round(x, 6) + 0.0, round(y, 6) + 0.0) for x, y in b1.contorno) == [
        (-0.675, -0.3), (-0.675, 0.3), (0.675, -0.3), (0.675, 0.3)]
    assert b1.folga_borda == pytest.approx(0.175)


def test_bloco_de_5_estacas_com_os_cantos_pelo_espacamento_entre_eles_d1604():
    """D-1604 (OBRA-7 B1, 10/12/2026): bloco 310 × 310, 5 estacas ø60 no quadrado com estaca central, SX 212, SY 106,
    DisF 49 (números do LDF). Cálculo à mão: a face fica a 155 cm do centro e o eixo da estaca do canto a 155 − 49 =
    106 cm de cada face central → cantos em (±1,06; ±1,06), o espaçamento entre as do canto é 212 = SX (a entrega do
    escritório confirma: estacas a 106 cm do centro nos dois eixos). Antes, o SX ia como distância do centro ao canto
    (cantos a 212/√2 = 149,9 cm, para fora do contorno)."""
    dados = "FUNDACAO 1 0 30.0 170.0 1 310.00 310.00 165.00 5 0 60.00 10.00 212.00 106.00 49.00 3000.00 90.000 0 0"
    texto = BASE.replace(f"P9001 R 135.000/60.000 BASE 67.500000,30.000000 DFS 35.000 {DADOS_B1}",
                         f"P9001 R 310.000/310.000 BASE 155.000000,155.000000 {dados}")
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(texto, 9.80665)),
               PlantaTQS("Tipo", "Tipo", 3.0, 3.0, ler_ldf(TOPO, 9.80665))]
    e, avisos = edificio_de_ldf("T", plantas, 25.0)
    b1 = next(b for b in e.pavimentos[0].blocos if b.nome == "B1")
    assert b1.arranjo == "Quadrado com estaca central"
    assert sorted((round(abs(s.x), 4), round(abs(s.y), 4)) for s in b1.estacas) == [
        (0.0, 0.0), (1.06, 1.06), (1.06, 1.06), (1.06, 1.06), (1.06, 1.06)]
    assert b1.folga_borda + 0.30 == pytest.approx(0.49, abs=1e-3)
    assert not any("não cabem" in a for a in avisos)
    from estructo.fundacoes.blocos import arranjos as ar          # o catálogo refaz as mesmas posições
    arr = next(a for a in ar.CATALOGO[5] if a.nome == b1.arranjo)
    assert sorted((round(abs(x), 4), round(abs(y), 4)) for x, y in arr.coordenadas(0.60, b1.espacamento_d)) == [
        (0.0, 0.0), (1.06, 1.06), (1.06, 1.06), (1.06, 1.06), (1.06, 1.06)]
