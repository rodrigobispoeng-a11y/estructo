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
