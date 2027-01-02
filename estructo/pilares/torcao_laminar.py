"""Inércia à torção laminar do pilar-parede, do núcleo em L e do pilar em U, como o pórtico espacial do TQS (D-1553).

Com «Inércia à torção aproximada» (`Pilar.pilar_parede`, LDF do TQS «DSC 1» com «LAMINAS»), o TQS dá à barra única do
lance um J equivalente tirado de um modelo espacial isolado do lance (docs.tqs.com.br, «Núcleo Rígido» e «Torção em
Pilares»; processo que o próprio TQS chama de aproximado). O modelo foi reconstruído das rodadas EST-NUCLEO-1 a 3
(TQS V26.8.42, 10/12/2026: 50 lances de paredes, U e L, J igual nos 4 algarismos do .POR) e conferido no núcleo em L
da OBRA-4 (D-1553):

- faixas: cada lâmina da seção (`pilares.laminas`) dividida em n partes iguais, n = ⌈comprimento / mín(L103, L117·t)⌉
  (critérios «comprimento máximo da faixa», padrão 100 cm, e «comprimento máximo em larguras de faixa», padrão 5);
- uma barra vertical no centro de cada faixa: A = w·t, inércias w·t³/12 (fora do plano) e t·w³/12 (no plano), J = 1e-4;
  o lance dividido em nd = ⌈L / mínᵢ máx(wᵢ, tᵢ)⌉ trechos iguais;
- em cada nível, uma barra horizontal entre cada par de faixas que se tocam (na mesma lâmina e na quina), de largura t
  e altura h = L/(nd + 1), J = 1e-4; na base e no topo a inércia lateral (no plano horizontal) vale 1000 m⁴;
- nós mestres no centroide, embaixo e em cima, ligados por barras rígidas (E × 10, seção 2 × 2 m) a todas as faixas
  menos a que cai no centroide; base engastada, topo com só o giro em torno da vertical livre;
- J = Mz·L/(3·G) / divisor, com Mz o torsor do giro unitário do topo (o fator 3 é constante nas rodadas: não muda com L,
  número de faixas, fck, não linearidade nem MULAXI) e o divisor do critério L106 do CRITPOR («divisor de inércia à
  torção laminar»; a NBR 6118:2023, 17.5.2, pede metade da rigidez na flexo-torção: o TQS recomenda 2).

Com uma faixa só o modelo não tem rigidez (Mz = 0) e o TQS grava J = 0: o pilar fica com o J da seção, como sem a
marcação. Sem Qt; m e kN.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

from estructo.pilares.laminas import LaminaPilar

E_POR_G = 2.4                    # NBR 6118:2023, 8.2.9: G = E/2,4 (ν = 0,2); o modelo isolado do TQS usa o mesmo E/G
FATOR_TQS = 3.0                  # D-1553: J = Mz·L/(3·G), constante nas 50 comparações das rodadas EST-NUCLEO
J_FAIXA = 1e-4                   # m⁴, J das barras das faixas e das horizontais no modelo isolado do TQS
I_PONTA = 1000.0                 # m⁴, inércia no plano das horizontais da base e do topo
RIGIDA = 2.0                     # m, lado da seção das barras rígidas (material RIGID, E × 10)
TOL = 1e-6


@dataclass(frozen=True)
class Faixa:
    """Faixa da lâmina: centro (x, y) em m, direção unitária (dx, dy) ao longo da lâmina, largura w (ao longo da
    lâmina) e espessura t."""
    x: float
    y: float
    dx: float
    dy: float
    w: float
    t: float

    def retangulo(self) -> tuple[tuple[float, float], ...]:
        nx, ny = -self.dy, self.dx
        a, b = self.w / 2.0, self.t / 2.0
        return tuple((self.x + su * a * self.dx + sv * b * nx, self.y + su * a * self.dy + sv * b * ny)
                     for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)))


def faixas_das_laminas(laminas: list[LaminaPilar], comprimento_max: float = 1.0,
                       larguras_max: float = 5.0) -> list[Faixa]:
    """Divide cada lâmina em n = ⌈ℓ / mín(comprimento_max, larguras_max·t)⌉ faixas iguais (critérios L103 e L117 do
    CRITPOR; o TQS faz assim nas rodadas EST-NUCLEO-2B e 3)."""
    saida = []
    for la in laminas:
        ell = la.comprimento
        if ell <= TOL:
            continue
        limite = min(comprimento_max, larguras_max * la.espessura)
        n = max(1, math.ceil(ell / limite - 1e-9))
        dx, dy = (la.u1 - la.u0) / ell, (la.v1 - la.v0) / ell
        w = ell / n
        for k in range(n):
            s = (k + 0.5) * w
            saida.append(Faixa(la.u0 + s * dx, la.v0 + s * dy, dx, dy, w, la.espessura))
    return saida


def faixa_do_retangulo(pontos) -> Faixa:
    """Faixa a partir do retângulo dela (4 vértices, m), como as «LAMINAS» do LDF do TQS: a direção é a do lado maior."""
    p = [tuple(map(float, q)) for q in pontos[:4]]
    lados = [(p[(k + 1) % 4][0] - p[k][0], p[(k + 1) % 4][1] - p[k][1]) for k in range(4)]
    a, b = math.hypot(*lados[0]), math.hypot(*lados[1])
    cx, cy = sum(q[0] for q in p) / 4.0, sum(q[1] for q in p) / 4.0
    w, t, d = (a, b, lados[0]) if a >= b else (b, a, lados[1])
    n = math.hypot(*d)
    return Faixa(cx, cy, d[0] / n, d[1] / n, w, t)


def _tocam(f1: Faixa, f2: Faixa) -> bool:
    """As duas faixas se tocam por um trecho de lado (a mesma lâmina ou a quina), com tolerância de 1 mm."""
    def caixa(f):
        r = f.retangulo()
        return min(q[0] for q in r), min(q[1] for q in r), max(q[0] for q in r), max(q[1] for q in r)
    if abs(f1.dx * f2.dy - f1.dy * f2.dx) > 1e-6 and min(abs(f1.dx), abs(f1.dy)) > 1e-6:
        # lâmina inclinada fora dos eixos: pelo afastamento dos centros (lados encostados)
        return math.hypot(f1.x - f2.x, f1.y - f2.y) <= (f1.w + f2.w + f1.t + f2.t) / 2.0 + 1e-3
    a, b = caixa(f1), caixa(f2)
    ix = min(a[2], b[2]) - max(a[0], b[0])
    iy = min(a[3], b[3]) - max(a[1], b[1])
    return ix >= -1e-3 and iy >= -1e-3 and max(ix, iy) > 1e-3


def divisoes(altura: float, largura: float) -> int:
    """nd = ⌈L / largura⌉ com L e a largura em precisão simples, como o TQS: na OBRA-4, 3,42 / 0,57 dá 7 (o .POR só
    confere assim) e 2,50 / 0,83333333 dá 4 (EST-NUCLEO-2); nas paredes 3,00 / 0,75 e 6,00 / 0,75 ficam 4 e 8."""
    import numpy as np
    razao = float(np.float32(altura)) / float(np.float32(largura))
    return max(1, math.ceil(razao))


def _modelo_isolado(faixas, altura: float, e: float):
    """(giro do topo, esforços das barras, nd) do modelo isolado do lance com o torsor unitário no topo, que gira em torno da
    vertical do centroide. As barras verticais vêm primeiro: a do trecho k da faixa i é a i·nd + k."""
    from estructo.analitico.solver import nucleo as nu
    g = e / E_POR_G
    area = sum(f.w * f.t for f in faixas)
    cx = sum(f.x * f.w * f.t for f in faixas) / area
    cy = sum(f.y * f.w * f.t for f in faixas) / area
    nd = divisoes(altura, min(max(f.w, f.t) for f in faixas))
    h = altura / (nd + 1)
    nos, idx, els = [], {}, []
    for k in range(nd + 1):
        for i, f in enumerate(faixas):
            idx[(i, k)] = len(nos)
            nos.append((f.x, f.y, k * altura / nd))
    meio = [i for i, f in enumerate(faixas) if math.hypot(f.x - cx, f.y - cy) <= 1e-6]
    if meio:                                             # a faixa no centroide é o próprio nó mestre
        base, topo = idx[(meio[0], 0)], idx[(meio[0], nd)]
    else:
        base, topo = len(nos), len(nos) + 1
        nos += [(cx, cy, 0.0), (cx, cy, altura)]
    for i, f in enumerate(faixas):
        # vertical: z local = direção da lâmina (v_ref); o deslocamento em z (no plano da lâmina) usa iy e o em y
        # (fora do plano) usa iz (`nucleo.rigidez_local`)
        for k in range(nd):
            els.append(nu.Elemento(idx[(i, k)], idx[(i, k + 1)], e, g, f.w * f.t, f.t * f.w ** 3 / 12.0,
                                   f.w * f.t ** 3 / 12.0, J_FAIXA, v_ref=(f.dx, f.dy, 0.0)))
    pares = [(i, j) for i in range(len(faixas)) for j in range(i + 1, len(faixas)) if _tocam(faixas[i], faixas[j])]
    for k in range(nd + 1):
        ponta = k in (0, nd)
        for i, j in pares:
            t = min(faixas[i].t, faixas[j].t)
            # horizontal: z local vertical; a flexão vertical (altura h) usa iy e a lateral usa iz, que nas pontas é
            # I_PONTA (seção «.1000E+04» no campo da inércia lateral das vigas, tipo 1, do modelo do TQS)
            els.append(nu.Elemento(idx[(i, k)], idx[(j, k)], e, g, t * h, t * h ** 3 / 12.0,
                                   I_PONTA if ponta else h * t ** 3 / 12.0, J_FAIXA, v_ref=(0.0, 0.0, 1.0)))
    ar, ir = RIGIDA * RIGIDA, RIGIDA ** 4 / 12.0
    for i, f in enumerate(faixas):
        if i in meio:
            continue
        for k, m in ((0, base), (nd, topo)):
            els.append(nu.Elemento(m, idx[(i, k)], 10 * e, 10 * g, ar, ir, ir, 2 * ir, v_ref=(0.0, 0.0, 1.0)))
    restr = {base: (True,) * 6, topo: (True,) * 5 + (False,)}
    r = nu.resolver(nu.Problema(nos, els, restr, {topo: (0.0, 0.0, 0.0, 0.0, 0.0, 1.0)}))
    return r.deslocamentos[topo][5], r.esforcos, nd


def rigidez_torcao(faixas: list[Faixa], altura: float, e: float = 1.0) -> float:
    """Mz (por radiano) do modelo isolado do lance com o topo girado em torno da vertical que passa pelo centroide."""
    if len(faixas) < 2 or altura <= TOL:
        return 0.0
    giro = _modelo_isolado(faixas, altura, e)[0]
    return 1.0 / giro if giro > 0 else 0.0


@lru_cache(maxsize=256)
def esforcos_por_torsor(faixas: tuple[Faixa, ...], altura: float) -> tuple[tuple[float, float, float, float, float], ...]:
    """D-4635: o que um torsor unitário do lance põe em cada faixa, no modelo isolado de que sai o J: (N, M no plano e M fora do
    plano na base; M no plano e M fora do plano no nível da metade de baixo em que cada um é maior), nos sinais de
    `contrato.EsforcoLamina`. No topo valem os opostos (o modelo é antissimétrico em altura). O TQS grava os mesmos por giro
    unitário, o maior de cada componente na altura, com o Mz que os leva ao torsor do pórtico (PNUCRIG.DAT). A torção própria das
    barras (J_FAIXA) fica com parte do torsor; como a armadura das faixas não a verifica, aqui, nas pontas, o torsor inteiro vai
    à flexão e à normal: tudo ÷ (1 − a fração dela na base), a favor da segurança (a meia altura sobra parte dela, D-4635)."""
    _giro, esforcos, nd = _modelo_isolado(faixas, altura, 1.0)
    saida = []
    flexao = 1.0 + sum(float(esforcos[i * nd][3]) for i in range(len(faixas)))          # Mx próprio na ponta de baixo: −(a fração)
    for i in range(len(faixas)):
        plano, fora = [], []
        for k in range((nd + 1) // 2):
            q = esforcos[i * nd + k]
            # eixos da barra: x para cima, z ao longo da faixa, y = z × x (o oposto do eixo 2); na ponta de baixo, a ação do
            # trecho de cima sobre o de baixo é o oposto da força na barra
            plano.append(q[4])
            fora.append(-q[5])
            if 2 * (k + 1) <= nd:
                plano.append(-q[10])
                fora.append(q[11])
        saida.append(tuple(float(v) / flexao for v in (esforcos[i * nd][0], plano[0], fora[0], max(plano, key=abs), max(fora, key=abs))))
    return tuple(saida)


def j_laminar(faixas: list[Faixa], altura: float, divisor: float = 2.0) -> float:
    """J equivalente do lance (m⁴) para a barra única do pórtico: Mz·L/(3·G)/divisor (D-1553); 0 com uma faixa."""
    e = 1.0
    mz = rigidez_torcao(faixas, altura, e)
    return mz * altura / (FATOR_TQS * e / E_POR_G) / divisor


__all__ = ["Faixa", "esforcos_por_torsor", "faixa_do_retangulo", "faixas_das_laminas", "j_laminar", "rigidez_torcao"]
