"""RS.1: modelos prontos de reservatório (pedido do Eng. Rodrigo, 23/12/2026: «templates pré-definidos de reservatórios,
com uma ou duas células, etc.»). Sem Qt e sem cálculo.

`DadosReservatorio` são as medidas de um reservatório retangular de nx × ny células; a mesma classe serve à calculadora,
ao «Lançar no modelador» e à volta (`dados_do_modelo`). `gerar` devolve as paredes, a laje de fundo e a `Piscina` (uso
«Reservatório») prontas para os comandos de domínio.

Nomes como nas pranchas de reservatório: PAR.1 em cima, PAR.2 embaixo, depois as verticais da esquerda para a direita
(PAR.3, PAR.4, ...) e, com duas fileiras de células, as divisórias horizontais por último.

Níveis: a cota da planta é o terreno (enterrado, semienterrado e apoiado) ou o piso em que o fundo fica (suspenso).
Unidades: m, kPa, kN/m³, MPa.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field, replace

from estructo.modelo.elementos import Laje
from estructo.modelo.piscinas import SITUACOES, Parede, Piscina, proximo_nome, situacao


@dataclass
class DadosReservatorio:
    nome: str = "RES1"
    situacao: str = "Enterrado"
    vaos_x: list[float] = field(default_factory=lambda: [3.0])     # m: comprimento interno de cada coluna de células
    vaos_y: list[float] = field(default_factory=lambda: [3.0])     # m: largura interna de cada fileira
    altura: float = 2.50               # m: total, da face inferior do fundo ao topo das paredes
    parede: float = 0.20               # m
    fundo: float = 0.20
    tampa: float = 0.12                # 0 = sem tampa
    defasagem_tampa: float = 0.05      # m: borda saliente acima da tampa
    misula: float = 0.20
    folga_agua: float = 0.15           # m: da face inferior da tampa ao nível d'água
    aba: float = 0.0                   # m: fundo além da face externa das paredes
    abertura: float = 0.60             # m: lado da abertura de inspeção de cada célula; 0 = sem abertura
    abertura_dist: float = 1.00        # m: do canto interno ao centro da abertura
    enterrado: float = 1.25            # m: só no semienterrado, parte da altura abaixo do terreno
    sobrecarga_tampa: float = 5.0
    sobrecarga_fundo: float = 10.0
    fck: float = 30.0
    tensao_admissivel: float = 150.0
    kv: float = 10000.0                # kN/m³
    gama: float = 20.0
    phi: float = math.radians(30.0)    # K0 = 0,50
    sobrecarga_terreno: float = 5.0
    profundidade_lencol: float | None = None    # m abaixo do terreno; None = sem lençol

    @property
    def lamina(self) -> float:
        """Altura d'água (m), do topo do fundo ao extravasor."""
        teto = self.altura - self.defasagem_tampa - self.tampa if self.tampa > 0 else self.altura
        return teto - self.fundo - self.folga_agua

    @property
    def volumes(self) -> list[float]:
        """Volume útil de cada célula (m³), de baixo para cima e da esquerda para a direita, sem descontar as mísulas."""
        return [bx * by * max(0.0, self.lamina) for by in self.vaos_y for bx in self.vaos_x]

    @property
    def volume(self) -> float:
        return sum(self.volumes)

    @property
    def comprimento(self) -> float:
        """Medida externa em x (m)."""
        return sum(self.vaos_x) + self.parede * (len(self.vaos_x) + 1)

    @property
    def largura(self) -> float:
        return sum(self.vaos_y) + self.parede * (len(self.vaos_y) + 1)

    def erros(self) -> list[str]:
        out = []
        if self.situacao not in SITUACOES:
            out.append(f"Situação desconhecida: {self.situacao}.")
        if not self.vaos_x or not self.vaos_y or min(*self.vaos_x, *self.vaos_y, 1.0) <= 0:
            out.append("As medidas internas das células devem ser positivas.")
        if min(self.parede, self.fundo) <= 0 or self.tampa < 0:
            out.append("As espessuras devem ser positivas.")
        if self.lamina <= 0.05:
            out.append("A altura total não deixa lâmina d'água: aumentar a altura ou reduzir a folga.")
        if self.tampa > 0 and self.abertura > 0:
            for b in (min(self.vaos_x or [0]), min(self.vaos_y or [0])):
                if self.abertura_dist - self.abertura / 2 < 0 or self.abertura_dist + self.abertura / 2 > b:
                    out.append("A abertura de inspeção não cabe na menor célula: rever o lado ou a distância ao canto.")
                    break
        if self.situacao == "Semienterrado" and not self.fundo < self.enterrado < self.altura:
            out.append("Semienterrado: a parte abaixo do terreno fica entre a espessura do fundo e a altura total.")
        return out


def _modelo(nome, situacao, vx, vy, **k) -> tuple[str, DadosReservatorio]:
    return nome, DadosReservatorio(situacao=situacao, vaos_x=list(vx), vaos_y=list(vy), **k)


