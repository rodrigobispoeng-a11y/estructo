"""AS.10f: torção das barras abertas e dos tubos com força axial, flexão e cortante (NBR 8800:2024, 5.5.2; D-3813). Sem Qt.

Na seção aberta a tensão depende de quem segura o giro e o empenamento nas pontas, que o modelo não sabe. A conta usa um limite que vale para qualquer
ponta. Com u = φ′ e a² = E·Cw/(G·J), a torção de Vlasov fica u − a²·u″ = T(x)/(G·J). Se |T| ≤ T* na peça toda, com a ponta livre para empenar (u′ = 0) ou
presa (u = 0), então |G·J·u| ≤ T* e o bimomento |E·Cw·u′| ≤ a·T*. O que sobra para o empenamento, T − G·J·u, não passa de 2·T*.

Forças em kN e kN·m; seções em m.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import monossimetricas as ms
from estructo.aco.materiais import E, G, GAMA_A1, Aco
from estructo.aco.parede_fina import propriedades_linha_media
from estructo.aco.secoes import SecaoAco, linha_media_u

ABERTAS, TUBOS = ("I", "U", "Ue"), ("TR", "TC")
SEM_EFEITO = 0.20                        # de TRd: abaixo disso 5.5.2.2 dispensa a torção do tubo
MAIOR = 0.95                             # teto do que amplia o empenamento: daí para cima a flexão sozinha já quase não passa


def tem_conta(s: SecaoAco) -> bool:
    return s.forma in TUBOS or s.forma in ABERTAS and len(set(s.mesas)) < 2


def centro_de_torcao(s: SecaoAco) -> float:
    """m, na largura, do meio da caixa da seção ao centro de torção; a alma do U fica do lado negativo."""
    return s.xg + s.x0 - s.b / 2 if s.forma in ("U", "Ue") else 0.0


def maior_torcao(t: np.ndarray, pontas, aplicados=()) -> float:
    """O T* de um elemento, de `t`: caso × estação, com `pontas` as estações dos extremos dele. Além da divisão entre as pontas que o pórtico dá, a de uma delas
    sem segurar nada: a outra leva tudo. `aplicados`: [(posição, torque por caso)] da escada nele, que chegam inteiros a uma ponta se as peças que o pórtico liga no
    meio, como a corrente, não segurarem o giro."""
    maior = max(float(np.abs(t).max()), *(float(np.abs(t - t[:, [k]]).max()) for k in pontas))
    if aplicados:
        soma = np.cumsum([q for _s, q in sorted(aplicados, key=lambda a: a[0])], axis=0)
        maior = max(maior, float(np.abs(soma).max()), float(np.abs(soma[-1] - soma).max()))
    return maior


@dataclass(frozen=True)
class PorTorcao:
    """Tensões em MPa para T* = 1 kN·m."""
    normal: float                        # do bimomento
    corte: float                         # de Saint-Venant mais a do empenamento
    a: float                             # m


@lru_cache(maxsize=4096)
def na_aberta(s: SecaoAco) -> PorTorcao:
    a = math.sqrt(E * s.cw / (G * s.j))
    if s.forma == "I":
        omega = (s.h - s.tf) * s.b / 4                       # na ponta da mesa
        setorial = omega * s.b / 4                           # S_ω/t, no meio dela
    else:
        nos = linha_media_u(s.h, s.b, s.tw, s.enrijecedor) if s.tw == s.tf else \
            [(s.b, s.tf / 2), (s.tw / 2, s.tf / 2), (s.tw / 2, s.h - s.tf / 2), (s.b, s.h - s.tf / 2)]
        ts = [s.tw] * (len(nos) - 1) if s.tw == s.tf else [s.tf, s.tw, s.tf]
        w = np.array(propriedades_linha_media(nos, [(i, i + 1, t) for i, t in enumerate(ts)]).omega)
        omega = float(np.abs(w).max())
        soma, setorial = 0.0, 0.0
        for (p, q), t, w0, w1 in zip(zip(nos, nos[1:]), ts, w, w[1:]):
            d, r = math.dist(p, q), np.linspace(0.0, 1.0, 9)
            parcial = soma + t * d * (w0 * r + (w1 - w0) * r * r / 2)
            setorial = max(setorial, float(np.abs(parcial).max()) / t)
            soma = float(parcial[-1])
    return PorTorcao(a * omega / s.cw / 1e3, (max(s.tw, s.tf) / s.j + 2 * setorial / s.cw) / 1e3, a)


def razoes(s: SecaoAco, aco: Aco, comprimento: float, my_rd: float) -> tuple[float, float, tuple]:
    """(normal, corte) sobre a resistência para T* = 1 kN·m, e os passos. `my_rd`: o de flexão nas mesas, que traz a flambagem local delas (5.5.2.3-c)."""
    if s.forma in TUBOS:
        r = ms.torcao(s, aco, comprimento)
        return 0.0, 1.0 / r.rd, (ba.Passo("TRd", r.rd, "kN·m", "5.5.2.1"),)
    q = na_aberta(s)
    sigma, tau = min(aco.fy / GAMA_A1, my_rd / s.wy / 1e3), 0.60 * aco.fy / GAMA_A1
    return q.normal / sigma, q.corte / tau, (ba.Passo("a", q.a, "m"), ba.Passo("σ resistente", sigma, "MPa", "5.5.2.3"), ba.Passo("τ resistente", tau, "MPa", "5.5.2.3"))


def flexoes(s: SecaoAco, aco: Aco, razao_x, mx, razao_y, my) -> np.ndarray:
    """Σ MSd/MRd dos dois planos. Na aberta, a tensão é a do regime elástico (5.5.2.3), e o módulo plástico que há em MRd não conta: vale a maior entre a razão e
    M/(W·fy/γa1)."""
    if s.forma in TUBOS:
        return razao_x + razao_y
    return sum(np.maximum(r, np.abs(m) * GAMA_A1 / (1e3 * w * aco.fy)) for r, m, w in ((razao_x, mx, s.wx), (razao_y, my, s.wy)))


def com_flexao(s: SecaoAco, t, por_t: tuple[float, float], axial, momentos, corte) -> np.ndarray:
    """Tubo: axial + momentos + (cortante + torção)², de 5.5.2.2; com até 20 % de TRd, zero: vale a linha sem torção. Aberta: a maior entre as tensões normais somadas,
    que trazem a flambagem nas resistências, e as de cisalhamento somadas, de 5.5.2.3. O empenamento cresce com o giro de 2ª ordem, 1/(1 − soma das outras normais)."""
    t = np.abs(t)
    normais, torcao = axial + momentos, por_t[1] * t
    if s.forma in TUBOS:
        return np.where(torcao <= SEM_EFEITO, 0.0, normais + (corte + torcao) ** 2)
    return np.where(t > 1e-3, np.maximum(normais + por_t[0] * t / (1.0 - np.minimum(normais, MAIOR)), corte + torcao), 0.0)
