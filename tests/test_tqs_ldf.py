"""K.7a: leitura do LDF (descrição da planta de fôrmas do TQS). Texto inventado, no formato dos arquivos do
Mod-Padrão (D-98); nenhuma linha copiada de arquivo do TQS. Oráculos: conversões feitas à mão no próprio teste."""
import pytest

from estructo.tqs.ldf import ler_ldf

FATOR = 9.80665


def plano(pontos):
    return [c for p in pontos for c in p]


def aprox(pontos):
    return pytest.approx(plano(pontos))

LDF = """$------------------------------------------------------------
$     comentário de cabeçalho (Pasta, Edifício, licenciado): ignorado
$------------------------------------------------------------
DEFINE NLISTA     $ comentário no fim da linha
PROJETO 0
GEOMETRIA
DEFINE ESCALA 50.00
         1             -100.000000,    400.000000
         2              200.000000,    400.000000
         3             -100.000000,      0.000000
         4              200.000000,      0.000000
         5               50.000000,    400.000000
         6               50.000000,      0.000000
         7               50.000000,    200.000000
  VA      EIXO     1PA          5RVC         2PB
  VB      EIXO     3PC          6N    -
             4PD
  VC     'VX9' EIXO     6AVB         7 -
        N          5AVA
  PA      1     CON
  PB      2     MOR
  PC      3     NAS AP9001
  P9001  'B1' 3     FUNDACAO RPC     SVENTO
  PD      4     CON
  LA      GRE AREA 1234.50     1 PA     5     7     6     3 PC ANG 0.000
  LB      GRE PATAMAR AREA 99.00     5 LIV    2     4     6 ANG 90.000
  LC      GRE LANCE 21.00 16.00 5 AREA 50.00 -
         INC 1.00 2.00 3.00 4.00 2 1 5.00    7 LIV DFS 140.00    6 -
         LIV DFS 0.00    4 ANG 0.000
CAPITEL  1.0,2.0; 3.0,4.0; 1.0,2.0;  NVD 207
VNERV -10.0,  20.0 ANG  90.00000 ESX 61.0000 ESY 33.0000 NVD 208
FIM
DIMENSOES
  VA     S1 14.0/40.0 S2 12.0/50.0 TOR 100.00 VOL 1.00 2.00
  VB     S1 14.0/35.0 S2 14.0/35.0 TOR 15.00 PAX 1 VOL 3.00 4.00
  VC     S1 20.0/60.0 S2 20.0/60.0 TOR 100.00 VOL 5.00 6.00
  PA     R 30.000/20.000  BASE 30.000000,10.000000
  PB     R 20.000/50.000  ANG 90.000 BASE 10.000000,25.000000 HFUN 45.000 DFS 35.000
  PC     R 25.000/25.000  BASE 12.500000,12.500000
  P9001  G -1.0,-1.0; 1.0,-1.0; -
         1.0,1.0; BASE 0.5,0.5 DFS 35.000 FUNDACAO 1 0 0.0
  PD     R 20.000/20.000  BASE 0.000000,0.000000
  LA     12.000 DFS 5.000 BALANCO LARM 1 2
  LB     NERV CAPA 5.00 HN 20.00 ENCH 0.000 LNX 6.00 DNX 60.00 LSX 10.00 -
         LNY 6.00 DNY 50.00 LSY 10.00 LARM 1 2
  LC     15.000 PAX -1 LARM 1 1
FIM
CARGAS CASO 1
   VA      DIS    0.50
   VB      DIP 3 6   0.40
   LA      ADI    0.20
   LA      DIP 7 5   1.00
   LA      ADI 0.10
FIM
DEFINE NLISRES
CARGAS CASO 3
   VA      DIS    0.30
FIM
CAD/VIGAS
FIM
GRELHA
FIM
"""


@pytest.fixture(scope="module")
def planta():
    return ler_ldf(LDF.encode("latin-1"), FATOR)


def test_nos_em_metros(planta):
    assert planta.nos[1] == pytest.approx((-1.0, 4.0))
    assert planta.nos[7] == pytest.approx((0.5, 2.0))
    assert len(planta.nos) == 7