_CELULAS = (("1 célula", (3.0,), (3.0,)), ("2 células", (3.0, 3.0), (3.6,)), ("3 células", (3.0, 3.0, 3.0), (3.6,)),
            ("4 células (2 × 2)", (3.0, 3.0), (3.0, 3.0)))
_POR_SITUACAO = {
    "Enterrado": {"tampa": 0.15, "defasagem_tampa": 0.0, "altura": 2.65, "aba": 0.0},
    "Semienterrado": {"altura": 2.50, "enterrado": 1.25, "tampa": 0.12},
    "Apoiado": {"altura": 2.50, "tampa": 0.12},
    "Suspenso": {"altura": 2.20, "tampa": 0.12},
}
MODELOS: dict[str, DadosReservatorio] = dict(
    _modelo(f"{sit}, {nome}", sit, vx, vy, **extra)
    for sit, extra in _POR_SITUACAO.items() for nome, vx, vy in _CELULAS)
MODELOS["Apoiado, 2 células desiguais"] = DadosReservatorio(situacao="Apoiado", vaos_x=[3.0, 4.4], vaos_y=[3.6], tampa=0.12)


def modelo(nome: str) -> DadosReservatorio:
    """Cópia do modelo pronto, para editar sem mexer no catálogo."""
    d = MODELOS[nome]
    return replace(d, vaos_x=list(d.vaos_x), vaos_y=list(d.vaos_y))


def _eixos(vaos, t: float, inicio: float) -> list[float]:
    """Linhas médias das paredes ao longo de uma direção, da face externa em `inicio`."""
    c = [inicio + t / 2]
    for b in vaos:
        c.append(c[-1] + b + t)
    return c


@dataclass
class ElementosReservatorio:
    paredes: list[Parede]
    laje: Laje
    piscina: Piscina


def _niveis(d: DadosReservatorio) -> tuple[float, float, bool]:
    """(dfs das paredes, desnível do terreno, elevada): a cota da planta é o terreno ou, no suspenso, o topo do fundo."""
    if d.situacao == "Enterrado":
        return 0.0, 0.0, False
    if d.situacao == "Semienterrado":
        return -(d.altura - d.enterrado), 0.0, False
    return -(d.altura - d.fundo), 0.0, d.situacao == "Suspenso"


def gerar(d: DadosReservatorio, pavimento, origem: tuple[float, float] = (0.0, 0.0)) -> ElementosReservatorio:
    """Os elementos do reservatório, com o canto externo inferior esquerdo em `origem`. ValueError com o motivo."""
    if d.erros():
        raise ValueError(" ".join(d.erros()))
    t = d.parede
    x0, y0 = origem
    xs, ys = _eixos(d.vaos_x, t, x0), _eixos(d.vaos_y, t, y0)
    dfs, terreno, elevada = _niveis(d)
    linhas = [((xs[0], ys[-1]), (xs[-1], ys[-1])), ((xs[0], ys[0]), (xs[-1], ys[0]))]
    linhas += [((x, ys[0]), (x, ys[-1])) for x in xs]
    linhas += [((xs[0], y), (xs[-1], y)) for y in ys[1:-1]]
    paredes = []
    usados = {p.nome for p in getattr(pavimento, "paredes", [])}
    # a numeração segue a das paredes já lançadas no pavimento: o 2.º reservatório começa depois do último
    base = max((int(n[4:]) for n in usados if n.startswith("PAR.") and n[4:].isdigit()), default=0)
    for k, (a, b) in enumerate(linhas):
        interna = 0 < _indice(a, b, xs, ys)
        baixa = d.defasagem_tampa if interna and d.tampa > 0 else 0.0
        paredes.append(Parede(nome=f"PAR.{base + k + 1}", pontos=[a, b], espessura=t, altura=d.altura - baixa,
                              dfs=dfs + baixa))
    X, Y, c = x0 + d.comprimento, y0 + d.largura, d.aba
    laje = Laje(nome=proximo_nome(pavimento.lajes, "LR"), espessura=d.fundo, rebaixo=dfs + d.altura - d.fundo,
                contorno=[(x0 - c, y0 - c), (X + c, y0 - c), (X + c, Y + c), (x0 - c, Y + c)])
    if len(xs) > 2 or len(ys) > 2:                   # o centro do fundo cai na divisória: o título vai ao meio da 1.ª célula
        laje.deslocamento_titulo = ((xs[1] - xs[-1]) / 2, (ys[1] - ys[-1]) / 2)
    aberturas = []
    if d.tampa > 0 and d.abertura > 0:
        for y, x in itertools.product(range(len(d.vaos_y)), range(len(d.vaos_x))):
            # na 1.ª metade, junto do canto da esquerda; na 2.ª, da direita: as visitas ficam nas pontas
            esq = x < len(d.vaos_x) / 2
            cx = xs[x] + t / 2 + d.abertura_dist if esq else xs[x + 1] - t / 2 - d.abertura_dist
            aberturas.append({"x": round(cx, 6), "y": round(ys[y] + t / 2 + d.abertura_dist, 6), "lx": d.abertura,
                              "ly": d.abertura})
    pis = Piscina(nome=d.nome, paredes=[p.id for p in paredes], lajes=[laje.id], folga_agua=d.folga_agua,
                  desnivel_terreno=terreno, gama=d.gama, phi=d.phi, sobrecarga=d.sobrecarga_terreno,
                  tensao_admissivel=d.tensao_admissivel, kv=d.kv, fck=d.fck, elevada=elevada, uso="Reservatório",
                  tampa_espessura=d.tampa, tampa_defasagem=d.defasagem_tampa if d.tampa > 0 else 0.0,
                  aberturas=aberturas, sobrecarga_tampa=d.sobrecarga_tampa, sobrecarga_fundo=d.sobrecarga_fundo,
                  misula=d.misula)
    if d.profundidade_lencol is not None and not elevada:
        pis.nivel_agua_externo = float(pavimento.cota) - d.profundidade_lencol
    return ElementosReservatorio(paredes, laje, pis)


