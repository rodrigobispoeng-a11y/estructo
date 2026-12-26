"""MF.6: exemplos do livro do CSFM (Kaufmann, Mata-Falcón, Weber, Galkovski, Tran, Kabelac, Konecny, Navratil, Cihal e Komarkova,
*Compatible Stress Field Design of Structural Concrete*, ETH Zurich e IDEA StatiCa, 2020) e um dente Gerber ensaiado, prontos na
calculadora, para calibrar o cálculo com armaduras. Sem Qt.

Cada um tem um caso só, a carga de referência. O fator de carga última vezes ela compara com a carga publicada
(`tests/test_mef_csfm.py`). As cargas e os apoios são chapas de aço, com o apoio no meio da chapa: a peça gira livre.
"""
from __future__ import annotations

from estructo.mef import modelo as mo

POL = {4: 12.7, 5: 15.9, 7: 22.2}                 # bitolas americanas, mm
SO_Z = (False, False, True, False, False, False)
XZ = (True, False, True, False, False, False)
CASO = "Carga de referência"


def _ret(x0, z0, x1, z1):
    return [(x0, 0, z0), (x1, 0, z0), (x1, 0, z1), (x0, 0, z1)]


def _modelo(nome: str, fck: float, ecs: float, espessuras: dict[str, float], armado: mo.ConcretoArmado) -> mo.Modelo:
    """As espessuras com «chapa» no nome são de aço; as outras, de concreto."""
    m = mo.Modelo(nome, mo.PLANO, materiais=[mo.Material("Concreto", ecs, 0.2, 0.0, fck), mo.Material("Aço das chapas", 210000.0, 0.3, 0.0)],
                  secoes=[mo.SecaoBarra("20 × 50", "Concreto")],
                  espessuras=[mo.Espessura(n, "Aço das chapas" if "chapa" in n.lower() else "Concreto", t)
                              for n, t in espessuras.items()], casos=[mo.Caso(CASO)], armado=armado)
    m.combinacoes = [mo.Combinacao("Referência", mo.ELU, {CASO: 1.0})]
    return m


def _chapa(m, x0, x1, z, h, nome="Chapa") -> tuple[float, float]:
    """Chapa de aço sobre a face z (h > 0) ou sob ela (h < 0), partida no meio."""
    xm = (x0 + x1) / 2
    for a, b in ((x0, xm), (xm, x1)):
        m.nova_area(_ret(a, min(z, z + h), b, max(z, z + h)), nome)
    return xm, z + h


def _apoio(m, x0, x1, z, fixo, h=0.05, nome="Chapa") -> None:
    x, y = _chapa(m, x0, x1, z, -h, nome)
    m.ponto(m.ponto_em((x, 0, y))).vinculo = XZ if fixo else SO_Z


def _carga(m, x0, x1, z, P, h=0.05, nome="Chapa") -> None:
    """P (kN) para baixo, uniforme na chapa."""
    x, y = _chapa(m, x0, x1, z, h, nome)
    q = (0.0, 0.0, -P / (x1 - x0))
    pts = [m.ponto_em((v, 0, y)) for v in (x0, x, x1)]
    m.cargas_linha += [mo.CargaLinha(CASO, a, b, q, q) for a, b in zip(pts, pts[1:])]


def _barra(m, x0, z0, x1, z1, phi, n=2, vezes=0, passo=0.0) -> None:
    m.nova_armadura((x0, 0, z0), (x1, 0, z1), phi, n, vezes, (passo, 0.0, 0.0))