def test_vigas_com_apoios_e_continuacao(planta):
    va, vb, vc = planta.vigas
    assert (va.nome, va.titulo) == ("VA", "")
    assert [(a.no, a.tipo, a.ref) for a in va.nos] == [(1, "P", "PA"), (5, "RV", "VC"), (2, "P", "PB")]
    # continuação "-": o nó 6 sem apoio e o PD na linha de baixo
    assert [(a.no, a.tipo, a.ref) for a in vb.nos] == [(3, "P", "PC"), (6, "N", ""), (4, "P", "PD")]
    # o sufixo do nó 7 passou para a linha de baixo ("7 -" e "N")
    assert vc.titulo == "VX9"
    assert [(a.no, a.tipo, a.ref) for a in vc.nos] == [(6, "AV", "VB"), (7, "N", ""), (5, "AV", "VA")]


def test_secoes_das_vigas_por_trecho(planta):
    va = planta.vigas[0]
    assert plano(va.secoes) == aprox([(0.14, 0.40), (0.12, 0.50)])
    assert va.torcao == pytest.approx(100.0)
    vb = planta.vigas[1]
    assert vb.torcao == pytest.approx(15.0)
    assert "PAX" in vb.extras


def test_pilares_situacao_e_secao(planta):
    p = {pl.nome: pl for pl in planta.pilares}
    assert p["PA"].situacao == "CON" and p["PB"].situacao == "MOR"
    assert p["PC"].situacao == "NAS" and p["PC"].apoio == "P9001"
    assert p["P9001"].titulo == "B1" and p["P9001"].fundacao
    pa = p["PA"]
    assert (pa.forma, pa.b, pa.h, pa.angulo) == ("R", pytest.approx(0.30), pytest.approx(0.20), 0.0)
    assert pa.base == pytest.approx((0.30, 0.10))
    pb = p["PB"]
    assert pb.angulo == pytest.approx(90.0)
    assert pb.altura_fundacao == pytest.approx(0.45) and pb.dfs == pytest.approx(0.35)
    bloco = p["P9001"]
    assert bloco.forma == "G"
    assert plano(bloco.poligono) == aprox([(-0.01, -0.01), (0.01, -0.01), (0.01, 0.01)])
    assert bloco.base == pytest.approx((0.005, 0.005))


def test_canto_do_pilar_retangular(planta):
    """BASE é a posição do nó medida do canto inferior esquerdo da seção (eixos do pilar, D-98). PA: nó em
    (-1, 4) m, BASE (0,30; 0,10) → canto em (-1,30; 3,90) e seção até (-1,00; 4,10)."""
    pa = next(pl for pl in planta.pilares if pl.nome == "PA")
    cantos = planta.contorno_pilar(pa)
    assert plano(cantos) == aprox([(-1.3, 3.9), (-1.0, 3.9), (-1.0, 4.1), (-1.3, 4.1)])
    # PB girado 90°: o eixo local u vai para +y do global e o v para −x (giro anti-horário). Nó em (2, 4); canto = nó − R(90°)·(0,10; 0,25)
    # = (2 + 0,25; 4 − 0,10) = (2,25; 3,90); os demais cantos somam R·(0,20; 0) = (0; 0,20) e R·(0; 0,50) = (−0,50; 0)
    pb = next(pl for pl in planta.pilares if pl.nome == "PB")
    assert plano(planta.contorno_pilar(pb)) == aprox([(2.25, 3.9), (2.25, 4.1), (1.75, 4.1), (1.75, 3.9)])


def test_lajes_contorno_e_opcoes(planta):
    la, lb, lc = planta.lajes
    assert [v.no for v in la.vertices] == [1, 5, 7, 6, 3]
    assert la.vertices[0].pilar == "PA" and la.vertices[4].pilar == "PC"
    assert la.grelha and la.area == pytest.approx(0.123450)
    assert la.espessura == pytest.approx(0.12) and la.dfs == pytest.approx(0.05) and la.balanco
    assert lb.vertices[0].livre and not lb.vertices[1].livre
    assert lb.angulo == pytest.approx(90.0) and "PATAMAR" in lb.opcoes
    assert lb.patamar and not la.patamar                             # D-4172: fora da regra da laje em balanço
    assert lc.escada
    assert [v.dfs for v in lc.vertices] == pytest.approx([1.40, 0.0, None])
    assert plano(planta.contorno_laje(la)) == aprox([(-1.0, 4.0), (0.5, 4.0), (0.5, 2.0), (0.5, 0.0), (-1.0, 0.0)])