def _indice(a, b, xs, ys) -> int:
    """0 se a linha é do contorno; 1 se é divisória."""
    externa = (a[0] == b[0] and a[0] in (xs[0], xs[-1])) or (a[1] == b[1] and a[1] in (ys[0], ys[-1]))
    return 0 if externa else 1


def dados_do_modelo(edificio, pavimento, pis: Piscina) -> DadosReservatorio:
    """As medidas de um reservatório lançado, para abrir na calculadora. ValueError se a geometria saiu do retângulo de
    nx × ny células (o reservatório continua valendo no modelador; só a calculadora não o edita)."""
    paredes = [p for p in pavimento.paredes if p.id in pis.paredes]
    lajes = [lj for lj in pavimento.lajes if lj.id in pis.lajes]
    fora = ValueError(f"{pis.nome}: a calculadora só edita o reservatório retangular de paredes iguais e fundo único.")
    if len(lajes) != 1 or len(lajes[0].contorno) != 4 or len({round(p.espessura, 4) for p in paredes}) != 1 or \
            any(len(p.pontos) != 2 for p in paredes):
        raise fora
    t, lj = paredes[0].espessura, lajes[0]
    xs = sorted({round(p.pontos[0][0], 4) for p in paredes if abs(p.pontos[0][0] - p.pontos[1][0]) < 1e-4})
    ys = sorted({round(p.pontos[0][1], 4) for p in paredes if abs(p.pontos[0][1] - p.pontos[1][1]) < 1e-4})
    if len(xs) < 2 or len(ys) < 2 or len(paredes) != len(xs) + len(ys):
        raise fora
    for p in paredes:                                      # toda parede vai de ponta a ponta do retângulo
        (ax, ay), (bx, by) = p.pontos
        k, lim = (1, ys) if abs(ax - bx) < 1e-4 else (0, xs)
        if abs(min(p.pontos[0][k], p.pontos[1][k]) - lim[0]) > 1e-3 or abs(max(p.pontos[0][k], p.pontos[1][k])
                                                                           - lim[-1]) > 1e-3:
            raise fora
    topo = max(-float(p.dfs) for p in paredes)             # em relação à cota da planta
    altura = topo + float(lj.rebaixo) + float(lj.espessura)
    na = pis.nivel_agua_externo if pis.nivel_agua_externo is not None else edificio.empuxo.nivel_agua
    ab = pis.aberturas[0] if pis.aberturas else None
    x_min = min(x for x, _y in lj.contorno)
    d = DadosReservatorio(
        nome=pis.nome, situacao=situacao(pis, pavimento),
        vaos_x=[round(b - a - t, 4) for a, b in itertools.pairwise(xs)],
        vaos_y=[round(b - a - t, 4) for a, b in itertools.pairwise(ys)], altura=round(altura, 4), parede=t,
        fundo=float(lj.espessura), tampa=float(pis.tampa_espessura), defasagem_tampa=float(pis.tampa_defasagem),
        misula=float(pis.misula), folga_agua=float(pis.folga_agua), aba=round(xs[0] - t / 2 - x_min, 4),
        abertura=float(ab["lx"]) if ab else 0.0,
        abertura_dist=round(float(ab["y"]) - ys[0] - t / 2, 4) if ab else 1.0,
        enterrado=round(altura - topo - float(pis.desnivel_terreno), 4),
        sobrecarga_tampa=float(pis.sobrecarga_tampa), sobrecarga_fundo=float(pis.sobrecarga_fundo),
        fck=float(pis.fck or edificio.fck), tensao_admissivel=float(pis.tensao_admissivel))
    if pis.kv is not None:
        d.kv = float(pis.kv)
    else:                                                   # o que o cálculo usa sem o kv informado (D-816)
        from estructo.analitico.muro_casca import kv_de_bowles
        d.kv = float(kv_de_bowles(pis.tensao_admissivel))
    emp = edificio.empuxo
    d.gama = float(emp.gama if pis.gama is None else pis.gama)
    d.phi = float(emp.phi if pis.phi is None else pis.phi)
    d.sobrecarga_terreno = float(emp.sobrecarga if pis.sobrecarga is None else pis.sobrecarga)
    if na is not None and not pis.elevada:
        d.profundidade_lencol = round(float(pavimento.cota) - float(pis.desnivel_terreno) - float(na), 4)
    return d
