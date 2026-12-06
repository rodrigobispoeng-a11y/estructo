"""Encontro em T desenhado como a fôrma do TQS (decisão do Eng. Rodrigo, 29/11/2026, T.4e2): a viga que segue fica
inteira e a que chega para na face dela, mesmo quando a que segue se apoia na que chega (J.2c). Antes, a de apoio
atravessava e partia a outra (FOR0004 do Guilherme-Anna: V201 × V215/V216/V219, V204 × V220).

Caso à mão (m): VA de (0; 0) a (4; 0), b = 0,12; VB de (2; −3) a (2; 0), b = 0,19, mesma altura; a VA se apoia na VB.
Oráculo: a VA desenhada é um retângulo só, 4,00 × 0,12 = 0,48 m²; a VB vai de y = −3 até a face de baixo da VA,
y = −0,06: 3,00 − 0,06 = 2,94 de comprimento × 0,19 = 0,5586 m².
"""
from estructo import planta
from estructo.geometria import poligonos as pg


def _retangulo(a, b, largura):
    import math
    ux, uy = (b[0] - a[0]), (b[1] - a[1])
    n = math.hypot(ux, uy)
    nx, ny = -uy / n * largura / 2, ux / n * largura / 2
    return ((a[0] + nx, a[1] + ny), (a[0] - nx, a[1] - ny), (b[0] - nx, b[1] - ny), (b[0] + nx, b[1] + ny))


def _vigas():
    va = ("VA", ((0.0, 0.0), (4.0, 0.0)), [_retangulo((0.0, 0.0), (4.0, 0.0), 0.12)], (-0.5, 0.0))
    vb = ("VB", ((2.0, -3.0), (2.0, 0.0)), [_retangulo((2.0, -3.0), (2.0, 0.0), 0.19)], (-0.5, 0.0))
    return [va, vb]


def _area(contornos):
    return sum(abs(pg.area_assinada(list(c))) for c in contornos)


def test_viga_que_segue_fica_inteira_mesmo_apoiada_na_que_chega():
    saida = planta.acabamento_dos_encontros(_vigas(), apoios={"VA": {"VB"}})
    assert len(saida["VA"]) == 1
    assert abs(_area(saida["VA"]) - 0.48) < 1e-6
    assert abs(_area(saida["VB"]) - 0.5586) < 1e-6
    assert abs(max(y for c in saida["VB"] for _x, y in c) + 0.06) < 1e-6


def test_sem_escolha_o_mesmo_desenho():
    com = planta.acabamento_dos_encontros(_vigas(), apoios={"VA": {"VB"}})
    sem = planta.acabamento_dos_encontros(_vigas())
    assert abs(_area(com["VA"]) - _area(sem["VA"])) < 1e-9 and abs(_area(com["VB"]) - _area(sem["VB"])) < 1e-9


def test_a_que_chega_mais_alta_fica_inteira_ate_a_face_de_fora():
    # EST-ENC-T, célula B (TQS V26, sem edição, 29/11/2026): a que segue 14/40 apoiada nas que chegam 25/70; o TQS
    # desenha inteira a que chega (mais alta), até a face de fora da que segue, e corta a que segue.
    # Caso à mão: VA (segue) b = 0,12 com 0,40 de altura; VB (chega) b = 0,19 com 0,70. VB vai de y = −3 até a face de
    # cima da VA, y = +0,06: 3,06 × 0,19 = 0,5814 m²; VA perde o pedaço sob a VB: 4,00 × 0,12 − 0,19 × 0,12 = 0,4572 m²,
    # em dois contornos.
    va = ("VA", ((0.0, 0.0), (4.0, 0.0)), [_retangulo((0.0, 0.0), (4.0, 0.0), 0.12)], (-0.4, 0.0))
    vb = ("VB", ((2.0, -3.0), (2.0, 0.0)), [_retangulo((2.0, -3.0), (2.0, 0.0), 0.19)], (-0.7, 0.0))
    for apoios in (None, {"VA": {"VB"}}, {"VB": {"VA"}}):
        saida = planta.acabamento_dos_encontros([va, vb], apoios=apoios)
        assert abs(_area(saida["VB"]) - 0.5814) < 1e-6, apoios
        assert abs(max(y for c in saida["VB"] for _x, y in c) - 0.06) < 1e-6
        assert len(saida["VA"]) == 2 and abs(_area(saida["VA"]) - 0.4572) < 1e-6, apoios