def test_laje_nervurada(planta):
    n = planta.lajes[1].nervura
    assert n.capa == pytest.approx(0.05) and n.altura == pytest.approx(0.20)
    # intereixo = vazio + (nervura embaixo + em cima)/2, como no FABNER (D-96): 60 + (6 + 10)/2 = 68 cm
    assert n.x == pytest.approx((0.06, 0.60, 0.10)) and n.intereixo("x") == pytest.approx(0.68)
    assert n.intereixo("y") == pytest.approx(0.58)
    assert planta.lajes[1].espessura == pytest.approx(0.25)


def test_cargas_em_kn(planta):
    c1 = [c for c in planta.cargas if c.caso == 1]
    assert [(c.elemento, c.tipo) for c in c1] == [("VA", "DIS"), ("VB", "DIP"), ("LA", "ADI"), ("LA", "DIP"),
                                                  ("LA", "ADI")]
    assert c1[0].valor == pytest.approx(0.50 * 9.80665)          # tf/m → kN/m
    assert c1[1].nos == (3, 6) and c1[1].valor == pytest.approx(0.40 * 9.80665)
    assert c1[2].valor == pytest.approx(0.20 * 9.80665)          # tf/m² → kN/m²
    assert [c.elemento for c in planta.cargas if c.caso == 3] == ["VA"]


def test_capiteis_e_vazios_de_nervura(planta):
    assert len(planta.capiteis) == 1
    assert plano(planta.capiteis[0]) == aprox([(0.01, 0.02), (0.03, 0.04), (0.01, 0.02)])
    (v,) = planta.vazios_nervura
    assert v.centro == pytest.approx((-0.10, 0.20)) and v.angulo == pytest.approx(90.0)
    assert (v.dx, v.dy) == pytest.approx((0.61, 0.33))


def test_fator_tf_kn_obrigatorio():
    with pytest.raises(ValueError):
        ler_ldf(LDF, 1.0)


def test_erros_com_numero_da_linha():
    with pytest.raises(ValueError, match="linha"):
        ler_ldf("GEOMETRIA\n 1 0.0, 0.0\n  V1 EIXO 1P1 99P2\nFIM\n", FATOR)    # nó 99 não definido
    with pytest.raises(ValueError, match="linha 3: .*vértice ilegível"):
        ler_ldf("GEOMETRIA\n 1 0.0, 0.0\n  L1 AREA 1.0 1 X 1 1 ANG 0\nFIM\n", FATOR)
    with pytest.raises(ValueError, match="linha"):
        ler_ldf("GEOMETRIA\n 1 0.0, 0.0\n  V1 EIXO 1P1 1xP2\nFIM\n", FATOR)
    with pytest.raises(ValueError, match="sem geometria"):
        ler_ldf("DIMENSOES\n  V1 S1 14.0/40.0\nFIM\n", FATOR)


def test_cabecalho_blocos_e_avisos(planta):
    assert "licenciado" not in repr(planta) and "comentário" not in repr(planta)
    assert next(pl for pl in planta.pilares if pl.nome == "P9001").situacao == "FUNDACAO"
    assert planta.lajes[2].vertices[1].livre and "INC" in planta.lajes[2].opcoes
    texto = ("GEOMETRIA\n 1 0.0, 0.0\n 2 1.0, 0.0\n 3 0.0, 1.0\nBLOCO '$X'\n  lixo que não é lido\nFBL\n"
             "  PZ 1 CON\n  LZ AREA 1.0 1 2 3 ANG 0\nFIM\nCARGAS CASO 1\n  VQ DIS 1.0\n  LZ XYZ 1.0\n")
    p = ler_ldf(texto, FATOR)
    assert len(p.avisos) == 5     # carga em elemento inexistente, tipo não lido, sem FIM, pilar e laje sem dimensões


