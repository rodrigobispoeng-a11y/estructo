"""P.12b4: punção isolada da calculadora (Ferramentas › Calculadora › Punção), fora do modelo. Sem Qt.

A calculadora não tem cálculo próprio: monta a `calcpunc.calculo.Entrada` com os dados digitados e roda o motor do
CalcPunc trazido no P.6d1 (`calculo.calcular` e `detalhamento.detalhar`), o mesmo da punção do pilar sob laje lisa do
modelo. O resultado sai num `do_modelo.PuncaoPilar`, então o desenho é o mesmo do detalhe do modelo
(`aplicacoes.puncao_desenho.documento`). Nada entra no projeto.

Unidades internas na entrada: m (pilar, laje, cobrimento, d), MPa (fck), mm (bitolas), kN e kN·m (esforços), % (ρ).
Os esforços são CARACTERÍSTICOS, como no CalcPunc, e o γf é o da entrada (padrão 1,4, NBR 8681; 1,0 quando os valores
já são de cálculo). Convenção dos momentos a do CalcPunc: `m_dir_x` = F·ex (desloca a reação ao longo de x; o «Myk»
do app) e `m_dir_y` = F·ey (o «Mxk»); no pilar de borda ou canto, positivo quando a resultante vai para dentro da laje
(19.5.2.3). A conversão kN → tf pelo fator 10 do próprio app (`Criterios.kn_por_tf`) é exata na ida e na volta.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.puncao import do_modelo as dm
from estructo.puncao.calcpunc import calculo as calc
from estructo.puncao.calcpunc import detalhamento as dt
from estructo.puncao.calcpunc import geometria as geo
from estructo.puncao.calcpunc import parametros as pm

POSICOES = tuple(pm.POSICOES)
ARMADURAS = tuple(dm.ARMADURAS)
PILAR = "calculadora"
# P.12b8: lado para onde se volta a boca do U ou a mesa do T (N = +y, S = −y, L = +x, O = −x)
LADOS = ("N", "S", "L", "O")


def secao_u_t(forma: str, b: float, h: float, esp_alma: float, esp_abas: float, lado: str = "N") -> list:
    """P.12b8: vértices (m, anti-horários) da seção em U ou em T com a caixa envolvente b (em x) × h (em y). A seção é a
    do modelador (`geometria.solidos.poligono_abas`: U com a alma embaixo e as abas de espessura `esp_abas` subindo
    nas pontas, boca em cima; T com a mesa de espessura `esp_abas` em cima e a alma de espessura `esp_alma` centrada),
    girada de 0°, 180° ou ±90° para a boca ou a mesa ficar no `lado` pedido."""
    from estructo.geometria.solidos import poligono_abas
    deitado = lado in ("L", "O")
    lx, ly = (h, b) if deitado else (b, h)                # dimensões antes do giro (boca/mesa para cima)
    abas = ([(lx, esp_abas), (ly, esp_alma)] if forma == "T" else
            [(lx, esp_alma), (ly, esp_abas), (ly, esp_abas)])
    pts, _, _ = poligono_abas("Em " + forma, abas)
    giro = {"N": lambda x, y: (x, y), "S": lambda x, y: (lx - x, ly - y),
            "L": lambda x, y: (y, lx - x), "O": lambda x, y: (ly - y, x)}[lado]   # L: −90° (cima → +x); O: +90°
    return [tuple(round(c, 12) + 0.0 for c in giro(x, y)) for x, y in pts]


@dataclass
class CarregamentoPuncao:
    nome: str = "C1"
    f: float = 500.0          # kN, característico (compressão)
    m_dir_x: float = 0.0      # kN·m, F·ex
    m_dir_y: float = 0.0      # kN·m, F·ey


@dataclass
class DadosPuncaoIsolada:
    nome: str = "P1"
    b: float = 0.40                       # m, pilar ao longo de x
    h: float = 0.40                       # m, pilar ao longo de y
    diametro: float | None = None         # m; preenchido = circular (aqui só interno: sem o contorno da laje, D-2738)
    posicao: str = "interno"              # chave de `parametros.POSICOES`
    # P.12b6: pilar em L (D29 a D37 do CalcPunc): b e h são as dimensões totais; tx a aba vertical (medida em x), ty a
    # horizontal (medida em y), orientação = quadrante da reentrância (NE, NO, SO, SE); None = retangular
    tx: float | None = None               # m
    ty: float | None = None               # m
    orientacao: str = "NE"
    # P.12b8: pilar em U ou em T (D-493, polígono circunscrito): b e h são a caixa envolvente; esp_alma a espessura da
    # alma, esp_abas a das abas do U (as duas iguais) ou a da mesa do T; lado = para onde se volta a boca do U ou a mesa
    # do T (N, S, L, O); None = retangular, circular ou L
    forma: str | None = None
    esp_alma: float = 0.20                # m
    esp_abas: float = 0.20                # m
    lado: str = "N"
    # P.12b6: aberturas retangulares na laje (xc, yc, largura em x, altura em y), m, no sistema do CalcPunc (origem no
    # centroide da seção do pilar)
    furos: list[tuple[float, float, float, float]] = field(default_factory=list)
    h_laje: float = 0.20                  # m
    cobrimento: float = 0.025             # m
    fck: float = 30.0                     # MPa
    rho_x: float = 0.50                   # %, armadura de flexão (negativa) que atravessa o contorno
    rho_y: float = 0.50                   # %
    phi_flexao: float = 12.5              # mm, bitola do negativo (para d, regra do CalcPunc)
    dx: float | None = None               # m; None = pela regra do CalcPunc (`do_modelo.alturas_uteis`)
    dy: float | None = None               # m
    armadura: str = ARMADURAS[0]          # "Estribos fechados", "Pente" ou "Conectores tipo stud"
    phi: float = 8.0                      # mm, bitola da armadura de punção
    pos_phi: float | None = None          # mm, armadura positiva (inferior) da laje, as duas direções; None = não informada
    pos_s: float | None = None            # m, espaçamento dela (colapso progressivo, 19.5.4)
    gama_f: float = 1.4                   # NBR 8681
    fyk: float = 500.0                    # MPa
    carregamentos: list[CarregamentoPuncao] = field(default_factory=lambda: [CarregamentoPuncao()])

    def validar(self) -> None:
        for nome in ("h_laje", "cobrimento", "fck", "phi_flexao", "phi", "gama_f", "fyk"):
            if not getattr(self, nome) > 0:
                raise ValueError(f"{nome} deve ser positivo")
        if self.diametro is None and not (self.b > 0 and self.h > 0):
            raise ValueError("as dimensões do pilar devem ser positivas")
        if self.diametro is not None and not self.diametro > 0:
            raise ValueError("o diâmetro do pilar deve ser positivo")
        if self.posicao not in pm.POSICOES:
            raise ValueError(f"posição {self.posicao!r} desconhecida")
        if self.diametro is not None and self.posicao != "interno":
            raise ValueError("pilar circular só interno no CalcPunc")
        if (self.tx is None) != (self.ty is None):
            raise ValueError("pilar em L: informe as duas abas (tx e ty)")
        if self.tx is not None:
            if self.diametro is not None:
                raise ValueError("pilar em L não pode ser circular")
            if not (0 < self.tx < self.b and 0 < self.ty < self.h):
                raise ValueError("pilar em L: as abas precisam ser menores que as dimensões totais (0 < tx < b, "
                                 "0 < ty < h)")
            if self.orientacao not in geo.ORIENTACOES:
                raise ValueError(f"orientação {self.orientacao!r} desconhecida")
        if self.forma is not None:
            if self.forma not in ("U", "T"):
                raise ValueError(f"forma {self.forma!r} desconhecida (U ou T)")
            if self.diametro is not None or self.tx is not None:
                raise ValueError(f"pilar em {self.forma} não pode ser também circular ou em L")
            if self.lado not in LADOS:
                raise ValueError(f"lado {self.lado!r} desconhecido (N, S, L ou O)")
            # medidas antes do giro: largura (onde ficam a alma do U ou a mesa do T) e altura
            larg, alt = (self.h, self.b) if self.lado in ("L", "O") else (self.b, self.h)
            if not (self.esp_alma > 0 and self.esp_abas > 0):
                raise ValueError("as espessuras da alma e das abas (ou da mesa) devem ser positivas")
            if self.forma == "U" and not (self.esp_alma < alt and 2 * self.esp_abas < larg):
                raise ValueError("pilar em U: a alma precisa ser mais fina que a altura do U e as duas abas juntas "
                                 "mais finas que a largura dele")
            if self.forma == "T" and not (self.esp_abas < alt and self.esp_alma < larg):
                raise ValueError("pilar em T: a mesa precisa ser mais fina que a altura do T e a alma mais fina que "
                                 "a largura da mesa")
        if any(not (f[2] > 0 and f[3] > 0) for f in self.furos):
            raise ValueError("abertura com largura e altura positivas")
        if self.armadura not in dm.ARMADURAS:
            raise ValueError(f"armadura {self.armadura!r} desconhecida")
        if self.phi not in pm.BITOLAS_MM:
            raise ValueError(f"bitola de punção {self.phi:g} mm fora da lista do CalcPunc")
        if self.rho_x <= 0 or self.rho_y <= 0:
            raise ValueError("informe a taxa ρ da armadura de flexão nas duas direções")
        if (self.pos_phi is None) != (self.pos_s is None):
            raise ValueError("informe a bitola e o espaçamento da armadura positiva, ou nenhum dos dois")
        if self.pos_phi is not None and (self.pos_phi not in pm.BITOLAS_MM or not self.pos_s > 0):
            raise ValueError("armadura positiva: bitola da lista do CalcPunc e espaçamento positivo")
        if not self.carregamentos:
            raise ValueError("informe ao menos um carregamento")
        if any(c.f <= 0 for c in self.carregamentos):
            raise ValueError("a força no pilar (F) deve ser positiva (compressão)")
        dx, dy = self.alturas_uteis()
        if min(dx, dy) <= 0 or max(dx, dy) >= self.h_laje:
            raise ValueError("altura útil fora da laje (confira h, cobrimento e bitolas)")

    def alturas_uteis(self) -> tuple[float, float]:
        """(dx, dy) em m: os informados ou a regra do CalcPunc (camada externa em x; estribo entre a face e as barras)."""
        if self.dx is not None and self.dy is not None:
            return float(self.dx), float(self.dy)
        tipo, _estilo = dm.ARMADURAS[self.armadura]
        dx, dy = dm.alturas_uteis(self.h_laje * 100.0, self.cobrimento * 100.0, self.phi_flexao,
                                  self.phi if tipo == pm.ESTRIBO else None)
        return (dx / 100.0 if self.dx is None else float(self.dx), dy / 100.0 if self.dy is None else float(self.dy))


def entrada(d: DadosPuncaoIsolada) -> calc.Entrada:
    """A `Entrada` do CalcPunc (cm, tf, tf·m). ValueError com o motivo."""
    d.validar()
    tipo, estilo = dm.ARMADURAS[d.armadura]
    if d.diametro is not None:
        pilar = calc.Pilar(d.nome or "P1", 100.0 * d.diametro, 100.0 * d.diametro, diametro=100.0 * d.diametro,
                           posicao=d.posicao)
    elif d.forma is not None:                     # P.12b8: U e T pela SecaoPoligonal (D-493), cm, qualquer origem
        sec = tuple((round(100.0 * x, 6), round(100.0 * y, 6))
                    for x, y in secao_u_t(d.forma, d.b, d.h, d.esp_alma, d.esp_abas, d.lado))
        pilar = calc.Pilar(d.nome or "P1", 100.0 * d.b, 100.0 * d.h, None, d.posicao, secao=sec, forma=d.forma)
    elif d.tx is not None:
        pilar = calc.Pilar(d.nome or "P1", 100.0 * d.b, 100.0 * d.h, posicao=d.posicao, tx=100.0 * d.tx,
                           ty=100.0 * d.ty, orientacao=d.orientacao)
    else:
        pilar = calc.Pilar(d.nome or "P1", 100.0 * d.b, 100.0 * d.h, posicao=d.posicao)
    dx, dy = d.alturas_uteis()
    crit = pm.Criterios(kn_por_tf=dm.KN_POR_TF, gama_f=float(d.gama_f), fyk=float(d.fyk), rho_das_barras=False,
                        detalhe_estribo=estilo)
    laje = calc.Laje(h=100.0 * d.h_laje, dx=100.0 * dx, dy=100.0 * dy, fck=float(d.fck), rho_x=float(d.rho_x),
                     rho_y=float(d.rho_y), cobrimento=100.0 * d.cobrimento)
    if d.pos_phi is not None:                     # a mesma malha nas duas direções (19.5.4, barras que cruzam as faces)
        laje.pos_x = calc.Barras(float(d.pos_phi), 100.0 * float(d.pos_s))
        laje.pos_y = calc.Barras(float(d.pos_phi), 100.0 * float(d.pos_s))
    kn = dm.KN_POR_TF
    cargas = [calc.Carregamento(c.nome or f"C{i + 1}", c.f / kn, c.m_dir_y / kn, c.m_dir_x / kn)
              for i, c in enumerate(d.carregamentos)]
    furos = [geo.Furo(100.0 * x, 100.0 * y, 100.0 * a, 100.0 * b) for x, y, a, b in d.furos]
    return calc.Entrada(pilar, laje, cargas, calc.ArmaduraPuncao(tipo, float(d.phi)), furos, crit)


def calcular(d: DadosPuncaoIsolada) -> dm.PuncaoPilar:
    """Calcula e detalha pelo CalcPunc; o resultado no mesmo formato da punção do modelo (para o desenho)."""
    e = entrada(d)
    pp = dm.PuncaoPilar(PILAR, e.pilar.nome, "", "", d.posicao, (0.0, 0.0), e, [])
    pp.resultado = calc.calcular(e)
    pp.detalhamento = dt.detalhar(pp.resultado)
    return pp


def contorno_da_secao(d: DadosPuncaoIsolada) -> list[tuple[float, float]]:
    """P.12b8: a seção do pilar em m, com a origem no centroide (o sistema do CalcPunc, o das aberturas), para o croqui
    da tela: retângulo, círculo (48 lados), L, U ou T. ValueError se os dados não fecham uma seção."""
    d.validar()
    if d.diametro is not None:
        r = d.diametro / 2.0
        return [(r * math.cos(2 * math.pi * k / 48), r * math.sin(2 * math.pi * k / 48)) for k in range(48)]
    p = entrada(d).pilar
    if p.com_reentrancia:
        return [(x / 100.0, y / 100.0) for x, y in p.secao_l.vertices]
    return [(-d.b / 2, -d.h / 2), (d.b / 2, -d.h / 2), (d.b / 2, d.h / 2), (-d.b / 2, d.h / 2)]
