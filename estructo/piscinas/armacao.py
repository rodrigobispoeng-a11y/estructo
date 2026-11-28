"""PS.5a: as posições de armadura (N1, N2, ...) da piscina, das barras escolhidas no dimensionamento. Sem Qt.

Cada face dimensionada (`dimensionamento.ArmaduraFace`: superfície, direção, face, barra ø c/s) vira barras com forma,
pernas e quantidade; barras iguais (mesmo ø, mesma forma e mesmas pernas em cm) viram a mesma posição, com as
quantidades somadas, como na tabela de ferros de qualquer elemento.

Regras (hipóteses do detalhamento, D-830; conservadoras, marcadas assim na memória e nas notas do desenho):

- Fundo (laje apoiada, direção a = x, b = y): barra reta de face a face menos o cobrimento lateral (o de solo), com as
  duas pontas dobradas a 90° até a outra malha (perna = h − c_sup − c_inf): o «U» aberto que fecha a borda.
  Quantidade = ⌊(largura transversal − 2·c_lateral)/s⌋ + 1.
- Parede, barras verticais (direção b) de cada face: do fundo da laje (sobre o cobrimento inferior) ao topo menos o
  cobrimento, com a perna de ancoragem deitada na laje (ℓb, boa aderência, NBR 6118, 9.3.1 e 9.4.2.4) e o gancho do
  topo atravessando a parede até a outra face (t − c_int − c_ext). Quantidade = ⌊L/s⌋ + 1, L o comprimento da
  parede pelo eixo (as paredes que se encontram dividem o canto, sem contar a barra duas vezes).
- Parede, barras horizontais (direção a) das duas faces: de canto externo a canto externo (L + t − 2·c_solo),
  com as duas pontas dobradas a 90° entrando ℓb na parede do canto (má aderência, 9.3.1: posição horizontal acima de
  30 cm do fundo). Quantidade = ⌊(altura livre − c_topo)/s⌋ + 1, da face superior da laje ao topo.

O fundo e as paredes não dividem posição: o fundo vai para as plantas de armação positiva e negativa, como laje
(`aplicacoes.piscina_fundo_desenho`); as paredes, para o detalhe da piscina (`aplicacoes.piscina_desenho`).

ℓb: `concreto.ancoragem.lb` (9.4.2.4) com As,calc/As,ef = 1 (sem redução, a favor da segurança). Pernas e retos
arredondados para cima, em cm inteiro.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.concreto import ancoragem as anc
from estructo.piscinas import analise as an
from estructo.piscinas import dimensionamento as dp

TOL = 1e-6
ACO = {500.0: "CA-50", 600.0: "CA-60", 250.0: "CA-25"}


def cm(v_m: float) -> int:
    """Medida em cm inteiro, arredondada para cima (o que se corta na obra nunca fica curto)."""
    return math.ceil(round(v_m * 100.0, 6))


@dataclass
class Trecho:
    """Origem de parte da quantidade de uma posição: a superfície, a direção, a face e as barras."""
    superficie: str
    direcao: str
    rotulo: str
    quantidade: int
    barra: str                         # «ø10 c/15»


@dataclass
class PosicaoPiscina:
    nome: str                          # N1, N2...
    diametro: float                    # mm
    forma: str                         # "reta", "U" (pontas dobradas para o mesmo lado), "L" e "gancho" (vertical)
    pernas: tuple[int, ...]            # cm, pelo eixo, na ordem do desenho
    quantidade: int
    aco: str = "CA-50"
    trechos: list[Trecho] = field(default_factory=list)
    parte: str = "parede"              # "fundo" (detalhado como laje, nas plantas) ou "parede" (detalhe da piscina)

    @property
    def comprimento(self) -> int:
        """cm, soma das pernas."""
        return sum(self.pernas)

    @property
    def texto(self) -> str:
        return f"{self.quantidade} {self.nome} ø{self.diametro:g} C={self.comprimento}"


@dataclass
class ArmacaoPiscina:
    nome: str
    posicoes: list[PosicaoPiscina]
    cobrimento: float                  # m, faces com água
    cobrimento_solo: float             # m, faces com solo
    fck: float
    aco: str
    avisos: list[str] = field(default_factory=list)
    # face superior de cada fundo (m): a da água, ou a do solo quando o fundo tem abas sob o aterro (revisão B6)
    cobrimento_superior: dict = field(default_factory=dict)

    def cobrimento_sup(self, laje: str) -> float:
        return self.cobrimento_superior.get(laje, self.cobrimento)

    def posicao(self, superficie: str, direcao: str, rotulo: str) -> PosicaoPiscina:
        return next(p for p in self.posicoes for t in p.trechos
                    if (t.superficie, t.direcao, t.rotulo) == (superficie, direcao, rotulo))


def _caixa(contorno) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in contorno], [p[1] for p in contorno]
    return min(xs), min(ys), max(xs), max(ys)


def _laje_da_parede(ent: an.EntradaPiscina, p: an.ParedeCalc) -> an.LajeCalc:
    """A laje em que a parede nasce: a de superfície média na cota da base da parede (D-810); senão, a mais próxima."""
    return min(ent.lajes, key=lambda lj: abs(lj.z_media - p.z_base))


def _cobrimento(rotulo: str, crit: dp.CriteriosDimensionamento) -> float:
    return crit.cobrimento_solo if rotulo in ("externa", "inferior") else crit.cobrimento


def armar(calc, crit: dp.CriteriosDimensionamento | None = None) -> ArmacaoPiscina:
    """`calc`: `processamento.CalculoPiscina`. As faces sem barra (dimensionamento que não fechou) ficam de fora, com
    aviso."""
    crit = crit or calc.criterios or dp.CriteriosDimensionamento()
    ent = calc.entrada
    aco = ACO.get(round(crit.fyk, 0), "CA-50")
    c_agua, c_solo = crit.cobrimento, crit.cobrimento_solo
    lajes = {lj.nome: lj for lj in ent.lajes}
    paredes = {p.nome: p for p in ent.paredes}
    def lb(phi: float, boa: bool) -> float:
        return anc.lb(ent.fck, phi, aco, boa, crit.gama_c, crit.gama_s) / 1000.0       # m, 9.4.2.4

    # a face superior do fundo com abas sob o aterro toca o solo: o cobrimento do solo, como no dimensionamento (B6)
    m = calc.resultado.malha
    c_sup = {}
    for lj in ent.lajes:
        sup = next((s for s in m.superficies if s.nome == lj.nome and s.tipo == "laje"), None)
        abas = sup is not None and any(m.lado[k][1] == "exterior" for k in sup.elementos)
        c_sup[lj.nome] = max(c_agua, c_solo) if abas else c_agua
    brutas: list[tuple[str, float, str, tuple[int, ...], Trecho]] = []
    avisos: list[str] = []
    for a in calc.dimensionamento.armaduras:
        if a.barra is None:
            avisos.append(f"{a.superficie} {a.direcao} {a.rotulo}: sem barra no dimensionamento; não detalhada.")
            continue
        phi, s = a.barra.diametro, a.barra.espacamento
        if a.superficie in lajes:
            lj = lajes[a.superficie]
            if not lj.apoiada_no_solo:
                avisos.append(f"{lj.nome}: laje não apoiada no solo fora do detalhamento da piscina (PS.5a).")
                continue
            x0, y0, x1, y1 = _caixa(lj.contorno)
            ao_longo, transversal = (x1 - x0, y1 - y0) if a.direcao == "a" else (y1 - y0, x1 - x0)
            dobra = lj.espessura - c_sup[lj.nome] - c_solo
            pernas = (cm(dobra), cm(ao_longo - 2 * c_solo), cm(dobra))
            n = math.floor((transversal - 2 * c_solo) / s + TOL) + 1
            brutas.append(("fundo", phi, "U", pernas, Trecho(a.superficie, a.direcao, a.rotulo, n, str(a.barra))))
            if len(lj.contorno) != 4:
                avisos.append(f"{lj.nome}: contorno não retangular detalhado pelo retângulo envolvente (D-830).")
        elif a.superficie in paredes:
            p = paredes[a.superficie]
            lj = _laje_da_parede(ent, p)
            L = math.hypot(p.p1[0] - p.p0[0], p.p1[1] - p.p0[1])
            fundo = lj.z_topo - lj.espessura
            # a outra face da parede: solo se a parede tem face externa (contorno), água na parede interna de desnível
            c_ext = c_solo if any(x.superficie == p.nome and x.rotulo == "externa"
                                  for x in calc.dimensionamento.armaduras) else c_agua
            if a.direcao == "b":                                   # verticais
                reto = p.z_topo - c_agua - (fundo + c_solo)
                pernas = (cm(lb(phi, True)), cm(reto), cm(p.espessura - c_agua - c_ext))
                n = math.floor(L / s + TOL) + 1
                forma = "gancho"
            else:                                                  # horizontais
                reto = L + p.espessura - 2 * c_solo                # de canto externo a canto externo
                livre = p.z_topo - lj.z_topo
                perna = cm(lb(phi, False))
                pernas = (perna, cm(reto), perna)
                n = math.floor((livre - c_agua) / s + TOL) + 1
                forma = "U"
            brutas.append(("parede", phi, forma, pernas, Trecho(a.superficie, a.direcao, a.rotulo, n, str(a.barra))))
    # agrupa as barras iguais; a ordem: fundo (inferior, superior), depois as paredes, como aparecem. O fundo e as
    # paredes nunca dividem uma posição: o fundo é detalhado como laje, nas plantas de armação (pedido do Eng. Rodrigo,
    # 28/11/2026 15h48), e as paredes no detalhe da piscina
    grupos: dict[tuple, PosicaoPiscina] = {}
    for parte, phi, forma, pernas, tr in brutas:
        chave = (parte, phi, forma, pernas)
        if chave not in grupos:
            grupos[chave] = PosicaoPiscina("", phi, forma, pernas, 0, aco, parte=parte)
        g = grupos[chave]
        g.quantidade += tr.quantidade
        g.trechos.append(tr)
    posicoes = list(grupos.values())
    for i, p in enumerate(posicoes, start=1):
        p.nome = f"N{i}"
    return ArmacaoPiscina(calc.nome, posicoes, c_agua, c_solo, ent.fck, aco, avisos, c_sup)