def test_borda_engastada_eng_no_vertice():
    """T.10f (OBRA-2, 03-ÁTICO: «L201 GRE AREA … 8 ENG 17 ENG 2 1 ANG 0.000»): «ENG» depois do vértice é a borda
    engastada imposta no TQS; a laje é lida (antes: «vértice ilegível 'ENG'» e a laje saía da importação)."""
    texto = LDF.replace("  LB      GRE PATAMAR AREA 99.00     5 LIV    2     4     6 ANG 90.000",
                        "  LB      GRE PATAMAR AREA 99.00     5 ENG    2 ENG     4     6 ANG 90.000")
    planta = ler_ldf(texto, FATOR)
    lb = next(x for x in planta.lajes if x.nome == "LB")
    assert [v.engaste for v in lb.vertices] == [True, True, False, False]
    assert not any("ENG" in a for a in planta.avisos)


def test_apoio_articulado_apo_no_vertice():
    """D-1670 (OBRA-4: «L603 GRE AREA 2048744.61 … 8 APO 9 20 …», L601, L604, lances L8011/L8012 do TIPO etc.): «APO»
    depois do vértice é o apoio articulado imposto à borda no Modelador do TQS («L1/L2 Vincular», docs.tqs.com.br, doc.
    3779 «Geometria de lajes em planta»: articulações não entram explicitamente na grelha). A laje é lida (antes:
    «vértice ilegível 'APO'» e ela saía da importação COM as cargas: 205 m² do ROOFTOP e os lances de escada de todos os
    pisos); o vértice guarda a marca (na grelha ela vira rótula, D-3170)."""
    texto = LDF.replace("  LB      GRE PATAMAR AREA 99.00     5 LIV    2     4     6 ANG 90.000",
                        "  LB      GRE PATAMAR AREA 99.00     5 APO    2     4 APO DFS 10.0     6 ANG 90.000")
    planta = ler_ldf(texto, FATOR)
    lb = next(x for x in planta.lajes if x.nome == "LB")
    assert [v.articulado for v in lb.vertices] == [True, False, True, False]
    assert [v.no for v in lb.vertices] == [5, 2, 4, 6]
    assert lb.vertices[2].dfs == pytest.approx(0.10)
    assert not any("APO" in a for a in planta.avisos)


def test_viga_inclinada_psup_pla_no_eixo():
    """D-1671 (OBRA-4, vigas da rampa: «V8001 'VR1' EIXO PSUP 165AV146 DFS 0.00 234N DFS 22.75 170AV138 DFS 45.00
    PLA 3 1»; texto inventado no mesmo formato). «PSUP» antes dos apoios e «PLA a b» no fim são da definição da viga
    inclinada no Modelador; a inclinação vem do DFS de cada nó (T.1b). Antes o eixo era «ilegível» e a viga saía."""
    texto = ("GEOMETRIA\n 1 0.0, 0.0\n 2 300.0, 0.0\n 3 600.0, 0.0\n"
             "  V9 'VR9' EIXO PSUP   1P1   DFS 0.00   2N      DFS 22.75 -\n"
             "           3P3   DFS 45.00 PLA 3 1\nFIM\n")
    v = ler_ldf(texto, FATOR).vigas[0]
    assert v.titulo == "VR9"
    assert [(a.no, a.tipo) for a in v.nos] == [(1, "P"), (2, "N"), (3, "P")]
    assert [a.dfs for a in v.nos] == pytest.approx([0.0, 0.2275, 0.45])
    assert v.inclinada == "PSUP 3 1"


def test_vinculacao_are_ard_no_eixo_da_viga():
    """VI.10d3b (OBRA-4, 01-TÉRREO, D-1264): «ARE ENG 0.50» / «ARD ENG 0.50» depois do apoio no EIXO da viga (texto
    inventado no mesmo formato). Antes o eixo era «ilegível» e a viga saía da importação; a viga que apoiava nela ficava
    em balanço sobre uma rótula (mecanismo na grelha). Agora a viga é lida e a vinculação fica guardada no apoio."""
    texto = ("GEOMETRIA\n 1 0.0, 0.0\n 2 400.0, 0.0\n 3 800.0, 0.0\n"
             "  V7 EIXO 1P1 ARE ENG 0.50 2P2 3P3 ARD ENG 0.50\nFIM\n")
    v = ler_ldf(texto, FATOR).vigas[0]
    assert [(a.no, a.tipo, a.ref) for a in v.nos] == [(1, "P", "P1"), (2, "P", "P2"), (3, "P", "P3")]
    assert [a.vinculo for a in v.nos] == [("ARE", "ENG", 0.5), (), ("ARD", "ENG", 0.5)]