def test_a_altura_que_vale_e_a_do_trecho_que_chega():
    # T.10f (Yara 02-COBERTURA, FOR0004 do TQS): V149 14/50 com o 1º trecho 14/40 chega em T na V119 14/45; o TQS
    # desenha a V119 inteira e a V149 para na face dela. Antes o Estructo comparava a seção da viga (50 > 45) e a V149
    # atravessava a V119. Caso à mão: VA (segue) b = 0,12, altura 0,45; VB (chega) de y = −3 a 0 em dois trechos, o que
    # chega (y −1 → 0) com 0,40 e o outro com 0,50. A VB para na face de baixo da VA (y = −0,06): 2,94 × 0,19 =
    # 0,5586 m²; a VA fica inteira, 4,00 × 0,12 = 0,48 m², um contorno.
    va = ("VA", ((0.0, 0.0), (4.0, 0.0)), [_retangulo((0.0, 0.0), (4.0, 0.0), 0.12)], (-0.45, 0.0))
    vb = ("VB", ((2.0, -3.0), (2.0, -1.0), (2.0, 0.0)),
          [_retangulo((2.0, -3.0), (2.0, -1.0), 0.19), _retangulo((2.0, -1.0), (2.0, 0.0), 0.19)],
          ((-0.5, 0.0), (-0.4, 0.0)))
    saida = planta.acabamento_dos_encontros([va, vb])
    assert len(saida["VA"]) == 1 and abs(_area(saida["VA"]) - 0.48) < 1e-6
    assert abs(max(y for c in saida["VB"] for _x, y in c) + 0.06) < 1e-6
    assert abs(_area(saida["VB"]) - 0.5586) < 1e-6
    # o mesmo com a seção de 0,50 no trecho que chega: a VB é mais alta e atravessa (regra de 29/11/2026)
    vb2 = (vb[0], vb[1], vb[2], ((-0.4, 0.0), (-0.5, 0.0)))
    saida = planta.acabamento_dos_encontros([va, vb2])
    assert abs(max(y for c in saida["VB"] for _x, y in c) - 0.06) < 1e-6


def test_degrau_de_altura_no_meio_da_viga_na_face_da_que_atravessa():
    # T.10f (Yara 02-COBERTURA, FOR0004 do TQS): V102 19/50 → 19/98 no nó da V137 14/35 com o fundo da 19/98; o TQS
    # desenha a linha transversal do degrau na face da V137 do lado raso (x = 14,059 = nó − 0,07), na largura da V102
    # (19 cm). Caso à mão: VA de x = 0 a 3, b = 0,19, trechos 0 → 2 (h 0,50) e 2 → 3 (h 0,98); VB b = 0,14 de (2; 0) a
    # (2; 0,4), fundo −0,98. Linha esperada: x = 1,93, y de −0,095 a 0,095. Sem a VB: no nó, x = 2.
    trechos = [((0.0, 0.0), (2.0, 0.0), 0.19, 0.0, "Eixo"), ((2.0, 0.0), (3.0, 0.0), 0.19, 0.0, "Eixo")]
    alturas = {"VA": ((-0.50, 0.0), (-0.98, 0.0)), "VB": (-0.98, 0.0)}
    contornos = {"VA": [_retangulo((0.0, 0.0), (3.0, 0.0), 0.19)], "VB": [_retangulo((2.0, 0.0), (2.0, 0.4), 0.14)]}
    fundos = {"VA": planta._fundo_no_ponto(alturas["VA"], trechos), "VB": -0.98}
    (linha,) = planta._degraus_internos({"VA": trechos}, alturas, contornos, fundos)["VA"]
    assert sorted((round(x, 6), round(y, 6)) for x, y in linha) == [(1.93, -0.095), (1.93, 0.095)]
    # a VB que para na face de fora da VA (y = 0,095, a VA atravessa o encontro): a mesma linha; e a ponta da VB, no
    # nó do degrau, tem o fundo do trecho fundo (o mais fundo dos dois no nó): a linha entre as duas não aparece
    vb_curta = [((1.93, 0.095), (2.07, 0.095), (2.07, 0.4), (1.93, 0.4))]
    (linha,) = planta._degraus_internos({"VA": trechos}, alturas, {"VA": contornos["VA"], "VB": vb_curta},
                                        fundos)["VA"]
    assert sorted((round(x, 6), round(y, 6)) for x, y in linha) == [(1.93, -0.095), (1.93, 0.095)]
    arestas = planta.arestas_visiveis({"VA": contornos["VA"], "VB": vb_curta}, fundos)
    assert not any(abs(a[1] - 0.095) < 1e-9 and abs(b[1] - 0.095) < 1e-9 for a, b in arestas["VB"])
    sem_vb = planta._degraus_internos({"VA": trechos}, alturas, {"VA": contornos["VA"]}, fundos)
    assert sorted((round(x, 6), round(y, 6)) for x, y in sem_vb["VA"][0]) == [(2.0, -0.095), (2.0, 0.095)]


