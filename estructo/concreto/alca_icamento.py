"""PRE.23b (D-3880): alça de içamento em barra redonda lisa ASTM A36, dobrada em U e concretada na peça. Sem Qt.

A NBR 9062:2017, 5.3.3, proíbe CA-25, CA-50 e CA-60 e aceita o A36 de ø10 a ø25, uma barra por alça, com o cabo a 45° ou mais da peça. A
carga estática equivalente do dispositivo é γf·βa = 1,3 × 3,0 vez o peso (5.3.2.1 e 5.3.2.2), que já inclui o efeito dinâmico. As duas
pernas levam a tração do cabo, Fd/sen(ângulo), e se ancoram por aderência no concreto da idade do saque, com η1 = 1,0 (NBR 6118:2023,
9.3.2.1). Cada perna desce até a armadura de baixo, dobra ao longo da peça e acaba em gancho, obrigatório na barra lisa (9.4.2.3), que não
encurta a ancoragem aqui. Unidades: kN, m e MPa; bitola em mm.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.concreto import ancoragem as anc

BITOLAS = (10.0, 12.5, 16.0, 20.0, 25.0)
FYK = 250.0                          # MPa, ASTM A36
FYD = FYK / anc.GAMA_S
BETA, GAMA_F = 3.0, 1.3              # NBR 9062, 5.3.2.2 e 5.3.2.1
ANGULO_MINIMO = 45.0                 # graus, NBR 9062, 5.3.3
PASSO = 0.05                         # m, das medidas de fábrica
FORA = 0.10                          # m, o laço acima da peça
ACIMA_DAS_BARRAS = 0.03              # m, das barras de baixo à perna: o espaçamento da ø25 com folga para as saliências (NBR 6118, 18.3.2.2)
ATE_A_PONTA = 0.05                   # m, da face do gancho à ponta da peça


class SemAlca(ValueError):
    """Nenhuma bitola serve; a mensagem diz por quê."""


@dataclass(frozen=True)
class Alca:
    phi: float
    angulo: float                    # graus, o menor do cabo com a peça
    carga: float                     # kN, estática, na vertical
    fd: float                        # kN, na direção do cabo, de cálculo
    frd: float                       # kN, das duas pernas
    ancoragem: float                 # m, em cada perna
    desce: float                     # m, da face de cima ao eixo do trecho deitado
    perna: float                     # m, o trecho deitado, sem o gancho

    @property
    def raio(self) -> float:
        """m, interno da dobra (NBR 6118, tabela 9.1, a do CA-25)."""
        return pino(self.phi) / 2000.0

    @property
    def gancho(self) -> float:
        """m de barra no gancho semicircular, com a ponta reta de 2·φ (NBR 6118, 9.4.2.3)."""
        return math.pi * (self.raio + self.phi / 2000.0) + 0.002 * self.phi

    @property
    def abertura(self) -> float:
        """m, entre os eixos das pernas em pé."""
        return 2.0 * self.raio + self.phi / 1000.0

    @property
    def alcance(self) -> float:
        """m, do eixo do laço à face de fora do gancho, ao longo da peça."""
        return self.perna + _fora_da_perna(self.phi)

    @property
    def medidas(self) -> tuple[float, float, float]:
        """O que a prancha mostra: duas alças iguais nisso são a mesma peça de aço."""
        return self.phi, round(self.desce, 4), round(self.perna, 4)

    @property
    def comprimento(self) -> float:
        """m de barra, pelas medidas externas."""
        return 2.0 * (self.desce + FORA + self.perna + self.gancho) + self.abertura


def pino(phi: float) -> float:
    """mm, o diâmetro de dobramento."""
    return (4.0 if phi < 20.0 else 5.0) * phi


def _fora_da_perna(phi: float) -> float:
    """m: a meia abertura do laço e a saliência do gancho."""
    return pino(phi) / 1000.0 + 0.0015 * phi


def dimensionar(carga: float, fck: float, angulo: float, desce: float, espaco: float) -> Alca:
    """`carga`: a parte do peso que cabe à alça; `desce`: da face de cima ao trecho deitado; `espaco`: do eixo do laço ao mais longe que o
    gancho pode ir."""
    if angulo < ANGULO_MINIMO:
        raise SemAlca("o cabo precisa ficar a 45° ou mais da peça")
    fd = GAMA_F * BETA * carga / math.sin(math.radians(angulo))
    curta = False
    for phi in BITOLAS:
        area = math.pi * (phi / 2000.0) ** 2
        frd = 2.0 * area * FYD * 1000.0
        if frd < fd:
            continue
        lb = max(phi / 4.0 * FYD / anc.fbd_eta1(fck, phi, 1.0) / 1000.0, 0.025 * phi)
        necessaria = max(lb * fd / frd, 0.3 * lb, 0.010 * phi, 0.10)
        perna = max(math.ceil((necessaria - desce) / PASSO - 1e-9) * PASSO, 0.10)
        if perna + _fora_da_perna(phi) <= espaco + 1e-9:
            return Alca(phi, angulo, carga, fd, frd, necessaria, desce, round(perna, 3))
        curta = True
    pede = f"{_n(fd)} kN de cálculo em cada alça"
    raise SemAlca(f"{pede}: a perna não cabe entre a alça e a ponta da peça" if curta else
                  f"{pede}, mais que os {_n(frd)} kN da maior barra lisa, ø25: usar dispositivo de içamento do fabricante")


def carga_da_alca(peso: float, comprimento: float, alca: float, centro: float) -> float:
    """kN, na mais carregada das duas alças a `alca` das pontas; `centro`: m, da ponta inicial ao centro de gravidade."""
    return peso * max(centro - alca, comprimento - alca - centro) / (comprimento - 2.0 * alca)


def descida(altura: float, topo_das_barras: float) -> float:
    """m, da face de cima ao trecho deitado, logo acima das barras de baixo; as duas medidas a partir da face de baixo."""
    return altura - topo_das_barras - ACIMA_DAS_BARRAS - BITOLAS[-1] / 2000.0


def metade(a: Alca, lado: float) -> list[tuple[float, float]]:
    """O eixo da barra, do alto do laço à ponta do gancho, para o `lado` −1 ou +1: (m do eixo do laço, m acima da face de cima)."""
    def arco(de, ate, n=12):
        return [de + (ate - de) * i / n for i in range(n + 1)]
    meia, r, fundo, fim = a.abertura / 2.0, a.raio + a.phi / 2000.0, -a.desce, a.abertura / 2.0 + a.perna
    pontos = [(meia * math.cos(q), FORA - meia + meia * math.sin(q)) for q in arco(math.pi / 2, 0.0)]
    pontos += [(meia + r - r * math.cos(q), fundo + r - r * math.sin(q)) for q in arco(0.0, math.pi / 2)]
    pontos += [(fim + r * math.sin(q), fundo + r - r * math.cos(q)) for q in arco(0.0, math.pi)]
    return [(lado * x, y) for x, y in (*pontos, (fim - 0.002 * a.phi, fundo + 2 * r))]


def _n(v: float) -> str:
    return f"{v:.0f}"