def test_vinculacao_are_aze_varios_grupos_no_eixo_da_viga():
    """TR.3 (D-1430; OBRA-11 02-SUPERIOR V901 e OBRA-13 02-SUPERIOR V102, texto inventado no mesmo formato): «AZE»/«AZD»
    depois do «ARE»/«ARD» e os quatro grupos no mesmo nó. Antes o eixo era «ilegível», a V901 saía da importação e a
    V904, que apoia nela, deixava a grelha do pavimento quase singular (mecanismo). Agora a viga é lida, o primeiro
    grupo fica em `vinculo` (como no D-1264) e todos em `vinculos`, na ordem do LDF."""
    texto = ("GEOMETRIA\n 4 0.0, 0.0\n 5 300.0, 0.0\n 6 600.0, 0.0\n 7 900.0, 0.0\n"
             "  V901 EIXO 4AV112   ARE ENG 0.90 AZE ENG 0.90     5RV904             ARD ENG 0.50 AZD ENG 0.50     "
             "6P5     ARE ENG 0.50 AZE ENG 0.50 ARD           ENG 0.50 AZD ENG 0.50     7P6\nFIM\n")
    v = ler_ldf(texto, FATOR).vigas[0]
    assert [(a.no, a.tipo, a.ref) for a in v.nos] == [(4, "AV", "V112"), (5, "RV", "V904"), (6, "P", "P5"),
                                                      (7, "P", "P6")]
    assert [a.vinculo for a in v.nos] == [("ARE", "ENG", 0.9), ("ARD", "ENG", 0.5), ("ARE", "ENG", 0.5), ()]
    assert v.nos[2].vinculos == (("ARE", "ENG", 0.5), ("AZE", "ENG", 0.5), ("ARD", "ENG", 0.5), ("AZD", "ENG", 0.5))
    assert v.nos[0].vinculos == (("ARE", "ENG", 0.9), ("AZE", "ENG", 0.9))
    w = ler_ldf("GEOMETRIA\n 12 0.0, 0.0\n 13 500.0, 0.0\n  V102 EIXO 12P3     ARD ENG 0.85 AZD ENG 0.85    13AV111\n"
                "FIM\n", FATOR).vigas[0]
    assert [(a.tipo, a.ref, a.vinculos) for a in w.nos] == [("P", "P3", (("ARD", "ENG", 0.85), ("AZD", "ENG", 0.85))),
                                                            ("AV", "V111", ())]


def test_laminas_do_pilar_parede_d1553():
    """D-1553: «DSC 1» nos extras do pilar e «LAMINAS <i> <n>» seguido de n retângulos fechados (cm), como no LDF da
    OBRA-4 (P8: 4 faixas). O ponto de fechamento repetido sai; as coordenadas vêm em m."""
    texto = LDF.replace("  PA     R 30.000/20.000  BASE 30.000000,10.000000\n",
                        "  PA     R 30.000/20.000  BASE 30.000000,10.000000 DSC 1\n"
                        "     LAMINAS 1 2\n"
                        "          0.0,0.0; 15.0,0.0; -\n"
                        "         15.0,20.0; 0.0,20.0; 0.0,0.0;\n"
                        "          15.0,0.0; 30.0,0.0; 30.0,20.0; 15.0,20.0; 15.0,0.0;\n")
    planta = ler_ldf(texto, FATOR)
    pa = next(p for p in planta.pilares if p.nome == "PA")
    assert "DSC 1" in pa.extras
    assert len(pa.laminas) == 2
    assert plano(pa.laminas[0]) == aprox([(0.0, 0.0), (0.15, 0.0), (0.15, 0.20), (0.0, 0.20)])
    assert plano(pa.laminas[1]) == aprox([(0.15, 0.0), (0.30, 0.0), (0.30, 0.20), (0.15, 0.20)])
    pc = next(p for p in planta.pilares if p.nome == "PC")
    assert pc.laminas == []