def viga_parede_schlaich() -> mo.Modelo:
    """Seção 5.2: viga-parede com abertura de Schlaich, Schäfer e Jennewein (1987). CSFM com barras ancoradas: 3 626 kN; a
    biela e tirante do projeto original, 3 000 kN. Referência: 1 000 kN."""
    m = _modelo("Viga-parede de Schlaich", 25.5, 26000.0, {"e = 40 cm": 0.4, "Chapa": 0.4}, mo.ConcretoArmado(1.5, 1.15, 1.0))
    m.nova_area(_ret(-.25, 0, 7.25, 4.7), "e = 40 cm")
    m.nova_area(_ret(.25, .5, 1.75, 2.0), abertura=True)
    _apoio(m, -.25, .25, 0, True, .1)
    _apoio(m, 6.75, 7.25, 0, False, .1)
    _carga(m, 4.15, 4.85, 4.7, 1000.0, .1)
    for x in (0.40, 0.70, 1.01, 1.30, 1.61):
        _barra(m, x, 2.05, x, 4.65, POL[4])
    for x in (1.80, 1.88, 1.96, 2.05, 2.12, 2.20, 2.29):
        _barra(m, x, 0.04, x, 4.65, POL[5])
    for z in (2.54, 2.46, 2.38, 2.30, 2.22, 2.14, 2.06):
        _barra(m, -0.2, z, 4.25, z, POL[5])
    for z in (1.86, 1.56, 1.26, 0.96, 0.65):
        _barra(m, 1.80, z, 4.25, z, POL[4])
    _barra(m, -0.2, 0.46, 7.2, 0.46, POL[7])
    _barra(m, -0.2, 0.04, 7.2, 0.04, POL[7])
    for z0, zb in ((4.17, 0.32), (3.97, 0.19)):
        xb = -0.2 + (z0 - zb)
        _barra(m, -0.2, z0, xb, zb, POL[7])
        _barra(m, xb, zb, 7.2, zb, POL[7])
    m.malha.tamanho = 0.2
    return m


def viga_t_eurocode() -> mo.Modelo:
    """Seção 5.3: viga T biapoiada de Procházka (2006), vão de 6 m, mesa inteira de 1,81 m, 4 Ø 20 e estribos Ø 10 c/ 20, com
    1,35 · 8,2 + 1,5 · 23,5 = 46,32 kN/m. Momento resistente: 233,0 kN·m no CSFM do livro, 232,5 pela seção e 218,2 na conta
    simplificada, de onde sai a altura útil: 4 · 314 · 434,8 = 546,4 kN; 218,2 = 546,4 · (d − 0,0113) → d = 0,411 m."""
    m = _modelo("Viga T biapoiada", 20.0, 30000.0, {"Alma 20 cm": 0.20, "Mesa 181 cm": 1.81, "Chapa": 0.20},
                mo.ConcretoArmado(1.5, 1.15, 1.0))
    m.nova_area(_ret(0, 0, 6.3, 0.38), "Alma 20 cm")
    m.nova_area(_ret(0, 0.38, 6.3, 0.45), "Mesa 181 cm")
    _apoio(m, .05, .25, 0, True, .03)
    _apoio(m, 6.05, 6.25, 0, False, .03)
    a, b = (m.ponto_em((x, 0, .45)) for x in (0, 6.3))
    m.cargas_linha.append(mo.CargaLinha(CASO, a, b, (0, 0, -46.32), (0, 0, -46.32)))
    _barra(m, .02, .039, 6.28, .039, 20.0, 4)
    _barra(m, .02, .42, 6.28, .42, 10.0, 2)
    _barra(m, .05, .03, .05, .42, 10.0, 2, 31, .2)
    m.malha.tamanho = 0.0634
    return m


def viga_t_ensaiada(estribo: float = 12.0) -> mo.Modelo:
    """Seção 6.2: vigas TA9 (estribos Ø 12), TA10 (Ø 10), TA11 (Ø 8) e TA12 (Ø 6) c/ 11,3 cm de Leonhardt e Walther (1963), com
    duas cargas a 1,25 m dos apoios. Carga total no ensaio: 700, 714, 684 e 540 kN; no CSFM do livro, com a mesa de 67 cm,
    762, 719, 642 e 487 kN (M1, com o modelo de arrancamento, como aqui) e 762, 719, 636 e 531 kN (M4, sem ele). O aço é o das
    barras de flexão (400/536 MPa); o dos estribos tem de 405 a 435 MPa. Referência: 100 kN."""
    nome = {12.0: "TA9", 10.0: "TA10", 8.0: "TA11", 6.0: "TA12"}.get(estribo, f"Ø {estribo:.0f}")
    m = _modelo(f"Viga T ensaiada {nome}", 26.5, 28000.0,
                {"Alma 16 cm": 0.16, "Mesa 67 cm": 0.67, "Chapa": 0.16, "Chapa da mesa": 0.67},
                mo.ConcretoArmado(1.0, 1.0, 1.0, 400.0, 536.0, 0.0222))
    m.nova_area(_ret(-.2, 0, 3.2, .36), "Alma 16 cm")
    m.nova_area(_ret(-.2, .36, 3.2, .44), "Mesa 67 cm")
    _apoio(m, -.08, .08, 0, True, .03)
    _apoio(m, 2.92, 3.08, 0, False, .03)
    for x in (1.25, 1.75):
        _carga(m, x - .08, x + .08, .44, 50.0, .03, "Chapa da mesa")
    for z in (.04, .09):
        _barra(m, -.18, z, 3.18, z, 24.0, 3)
    _barra(m, -.18, .40, 3.18, .40, 10.0, 4)
    _barra(m, -.15, .03, -.15, .415, estribo, 2, 29, .113)
    m.malha.tamanho = 0.08
    return m


