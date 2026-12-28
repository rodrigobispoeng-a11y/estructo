"""O gabarito do corte da ponta do tubo, em tamanho real (MET.34c): a volta do tubo aberta no papel, para enrolar por fora dele e riscar. Sem Qt.

Vale para qualquer ponta fora do esquadro: a boca de lobo (MET.34b) e o corte inclinado. O papel se lê com o texto para fora e a curva virada
para a ponta do tubo. A borda de baixo é reta: com o papel enrolado ela fecha sobre si mesma, e o gabarito está no esquadro. A emenda do papel
fica embaixo da peça, e a linha do meio é a de cima, como no desenho dela. No tubo de conjunto soldado (MET.34d) os lados e as pontas têm o nome
da direção do desenho do conjunto para que estão virados, e a nota diz de que lado fica a emenda.

O tubo retangular tem os cantos arredondados, com raio que varia com o fabricante: a faixa de cada face sai separada, para se pôr pelo meio.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import permutations

from estructo.aco import cnc_dxf
from estructo.modelo import perfis_metalicos as pf

VOLTA = 96                       # pontos da volta do tubo redondo
PASSO_DA_FACE = 5.0              # mm entre os pontos da face plana
CORPO = 40.0                     # mm de papel entre a parte mais funda da curva e a borda reta, no mínimo
ENTRE_FACES = 10.0               # mm entre as faixas do tubo retangular
RETO = 0.05                      # mm: menos do que isto é corte no esquadro
CIMA, FRENTE, BAIXO, TRAS = "em cima", "frente", "embaixo", "trás"
PONTAS = ("ponta esquerda", "ponta direita")
# no desenho da peça, para o lado negativo e o positivo de s, u e v
LADOS = (("à esquerda", "à direita"), (FRENTE, TRAS), (BAIXO, CIMA))
AS_PONTAS = (PONTAS, ("ponta da frente", "ponta de trás"), ("ponta de baixo", "ponta de cima"))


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
    nome: str = PONTAS[0]
    emenda: str = BAIXO          # o lado do tubo em que o papel redondo se encontra

    @property
    def largura(self) -> float:
        return self.faixas[-1].x1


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


def _nomes(c, eixos) -> tuple[tuple, tuple, tuple]:
    """(pontas, lados de u, lados de v), do negativo ao positivo de cada eixo do tubo, no desenho de eixos `eixos` (os do próprio tubo, sem eles)."""
    def do_lado(nomes, k: int, sinal: float) -> tuple:
        return nomes[k] if sinal > 0 else nomes[k][::-1]
    if eixos is None:
        return PONTAS, LADOS[1], LADOS[2]
    m = [[sum(float(a[i]) * float(eixos[i][k]) for i in range(3)) for k in range(3)] for a in c.origem[1:]]
    # o tubo inclinado no desenho: cada eixo dele fica com uma direção só
    s, u, v = max(permutations(range(3)), key=lambda p: sum(round(abs(m[i][k]), 6) for i, k in enumerate(p)))
    return do_lado(AS_PONTAS, s, m[0][s]), do_lado(LADOS, u, m[1][u]), do_lado(LADOS, v, m[2][v])


def da_marca(m) -> list[tuple[str, object, list[Gabarito]]]:
    """[(marca da peça simples, o perfil dela, gabaritos)] de cada tubo da marca da fabricação que tem ponta fora do esquadro."""
    x = m.peca
    if not hasattr(x, "geometria"):
        feitos = do_conjunto(x)
        return [(m.marca, None, feitos)] if feitos else []
    return [(marca_do_perfil(m.marca, k, parte), p, feitos) for k, (parte, p) in enumerate(x.geometria.perfis, 1)
            if (feitos := x.geometria.gabaritos.get(id(parte)))]


def marca_do_perfil(marca: str, k: int, parte) -> str:
    """A do perfil número `k` (de 1) do conjunto `marca`: a do principal é a do conjunto."""
    return parte.marca or (marca if k == 1 else f"{marca}-P{k}")


def do_conjunto(c, eixos=None) -> list[Gabarito]:
    """Os gabaritos das pontas da peça cortadas fora do esquadro; vazio se ela não é tubo ou só tem cortes retos. `eixos`: a matriz dos eixos
    (s, u, v) do desenho do conjunto em que o tubo aparece."""
    p = pf.catalogo().get(getattr(c, "perfil", ""))
    if p is None or p.forma not in ("TC", "TR") or not (any(getattr(c, "bocas", ())) or any(getattr(c, "pontas", ()))):
        return []
    saida, (pontas, de_u, (embaixo, em_cima)) = [], _nomes(c, eixos)
    for k in (0, 1):
        if not (c.bocas and c.bocas[k] or c.pontas and c.pontas[k]):
            continue
        # x do papel visto por fora, com a ponta para cima: da geratriz de cima, o lado para que ele cresce
        lado = (1.0 if k else -1.0) * _mao(c)
        base = (c.s0, c.s1)[k]
        esquerda, direita = de_u[::-1] if lado > 0 else de_u                         # a frente, no desenho da peça, é a face de u negativo
        if p.forma == "TC":
            r = p.b / 2

            def em(graus, r=r, lado=lado):                   # 0: em cima; cresce para a direita do papel
                a = math.radians(graus)
                return r * math.radians(graus + 180.0), -lado * r * math.sin(a), r * math.cos(a)
            faixas = [_faixa(c, k, [em(-180.0 + 360.0 * i / VOLTA) for i in range(VOLTA + 1)], [(*em(g), n) for g, n in ((-90.0, esquerda), (0.0, em_cima), (90.0, direita))], base)]
        else:
            faixas, x = [], 0.0
            # as faces na ordem em que o papel as encontra: a da esquerda, a de cima, a da direita, a de baixo
            for normal, tangente, nome in (((lado, 0.0), (0.0, 1.0), esquerda), ((0.0, 1.0), (-lado, 0.0), em_cima),
                                           ((-lado, 0.0), (0.0, -1.0), direita), ((0.0, -1.0), (lado, 0.0), embaixo)):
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
        saida.append(Gabarito(k, altura, tuple(Faixa(tuple((x, y + sobe) for x, y in curva), tuple((x, y + sobe, n) for x, y, n in g)) for curva, g in faixas), pontas[k], embaixo))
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
