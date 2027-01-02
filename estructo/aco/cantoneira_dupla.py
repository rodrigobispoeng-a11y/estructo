"""MET.24g: chapa que liga as duas cantoneiras no vão, com um parafuso ou soldada, com as forças de `aco.perfil_mef` (NBR 8800:2024, 6.2 e 6.3).
Sem Qt. Hipóteses na D-3440.

As forças são as que passam de uma cantoneira para a outra no meio da aba, em kN e kN·m: ao longo da barra, de lado (a que separa as duas é
positiva), na vertical, e os momentos em torno desses três eixos.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.aco import ligacoes as lg
from estructo.aco.barras import GAMA_A1, Passo
from estructo.aco.materiais import Aco

CHAPA = 60.0                                                # comprimento da chapa ao longo da barra (mm)
FU_DA_CHAPA = 400.0                                         # ASTM A36 (MPa)
ATRITO = 0.30                                               # laminada, limpa, sem pintura (6.3.4.3)


@dataclass(frozen=True)
class Forcas:
    longitudinal: float
    lateral: float
    vertical: float
    mx: float = 0.0
    my: float = 0.0
    mz: float = 0.0

    @property
    def corte(self) -> float:
        return math.hypot(self.longitudinal, self.vertical)

    def tracao(self, aba: float) -> float:
        """No parafuso do meio da chapa: a força que separa e a dos momentos, que apertam uma borda da chapa contra a aba."""
        return max(self.lateral, 0.0) + 1000 * abs(self.mz) / (CHAPA / 2) + 1000 * abs(self.mx) / (min(aba, CHAPA) / 2)


def por_chapa_espessa(folga: float) -> float:
    """AISC 360-22, J5.2: com mais de 6,35 mm de chapa entre as peças, o parafuso também dobra e o corte resistente cai, até 15 %."""
    return 1.0 if folga <= 6.35 else max(0.85, 1 - 0.4 * (folga / 25.4 - 0.25))


def conferir_parafuso(f: Forcas, d: float, classe: str, aba: float, t: float, folga: float, aco: Aco, protendido: bool,
                      chapa: float = CHAPA) -> tuple[lg.Conferencia, ...]:
    """Um parafuso no meio da aba e da chapa. `d`, `aba`, `t` (da cantoneira), `folga` (a chapa) e `chapa` (ao longo da barra) em mm."""
    c, menor = lg.classe(classe), min(aba, chapa) / 2
    ft, k = f.tracao(aba), por_chapa_espessa(folga)
    pega = 0.0 if protendido else 2 * t + folga
    corte, juntos = lg.corte(f.corte, d, c, pega=pega), lg.combinados(ft, f.corte / k, d, c, pega=pega)
    if k < 1:
        corte = replace(corte, rd=k * corte.rd, passos=(*corte.passos, Passo("redução pela chapa", k)))
    lf = menor - (d + 1.5) / 2
    pecas = [("Pressão de contato na aba", t, aco.fu)]
    if folga > 0:
        pecas.append(("Pressão de contato na chapa", folga, FU_DA_CHAPA))
    saida = [corte, lg.tracao(ft, d, c), juntos, *(replace(lg.contato(f.corte, lf, d, e, fu), titulo=nome) for nome, e, fu in pecas)]
    if protendido:
        saida.append(lg.deslizamento(f.corte, ft, d, c, ATRITO))
    return (*saida, lg.distancia_a_borda(menor, d))


def conferir_solda(f: Forcas, perna: float, eletrodo: str, aba: float, t: float, folga: float, aco: Aco) -> tuple[lg.Conferencia, ...]:
    """Dois filetes ao longo da barra, no canto e na ponta da aba, do comprimento da chapa. Análise elástica no ponto mais carregado do filete, com
    as parcelas somadas em módulo."""
    lw, h = CHAPA / 1000, aba / 1000
    polar = 2 * (lw ** 3 / 12 + lw * (h / 2) ** 2)
    ao_longo = abs(f.longitudinal) / (2 * lw) + abs(f.my) * (h / 2) / polar
    vertical = abs(f.vertical) / (2 * lw) + abs(f.my) * (lw / 2) / polar
    lateral = abs(f.lateral) / (2 * lw) + abs(f.mx) / (h * lw) + 3 * abs(f.mz) / lw ** 2
    atravessada = math.hypot(vertical, lateral)
    total = math.hypot(ao_longo, atravessada)
    filete = lg.filete(total, 1000.0, perna / math.sqrt(2), math.degrees(math.atan2(atravessada, ao_longo)), lg.fw_do_eletrodo(eletrodo))
    pecas = [("Aba junto da solda", t, aco.fy)]
    if folga > 0:
        pecas.append(("Chapa junto da solda", folga, 250.0))
    base = [lg.Conferencia(nome, "6.5.5", total, 0.6 * fy * e / GAMA_A1, "kN/m", passos=(Passo("t", e, "mm"), Passo("fy", fy, "MPa"), Passo("γa1", GAMA_A1)))
            for nome, e, fy in pecas]
    maxima = lg.Conferencia("Perna máxima na borda da aba", "6.2.6.2.2", perna, lg.perna_maxima_na_borda(t), "mm")
    return (replace(filete, unidade="kN/m"), *base, lg.conferir_perna(perna, min(t, folga or t)), maxima)


def parafuso_padrao(aba: float) -> float:
    """O maior entre 5/8" e 1/2" que respeita a distância à borda (mm)."""
    return next((d for d in (15.9, 12.7) if lg.borda_minima(d) <= min(aba, CHAPA) / 2), 12.7)