# viga: (estribo Ø, ramos, fc, fy, ft, εu do aço dos estribos)
HUBER = {"R500m351": (6.0, 1, 38.0, 569.0, 638.0, 0.031), "R500m352": (4.0, 2, 36.0, 653.0, 712.0, 0.049)}


def viga_pouco_estribo(corpo: str = "R500m351") -> mo.Modelo:
    """Seção 6.4: vigas R500m351 e R500m352 de Huber (2016), 15 × 50 cm, vão de 2,8 m com a carga no meio, 4 Ø 16 e estribos c/ 20
    de um lado, com taxa de 0,09 % e 0,08 %, e c/ 10 do outro. Cortante último no ensaio: 106 e 109 kN; no CSFM do livro, com 10
    elementos na altura, 98 e 103 kN com o arrancamento da barra (M1) e 146 e 137 kN sem o concreto entre fissuras (M3), sempre
    com ruptura dos estribos no primeiro. O modelo tem um aço só, o dos estribos; o das barras de flexão é de 550/594 MPa. As
    barras de cima (2 Ø 10) são hipótese. Referência: 100 kN de carga, 50 kN de cortante."""
    phi, ramos, fc, fy, ft, eu = HUBER[corpo]
    m = _modelo(f"Viga com pouco estribo {corpo}", fc, 32000.0, {"e = 15 cm": 0.15, "Chapa": 0.15},
                mo.ConcretoArmado(1.0, 1.0, 1.0, fy, ft, eu))
    m.nova_area(_ret(-.2, 0, 3.0, .5), "e = 15 cm")
    _apoio(m, -.075, .075, 0, True, .03)
    _apoio(m, 2.725, 2.875, 0, False, .03)
    _carga(m, 1.325, 1.475, .5, 100.0, .03)
    _barra(m, -.18, .04, 2.98, .04, 16.0, 4)
    _barra(m, -.18, .465, 2.98, .465, 10.0, 2)
    _barra(m, 0, .03, 0, .475, phi, ramos, 6, .2)
    _barra(m, 1.4, .03, 1.4, .475, phi, ramos, 14, .1)
    m.malha.tamanho = 0.05
    return m


def dente_gerber() -> mo.Modelo:
    """Dente Gerber 2-DL3 ensaiado na Universidade de Hasselt (viga 35 × 100 cm, dente de 50 cm; armadura horizontal 2 Ø 16,
    suspensão de 301 mm² em Ø 8 e diagonal 3 Ø 16 pelo canto; fc = 51,3 MPa; reação última 524 kN com 32 cm do apoio à
    suspensão). O artigo não dá a posição de cada barra nem a armadura do vão: são hipóteses deste modelo, com aço médio
    580/690 MPa. A reação do dente é metade da carga. Vem sem o modelo de arrancamento, com 576 kN (10 % acima do ensaio); com ele, 636 kN
    (D-2654). Referência: 200 kN de carga, 100 kN no dente."""
    m = _modelo("Dente Gerber", 51.3, 35000.0, {"e = 35 cm": 0.35, "Chapa": 0.35},
                mo.ConcretoArmado(1.0, 1.0, 1.0, 580.0, 690.0, 0.05, arrancamento=False))
    m.nova_area([(-.15, 0, .5), (.25, 0, .5), (.25, 0, 0), (3.75, 0, 0), (3.75, 0, 1), (-.15, 0, 1)], "e = 35 cm")
    _apoio(m, -.1, .1, .5, True, .05)
    _apoio(m, 3.4, 3.6, 0, False, .05)
    _carga(m, 1.55, 1.95, 1, 200.0, .05)
    _barra(m, -.12, .54, 1.35, .54, 16.0, 2)
    for x in (.29, .32, .35):
        _barra(m, x, .03, x, .97, 8.0, 2)
    _barra(m, -.11, .92, .73, .08, 16.0, 3)
    _barra(m, .73, .08, 1.6, .08, 16.0, 3)
    _barra(m, .28, .045, 3.72, .045, 25.0, 6)
    _barra(m, -.12, .96, 3.72, .96, 16.0, 3)
    _barra(m, .50, .03, .50, .97, 12.0, 2, 21, .15)
    m.malha.tamanho = 0.1
    return m


