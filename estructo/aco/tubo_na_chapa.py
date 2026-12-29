"""MET.38f2: a ponta de tubo rasgada numa chapa e o caminho da força até a chapa de nó, pela chapa do tubo e pelas de fora (D-4354). Sem Qt.

A NBR 16239 (5.1) dá a seção rasgada do tubo; o resto é da NBR 8800:2024. Na chapa encostada numa face da outra, as forças das duas ficam a meia soma das espessuras: cada
uma leva metade desse momento (N·e/2), e na compressão ele cresce com a flecha. O comprimento é o do tubo até a solda da chapa de nó, com K = 1,2, porque a ponta do tubo pode
andar de lado. A norma não dá esta conta: é a dos manuais de ligação de tubo. Medidas em mm, tensões em MPa, forças em kN (tração positiva) e momentos em kN·m."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.aco import ligacoes as lg
from estructo.aco.barras import Passo, fator_chi
from estructo.aco.materiais import E, GAMA_A1, GAMA_A2, Aco
from estructo.geometria.ligacoes_metalicas import RASGO

K_SOLTA = 1.2                            # a ponta pode andar de lado, sem girar


@dataclass(frozen=True)
class Folha:
    """Uma chapa no caminho da força, na largura em que ela se espalha a 30° (Whitmore)."""
    nome: str                            # "chapa de nó"
    t: float
    aco: Aco
    largura: float
    livre: float                         # o comprimento de flambagem, sem o K
    k: float
    furos: float = 0.0                   # a soma dos furos na seção, já com os 2 mm de 5.2.4.1
    desvio: float = 0.0                  # a excentricidade que esta chapa leva
    parte: float = 1.0                   # da força: metade em cada chapa do sanduíche


def parcelas(f: Folha, n, v=0.0, h=0.0, no_plano=0.0, fora=0.0) -> dict:
    """As contas de `normal_e_flexao`, para uma combinação ou para todas."""
    n, v, h, no_plano, fora = (np.asarray(x, float) * f.parte for x in (n, v, h, no_plano, fora))
    bruta = f.largura * f.t
    liquida = min(max(f.largura - f.furos, 0.0) * f.t, 0.85 * bruta) if f.furos else bruta
    puxa = min(bruta * f.aco.fy / GAMA_A1, liquida * f.aco.fu / GAMA_A2) / 1e3
    esbeltez = f.k * f.livre / (f.t / math.sqrt(12))
    lambda0 = esbeltez / math.pi * math.sqrt(f.aco.fy / E)
    chi = fator_chi(lambda0)
    empurra = chi * bruta * f.aco.fy / GAMA_A1 / 1e3
    nrd = np.where(n >= 0, puxa, empurra)
    cresce = np.where(n >= 0, 1.0, 1 / np.maximum(1 - np.abs(n) * 1e3 * lambda0 ** 2 / (bruta * f.aco.fy), 0.01))
    m = cresce * (np.abs(fora) + np.abs(n) * f.desvio / 1e3)
    m_fora, m_plano = (z * f.aco.fy / GAMA_A1 / 1e6 for z in (f.largura * f.t ** 2 / 4, f.t * f.largura ** 2 / 4))
    a, b = np.sqrt(n ** 2 + 3 * (v ** 2 + h ** 2)) / nrd, m / m_fora + np.abs(no_plano) / m_plano
    return {"uso": np.where(a >= 0.2, a + 8 / 9 * b, a / 2 + b), "n": n, "nrd": nrd, "cresce": cresce, "m": m, "m_fora": m_fora, "no_plano": np.abs(no_plano), "m_plano": m_plano,
            "bruta": bruta, "liquida": liquida, "esbeltez": esbeltez, "chi": chi}


def normal_e_flexao(f: Folha, n: float, v: float = 0.0, h: float = 0.0, no_plano: float = 0.0, fora: float = 0.0) -> lg.Conferencia:
    """5.5.1.2, com a normal `n`, os cortantes `v` (no plano da chapa) e `h` (fora dele) e os momentos em volta dos mesmos eixos. O corte entra na normal pela tensão equivalente."""
    p = parcelas(f, n, v, h, no_plano, fora)
    da_normal = (Passo("Ae", p["liquida"], "mm²"),) if n >= 0 else (
        Passo("L", f.livre, "mm"), Passo("K", f.k), Passo("KL/r", p["esbeltez"]), Passo("χ", p["chi"], "", "5.3.3.1"), Passo("Aumento do momento", float(p["cresce"])))
    return lg.Conferencia(f"Normal e flexão, {f.nome}", "5.5.1.2", float(p["uso"]), 1.0, "", passos=(
        Passo("Largura que conta", f.largura, "mm"), Passo("t", f.t, "mm"), Passo("Ag", p["bruta"], "mm²"), *da_normal, Passo("N", float(p["n"]), "kN"),
        Passo("NRd", float(p["nrd"]), "kN"), Passo("e", f.desvio, "mm"), Passo("M fora do plano", float(p["m"]), "kN·m"), Passo("MRd fora do plano", p["m_fora"], "kN·m"),
        Passo("M no plano", float(p["no_plano"]), "kN·m"), Passo("MRd no plano", p["m_plano"], "kN·m"), Passo("fy", f.aco.fy, "MPa"), Passo("fu", f.aco.fu, "MPa")))


def rasgamento(nome: str, n: float, t: float, a: Aco, corre: float, linhas: int, filas: int, furo: float, gabarito: float, lateral: float) -> lg.Conferencia:
    """6.5.6: o menor dos blocos que saem pela ponta. `corre`: do último furo à ponta; `linhas`: furos ao longo da força; `gabarito`: entre as filas de fora; `lateral`: da
    fila de fora à borda."""
    def bloco(cortes: int, puxa: float) -> lg.Conferencia:
        return lg.rasgamento_em_bloco(n, cortes * corre * t, cortes * max(corre - (linhas - 0.5) * furo, 0.0) * t, max(puxa, 0.0) * t, a.fy, a.fu)
    blocos = [bloco(1, gabarito + lateral - (filas - 0.5) * furo)]
    if filas > 1:
        blocos.append(bloco(2, gabarito - (filas - 1) * furo))
    pior = min(blocos, key=lambda c: c.rd)
    return lg.Conferencia(nome, pior.item, pior.sd, pior.rd, passos=pior.passos)


def excentricidade_do_rasgado(redondo: bool, largura: float, fora: float) -> float:
    """ec, mm: do plano da chapa ao centro geométrico da meia seção do tubo (NBR 16239, 5.1.1). `largura`: entre as paredes rasgadas; `fora`: a outra medida."""
    return largura / math.pi if redondo else (fora ** 2 + 2 * fora * largura) / (4 * (fora + largura))


def secao_rasgada(n: float, area: float, parede: float, chapa: float, ec: float, comprimento: float, fu: float) -> lg.Conferencia:
    """NBR 16239, 5.1.1: a ruptura da seção do tubo no fim da solda, com o rasgo descontado."""
    ct = (1 + (ec / comprimento) ** 3.2) ** -10
    liquida = area - 2 * parede * (chapa + RASGO)
    return lg.Conferencia("Seção rasgada do tubo", "NBR 16239, 5.1.1", n, ct * liquida * fu / GAMA_A2 / 1e3, passos=(
        Passo("An", liquida, "mm²"), Passo("ec", ec, "mm"), Passo("ℓc", comprimento, "mm"), Passo("Ct", ct), Passo("fu", fu, "MPa")))