def test_face_da_viga_funda_fica_visivel_na_ponta_do_trecho_raso():
    # T.10f (Yara 02-COBERTURA): V109 nasce na V149 14/50 com o 1º trecho 14/30 e segue 14/50; o menor fundo da V109 é
    # o da V149, e a linha da face da V149 no encontro sumia. Com o fundo do trecho mais perto do ponto, fica.
    trechos = [((0.0, 0.0), (2.0, 0.0), 0.14, 0.0, "Eixo"), ((2.0, 0.0), (4.0, 0.0), 0.14, 0.0, "Eixo")]
    alt = ((-0.30, 0.0), (-0.50, 0.0))
    va = [((0.07, -0.07), (4.0, -0.07), (4.0, 0.07), (0.07, 0.07))]          # para na face da VB (x = 0,07)
    vb = [((-0.07, -2.0), (0.07, -2.0), (0.07, 2.0), (-0.07, 2.0))]
    arestas = planta.arestas_visiveis({"VA": va, "VB": vb}, {"VA": planta._fundo_no_ponto(alt, trechos), "VB": -0.50})
    assert any(abs(a[0] - 0.07) < 1e-9 and abs(b[0] - 0.07) < 1e-9 and abs(abs(a[1] - b[1]) - 0.14) < 1e-9
               for a, b in arestas["VA"])
    # com a VA toda 14/50 (fundo único igual ao da VB), a linha some como antes (PLA-49)
    arestas = planta.arestas_visiveis({"VA": va, "VB": vb}, {"VA": -0.50, "VB": -0.50})
    assert not any(abs(a[0] - 0.07) < 1e-9 and abs(b[0] - 0.07) < 1e-9 for a, b in arestas["VA"])


def test_face_da_viga_rente_ao_fundo_da_laje_sai_tracejada():
    # T.10f (Ronaldo 03-COBERTURA, FOR0005 do TQS): a platibanda V301 10/75, topo 59 cm acima da planta, tem o fundo
    # (−0,16) no da laje de 16 cm; por baixo não se vê a face de dentro, e o TQS só desenha a de fora. Caso à mão: viga
    # de y = 0 a 0,10 em x 0–4, laje de y 0,05 a 3 (o contorno vai ao eixo), fundo −0,16. Face de dentro (y = 0,10):
    # some; face de fora (y = 0): fica. Com a laje de 12 cm (fundo −0,12): as duas ficam. A de dentro sai tracejada,
    # como o nível 201 do TQS (Eng. Rodrigo, 06/12/2026).
    viga = [((0.0, 0.0), (4.0, 0.0), (4.0, 0.10), (0.0, 0.10))]
    arestas = (((0.0, 0.0), (4.0, 0.0)), ((4.0, 0.10), (0.0, 0.10)))
    laje = (((0.0, 0.05), (4.0, 0.05), (4.0, 3.0), (0.0, 3.0)), -0.16)
    assert planta._sem_faces_rentes_a_laje(arestas, viga, -0.16, [laje]) == (((0.0, 0.0), (4.0, 0.0)),)
    laje12 = (laje[0], -0.12)
    assert planta._sem_faces_rentes_a_laje(arestas, viga, -0.16, [laje12]) == arestas
    assert planta._faces_rentes_a_laje(arestas, viga, -0.16, [laje]) == ((((0.0, 0.0), (4.0, 0.0)),),
                                                                       (((4.0, 0.10), (0.0, 0.10)),))
    assert planta._faces_rentes_a_laje(arestas, viga, -0.16, [laje12])[1] == ()
    # VP201 do Ronaldo (invertida, fundo −0,16) ao lado da nervurada L309 de 20 cm (fundo −0,20): a laje desce além do
    # fundo da viga e a face também fica escondida (tracejada no nível 201 do TQS)
    laje20 = (laje[0], -0.20, True)
    assert planta._faces_rentes_a_laje(arestas, viga, -0.16, [laje20])[1] == (((4.0, 0.10), (0.0, 0.10)),)
    # a maciça mais funda (Yara V118 14/30 junto à L107 rebaixada 25 cm, fundo −0,41): o degrau aparece, a face fica
    assert planta._faces_rentes_a_laje(arestas, viga, -0.16, [(laje[0], -0.41, False)]) == (arestas, ())