# corpo de prova: (barras do tirante, Ø, segunda camada, ramos Ø 4 por nível, passo dos níveis, placa, fc, fy, fu)
PIER_CAPS = {"S1": (9, 10.0, 0, 4, .075, .130, 31.2, 620.0, 670.0), "S2": (13, 8.0, 0, 6, .058, .145, 35.7, 631.0, 681.0),
             "S3": (13, 8.0, 13, 6, .058, .145, 30.1, 631.0, 681.0), "S4": (13, 8.0, 13, 4, .058, .145, 34.9, 631.0, 681.0),
             "S5": (13, 8.0, 13, 6, .058, .170, 34.1, 631.0, 681.0)}


def consolo_duplo(corpo: str = "S1") -> mo.Modelo:
    """Seção 6.5: consolos duplos em topo de pilar S1 a S5 de Geevar e Menon (2018), ensaiados de cabeça para baixo e assim
    modelados no livro: placas no chão presas nas duas direções e a carga na seção do pilar. Largura de cálculo igual à soma das
    duas placas. Média das quatro reações no ensaio: 556, 767, 859, 902 e 866 kN; no CSFM do livro (M0): 629, 840, 763, 828 e
    1 085 kN. As barras do pilar e a altura da segunda camada não constam do livro: são hipóteses. O aço dos níveis Ø 4 tem
    605 MPa e aqui leva o das barras principais. Este modelo dá 521, 697, 640, 677 e 901 kN: de 16 a 18 % abaixo do livro, que passa
    de 1,1 a 1,2 vezes da compressão fc na área das placas (lb²·fc = 527 kN no S1), limite que aqui se mantém; sobre os
    ensaios, −6 % no S1, −9 % no S2, −25 % no S3 e no S4 e +4 % no S5. Referência: 100 kN por placa, 400 kN no total."""
    n, phi, n2, ramos, passo, placa, fc, fy, fu = PIER_CAPS[corpo]
    m = _modelo(f"Consolo duplo {corpo}", fc, 27000.0, {"Duas placas": 2 * placa, "Chapa": 2 * placa},
                mo.ConcretoArmado(1.0, 1.0, 1.0, fy, fu, 0.05))
    m.nova_area([(0, 0, 0), (1.2, 0, 0), (1.2, 0, .16), (.92, 0, .48), (.92, 0, .98), (.28, 0, .98), (.28, 0, .48), (0, 0, .16)],
                "Duas placas")
    for x in (.144, 1.056):                              # 136 mm da face do pilar ao eixo da placa
        a, b = (m.ponto_em((v, 0, 0)) for v in (x - placa / 2, x + placa / 2))
        m.vinculos_linha.append(mo.VinculoLinha(a, b, XZ))
    _carga(m, .36, .84, .98, 400.0, .05)

    def borda(z):                                         # eixo das barras a 3 cm da face
        return .03 if z <= .16 else .03 + (z - .16) * .28 / .32
    _barra(m, .03, .03, 1.17, .03, phi, n)
    for s in (0, 1):
        def x(v, s=s):
            return 1.2 - v if s else v
        _barra(m, x(.03), .03, x(.03), .16, phi, n)
        _barra(m, x(.03), .16, x(.40), .16 + .37 * .32 / .28, phi, n)
        _barra(m, x(.31), .045, x(.31), .97, 10.0, 5)
    if n2:
        _barra(m, .03, .055, 1.17, .055, phi, n2)
    z = .03 + passo
    while z < .48:
        _barra(m, borda(z), z, 1.2 - borda(z), z, 4.0, ramos)
        z += passo
    m.malha.tamanho = .044                                # ~10 elementos na seção A-A
    return m


EXEMPLOS = (("Viga-parede com abertura (livro do CSFM, 5.2)", viga_parede_schlaich),
            ("Viga T biapoiada (livro do CSFM, 5.3)", viga_t_eurocode),
            ("Viga T ensaiada TA9 (livro do CSFM, 6.2)", viga_t_ensaiada),
            ("Viga ensaiada com pouco estribo R500m351 (livro do CSFM, 6.4)", viga_pouco_estribo),
            ("Consolo duplo ensaiado S1 (livro do CSFM, 6.5)", consolo_duplo),
            ("Dente Gerber ensaiado", dente_gerber))
