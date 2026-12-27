"""O gabarito do corte da ponta do tubo, em tamanho real (MET.34c): a volta do tubo aberta no papel, para enrolar por fora dele e riscar. Sem Qt.

Vale para qualquer ponta fora do esquadro: a boca de lobo (MET.34b) e o corte inclinado. O papel se lê com o texto para fora e a curva virada
para a ponta do tubo. A borda de baixo é reta: com o papel enrolado ela fecha sobre si mesma, e o gabarito está no esquadro. A emenda do papel
fica embaixo da peça, e a linha do meio é a de cima, como no desenho dela.

O tubo retangular tem os cantos arredondados, com raio que varia com o fabricante: a faixa de cada face sai separada, para se pôr pelo meio.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.aco import cnc_dxf
from estructo.modelo import perfis_metalicos as pf

VOLTA = 96                       # pontos da volta do tubo redondo
PASSO_DA_FACE = 5.0              # mm entre os pontos da face plana
CORPO = 40.0                     # mm de papel entre a parte mais funda da curva e a borda reta, no mínimo
ENTRE_FACES = 10.0               # mm entre as faixas do tubo retangular
RETO = 0.05                      # mm: menos do que isto é corte no esquadro
CIMA, FRENTE, BAIXO, TRAS = "em cima", "frente", "embaixo", "trás"
PONTAS = ("ponta esquerda", "ponta direita")


@dataclass(frozen=True)
class Faixa:
    """Um pedaço de papel. Os pontos da curva vão da esquerda para a direita, em mm, com a borda reta em y = 0."""
    curva: tuple
    geratrizes: tuple            # (x, altura da curva nela, nome)

    @property
    def x0(self) -> float:
        return self.curva[0][0]

    @property
    def x1(self) -> float:
        return self.curva[-1][0]


@dataclass(frozen=True)
class Gabarito:
    ponta: int                   # 0: a do começo da peça, à esquerda no desenho; 1: a do fim
    altura: float                # mm da borda reta à geratriz mais comprida
    faixas: tuple[Faixa, ...]

    @property
    def largura(self) -> float:
        return self.faixas[-1].x1

    @property
    def nome(self) -> str:
        return PONTAS[self.ponta]


def _mao(c) -> float:
    """1 quando os eixos (s, u, v) da peça são de mão direita."""
    _o, a, b, d = c.origem
    v = sum(a[i] * (b[(i + 1) % 3] * d[(i + 2) % 3] - b[(i + 2) % 3] * d[(i + 1) % 3]) for i in range(3))
    return 1.0 if v > 0 else -1.0


def _faixa(c, k: int, pontos, meios, base: float) -> tuple[list, list]:
    """(curva, geratrizes) de [(x, u, v)], com y contado da seção `base` para a ponta."""
    fora = 1.0 if k else -1.0

    def y(u, v):
        return fora * (c.s_na_ponta(k, u, v) - base)
    return [(x, y(u, v)) for x, u, v in pontos], [(x, y(u, v), nome) for x, u, v, nome in meios]


def do_conjunto(c) -> list[Gabarito]:
    """Os gabaritos das pontas da peça cortadas fora do esquadro; vazio se ela não é tubo ou só tem cortes retos."""
    p = pf.catalogo().get(getattr(c, "perfil", ""))
    if p is None or p.forma not in ("TC", "TR") or not (any(getattr(c, "bocas", ())) or any(getattr(c, "pontas", ()))):
        return []
    saida = []
    for k in (0, 1):
        if not (c.bocas and c.bocas[k] or c.pontas and c.pontas[k]):
            continue
        # x do papel visto por fora, com a ponta para cima: da geratriz de cima, o lado para que ele cresce
        lado = (1.0 if k else -1.0) * _mao(c)
        base = (c.s0, c.s1)[k]
        esquerda, direita = (TRAS, FRENTE) if lado > 0 else (FRENTE, TRAS)            # a frente, no desenho da peça, é a face de u negativo
        if p.forma == "TC":
            r = p.b / 2

            def em(graus, r=r, lado=lado):                   # 0: em cima; cresce para a direita do papel
                a = math.radians(graus)
                return r * math.radians(graus + 180.0), -lado * r * math.sin(a), r * math.cos(a)
            faixas = [_faixa(c, k, [em(-180.0 + 360.0 * i / VOLTA) for i in range(VOLTA + 1)], [(*em(g), n) for g, n in ((-90.0, esquerda), (0.0, CIMA), (90.0, direita))], base)]
        else:
            faixas, x = [], 0.0
            # as faces na ordem em que o papel as encontra: a da esquerda, a de cima, a da direita, a de baixo
            for normal, tangente, nome in (((lado, 0.0), (0.0, 1.0), esquerda), ((0.0, 1.0), (-lado, 0.0), CIMA),
                                           ((-lado, 0.0), (0.0, -1.0), direita), ((0.0, -1.0), (lado, 0.0), BAIXO)):
                largura, alto = (p.h, p.b) if normal[0] else (p.b, p.h)
                n = max(2, 2 * math.ceil(largura / PASSO_DA_FACE / 2))
                pontos = [(x + largura * i / n, *(alto / 2 * a + largura * (i / n - 0.5) * t for a, t in zip(normal, tangente))) for i in range(n + 1)]
                faixas.append(_faixa(c, k, pontos, [(*pontos[n // 2], nome)], base))
                x += largura + ENTRE_FACES
        ys = [y for curva, _g in faixas for _x, y in curva]
        if max(ys) - min(ys) < RETO:
            continue
        altura = 10.0 * math.ceil((max(ys) - min(ys) + CORPO) / 10.0)
        sobe = altura - max(ys)
        saida.append(Gabarito(k, altura, tuple(Faixa(tuple((x, y + sobe) for x, y in curva), tuple((x, y + sobe, n) for x, y, n in g)) for curva, g in faixas)))
    return saida


def exportar_dxf(marca: str, descricao: str, quantidade: int, gabaritos, caminho) -> None:
    """Em mm, 1:1, nas camadas do DXF das chapas: o contorno do papel em `CUT`, as geratrizes em `SCRIBE` e os textos em `TEXT`."""
    import ezdxf
    from ezdxf import units
    doc = ezdxf.new("R2010")
    doc.units = units.MM
    ms = doc.modelspace()
    for nome in (cnc_dxf.CORTE, cnc_dxf.GRAVACAO, cnc_dxf.TEXTO):
        doc.layers.add(nome, color=cnc_dxf.CORES[nome])
    h, y0 = cnc_dxf.ALTURA_DO_TEXTO / 2, 0.0

    def texto(t: str, x: float, y: float, giro: float = 0.0) -> None:
        ms.add_text(t, height=h, rotation=giro, dxfattribs={"layer": cnc_dxf.TEXTO, "insert": (x, y)})
    for g in gabaritos:
        for f in g.faixas:
            ms.add_lwpolyline([(f.x0, y0), *((x, y0 + y) for x, y in f.curva), (f.x1, y0)], close=True, dxfattribs={"layer": cnc_dxf.CORTE})
            for x, y, nome in f.geratrizes:
                ms.add_line((x, y0), (x, y0 + y), dxfattribs={"layer": cnc_dxf.GRAVACAO})
                texto(nome, x - 0.4 * h, y0 + 3.0, 90.0)
        linhas = (f"{marca}: {g.nome}", f"{descricao}, {quantidade} pç", f"Da borda reta à ponta: {g.altura:.0f} mm")
        for k, t in enumerate(linhas):
            texto(t, 0.0, y0 - 2.0 * h * (k + 1))
        y0 -= 2.0 * h * (len(linhas) + 2) + max((h.altura for h in gabaritos), default=0.0)
    doc.saveas(caminho)
