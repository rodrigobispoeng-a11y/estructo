"""BE.4 (D-2092): coeficiente de reação vertical do solo (kv, kN/m³) pelo NSPT da sondagem, para a laje sobre base
elástica (radier, piso sobre o solo; «BEL» do TQS).

No TQS a mola do nó («BEL k») é digitada pelo engenheiro: kv do solo pela sondagem × área de influência do nó da malha
(Eng. Rodrigo, 12/12/2026). Aqui:

1. tensão admissível digitada na laje ou pelo NSPT médio no bulbo, por critério (`grelha_base_elastica_tensao_nspt`):
   «N/5» (padrão, prática do escritório: σadm = N/5 kgf/cm²) ou Teixeira (1996): σadm = 50 + 10·N (kPa), válida para
   5 ≤ N ≤ 20 (apud Cintra, Aoki e Albiero, *Fundações diretas: projeto geotécnico*, Oficina de Textos, 2011);
2. kv pela tensão admissível, por critério (`grelha_base_elastica_correlacao_kv`):
   - «Tabela do escritório» (padrão, D-2092 decidida 12/12/2026): a tabela de kv × tensão admissível da calculadora de
     mola do escritório (atribuída a Morrison, *Interacción suelo-estructuras: semi-espacio de Winkler*, UPC, 1993):
     linear por trechos em kgf/cm² → kgf/cm³, 0 → 0, 0,50 → 1,30, 2,00 → 4,00, 4,00 → 8,00 (reproduz as 76 linhas
     de 0,25 a 3,95 com 2 casas); acima de 3,95, extrapolada com aviso;
   - «Bowles»: *Foundation Analysis and Design*, 5.ª ed., McGraw-Hill, 1996, seção 9-6: ks = 40·FS·qa (kN/m³, qa em
     kPa), FS = 3 → ks = 120·qa (`analitico.muro_casca.kv_de_bowles`).

N médio: as leituras do furo da sondagem mais próxima entre a face inferior da laje e `profundidade` abaixo dela
(critério `lajes_base_elastica_prof_nspt`, hipótese D-2092: 2,0 m). Sem cálculo de capacidade de carga e sem Qt.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.analitico.muro_casca import FS_BOWLES, kv_de_bowles

N_MIN_TEIXEIRA, N_MAX_TEIXEIRA = 5.0, 20.0
KGF_CM2 = 98.0665                 # kPa por kgf/cm²
KGF_CM3 = 9806.65                 # kN/m³ por kgf/cm³
TABELA, BOWLES = "Tabela do escritório", "Bowles (120·σadm)"
N5, TEIXEIRA = "N/5 (kgf/cm²)", "Teixeira (50 + 10·N kPa)"
N4 = "N/4 (kgf/cm²)"               # base do tubulão, a do programa de referência (D-2842)
# (σadm kgf/cm², kv kgf/cm³): vértices da tabela do escritório (Morrison, 1993)
_TABELA = ((0.0, 0.0), (0.50, 1.30), (2.00, 4.00), (4.00, 8.00))
SIGMA_MAX_TABELA = 3.95           # última linha da tabela


def kv_tabela(sigma_kpa: float) -> float:
    """kN/m³ pela tabela de kv × tensão admissível do escritório (Morrison, 1993), linear entre as linhas; acima de
    4,00 kgf/cm² segue kv = 2·σ (inclinação do último trecho)."""
    s = max(0.0, float(sigma_kpa) / KGF_CM2)
    for (s0, k0), (s1, k1) in zip(_TABELA, _TABELA[1:]):
        if s <= s1:
            return (k0 + (k1 - k0) * (s - s0) / (s1 - s0)) * KGF_CM3
    return 2.0 * s * KGF_CM3


def kv_de_tensao(sigma_kpa: float, correlacao: str = TABELA, fs: float = FS_BOWLES) -> float:
    """kN/m³ pela tensão admissível (kPa) com a correlação escolhida."""
    return kv_de_bowles(sigma_kpa, fs) if correlacao == BOWLES else kv_tabela(sigma_kpa)


def tensao_admissivel_teixeira(n: float) -> float:
    """kPa: σadm = 50 + 10·N (Teixeira, 1996, apud Cintra, Aoki e Albiero, 2011)."""
    return 50.0 + 10.0 * float(n)


def tensao_admissivel_nspt(n: float, regra: str = N5) -> float:
    """kPa pelo NSPT médio: «N/5» = σadm = N/5 kgf/cm², a prática do escritório (Eng. Rodrigo, 12/12/2026);
    «N/4», a da base do tubulão no programa de referência; ou Teixeira (1996)."""
    return tensao_admissivel_teixeira(n) if regra == TEIXEIRA else float(n) / (4.0 if regra == N4 else 5.0) * KGF_CM2


def kv_por_nspt(n: float, correlacao: str = BOWLES, fs: float = FS_BOWLES) -> float:
    """kN/m³ pelo σadm de Teixeira (1996) e a correlação escolhida (padrão aqui Bowles: 40·FS·σadm)."""
    return kv_de_tensao(tensao_admissivel_teixeira(n), correlacao, fs)


@dataclass
class KvSondagem:
    kv: float                    # kN/m³
    sigma: float                 # kPa, σadm pelo NSPT
    n_medio: float
    sondagem: str                # nome do furo
    distancia: float             # m, em planta, do furo ao ponto
    z0: float                    # m, profundidade (a partir da boca) da face inferior da laje
    z1: float                    # m, fim da faixa de leituras
    leituras: int
    avisos: list[str]


def n_medio(nspt, z0: float, z1: float) -> tuple[float | None, int]:
    """Média das leituras (z, N) com z0 ≤ z ≤ z1 (m de profundidade); sem leitura na faixa, a primeira abaixo de z0
    (hipótese D-2092). Leituras sem N (None) ficam de fora."""
    validas = sorted((float(z), float(n)) for z, n in nspt if n is not None and math.isfinite(float(n)))
    faixa = [n for z, n in validas if z0 - 1e-9 <= z <= z1 + 1e-9]
    if faixa:
        return sum(faixa) / len(faixa), len(faixa)
    abaixo = [n for z, n in validas if z >= z0 - 1e-9]
    return (abaixo[0], 1) if abaixo else (None, 0)


def kv_da_sondagem(edificio, ponto, cota_fundo: float, profundidade: float = 2.0,
                   correlacao: str = TABELA, fs: float = FS_BOWLES, regra: str = N5) -> KvSondagem | None:
    """kv no ponto (x, y) da planta pelo furo lançado mais próximo (D-750), com a face inferior da laje na cota
    absoluta `cota_fundo` (m). None sem sondagem no edifício ou sem leitura abaixo da laje."""
    melhor = None
    for pav in edificio.pavimentos:
        for s in getattr(pav, "sondagens", ()) or ():
            d = math.hypot(s.x - ponto[0], s.y - ponto[1])
            if melhor is None or d < melhor[2] - 1e-9:
                melhor = (s, pav, d)
    if melhor is None:
        return None
    s, pav, d = melhor
    boca = float(s.cota_boca) if s.cota_boca is not None else float(pav.cota)
    z0 = max(0.0, boca - cota_fundo)
    z1 = z0 + float(profundidade)
    n, k = n_medio(s.nspt, z0, z1)
    if n is None:
        return None
    avisos = []
    if regra == TEIXEIRA and not N_MIN_TEIXEIRA <= n <= N_MAX_TEIXEIRA:
        avisos.append(f"N médio {n:.1f} fora da faixa de Teixeira (5 ≤ N ≤ 20): correlação extrapolada (D-2092)")
    sigma = tensao_admissivel_nspt(n, regra)
    return KvSondagem(kv_de_tensao(sigma, correlacao, fs), sigma, n, s.nome, d, z0, z1, k, avisos)


FAIXA_FIXA = "Faixa fixa"
SEM_SONDAGEM = "sem sondagem"


@dataclass(frozen=True)
class KvLaje:
    """kv (kN/m³) de uma laje sobre base elástica e de onde veio: «digitado», «tensão» (σadm digitada) ou «NSPT»."""
    kv: float
    origem: str
    sigma: float | None = None
    sondagem: KvSondagem | None = None


def pede_crv(laje) -> bool:
    """A laje sobre base elástica usa o coeficiente do solo (kN/m³), no lugar da mola por nó do «BEL»."""
    return float(getattr(laje, "base_elastica_kv", 0.0) or 0.0) > 0.0 \
        or float(getattr(laje, "base_elastica_tensao_admissivel", 0.0) or 0.0) > 0.0 or bool(getattr(laje, "base_elastica_nspt", False))


def no_solo(laje) -> bool:
    """Laje sobre base elástica, por qualquer dos dois caminhos."""
    return pede_crv(laje) or float(getattr(laje, "base_elastica", 0.0) or 0.0) > 0.0


def kv_da_laje(edificio, laje, z_planta: float, correlacao: str = TABELA, faixa: str = "",
               prof_fixa: float = 2.0, regra: str = N5) -> KvLaje | str | None:
    """BE.4 (D-2092): kv da laje sobre base elástica, na ordem: digitado (`base_elastica_kv`); pela tensão admissível
    digitada (`base_elastica_tensao_admissivel`); pela sondagem mais próxima do centroide (`base_elastica_nspt`: N médio
    no bulbo de 2 × menor lado abaixo da face inferior, ou na faixa fixa `prof_fixa` se `faixa` = «Faixa fixa»).
    `z_planta`: cota (m) do nível em que a laje está. None = a laje não pede kv (fica o k por nó do BEL);
    SEM_SONDAGEM = pediu o NSPT e não há leitura abaixo da laje. Usada pela grelha e pela ida ao TQS (BE.2)."""
    kv = float(getattr(laje, "base_elastica_kv", 0.0) or 0.0)
    if kv > 0.0:
        return KvLaje(kv, "digitado")
    sigma = float(getattr(laje, "base_elastica_tensao_admissivel", 0.0) or 0.0)
    if sigma > 0.0:
        return KvLaje(kv_de_tensao(sigma, correlacao), "tensão", sigma)
    if not getattr(laje, "base_elastica_nspt", False):
        return None
    contorno = [tuple(map(float, q)) for q in laje.contorno]
    if len(contorno) < 3:
        return None
    cx = sum(q[0] for q in contorno) / len(contorno)
    cy = sum(q[1] for q in contorno) / len(contorno)
    fundo = z_planta - float(getattr(laje, "rebaixo", 0.0) or 0.0) - float(laje.espessura)
    prof = prof_fixa
    if faixa != FAIXA_FIXA:                                  # bulbo de tensões: 2 × menor lado
        xs, ys = [q[0] for q in contorno], [q[1] for q in contorno]
        prof = 2.0 * min(max(xs) - min(xs), max(ys) - min(ys))
    res = kv_da_sondagem(edificio, (cx, cy), fundo, prof, correlacao, regra=regra)
    if res is None:
        return SEM_SONDAGEM
    return KvLaje(res.kv, "NSPT", res.sigma, res)
